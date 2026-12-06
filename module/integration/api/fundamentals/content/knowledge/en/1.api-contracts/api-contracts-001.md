# What Is an API and the Boundary Between Interface, Contract, and Implementation

## 1. Why Do Systems Need APIs?

A sales application needs to know whether a product is in stock. This application may be developed by one team, while inventory data resides in another team's system. The two sides should not have to know each other's database tables, programming languages, or internal implementation details. Instead, the inventory system exposes an **API** so that the sales application can request information and receive results according to agreed-upon rules.

An **API (Application Programming Interface)** is the interface that a software component publishes for another component to use its capabilities or data. An API can take the form of library functions, object methods, messaging protocols, or network-accessible endpoints. In cross-system integration, the common form is a **Web API**, where the caller sends requests over HTTP and the provider returns responses, typically carrying JSON data.

An API enables both sides to evolve relatively independently, but that independence only exists when both parties share the same understanding of **what may be sent, what the results mean, and how the system will behave**. Therefore, when designing an API for integration, it is necessary to distinguish three layers: the **interface**, the **contract**, and the **implementation**.

## 2. Three Related but Distinct Concepts

| Aspect | API Interface | API Contract | Implementation |
| --- | --- | --- | --- |
| Primary question | **How** does the outside **call** it? | What do both sides **commit to when communicating**? | **How** does the inside **execute** it? |
| Typical elements | Paths, HTTP methods, parameters, headers, message formats | Data structure and meaning, validity conditions, error codes, access permissions, behavior, limits, and compatibility rules | Source code, algorithms, databases, caches, queues, internal services, infrastructure |
| Who needs to know? | Caller and provider | Caller, provider, and testers/integrators | Primarily the service operations and development team |
| Can it change independently? | Changing the public interface usually affects callers | Changing observable commitments can break integrations | Can change as long as the contract is still honored |

### 2.1. Interface: The Surface Visible to Callers

Suppose the inventory service publishes:

```http
GET /v1/inventory/{sku}?warehouseId={warehouseId}
```

This is part of the **interface**: the `GET` method, the path `/v1/inventory/{sku}`, and the query parameter `warehouseId`. The caller also needs to know headers such as `Accept` and `Authorization`, along with the response data format.

In a Web API, an **endpoint** is a specific access point, typically identified by a path combined with an HTTP method. An API can have multiple endpoints. For example, `GET /v1/inventory/{sku}` and `POST /v1/reservations` are two different operations, even though they may belong to the same inventory service.

The interface answers *what the published way of interacting is*, yet merely seeing the endpoint and JSON fields is still not enough to integrate correctly.

### 2.2. Contract: Verifiable Commitments

An **API contract** is the set of rules that the provider and consumer rely on for stable communication. The contract includes the public interface **and** its semantics, conditions, and observable behavior.

For the inventory API, the contract needs to clarify at least:

- Are `sku` and `warehouseId` required, and what are their valid values?
- Does `availableQuantity` represent units available to ship, physical quantity in the warehouse, or quantity minus reserved stock?
- If a SKU exists but is out of stock, does it return `200` with quantity `0`, or an error?
- How are a nonexistent SKU, an unauthorized caller, and a temporarily unavailable service distinguished?
- How must the caller authenticate, and are there rate limits or latency commitments?
- How stale can the data be, and do version changes affect older applications?

A contract can be expressed through documentation, request/response examples, OpenAPI specifications, operational policies, and contract tests. **OpenAPI describes the shape of the interface and data well, but a schema file does not automatically express all business rules**. For example, the `integer` type does not indicate whether the quantity field already subtracts stock reserved for other orders; that meaning must be stated explicitly.

Both sides have responsibilities: the **provider** maintains the published behavior; the **caller** sends valid data, holds appropriate permissions, and handles success and error cases according to the contract.

### 2.3. Implementation: How the Service Fulfills Its Commitments

To return the sellable quantity, the inventory service might query PostgreSQL, read from Redis, call a warehouse management system, or combine multiple sources. It could also be written in Java and later rewritten in Go, or split from one service into several services. These choices belong to the **implementation**.

Callers do not need to depend on those details. However, an internal change is **only truly safe** if the outputs and observable behavior still conform to the contract. For example, replacing a direct query with a cache that returns quantities staler than the committed data freshness is a contract-affecting change, even if the path and JSON remain unchanged.

```mermaid
flowchart LR
    Client["Sales application<br/>(caller)"] -->|"HTTP request"| Interface["API interface<br/>GET /v1/inventory/..."]
    Interface --> Implementation["Implementation<br/>inventory service"]
    Implementation --> Storage[("DB / cache / internal services")]
    Implementation -->|"HTTP response"| Client
    Contract["API contract<br/>data, semantics, errors, security, limits"] -. "defines expectations" .-> Client
    Contract -. "constrains behavior" .-> Interface
    Contract -. "constrains behavior" .-> Implementation
```

The diagram illustrates a core principle: **the contract is the set of rules governing the interaction**, not a software component that has to run between the request and the service.

## 3. End-to-End Example: Querying Inventory Over HTTP

Suppose the provider publishes an inventory lookup operation by SKU and warehouse code. The values below are purely an **illustrative contract** to show what role each layer plays.

### 3.1. Request from the Sales Application

```http
GET /v1/inventory/SKU-1024?warehouseId=HCM-01 HTTP/1.1
Host: inventory.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

The `GET` method represents an information-reading operation; under HTTP semantics, it must be **safe** (not requesting any business state change) and **idempotent** (repeating the same request does not multiply intended side effects on the resource). The returned quantity may still differ between two calls because actual inventory changes; idempotent does not mean responses are always identical.

### 3.2. Successful Response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=15

{
  "sku": "SKU-1024",
  "warehouseId": "HCM-01",
  "availableQuantity": 18,
  "asOf": "2026-11-27T09:30:00Z"
}
```

In this example:

- `availableQuantity` is the **number of units ready to ship**, excluding stock already reserved for other orders; the value is a non-negative integer.
- `asOf` is the timestamp when the figure was recorded, using ISO 8601 date-time format in UTC. This allows the caller to evaluate the freshness of the data.
- `Cache-Control: private, max-age=15` allows a cache dedicated to a single user to store the response for up to 15 seconds per HTTP directives. If always-fresh data is required at order confirmation time, that business flow should have a dedicated reservation/confirmation operation with an appropriate contract.
- A valid SKU that is out of stock still returns `200 OK` with `availableQuantity: 0`; **out of stock** and **SKU not found** are two distinct business states.

These points are **contract semantics**, which cannot be fully inferred from JSON field names alone.

### 3.3. Structured Error Response

When the SKU does not exist, the service returns:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "error": {
    "code": "SKU_NOT_FOUND",
    "message": "Product not found for SKU",
    "requestId": "req_7cf9"
  }
}
```

The HTTP status code categorizes the outcome; `error.code` provides a stable identifier for programmatic handling; `message` helps humans understand the error; `requestId` supports log correlation during operational support. Callers should rely on the published error code rather than parsing the `message` string, because messages may change language or wording.

### 3.4. Minimal Contract for the Endpoint

| Commitment | Rule in the Example |
| --- | --- |
| Operation | `GET /v1/inventory/{sku}`; `warehouseId` parameter is required |
| Input | `sku` and `warehouseId` are non-empty strings; parameter names are strictly case-sensitive |
| Authentication & authorization | Send a valid Bearer token; caller must be permitted to read inventory for the specified warehouse |
| Success | `200` with `sku`, `warehouseId`, `availableQuantity`, `asOf`; quantity is an integer `>= 0` |
| Meaning of quantity | Units available to ship after subtracting reserved stock; `0` means out of stock at the recorded timestamp |
| Input / permission errors | `400` for invalid parameters; `401` when unauthenticated or credentials are invalid; `403` when lacking permission |
| Not found | `404` with `error.code = SKU_NOT_FOUND` when the SKU does not exist |
| Limits & incidents | `429` when rate limit is exceeded; `503` when the service is temporarily unavailable; provider may return `Retry-After` to guide when to retry |
| Data freshness | Response carries `asOf`; example cache directive is `private, max-age=15` |

The table shows that a contract does not stop at paths and schemas. In a real system, it is also necessary to clarify latency limits, data retention policies, SKU/warehouse visibility conditions, and the meaning of each error code. An operational goal like "fast response" should not be treated as a verifiable SLA without agreeing on measurement thresholds, scope, and measurement conditions.

### 3.5. Using OpenAPI to Document the Structured Part

Part of the contract above can be translated into an OpenAPI specification. The following snippet illustrates the endpoint shape, authentication, and successful response; this is **not yet** a complete specification for a production API because it lacks error schemas, rate limits, and operational policies.

```yaml
openapi: 3.0.3
info:
  title: Inventory API
  version: 1.0.0
paths:
  /v1/inventory/{sku}:
    get:
      description: >
        Returns units ready to ship. An existing SKU that is out of stock
        returns 200 with availableQuantity equal to 0.
      security:
        - bearerAuth: []
      parameters:
        - name: sku
          in: path
          required: true
          schema: { type: string, minLength: 1 }
        - name: warehouseId
          in: query
          required: true
          schema: { type: string, minLength: 1 }
      responses:
        '200':
          description: SKU found
          content:
            application/json:
              schema:
                type: object
                required: [sku, warehouseId, availableQuantity, asOf]
                properties:
                  sku: { type: string }
                  warehouseId: { type: string }
                  availableQuantity: { type: integer, minimum: 0 }
                  asOf: { type: string, format: date-time }
        '404':
          description: SKU does not exist
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

The specification assists with generating documentation, validating data, generating clients, and verifying the implementation. However, a validator checking `integer, minimum: 0` will not detect a bug where the service returns the **quantity before subtracting reserved stock**, because that is a business semantic error. Examples and behavioral tests are needed to protect this commitment.

## 4. How to Tell Whether a Change Crosses the Contract Boundary

The practical criterion is: **will a caller complying with the old contract continue to work properly without modification?** You cannot just look at whether the endpoint URL changed.

| Proposed Change | Assessment | Why? |
| --- | --- | --- |
| Switch PostgreSQL to another database while keeping semantics, errors, and committed characteristics unchanged | Usually just an implementation change | Callers observe no contract-violating difference |
| Optimize queries or add caching while still meeting data freshness rules | Usually just an implementation change | Interface and commitments are preserved |
| Add an optional `stockStatus` field to JSON | Potentially compatible | Usually safe if callers accept unknown fields; clients performing overly strict JSON validation may fail |
| Rename `availableQuantity` to `quantity` or remove a required field | Breaks the contract | Callers depending on the old field name will fail to read the data |
| Change the unit from **items** to **cartons** while keeping type `integer` | Breaks the contract | Structure remains valid, but the meaning of the data has changed |
| Return `404` when quantity is `0`, instead of `200` as published | Breaks the contract | Callers cannot distinguish out-of-stock from nonexistent SKU under the old rules |
| Require a new parameter or tighten permissions/limits so previously valid clients are rejected | Risks breaking the contract | Changes the conditions required for a successful call |

**Backward compatibility** means consumers using the prior contract still communicate properly with the new version within the scope of published behavior. Adding a field is not always guaranteed safe: you must check whether clients are required to ignore unknown fields. Similarly, changing how data is calculated can break business logic even if the schema and HTTP status codes do not change.

When an incompatible change is unavoidable, the provider team can introduce `/v2`, run it in parallel with `/v1` during a transition period, announce a deprecation deadline, and provide migration guidance. **Versioning is a tool for organizing change**, not a guarantee of compatibility in itself: two versions can use different URLs yet still lack documentation or exhibit inconsistent behavior.

## 5. API Contracts Also Involve Security, Reliability, and Performance

The API boundary is where systems with different trust levels and processing speeds meet. Therefore, designers must turn critical requirements into explicit commitments.

**Security.** The contract needs to state the authentication mechanism, authorization requirements for resources, sensitive data that must not be returned, and responses when permission is lacking. `401` typically indicates the request is not validly authenticated; `403` indicates the request is identified but the action is not permitted. The implementation must genuinely enforce access checks server-side rather than merely hiding buttons in the UI. Do not put tokens or secrets into publicly accessible log examples.

**Reliability.** The contract should specify which errors are transient, which can be retried, and which could cause duplicate operations. `GET` for reading is safe and idempotent by HTTP design, so it is usually suitable for controlled retries on transport errors. Conversely, for creating an order or reserving stock with `POST`, blind retries can create two orders; when the business flow requires retries, an **idempotency key** can be designed with a published scope and validity window. Callers still need timeouts, retry limits, and increasing backoff intervals to avoid overloading the service.

**Performance.** Payload size limits, pagination, caching rules, rate limits, and expected response times all affect how clients use the API. A request returning millions of rows without pagination can place heavy load on both sides. Distinguish **measurable commitments** (such as a signed SLA and specific measurement method) from **internal optimization targets**. Do not treat every engineering target as a public obligation.

**Observability and incident support.** Structured error codes, `requestId`, and logging conventions help trace interactions across systems. A request ID is useful for support, but error messages must not inadvertently leak internal keys, credentials, or sensitive data.

These points do not mean every API requires a massive operations manual. The level of detail must be proportional to the criticality of the integration, data risk, number of consumers, and cost of failure.

## 6. Designing by Contract and Verifying Correctness

A practical process is:

1. **Identify consumers and business intent.** For example, an inventory display screen differs from an order confirmation action: the former accepts briefly approximate data, while the latter may need a stock reservation guarantee to avoid overselling.
2. **Define the interface and semantics.** Choose methods, paths, parameters, schemas, units of measure, rules for handling `null`/missing fields, and success/error states. Write examples for both normal scenarios and edge cases.
3. **Agree on communication conditions.** Document authentication, authorization, retries, limits, data freshness, versioning policy, and operational expectations needed by integrators.
4. **Record verifiable documentation.** Combine OpenAPI/schemas with business explanations and examples; invite consumers to review before building to surface misunderstandings.
5. **Implement and test against the contract.** Verify request/response schemas, error codes, boundary conditions, authorization, and business behavior. When changing source code or infrastructure, re-run these tests; if the contract must change, apply a versioning and migration plan.

For instance, a schema test verifies `availableQuantity` is non-negative; a business contract test verifies a SKU with `0` still returns `200`; an authorization test verifies a customer cannot read inventory from an unauthorized warehouse. Three tests protect three different expectations and should not replace one another.

## 7. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Having a URL and JSON is a complete contract." | Data meaning, validity conditions, errors, security, and key behavior are also needed. |
| "An API is REST/HTTP." | REST/HTTP is one style for designing Web APIs; APIs also exist in libraries, RPC, events, and other forms. |
| "Internal edits definitely will not affect clients." | Safe only when observable behavior and operational commitments are preserved. |
| "An unchanged schema means backward compatibility." | Data semantics, permissions, and error handling are also parts of the contract. |
| "OpenAPI automatically guarantees the API works properly." | Specifications help with tooling and structural validation; actual tests are still needed, especially for business rules and authorization. |
| "Every error can be retried." | Retry only when safe and appropriate for the operation's semantics; control timeouts, retry counts, and duplicate scenarios. |

When designing a new integration, start with the question: **what does the caller need to be able to rely on, even when the provider's implementation changes?** The answer forms the contract. The interface is where those commitments are used; the implementation is where the provider fulfills them.
