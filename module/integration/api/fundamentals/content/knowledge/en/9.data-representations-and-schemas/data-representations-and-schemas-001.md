# Distinguishing Resources, Domain Models, and Exchange Representations in APIs

When integrating two systems, a familiar concept such as an **order** can appear in three different forms: the resource accessed externally, the business object processed by the system, and the JSON message exchanged between the two parties. These three forms are related, yet **not identical**. Confusing them makes an API coupled to code or database structures, unintentionally exposes internal information, and makes it hard to change without breaking integrated systems.

This lesson belongs to the chapter **Data Representations and Schema Contracts**, within the foundation of designing APIs as communication contracts between systems. The goal is to understand:

- **Resource:** what the API allows clients to identify and interact with.
- **Domain model:** the business concepts, states, and rules owned by the system.
- **Exchange representation:** the concrete data format sent or received through the API, usually described by a schema.
- How to map between these three layers to keep the API consistent, secure, and able to evolve independently of internal systems.

## 1. Three Questions for the Same Order

Suppose a sales application provides an order viewing feature:

| Perspective | Question to answer | Example |
|---|---|---|
| API resource | **What** is the client accessing, with what identifier and operation? | `GET /v1/orders/ord_2048` |
| Domain model | What **business rules** must the system understand and enforce? | An `Order` has order lines, total amount, and cancellation rules |
| Exchange representation | **Which data fields** does the client see or send, and in what format? | JSON containing `id`, `status`, `total`, `items` |

You can visualize the relationship as a flow:

```mermaid
flowchart LR
    A["Client calls resource<br/>GET /v1/orders/{id}"] --> B["API routing and authorization"]
    B --> C["Application / domain model<br/>reads state, applies rules"]
    C --> D["Maps to representation<br/>OrderResponse"]
    D --> E["HTTP response<br/>JSON + status + headers"]
```

**Key takeaway:** a resource is the public interaction contract; a domain model is how the system holds business meaning; a representation is one way of conveying the state or outcome of a resource. One resource can have multiple representations, one representation can aggregate data from multiple domain models, and not every domain object needs to become a public resource.

## 2. API Resource: Published Identity and Behavior

In resource-oriented API design, a *resource* is a concept that a client can identify, query, or act upon through a published interface. With HTTP, a resource is typically identified by a URI, while the HTTP method expresses the type of interaction.

Example:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
```

Here, `/v1/orders/ord_2048` identifies the resource "order ord_2048" in the API's contract. It **does not reveal** which table stores the order, which class handles it, or how many microservices sit behind it.

A sales API might publish:

| Resource or collection | Illustrative URI | Meaning to the client |
|---|---|---|
| Orders collection | `/v1/orders` | Create or list orders according to access permissions |
| Single order | `/v1/orders/ord_2048` | View the status and details of the order |
| Order status history | `/v1/orders/ord_2048/events` | View published state transition milestones |
| Order cancellation request | `/v1/orders/ord_2048/cancellations` | Submit and track a cancellation request if supported by the business logic |

There is no rule stating "every database table must have an endpoint" or "every class must be a resource." Status history can be aggregated from multiple sources; a cancellation request can be a separate resource even if no table named `cancellations` exists.

Several important characteristics of a resource:

1. **Contract-stable identity:** `ord_2048` should be a stable external identifier; avoid forcing clients to depend on internal storage keys or structures that may change.
2. **Interaction semantics:** `GET` is used to read, `POST` usually creates or submits a processing request, `PUT` replaces updatable state, `PATCH` performs a partial modification according to defined rules, and `DELETE` requests deletion if supported by the resource. Not every resource must support all methods.
3. **Access boundaries:** the same URI may return `403 Forbidden` when the client lacks permissions, or `404 Not Found` when the resource cannot be found under the API's policy.
4. **Business lifecycle:** an order can transition from `pending_payment` to `confirmed`, then `fulfilled`; the URI does not necessarily change with each state.

**Note:** CRUD is a way to organize interactions, not the definition of business logic. If order cancellation has conditions such as "an order handed over to shipping cannot be cancelled," allowing clients to arbitrarily send `PATCH {"status":"cancelled"}` undermines the meaning of the business operation. You can publish a dedicated cancellation request resource and let the domain decide whether the request is valid.

## 3. Domain Model: Where Business Meaning and Invariants Live

The domain model is the set of concepts and rules describing how the system operates, such as `Order`, `OrderLine`, `Money`, `Customer`, and cancellation policies. It can be implemented using classes, functions, data structures, or services; **a domain model is not synonymous with an ORM entity or a SQL table**.

Pseudocode example:

```typescript
class Order {
  id: OrderId;
  lines: OrderLine[];
  total: Money;
  status: OrderStatus;
  fraudRiskScore: number; // For internal processing only

  cancel(now: Date): void {
    if (this.status === "fulfilled") {
      throw new DomainRuleViolation("Order already fulfilled");
    }
    if (!this.isWithinCancellationWindow(now)) {
      throw new DomainRuleViolation("Cancellation window has expired");
    }
    this.status = "cancelled";
  }
}
```

The snippet above illustrates an important idea: **not every field or method in the domain belongs to the API contract**. `fraudRiskScore` may be sensitive; `isWithinCancellationWindow` is an implementation detail; `Money` may be a value object with many internal operations while the API only needs to expose the amount and currency.

The domain model handles things that JSON structure validation cannot fully decide:

- Can the order be cancelled in its current state?
- Which prices and promotions are valid at the time the order is created?
- Is there enough inventory to confirm the ordered quantity?
- Does the requester have permission to act on this order? Access permissions are typically checked at the application/security policy layer, coordinated with domain rules when needed.

A schema can verify that `quantity` is a positive integer, but it **cannot prove** that the product has enough stock; that requires system state and domain rules.

A domain model can also serve multiple use cases: order creation, payment, refunds, reporting. Therefore, forcing the entire domain model into a single JSON structure often creates a contract that is hard to use and maintain.

## 4. Exchange Representation: Data the Client Actually Sees

A *representation* is the concrete data sent to describe the state, part of the state, or the result of an operation on a resource. With HTTP APIs, it usually consists of the **message content** (such as JSON) and metadata such as `Content-Type`, status code, `Location`, and `ETag`.

Example representation of an order resource:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-2048-rev-7"
```

```json
{
  "id": "ord_2048",
  "status": "pending_payment",
  "items": [
    {
      "productId": "sku_51",
      "quantity": 2
    }
  ],
  "total": {
    "amount": 250000,
    "currency": "VND"
  },
  "createdAt": "2026-11-20T08:30:00Z"
}
```

This is a **read representation** (`OrderResponse`), not an automatic snapshot of the entire internal `Order`. In this example, the monetary amount is represented as an integer in VND, without using floating-point numbers for currency calculations.

The same resource can be represented differently depending on needs and the contract:

- An order list `GET /v1/orders` might include only `id`, `status`, `total`, and `createdAt` to reduce transmitted data.
- An order detail view might include order lines and a shipping address filtered according to permissions.
- A warehouse integration client might receive shipping status and product codes, without private payment details.
- If content negotiation is supported, the same resource can be represented in different media types; JSON is a common choice, not the essence of the resource.

You should not infer that "if a field exists in the domain, it must exist in JSON," or that "two responses with different shapes must represent two different resources."

### Input Data Differs from Output Data

When a client creates an order, the input is a **request intent**, not yet a valid order accepted by the domain:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
```

```json
{
  "items": [
    { "productId": "sku_51", "quantity": 2 }
  ],
  "shippingAddressId": "addr_32"
}
```

The client does not decide `status`, `total`, `fraudRiskScore`, or `createdAt`. The server authenticates identity, checks permissions, retrieves prices from a trusted source, applies domain rules, persists the order, and returns an appropriate representation:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_2048
Content-Type: application/json
```

The response body can follow the `OrderResponse` structure above. `201 Created` and `Location` inform the client that a new resource was created and how to identify it. This example illustrates synchronous processing; an asynchronous order creation workflow might use a different response contract, such as `202 Accepted` with a task-tracking resource.

## 5. Comparing the Boundaries of the Three Concepts

| Criterion | API resource | Domain model | Exchange representation |
|---|---|---|---|
| Answers the question | Which object/concept is the client interacting with? | According to what rules does the business operate? | What data do the parties send/receive? |
| Scope | Public interface of the system | Internal business logic, possibly spanning layers | Payload and metadata of each interaction |
| Typical identifier | URI, resource ID | Domain identity, value object, aggregate | `id` field when needed, along with data structure |
| Form | Endpoint, HTTP methods, access policies | Entity, value object, rules, domain events | JSON/XML/... and contract schema |
| Changes to watch out for | URI/operation semantics can affect clients | Can be refactored as long as published behavior is preserved | Field names, types, requiredness, and data meaning affect clients |
| Order example | `/v1/orders/ord_2048` | `Order.cancel()` checks cancellation conditions | `{"id":"ord_2048","status":"pending_payment"}` |

The critical distinction is the **change boundary**. You can rename the `OrderEntity` class, split the orders table, or migrate from SQL to another storage mechanism without the client needing to know. Conversely, changing `status` from a string to a number in JSON is usually a contract change, even if the internal domain logic remains identical.

## 6. Mapping Between Request, Domain Model, and Response

Typically, an API defines separate data transfer models (*DTOs*, request/response models). The application layer receives the request, invokes business processing, and converts the result into a published representation:

```mermaid
flowchart TD
    A["HTTP request + JSON"] --> B["Parse and validate schema"]
    B --> C["Authentication, authorization<br/>and use case orchestration"]
    C --> D["Domain model<br/>invariants and state transitions"]
    D --> E["Load/save data via repository"]
    E --> D
    D --> F["Mapper to response DTO"]
    F --> G["HTTP status + headers + JSON"]
```

On the inbound side, the mapper builds a command or input data suitable for the use case; on the outbound side, the mapper selects fields and converts types according to the published contract. TypeScript example illustrating the outbound side:

```typescript
type OrderResponse = {
  id: string;
  status: "pending_payment" | "confirmed" | "fulfilled" | "cancelled";
  items: Array<{ productId: string; quantity: number }>;
  total: { amount: number; currency: string };
  createdAt: string;
};

function toOrderResponse(order: Order): OrderResponse {
  return {
    id: order.id.toString(),
    status: order.status,
    items: order.lines.map(line => ({
      productId: line.productId.toString(),
      quantity: line.quantity
    })),
    total: {
      amount: order.total.amountInVnd,
      currency: "VND"
    },
    createdAt: order.createdAt.toISOString()
  };
}
```

The example above assumes the domain has `lines`, `createdAt`, and suitable `OrderId` and `Money` types; this is architectural illustration code, not a standalone runnable class. The mapping intentionally **omits** `fraudRiskScore` and converts the internal `Date` into an ISO 8601 UTC timestamp string.

Explicit mapping helps:

- Keep storage mechanisms, calculations, and sensitive data inside the system boundary.
- Change code organization, domain types, or multiple data sources with minimal impact on clients.
- Optimize responses for each task, avoiding returning extra fields and wasting network resources.
- Control types, field names, `null` values, optional fields, and version compatibility details.

Not every endpoint needs a separate mapper class. Small APIs can use pure functions or simple conversions; what is mandatory is that **the contract boundary must be controlled**, avoiding arbitrary serialization of domain/ORM objects.

## 7. Schemas Describe Exchange Structure, Not Domain Rules

A schema specifies what data is valid across the integration interface: field names, types, constraints, required fields, and certain formats. For instance, the order read representation can be described with JSON Schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderResponse",
  "type": "object",
  "required": ["id", "status", "items", "total", "createdAt"],
  "properties": {
    "id": { "type": "string", "minLength": 1 },
    "status": {
      "type": "string",
      "enum": ["pending_payment", "confirmed", "fulfilled", "cancelled"]
    },
    "items": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["productId", "quantity"],
        "properties": {
          "productId": { "type": "string" },
          "quantity": { "type": "integer", "minimum": 1 }
        }
      }
    },
    "total": {
      "type": "object",
      "required": ["amount", "currency"],
      "properties": {
        "amount": { "type": "integer", "minimum": 0 },
        "currency": { "type": "string", "const": "VND" }
      }
    },
    "createdAt": { "type": "string", "format": "date-time" }
  }
}
```

This is a **response schema**, so the fields marked required reflect what the server guarantees to return. The schema for `CreateOrderRequest` must be defined separately because the client only supplies `items` and `shippingAddressId`, and must not supply server-managed fields. In the HTTP API ecosystem, OpenAPI 3.1 can describe methods, paths, responses, and schemas based on JSON Schema.

Distinguish three levels of validation:

| Validation layer | Example | Responsibility |
|---|---|---|
| Syntax and format | Can the JSON be parsed? | Parser, `Content-Type` |
| Contract structure | Is `quantity` an integer ≥ 1? Is `status` in the published value set? | Schema/validation |
| Business semantics | Is the product in stock? Is the order allowed to be cancelled? | Use case, policies, and domain model |

A payload that is **schema-valid can still be rejected** for violating business rules. The API must return clear HTTP status codes and structured errors; for example, `400 Bad Request` for syntactically or structurally invalid input under the contract, `409 Conflict` for conflicts with the current state when appropriate to error semantics, and `403 Forbidden` when permissions are insufficient. You do not need to force all business errors into JSON Schema.

When building a schema, also specify edge cases that often cause mismatches between systems: distinguishing **omitting a field** from **sending `null`**, numeric types and currency units, time zones, enum meanings, identifier formats, and rounding rules. Identical field names alone are not enough for two systems to share the same understanding.

## 8. Impact on Versioning, Security, and Performance

Distinguishing the three layers helps evaluate any change accurately:

**Internal domain changes:** replacing `Order` with multiple aggregates, optimizing price calculation, or splitting data into a new service may not require a new API version if the resource, published behavior, and representation preserve the contract.

**Representation changes:** adding an optional field to a response can often be deployed compatibly if clients are designed to ignore unknown fields and the contract does not prohibit them. Renaming fields, removing required fields, changing data types, altering the meaning of `status`, or requiring new fields in a request risks breaking clients. Compatibility must be evaluated per actual change; simply adding a version to the URL does not automatically solve the problem.

**Resource meaning changes:** changing `DELETE /orders/{id}` from "request cancellation" to "permanently delete" alters the published semantics, even if the JSON is unchanged. These situations are also contract changes and must be governed.

**Security:** do not let automatic serialization leak `fraudRiskScore`, access keys, cost prices, or unnecessary personal data. Enforce authorization on both resource operations and the fields selected into the representation. A published schema does not automatically enforce authorization; mappers and the application layer must enforce appropriate policies.

**Performance and reliability:** concise representations for lists can reduce bandwidth; pagination helps limit load; `ETag` and conditional requests such as `If-None-Match` can support cache validation when designed properly. For concurrent updates, `If-Match` combined with a version/ETag can help prevent overwrites, though domain business conditions must still be checked. These mechanisms affect how resources are exchanged without forcing the domain model to carry every HTTP detail.

## 9. Common Design Pitfalls

| Error-prone practice | Why it is dangerous | Recommended approach |
|---|---|---|
| Returning raw ORM entities as JSON | Leaks internal columns, circular references, lazy-loading errors; schema changes with the DB | Create response DTOs and map only fields allowed to be published |
| Allowing clients to directly set `status` or `total` | Bypasses state transitions, pricing, and permission checks | Use requests to express intent; have the server compute and validate state |
| Mapping each DB table to a CRUD endpoint | Couples integrations to the storage model, obscuring business operations | Design resources from client needs and behaviors |
| Using one schema for create, update, and read | Invites clients to send server-managed fields | Separate request and response schemas per use case |
| Changing enums, types, or field meanings without evaluating clients | Causes compatibility failures even when the URI is unchanged | Treat schemas and semantics as contracts; run consumer tests |
| Assuming schema-valid payload means business-valid | Fails to check inventory, current state, and permissions | Apply schema validation, then check use case/domain rules |

## 10. Exercise: Identifying the Three Layers

In a library system, consider the following statements:

1. `GET /v1/loans/loan_87` lets a user view a book loan.
2. `Loan.canRenew(today)` determines whether the loan can be renewed.
3. The JSON response contains `{"id":"loan_87","dueAt":"2026-12-15T00:00:00Z"}`.
4. The database is changed from the `loans` table to two tables: `loan_headers` and `loan_events`.
5. The client sends `POST /v1/loans/loan_87/renewals` to request a renewal, and the server checks the renewal count limit.

**Answers and explanations:**

- (1) describes the **API resource** and how to interact with it.
- (2) belongs to the **domain model** because it decides the renewal rule.
- (3) is the **exchange representation** of a resource, requiring a schema describing `id`, `dueAt`, and timestamp semantics.
- (4) is an **internal storage change**; clients do not need to change if the resource and representation contracts remain intact.
- (5) combines all three: the URI publishes the **renewal request resource**; the request/response is the **representation**; deciding whether renewal is allowed is a **domain rule**.

When designing a new endpoint, check yourself with three questions: **Which resource does the client need to interact with? Which rules must the domain protect? Which data does the client genuinely need to send and receive?** Answering each question separately, then defining the mappings and schemas between layers, helps your API remain a stable integration contract as business logic and internal systems continue to evolve.
