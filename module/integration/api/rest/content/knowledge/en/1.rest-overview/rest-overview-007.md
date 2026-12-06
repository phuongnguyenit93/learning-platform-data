# Comparing REST with SOAP, GraphQL, gRPC, and Event-Driven Integration

## Objectives and Scope

In the **Overview** chapter of the **INTEGRATION_API_REST** module, this lesson places REST alongside SOAP, GraphQL, gRPC, and event-driven integration to explain which problem each approach solves, how they exchange data, and what trade-offs they entail.

The module focuses on REST API design based on resources, URIs, HTTP methods and status codes, with clear data contracts. Comparing these styles helps you understand when resource-based design fits, when a complementary model is needed, and how to position REST inside a Java/Spring system or equivalent technology. Pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing are touched upon for orientation; this lesson does not dive into detailed implementation of every technology.

After this lesson, you will be able to:

- Distinguish an architectural style, a messaging protocol, a query language, an RPC framework, and an integration model.
- Compare the same business flow using REST, SOAP, GraphQL, gRPC, and events.
- Explain the impact of synchronous, asynchronous, timeouts, retries, and data consistency.
- Choose a combination suited to API consumers and business requirements, rather than choosing by technology name.

## 1. Comparing concepts at different layers

These five terms are not five protocols directly interchangeable in every situation.

| Approach | Nature | Focus of the contract |
| --- | --- | --- |
| REST | Architectural style for distributed systems | Resources, representations, and uniform interaction interface |
| SOAP | XML-based structured message-exchange protocol | Envelope, optional header, body, and SOAP Faults |
| GraphQL | API query language and execution rules over a typed schema | Fields requested by clients, data types, and operations |
| gRPC | Remote Procedure Call communication framework | Services, methods, request and response types |
| Event-driven integration | Collaboration model via notifications about things that happened | Event meaning, schema, publishing, and consumption |

REST is typically applied over HTTP. SOAP can use HTTP as a transport mechanism but is not restricted to HTTP. GraphQL is usually served over HTTP and may use separate mechanisms for subscriptions. gRPC typically uses HTTP/2 and Protocol Buffers. Event integration often uses brokers or log platforms, though events can also be delivered via HTTP webhooks.

Because these concepts operate at different layers, a system can simultaneously expose a REST API, call a service via gRPC, and emit events. A GraphQL subscription can also draw data from an underlying event stream; it does not turn into a durable queue merely because data is pushed to clients.

What matters for comparison is the **unit of interaction, contract, processing lifecycle, and operational model** of each option.

## 2. Using the same business domain to compare

Suppose a sales system needs to perform four tasks:

1. Create an order consisting of product IDs and quantities.
2. Read order status.
3. Communicate with the inventory service.
4. Let the notification and analytics services know that an order was created.

Order `ord-123` may enter `PENDING` status after creation. That only states the order exists and awaits subsequent steps; it does not mean payment, inventory reservation, or delivery succeeded.

Across all approaches, the contract must still answer common questions:

- Who is permitted to create and read this order?
- Must `quantity` be a positive integer?
- Does creating an order guarantee immediate inventory reservation?
- What must the client do if no response arrives?
- Will resending the request create a duplicate order?
- If the data format changes, will existing consumers continue working?

No technology answers these questions completely just by being chosen.

## 3. REST: interacting with resources via HTTP semantics

### 3.1. How business logic is expressed

With a resource-oriented design over HTTP, a client can create an order via:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{
  "items": [
    { "productId": "prd-10", "quantity": 2 }
  ]
}
```

If the order resource was created, the server returns:

```http
HTTP/1.1 201 Created
Location: /orders/ord-123
Content-Type: application/json

{
  "id": "ord-123",
  "status": "PENDING"
}
```

The client reads it back with `GET /orders/ord-123`. URIs identify resources, while HTTP methods and status codes help express requests and outcomes.

An API does not become REST simply by having noun-based URIs and returning JSON. REST also includes client–server, stateless, cache, uniform interface, layered system, and optional code-on-demand constraints. Uniform interface includes hypermedia guiding subsequent interactions. The simple example above illustrates resource design, without proving the entire system obeys all REST constraints.

### 3.2. Strengths and costs

REST over HTTP enables leveraging standard semantics of methods, status codes, headers, conditional caching, and intermediary layers. HTTP contracts are easily inspected with common tools and can be described with OpenAPI.

The cost lies in modeling resources and standardizing conventions: pagination, filtering, error representations, state transitions, and idempotency. None of these appear automatically when adding `@RestController` in Spring.

A screen needing data from multiple resources might call several endpoints, or use an appropriate composite endpoint. That is a design decision, not proof that REST always causes excessive round trips. REST does not prohibit a server from returning composite representations or supporting field selection per contract.

Caching is also not automatically right for every resource. Order data is usually tied to access permissions; reusability of responses must be declared appropriately rather than inferred solely from the `GET` method.

## 4. SOAP: contract-based XML message exchange

### 4.1. Envelope and business operations

SOAP defines an XML envelope. The header is optional for extension metadata; the body carries the payload to process or a SOAP Fault. SOAP does not force every interaction to be treated like a function call; it also supports document-style message organization.

Example of a SOAP 1.2 request over HTTP, with the body defined by a business contract:

```http
POST /OrderService HTTP/1.1
Host: partner.example.test
Content-Type: application/soap+xml; charset=utf-8; action="urn:orders:CreateOrder"

<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"
               xmlns:ord="urn:orders">
  <soap:Body>
    <ord:CreateOrderRequest>
      <ord:Item>
        <ord:ProductId>prd-10</ord:ProductId>
        <ord:Quantity>2</ord:Quantity>
      </ord:Item>
    </ord:CreateOrderRequest>
  </soap:Body>
</soap:Envelope>
```

The envelope namespace and media type in the example belong to SOAP 1.2; do not arbitrarily mix them with SOAP 1.1 envelopes or header conventions. The name `CreateOrderRequest`, namespace `urn:orders`, and `Item` structure belong to the example contract, not defined by SOAP itself.

SOAP services commonly use WSDL to describe services, operations, messages, and bindings; XML Schema can describe the associated data structures. Tooling can generate client and server code from that contract.

### 4.2. Strengths and costs

SOAP is worth considering when a partner already has WSDL contracts, XML data types, and corresponding integration tooling. An organization may rely on extension standards in the WS-* family for specific requirements.

Capabilities such as message-level security, reliable messaging, or transaction coordination belong to additional standards and configurations. Using basic SOAP does not automatically guarantee them.

Costs typically involve managing XML, namespaces, schemas, bindings, and extension compatibility. Envelopes and XML can produce larger payloads than some other representations for the same data, though performance conclusions require measuring actual messages and infrastructure.

SOAP has its own Fault mechanism. When transported over HTTP, you must distinguish HTTP errors, envelope parsing errors, and business errors inside the message. Checking only whether the client received an XML response is not enough to determine the call succeeded.

In the Java ecosystem, SOAP can be implemented or consumed with appropriate tooling, such as Spring Web Services or a WSDL-capable toolkit. Tool selection must align with the partner's exact bindings and requirements.

## 5. GraphQL: client selects data over a typed schema

### 5.1. Schema and requested field sets

GraphQL lets clients describe the shape of data to retrieve from a schema published by the server. It is not a direct query language for arbitrary databases, and clients can only access fields permitted by the schema and execution logic.

Example operation to read an order:

```graphql
query OrderDetail($id: ID!) {
  order(id: $id) {
    id
    status
    items {
      productId
      quantity
    }
  }
}
```

Corresponding variables:

```json
{
  "id": "ord-123"
}
```

The server may return:

```json
{
  "data": {
    "order": {
      "id": "ord-123",
      "status": "PENDING",
      "items": [
        { "productId": "prd-10", "quantity": 2 }
      ]
    }
  }
}
```

Another screen might select only `id` and `status`. This reduces unneeded payload compared to a fixed response containing many fields. However, a client selecting fewer fields does not automatically ensure the server queries the database less; resolvers and data-access layers still need proper design.

### 5.2. Mutations, errors, and caching

GraphQL distinguishes queries, mutations, and subscriptions. Example mutation, assuming the schema defines the corresponding input and fields:

```graphql
mutation CreateOrder($input: CreateOrderInput!) {
  createOrder(input: $input) {
    id
    status
  }
}
```

A mutation does not automatically create a transaction spanning multiple services, does not prevent duplicates on retry, and does not guarantee all side effects roll back if one step fails. Those belong to implementation and business contracts.

A GraphQL server can aggregate data from databases, REST APIs, or other services. If each order or item triggers a separate query, the server can hit the N+1 problem: one initial query triggers many sub-queries. Batching and resolver design address this, though GraphQL does not eliminate it automatically.

Over HTTP, many implementations expose a single endpoint such as `/graphql`. That path is an implementation convention, not the sole defining feature of GraphQL. Queries can be transported via `GET` under supporting contracts; one cannot assume every GraphQL operation must use `POST` or is uncacheable.

Compared to `GET` over stable resource URIs, shared caching may need extra design around operations, variables, caller identity, and transport format. Clients can also maintain private caches keyed by data identifiers.

A GraphQL response can contain both `data` and `errors` for partial results. Clients must inspect this content alongside HTTP status codes; do not assume every `200` response has complete data, or that every GraphQL error is always returned with `200`.

GraphQL suits UIs needing varied data shapes and frequent changes in aggregation. In return, the server must manage query cost, object- or field-level authorization, resolver observability, and schema evolution. In Java/Spring, Spring for GraphQL is one option for integrating this model into applications.

## 6. gRPC: calling services with typed contracts

### 6.1. Services and messages

gRPC organizes APIs into services and remote methods. The common usage defines contracts in Protocol Buffers and generates client/server code for supported languages.

An illustrative contract:

```proto
syntax = "proto3";

package orders.v1;

service OrderService {
  rpc CreateOrder(CreateOrderRequest) returns (Order);
  rpc GetOrder(GetOrderRequest) returns (Order);
}

message OrderItem {
  string product_id = 1;
  int32 quantity = 2;
}

message CreateOrderRequest {
  repeated OrderItem items = 1;
}

message GetOrderRequest {
  string order_id = 1;
}

message Order {
  string id = 1;
  string status = 2;
  repeated OrderItem items = 3;
}
```

The client calls `OrderService.GetOrder` with a `GetOrderRequest` and receives an `Order`. From the client's perspective, it is invoking a typed method rather than picking HTTP methods to interact with resource URIs.

The numbers `1`, `2`, `3` are field numbers in the Protocol Buffers contract. They identify fields on the wire; they cannot be arbitrarily changed or reused just because a field name changed. Typed contracts also do not guarantee `quantity` is positive: that business rule still requires validation.

In Java, generated code provides stubs and message classes. Concrete Java method names follow the code generator's rules; an application does not literally invoke a Java expression named `OrderService.GetOrder` just because the contract uses that syntax.

### 6.2. Streaming, deadlines, and client environments

gRPC supports unary RPC, server streaming, client streaming, and bidirectional streaming. The methods in the example above are unary: one request, one response. Not every gRPC service uses streaming.

HTTP/2 and Protocol Buffers representations often favor typed communication and efficient data transfer. That alone is not enough to assert gRPC is always faster than REST: business execution time, call counts, payload size, network, and connection management all affect results.

gRPC has RPC statuses like `NOT_FOUND` or `DEADLINE_EXCEEDED`. Clients must interpret those statuses via gRPC mechanisms rather than mechanically mapping every error to an HTTP status code.

A deadline states how long the client is willing to wait. If a deadline expires, you cannot assume the server definitely did not create the order or rolled back. The remote call may have caused side effects before the client learned the result; an idempotency contract is still required for retryable operations.

Native gRPC cannot be called from every browser in the same manner as a standard HTTP request using `fetch`. When serving browsers, gRPC-Web, a gateway, or an adaptation API may be needed. Those options carry their own capabilities and costs; evaluate client needs before choosing a public interface.

gRPC is worth considering for inter-service communication needing typed schemas, code generation, or streaming. In exchange, teams must manage code generators, schema compatibility, deadlines, statuses, and protocol-supporting infrastructure.

## 7. Event-driven integration: publishing facts that happened

### 7.1. Distinguish commands from events

A **command** requests a party to perform work, e.g., `CreateOrder`. An **event** announces a fact that already happened, e.g., `OrderCreated`.

Naming can be a clue, but contract meaning decides. A message named `OrderCreated` emitted before creating an order, expecting a consumer to create the order on its behalf, is actually acting as a command despite its past-tense name.

Both commands and events can travel through a message broker. Thus, using a queue or asynchronous processing is not enough to conclude a system uses event-driven integration.

Example of an event after an order has been created:

```json
{
  "eventId": "evt-456",
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "occurredAt": "2026-11-17T03:00:00Z",
  "producer": "orders",
  "aggregateId": "ord-123",
  "data": {
    "orderId": "ord-123",
    "status": "PENDING",
    "items": [
      { "productId": "prd-10", "quantity": 2 }
    ]
  }
}
```

This structure is an illustrative custom envelope, not a mandatory event standard. `eventVersion` is the schema version of the event type in this contract, not the number of times the order has changed. `eventId` identifies a specific event; it does not automatically create duplicate-execution protection in consumers.

`OrderCreated` does not mean `OrderPaid`, `StockReserved`, or `OrderDelivered`. Event names and documentation must precisely state which fact has been confirmed.

### 7.2. Multiple consumers and eventual consistency

After the order is saved, the order service emits the event. The notification service can send alerts; the analytics service updates reports. The producer does not necessarily wait for both consumers to finish before returning the order-creation result to the client.

The benefit is reducing temporal coupling and enabling independent consumers to be added, provided delivery and retention mechanisms support it. However, parties still depend on the meaning and schema of the event.

Data in consumers may lag behind data in the order service. This is a case of **eventual consistency**: replicas or projections update later under designed processing and recovery conditions. Calling it eventual consistency does not guarantee the system will converge; error handling and ensuring events can be reprocessed when needed are still required.

Event-driven integration also does not replace all read APIs. An application may still use REST or GraphQL to read a projection built by a consumer. In that case, the contract must state the observable staleness window users may encounter.

### 7.3. Delivery, ordering, and duplicate handling

Do not assume an arbitrary broker guarantees every event is processed exactly once or preserves global ordering.

- Under at-least-once delivery, the same event can reach a consumer multiple times.
- Ordering may only be guaranteed within a scope such as a partition or key; exact scope depends on the system and configuration.
- Retries can lengthen completion time, while persistently failing events may need isolation and controlled reprocessing.
- Replayability depends on retention duration, storage, and access rights; not every queue is a log permitting arbitrary re-reads.

Consumers can use `eventId` to recognize already-processed events. Recording the processed marker and updating local data must be coordinated properly, such as in the same local transaction when possible. If the marker is recorded first and the application crashes before updating data, redelivery could be erroneously skipped.

For external side effects such as sending notifications through a third-party provider, a local database transaction cannot cover everything. Examine recipient idempotency or result reconciliation. An "exactly once" label on one component does not guarantee the entire business workflow produces effects only once.

### 7.4. Avoiding gaps between saving the order and publishing the event

If the application does two independent steps:

```text
1. Save order to database.
2. Send OrderCreated to broker.
```

the application might crash after step 1. The order exists, yet consumers never receive the event. If it sends first and then the order-saving transaction fails, consumers may receive an event not reflecting committed data.

One way to address this is the **transactional outbox**:

1. Write the order and an outbox record within the same local transaction.
2. A relay process reads committed outbox records and publishes events.
3. The process manages publish state and retries as needed.

An outbox bridges saving state with the intent to emit events, yet the relay process can still publish duplicates. Consumers must still handle duplicates appropriately. An outbox also does not automatically complete inventory reservation, payment, or delivery; those workflows have their own contracts and coordination mechanisms.

## 8. Comparison tables by design question

### 8.1. Contracts and client experience

| Criterion | REST over HTTP | SOAP | GraphQL | gRPC | Events |
| --- | --- | --- | --- | --- | --- |
| Primary unit | Resources and representations | Messages and operations per contract | Fields and operations over a schema | Service methods | Facts that happened |
| Common contract | OpenAPI for the HTTP portion | WSDL and XML Schema | GraphQL schema | `.proto` files | Payload schemas and channel contracts |
| Common way to receive results | HTTP response; optional job tracking | Response or defined exchange pattern | Query/mutation results; subscriptions via supported transport | Unary response or stream | Consumers process independently; no default immediate business response |
| Who chooses data shape? | Server defines representations; may support field selection | Message contract defines it | Client selects fields allowed by schema | Message types in contract | Producer and event contract define it |
| Browser suitability | Usually convenient over HTTP | Callable but requires handling SOAP and browser constraints | Usually convenient via HTTP client | Usually requires adaptation layer for native gRPC | Usually requires suitable API, webhook, or push channel |

OpenAPI is not proof of REST conformance; it can also describe RPC-style HTTP APIs. Event schemas can use JSON Schema, Avro, or Protocol Buffers; contracts like AsyncAPI can additionally describe channels and messages. Contract-description tools do not substitute for specifying business semantics, access permissions, and failure behavior.

### 8.2. Performance, errors, and operations

| Question | What to evaluate |
| --- | --- |
| Which option has fewer calls? | Compare for the exact screen or business flow. REST can have composite endpoints; GraphQL can still make multiple backend calls; RPC can be overly chatty. |
| Which option transfers less data? | Measure real payloads, representations, compression, and needed fields. JSON, XML, or binary does not single-handedly determine total latency. |
| Which option caches better? | REST over HTTP can leverage standard caching when the contract allows; others can cache at the client, application, or suitable transport layer. |
| Can you retry on timeout? | Check idempotency and duplicate-protection mechanisms of the operation. HTTP requests, SOAP calls, GraphQL mutations, gRPC calls, and event handlers can all cause repeated side effects. |
| Is data immediately consistent? | Check transactions, replicas, caches, and update flows. Synchronous does not automatically guarantee cross-service consistency; asynchronous requires specifying lag and convergence. |
| What needs monitoring? | APIs need latency, errors, and tracing. Events additionally need consumer lag, message backlog, retries, duplicates, and reprocessing capability. |

A gRPC unary call still awaits a response even if the client uses an asynchronous programming API. A REST endpoint returning `202 Accepted` can initiate deferred background work. Distinguish **how a program awaits I/O** from **whether the business model is request–response or decoupled in time**.

## 9. Choosing under real-world constraints

| Context | Approach worth considering | Trade-offs to accept or verify |
| --- | --- | --- |
| Order API for multiple apps and integrators | REST over HTTP | Must design resources, HTTP semantics, and consistent conventions |
| Partner mandates an existing WSDL contract | SOAP or SOAP adapter | Must maintain compatibility with partner bindings, schemas, and extensions |
| Multiple screens need varied field sets and aggregated data | GraphQL | Must manage resolvers, query cost, caching, and granular authorization |
| Internal services need typed contracts, codegen, or streaming | gRPC | Needs compatible infrastructure and clients, schema management, deadlines, and retries |
| Multiple parties need to react independently when an order is created | Events | Must manage lag, delivery, duplicates, ordering, and schema evolution |

These are recommendations grounded in problem characteristics, not rules saying "public APIs must be REST" or "internal services must be gRPC." Existing systems, team skills, and partner ecosystems can shift the choice.

Do not replace a required response with an event merely to call the system asynchronous. If the user must know immediately whether inventory reservation succeeded, the contract must clearly specify when that result is available. You can wait on a synchronous step, or create a trackable job; an announcement saying "request received" must not be presented as "inventory reserved successfully."

Similarly, if the API returns `201 Created` for an order while inventory is processed later, documentation must accurately describe the `PENDING` state. If returning `202 Accepted` for continued processing, state clearly how clients track the final outcome and errors.

## 10. Combining multiple approaches in one system

An illustrative architecture could look like this:

```mermaid
flowchart LR
    Client["Client app"] -->|REST or GraphQL| API["API & orchestration"]
    Partner["Partner"] -->|SOAP| Adapter["Partner adapter"]
    Adapter --> API
    API -->|gRPC| Inventory["Inventory service"]
    API --> Store[("Orders & outbox")]
    Store --> Publisher["Outbox publisher"]
    Publisher -->|OrderCreated| Broker["Broker"]
    Broker --> Notify["Notification service"]
    Broker --> Analytics["Analytics service"]
```

The diagram shows communication boundaries; it does not mandate all steps run inside a single transaction. The flow can be designed as follows:

1. The client submits an order-creation request and receives a result per the REST or GraphQL contract.
2. The business layer authenticates the request, checks authorization, and coordinates order creation. If inventory is called, the contract must clarify which outcome is awaited.
3. The order and outbox record are written in an appropriate local transaction.
4. The outbox publisher sends `OrderCreated` to the broker.
5. Notification and analytics process according to each consumer's capabilities.

The SOAP adapter translates the partner's contract to the internal business model. It should not merely convert XML to JSON while stripping error meanings, identifiers, or retry rules from the original contract.

In a Java/Spring application, HTTP, SOAP, GraphQL, gRPC handlers, or message listeners can invoke a shared business layer. Logic like "shipped orders cannot be canceled" must be protected in the appropriate business execution layer, rather than residing only in one controller and getting bypassed when requests arrive via a listener.

Maintaining multiple interfaces also carries costs: extra contracts, tooling, observability, and testing. Add an interface only when it meets a concrete need, such as partner compatibility, UI data aggregation, or event distribution to multiple consumers.

## 11. Criteria to check for every option

### 11.1. Data contracts and evolution

A field with the same name does not necessarily carry the same meaning across interfaces. Define units, valid values, optionality or nullability, and identifiers. For instance, `status: PENDING` must share consistent meaning across REST responses, gRPC messages, and events.

Schema changes must be evaluated from existing consumers' perspectives. GraphQL allowing field additions, Protocol Buffers using field numbers, or XML having schemas does not make every change compatible. Changing types, changing semantics, removing fields, or changing error behavior can still break clients.

For retained events, new consumers might also have to read old payloads. Versioning strategies must therefore consider historical published data, not just currently running producers and consumers.

### 11.2. Authentication, authorization, and data

Every approach must verify identity and permission to perform business actions. A GraphQL resolver must not return another person's order just because the client knows the ID; a gRPC service must not trust every caller simply because it sits on an internal network.

For events, control publish and read permissions on channels as well as what data enters messages. Consumers may store or replay payloads longer than an HTTP request; include data appropriate to integration needs and system policies.

SOAP supporting extensions or gRPC having metadata transport mechanisms does not mean business authorization is implemented. Mechanisms for passing credentials and deciding what a caller may do are two parts that must work together.

### 11.3. Testing at the right boundaries

| Interface | What contract tests should cover |
| --- | --- |
| REST over HTTP | Methods, URIs, statuses, headers, schemas, and resource permissions |
| SOAP | Namespaces, XML schemas, messages or operations, Faults, and supported bindings |
| GraphQL | Operation validation, allowed fields, partial data, errors, and access permissions |
| gRPC | Messages, RPC statuses, deadlines, compatibility, and stream behavior if applicable |
| Events | Schemas, emission-point semantics, duplicates, retries, ordering within promised scope, and handling old payloads |

Beyond contract tests, test business invariants such as not creating duplicate orders when exercising the promised retry mechanism. A valid schema does not prove the business workflow is correct.

## 12. How to self-evaluate an integration decision

Before choosing, write brief answers to the following questions:

1. **Who is the consumer?** Browsers, mobile apps, internal services, or partners with existing contracts?
2. **What does the client need?** Read resources, pick data shapes, invoke typed operations, or receive notifications about an occurrence?
3. **When is the final outcome ready?** In the current response, via a tracking API, or after consumers process it?
4. **What happens if connectivity drops?** Which side knows whether work executed, can it be retried, and what deduplication exists?
5. **How stale can data be?** Is immediately reading newly written state from the authoritative source required?
6. **Can the team operate it?** Are tooling, observability, contract tests, and schema-change processes ready?

For example, a requirement saying "app reads order status, partner uses WSDL, analytics receives new orders" does not need a single technology replacing everything. REST can serve order reads, SOAP fulfills the partner contract, and events distribute the `OrderCreated` fact to analytics. Design quality lies in clear boundaries and explicit guarantees among them.
