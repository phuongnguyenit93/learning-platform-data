# The Role of Machine-Readable Specifications and Human-Oriented Documentation

When a team publishes an API for other systems to consume, having working endpoints alone is not enough. Integrators need to know **what they can call, what data to send, and what results they will receive**, but they also need to understand **when to call, why a particular response appears, what to do on connection loss, and how to upgrade without corrupting data**. These two needs overlap, yet they are not identical.

**A machine-readable API specification** describes parts of the contract in a structure that tools can parse: paths, methods, parameters, schemas, response codes, security, and various kinds of metadata. A classic example for HTTP APIs is OpenAPI. Tools can render reference pages, partially generate SDK code, validate syntax, detect changes, and assist with testing.

**Human-oriented documentation** explains intent and workflows: where to start, how to obtain access credentials, whether to choose a synchronous or asynchronous flow, how to interpret statuses, and which exceptions to handle. It connects isolated API calls into a business-accurate integration journey.

For example, a specification states that `POST /v1/orders` can return `201 Created`. Yet an integrator may still need an answer to: **if the gateway times out after the server has already created the order, can I POST again?** A schema does not self-describe duplicate-write risks, idempotency key retention, or result reconciliation procedures. Conversely, prose guides cannot replace exact definitions of required fields, data types, and every response the client must handle.

The lesson **"The Role of Machine-Readable Specifications and Human-Oriented Documentation"** belongs to the chapter **Specifications and Documentation for Integration**, in the `INTEGRATION_API_FUNDAMENTALS` module. The module focuses on treating an API as a **communication contract between systems**: from request–response, data, and HTTP, to errors, versioning, compatibility, security, reliability, and performance. This lesson shows how to combine both forms of documentation so the contract can **be verified by tools and applied correctly in practice**.

After completing this lesson, you should be able to:

1. Distinguish the roles, audiences, and limits of machine-readable specifications versus human-oriented guides.
2. Recognize OpenAPI, JSON Schema, AsyncAPI, and Protobuf-style protocol definitions in their appropriate contexts.
3. Read an HTTP API specification and understand which pieces of information can be automatically generated or validated.
4. Design meaningful quickstarts, workflow guides, error/retry guidance, security docs, versioning docs, and examples.
5. Avoid situations where a specification is syntactically valid yet fails to reflect backend behavior or is insufficient for integration.
6. Choose design-first, code-first, or a hybrid model, with synchronization and testing mechanisms.
7. Establish review, publishing, and documentation maintenance processes across multiple API versions.

## 1. From Working Endpoints to a Usable Contract

Suppose `Orders Service` has deployed:

~~~text
POST /v1/orders
GET  /v1/orders/{orderId}
GET  /v1/orders
~~~

Those three lines only tell you which addresses exist. They do not answer:

- Who is allowed to call? What are the token/scopes and tenant boundaries?
- What JSON body fields does `POST` require? Are any fields nullable?
- Does `201` include a `Location` pointing to the new resource?
- If you call `GET` immediately after `POST`, is the new resource visible?
- What values can order `status` take? Can enum values be added later?
- If `POST` times out: did the operation commit or not?
- When listing many orders, how do pagination/cursors work?
- When a new field is added, what level of compatibility is guaranteed for old SDKs?
- How are request rates and payload sizes limited?

An integration contract encompasses **structure**, **behavior**, **operational constraints**, and **business meaning**. Some parts can be modeled for machines; others require prose guidance, examples, and explicit rules.

### Two Expressions of the Same Contract

~~~mermaid
flowchart TD
    A["Business intent and API policy"] --> B["Machine-readable specification"]
    A --> C["Human-oriented documentation"]
    B --> D["Validation, docs reference, tooling"]
    C --> E["Quickstart, workflows, troubleshooting"]
    D --> F["Consumers implement correctly"]
    E --> F
    F --> G["Contract tests and real-world feedback"]
    G --> A
~~~

Both forms of documentation **must stay consistent with the live API**, rather than acting as two independent sources of truth that arbitrarily contradict each other.

## 2. What Questions Does a Machine-Readable Specification Answer?

A specification can be parsed by software and accurately represents the rules supported by that specification language.

| Question | Examples of machine-readable information |
| --- | --- |
| Where to call? | `servers`, `paths` |
| Which method to use? | `get`, `post`, `patch`, `delete` |
| Where are parameters located? | `in: path`, `query`, `header`, `cookie` |
| Which parameters are required? | `required: true` |
| What format does the request use? | `requestBody.content.application/json` |
| What structure does the body have? | JSON Schema via `schema` or `$ref` |
| Which response codes exist? | `responses: '200', '201', '400'` |
| Response media type? | `content: application/json` |
| Authentication scheme? | `components.securitySchemes` |
| What is the operation called? | `operationId` |
| How are reusable schemas organized? | `components.schemas` |
| Are examples declared? | `example`, `examples` |

**Machine-readable does not mean every tool understands every property and every version.** Tools must support the exact specification version and features used. A valid construct may still not fit every generator, linter, or test runner.

### Practical Benefits

- **Consistency:** reduces discrepancies in field names and response codes across pages.
- **Discoverability:** builds references for defined operations.
- **Validation:** checks parts of requests and responses against schemas.
- **Change detection:** compares contracts across releases.
- **Automation:** assists in generating stubs, DTOs, client methods, or mocks.
- **Reviewability:** code reviews show diffs of the interface.
- **Collaboration:** frontend, backend, QA, and partners communicate over the same structure.

None of these benefits automatically produces business correctness if the specification is incomplete or wrong.

## 3. What Questions Does Human-Oriented Documentation Answer?

An integrator rarely starts by reading every schema. They need the shortest path to **accomplishing a concrete goal**.

| Reader need | Appropriate content type |
| --- | --- |
| "What do I need to do first?" | Getting started / quickstart |
| "Where do I get credentials?" | Authentication setup and permissions |
| "How do I create and then confirm an order?" | Workflow guide / tutorial |
| "When is `201` vs `202` used?" | Behavior and lifecycle explanation |
| "How does `409` differ from `422`?" | Error handling guide |
| "Does a timed-out POST create an order?" | Idempotency and reconciliation |
| "How often should I poll?" | Async processing guide |
| "Can webhooks be delivered more than once?" | Delivery/replay contract |
| "When do I need to upgrade the SDK?" | Versioning, compatibility, migration |
| "How does the test environment differ from production?" | Environment/configuration guide |
| "Integration fails—what should I check?" | Troubleshooting, diagnostics, support |

Good documentation helps readers **decide and act**, not merely list attributes. A specification can describe `idempotencyKey` as a header string, but the guide must explain that the key binds to **one business intent**, when it can be reused, and how to reconcile uncertain outcomes.

## 4. Do Not Treat the Two Documentation Types as Competitors

A common debate goes:

- "With OpenAPI, there is no need to write manual documentation."
- "I already wrote a clear README, so I do not need OpenAPI."

Both underestimate one set of needs.

| Criterion | Machine-readable specification | Human-oriented documentation |
| --- | --- | --- |
| Primary audience | Tooling, generators, validators, and developers reading reference docs | Developers, architects, QA, operators, partners |
| Structure | Strict formatting rules | Explanations, journeys, diagrams |
| Strengths | Exact fields, paths, schemas, types, responses | "Why," "when," workflows, edge cases |
| Automatable | High within the spec's scope | Limited; links and examples can be partially checked |
| Risks | Valid syntax but missing semantics | Outdated prose or ambiguous descriptions |
| SDK generation | Can partially support | Not directly |
| Onboarding newcomers | Reference is helpful but insufficient | Can guide from zero to a working call |
| Reviewing changes | Structured diffs | Reviewing experience and meaning |
| Primary source for schemas | Should be the governed spec | References the spec rather than copying arbitrarily |
| Primary source for workflows | May contain descriptions/examples | Should provide scenario-based guides |

A well-run organization uses the **specification as the structured source for API reference**, while editing guides separately and linking directly to operations and schemas in the reference.

## 5. Common Formats and Their Scopes

Not every API is synchronous HTTP JSON.

| Contract type | Common specification format | Strengths | Caveats |
| --- | --- | --- | --- |
| HTTP request–response | **OpenAPI** | Operations, parameters, request/response, security, schemas | Cannot fully describe all distributed semantics |
| JSON structure | **JSON Schema** | Data types, constraints, and validation within supported scope | Does not describe API endpoints on its own |
| Event/message-based API | **AsyncAPI** | Channels, messages, operations per spec version | Does not guarantee delivery ordering or replay semantics on its own |
| gRPC/RPC with schema | **Protocol Buffers (`.proto`)** and service definitions | Message types, services/methods, code generation | Requires separate guides for deadlines, auth, and behavior |
| GraphQL | **GraphQL schema/SDL** | Types, fields, queries/mutations/subscriptions | Needs authz, cost limits, pagination, and deprecation guides |
| API test examples | Postman collections or equivalent | Easy to try requests by workflow | A collection is not necessarily a complete contract specification |

Do not force everything into one tool solely for the sake of being "machine-readable." Choose structures suited to the protocol and the team's **governance capability**.

### OpenAPI Does Not Automatically Describe Every Webhook Completely

For HTTP APIs with callbacks, OpenAPI can express certain callback/webhook interactions depending on the version. However, when modeling events by channels, messages, and delivery/consumer semantics, AsyncAPI or a dedicated event specification may fit better. **Every format still needs supplementary documentation on retries, signatures, idempotency, and processing order.**

## 6. Looking Inside an OpenAPI Document's Structure

A typical OpenAPI document contains these sections:

~~~text
openapi                 version of the specification format
info                    API title, contract version, description
servers                 servers/base URLs
tags                    operation groupings
paths                   paths, methods, and operations
components.schemas      reusable data types
components.parameters   reusable parameters
components.responses    reusable responses
components.securitySchemes
security                applied security mechanisms
~~~

A concise structural example:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
servers:
  - url: https://api.example.com
tags:
  - name: Orders
    description: Order resources

paths:
  /v1/orders/{orderId}:
    get:
      tags: [Orders]
      operationId: getOrder
      summary: Retrieve order details
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order retrieved successfully
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '404':
          description: Order does not exist or is not visible to caller

components:
  schemas:
    Order:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [pending, confirmed, cancelled]
~~~

This snippet is **not a complete production contract**. It illustrates the roles of `paths`, `operationId`, `parameters`, `responses`, and `components`. Security, authorization rules, error conditions, headers, quotas, and lifecycle details still need to be added.

### Two Different Kinds of "Version"

In:

~~~yaml
openapi: 3.1.0
info:
  version: 1.0.0
~~~

`openapi` is the **OpenAPI format version** that tools must understand; `info.version` is the **API contract/documentation version published by the provider**. It does not automatically match the `/v1` path segment or the service's binary version.

## 7. An OpenAPI Example Usable for Generating API Reference

Below is an OpenAPI 3.1 snippet illustrating the elements commonly rendered into reference documentation:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.2.0
  description: Order management API for integration partners.
servers:
  - url: https://sandbox-api.example.com
    description: Sandbox using test data

tags:
  - name: Orders

security:
  - bearerAuth: []

paths:
  /v1/orders:
    post:
      tags: [Orders]
      operationId: createOrder
      summary: Create an order
      description: >
        Idempotency-Key is used according to the duplicate-prevention contract.
        If no response is received, the client must reconcile the outcome.
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: Stable key for a single order-creation intent.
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
              basic:
                summary: Create a basic order
                value:
                  customerId: cus_104
                  items:
                    - sku: SKU-A
                      quantity: 2
      responses:
        '201':
          description: Order was created
          headers:
            Location:
              description: URI of the created order resource
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          description: Malformed request or contract-invalid syntax
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '401':
          description: Invalid or missing credential
        '403':
          description: Caller lacks permission to create an order
        '409':
          description: State or idempotency conflict
        '429':
          description: Rate limit exceeded
        '503':
          description: Service temporarily unavailable

  /v1/orders/{orderId}:
    get:
      tags: [Orders]
      operationId: getOrder
      summary: Read the status of an order
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order retrieved successfully
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          description: Invalid credential
        '403':
          description: Caller lacks read permission
        '404':
          description: Order not found or hidden

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    CreateOrder:
      type: object
      required: [customerId, items]
      properties:
        customerId:
          type: string
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            type: object
            required: [sku, quantity]
            properties:
              sku:
                type: string
              quantity:
                type: integer
                minimum: 1
    Order:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [pending, confirmed, cancelled]
        totalAmountMinor:
          type: integer
          minimum: 0
    Problem:
      type: object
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
        instance:
          type: string
          format: uri-reference
~~~

Addresses and IDs are **illustrative**, not live endpoints. `bearerFormat: JWT` is a token format hint and **does not define token issuance flows, audience, scopes, or access permissions**. Clients need separate security documentation to successfully make requests.

### From Structured Definitions to Tooling

Appropriate tools can read the document to:

- Display `POST /v1/orders` alongside its request model.
- Show that `items[].quantity` has `minimum: 1`.
- List response codes, media types, and examples.
- Generate the `createOrder(...)` method or data models for an SDK.
- Create sample requests or mock responses.
- Detect differences if `status` gains a new enum value.
- Generate starter tests for schema validation.

This **does not prove that the live server returns valid JSON, enforces the right scopes, or implements idempotency**. Tooling must be paired with executable tests.

## 8. A Specification Is a Declaration, Not a Runtime Controller

An OpenAPI document may declare:

~~~yaml
responses:
  '201':
    description: Order was created
~~~

Yet the real server might always return `200`, or an unlisted gateway error might return `504`. A specification might declare:

~~~yaml
maxLength: 128
~~~

while the handler does not check length, or the database silently truncates values. `securitySchemes` might state bearer authentication, while the backend fails to enforce tenant-level permissions.

**A syntactically valid specification ≠ a contract-compliant implementation.**

### Three Layers That Must Align

~~~mermaid
flowchart LR
    S["Spec: declaration"] --> T["Tests: verification"]
    T --> I["Implementation: actual behavior"]
    I --> O["Observability: operational behavior"]
    O --> S
~~~

- **Specification validity:** the document parses and satisfies the format's rules.
- **Contract conformance:** the live server and clients comply with the verifiable parts.
- **Business correctness:** side effects and business rules are accurate, even under network failures.
- **Operational reliability:** latency, retries, quotas, and security match what is published.

A schema test checks the response body, but it cannot prove an order is not duplicated after a timeout. Such semantics require contract tests and dedicated documentation.

## 9. JSON Schema Expresses Data Types, but Know Its Limits

A request schema:

~~~json
{
  "type": "object",
  "required": ["customerId", "items"],
  "properties": {
    "customerId": {"type": "string", "minLength": 1},
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["sku", "quantity"],
        "properties": {
          "sku": {"type": "string", "minLength": 1},
          "quantity": {"type": "integer", "minimum": 1}
        }
      }
    }
  }
}
~~~

A suitable validator can catch `quantity=-1` or missing `items`. However, it cannot know on its own:

- Does the SKU exist and belong to the right tenant?
- Is there enough inventory to confirm?
- Is the order being duplicated by a retry?
- Do prices and taxes follow business policy?
- Is the caller permitted to use that `customerId`?
- When the deadline expires, did the commit already occur?

**Structural validation is necessary but insufficient.** Do not put business invariants into a field description and assume JSON Schema will enforce them.

### `required`, `null`, and `default` Are Not the Same

In an object schema, `required` means the field **must be present**; it does not automatically forbid `null` if the type allows null. Conversely, a field can be non-required yet still must match its type when present.

~~~yaml
type: object
required: [id]
properties:
  id:
    type: string
  deliveryNote:
    type: [string, "null"]
    default: null
~~~

In JSON Schema/OpenAPI, `default` is an annotation/hint for consumers and tooling in many cases; **it does not guarantee the server or validator will insert the value** when the field is absent. Documentation must clarify how the server handles omitted values.

### Data Types and Syntax Are Insufficient for Semantics

`totalAmountMinor: integer` does not specify the currency unit, currency type, rounding rules, or whether discounts have been subtracted. Semantic descriptions and usually business examples/guides are required.
## 10. A Good API Reference Is Not Necessarily a Good Quickstart

API references generated from a specification are usually organized by operation:

~~~text
Orders
  POST /v1/orders
  GET /v1/orders/{orderId}
  GET /v1/orders
Security
  bearerAuth
Schemas
  CreateOrder
  Order
  Problem
~~~

This structure works when the reader **already knows which endpoint to look up**. However, a newcomer trying to "create their first order" usually needs a step-by-step sequence:

~~~text
1. Register for the test environment
2. Obtain credentials and a token with the right scope
3. Configure the base URL
4. Prepare test customer/SKU data
5. Send POST with an idempotency key
6. Read the returned Location/ID
7. Call GET to verify the status
8. Know what to do if an error occurs or connection drops
~~~

A quickstart should take the reader **from zero to a verified result**, stating prerequisites and providing a response they can compare against.

### Bidirectional Structure Should Link Together

- The "Create your first order" guide links to the **`createOrder` API reference**.
- The `POST /v1/orders` API reference links back to the **Create-order guide**.
- Guides use exact field names and error codes from the spec; avoid defining parallel schemas manually.
- Error pages link to **Troubleshooting** and retry/reconciliation policies.
- Security pages link to the scope model in the API reference.

When well organized, newcomers find a path forward, experienced users find exact details, and operators find incident handling steps.

## 11. Quickstart Example: Making the First API Call

This is an educational example for a hypothetical sandbox; `api.example.com` and credentials are not live public services.

### Step 1 — Prepare the Environment

Prerequisites the guide must publish:

| Item | Example value |
| --- | --- |
| Test base URL | `https://sandbox-api.example.com` |
| Production base URL | `https://api.example.com` |
| Authentication | OAuth 2.0 bearer access token, per provider-supported flow |
| Scope to create orders | `orders:create` |
| Media type | `application/json` |
| Prerequisites | Valid test customer ID and SKU |
| Support channel | Developer support per provider policy |

Do not include real client secrets, refresh tokens, or access tokens in documentation examples. For any OAuth flow, describe **specifically how to issue/exchange tokens**, rather than just writing "use OAuth 2.0."

### Step 2 — Send the Request

~~~bash
curl --request POST \
  "https://sandbox-api.example.com/v1/orders" \
  --header "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Accept: application/json" \
  --header "Idempotency-Key: demo-create-order-001" \
  --data '{
    "customerId": "cus_104",
    "items": [
      {"sku": "SKU-A", "quantity": 2}
    ]
  }'
~~~

`YOUR_ACCESS_TOKEN` is a placeholder; replace it with an actual issued test credential. Never put tokens in commits, public screenshots, or support tickets. In production applications, manage tokens using appropriate secret storage and security lifecycles.

### Step 3 — Receive the Result

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_517
Content-Type: application/json

{
  "id": "ord_517",
  "status": "pending",
  "totalAmountMinor": 350000
}
~~~

The guide needs to explain:

- `201 Created` means the order resource has been created.
- `Location` points to the new resource **per this example contract**.
- `status=pending` is a business status and does not negate the success of `201`.
- `totalAmountMinor` uses minor currency units; currency and rounding rules must be specified where applicable in the domain.
- `Idempotency-Key` must be preserved when retrying **the same order-creation intent**, and not reused arbitrarily for different orders.

### Step 4 — Verify the Result

~~~bash
curl --request GET \
  "https://sandbox-api.example.com/v1/orders/ord_517" \
  --header "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  --header "Accept: application/json"
~~~

If `404` is returned, do not assume the order was deleted without knowing the consistency model, permissions, and resource-hiding behavior. Operational docs must define **synchronization timing, lookup procedures, and error codes**.

### A Useful Quickstart Also Needs

- Prerequisites for account/scopes, test data, and environment.
- Reproducible request **and** actual response examples.
- An independent verification step.
- A short "common errors" section for `401`, `403`, `422`, and `429`.
- Links to the full reference and timeout/retry guides.
- Notes on sandbox limits and avoiding real sensitive data unless permitted.

## 12. Security Documentation Must Go Beyond Security Scheme Names

OpenAPI can declare:

~~~yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
~~~

This tells tooling how to **place the credential in a request**, which is not enough for customers to obtain and protect tokens.

Human-oriented documentation must clarify:

1. **Who is granted access?** Applications, end users, service accounts, or workload identities.
2. **Which flow?** Authorization code, client credentials, or another method per integration type.
3. **Where is the token valid?** Audience/resource, environment, and permitted APIs.
4. **Permission boundaries?** How scopes, roles, and object/tenant authorization differ.
5. **Lifetimes?** Access-token expiration, renewal, and revocation.
6. **Storage?** Secret vaults, rotation, and never logging or committing credentials.
7. **On failure?** How `401` differs from `403`; do not retry invalid credentials indefinitely.
8. **Test environments?** Whether test and production credentials are isolated.
9. **Multi-tenant partners?** Which tenant resources a token can access; how cross-tenant access is restricted.
10. **High-risk scenarios?** Webhook signatures, replay protection, mTLS, or IP policies if applicable.

### `401` and `403` Are More Than Two Rows in a Responses Table

If an API returns `401 Unauthorized` due to an expired token, the SDK can reacquire a token via the permitted flow and retry **within the deadline**. If it returns `403 Forbidden` because `orders:create` is missing or access to the customer ID is denied, repeating the request with the same token will not help.

A guide that merely says "401/403: authentication error" can mislead integrators into debugging the wrong root cause or triggering retry storms.

## 13. Error Documentation Must Explain Remediation, Not Just List HTTP Codes

A specification can publish:

~~~yaml
responses:
  '400':
    description: Invalid request
  '401':
    description: Invalid credential
  '403':
    description: Unauthorized access
  '409':
    description: Conflict
  '429':
    description: Rate limit exceeded
  '503':
    description: Service temporarily overloaded
~~~

A status table does not answer "what should the client do next?" An error guide must connect **HTTP status, error code, cause, retryability, and business impact**.

| HTTP status / error | Example cause | Typical action |
| --- | --- | --- |
| `400 Bad Request` | Malformed JSON syntax | Fix payload; do not blindly retry |
| `401 Unauthorized` | Missing/expired token | Obtain valid credential via auth flow |
| `403 Forbidden` | Caller lacks scope or object permission | Check authorization; do not burst-retry |
| `404 Not Found` | Resource missing or hidden | Verify ID/scope and contract |
| `409 Conflict` | State disallows operation or idempotency conflict | Reconcile state before proceeding |
| `412 Precondition Failed` | `If-Match`/ETag mismatch | Re-read resource and resolve conflict |
| `422 Unprocessable Content` | Valid structure but failed business validation | Fix data per field errors |
| `429 Too Many Requests` | Quota/rate exceeded | Throttle and honor `Retry-After` |
| `503 Service Unavailable` | Temporary overload/maintenance | Bounded retry if safe |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream | Outcome may be uncertain for writes |
| Transport timeout | No HTTP response received | Do not assign a status; reconcile if side effects exist |

**HTTP codes must reflect the real cause** and what the client can act on. A `504` after `POST` does not prove the order was not created.

### Problem Details Example

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-Id: req_82b

{
  "type": "https://api.example.com/problems/idempotency-conflict",
  "title": "Idempotency key is bound to a different request",
  "status": 409,
  "detail": "Cannot reuse the same key for different request content.",
  "requestId": "req_82b"
}
~~~

Members `type`, `title`, `status`, and `detail` belong to the Problem Details model, while `requestId` is an illustrative extension. Never include secrets, stack traces, or other tenants' data in error payloads. Documentation must state **which fields are stable for machine processing** and which are solely for human explanation.

## 14. Retries and Idempotency: An Example Where Guides Are Indispensable

When a client sends `POST /v1/orders`:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Orders API
    participant D as Database
    C->>G: POST /orders + Idempotency-Key K
    G->>S: Forward
    S->>D: Create order + COMMIT
    D-->>S: Commit succeeded
    Note over G: Gateway times out waiting for upstream
    G-->>C: 504 Gateway Timeout
    C->>G: Retry with same K/payload per contract
    G->>S: Idempotency lookup
    S-->>G: Result of original intent
    G-->>C: Reconciled status
~~~

To the client, `504` looks like a failure. Yet the DB may have already committed. Declaring `Idempotency-Key: string`, `504`, or `409` in the spec **does not fully describe the rules**.

Documentation must answer:

- **Intent identification:** is the key scoped by request, resource, principal, tenant, or operation?
- **Same key + same payload:** does the provider return the old response, resource ID, or processing status?
- **Same key + different payload:** error code and remediation.
- **TTL:** how long are idempotency results retained?
- **Concurrent requests:** how are two simultaneous POSTs with the same key handled?
- **Downstream side effects:** do payment/inventory operations share duplicate protection?
- **Unknown outcome:** which endpoint should the client query when no response arrives?
- **Retry budget:** how many retries, how are deadlines and backoff calculated?
- **Classification:** read GETs retry differently from side-effecting POSTs.

### Specification and Guide Share Responsibility

| Machine-readable | Human-readable |
| --- | --- |
| `Idempotency-Key` is a required header of type string | When to generate a new key vs reuse |
| `409` has an error response schema | Why key conflicts happen and how to reconcile |
| `504` may occur at the gateway | Why timeout does not guarantee rollback |
| Response includes `id`/`Location` | Workflow to query status and verify the order |
| `Retry-After` if defined in the response | Respecting rate limits, jitter, and total deadline |

**If the provider only supplies an OpenAPI file, consumers have to guess these rules**—unacceptable for an integration API with side effects.

## 15. Workflow Documentation: Connecting Operations into a Business Journey

An individual endpoint can be valid yet invoked in the wrong order.

Example workflow for creating and confirming an order:

~~~mermaid
flowchart TD
    A["Obtain credential + scope"] --> B["POST /orders"]
    B --> C{"Response verified?"}
    C -->|"Yes"| D["GET /orders/{id}"]
    C -->|"No/timeout"| E["Idempotency lookup / reconcile"]
    E --> D
    D --> F{"Which status is the order in?"}
    F -->|"pending"| G["POST confirmations per permissions"]
    F -->|"confirmed"| H["Do not confirm again"]
    F -->|"cancelled"| I["Handle terminal state"]
    G --> J["Monitor business outcome"]
~~~

The specification tells tools what each endpoint accepts and returns. Guides tell readers:

- Calling order and preconditions.
- When to stop.
- Which operations can be repeated.
- Which errors or states require manual review.
- Which permissions are needed at each step.
- Whether transactions, sagas, or compensation are needed.

### Avoid Writing Guides That Merely Copy the Reference

An "Order Creation Guide" that just copies request parameter tables and response schemas does not actually guide anyone. It should include **goal, prerequisites, steps, expected results, deviation scenarios, and next actions**.

## 16. Asynchronous Tasks Need Both Job Schemas and Lifecycle Guides

A report export API might expose:

~~~text
POST /v1/export-jobs
GET  /v1/export-jobs/{jobId}
GET  /v1/export-jobs/{jobId}/result
~~~

The specification describes the request, `202 Accepted`, the job representation, and the file result. Documentation must also state:

- `202` only confirms **acceptance of the job**, not completion.
- Which statuses are **non-terminal** vs **terminal**.
- When the client should poll, and whether there is a minimum or suggested interval.
- How to handle `429` and `503` while polling.
- **Client wait deadline**, **job completion deadline**, and **result TTL** are distinct.
- `GET status 200` can return a body with `status=failed`: an HTTP read succeeding does not mean the job succeeded.
- Once a job is `succeeded`, is the result guaranteed to be downloadable immediately?
- How signed URLs, access permissions, and file expiration work.

### Status Example

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "job_901",
  "status": "running",
  "progress": {
    "phase": "aggregating",
    "completedUnits": 640,
    "totalUnits": 1000
  },
  "polling": {
    "suggestedIntervalMs": 5000
  }
}
~~~

`polling.suggestedIntervalMs` is **application-specific metadata**, not a standard HTTP field. Guides need to explain how this hint applies, as well as what to do if the field is absent or a new status is received.

## 17. Webhook Documentation: Event Format Alone Is Not Enough

An event envelope:

~~~json
{
  "eventId": "evt_00121",
  "eventType": "order.paid",
  "resourceId": "ord_517",
  "resourceVersion": 12,
  "occurredAt": "2026-11-27T08:59:58Z"
}
~~~

A machine-readable event specification can describe fields, types, and examples. Human-oriented guides still must explain:

1. How subscriptions are created and verified.
2. Which signature headers the provider sends on callback `POST`s.
3. How to compute and verify signatures **over the raw body** using the published algorithm.
4. How signing keys/tokens are rotated.
5. Whether a `2xx` acknowledgment means durable receipt or completed business processing.
6. Retry windows, backoff, `Retry-After`, DLQ, and replay policies.
7. Whether events can be delivered redundantly or out of order.
8. How consumers use `eventId`/`resourceVersion` to avoid duplicate side effects.
9. Which API to query/reconcile if events are lost past retention.
10. Whether payloads contain PII and what retention limits apply.

### Do Not Use Unsigned Webhook Examples as Production Guides

A minimal illustrative request may omit some headers to focus on the schema, but a production quickstart must include **the real verification flow**. Distinguish a "payload example" from a "secure delivery walkthrough."

## 18. Collection Query Docs Must Explain Pagination

A specification can declare:

~~~yaml
parameters:
  - in: query
    name: limit
    schema:
      type: integer
      minimum: 1
      maximum: 100
  - in: query
    name: cursor
    schema:
      type: string
~~~

Yet consumers also need to know:

- What is the default `limit`?
- Can the server return fewer items than `limit` even when more data remains?
- Does the opaque cursor expire?
- Is the cursor bound to sort, filter, or tenant?
- When records are added or deleted concurrently, what level of ordering and completeness is guaranteed?
- Should iteration stop when `nextCursor=null` or when `hasMore=false`?
- Can a page be empty yet still have `hasMore=true`?
- Can duplicate records appear across pages?
- When exact synchronization is needed, is there a separate snapshot or change feed?

A guide should show examples from **the first page to the last page**, not just a single line saying "use cursor to paginate."

### Two-Page Example

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    {"id":"ord_517"},
    {"id":"ord_518"}
  ],
  "nextCursor": "opaque_page_2",
  "hasMore": true
}
~~~

The client sends `cursor=opaque_page_2` next while keeping the same filter, sort, and scope per the contract. Do not treat the cursor value as an index to increment; it is a server-defined continuation token.

## 19. Accurate Reference Docs Need Error Examples, Not Just Happy Paths

A test request may be invalid:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Authorization: Bearer <redacted-token>

{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-A","quantity":0}]
}
~~~

Response:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/validation-error",
  "title": "One or more fields are invalid",
  "status": 422,
  "errors": [
    {
      "pointer": "/items/0/quantity",
      "code": "MUST_BE_POSITIVE"
    }
  ]
}
~~~

`errors` is an illustrative extension, not a mandatory field of Problem Details. Tools can tell the schema specifies `minimum: 1`, but the guide should explain:

- Which syntax `pointer` uses; how clients map it to form fields?
- Is `MUST_BE_POSITIVE` stable for machine handling?
- Should the user fix input or is the service failing?
- Can the exact same body be retried?
- Do error responses redact sensitive data?

### "Copy-Paste to Run" Has Limits

Do not only provide successful examples with ideal values; add common cases like missing credentials, invalid scopes, conflicts, rate limits, and timeouts. At the same time, do not cram everything into the initial quickstart: link out to the error guide as needed.

## 20. Multiple Reader Audiences Need Multiple Paths, Not Conflicting Data Sources

Documentation readers may include:

| Role | What they look for first | What they dive into |
| --- | --- | --- |
| New integrator developer | Quickstart and sandbox | Endpoints, requests, responses |
| SDK developer | OpenAPI/schemas, version compatibility | Error mapping, pagination, auth |
| Architect | Workflows, async/webhook models | Reliability, idempotency, boundaries |
| QA automation | Contract/API reference | Example fixtures, negative tests |
| Security reviewer | Auth, scopes, data classification | Object-level auth, token/secret handling |
| SRE/operator | Errors, quotas, latency | Retries/timeouts, tracing, incident runbooks |
| Business partner | Use cases, integration prerequisites | SLAs, migration, support process |

You do not need seven independent sets of schemas. Instead, **one structured contract source**, goal-oriented guides, and well-placed links reduce maintenance overhead.

### Consistent Messaging

If OpenAPI states `quantity.minimum=1`, the quickstart must not send `quantity=0` as a success example. If a guide tells clients to retry POST with the old key, the schema must declare the corresponding header, and the backend must genuinely enforce that rule.
## 21. Design-First: Describing the Contract Before Writing Handlers

**Design-first** is the practice where a team defines and reviews the API contract before implementing the backend.

~~~mermaid
flowchart TD
    A["Integration requirements"] --> B["Design resources and workflows"]
    B --> C["OpenAPI + examples + draft guides"]
    C --> D["Review with consumers / security / SRE"]
    D --> E["Mock or prototype"]
    E --> F["Implement server + SDK"]
    F --> G["Contract tests + E2E tests"]
    G --> H["Publish with release"]
~~~

### Benefits

- Frontend, backend, and partners align on interfaces before code hardens.
- Missing request fields, awkward URIs, and unclear errors are caught early.
- SDKs/mocks and tests can start from the draft contract.
- Security reviewers evaluate auth/scopes and sensitive data early.
- Breaking changes are identified before many consumers depend on them.

### Limitations

- An approved spec can still be hard to implement under real SLOs or transactions.
- Mock examples can overlook errors and boundary states.
- If code diverges from the spec, design-first creates a false sense of security.
- Reviewing schemas alone cannot capture the entire business domain.

**Design-first is not just writing YAML first.** Documentation must be tied to implementation, contract tests, and guides.

## 22. Code-First: Extracting Specifications from Code and Annotations

**Code-first** extracts routes, controllers, DTOs, and framework annotations to generate OpenAPI:

~~~text
Controller + DTO + annotations
    ↓
OpenAPI generator
    ↓
API reference / client generation / checks
~~~

### Strengths

- Reduces manual re-entry of data types and field names.
- Easy to regenerate specs continuously in builds and CI.
- When configured properly, the spec can reflect many real code details.
- Useful for standardizing an existing API.

### What Generators Often Do Not Know

- Which currency unit `totalAmountMinor` uses.
- Which reuse of `Idempotency-Key` triggers `409`.
- Why `504` does not prove the order failed to commit.
- Tenant- and object-level authorization guarantees at the business layer.
- Retry windows and webhook event ordering.
- Job deadlines, result TTLs, and reconciliation paths.
- SLOs, rate limits, and gateway-generated responses.
- Why endpoint A should be called before endpoint B.

Generators can also miss middleware or emit `nullable/required` attributes that do not match runtime behavior. Therefore, **code-first does not automatically produce complete integration documentation**.

## 23. Hybrid Models and the Question "Where Is the Source of Truth?"

A team might:

- Design the primary contract in OpenAPI first.
- Generate server interfaces or client types from parts of the contract.
- Extract runtime annotations to compare against the approved spec.
- Write business workflows in separate guides.
- Validate examples and test behavior in a sandbox.
- Version-control the spec, SDK, and guides together for each release.

The key question is not who writes YAML first, but:

> **Who has authority over field names and types, who decides semantics, and what raises an alert when code, spec, and docs diverge?**

| Component | Governance source to define | Verification method |
| --- | --- | --- |
| Path/method/parameters | Approved API contract | Route tests + OpenAPI diff |
| Types, required, nullability | Approved schema | Request/response conformance |
| State transitions | Business contract | Scenario + invariant tests |
| Authentication/scopes | Security policy + spec | Authn/authz tests |
| Gateway limits | Edge config + docs policy | End-to-end probes |
| Client SDK behavior | SDK release + contract | Compatibility tests |
| Onboarding workflow | Curated guide | Quickstart sandbox test |
| Migration/version | Release policy | Consumer coverage + notices |

Never allow two places to independently modify `required` or redefine HTTP statuses and hope everyone stays in sync.

## 24. Documentation Must Be Versioned and Traceable

A release workflow:

~~~text
Contract revision
  ↔ backend implementation revision
  ↔ SDK / test fixture revision
  ↔ API reference revision
  ↔ human guides / changelog revision
~~~

Everything does not have to live in one repository, but **it must be traceable** which specifications, SDKs, and guides correspond to a released API version.

A pull request changing an API should explain:

- Which schemas or operations changed?
- Which consumers or versions are impacted?
- Is old behavior preserved when fields are omitted?
- Did errors, auth, rate limits, or performance change?
- Were examples, quickstarts, and migration guides updated?
- In what order are backend, gateway, event consumers, SDK, and docs rolled out?
- Can changes be rolled back safely, including newly created data?

### Distinguishing Specification Format Version from API Contract Version

~~~yaml
openapi: 3.1.0
info:
  version: 1.2.0
~~~

`openapi` is the format version tooling must parse; `info.version` is the documentation/contract version published by the provider. It does not inherently match the URL `/v1`, SDK package name, or backend build number.

## 25. Automated CI Checks: Complementary Layers

An illustrative pipeline:

~~~mermaid
flowchart TD
    A["Pull request: spec/docs/code"] --> B["Parse and validate OpenAPI"]
    B --> C["Lint conventions and completeness"]
    C --> D["Compare against published contract"]
    D --> E["Validate JSON/HTTP examples"]
    E --> F["Generate preview reference + SDK smoke build"]
    F --> G["Provider contract tests"]
    G --> H["Consumer compatibility tests"]
    H --> I["Guide smoke test + links"]
    I --> J["Review + publish"]
~~~

| Check | Helps detect | Does not prove on its own |
| --- | --- | --- |
| Parser/validator | OpenAPI syntax and structure | Correct backend behavior |
| Linter | Missing `operationId`, descriptions, security metadata | Correct business semantics |
| Contract diff | Risks of changed fields/routes/statuses | That all old clients still work |
| Example validation | Sample payloads match schema | That examples work with real accounts |
| Mock | Client uses basic structure properly | Auth, persistence, and side effects |
| Provider test | Tested runtime parts match contract | All complex workflows are correct |
| Consumer test | Participating consumers' needs remain met | Unknown consumers are unaffected |
| E2E sandbox | Basic steps are callable | Production SLOs always hold |
| Link/style check | Broken links, anchors, formatting | Content is free of contradictions |

Automation catches errors that **can be defined and measured**, while expert review checks semantics and proper usage.

### Linting Is Not Validation

A spec can be valid with an operation named `doStuff` and a description of `200 OK`, yet produce poor reference docs. Organizational linters can enforce unique `operationId`s, field descriptions, security metadata, errors, examples, and consistent naming.

However, do not enforce rigid rules like "every POST has an Idempotency-Key" or "every operation returns 201": review rules must match **each operation's semantics**.
## 26. Contract Testing: Does the Live Runtime Obey the Specification?

The spec declares:

~~~yaml
quantity:
  type: integer
  minimum: 1
~~~

Yet the server might accept `quantity=0` and create an order normally. A provider contract test catches this discrepancy if it invokes the real handler/backend in a proper test environment.

Test layers can include:

1. **Request validation:** required fields, types, enums, lengths, media types.
2. **Response conformance:** status, headers, body against schema.
3. **Authentication:** enforces proper credentials, distinguishes `401`/`403`.
4. **Object authorization:** prevents reading/writing another tenant's resources.
5. **Errors:** `Problem Details` or stable error schemas, no leaked secrets.
6. **Idempotency:** same POST intent does not create two resources.
7. **Caching:** ETag/`304`, `Cache-Control`, `Vary` per contract.
8. **Async:** `202`, status resource, and terminal outcomes.
9. **Quotas/limits:** `429`, payload size, page size, timeouts.
10. **Versioning:** old clients keep working within the supported window.

### Endpoint Testing Pseudocode

~~~python
def test_create_order_contract(api):
    data = {
        "customerId": "cus_104",
        "items": [{"sku": "SKU-A", "quantity": 2}]
    }
    headers = {"Idempotency-Key": "contract-test-001"}

    first = api.post("/v1/orders", json=data, headers=headers)
    assert first.status_code == 201
    assert first.headers.get("Location")
    assert isinstance(first.json()["id"], str)

    repeated = api.post("/v1/orders", json=data, headers=headers)

    # The specific contract must state which status the repeat response returns.
    assert repeated.json()["id"] == first.json()["id"]
~~~

The example assumes `api` is a test client fixture and cannot run standalone as production code. Do not assume replays always return `201` or that every provider returns identical response bytes.

### Schema Tests Do Not Cover All Business Invariants

An API can return a valid body yet create two orders on timeout/retry, or fail to deduct inventory properly. Business and state tests are required—not just JSON type assertions.

## 27. Consumer-Driven Tests Catch What Spec Diffs Miss

An API serves diverse consumers:

| Consumer | Practical dependency |
| --- | --- |
| Legacy mobile SDK | Strict JSON deserializer |
| ERP adapter | Only forwards known fields |
| Admin app | Switches state using a closed enum |
| Webhook receiver | Rejects unknown event types |
| Data pipeline | Automatically stores every returned field |
| Partner batch | Uses pagination/cursors over many hours |

The provider adds `fulfillmentChannel` to a response. OpenAPI diff reports an **optional property added**, yet an old SDK rejects unknown properties. **Consumer-driven contract tests** exercise the actual consumer or an equivalent build against the new payload.

Consumer tests do not cover unknown external consumers. Maintain partner/SDK inventories, support policies, and migration paths when real dependencies are discovered.

### A Misconception to Avoid

Having a consumer test does not mean the provider must preserve every out-of-contract quirk forever. Tests reveal real interactions; engineering decides **whether to commit to supporting it or announce deprecation/versioning**.

## 28. Generating SDKs from Specifications: Effort-Saving, Not Self-Sufficient

A tool can generate:

~~~text
OrdersApi.createOrder(...)
OrdersApi.getOrder(...)
CreateOrder
Order
Problem
~~~

Depending on the language, configuration, and generator version, open questions remain:

- Does `operationId` yield clear method names?
- How are unknown enums/fields handled?
- Are optional and nullable represented properly?
- Where are auth tokens issued, refreshed, rotated, and stored?
- How do transport errors differ from HTTP errors?
- Are total deadlines and per-attempt timeouts enforced?
- Will it accidentally auto-retry side-effecting POSTs?
- How is `Retry-After` handled?
- Does pagination iterate cleanly following cursor rules?
- Does streaming buffer the entire body into RAM?
- Can the SDK work with the previous server version during rolling deploys?
- Could logs leak tokens or signed URLs?

**Auto-generated SDKs do not replace the reliability and security layers of a real client.** They need dedicated tests and usage documentation.

### SDK Guides Should Be Action-Oriented

~~~text
Initialize client (base URL, credential)
→ createOrder(payload, idempotency key)
→ handle result or unknown outcome
→ getOrder(id) / reconciliation
→ handle errors, rate limits, deadlines
~~~

Do not merely publish a list of generated classes and call it a quickstart.

## 29. Mocks and Sandboxes Aid Integration, but Distinguish Them Clearly

From a spec, a team can stand up a mock:

~~~text
POST /orders → 201 + fixture
GET /orders/ord_517 → 200 + fixture
~~~

Mocks help build UIs, test serializers, and explore contracts before the backend is ready. However:

- Mocks may always return success even for invalid bodies.
- They do not guarantee transactions, idempotency, or rollback semantics.
- They do not simulate `504` after commit.
- They do not enforce object-level authorization.
- They do not prove rate limits or latency.
- They lack realistic job statuses, webhook retries, and pagination races.
- They create a false impression that "SDK integration is done" once JSON parses.

A sandbox running a simulated backend or isolated environment is more realistic than a mock, yet often differs from production in limits and behavior.

### Documentation Must Point Out Meaningful Differences

| Aspect | Mock | Sandbox | Production |
| --- | --- | --- | --- |
| Data | Static fixtures | Test/synthetic data | Live authorized data |
| Authentication | Possibly simulated | Test tokens | Real policies |
| Side effects | Usually none | Limited or simulated | Real business impact |
| Timing/latency | Simulated | May differ | Real SLO/traffic |
| Webhooks/retries | Often simplified | May differ | Published contract |
| Quotas | Possibly absent | Test limits | Per plan/tenant |

Do not use a mock to claim security or reliability readiness when it does not implement those controls.

## 30. Examples Must Be Verified, Not Just Plausible-Looking

Examples frequently go stale as an API evolves:

- A field was renamed or changed from optional to required.
- A new header became mandatory.
- The sandbox base URL changed.
- Token flows or scopes were updated.
- Response statuses are no longer accurate.
- New enum values are unsupported by fixtures.
- Test data IDs were deleted.
- Links to operations moved.
- Date/timezone examples skew results.

Process for maintaining examples:

1. Store request/response fixtures under version control alongside the contract.
2. Validate JSON/YAML examples against schemas.
3. Run key quickstarts against the sandbox/test environment.
4. Keep real tokens/secrets out of shared commands.
5. Verify status/headers/body and outcome semantics.
6. Render docs previews in PRs.
7. Check links, anchors, code formatting, and version labels.
8. When changing a field, update every guide that uses it in the same release.

### Do Not Run Destructive Production Operations to Verify Docs

Examples like `POST /refunds` or `DELETE /customers` should be tested using sandboxes/fixtures under tight control. A quickstart does not need to issue real payments just to "get a 201 response."

### Avoid Schema-Valid Examples That Are Semantically Ambiguous

`createdFrom=2026-11-01` and `createdTo=2026-11-27` must clarify timezone, inclusive/exclusive boundaries, and pagination interactions, not just state that they are date-formatted strings.

## 31. Documentation Drift: When Pages No Longer Reflect Runtime

**Documentation drift** happens when docs lag behind the live API or when multiple doc sources follow separate release schedules.

Example:

~~~text
OpenAPI: createOrder returns 201
Backend: one branch returns 200
Gateway: returns 504 on upstream timeout
Quickstart: only mentions receiving 201
SDK: treats every non-201 as a failure
~~~

Result: clients may retry, duplicate data, or report false errors even though the server created the order.

### Common Signs of Drift

- Removed endpoints still appear on the portal.
- Spec marks a field required, while the backend accepts it missing.
- Guide cites an old error code that was renamed.
- New SDK released, but docs still use the old constructor.
- Sandbox and production return differing responses.
- Page footer shows a different version than the live URL.
- Security scopes in guides differ from gateway configuration.
- Changelog lists a breaking change without a migration guide.

### How to Detect It

- Generate API reference from an approved spec with a clear revision.
- Compare runtime routes/response schemas against the spec in CI.
- Run quickstart smoke tests.
- Check links and code samples.
- Track docs-related support tickets.
- Review docs in the same PR/release as API code changes.
- Assign owners to page groups and schedule periodic audits.

**Drift cannot be fixed with a single "Regenerate docs" button** if the missing pieces are outdated business semantics, auth policies, or workflow guides.

## 32. Versioning and Migration Guides: Documentation for Transitions

When an API moves from v1 to v2, integrators need to know:

- When is the new version available?
- Until when is the old version supported?
- Which endpoints/fields changed or were deprecated?
- How must client code change?
- Are there incompatible changes in errors or statuses?
- Which sandbox supports early testing?
- Must SDKs, credentials, or webhook subscriptions be upgraded?
- Can both versions run in parallel during a transition window?
- On rollback, are clients or orders created on the new version affected?

### Changelog, Release Notes, and Migration Guides Differ

| Artifact | Role |
| --- | --- |
| **Changelog** | Lists changes between releases |
| **Release notes** | Highlights impact, timing, and key updates |
| **Migration guide** | Concrete instructions from old API/SDK to new |
| **Deprecation policy** | Notification process and support timelines |
| **Versioned reference** | Exact fields/endpoints for the version in use |

A good migration guide includes **before/after examples** and explains how to handle missing values, new statuses, or changed legacy behavior.

~~~text
v1: GET /v1/orders/{id}
v2: GET /v2/orders/{id}
Migration:
  - field orderTotal renamed to totalAmountMinor
  - amount switched to minor units (if this is an actual change)
  - status enum adds value on_hold
  - client must implement an unknown-status fallback
~~~

This illustrates a **breaking change** that must not be pushed into v1 without a compatibility strategy. A one-line changelog saying "v2 released" is insufficient for safe consumer migration.
## 33. Information Architecture of a Usable Developer Portal

A portal can hold vast amounts of content yet remain hard to navigate without proper structure. Organize it around **reader journeys** and **exact lookup**.

Example:

~~~text
Developer Portal
├─ Overview
│  ├─ What the API does / business limits
│  ├─ Environments and access prerequisites
│  └─ Integration models
├─ Getting Started
│  ├─ Register sandbox / issue credentials
│  ├─ Make your first request
│  └─ Verify the result
├─ Guides
│  ├─ Authentication and authorization
│  ├─ Create → Confirm → Read order
│  ├─ Pagination / filtering
│  ├─ Errors, retries, idempotency
│  ├─ Async jobs / webhooks
│  └─ Security / limits / observability
├─ API Reference (generated from approved spec)
│  ├─ Orders
│  ├─ Jobs
│  └─ Events/Webhooks
├─ SDKs & Examples
├─ Versions, Changelog & Migrations
└─ Troubleshooting, Status & Support
~~~

Navigation should satisfy two search styles:

- **By goal:** "How do I export a report of 100,000 orders?" → workflow guide.
- **By detail:** "What is the minimum for `quantity`?" → API reference/schema.

### Presentation Principles

1. Quickstarts should not force readers through the entire OpenAPI spec first.
2. Reference docs should be searchable by `operationId`, path, HTTP method, field, and error code.
3. Every guide links to the corresponding operations/schemas in the reference.
4. Versioned pages clearly display which contract the reader is viewing.
5. Examples are easy to copy, always use placeholders, and contain no real secrets.
6. Error docs link to troubleshooting, retry, and security guides.
7. Answers to "when should I use this endpoint?" are not buried inside hundred-line descriptions.
8. Partner pages clearly list environments, support channels, and escalation paths.

### Do Not Mix Reference and Guides into One Endless Scroll

The API reference should have a dedicated space for full schemas. Guides should stay concise, goal-focused, and link to the reference rather than duplicating every field. For deep dives, split into dedicated articles and cross-link them.

## 34. Documentation Detail Should Match Integration Risk

Not every operation needs dozens of pages. A public read-only GET may only need a reference entry and a basic example. A POST that charges payments or a multi-tenant webhook needs far deeper guides.

| Operation characteristic | Why documentation needs increase |
| --- | --- |
| Irreversible side effects | Must document retries, idempotency, unknown outcomes |
| Personal/financial data | Needs field-level auth, retention, auditing |
| Multi-state workflows | Needs state machine, terminal/error outcomes |
| Long processing times | Needs timeouts, deadlines, polling, job result TTLs |
| External system interactions | Needs consistency, ordering, delivery/replay semantics |
| Multiple consumer/SDK versions | Needs compatibility, migration, fallbacks |
| Caching or pagination | Needs consistency semantics and cursor rules |
| Strict SLAs/quotas | Needs rate limits, backpressure, retry policies |

### A Guide Page Differs from a Reference Page

For `GET /v1/currencies`, a reference page may cover the essentials. For `POST /v1/payments`, even with a short schema, the guide **must not omit** side effects, reconciliation, and retry bounds.

Principle: **prioritize documenting decisions where consumer mistakes cause severe consequences.**

## 35. Security and Privacy in API Documentation

An OpenAPI document can accidentally leak sensitive details if auto-published without review:

- Internal-only endpoints and hostnames in `servers`.
- Examples containing real access tokens, refresh tokens, or API keys.
- Real personal data in sample payloads.
- Error descriptions exposing stack traces or infrastructure names.
- Internal operations mistakenly tagged under public tags.
- Overly broad scopes recommended in quickstarts unnecessarily.
- Signed URLs and webhook secrets in logs or examples.

### Pre-Publication Safeguards

1. Separate **public contracts** from **internal-only contracts** via access control, not just CSS hiding.
2. Use fictional test data, clear placeholders, and secret scanning.
3. Review field classifications and example scope.
4. Document exact auth flows/scopes; never recommend maximum-privilege tokens.
5. Describe TLS, webhook signing, and secret rotation accurately as implemented.
6. Never include internal hosts, SQL, or stack traces in public Problem Details examples.
7. Use dedicated sandbox credentials; never suggest hardcoding tokens.
8. When generating SDKs/docs, verify build artifacts contain no secrets.
9. Audit access controls on developer portals or private partner docs.
10. Maintain a process to update security guidance when policies change.

### An Easily Overlooked Point: Copy Commands and Shell History

Example cURL commands with `YOUR_ACCESS_TOKEN` aid understanding. Production docs should recommend environment-appropriate secret management rather than encouraging real credentials in URLs, commits, or synced terminal histories. Copyable examples must never compromise safety.

## 36. Case Study: Valid Specification, Yet Partners Still Created Duplicate Orders

**Context:** Orders API exposed `POST /v1/orders` and `GET /v1/orders/{id}`. The backend team wrote a complete OpenAPI spec covering schemas and `201`, `409`, and `504` responses, then auto-generated the API reference. Partners tested requests successfully in sandbox.

### The Incident

In production, the network gateway experienced slowness:

~~~mermaid
sequenceDiagram
    participant P as Partner Client
    participant G as Gateway
    participant O as Orders Service
    participant D as Orders DB
    P->>G: POST /orders
    G->>O: Forward
    O->>D: INSERT + COMMIT order 517
    D-->>O: Commit succeeded
    Note over G: Gateway times out waiting for upstream
    G-->>P: 504 Gateway Timeout
    P->>G: Retry POST as a new request
    G->>O: Forward second attempt
    O->>D: INSERT + COMMIT order 518
    D-->>O: Commit succeeded
    O-->>P: 201 Created order 518
~~~

The partner interpreted `504` as "order not created" because the API reference merely listed statuses with **no guidance on unknown outcomes**. The backend also lacked idempotency enforcement for the operation, causing duplicates.

### Why Updating Only OpenAPI Is Insufficient

If an `Idempotency-Key` header is added to the spec without backend implementation:

- Clients may send the key while the server ignores it.
- Generated SDKs add the parameter without preventing duplicates.
- Schema tests still pass.
- Actual runtime behavior fails the contract.

### Multi-Layer Remediation

1. **Behavior:** backend stores and checks idempotency by scope/key/payload, with atomic handling and explicit TTL.
2. **Machine-readable:** OpenAPI declares the header, responses, and related error/lookup schemas.
3. **Human guide:** instructs reusing the same key for the same intent, reconciling after timeouts, and bounding retries.
4. **SDK:** exposes APIs for callers to supply keys and handles transport timeouts without fabricating HTTP `504` when no response arrived.
5. **Tests:** simulate commit-before-gateway-timeout, retry with the same key, and assert only one order exists.
6. **Observability:** correlate request ID, order ID, and idempotency key safely, plus track duplicate-prevention metrics.
7. **Release:** update reference, quickstart, and error guides alongside the backend; communicate if previous behavior lacked guarantees.

### Before and After Documentation Comparison

| Before the incident | After the fix |
| --- | --- |
| Spec listed `201/504` without the header | Spec includes `Idempotency-Key` and errors |
| Quickstart showed only the success path | Quickstart includes reconciliation steps |
| SDK retried as a brand-new request | SDK retries with key and deadline |
| CI only validated JSON schema | Contract tests include failure-after-commit |
| `504` was assumed to mean rollback | Guide explicitly explains unknown outcomes |
| Support lacked lookup identifiers | Correlation IDs and support runbooks added |

**Lesson:** Machine-readable specs and human documentation must be connected by **implemented, tested, and maintained behavior**. Neither replaces the other.

## 37. Pre-Release Documentation Review Process

A review should not merely ask "Does OpenAPI build?" Examine three dimensions:

### A. Structured Contract

- Are all public endpoints/methods defined?
- Do request/response media types and statuses match reality?
- Are required/nullable/default semantics expressed accurately?
- Are path/query/header parameters unambiguous?
- Are schemas reused cleanly, `operationId`s unique, and no broken `$ref`s?
- Is auth/security metadata accurately scoped?
- Are examples valid and free of secrets?

### B. Actionable Guides

- Does the quickstart state prerequisites and expected outcomes?
- Is there a workflow from initial request to final outcome?
- Is there retry/timeout/idempotency guidance for write operations?
- Are common errors, troubleshooting, and reference links included?
- Are async/webhook/pagination guides present if the API supports them?
- Is there a clear migration/versioning path?
- Can readers distinguish sandbox, mock, and production?

### C. Verifiable Behavior

- Do provider contract tests run against the real backend in a test environment?
- Have key consumer SDKs been tested with new payloads?
- Have gateway, authz, rate limits, and caching been verified?
- Do cURL examples execute and return expected responses?
- Are links and anchors intact?
- Do any pages reference removed fields or statuses?
- Are metrics and owners in place to handle documentation drift post-release?

Review rigor should be **proportional to risk**, rather than applying the same heavy process to every typo fix.
## 38. Common Misconceptions About Specifications and Integration Documentation

| Misconception | Why it is wrong | Proper approach |
| --- | --- | --- |
| "With OpenAPI, we don't need a quickstart" | Specs do not walk newcomers through auth and workflows | Step-by-step guides with expected outcomes |
| "With a README, we don't need a spec" | Prose cannot reliably drive SDK generation or validation | Structured specification for interfaces |
| "Valid OpenAPI means the API works" | Parsers do not call the backend or verify state | Provider/contract tests |
| "JSON Schema expresses every business rule" | Cannot know tenants, inventory, or idempotency | Business invariant tests and guides |
| "Declaring `securitySchemes` makes it secure" | Does not ensure runtime object/tenant checks | Authn/authz tests and security guides |
| "`bearerFormat: JWT` means tooling issues tokens" | Only a token format hint | Document flows, scopes, and audience |
| "Schema `default` auto-fills inputs" | Not all validators/runtimes apply defaults | Document and implement real defaults |
| "`required` and non-null are the same" | Presence and nullability are distinct concepts | Author schemas accurately for the spec version |
| "A `504` response means all timeouts are 504" | Clients may receive no HTTP response at all | Separate transport error guidance |
| "Having an Idempotency-Key field stops duplicates" | Headers do not enforce transactions by themselves | Idempotency implementation and tests |
| "SDK generators get all retries right" | Retrying side effects requires business rules | SDK guides and safe retry tests |
| "Passing mocks means production-ready" | Mocks omit auth, state, and load | Sandbox and E2E conformance |
| "Code-first specs can never drift" | Generators miss gateway and business semantics | Review and runtime comparison |
| "Design-first eliminates the need for QA" | Implementation can diverge from the contract | Automated and scenario tests |
| "Green OpenAPI diff means non-breaking" | Behavior, enums, or strict SDKs can break clients | Consumer compatibility tests |
| "Quickstarts only need successful requests" | Users will hit errors, timeouts, and permission blocks | Negative cases and troubleshooting |
| "Auth docs only need `401`/`403`" | Users need to know how to obtain and renew tokens | Auth setup and permissions guide |
| "`202 Accepted` means the job is done" | Only means accepted for processing | Job status and terminal state guide |
| "Webhook schemas guarantee exactly-once delivery" | Networks introduce duplicates, reordering, and gaps | Delivery and reconciliation policy |
| "Cursors are numeric offsets to increment" | Opaque cursors have scope, TTL, and consistency | Real pagination guide |
| "Response examples can use real secrets" | Leaks tokens or PII via docs | Sanitized fixtures and secret scanning |
| "Caching does not belong in API docs" | ETag/Vary/TTL affect what data clients see | Cache semantics and tests |
| "Everyone should read the same endpoint list" | Beginners, architects, and QA have different needs | Goal-oriented portal + reference |
| "A one-line changelog suffices for breaking changes" | Consumers need before/after and migration steps | Migration guides and notices |
| "Auto-regenerating docs fixes all drift" | Prose semantics can still be stale | Owners, reviews, and smoke tests |
| "Reference says 200 so business succeeded" | GET on a failed job can still return 200 | Distinguish HTTP vs business status |
| "More description is always better" | Duplicated prose invites contradictions and clutter | Single structured source + linked guides |
| "Publishing docs means the work is finished" | APIs, SDKs, permissions, and quotas evolve continuously | Versioning alongside the release lifecycle |

## 39. Checklist for Integration-Ready API Documentation

### Machine-Readable Specification

- [ ] Choose the right spec language for the protocol: OpenAPI, JSON Schema, AsyncAPI, Protobuf, or equivalent.
- [ ] Declare both the **format** version and the **API contract** version accurately.
- [ ] Public paths/methods have clear, non-duplicate `operationId` values.
- [ ] Path/query/header parameters define location, type, requiredness, and sensible defaults.
- [ ] Request/response content types and schemas are accurate.
- [ ] Required, nullable, enum, min/max, format, and semantic descriptions are reviewed.
- [ ] HTTP responses cover success, validation, auth, conflict, rate limiting, and observable errors.
- [ ] Error schemas and stable error codes are defined where supported.
- [ ] Security schemes are fully declared without assuming they auto-enforce authorization.
- [ ] Examples are realistic and contain no real secrets or personal data.
- [ ] Schemas/parameters/responses are reused via `$ref` where appropriate.
- [ ] Specs are parsed and linted in CI; diffed against the currently released version.
- [ ] Reference docs are generated from the **approved contract**, not hand-edited out of sync.

### Human-Oriented Documentation

- [ ] Overview explains which business needs the API solves and key limits.
- [ ] Quickstart walks from credentials to a request and verifiable outcome.
- [ ] Guides distinguish sandbox, mock, and production, plus test data usage.
- [ ] Docs cover auth flows, token scopes, tenant policies, and secret handling.
- [ ] Workflow guides cover key use cases rather than just copying field tables.
- [ ] Valid, copyable, and tested HTTP/cURL/SDK examples are provided.
- [ ] Error table covers causes, retryability, and next actions.
- [ ] Timeout/idempotency and reconciliation guidance covers side-effecting requests.
- [ ] Pagination/filtering/sorting/consistency guides cover list endpoints.
- [ ] Async job/polling/result TTL guides cover long-running tasks.
- [ ] Webhook signature, retry, dedup, and replay/reconciliation guides cover events.
- [ ] Cache/ETag, quota, rate limit, and SLO docs are included when relevant to integration.
- [ ] Versioning, changelog, deprecation policy, and migration guides are published.
- [ ] Guides link to exact operations/schemas instead of copying arbitrarily.

### Verification and Operations

- [ ] Provider contract tests run against an actual backend, not only mocks.
- [ ] Supported consumer/SDK versions are tested for compatibility.
- [ ] Negative tests cover authentication, object authorization, and validation.
- [ ] Failure-after-commit timeout tests cover side-effecting operations.
- [ ] Core quickstarts are exercised in the sandbox/test environment.
- [ ] Links/anchors, examples, and version labels are checked automatically.
- [ ] Public documentation exposes no internal endpoints, tokens, or PII.
- [ ] Gateway, backend, SDK, and docs follow a synchronized release plan.
- [ ] Owners are assigned for maintaining each content area.
- [ ] Mechanisms exist to detect documentation drift post-release.
- [ ] API incident runbooks and support escalation paths are established.
- [ ] Breaking changes have clear notices, migrations, and timelines.
- [ ] Definition of done is not just "spec builds green," but **clients integrate and handle failures properly**.

## 40. Self-Check Scenarios: Choosing the Right Docs and Verification

**Scenario A — Complete spec, yet newcomers cannot call the API.** OpenAPI declares bearer auth, yet partners ask "where do I get a token?" Which documentation is missing?

**Hint:** Authentication onboarding guide: registration, token issuance flow, scopes, environments, and rotation. `securitySchemes` does not issue credentials.

**Scenario B — Schema is valid, yet the server returns the wrong status.** OpenAPI says `POST /orders` returns `201`, while one backend branch returns `200`. Will a linter definitely catch this?

**Hint:** No. Provider contract/runtime tests comparing live statuses and responses against the spec are needed.

**Scenario C — New field with a default.** The schema declares `default: true` for `notifyCustomer`; the legacy server ignores omitted fields. Will validators automatically inject `true`?

**Hint:** No. `default` is metadata/annotation in many ecosystems; runtime must publish and execute the behavior.

**Scenario D — Client crashes parsing a new enum.** The provider adds `on_hold` to `status`; OpenAPI diff says it is just an enum addition. Is that enough to declare compatibility?

**Hint:** No. Test legacy SDKs/consumers with the new enum and verify safe fallback handling.

**Scenario E — `504` after POST.** Gateway timed out, backend committed. The docs only say "retry request." What must be added?

**Hint:** Idempotency key scope/TTL, reusing keys for the same intent, unknown outcome handling, and reconciliation APIs; the backend must also enforce the rules.

**Scenario F — Valid JSON example, unclear units.** How much money is `totalAmountMinor=350000`? What details are missing?

**Hint:** Currency, minor unit scale, rounding rules, taxes/discounts, and display conventions; an integer schema cannot convey this.

**Scenario G — Webhook replay.** The spec declares `eventId` and `occurredAt`; consumers still process duplicates. What is missing?

**Hint:** Delivery semantics, idempotent inbox/effects, retries, ordering, signatures, and reconciliation guides.

**Scenario H — List API with cursor.** OpenAPI says `cursor: string`; a client increments `cursor=2,3,4` and sees duplicates/skips. What is missing?

**Hint:** Opaque cursor, continuation semantics, scope, filter/sort binding, expiry, and consistency notes in the guide.

**Scenario I — 100% pass against mock.** The client creates orders against a mock and always gets `201`. Is it ready for production payments?

**Hint:** No. Mocks do not prove authorization, side effects, idempotency, webhooks, SLOs, or real errors.

**Scenario J — Documentation drift.** Backend added a required field, the old quickstart omits it, and users hit `422`. Which process needs fixing?

**Hint:** Update spec, guides, and examples in the same PR; validate quickstarts and contract tests; review compatibility.

**Scenario K — Portal exists, hard to navigate.** The site has 300 endpoints, and newcomers ask how to confirm an order. What is the fix?

**Hint:** Goal-oriented workflow guides linking to operations, not more lines of raw reference.

**Scenario L — Secrets in docs.** A cURL example contains a real bearer token so users can "copy and run." Should it stay?

**Hint:** No. Use placeholders/sandbox and secret scanning; teach safe credential acquisition and management.

**Scenario M — Tool generates the SDK.** The SDK exposes `createOrder`. Do we still need retry and pagination docs?

**Hint:** Yes. Generators do not guarantee safe handling of transport failures, stateful workflows, or cursor semantics.

**Scenario N — Different version numbers.** `openapi: 3.1.0`, `info.version: 2.4.0`, URL `/v1/orders`. Must all three numbers match?

**Hint:** No. They represent format version, contract/release version, and API path version under separate policies.

**Scenario O — `200` on a failed job.** `GET /jobs/123` returns `200` with `status=failed`; docs say "200 means success." What is wrong?

**Hint:** The HTTP read succeeded, while the business workflow failed. Separate status layers must be documented.

**Scenario P — Release notes only say "breaking changes."** Partners want to know which fields to change. What is missing?

**Hint:** A migration guide with before/after payloads, deadlines/deprecation, code samples, SDK compatibility, and a rollout plan.

**Scenario Q — Auto-generated portal leaves logic gaps.** The spec accurately defines the `If-Match` header, yet the guide does not explain handling `412`. Is the documentation sufficient?

**Hint:** No. Include an ETag/optimistic concurrency guide explaining how to re-read and resolve conflicts.

**Scenario R — Docs automation.** Should CI fire real refunds to verify `POST /refunds` examples?

**Hint:** No. Use sandboxes, fixtures, and controlled tests—never trigger real financial side effects in production.

**Scenario S — New event field contains PII.** AsyncAPI describes the schema accurately, and the webhook receiver logs entire payloads to public logs. Is this purely an implementation bug?

**Hint:** It is a security/data governance risk that must be reviewed across schemas, documentation, and operations, not in isolation.

**Scenario T — Conflicting sources.** OpenAPI says a field is optional; the guide says it is required. Which should the team trust?

**Hint:** Do not guess. Check the owner/approved contract, verify runtime behavior, fix the contradiction in the same change/release, and notify consumers if behavior changed.

## Key Takeaways

**Machine-readable specifications and human-oriented documentation are two complementary expressions of an API contract.** Specifications like OpenAPI, JSON Schema, or message definitions enable machines to parse interfaces, validate schemas, generate API references, assist SDK generation, and detect changes. They do not automatically implement authorization, idempotency, retries, state machines, or business rules.

**Human-oriented documentation** connects operations into a meaningful integration flow: from credentials, quickstarts, and workflows, through error handling, timeouts, pagination, and async jobs/webhooks, to versioning and migrations. It must explain **why, when, and what to do next**, rather than duplicating field tables from the reference.

An easy-to-integrate API requires **a reviewed structured contract, a compliant backend implementation, verifiable examples, and continuously maintained guides**. Apply design-first, code-first, or hybrid workflows as appropriate, combined with validation, linting, provider/consumer contract tests, and documentation drift checks. The ultimate goal is not producing a spec file or a pretty portal, but enabling systems to **communicate accurately, securely, reliably, and sustainably as they evolve**.
