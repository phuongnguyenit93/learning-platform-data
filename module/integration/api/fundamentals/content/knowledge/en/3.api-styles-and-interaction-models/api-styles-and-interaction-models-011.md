# GraphQL at the Conceptual Level of Queries and Data Selection

## 1. What Problem Does GraphQL Solve in API Integration?

When an application displays order details, the list view only needs order code and status, while the detail view also needs customer info, line items, and total price. If an API only returns a single fixed response shape for every need, clients may receive many unused fields (**over-fetching**) or call multiple endpoints to gather everything (**under-fetching** in a single call).

**GraphQL** is an API query language and server-side execution model that lets **clients specify the exact data fields they want to read** against a **typed schema** published by the provider. Instead of targeting a path tied to a fixed representation, the client sends an **operation** listing the desired fields; the server validates the operation against the schema, runs the corresponding resolvers, and returns data shaped closely to the client's selection.

For example, the same GraphQL API can serve:

- **Order list:** `id`, `code`, `status`.
- **Order summary card:** adds `total.amount` and `total.currency`.
- **Detail page:** adds `customer.name`, `items.quantity`, and `items.product.name`.

GraphQL's defining strength is **flexible data selection**, not a promise that "one call is always faster" or "you no longer need contract design." A GraphQL API must still define authentication, authorization, errors, performance, query limits, and compatibility.

Within **INTEGRATION_API_FUNDAMENTALS**, GraphQL is an option among API styles and inter-system interaction models. Understanding GraphQL enables designers to compare it fairly against resource-oriented HTTP APIs and pick the fit for actual integration needs.

## 2. Three Foundational Concepts: Schema, Operation, and Selection Set

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Schema** | What data can the API query or mutate, with what types and relationships? | `Query.order(id: ID!): Order`; `Order.status: OrderStatus!` |
| **Operation** | What task is the client asking to perform? | `query OrderDetail($id: ID!) { ... }` |
| **Selection set** | Among accessible results, which fields does the client want returned? | `order { id status customer { name } }` |

Consider an illustrative order-system schema:

~~~graphql
type Query {
  order(id: ID!): Order
  orders(first: Int!, after: String): OrderConnection!
}

type Order {
  id: ID!
  code: String!
  status: OrderStatus!
  total: Money!
  customer: Customer!
  items: [OrderItem!]!
}

enum OrderStatus {
  PENDING
  CONFIRMED
  SHIPPED
  CANCELLED
}

type Money {
  amount: Int!
  currency: String!
}

type Customer {
  id: ID!
  name: String!
  email: String
}

type OrderItem {
  quantity: Int!
  product: Product!
}

type Product {
  id: ID!
  name: String!
}

type OrderConnection {
  edges: [OrderEdge!]!
  pageInfo: PageInfo!
}

type OrderEdge {
  cursor: String!
  node: Order!
}

type PageInfo {
  endCursor: String
  hasNextPage: Boolean!
}
~~~

This is an **illustrative learning schema**. It describes data shapes and query capabilities, not guarantees of access permissions, latency, or storage engines.

Key notation:

- `type` defines an object type with fields—for example, `Order` has `id`, `status`, and `customer`.
- `Query` is the root type exposing readable queries clients may execute.
- `ID`, `String`, `Int`, and `Boolean` are standard scalar types; `OrderStatus` is an enum.
- `!` marks a field or argument as **non-nullable** at that position. `String` allows null; `String!` forbids null.
- `[OrderItem!]!` denotes a **non-null list** whose **elements are also non-null**. The list may still be empty.
- Fields can accept **arguments**: `order(id: ID!)` requires an ID; `orders(first: Int!, after: String)` accepts a page count and pagination cursor.

Names like `OrderConnection`, `edges`, and `pageInfo` follow a common **connection-style pagination convention**; GraphQL itself does not force every API to use this convention.

Note also: GraphQL's standard `Int` is a signed 32-bit integer. For large monetary amounts or decimal precision, production APIs must use an appropriate representation—such as a custom scalar or formatted string—and state currency units explicitly. Never assume the simplified money model above fits every financial domain.

## 3. Selection Sets: Clients Request Only the Data They Need

### 3.1. Minimal Field Selection for a List View

For a list view, the client requests just a few fields:

~~~graphql
query OrderList {
  orders(first: 2) {
    edges {
      node {
        id
        code
        status
      }
    }
  }
}
~~~

Illustrative response:

~~~json
{
  "data": {
    "orders": {
      "edges": [
        {
          "node": {
            "id": "ord-101",
            "code": "SO-101",
            "status": "PENDING"
          }
        },
        {
          "node": {
            "id": "ord-102",
            "code": "SO-102",
            "status": "SHIPPED"
          }
        }
      ]
    }
  }
}
~~~

The schema knows `Order` also has `total`, `customer`, and `items`; because those fields were **omitted from the selection set**, they do not appear in `data`. Likewise, `pageInfo` is a valid field on `OrderConnection`, yet absent because the client did not select it.

This lets different clients ask for the exact data volume and nesting they require without forcing the backend to build separate endpoints per UI screen.

### 3.2. Nested Queries for a Detail View

A client needing customer info, totals, and line items selects nested fields:

~~~graphql
query OrderDetail {
  order(id: "ord-101") {
    code
    status
    total {
      amount
      currency
    }
    customer {
      name
    }
    items {
      quantity
      product {
        name
      }
    }
  }
}
~~~

Response matching the selection shape:

~~~json
{
  "data": {
    "order": {
      "code": "SO-101",
      "status": "PENDING",
      "total": {
        "amount": 250000,
        "currency": "VND"
      },
      "customer": {
        "name": "Sample Customer"
      },
      "items": [
        {
          "quantity": 2,
          "product": {
            "name": "Notebook"
          }
        }
      ]
    }
  }
}
~~~

Here the client **did not select `customer.email`**, so email is omitted. For any field returning an object type like `customer`, the client must include a nested selection set; you cannot write bare `customer` without specifying subfields.

**Selecting fewer fields does not mean the server automatically reads only those database columns.** Server resolvers might still fetch wider records or call downstream services. GraphQL expresses client intent; actual performance depends on server execution.

### 3.3. Clients Cannot Query Fields Outside the Schema

If a client requests:

~~~graphql
query OrderDetail {
  order(id: "ord-101") {
    id
    internalSecret
  }
}
~~~

when `Order` defines no `internalSecret` field, the operation **fails schema validation**. GraphQL cannot arbitrarily expose unmodeled database fields. Conversely, a field **existing in the schema** does not mean every caller has **permission to read it**; authorization enforcement remains the API's responsibility.

## 4. Arguments, Variables, Aliases, and Fragments

These mechanisms help clients write clean, reusable queries without manual string interpolation.

### 4.1. Arguments and Variables

In the schema, `order` takes an `id` argument. In real calls, keep the **query document** separate from **input values**:

~~~graphql
query OrderById($orderId: ID!) {
  order(id: $orderId) {
    id
    code
    status
  }
}
~~~

Variables passed separately:

~~~json
{
  "orderId": "ord-101"
}
~~~

`$orderId: ID!` declares a non-null variable; `order(id: $orderId)` binds it to the argument. This lets clients reuse the same operation for different IDs without concatenating values into the GraphQL query string. The server must still **verify permission to read the requested order**, whether the ID comes from a variable or is hardcoded.

### 4.2. Alias: Renaming Repeated Field Selections

Example comparing two orders side by side:

~~~graphql
query CompareOrders {
  left: order(id: "ord-101") {
    id
    status
  }
  right: order(id: "ord-102") {
    id
    status
  }
}
~~~

The `data` object will contain keys `left` and `right`, matching the alias names. Aliases are useful when calling the same field with different arguments in one operation.

### 4.3. Fragment: Reusing Field Sets

~~~graphql
fragment OrderSummary on Order {
  id
  code
  status
}

query RecentOrders {
  orders(first: 5) {
    edges {
      node {
        ...OrderSummary
      }
    }
  }
}
~~~

`fragment OrderSummary on Order` defines a reusable field set applicable wherever an `Order` type appears. Fragments prevent repeating field lists across queries; they **do not grant extra permissions** or reduce server data-fetching cost.

### 4.4. Directives: Conditional Field Selection

GraphQL includes built-in directives such as `@include` and `@skip`:

~~~graphql
query OrderOptionalItems($id: ID!, $withItems: Boolean!) {
  order(id: $id) {
    id
    code
    items @include(if: $withItems) {
      quantity
    }
  }
}
~~~

When `withItems` is `false`, `items` is omitted from that operation's response. Directives control client field selection; they never replace server-side authorization or business rules.

## 5. How Clients Send Queries and Read Responses

GraphQL defines a query language and execution semantics. It **does not mandate a single HTTP endpoint**; nevertheless, many services expose a single `POST /graphql` endpoint handling different operations.

Example HTTP POST request carrying `OrderById` in JSON:

~~~http
POST /graphql HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/graphql-response+json, application/json

{
  "query": "query OrderById($orderId: ID!) { order(id: $orderId) { id code status } }",
  "variables": {
    "orderId": "ord-101"
  },
  "operationName": "OrderById"
}
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/graphql-response+json

{
  "data": {
    "order": {
      "id": "ord-101",
      "code": "SO-101",
      "status": "PENDING"
    }
  }
}
~~~

For GraphQL over HTTP, request/response conventions and status codes depend on which transport specification version the server implements; some servers continue returning `application/json`. Clients must read the **specific HTTP contract** of the API rather than assuming every GraphQL server uses identical media types.

Conceptually, server execution follows four steps:

1. **Parse:** parse the operation text and GraphQL syntax.
2. **Validate:** verify fields, types, arguments, and selection sets against the schema.
3. **Execute:** traverse selected fields, invoking data-fetching logic.
4. **Serialize:** return a payload containing `data` and, if failures occurred, `errors` or additional fields per contract.

Field-execution functions are commonly called **resolvers**. For example, `Query.order` might query a database while `Order.customer` calls a customer service. That is a server implementation detail: **GraphQL does not require a specific database**, and GraphQL queries are not SQL statements.

## 6. Query, Mutation, and Subscription: Three Operation Types

In GraphQL, **selection sets** are not limited to reads. Each operation type serves a distinct role:

| Operation | Purpose | Integration Example |
| --- | --- | --- |
| **query** | Read or retrieve data | Look up an order, paginate lists |
| **mutation** | Execute an operation that may change state | Create an order, conditionally cancel an order |
| **subscription** | Receive updates via event subscription if supported by the API | Track order status changes over time |

Illustrative schema adding a mutation:

~~~graphql
type Mutation {
  cancelOrder(id: ID!): CancelOrderResult!
}

type CancelOrderResult {
  accepted: Boolean!
  order: Order
}
~~~

Client invocation:

~~~graphql
mutation CancelOrder($id: ID!) {
  cancelOrder(id: $id) {
    accepted
    order {
      id
      status
    }
  }
}
~~~

**Mutations are not idempotent by default.** If a client times out without a response, the action may already have executed; retries must follow service rules, using idempotency keys or status lookup where appropriate. Nor does GraphQL itself dictate which states permit cancellation—those business preconditions must be documented.

**Subscription** models pushed updates, though the concrete transport (such as WebSockets or another streaming mechanism) depends on the implementation. Never assume every GraphQL API supports subscriptions, or that subscriptions replace webhooks/event brokers for enterprise-to-enterprise integration.

## 7. Partial Data and Field Errors: A Key Difference to Understand

In typical REST APIs, clients inspect the HTTP status and parse an error body. GraphQL behaves differently: during execution, **some fields can succeed while others fail**. Consequently, a GraphQL response can contain **both `data` and `errors`**.

Suppose the schema allows `Customer.email: String` (nullable), and the client asks:

~~~graphql
query CustomerContact($id: ID!) {
  order(id: $id) {
    code
    customer {
      name
      email
    }
  }
}
~~~

If field-level authorization denies reading `email`, an illustrative response is:

~~~json
{
  "data": {
    "order": {
      "code": "SO-101",
      "customer": {
        "name": "Sample Customer",
        "email": null
      }
    }
  },
  "errors": [
    {
      "message": "Unable to access email field.",
      "path": ["order", "customer", "email"],
      "extensions": {
        "code": "FIELD_ACCESS_DENIED"
      }
    }
  ]
}
~~~

This illustrates several points:

- `data` still carries the fields that succeeded.
- `errors[].path` pinpoints which field failed.
- `extensions.code` is an **illustrative API extension convention**, not an error code guaranteed identical across all GraphQL servers.
- Because `email` is declared **nullable**, it becomes `null` when that field fails.

If an error hits a **non-null** field (marked `!`), GraphQL triggers **null bubbling** up to the nearest nullable ancestor, potentially nulling out an entire branch or turning `data` itself into `null`. Therefore, nullability (`!`) is a **schema contract commitment** that directly governs partial-response behavior.

Never treat `200 OK` as proof of error-free execution. In many GraphQL-over-HTTP implementations, field-execution errors still return HTTP 200 alongside `data` and `errors`. Syntax/validation failures, HTTP auth failures, gateway errors, or transport failures may return other statuses depending on protocol rules and server policy. Clients should:

1. Check **HTTP status, media type, and transport errors**.
2. Parse the GraphQL payload per contract and inspect **`errors`**.
3. Decide whether `data` is sufficient for the task or requires fallback/error handling.
4. Rely on `extensions.code` if the API publishes stable error codes; never branch logic on human-readable `message` text.

Never expose internal stack traces or cross-tenant details in GraphQL errors. Returning partial errors also never substitutes for resolver-level authorization.

## 8. How GraphQL Differs from Resource-Oriented HTTP APIs

GraphQL and REST are often compared, though remember **GraphQL is a query language and execution model**, whereas **REST is an architectural style**. Resource HTTP APIs often use JSON; GraphQL also commonly runs over HTTP. Choosing between them is rarely "one is universally better."

| Criterion | Typical Resource-Oriented HTTP API | Typical GraphQL API |
| --- | --- | --- |
| **Specifying needed data** | Endpoint defines representation; optional `fields`/`include` params if designed | Client writes a selection set against the schema |
| **Resources and actions** | Distinguished by HTTP method and path, e.g. `GET /orders/{id}` | Operations and root fields such as `order(id: ...)` |
| **Fetching related data** | Multiple endpoint calls or composite endpoints | Nested field selection in one operation |
| **Contract description** | Usually OpenAPI for endpoints, schemas, and statuses | GraphQL schema defining types, fields, and arguments |
| **Error handling** | Primarily HTTP statuses and structured error bodies | Inspects HTTP status plus `errors`, with possible partial `data` |
| **HTTP caching** | Naturally supported for suitable `GET` endpoints | Requires dedicated design for operation hashing, transport, and cache policies |
| **Server complexity** | Can multiply endpoints/representations | Resolvers, depth/complexity caps, and backend orchestration |
| **Access control** | Usually per endpoint and resource | Enforced per operation, object, and individual field where appropriate |

GraphQL shines when diverse UIs or consumers need **different field subsets from a rich data graph** and traverse relationships flexibly. However, when an integration consists of a few stable operations, explicit HTTP endpoints are often simpler to build, test, and operate.

**One GraphQL operation does not equal one data-store query.** Deep nesting can fan out into many backend or database calls. Fewer HTTP round trips do not automatically mean lower total latency or lower operational cost.

## 9. Security, Reliability, and Performance When Clients Choose Fields

Letting clients pick arbitrary field combinations increases flexibility—and widens the surface requiring safeguards.

### 9.1. Authorization on Selected Data

A schema exposing `customer.email` does not mean every caller may read it. The server must enforce:

- Caller identity and operation permissions.
- Access rights to the specific **order, customer, and tenant**.
- **Field-level permissions** for sensitive attributes such as emails, phone numbers, and financial data.

Never rely on hiding a UI button or omitting a field from one client's query as security. Another caller can craft its own query directly. All data access checks belong on the server.

### 9.2. Depth, Complexity, and Rate Limits

Clients can request deeply nested branches or huge lists. Servers therefore typically enforce:

| Control | Purpose |
| --- | --- |
| **Pagination and `first` caps** | Prevent fetching oversized lists in one call |
| **Query depth limits** | Block deeply nested queries that explode execution cost |
| **Query cost analysis** | Estimate and reject operations exceeding budget |
| **Timeouts and rate limits** | Protect resources under concurrent client traffic |
| **Persisted operations / allowlists** where suitable | Restrict executable queries in fixed-scope integrations |
| **Safe logging and tracing** | Identify expensive queries and trace errors without leaking sensitive data |

Exact thresholds depend on real workloads; GraphQL has no universal default depth or cost limit.

### 9.3. The N+1 Problem and How to Mitigate It

Suppose a query fetches 30 orders along with each customer's name. A naive resolver implementation might:

1. Query the list of 30 orders **once**.
2. Query the customer separately **once per order**.
3. Execute **31 backend round trips** instead of batching properly.

This is the **N+1 problem**. Batching/coalescing loaders, per-request caching, well-structured resolvers, and backend coordination reduce this cost. GraphQL does not eliminate N+1 automatically.

Caching also spans layers: persisted query results, client normalized caches, per-request dataloaders, and HTTP caches when transport supports them. Any cache holding account- or tenant-scoped data must guarantee **zero cross-caller data leakage**.

### 9.4. Reliability and Retries

For **read queries**, retries may be safe on transient errors if service policy allows. For **write mutations**, a timeout never proves the action failed. The contract must clarify:

- How idempotency keys or business identifiers prevent duplicate writes.
- How to query outcome after a lost response.
- Which errors are retryable, timeouts, and retry caps.
- Partial `data` behavior and how clients handle it.

Never automatically retry every response containing `errors`: `FIELD_ACCESS_DENIED` will not resolve on retry, and validation errors require fixing inputs.

## 10. Schema as an Evolving Contract

GraphQL lets clients pick only the fields they need, turning those fields into **contract dependencies**. For example, a partner relies on `order.status` to drive fulfillment UI: removing or changing that field's type breaks the partner's queries.

Common schema changes:

| Schema Change | Compatibility Consideration |
| --- | --- |
| **Add a new field** to a type | Usually safe for older operations since clients receive only selected fields |
| **Remove or rename an active field** | Typically a breaking change: old queries fail validation |
| **Change `String` to `Int`** | Breaks queries or client result parsing |
| **Change field nullability** | Alters error bubbling and partial-data behavior; analyze direction and usage |
| **Add an enum value** | Clients assuming a closed enum set may fail on new values |
| **Add a required argument** to an existing field | Breaks existing operations omitting that argument |

Many GraphQL APIs evolve via **incremental schema extension** rather than endpoint-wide versioning. Before removing a field, mark it deprecated in the schema:

~~~graphql
type Order {
  id: ID!
  code: String!
  oldStatus: String @deprecated(reason: "Use status instead")
  status: OrderStatus!
}
~~~

Deprecation is only a **notice and migration aid**—it does not make deleting the field backward-compatible. Track which clients still query it, communicate migration timelines, and enforce agreed sunset dates.

Beyond the schema, document **business semantics**: what `PENDING` means, maximum data staleness, monetary units, authorization rules, error conditions, and retry policies. A typed schema is essential, yet does not capture the full integration contract.

## 11. Practice Scenario: Selecting Data for Three Needs

Suppose sales system **A** calls a GraphQL API on order system **B**. Team A needs three screens:

| Screen / Task | Needed Data | Selection Strategy in GraphQL |
| --- | --- | --- |
| Order list | `id`, `code`, `status` | Select only these fields inside paginated `orders` |
| Order detail | `code`, `total`, `customer.name`, `items` | Select matching nested branches in `order(id: ...)` |
| Progress updates | `id`, `status` over time | Poll query; use subscription if B supports and agrees on it |

### 11.1. Designing the List Query

To paginate forward, the client also selects **`pageInfo`**:

~~~graphql
query OrderPage($count: Int!, $cursor: String) {
  orders(first: $count, after: $cursor) {
    edges {
      cursor
      node {
        id
        code
        status
      }
    }
    pageInfo {
      endCursor
      hasNextPage
    }
  }
}
~~~

Illustrative variables:

~~~json
{
  "count": 20,
  "cursor": null
}
~~~

`pageInfo.hasNextPage` indicates whether more data may follow; `endCursor` is passed to fetch the next page per API convention. Clients must not fabricate cursors from IDs or assume order stays fixed while underlying records mutate. Provider B must document max `count`, invalid cursor errors, and pagination consistency rules.

### 11.2. Checks Before Production Integration

- **Contract conformance:** selected fields exist in schema, arguments are valid, queries retrieve needed UI fields.
- **No over-exposure:** omit unneeded fields; server still enforces order, customer, and sensitive-field permissions.
- **Controlled performance:** cap `count`, watch nesting depth, eliminate N+1 in resolvers.
- **Accurate error reading:** clients inspect HTTP status, `data`, `errors`, and nullable fields.
- **Unambiguous semantics:** order statuses, monetary units, timestamps, and IDs are well defined.
- **Compatibility:** when schemas change, run tests catching invalid client operations or unhandled enum values.

## 12. Common Misconceptions About GraphQL

| Misconception | Accurate Understanding |
| --- | --- |
| "GraphQL is a database." | GraphQL is an API/query layer; data can come from databases, services, caches, or multiple sources |
| "GraphQL always has only one URL." | A single HTTP endpoint is a common convention, not a requirement of the language |
| "One query equals one database query." | One operation can invoke many resolvers and numerous backend/database calls |
| "Having a schema makes it automatically secure." | Schemas describe types and fields; authorization and cost limits must be implemented separately |
| "Clients pick their fields, so response design isn't needed." | You still must design schemas, relationships, nullability, and error interpretation |
| "GraphQL eliminates all over-fetching." | Clients limit response fields; unoptimized servers may still over-fetch internally |
| "HTTP 200 means GraphQL had no errors." | Responses may carry partial `data` alongside `errors` |
| "Mutations are POST, so retry freely." | Mutations are not idempotent by default; define explicit retry contracts |
| "Adding a field never affects clients." | Usually safe, though permissions, performance, and semantic shifts must still be checked |

### Self-Check Questions

**Question 1:** If a screen only needs `order.code` and `order.status`, should the query select `customer`, `items`, and `total`?

**Answer:** No. Include only those two fields in the selection set; avoiding unused data is a key strength of GraphQL when clients have differing needs.

**Question 2:** An HTTP 200 response returns `data.order.customer.email = null` plus an entry in `errors`. Can the client assume all data is complete?

**Answer:** No. Inspect `errors` and check whether the missing field matters for the current flow; a nullable field can be `null` either legitimately or due to an error, so read both the contract and error info.

**Question 3:** A query fetches 50 orders and each order's customer. Because it is a single HTTP request, is it guaranteed to be fast?

**Answer:** No. Resolvers may trigger many sequential backend calls (N+1), so pagination, batched resolvers, and cost caps remain essential.

**Question 4:** A client never queries the sensitive email field; can the server skip authorization checks on `email`?

**Answer:** No. Another client can add `email` to its query at any time. The server must enforce permissions on every access.

## 13. GraphQL Integration Design Checklist

- [ ] Confirmed whether clients genuinely benefit from flexible field selection across varied screens.
- [ ] Schema defines types, relationships, arguments, enums, nullability, and business constraints clearly.
- [ ] Queries select minimal required fields and use variables rather than string interpolation.
- [ ] Lists define pagination, count caps, and cursor behavior.
- [ ] Mutations enforce authorization, validation, and appropriate duplicate-write protection.
- [ ] Clients distinguish HTTP/transport errors from GraphQL errors, handling partial `data` and `errors`.
- [ ] Server enforces authentication, tenant/object/field-level authorization, and query complexity limits.
- [ ] Resolvers are profiled, N+1-mitigated, and cached safely per isolation scope.
- [ ] Deprecation process, schema-change notifications, and client operation tests are established.
- [ ] Contract documents operational limits/SLOs if applicable, status meanings, retries, and compatibility rules.

## 14. Takeaways

GraphQL lets clients **declare the exact data they want via selection sets** against a **typed schema**, allowing one model to serve multiple screens or integrators with distinct needs. `query` handles reads, `mutation` handles state-changing operations, and `subscription` models pushed updates when implemented. GraphQL does not automatically guarantee performance or security: **schemas, access control, query cost, error handling, nullability, retries, and compatibility** remain core parts of the API contract. Adopt GraphQL only when data-selection flexibility delivers enough value to justify its design and operational cost.

**References:** *GraphQL Specification* (query language, schema, and execution), learning guides at graphql.org/learn, and *GraphQL over HTTP* for transport conventions. All endpoints, payloads, and business rules in this lesson are illustrative examples.
