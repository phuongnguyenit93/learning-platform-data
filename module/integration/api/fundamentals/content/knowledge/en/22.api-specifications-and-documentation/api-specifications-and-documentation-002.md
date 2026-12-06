# Comparing Design-First and Code-First Approaches

## 1. One API, Two Different Starting Points

An integration platform wants to expose an **Orders API** to partner applications. Basic requirements:

- Partners can create orders via **POST /v1/orders**.
- Partners can query orders via **GET /v1/orders/{orderId}**.
- Requests and responses use JSON, with validation rules, authentication, errors, and version compatibility.
- Multiple client teams need to prepare in parallel; the server is scheduled for implementation after the teams agree on the contract.

Two engineering teams can approach the same goal in two ways:

**Design-first:** Clarify consumer needs, domain models, and the **API contract** before writing the core implementation. The team authors and reviews OpenAPI, payload examples, errors, and semantics, then implements the server, SDKs, and tests against the agreed contract.

**Code-first:** Start by designing and implementing routes/controllers, validation, DTOs, and business logic in source code. The team uses annotations, framework metadata, or tooling to **generate OpenAPI** from the code, then reviews and publishes documentation for partners.

~~~mermaid
flowchart TB
    R["Integration requirements and use cases"]
    R --> D["Design-first: design the API contract"]
    R --> C["Code-first: design endpoints in code"]
    D --> S["Review OpenAPI, examples, semantics"]
    S --> DI["Implement server, SDK, contract tests"]
    C --> CI["Run/generate OpenAPI from framework"]
    CI --> CR["Review, fix missing metadata and drift"]
    DI --> V["Test conformance and compatibility"]
    CR --> V
    V --> P["Publish API contract + docs + live behavior"]
~~~

**The core difference is not "whether OpenAPI exists or not,"** but **when the contract emerges, who owns decisions about it, and which source of truth governs changes**.

The lesson **"Comparing Design-First and Code-First Approaches"** belongs to the chapter **Specifications and Documentation for Integration** in the **INTEGRATION_API_FUNDAMENTALS** module. The module builds the foundation of API design as a **communication contract between systems**, from request-response, HTTP, and data exchange to errors, versioning, and compatibility—while accounting for security, reliability, and performance in integrations.

**By the end of this lesson, you will be able to:**

1. Describe design-first, code-first, and hybrid workflows.
2. Identify the advantages, costs, and risks of each approach for multi-consumer APIs.
3. Understand the roles of OpenAPI, examples, code generation, mocks, contract tests, and CI.
4. Define **source of truth**, ownership, review gates, and contract change workflows.
5. Distinguish between a **valid schema**, **correct HTTP semantics**, and **correct runtime behavior**.
6. Choose an approach based on product maturity, team skills, consumer count, compliance, and rate of change.
7. Propose a practical workflow that keeps documentation and code from drifting apart.

> **Principle:** Design-first prioritizes **agreeing on the contract before implementation**; code-first prioritizes **implementing behavior first and extracting the contract**. Both are trustworthy only when **the spec, code, tests, and running API stay consistent**.

## 2. What Is an API Contract in This Lesson?

An API contract is more than a list of URLs. It describes what clients **can rely on** when communicating with the server.

| Component | Example on Orders API | Why it matters |
| --- | --- | --- |
| Resource and route | GET /v1/orders/{orderId} | Clients know which resource they act on |
| HTTP method | POST creates order, GET reads order | Aligns semantics, side effects, and retries |
| Request model | externalOrderId, items, currency | Defines structure and meaning of sent data |
| Response model | id, status, createdAt | Defines what clients can expect back |
| Media type | application/json | Prevents representation misinterpretation |
| Status codes | 201, 200, 400, 401, 409, 422 | Distinguishes success, bad input, and conflicts |
| Error format | application/problem+json | Lets clients parse errors consistently |
| Security | OAuth scope orders:create | Ties docs to permission requirements |
| Validation | items minimum 1 element | Stops clients from sending invalid values |
| Pagination/limits | pageSize max 100 | Bounds load and protects clients |
| Idempotency | Idempotency-Key on order creation | Reduces duplicates during retries |
| Compatibility | Adding optional fields, deprecation | Enables upgrades without breaking clients |
| Operational behavior | Timeouts, rate/quota, retries | Enables clients to handle real failures |
| Examples | Contract-valid JSON request-responses | Eases onboarding and test authoring |

OpenAPI expresses many aspects: **paths, operations, parameters, requestBody, responses, schemas, security, examples**. However, rules such as **idempotency, business state machines, cross-field validation, resource-level permissions, eventual consistency, or per-tenant quotas** require prose documentation, agreed extensions, rule engines, and tests outside the schema.

### 2.1. How Does Documentation Differ from Specification?

- **Specification:** a structured, machine-readable representation for validation, SDK generation, mocking, testing, or portal rendering.
- **Documentation:** human-oriented explanations of behavior, context, rules, examples, integration guides, and common errors.
- **Runtime behavior:** what the API server actually does when a request arrives.

All three layers complement each other; having valid YAML does not imply customers understand the API or that the backend obeys it.

### 2.2. Is "Contract-First" Synonymous with "Design-First"?

Many teams use the terms closely: **contract-first** emphasizes establishing an explicit agreement between provider and consumer **before the two sides couple to each other**, while **design-first** emphasizes discovering and designing the API before writing code. A pragmatic contract-first workflow reviews OpenAPI early, without necessarily hand-writing every detail once and locking it permanently.

Do not get stuck debating terminology while forgetting to check: **have consumers agreed on the semantics, and is the implementation tested against that agreement?**

## 3. Detailed Design-First Workflow

A design-first workflow can start before any controller exists:

~~~mermaid
flowchart TD
    N["Analyze consumer needs and use cases"] --> M["Design resources, operations, domain model"]
    M --> H["Choose HTTP semantics, media types, errors"]
    H --> O["Author OpenAPI, examples, business descriptions"]
    O --> R{"Review with consumers/security/ops"}
    R -->|Needs revision| M
    R -->|Agreed| B["Mock API, SDK/types, contract tests"]
    B --> I["Server implementation"]
    I --> T["Conformance + integration + security tests"]
    T --> P["Release + version contract + docs"]
~~~

### 3.1. Analysis Phase

Before writing the spec, the team discusses:

- What operations do partners actually need, and with what data?
- Do resources belong to a consumer, a tenant, or the entire system?
- On duplicate business keys during order creation, what should the API return?
- What states does an order have, and how does it transition?
- Which states must be synchronous vs acceptable asynchronously?
- Must clients retry on timeout, and how are duplicates prevented?
- Which legacy client versions must remain supported?
- Which errors need machine-readable codes for automated handling?

This is design-first's biggest strength: **surfacing disagreements while the cost of change is still low**.

### 3.2. Drafting the Contract

The team can draft OpenAPI 3.1, JSON examples, and prose for semantics—without needing a database or backend yet.

### 3.3. Multi-Stakeholder Review

Provider engineers, consumer developers, security, platform operations, and domain experts can review the contract **before code integration begins**. Consumers inspect field names, data types, errors, pagination, scopes, and versioning; backend engineers verify feasibility and non-functional constraints.

### 3.4. Mocking and Parallel Preparation

A mock server built from the spec helps clients write requests, build UIs, and draft contract tests. However, a mock only reflects configured examples and rules; **a working mock does not prove the backend implements business rules or performance correctly**.

### 3.5. Implementing and Staying Compliant with the Contract

The server implements the spec, but compilation alone is not enough. CI can verify:

~~~text
OpenAPI syntax/semantic lint
-> breaking-change check vs published release
-> generated API models/stubs if used
-> request-response schema conformance tests
-> integration tests with live backend
-> security/negative tests
-> publish spec+docs with release
~~~

### 3.6. Biggest Advantage

**Contract disagreements are caught earlier**; frontend, mobile, partner, and backend teams can develop in parallel against a reviewed specification.

### 3.7. Biggest Risk

If the design is detached from practical constraints or approved without feasibility checks, **the spec looks clean on paper yet cannot be built**, or code changes later while the spec goes stale. Design-first does not create correctness by itself; it demands discipline to keep spec and server synchronized.

## 4. Detailed Code-First Workflow

Code-first typically begins with routes, controllers, models, and framework serialization:

~~~mermaid
flowchart TD
    U["Requirements and backlog"] --> C["Write controllers/handlers, DTOs, validators"]
    C --> I["Implement security/domain behavior"]
    I --> G["Generate OpenAPI from annotations/schema/runtime"]
    G --> R{"Review generated contract"}
    R -->|Missing/wrong| C
    R -->|Approved| T["Snapshot, compatibility + contract tests"]
    T --> P["Publish spec+docs with artifact"]
~~~

### 4.1. Working Implementation Prototype

The team creates routes, invokes services, and handles JSON, status codes, and validations. The framework extracts metadata to produce OpenAPI. For small teams, this enables fast end-to-end trials, observing real data, and adjusting the API based on feedback.

### 4.2. Generating Specs from Code

Tools can draw from:

- Annotations/decorators on handlers and models.
- Type information and schema declarations.
- Framework route registration metadata.
- Additional descriptions, examples, or OpenAPI customizations.

Note that **not every framework infers the entire API automatically**. Inspecting a function's return type rarely reveals HTTP statuses on permission failures, retry/idempotency behavior, cross-field validations, or runtime scopes.

### 4.3. Review the Output, Not Just the Annotations

Having routes in code does not guarantee accurate OpenAPI output. Inspect the final generated spec file:

~~~text
Code annotations -> Generated openapi.json
           -> lint
           -> diff against previous public release
           -> consumer review
           -> contract conformance tests
           -> publish
~~~

If reviews focus only on runtime code and ignore the OpenAPI diff, seemingly minor changes to **required fields** or **nullability** can break client SDKs.

### 4.4. Biggest Advantage

**Reduces drift in easily inferred structure between implementation and specification**, especially when the framework unifies serialization, models, and routing. Developers can modify a model and immediately regenerate the spec during the build.

### 4.5. Biggest Risk

**The contract can be shaped accidentally by code details**: an internal DTO leaks out, field names lack consistency, error responses go undocumented, annotations are incomplete, or a refactor alters the spec unexpectedly. Having the source of truth in code does not mean consumers approved those changes.

## 5. Comparison Table: Design-First vs Code-First

| Criterion | **Design-first** | **Code-first** |
| --- | --- | --- |
| Starting point | Consumer needs and contract | Handler/model/implementation |
| First artifact | Draft contract/spec/examples | Working code or prototype |
| Typical source of truth | Governed/versioned spec | Code + spec-generating metadata |
| Consumer collaboration | **Early**, before backend completion | Often waits until code/generated spec exists, unless reviewed early |
| Parallel development | Easy for SDK/frontend/mocks once spec stabilizes | Depends on how fast generated spec stabilizes |
| Testing business behavior | Requires mocks/POCs; may involve assumptions | Easy to test against a live server early |
| Drift risk | Spec changes without implementation catching up | Code changes alter spec or docs unintentionally |
| Breaking change review | Caught directly on spec PRs | Caught via generated spec diff in code PRs |
| Governance | Natural fit for spec review gates | Requires rules to review generated artifacts |
| Small team onboarding | Can add upfront overhead | Often fast when frameworks support it well |
| Multi-team external APIs | Usually advantageous for stable contracts | Workable with consumer reviews and gates |
| Documenting non-inferred runtime behavior | Written intentionally in spec/docs | Must add annotations/prose/tests outside code |
| Code generation | Generate stubs/types/SDKs/mocks before code | Generate spec from code, then SDKs/docs |
| Wire contract iteration speed | Can slow down if reviews are overly heavy | Fast, though prone to unannounced breaking changes |
| Tooling dependency | Editors/linters/mocks/generators/conformance tests | Frameworks/spec generators/annotation conventions |
| Sync responsibility | Keep code matching spec | Keep generated spec/docs matching code and consumer needs |

### 5.1. No Single Winner for Every Team

An API serving many external partners, with strict versioning and high breaking-change costs, benefits from **early contract review**. An internal prototype with few callers needing rapid domain/DB validation can start effectively with **code-first**.

Process maturity matters more than the label: **is the contract governed as a public interface or treated as an afterthought post-release?**

### 5.2. Both Can Achieve Equivalent Quality

Design-first can yield a poor API if it lacks tests or ignores runtime constraints. Code-first can yield a rock-solid API if generated spec outputs undergo consumer review, semantic tests, and compatibility policies. Never equate methodology name with automatic quality.

## 6. Shared Requirement Example: POST /v1/orders

Desired contract:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: create-order-P-42
Content-Type: application/json
Accept: application/json

{
  "externalOrderId": "P-42",
  "currency": "VND",
  "items": [
    {"sku":"p01","quantity":2}
  ]
}
~~~

Successful response:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_42
Content-Type: application/json

{
  "id": "ord_42",
  "externalOrderId": "P-42",
  "status": "CREATED",
  "currency": "VND",
  "items": [
    {"sku":"p01","quantity":2}
  ]
}
~~~

Rules that must be agreed **before clients integrate**:

- **201 Created** and **Location** when a new resource is created.
- Is **externalOrderId** unique per tenant?
- Is **Idempotency-Key** required on POST, how long is it retained, and how is it scoped per caller?
- **items** must be non-empty; quantity is an integer greater than 0.
- Is **currency** an ISO currency code or a product-restricted enum? Separate validation policies apply.
- When clients send unsupported fields, are they rejected, ignored, or preserved?
- If the SKU does not exist, return 404, 422, or another domain code? Per the contract.
- If the payload was received but the reply was lost, what does retrying with the same key return?
- If processing takes a long time, do we use **202 Accepted** + job status?

This is where design-first shines: discussing these before code accidentally locks in default behavior. Code-first can still handle this well if the team **documents and reviews these answers alongside** the prototype.

## 7. Concise Design-First OpenAPI 3.1 Draft

A contract spec reviewed before implementation:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
  description: >
    Illustrative order management API for integration partners.
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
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
            type: object
            required: [sku, quantity]
            additionalProperties: false
            properties:
              sku:
                type: string
                minLength: 1
              quantity:
                type: integer
                minimum: 1
    Order:
      type: object
      required: [id, externalOrderId, status, currency, items]
      properties:
        id:
          type: string
        externalOrderId:
          type: string
        status:
          type: string
          enum: [CREATED, CONFIRMED, CANCELLED]
        currency:
          type: string
          enum: [VND, USD]
        items:
          type: array
          items:
            type: object
            properties:
              sku:
                type: string
              quantity:
                type: integer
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
        code:
          type: string
        requestId:
          type: string
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Create an order
      description: >
        Idempotency-Key identifies a single order-creation intent within
        the published tenant scope and retention window.
        Resource access permissions and business rules are enforced on the server.
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: Stable identifier string for the same order-creation intent.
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
            examples:
              valid:
                value:
                  externalOrderId: P-42
                  currency: VND
                  items:
                    - sku: p01
                      quantity: 2
      responses:
        '201':
          description: New resource created
          headers:
            Location:
              schema:
                type: string
                format: uri-reference
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          description: Malformed request syntax
        '401':
          description: Missing or invalid credential
        '403':
          description: Insufficient permissions
        '409':
          description: Business key or state conflict
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '422':
          description: Syntactically valid input violating business rules
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '429':
          description: Rate/quota limit exceeded
        '503':
          description: Service temporarily unavailable
  /v1/orders/{orderId}:
    parameters:
      - in: path
        name: orderId
        required: true
        schema:
          type: string
    get:
      operationId: getOrder
      summary: Retrieve an accessible order
      security:
        - bearerAuth: []
      responses:
        '200':
          description: Authorized order returned
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          description: Missing or invalid credential
        '403':
          description: Insufficient permissions
        '404':
          description: No accessible resource found
~~~

**Note on the example:** This is an abbreviated draft demonstrating a contract-first workflow. **bearerFormat: JWT** is only a credential format hint and **does not make the API verify JWTs automatically**; to enforce OAuth scopes, declare a security scheme matching your real setup. Nested objects inside **Order** are not fully closed here since this is a demo, not a mandatory production template.

### 7.1. What Does the Spec Clarify Upfront?

Stakeholders can immediately debate:

- Could **externalOrderId** be confused with the server-generated **id**?
- Are required **items** and `minItems=1` right for the business?
- Should `201` return the full Order, a partial representation, or only `Location`?
- When `externalOrderId` collides, should it return `409` or replay `200` per idempotency rules?
- Is the `operationId` stable for SDK generation?
- Will **If-Match** be needed for status updates in future versions?
- Are error codes for validation and business conflicts sufficient?

### 7.2. OpenAPI Does Not Express All Semantics

The spec describes component types, but does not guarantee:

- **Idempotency-Key** is processed atomically.
- One key applies strictly to one payload/intent.
- Callers only read orders belonging to their authorized tenant.
- **201** is never sent when the DB commit fails.
- Inventory/Payment operations stay consistent.
- Rate limits, timeouts, and retry behaviors meet SLAs.
- SQL queries are optimized and avoid overload.

These must be documented, tested, and monitored outside the OpenAPI schema.

## 8. How Code-First Produces a Similar Contract

A framework can generate OpenAPI from route annotations and data models. Example **illustrative Python decorator-style pseudocode**, not a complete program:

~~~python
from typing import Literal
from pydantic import BaseModel, Field

class Item(BaseModel):
    sku: str = Field(min_length=1)
    quantity: int = Field(ge=1)

class CreateOrder(BaseModel):
    externalOrderId: str = Field(min_length=1, max_length=100)
    currency: Literal["VND", "USD"]
    items: list[Item] = Field(min_length=1, max_length=100)

# Framework/router annotations below illustrate the idea only.
@router.post("/v1/orders", status_code=201, response_model=Order)
async def create_order(request: CreateOrder, idempotency_key: Header):
    actor = authenticate_and_authorize()
    return await orders_service.create(
        actor=actor,
        payload=request,
        idempotency_key=idempotency_key
    )
~~~

Supporting frameworks can infer **POST, path, status 201, request schema, response schema, and required headers** from metadata. Many details still require explicit declaration or verification:

- How are **401/403/409/422** actually returned and documented?
- Is **Location** emitted?
- Does **Idempotency-Key** match format, header casing, and tenant scoping?
- Are error responses formatted as **application/problem+json**?
- Do **additionalProperties**, nullability, enums, and numeric constraints match JSON output?
- Is the runtime DTO an internal domain object or a public API model?
- Are scopes, examples, and descriptions added?

### 8.1. Do Not Equate Type Annotations with a Complete Contract

A field typed **str** can still accept empty strings or violate business rules; **int** may overflow JavaScript clients. If the public API uses int64, UUID, Money, time zones, or decimals, define wire semantics via schemas and examples rather than relying solely on backend language types.

### 8.2. Do Not Expose Database Entities Directly

A common anti-pattern:

~~~text
Database OrderEntity
    id, tenant_id, internal_state, deleted_at,
    fraud_score, billing_reference, retry_counter
        ↓ auto-serialized
Public GET /orders/{id}
~~~

Even if the framework generates an OpenAPI spec that "matches the code" completely, the public contract leaks sensitive fields, couples to DB schemas, and shifts needlessly during refactors. Use dedicated DTO/representation models and field-level permissions.

### 8.3. Code-First Can Still Review the Spec Before Publishing

A mature workflow:

~~~text
Code PR
  -> generated openapi.json (deterministic)
  -> lint + compatibility diff
  -> consumer/security review
  -> contract tests
  -> merge + release spec matching server version
~~~

The key is **reviewing the output API contract**, not blindly trusting the framework.

## 9. Source of Truth: What Exactly Has Authority Over the Contract?

**Source of truth** should not be a vague slogan like "the spec is right" or "the code is right." Explicitly specify which artifact is authoritative for each kind of information, how it changes, and what automated gates check it.

### 9.1. Design-First with Governed Spec

~~~text
api/orders/openapi.yaml
         ↓
lint, review, diff, mock
         ↓
generated server interfaces / SDK types
         ↓
implementation + contract tests
         ↓
published spec version
~~~

The spec is the **reviewed contract**; code must conform. Runtime rules that OpenAPI cannot express still require separate sources, tests, and domain policies.

### 9.2. Code-First with Governed Generated Spec

~~~text
src/controllers + DTO annotations + policy metadata
         ↓
build/generate OpenAPI
         ↓
review generated diff + lint
         ↓
publish immutable spec artifact
         ↓
consumer SDK / portal / conformance tests
~~~

Code and annotations are the **source that generates the spec**, yet the published generated spec is **the promise made to consumers**. Code changes must not silently break that promise.

### 9.3. Avoid Two Contracts Edited Independently

If a team edits **openapi.yaml** by hand while also letting a framework overwrite generated files from code, drift is very likely:

~~~text
Spec requires externalOrderId
Code DTO changes to clientOrderId
Generator overwrites spec
Old client SDK still sends externalOrderId
    -> integration break
~~~

Choose an editing flow with one authoritative source, or clearly define how two sources reconcile, who reviews them, and what tests validate them.

### 9.4. Source of Truth by Information Type

| Information | Example source of truth | Must verify |
| --- | --- | --- |
| Wire schema/routes | Approved OpenAPI or controlled code-generated spec | Diff/conformance |
| Business state machine | Domain design + tests | Integration tests |
| Authorization per tenant | Security policy + implementation | Negative/security tests |
| Performance SLO | Service contract/ops policy | Load tests/telemetry |
| Idempotency semantics | API contract prose + operation store | Retry/failure tests |
| Deprecation timeline | Product/API lifecycle policy | Release governance |
| SDK compatibility | Public spec + compatibility tests | Consumer builds |
| Runtime availability | Observability/SRE | SLO monitoring |

Not every aspect can be auto-generated from annotations or OpenAPI YAML.

## 10. Who Are the Consumers and When Should They Participate?

An API may have **consumers in the same team**, other teams, mobile apps, external partners, or legacy systems running years-old versions.

### 10.1. API with a Single Caller in the Same Codebase

Code-first works very well here: one team owns both caller and server, can deploy synchronized changes, and runs CI integration tests. Even then, a deployed interface is still a contract and needs backward compatibility during asynchronous rollouts.

### 10.2. Multiple Teams Deploying Independently

Design-first helps consumers review **parts hard to change after release** early: naming, defaults, required fields, errors, pagination, and auth scopes. Code-first remains viable if generated specs are reviewed before breaking changes and consumers get adaptation time.

### 10.3. External Partner APIs

Partners have separate dev cycles, test environments, and release schedules. Contracts must be **stable and published with versions**. For this case, contract-first/design-first or strictly governed code-first beats "ship code and share the Swagger URL later."

### 10.4. Versioned APIs with Thousands of Clients

The cost of changing required fields, status codes, sorting, IDs, or auth can exceed the cost of design review. Prioritize compatibility tests, deprecation policies, and consumer communication regardless of starting point.

### 10.5. Consumer-Driven Contracts

**Consumer-driven contract testing** lets consumers specify the interactions they depend on and providers verify them. It **does not replace** a full public OpenAPI spec or security review, but it reveals whether specific consumers break under a change.

## 11. Cost of Change: Fixing a Spec vs Fixing Deployed Clients

When disagreements are caught determines the cost.

~~~text
Design: rename field in spec draft
  -> update examples/mocks/tests with zero production dependencies

Post-release: rename public field
  -> SDKs, clients, docs, stored requests,
     monitoring, deprecation, migration, and support
~~~

### 11.1. What Does Design-First Optimize?

Reduces the cost of **changing wire contracts late** via early discussion. That benefit stands out when an API serves many consumers and changes ripple widely.

### 11.2. What Does Code-First Optimize?

Reduces time from idea to **working prototype**, helping validate domain models and feasibility—especially when requirements are unclear. Still, lock down the contract before consumers rely on the prototype as a stable interface.

### 11.3. Do Not "Freeze" Design Too Early

Overly bureaucratic design-first produces long, unverified specs and overdesign. Use **timeboxed design** and POCs/vertical slices for uncertain areas (payments, consistency, search), then review the contract again.

### 11.4. Do Not Publish a Prototype as Stable Without Notice

A code-first spike might expose internal models, default to status 200, emit HTML errors, or leave nullability vague. Once clients depend on it, temporary choices become the de facto contract. Distinguish **experimental/internal** from **stable/published** through versioning and communication.

## 12. Testing and CI: Keeping Spec and Code Aligned

A syntactically valid doc where the server returns different responses is **contract drift**. Test from multiple angles.

### 12.1. Static Specification Checks

Example pipeline:

~~~text
parse openapi.yaml
validate against OpenAPI 3.1
lint operationId, descriptions, security, responses, examples
check $ref resolution
compare compatibility vs last public release
generate docs/SDK types if needed
~~~

Parsing YAML cleanly **does not mean** the spec is valid OpenAPI; valid OpenAPI **does not mean** business semantics make sense.

### 12.2. Request Schema Conformance

Send valid and invalid requests and verify the server returns expected successes or validation errors. Tests should cover missing required fields, wrong types, empty strings, unknown enums, empty arrays, nulls, oversized integers, and wrong content types.

### 12.3. Response Conformance

The running backend must return responses matching the published schema for every status and Content-Type:

~~~text
POST /orders -> 201
- Location header present and valid?
- Content-Type application/json?
- Contains id, status, externalOrderId?
- items array has the right shape?
- No sensitive internal fields leaked?
~~~

**Do not test only the 200/201 happy path.** `401/403/409/422/429/503` are also part of the contract.

### 12.4. Semantic Conformance

Schemas cannot enforce every rule:

~~~text
Given: same Idempotency-Key + same payload
When: POST is retried after timeout
Then: do not create two separate orders for the same intent

Given: tenants A and B
When: B calls GET on A's order
Then: do not return A's data

Given: quantity=0
Then: reject per validation contract
~~~

### 12.5. Compatibility Diff

A CI job compares the new public API spec against the last published version, catching:

- Removed paths/operations.
- Optional fields changed to required.
- Changed data types, enums, nullability, or response statuses.
- Changed auth scopes or required credentials.
- Changed defaults, pagination, or error semantics.

Automated diffs cannot detect every breaking change. Changes to default ordering, side effects, or idempotency semantics may never appear in a schema diff.

### 12.6. Generated Outputs Are Not Absolute Truth

If both SDK and server are generated from the same **wrong spec**, they may agree on shapes while violating business rules or external regulations. Conduct domain reviews and independent behavioral tests—do not just verify that "both sides compile."

### 12.7. Enforcing Contract Gates in Both Workflows

| Gate | Design-first | Code-first |
| --- | --- | --- |
| Schema validity | Lint spec PR | Lint generated spec |
| Consumer review | Before implementation | Before merging/releasing generated changes |
| Compatibility | Diff spec PR | Diff generated spec in code PR |
| Conformance | Implementation must match spec | Server must match generated/published spec |
| Security | Review contract + runtime | Review annotations/spec + runtime |
| Documentation | Generate docs from approved spec | Generate docs from reviewed generated spec |
| Release | Pin spec version and server release | Pin generated spec artifact and server release |

## 13. Decisions That Cannot Be Delegated Entirely to Code Generators

### 13.1. HTTP Semantics

If a framework defaults to returning **200 OK** on a POST that creates an order, a code-first generator will faithfully document 200. Yet if the business contract represents a newly created resource and provides `Location`, intentionally choose **201 Created** (or another justified status) instead of the framework default.

### 13.2. Error Taxonomy

An unhandled exception may get turned by a framework into HTML 500 or inconsistent JSON. Contracts must distinguish `400`, `401`, `403`, `404`, `409`, `415`, `422`, `429`, and `5xx` semantically. Generators cannot infer business error taxonomy solely from exception classes.

### 13.3. Idempotency and Retries

**POST** is not idempotent by default, and **PUT**'s idempotency of intended effect does not replace concurrency protection. Policies like **Idempotency-Key**, duplicate detection, retries after timeout, and committed-but-response-lost must be defined and tested explicitly.

### 13.4. Authentication vs Authorization

Declaring bearer auth does not enforce per-tenant or per-resource permissions. Code-first annotations can express scopes, yet runtime must still verify token audience/expiration and authorization; the same applies to design-first.

### 13.5. Performance, Pagination, and Quotas

A schema's `pageSize` maximum does not enforce DB query costs, stable default sorting, cursor consistency, or rate limits. Runtime code, load tests, and operational policies are required.

### 13.6. Data Semantics and Compatibility

**null vs missing**, int64 in JavaScript, decimal money, UTC time zones, open/closed enums, and partial update semantics all require explicit API contract decisions. Generators can infer wrong types when backend type systems differ from JSON/wire semantics.

## 14. Hybrid Model: Agreeing on Contracts Before Release, Code and Spec Iterating Together

In many projects, the best choice is not "one winner," but combining strengths:

~~~mermaid
flowchart TD
    A["User story / consumer use case"] --> B["Draft contract + sample requests"]
    B --> C["POC a vertical slice in code"]
    C --> D["Adjust spec based on findings"]
    D --> E{"Review consumer/security/ops"}
    E -->|Not ready| B
    E -->|Agreed| F["Approve contract milestone"]
    F --> G["Implement + generate artifacts"]
    G --> H["Conformance + compatibility + integration tests"]
    H --> I["Release together with spec, SDK, migration notes"]
    I --> J["Observe and propose versioned contract changes"]
~~~

### 14.1. Design-First for Hard-to-Reverse Decisions

Resource names, method semantics, error contracts, identifiers, pagination, security scopes, versioning, and data types benefit from **early consumer review**. These decisions carry high change costs post-release.

### 14.2. Code-First for Prototypes to Reduce Uncertainty

If you are unsure whether the backend can filter a list within p95 200 ms or whether a transactional outbox is required, write a **small spike** to verify before locking the contract. Feed POC results back into the design.

### 14.3. Keep One Authoritative Workflow per Artifact

You can allow both spec edits and code experiments during discovery, but by release it must be clear:

- Which spec revision is **approved**?
- Which source do generators run from?
- Who fixes discrepancies when code diverges from the spec?
- Does CI fail if a published contract is broken?
- Do SDKs/docs/mocks pull from a versioned artifact or an unstable runtime endpoint?

Do not let "hybrid" turn into **two conflicting sources of truth**.

### 14.4. Contract Freeze Does Not Mean Permanent Freeze

A freeze simply means changes **must go through compatibility and review gates**. An API can still add endpoints, optional fields, and deprecate features per release policy.

## 15. Source Control Organization and Pull Request Reviews

### 15.1. Design-First: Spec PR Before Implementation PR

An illustrative flow:

~~~text
Branch feature/order-create
  1. openapi.yaml + examples + semantic rules
  2. Spec lint, schema checks, mock tests
  3. Consumer/security/domain sign-off
  4. Implement handler+service+storage
  5. Contract/integration tests verify behavior
  6. Publish frozen versioned spec+docs+SDK
~~~

Avoid merging spec PRs that sit unimplemented for months—especially if the public portal accidentally advertises unreleased features. Distinguish **draft/approved/implemented/released** in the lifecycle.

### 15.2. Code-First: Review Generated Diffs Inside Code PRs

~~~text
Branch feature/order-create
  1. Change controller+DTO+validators
  2. Run tests
  3. Generate OpenAPI snapshot deterministically
  4. Compare with last published version
  5. Review generated diff + consumer/security sign-off
  6. Publish artifact with build/deployment
~~~

If the generated spec is committed, CI can regenerate and fail on unexpected diffs, preventing developers from forgetting updates. If not committed, store an **immutable generated artifact** per build/release and diff reliably against the previously published version.

### 15.3. Avoid Creating Two Different "Latests"

A common mistake:

~~~text
Public portal: openapi.yaml from main branch yesterday
SDK: generated spec from today's build
Server: deployment release from last week
~~~

Clients see new fields that production does not yet support. Pair artifacts by version and deployment stage: **spec v1.4 ↔ server release x ↔ SDK generated from spec v1.4**, backed by a clear compatibility policy.

### 15.4. Contract States Must Carry Clear Meaning

Example:

| State | Meaning | Safe for production consumer use? |
| --- | --- | --- |
| Draft | Under discussion, not finalized | No |
| Approved | Design agreed upon | Not by default; not yet deployed |
| Implemented | Server built and tested in designated env | Per environment and feature rollout |
| Released | Contract published for running API version | Yes, per entitlement/availability |
| Deprecated | Still supported, transition planned | Yes, migration needed |
| Retired | No longer supported | No |

Note that this example lifecycle is not a mandatory OpenAPI enum; organizations define it in governance.

## 16. Code Generation: A Labor-Saving Tool, Not a Quality Certificate

### 16.1. What Can Design-First Generate?

From an approved OpenAPI spec, tooling can create:

- Server interfaces/stubs and typed request/response models.
- Client SDKs for supported languages.
- Documentation / interactive API portals.
- Mock responses.
- Schema validation or contract-test scaffolding.

This eliminates manual boilerplate. Yet generated server stubs **contain no business logic**, and generated SDKs do not know authorization or retry safety unless the contract models them sufficiently.

### 16.2. What Can Code-First Generate?

From controllers/models:

- OpenAPI JSON/YAML.
- SDKs and docs from the generated OpenAPI.
- Schema types, test scaffolds, endpoint inventories.
- Snapshots for detecting API changes across builds.

Pin tooling versions so output is **deterministic**; if field ordering or generated IDs shift randomly, diff noise hides real breaking changes.

### 16.3. Generated Code Often Needs an Adapter Layer

Do not hand-edit generated files only to lose edits on regeneration. Prefer:

~~~text
Generated interfaces/types (do not edit directly)
          ↓
Thin adapter/controller
          ↓
Domain service
          ↓
Infrastructure
~~~

On the client side, wrap generated SDKs with layers handling retry policies, auth refresh, error mapping, and observability. **Generators do not automatically get sensitive operational rules right.**

### 16.4. Target Language Limitations

OpenAPI 3.1 uses a JSON Schema dialect; generators and tools vary in how well they support **nullable union types, oneOf/anyOf, discriminator, additionalProperties, format, and precision**. A valid spec may still generate broken SDKs in a particular language.

Test builds and runtime serialization in **each target client language**, rather than checking YAML parsing alone.

### 16.5. Lock Generator Versions

A new generator version can alter:

- Data type mappings.
- Optional vs nullable behavior.
- Exception hierarchies.
- Operation naming.
- HTTP client/retry defaults.

Pin generator versions and inspect output diffs in CI as a controlled tooling change.

## 17. Mock APIs: Parallel Development Without Faking Reality

### 17.1. Mocks Are Useful in Design-First

Before the backend is ready, clients can target the spec:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Accept: application/json
~~~

The mock returns the example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_42",
  "externalOrderId": "P-42",
  "status": "CREATED",
  "currency": "VND",
  "items": [{"sku":"p01","quantity":2}]
}
~~~

Teams can test UIs and client serializers while the backend is built concurrently.

### 17.2. Mocks Do Not Prove Business Rules

A static example-based mock may always return `200` even if:

- The token has the wrong audience.
- The tenant lacks permission.
- The SKU is out of stock.
- `Idempotency-Key` was reused with a different payload.
- Downstream payment times out.
- Requests exceed rate limits.

Mocks suit **shapes and early UX flows**, not replacing integration, contract, security, or load tests against a real server.

### 17.3. Mock Drift

If the mock uses an unreleased spec version while the SDK installs another, consumers may "pass mock" and fail in production. Pin mocks to the **same approved contract artifact** consumers are permitted to use, and clearly label environments and feature flags.

### 17.4. Label Mock Response Examples Clearly

Do not treat example values like **id=ord_42** as invariants. Clients must accept any valid ID; code generation and tests should not hardcode mock data unless testing a specific fixture.

## 18. Governance: Which Changes Require Review?

Even an API with few consumers benefits from lightweight governance: team reviews and CI gates. External or multi-team APIs require more explicit processes.

### 18.1. Review Checklist for New Contracts

- Correct resource and HTTP method?
- Any internal entities/DTOs leaked?
- Data fields, nullability, requiredness, and constraints clear?
- Do request/response examples validate against schemas?
- Are `200/201/202/204` and `Location` used appropriately?
- Authentication, scopes, tenant isolation, and field-level permissions addressed?
- Error statuses, Problem Details, and machine-readable codes defined?
- Retry, idempotency, and timeouts addressed?
- Pagination, filtering, sorting, and payload limits clear?
- Backward compatibility and migration for existing clients addressed?
- Performance, observability, rate/quotas considered?
- Do partner docs/translations preserve exact semantics?

### 18.2. Review Roles

| Role | Primary focus |
| --- | --- |
| API owner/product | Use cases, business rules, contract stability |
| Provider engineer | Feasibility, performance, storage behavior |
| Consumer engineer | Naming, error handling, SDKs, workflow integration |
| Security reviewer | Authn/authz, PII, secrets, abuse protection |
| QA/contract owner | Negative tests, schema/rules conformance |
| Platform/SRE | Capacity, rate limits, latency, reliability, docs publishing |

You do not need a six-party meeting for every typo. Use risk-based change tiers and automated gates—but **public semantic changes** need explicit sign-off.

### 18.3. Contract Review Must Not Become an Arbitrary Veto

Heavyweight processes create bottlenecks: design-first drags on, and teams look for ways to bypass gates to ship. Set review SLAs, templates, API style guides, automated linting, breaking-change criteria, and sensible escalation paths.

### 18.4. Post-Release Ownership Is Required

Who updates docs when the backend changes? Who fixes failing contract tests? Who decides on deprecation? Who updates SDKs? If "everyone is responsible," likely nobody follows through. Assign explicit **owners for contracts, implementations, and release artifacts**.

## 19. Compatibility: Which Changes Break Clients Easily?

Compatibility is not whether the new OpenAPI file parses. Judge it from the perspective of **running consumers**.

### 19.1. Examples of High-Risk Changes

| Change | Why it can be breaking |
| --- | --- |
| Remove route or HTTP method | Old clients receive `404/405` |
| Rename public field | Clients fail to read old data |
| Optional → required in request | Existing client requests get rejected |
| String → integer | Serialization/parsing breaks |
| Closed enum adds unexpected value | Clients with exhaustive switches may crash |
| Required response field removed | Typed clients may fail |
| Change default pagination/sorting | Data sync behavior shifts |
| Change `201` to `202` async | Clients no longer receive resource immediately |
| Add required scope | Existing credentials lack permission |
| Change error semantics | Retry/error recovery breaks |
| Change idempotency behavior | Risk of duplicate orders or double charges |
| Sharply reduce rate limit | Clients cannot finish within deadlines |

**No schema diff algorithm detects every behavioral change.**

### 19.2. Is Adding an Optional Response Field Always Safe?

Usually forward-compatible, yet some clients parse JSON in **reject unknown fields** mode. If the contract promises extensible responses, clients should ignore unknown fields per policy; never assume every existing partner does so automatically.

### 19.3. Adding Enum Values Can Break SDKs

If generated clients use closed enums and deserializers reject new values, adding a response enum value can be breaking. Define open/closed enum policies or **unknown-value fallbacks** if the domain is likely to add states.

### 19.4. Nullability and Requiredness Cannot Be Altered Lightly

Before:

~~~json
{
  "id": "ord_42",
  "note": "Deliver early morning"
}
~~~

After:

~~~json
{
  "id": "ord_42",
  "note": null
}
~~~

If the SDK types **note: string** as non-nullable, the application can crash. **Missing fields**, **null**, and **empty strings** are not synonymous. Design-first forces early discussion; code-first requires checking how nullable types map.

### 19.5. Semantic Versioning or Path Versioning?

A public API can version via **URI (/v1)**, media type, headers, or release artifacts. Semantic versioning (major/minor/patch) can govern **specs/SDKs**, without necessarily matching HTTP endpoint versions one-to-one.

What matters is publishing clear **deprecation/compatibility policies** aligned with how clients deploy. Never label a minor bump "non-breaking" if it alters behavior clients rely on.

### 19.6. Compatibility Checks in Design-First and Code-First

**Design-first:** diff the spec PR against the last public release to catch breaking changes before coding.

**Code-first:** generate the spec from the code PR and diff before merge/release.

Both require tests for **behavior outside schemas** and migration/deprecation plans when breaking changes are unavoidable.

## 20. Error Contracts and Security Must Not Rely on Defaults

### 20.1. Comparing Both Workflows on the Same Issue

Suppose `POST /orders` receives valid JSON, yet **currency=EUR** is unsupported:

~~~json
{
  "externalOrderId": "P-42",
  "currency": "EUR",
  "items": [{"sku":"p01","quantity":2}]
}
~~~

Design-first explicitly defines the VND/USD enum and validation error. Code-first may lean on framework enum validation. Either way, **status and error body** must be agreed upon, for instance:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Invalid order data",
  "status": 422,
  "code": "INVALID_CURRENCY",
  "errors": [
    {"path": "/currency", "reason": "UNSUPPORTED_VALUE"}
  ]
}
~~~

In this example contract, **errors** and **code** are RFC 9457 extensions that require separate docs. Do not assume every validation error must be `422`; some APIs use `400` by convention. What matters is **consistency, justification, and client actionability**.

### 20.2. Authentication vs Authorization

An OpenAPI security scheme describes credentials, without automatically guaranteeing:

~~~text
Token validly signed, unexpired, matching issuer/audience
                 +
Scope orders:read
                 +
Tenant/ownership for specific orderId
~~~

Runtime authn/authz and security integration tests are necessary regardless of how the spec originated.

### 20.3. Never Publish Secrets in Examples

A proper example shows:

~~~http
Authorization: Bearer <access-token>
~~~

Do not commit live tokens, client secrets, private keys, or staging/production API keys. Mock data must also avoid real emails or addresses unless authorized.

### 20.4. Security Risks in Code-First

- Framework auto-serializes sensitive internal fields.
- Auth annotation forgotten on a new route.
- Spec omits security requirements even though handlers enforce them.
- Error responses leak stack traces.
- Default CORS/redirect/cookie policies go unreviewed.

### 20.5. Security Risks in Design-First

- Spec declares an OAuth scope that the implementation fails to enforce.
- Mock allows all requests, misleading consumer teams into assuming access exists.
- Error/authorization semantics look clean on paper but differ at the deployed gateway.
- Data residency/PII decisions go unverified during real backend implementation.

**Spec review + code review + runtime security tests** form a mutually reinforcing triad.

## 21. Integration Guides Must Go Beyond OpenAPI

A solid partner API portal should cover:

1. **Quickstart:** getting sandbox credentials and calling a simple endpoint.
2. **Authentication:** grants, token lifetimes, scopes, audience, and secret handling.
3. **Use cases:** create order → read status → update/cancel.
4. **Request/response examples** for successes and errors.
5. **Errors:** HTTP statuses, Problem Details, retry behavior.
6. **Pagination/filtering:** ordering, cursors, data stability.
7. **Idempotency:** key scopes, lifetimes, duplicate handling.
8. **Reliability:** timeouts, `429/503`, `Retry-After`, async polling.
9. **Security:** sensitive data, tenancy, auditing.
10. **Versioning/deprecation:** notices and migration timelines.
11. **Changelog:** differences across releases.
12. **SDKs:** languages, generator/runtime versions, error samples.
13. **Test/sandbox:** how mocks differ from live systems.
14. **Support:** correlation/`requestId` and bug reporting process.

OpenAPI produces great reference pages, yet **reference pages do not replace workflow or troubleshooting guides**.

### 21.1. Design-First Should Draft Docs During Design

Capture endpoint intent in `description`, examples, and semantic notes so reviewers spot ambiguities early. This also lets guide authoring start while consumers prepare their code.

### 21.2. Code-First Should Supplement What Generators Cannot Infer

Use descriptions, annotations, examples, and versioned standalone guides rather than letting reference pages show only **POST /v1/orders** and raw **schema objects** with no context.

### 21.3. Test Documentation Quality

Can an engineer outside the project follow the guide end-to-end in the sandbox? If they must read internal source code to understand scopes, errors, or pagination, the documentation is not yet a complete integration contract.

## 22. When APIs Do Not Use REST/HTTP Request-Response

Although this lesson focuses on OpenAPI for HTTP APIs, design-first and code-first principles apply more broadly.

### 22.1. GraphQL

GraphQL has SDL/schemas and resolver implementations. Teams can design schemas before resolvers or evolve them together. Compatibility, field-level auth, pagination, query complexity, and errors still need review; **a GraphQL schema does not prove runtime behavior**.

### 22.2. gRPC / Protocol Buffers

Protobuf definitions serve as explicit contract artifacts capable of generating client and server code. Managing field numbers, reserved fields, backward compatibility, and service semantics requires workflow discipline, not merely compiling `.proto` files.

### 22.3. Event-Driven APIs

A producer emitting **OrderCreated** to consumers can be design-first using schema/event contracts or code-first from event classes. Teams must align on event names/versions, payloads, partitioning/ordering, idempotency, delivery semantics, retries, and dead-letter handling. **AsyncAPI** helps model message channels and operations where appropriate.

### 22.4. Do Not Force OpenAPI onto Every Protocol

OpenAPI suits many HTTP APIs; do not force it onto gRPC or every event bus. Pick a specification language suited to the protocol, while keeping the mindset of **consumer contracts + versioning + conformance testing**.

## 23. Choosing an Approach by Organizational Context

| Context | Recommended leaning | Reason |
| --- | --- | --- |
| Public API for independent partners | **Design-first or contract-led hybrid** | Needs early semantics review and controlled breaking changes |
| New API with unclear domain needing prototypes | **Code-first POC then contract review** | Validates feasibility before locking interface |
| Internal API within one team, synced deploys | **Code-first with generated spec gates** | Iteration speed and single codebase |
| API across teams with independent deploy schedules | **Design-first/hybrid** | Gives consumers lead time to prepare |
| Organization already using style guides/OpenAPI governance | **Design-first fits naturally** | Review tooling and policies already exist |
| Framework with strong OpenAPI generation | **Code-first or hybrid** | Minimizes metadata duplication |
| Heavily regulated/auditable applications | **Versioned contract review + traceability** | Requires approval audit trails and change control |
| Legacy API lacking specifications | **Extract code-first first, then standardize** | Establishes real baseline before redesign |
| Multi-language SDK distribution | **Spec-driven consumer workflow** | Needs stable wire contracts for generators |
| Event-driven systems with schema registries | **Schema/contract-first for multiple consumers** | Prevents producer deploys from breaking downstream |
| Small experimental feature | **Code-first works, but avoid premature stable publish** | Avoids process heavier than value |
| Monorepo with asynchronous releases | **Hybrid/contract gates** | Old clients still exist in the same repo |

### 23.1. "High Speed" Can Be an Illusion

Code-first may look faster on **day one**, then burn weeks fixing broken clients after surprise contract changes. Design-first may feel slower in **week one**, yet cuts post-release rework and support load. Measure **end-to-end lead time to working integration**, not time to first endpoint.

### 23.2. Conversely, "Design-First Guarantees Safety" Is Also False

If approvals drag on while specs remain untested by POCs, the backend may fail to satisfy the promised semantics. Contract-first requires early **technical feasibility feedback**, not paperwork detached from implementation.

### 23.3. Skills and Tooling Determine Cost

A team equipped with linters, review templates, mocks, CI diffs, and conformance tests runs design-first smoothly. A team familiar only with annotations moves faster with code-first, provided they invest in generated-spec reviews to stop public drift. Choose based on current capability and your maturity roadmap.

## 24. Suggested Hybrid Workflow for a Multi-Partner Orders API

A practical four-phase flow with concrete exit criteria—avoiding endless upfront design:

### 24.1. Phase A — Discovery and Contract Draft

~~~text
Input:
  Use cases, consumers, data, SLOs, security constraints

Output:
  Operations: POST /orders, GET /orders/{id}
  Wire models + validation
  HTTP semantics + error taxonomy
  Auth scopes, tenant boundaries
  Idempotency/retry policy
  Examples, unresolved questions
~~~

**Completion criterion:** consumers know what to send and how to handle success/errors; backend highlights remaining uncertainties.

### 24.2. Phase B — Spike High-Risk Areas

~~~text
POC:
  Conditional insert/upsert by business key
  Duplicate requests and concurrency
  Location header after 201
  Token scopes, tenant isolation
  Latency/DB load for primary queries
~~~

**Completion criterion:** no high-risk assumptions remain unproven. If the POC alters semantics, update and re-review the contract before locking.

### 24.3. Phase C — Parallel Implementation

- Backend implements models/handlers/storage matching the approved spec.
- Consumers build against mocks/types/SDKs from the approved spec version.
- Providers write contract tests and negative tests.
- Docs writers author quickstarts and troubleshooting from examples.
- Security/ops verify auth, rate limits, timeouts, and telemetry.

**Completion criterion:** both provider and at least one reference consumer pass end-to-end in a test environment.

### 24.4. Phase D — Release and Lifecycle

~~~text
1. Diff against previous public contract
2. Run conformance, integration, security tests
3. Publish spec+docs+SDK with version/build
4. Deploy server with proper compatibility window
5. Monitor requests/errors/latency/consumer issues
6. Publish changelogs, deprecations, and migrations as needed
~~~

**Completion criterion:** consumers can locate the exact **spec matching the running version**, and issues map clearly to contract, test, or release owners.

## 25. CI Pipelines: Same Contract Control Goal, Different Starting Points

Having a parseable YAML file or an annotation rendering Swagger UI is not enough for reliability. CI must prove **the upcoming release artifact honors public promises**.

### 25.1. Design-First Pipeline

~~~yaml
# Illustrative CI pseudocode, not syntax for any specific provider.
pull_request:
  files: [api/orders/openapi.yaml, docs/orders]
steps:
  - name: Parse and validate OpenAPI
    action: validate_oas
  - name: Check style and examples
    action: lint_and_test_examples
  - name: Compare against last public contract
    action: breaking_change_diff
  - name: Review by consumers and API owner
    action: enforce_contract_approval
  - name: Generate mock and client types
    action: generate_from_approved_spec
  - name: Test implementation conformance
    action: test_staging_when_ready
~~~

On an initial spec PR, staging tests may not exist yet. However, **before release**, conformance must be verified against the live implementation. Action labels indicate responsibilities, not runnable commands.

### 25.2. Code-First Pipeline

~~~yaml
# Illustrative CI pseudocode, not directly runnable configuration.
pull_request:
  files: [src/controllers, src/models, api-metadata]
steps:
  - name: Build and unit test
    action: build_server
  - name: Generate contract deterministically
    action: generate_openapi
  - name: Validate generated contract
    action: validate_oas_and_examples
  - name: Compare against last public contract
    action: breaking_change_diff
  - name: Review generated API surface
    action: enforce_contract_approval
  - name: Test actual HTTP behavior
    action: provider_conformance_tests
  - name: Publish artifact with server release
    action: versioned_release
~~~

**Generated spec diffs must be reviewed**, because server refactors can alter contracts unintentionally via DTOs, annotations, or framework defaults.

### 25.3. Do Not Diff Against the Wrong Baseline

Using the OpenAPI generated from **PR code** as the baseline for the PR's own OpenAPI hides every breaking change. Always compare against the **contract currently published to consumers**.

### 25.4. Generation Must Be Deterministic

Pin generator versions and dependencies. Identical sources and generators must yield semantically equivalent artifacts. Normalize meaningless ordering differences to cut diff noise, while never suppressing changes to **required/nullable/enum, HTTP statuses, or parameter locations**.

### 25.5. Pair Spec, Docs, SDK, and Server per Release

Each release should record which OpenAPI artifact describes which server version, which SDK was generated from which spec, and which features are not yet rolled out. **Do not auto-publish specs from an undeployed main branch to the public portal as if they represent production.**

## 26. Anti-Patterns and Common Mistakes

| Anti-pattern | Symptom | Remediation |
| --- | --- | --- |
| Design-first as shelfware | Pretty YAML, backend returns wrong shapes | Runtime conformance tests |
| Code-first without contract review | DTO refactor breaks SDKs | Generated-spec diffs + approval |
| Hand-editing two competing sources | Spec and annotations contradict | Single source of truth and generation direction |
| Overdesign before checking feasibility | Unbuildable contract | POCs / timeboxed design |
| Treating prototypes as stable | Clients depend on framework defaults | Experimental lifecycle and freeze policies |
| Testing only against mocks | Mock returns 200, server fails auth | Negative/integration/security tests |
| Treating generators as quality proof | SDK compiles yet runtime fails | Consumer tests + domain validation |
| Only `200` responses in spec | Clients cannot parse errors | Error taxonomy and Problem Details |
| Public DTO equals DB entity | Leaks internal fields | Explicit public representation |
| Outdated spec on portal | Docs mismatch production | Versioned contract artifacts |
| No owner | Nobody fixes drift | Clear contract ownership |
| Skipping nullability/enum tests | Mobile SDK crashes | Cross-language compatibility tests |
| Diffing schemas only | Sorting/idempotency changes slip through | Semantic regression tests |
| Sudden auth scope changes | Existing client credentials fail | Security compatibility reviews |
| Big meetings for every minor change | Teams bypass governance | Risk-tiered reviews and automation |
| Docs containing live tokens | Credential leakage | Placeholders + secret scanning |
| Missing migration plans | Partners forced into emergency fixes | Deprecation/transition windows |
| Auto-retrying every POST | Duplicate orders/payments | Explicit idempotency contracts |
| Permissions only on paper | Spec lists scopes, backend skips checks | Authn/authz runtime tests |
| Unpinned generator versions | Output mappings shift unexpectedly | Pin toolchain and inspect diffs |

### 26.1. Code Refactors Can Become Public Breaking Changes

Suppose the existing public request is:

~~~json
{
  "externalOrderId": "P-42",
  "items": [{"sku":"p01","quantity":2}]
}
~~~

The backend renames the model field from **externalOrderId** to **clientOrderId**, and the generator emits a spec requiring the new field. Legacy clients keep sending `externalOrderId` and get rejected.

- **Design-first:** the spec PR exposes the public rename and triggers review before code changes.
- **Code-first:** the generated spec diff blocks merge or mandates a migration plan.
- **Both:** internal fields can be refactored while keeping the public wire contract via DTO mapping.

### 26.2. Breaking Changes Do Not Always Appear in Spec Diffs

The backend keeps **GET /v1/orders** untouched, yet changes default sorting from **createdAt DESC** to **orderId ASC**. The OpenAPI schema stays identical, while cursor/offset sync consumers skip or duplicate orders.

Maintain behavioral contract docs, semantic regression tests, and changelogs. **Schema compatibility does not prove behavioral compatibility.**

### 26.3. Response Enum Changes Require Consumer Impact Assessment

If `Order.status` adds **ARCHIVED** to **CREATED, CONFIRMED, CANCELLED**, clients with exhaustive switches or closed enum deserializers may fail. Define open/closed enum policies, unknown-value fallbacks, and rollout steps.

## 27. Matrix of 55 Contract and Workflow Test Scenarios

| # | Scenario | What to verify |
| --- | --- | --- |
| 1 | Invalid OpenAPI YAML syntax | Parser fails before review |
| 2 | Valid YAML, invalid OAS 3.1 | Specification validator fails |
| 3 | `$ref` points to missing component | Contract build fails |
| 4 | Two operations share `operationId` | Linter catches collision |
| 5 | Example request violates schema | Example validator reports error |
| 6 | 201 response example lacks required field | Caught before publish |
| 7 | Spec states 201, code returns 200 | Runtime conformance fails |
| 8 | Spec requires Location, backend omits it | Header conformance fails |
| 9 | Content-Type differs from contract | Test catches mismatch |
| 10 | Request missing externalOrderId | Validation rejects properly |
| 11 | `items` is an empty array | `minItems` enforced |
| 12 | `quantity=0` or negative | `minimum` enforced |
| 13 | Currency outside enum | Error status/code matches contract |
| 14 | Ambiguity between null/missing/empty string | Clear contract and distinguishing tests |
| 15 | Large int64 exceeds JS safe integer | No precision loss |
| 16 | Decimal money values | No improper rounding |
| 17 | Datetimes and time zones | Stable wire semantics |
| 18 | Unknown field in request | Behavior matches schema policy |
| 19 | Optional response field changed to required | Compatibility assessed |
| 20 | Optional request field changed to required | Breaking diff blocked |
| 21 | Active endpoint removed | Breaking check triggers |
| 22 | HTTP method changed | Breaking check triggers |
| 23 | Public parameter location changed | Breaking check triggers |
| 24 | Default sorting changed | Semantic regression test catches it |
| 25 | Pagination limit changed | Behavior/performance reviewed |
| 26 | `201` sync changed to `202` async | Consumer workflow reviewed |
| 27 | Required auth scope added | Compatibility/security gate checks it |
| 28 | Token has wrong audience | Runtime rejects |
| 29 | Token lacks required scope | Error contract and security test pass |
| 30 | User accesses wrong tenant | No data leaked |
| 31 | `Idempotency-Key` omitted | Rejected per contract |
| 32 | POST retried with same key/payload | No duplicate business operation created |
| 33 | Same key, different payload | Conflict per policy |
| 34 | 401/403 returns HTML instead of Problem Details | Error contract test catches it |
| 35 | Gateway 429 omits promised `Retry-After` | Gateway conformance catches it |
| 36 | Proxy 503 body differs from spec | SDK handles fallback safely |
| 37 | Code-first generator omits response header | Generated-spec review catches it |
| 38 | Code-first DTO exposes internal `fraudScore` | Security/schema review blocks it |
| 39 | Design-first spec lists unsupported backend field | Conformance test fails |
| 40 | Mock always returns success on invalid token | Do not confuse mock and auth tests |
| 41 | Portal publishes spec ahead of deployment | Release gate prevents mismatch |
| 42 | SDK generated from unreleased spec | Version-pinning test catches it |
| 43 | Generator alters nullable mapping | Snapshot + runtime SDK tests catch it |
| 44 | Closed-enum client meets new value | Compatibility review assesses impact |
| 45 | Security annotation missing on route | Spec/code security checks catch it |
| 46 | Spec lists scopes backend fails to enforce | Runtime authz test catches it |
| 47 | Async 202 job fails after acceptance | Status polling/error contract verified |
| 48 | Conditional update with stale `If-Match` | Returns `412` per contract |
| 49 | Client retries every 503 infinitely | Reliability/retry-budget test catches it |
| 50 | Business rule changed without schema change | Semantic changelog/tests updated |
| 51 | Legacy consumer-driven contract | Provider verification passes |
| 52 | Deprecated field still in active use | Telemetry + migration tracking |
| 53 | Server rollback after new spec release | Compatibility with published artifacts holds |
| 54 | Event-driven API producer alters schema | Consumer/registry compatibility passes |
| 55 | Error docs omit `requestId`/recovery guidance | Docs review and support flow catch it |

### 27.1. Unit Tests Are Not Enough

Tests for schemas and annotations must pair with **request-response conformance**, auth/security, domain integration, concurrency, retries, load testing, and production observability. A contract test running against a mock cannot prove payments will not double-charge.

### 27.2. Test Against Legacy Client Versions

If mobile apps or partners still run released v1 SDKs, CI should not build only the latest SDK. Test all committed supported versions, especially around enums, nullability, requiredness, and auth scopes.

### 27.3. Contract Diffs Require Risk Classification

Some schema changes are obviously breaking. Others demand reviewer judgment: new optional response fields, new enum values, sort semantics, error codes, reduced quotas, or altered idempotency behavior. Never mark a change "non-breaking" just because a diff tool exited with code 0.

## 28. Case Study: Code-First Altered the Contract Unnoticed

An API serving 12 partners initially accepted:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{
  "externalOrderId": "P-42",
  "items": [{"sku":"p01","quantity":2}]
}
~~~

Backend refactored and the generator automatically published a new spec making **clientOrderId** required, **currency** required, changing the response from **201 to 200**, and emitting framework HTML/JSON errors instead of Problem Details. No contract diff ran, partners received no notice, and the portal auto-rendered the latest development branch.

### 28.1. Consequences

- Legacy SDKs sent requests valid under the prior contract and received `400/422`.
- Clients expecting `201/Location` broke on `200`.
- Error parsers failed to classify retries vs validation failures.
- Support could not tell whether the portal reflected deployed production or dev.
- The team argued "the generated spec matches the code," yet it **broke the public promise to consumers**.

### 28.2. Why This Is Not an Inevitable Flaw of Code-First

Code-first works cleanly when backed by:

1. Spec generation in every code PR.
2. Diffing against the published contract baseline.
3. API owner and consumer review.
4. Conformance tests for statuses, `Location`, and error schemas.
5. Public DTOs separated from DB entities.
6. Deprecation/migration policies before breaking changes.
7. Publishing specs, SDKs, and docs alongside server releases.

### 28.3. Does Design-First Automatically Solve This?

If the contract PR was reviewed upfront, teams avoid arbitrary renames of required fields or status changes. Yet the backend can still implement the spec wrongly without runtime conformance tests. **Early contract review is an advantage, not a certificate of correctness.**

### 28.4. Practical Remediation Path

Use the **published contract** as the baseline, add a compatibility layer preserving legacy public fields, fix error formatting, bind release artifacts, and add CI gates. Where old semantics cannot be preserved, issue notices, migration windows, a new version, and support active consumers.

## 29. Practice: Choosing a Workflow by Context

### 29.1. Project A: Internal Prototype

One team with a single caller experimenting with data models and query performance. No public stable interface yet.

**Suggestion:** Code-first spike for fast feedback from the real DB; before other callers depend on the API, review the generated spec, finalize semantics, and implement compatibility tests.

### 29.2. Project B: 20 External Partners

Multiple independently deployed clients, high breaking-change costs, strict audit, security, and multi-language SDKs.

**Suggestion:** Design-first / contract-led hybrid; early consumer/security reviews; mocks, examples, approved OpenAPI; POC tricky pieces, then enforce contract/integration/security tests.

### 29.3. Project C: 5-Year-Old Undocumented Legacy API

The team is uncertain which fields and errors existing clients depend on. A spec written from current assumptions might differ from production behavior.

**Suggestion:** Extract a baseline from code and runtime in a controlled manner, normalize the spec, distinguish observed behavior from desired future contracts, and plan migrations.

### 29.4. Self-Assessment Questions Table

| Question | Leans design-first if... | Leans code-first if... |
| --- | --- | --- |
| Multiple independent consumers? | Yes | Few |
| Cost of breaking contract? | High | Low and unpublished |
| Domain/feasibility clarity? | Clear enough to review | Unclear, POC needed |
| Need SDKs/mocks before backend? | Yes | Not needed yet |
| Existing tooling? | Strong OAS lint/mock/review | Strong framework generator |
| Compliance/audit? | Needs pre-release approved contract | Viable with reviews/gates |
| Synchronized client/server releases? | No | Mostly yes |
| Legacy API missing spec? | Once baseline is clear | Extract from code first |

Do not treat this table as a rigid scoring formula. A project can start code-first during exploration and transition to contract-first when exposing a public API.

### 29.5. Self-Check Questions

1. What is the main difference between design-first and code-first?
2. Can code-first produce OpenAPI?
3. Does design-first prevent backend drift without tests?
4. Why is a generated spec insufficient for authorization?
5. How should the source of truth be decided?
6. What do mocks help with, and what do they miss?
7. Why can a new enum value be breaking?
8. Why don't schema diffs catch every change?
9. Who should review an external API's contract?
10. How do you prevent portal docs from mismatching production?
11. Should a legacy API start from actual behavior or an ideal spec?
12. Why shouldn't a hybrid approach have two public sources of truth?
13. What should specs and SDKs be versioned/released alongside?
14. Why can an API with exact DTO types still fail idempotency?
15. What conditions qualify an API to be declared stable?

**Suggested answers:** (1) Starting point and contract ownership. (2) Yes. (3) No. (4) Runtime must enforce permissions. (5) Specify authority and generation direction clearly. (6) Helps frontend align on shapes, does not verify backend business/security rules. (7) Closed-enum SDKs. (8) Semantics outside the schema. (9) Consumer/provider/domain/security/ops per risk. (10) Pin versioned artifacts. (11) Actual baseline first. (12) Causes drift. (13) Appropriate contract/server releases. (14) Side effects and retries are not governed by types alone. (15) Approved contract, tests, lifecycle, and accurate docs.

## 30. Contract Design and Governance Checklist

1. **Consumers:** Are API consumers and their deploy schedules identified?
2. **Method:** Was design-first/code-first/hybrid chosen with clear rationale?
3. **Source of truth:** Which artifact holds authority over the wire contract?
4. **Ownership:** Who approves specs/code/SDKs/docs and resolves drift?
5. **Discovery:** Are use cases, resource boundaries, and business rules clear?
6. **Feasibility:** Have performance/storage/consistency risks been POC'd?
7. **OpenAPI:** Correct version, valid refs, and valid schemas/paths?
8. **Models:** Do null/missing, int64/decimal, datetime, and enums have clear wire semantics?
9. **HTTP:** Do methods/statuses/headers/MIME types match the contract?
10. **Security:** Auth, scopes, tenant ownership, sensitive data covered?
11. **Errors:** Problem Details and clear retry guidance?
12. **Idempotency:** Duplicates, timeouts, and committed-but-response-lost handled?
13. **Pagination:** Sorting, cursors, and defaults documented?
14. **Compatibility:** Public baseline diff + semantic review performed?
15. **Examples:** Do tests prove examples match schemas?
16. **Mock:** Do consumers understand mock limitations?
17. **Generator:** Versions/toolchains pinned and output deterministic?
18. **SDK:** Are generated clients tested in target languages?
19. **Conformance:** Is the server tested against the published contract?
20. **Security testing:** Authn/authz, BOLA, secret leaks, and error cases tested?
21. **Operations:** Rates/quotas/timeouts/availability documented and tested?
22. **Governance:** Review gates proportional to risk?
23. **Lifecycle:** Draft/approved/released/deprecated clearly defined?
24. **Publication:** Specs/docs/SDKs aligned with deployments/versions?
25. **Migration:** Breaking changes include deprecation, notices, and rollback?
26. **Consumer testing:** Supported legacy client versions tested?
27. **Observability:** `requestId`, contract mismatch alerts, and support channels ready?
28. **Usability:** Can an external engineer follow the quickstart in sandbox?
29. **Maintenance:** Who updates docs when behavior changes?
30. **Learning loop:** Are integration errors collected to refine the contract?

## 31. Key Takeaways

- **Design-first** starts from consumer needs and the contract, then implements. Benefits from early review, consistent design, and parallel team execution.
- **Code-first** starts from implementation and uses frameworks/annotations to generate specs. Benefits from rapid prototyping and metadata close to code.
- **Code-first does not mean no OpenAPI**, and design-first does not prohibit POCs. Either can build high-quality APIs.
- **Source of truth must be explicitly defined**; never edit two contracts independently and let docs and runtime contradict each other.
- **A syntactically valid spec is not automatically business-correct**; **a generated spec matching code is not automatically faithful to public promises**. Reviews, compatibility diffs, and conformance tests are essential.
- **OpenAPI does not enforce security, idempotency, transactions, retries, or SLOs on its own.** Runtime implementations and tests outside the schema are mandatory.
- **Mocks and code generation are supporting tools**, not substitutes for proper implementation or security tests.
- **Breaking changes are judged from the consumer side**: altering requiredness, enums, HTTP statuses, auth scopes, sorting, or defaults can break existing clients.
- **Hybrid workflows can combine both strengths**: review hard-to-reverse public decisions upfront, spike risky pieces via POCs, then release from a single unified contract source.
- **Process quality is measured by how faithfully API promises hold through change**, not by whether you call it design-first or code-first.

**References:** [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0), [OpenAPI Initiative](https://www.openapis.org/), [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396), [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902), and [AsyncAPI Specification](https://www.asyncapi.com/docs/reference/specification/latest).

A reliable API is neither just **code exposing endpoints** nor **YAML listing every path**, but **a testable contract with a governed lifecycle** between provider and integrators. Whether choosing design-first, code-first, or hybrid, the end goal remains **clear contracts, faithful implementations, and controlled changes that never break consumers unexpectedly**.
