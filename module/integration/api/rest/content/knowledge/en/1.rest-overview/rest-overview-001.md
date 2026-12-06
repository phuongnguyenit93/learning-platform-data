# What Is REST and the Distributed Systems Architecture Problem

## Lesson Objectives

A function call within the same process usually feels straightforward: pass arguments, execute, and receive the result. When that functionality lives on another machine and must cross a network, the designer must answer many additional questions: what if the response arrives slowly, what if the request was processed but the connection drops, and what if multiple applications modify data concurrently?

This lesson introduces REST in that context. This is the overview of the **INTEGRATION_API_REST** module, aimed at designing APIs based on resources, URIs, HTTP methods and status codes, along with clear data contracts. Topics such as pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing will be positioned within the overall architectural picture before diving deeper in subsequent lessons.

After this lesson, you will be able to:

- Explain what REST is and distinguish REST from HTTP, JSON, or CRUD.
- Distinguish between resource, URI, representation, and application state.
- Identify the constraints of REST, especially stateless and uniform interface.
- Explain the problems caused by network communication and the boundaries of what REST solves.
- Read a simple HTTP exchange and evaluate basic design decisions.
- Relate these concepts to implementation using Java/Spring or equivalent technology.

## 1. Starting from an ordering system

Suppose a sales application has a browser, a mobile app, an order management service, and a payment service.

```mermaid
flowchart LR
    Web["Browser"] --> Gateway["Gateway / reverse proxy"]
    Mobile["Mobile app"] --> Gateway
    Gateway --> Orders["Order service"]
    Orders --> DB[("Database")]
    Orders --> Payment["Payment service"]
```

The user clicks "Place Order". The application sends an order-creation request over the network. The order service validates the data, saves the order, and returns the result. On a successful turn, the entire process may take only a few hundred milliseconds.

However, each component can behave differently:

- The browser has a weak network connection.
- The gateway times out while the order service is still processing.
- The order service saves the data successfully, but the response is lost.
- The payment service is temporarily unavailable.
- Two devices update the same order concurrently.
- A data replica or cache has not yet seen the latest change.

Components exchanging information over a network form a distributed system, even if the development team merely calls it "an app with a backend." You do not need to deploy dozens of microservices to encounter these issues.

### 1.1. How do network calls differ from function calls?

| Aspect | In-process | Over the network |
| --- | --- | --- |
| Data transfer | Can pass object references directly | Must serialize into messages according to a contract |
| Latency | Usually lower and more predictable | Variable due to network paths, queues, and load |
| Failures | Mostly observed within the running process | Can partially fail, drop connections, or lose responses |
| Versioning | Typically updated together in a single deployment | Client and server can be updated independently |
| Unknown outcomes | Can use in-process mechanisms to track | Timeouts can leave the client unsure whether an operation completed |
| Interaction cost | Many small calls may be acceptable | Multiple round trips increase overall latency |

API design is therefore not just renaming a Java method to a URL path. An API must provide an interaction model that independent applications can understand, operate, and evolve over the long term.

## 2. REST is an architectural style

**REST** stands for **Representational State Transfer**. Roy Fielding presented this architectural style in his 2000 dissertation while describing the architectural principles of the Web.

REST is a set of constraints applied to how components in a distributed system interact with one another. Those constraints target properties such as scalability, independent evolvability, message visibility, and the ability to leverage intermediary components.

In this module, the practical context is primarily APIs running over HTTP. HTTP provides methods, URIs, headers, status codes, and caching mechanisms to realize many of REST's ideas.

Concepts frequently conflated should be separated:

| Concept | Role |
| --- | --- |
| REST | Architectural style describing interaction constraints |
| HTTP | Protocol with request, response, method, and status code semantics |
| URI | Mechanism for identifying resources; in HTTP examples usually appears as a URL |
| JSON | A data representation format |
| CRUD | Operations to create, read, update, and delete data |
| Spring MVC | Technology that can be used to implement an HTTP API |

An API using HTTP and JSON is not enough to conclude that it complies with REST. Similarly, naming a class `RestController` or setting a URL to `/api/v1/orders` does not automatically create architectural properties.

REST also does not require a resource to correspond to a database table, does not mandate JSON, and does not require a system to be split into microservices.

## 3. Resource, URI, and representation

### 3.1. Resource: what is being talked about?

A **resource** is a concept that an API allows identifying and interacting with. A resource can be:

- A specific order.
- A collection of orders.
- The current user's profile.
- The result of a report export job.
- An order cancellation request.

Examples:

| Resource | Illustrative URI |
| --- | --- |
| Collection of orders | `/orders` |
| Order with identifier 842 | `/orders/842` |
| Line items belonging to order 842 | `/orders/842/items` |
| A report export job | `/report-jobs/job-73` |

A resource is an external communication model. Data representing an order may be aggregated from multiple tables, a cache, or multiple services.

Using nouns in URIs is a helpful convention for clarifying resources. However, "URIs with nouns" is only a very small part of design; access permissions, methods, responses, and state transitions determine how clients actually interact.

### 3.2. Representation: how is a resource expressed?

When a client reads an order, the client receives a **representation**, which is the expression of the resource at the time the request is processed.

```http
GET /orders/842 HTTP/1.1
Host: api.example.com
Accept: application/json
```

A response might take the following form; HTTP examples in this lesson omit certain transport headers:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "842",
  "status": "PENDING_PAYMENT",
  "total": {
    "amount": 450000,
    "currency": "VND"
  }
}
```

Here:

- The resource is order 842.
- The URI identifying the resource is `https://api.example.com/orders/842`.
- JSON is a representation of the order.
- `Content-Type` describes the format of the returned representation.
- `Accept` indicates the content type the client prefers to receive.

The client does not receive a live Java object inside the server, nor does it receive direct access to a database record. The client receives a message according to the API contract.

Representations often need to hide storage details and internal information. For instance, the API may return `status` and `total` while omitting internal foreign keys, authentication secrets, or private staff notes.

### 3.3. Resource state and application state

These two types of state are related but not identical:

- **Resource state** is the state of a resource, such as an order being `PENDING_PAYMENT` or `SHIPPED`. The server can store that state in a database.
- **Application state** is the state of the client's interaction progress: which list is being viewed, which order was selected, whether it is following a link to pay or returning to the previous page.

REST aims for the client to drive interaction progress using representations and controls provided by the server, such as links or forms. The server still manages data and enforces business rules.

This distinction is critical when discussing the stateless constraint: **stateless does not mean the server cannot save orders or cannot use a database**.

## 4. Core constraints of REST

REST is commonly presented with the six constraints below. The first five constraints are required in the REST style; code on demand is optional.

| Constraint | Core meaning | Benefits and costs to weigh |
| --- | --- | --- |
| Client–server | Separates user-interface responsibilities from data and service provision | Easier for both sides to evolve independently, though the contract must be maintained |
| Stateless | Each request carries enough context to be understood; the server does not rely on an implicit client conversational session across requests | Easier to distribute requests, may increase repeated data in each request |
| Cache | Response metadata indicates whether it can be stored and reused | Reduces latency and load, while requiring staleness and reuse-scope management |
| Uniform interface | Interaction occurs through a uniform interface instead of custom protocols per feature | Reduces coupling to specific implementations, sometimes less optimal for a specialized task |
| Layered system | Components interact only with their immediate layer without needing to know the entire chain behind it | Enables proxies, gateways, caches, and load balancers, while adding latency and failure points |
| Code on demand, optional | Server can send executable code to extend client capabilities | Increases flexibility but reduces full visibility from data messages alone |

### 4.1. Client–server: dividing responsibilities through a contract

The mobile app decides how to display an order. The order service decides which data is exposed and which business operations are valid.

If the API publishes a stable contract, the server can change how data is stored without forcing the client to change. The client can also redesign its UI without needing changes to the server's database structure.

This independence holds only insofar as the contract remains compatible. Changing a field's meaning, removing a field a client relies on, or altering access permissions can still break integration.

### 4.2. Stateless: requests carry their own context

Consider a protocol with implicit conversation state:

```text
Request 1: Select order 842.
Request 2: Return the selected order.
```

If the server only understands the second request thanks to a session variable created during the first request, another instance cannot handle it independently without sharing that session.

A more context-explicit interaction is:

```http
GET /orders/842 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

The request specifies the resource, method, and authentication credentials required for processing. The server can still look up the user, permissions, token status, and order in data stores.

Stateless is not synonymous with:

- No business state on the server.
- No caches or databases.
- Mandatory use of JWT.
- Tokens always being verified purely locally.
- Never having sessions in any web application.

The criterion to evaluate is whether the API depends on an implicit client conversational context kept across requests. Business data with an explicit identifier, such as a shopping cart `/carts/cart-7`, can still be persisted on the server.

### 4.3. Cache: declaring how responses may be reused

A response can be reused to avoid calling the server repeatedly, but reusability must be determined according to semantics and cache directives.

Example with publicly shareable catalog data:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-r17"

{
  "items": [
    { "id": "book-1", "name": "Notebook" }
  ]
}
```

Under appropriate conditions, a cache can treat the response as fresh for the specified duration, calculated from response age. `ETag` is a validator enabling the client or cache to ask whether the representation has changed.

For sensitive data, the policy may be `Cache-Control: no-store`. Using `private` means shared caches must not store it; this directive does not replace authentication, authorization, or sensitive-data handling on the client.

Cache design always involves a trade-off: reducing latency may mean accepting stale data for a period. REST provides a framework to express that trade-off; it does not make all copies synchronize instantaneously.

### 4.4. Uniform interface: a consistent interface

This is the defining part of REST. Uniform interface has four aspects:

1. **Resource identification**: the client can designate the resource to interact with.
2. **Manipulation of resources through representations**: representations and metadata supply the information required for permitted operations.
3. **Self-descriptive messages**: methods, status codes, headers, media types, and content help recipients understand how to process messages per the contract.
4. **Hypermedia as the engine of application state**: the client discovers and executes state transitions via controls in representations.

In HTTP, `GET`, `POST`, `PUT`, `DELETE` along with status codes and headers create shared semantics. Clients, proxies, and observability tools can use those semantics without understanding the entire business codebase.

For example, using `GET /orders/842/cancel` to cancel an order violates expectations about GET's safety. Link checkers or prefetchers might invoke the URI without knowing they are triggering a business state change.

#### How far should hypermedia be understood?

An illustrative representation can provide operations based on the current state:

```json
{
  "id": "842",
  "status": "PENDING_PAYMENT",
  "links": [
    {
      "rel": "self",
      "href": "/orders/842"
    },
    {
      "rel": "create-payment",
      "href": "/orders/842/payments",
      "method": "POST"
    }
  ]
}
```

In the example contract, `create-payment` means creating a payment request. When the state changes, the server can supply a different set of controls. The client understands relations and control types defined in the media type or application conventions, instead of constructing every URI from hardcoded strings.

The `links` structure, `method` field, and `create-payment` relation above are illustrative conventions, not keywords inherently understood by JSON or HTTP. Simply adding a links array does not prove the entire API satisfies the hypermedia constraint.

Many real-world APIs use resources and HTTP semantics with little or no hypermedia. They can be accurately described as "resource-oriented HTTP APIs," specifying which REST constraints they apply. Hypermedia should not be treated as an optional REST constraint.

Controls in responses assist the client, yet the server must still check permissions and business state on every request. The presence of a link does not guarantee the operation will remain valid a few seconds later.

### 4.5. Layered system: intermediaries may be present

The client may connect to a gateway, the gateway forwards to a service, and a response may come from a valid cache. The client does not need to know the internal deployment topology to understand the external contract.

Intermediary layers can handle TLS termination, rate limiting, routing, load balancing, or caching. However, more layers can also increase latency, make errors harder to trace, and cause mismatches between layer timeouts.

Layered system does not require a project to have a gateway, service mesh, or a fixed number of tiers. It is a constraint on how components interact and how much they need to know about each other.

### 4.6. Code on demand: optional constraint

The server can send executable code to extend client functionality, such as JavaScript downloaded by a browser. JSON APIs for mobile apps typically do not use this capability.

Not using code on demand does not make an architecture violate REST, because it is an optional constraint.

## 5. HTTP semantics make the contract easier to understand

When using HTTP to build an API, preserve the meaning of HTTP methods rather than treating them merely as labels attached to handler functions.

| Method | Common purpose | Safe per HTTP semantics | Idempotent per HTTP semantics |
| --- | --- | --- | --- |
| GET | Retrieve a representation of a resource | Yes | Yes |
| HEAD | Retrieve metadata equivalent to GET, without response body | Yes | Yes |
| POST | Request the resource to process data per published semantics; often used to create child resources | No | Not guaranteed |
| PUT | Create or replace the state of the target resource with the submitted representation | No | Yes |
| PATCH | Apply changes according to a published patch format | No | Not guaranteed |
| DELETE | Request removing the association between the target URI and the resource's current functionality | No | Yes |

**Safe** means the client does not request a server state change through that operation. The server may still write access logs, collect statistics, or perform internal side effects; those activities do not turn GET into a business write method.

**Idempotent** means the intended effect on the server of multiple identical requests is equivalent to that of a single such request. This does not require all responses to be identical.

For example, the first delete of a resource might return `204 No Content`; a subsequent attempt might return `404 Not Found`, depending on the contract. The final state remains that the resource is no longer provided at that URI. DELETE does not mean all related physical data must vanish immediately from every storage system.

PATCH can be designed to be idempotent, yet the method does not guarantee this for every patch. Setting `displayName` to a fixed value differs from incrementing a counter by one.

Idempotency helps build sensible retry policies, but you cannot just look at the method name and blindly retry every error. The client must also consider request payload, update conditions, processing deadlines, and the operation's contract.

### 5.1. Status codes carry business and protocol meaning

| Code | Meaning in the API example |
| --- | --- |
| 200 OK | Request succeeded, typically accompanied by a representation |
| 201 Created | Resource was created; can indicate the URI via `Location` |
| 202 Accepted | Request accepted for processing; not yet confirming work is complete |
| 204 No Content | Succeeded with no response body |
| 400 Bad Request | Request invalid under the API's validation conditions |
| 401 Unauthorized | Missing or invalid authentication credentials; response needs an appropriate challenge via `WWW-Authenticate` |
| 403 Forbidden | Server understood the request but refuses to fulfill it, e.g., due to access permissions |
| 404 Not Found | Resource not found or server does not disclose its existence |
| 409 Conflict | Operation conflicts with the resource's current state |
| 412 Precondition Failed | Condition sent with the request, such as `If-Match`, no longer holds |
| 503 Service Unavailable | Server temporarily unable to serve, may include `Retry-After` |

Do not return `200 OK` for all cases and force clients to parse a `success` field to guess errors. Nor should `500 Internal Server Error` be used for known input errors or business conflicts.

Status codes are part of the contract. Clients typically also need stable error codes, appropriate descriptions, and a trace identifier in the response body. Externally returned errors should not include stack traces, SQL queries, or system secrets.

## 6. An order creation and retrieval flow

### 6.1. Client requests order creation

Suppose the API accepts a list of products and quantities, while the server determines selling prices according to business rules.

```http
POST /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-a8c3

{
  "items": [
    {
      "productId": "book-1",
      "quantity": 2
    }
  ]
}
```

In this example, the API **has a contract supporting** `Idempotency-Key` for order creation. The header name itself does not automatically provide duplicate prevention; the server must implement and publish how it is used.

The server must verify at least authentication credentials, ordering permissions, eligible products, and valid quantities. The contract must clarify data types and constraints, such as `quantity` being a positive integer.

### 6.2. Server confirms the resource was created

```http
HTTP/1.1 201 Created
Location: /orders/842
Content-Type: application/json
Cache-Control: no-store

{
  "id": "842",
  "status": "PENDING_PAYMENT",
  "total": {
    "amount": 450000,
    "currency": "VND"
  },
  "links": [
    {
      "rel": "self",
      "href": "/orders/842"
    },
    {
      "rel": "create-payment",
      "href": "/orders/842/payments",
      "method": "POST"
    }
  ]
}
```

`201 Created` confirms the order resource was created; it does not mean every step of the purchasing workflow, such as payment and delivery, is complete. The current business state is `PENDING_PAYMENT`.

Monetary amounts in the example contract are integers in the unit defined for the corresponding currency; for VND in the example, that is dong. The API must publish unit and rounding rules when supporting multiple currencies instead of letting each client guess.

If work is only queued and the result resource has not been created yet, `202 Accepted` can be chosen along with a progress-tracking resource such as `/report-jobs/job-73`. The contract must clearly specify how to check results or errors later.

### 6.3. Client reads the latest state per contract

The client sends `GET /orders/842` to obtain the representation it is permitted to view. If the system promises read-your-writes consistency for newly created data, the storage, routing, and caching architecture must fulfill that promise.

Using the right URI and HTTP status code alone does not guarantee every data replica sees the order immediately. A design using lagging replicas needs explicit read policies and consistency expectations.

## 7. How does REST confront distributed systems problems?

REST helps organize interactions, yet many guarantees must still be explicitly designed. Distinguish REST constraints from supplementary operational mechanisms such as timeouts, retries, concurrency control, or message processing.

### 7.1. Latency: every round trip has a cost

Suppose a screen requires 20 sequential calls and each call takes around 100 ms. Waiting for those round trips alone takes roughly 2 seconds, excluding other costs.

An API must consider representation size, number of calls, pagination, caching, and actual data needs of the screen. A composite representation tailored to a use case may be needed.

That does not mean returning all data in one gigantic response. Returning too much increases bandwidth, serialization time, processing cost, and data-exposure risk.

### 7.2. Timeout: no response does not mean not processed

This scenario is especially critical for order creation or payment operations:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Order service
    participant D as Database
    C->>S: POST /orders
    S->>D: Save order 842
    D-->>S: Commit succeeded
    S--xC: 201 response lost
    Note over C: Timed out; outcome unknown
```

The client only knows it did not receive a response in time. The client cannot conclude the order was not created.

If the client resends a POST and the server treats it as a new creation request, the system may generate a second order. This is a bug caused by a false assumption about the outcome, not by unattractive JSON or URIs.

A timeout at the gateway or a client disconnecting also does not guarantee background work has been canceled. A cancellation mechanism, if available, requires its own contract.

### 7.3. Retry: repeated effects must be controlled

For an operation with an idempotency contract, the client can reuse the same key for the same order-creation intent. The server recognizes the already-executed request and returns the result per contract rather than creating another order.

That design must specify:

- Key scope, such as per user or tenant and operation type.
- Handling the same key with a different request payload.
- Handling two concurrent requests arriving with the same key.
- Retention period for deduplication records and behavior after expiration.
- Coordination between recording the key and business mutations to avoid gaps when a process crashes.
- Result returned while the operation is still in progress or after it failed.

For payments through external systems, external deduplication and reconciliation mechanisms must also be coordinated. A key record kept solely in one instance's memory does not protect the entire processing chain.

Retries also increase load. A practical policy needs retry limits, total time caps, exponential backoff, and appropriate jitter; directives like `Retry-After` should be respected when provided. Never retry an authentication failure or an already invalid input indefinitely.

### 7.4. Concurrent updates: avoiding silent overwrites

Two staff members both read order version 3. The first edits the shipping address; the second submits an update based on stale data. Without control, the earlier change can be overwritten.

A common mechanism in HTTP is conditional updates:

1. Server returns the representation with `ETag: "order-842-r3"`.
2. Client sends the update with `If-Match: "order-842-r3"`.
3. Server checks the condition and applies the change atomically.
4. If the current version no longer matches, server returns `412 Precondition Failed`.

This is optimistic concurrency control. The check must be tied to the write operation at the data layer, such as via a version-conditional update, to prevent another change from slipping in between checking and saving.

ETag can support cache validation or conditional updates; it does not create a distributed transaction across orders and payments.

### 7.5. Consistency: contracts must express intermediate states

REST does not mandate strong consistency or eventual consistency. Those choices depend on data models, replication mechanisms, and business requirements.

For instance, a workflow might have the following states:

```text
PENDING_PAYMENT → CONFIRMED → SHIPPED
       ↓
   CANCELLED
```

This is only an illustrative model. A real system must define valid state transitions, cancellation conditions, expiration handling, and payment reconciliation.

If updates across multiple services do not happen in a shared transaction, clients need to see meaningful intermediate states rather than receiving an inaccurate promise of completion. Background jobs, durable messaging, compensation mechanisms, and recovery workflows may be needed.

Resources and status codes help express progress; they do not replace the underlying data-integrity mechanisms.

### 7.6. Scaling and observability: stateless is only part of it

If every request carries sufficient context, a load balancer can easily route requests across different instances. However, overall system capacity remains constrained by databases, external dependencies, bandwidth, or lock contention.

Clear HTTP message semantics help tools track error rates, latency, and traffic by operation. In multi-layered systems, request or trace identifiers are also needed to follow an interaction across gateways and services.

Avoid logging tokens, passwords, or full sensitive payloads. Observability must go hand-in-hand with choosing appropriate data to record.

## 8. Relation to Java/Spring

In Spring MVC, `@RestController` and mapping annotations help bind HTTP to Java code. They aid API implementation, while decisions regarding resources, permissions, contracts, and consistency remain the designer's responsibility.

The example below illustrates an order-reading endpoint:

```java
import java.util.Optional;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderQuery orderQuery;

    public OrderController(OrderQuery orderQuery) {
        this.orderQuery = orderQuery;
    }

    @GetMapping(value = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderView> getOrder(@PathVariable("id") String id) {
        OrderView order = orderQuery.findById(id)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND, "Order not found"));

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(order);
    }

    public record OrderView(String id, String status) {
    }

    public interface OrderQuery {
        Optional<OrderView> findById(String id);
    }
}
```

This is an illustrative snippet within an already properly configured Spring application, not a standalone runnable project. You must supply a bean implementing `OrderQuery`, JSON conversion configuration, consistent error handling, and security mechanisms.

Design-related points:

- `GET /orders/{id}` reads an identified resource.
- `OrderView` is an externally exposed DTO, not required to match persistence entities.
- When not found, the endpoint returns HTTP 404.
- The success response declares `no-store` under the illustrative policy for order data.
- The contract must also specify valid values for `status`, identifier types, and which fields the caller is permitted to view.

In particular, `findById` in the example only illustrates the query flow. In a real application, fetching an order must be tied to the authenticated caller and permission checks on that specific order. Guessing a URI or identifier does not grant access.

Switching this controller to another framework does not change the architectural principles. API quality lies in observable behavior across the protocol and contract.

## 9. Where do data contracts, security, and testing fit?

REST is a foundation for organizing interactions; a production-usable API also requires concrete decisions.

| Concern | What must be clarified up front during design |
| --- | --- |
| Data contract | Types, meaning, requiredness, nullable fields, units, timestamp formats, enums, and compatibility rules |
| Pagination | Page size limits, stable ordering, fetching the next page, and behavior when data changes |
| Caching | Which data can be stored, where it may be reused, for how long, and how to revalidate |
| Authentication | Who the client or user is, and how credentials are sent and verified |
| Authorization | Which resources and fields the caller can view or modify |
| Error handling | HTTP codes, error structure, stable business codes, and traceability |
| OpenAPI | How endpoints, schemas, responses, and security requirements are described for both humans and tools |
| Testing | Success behavior, invalid inputs, access permissions, concurrency conditions, and repeated calls |
| Operations | Timeouts, rate limits, metrics, tracing, and handling unavailable dependencies |

OpenAPI supports publishing contracts, generating documentation, or tooling checks. A valid OpenAPI specification does not prove the system meets all REST constraints, nor does it guarantee the implementation stays faithful to the documentation.

Similarly, HTTPS protects data in transit but does not replace authorization checks. For `GET /orders/842`, the server must decide whether the caller is allowed to read that order, even if their token is valid.

API tests should verify behavior at the HTTP boundary and business guarantees. For example: reading another user's order is rejected per contract; a GET does not cancel an order; resending a creation request with the same key does not create another order within the published guarantee scope.

## 10. When does REST fit and where are its limits?

REST is especially useful when an application interacts with resources having stable identifiers, needs an understandable HTTP contract, serves diverse client types, and benefits from the ecosystem of caches, proxies, testing tools, or observability tools.

A monolithic application can still expose a REST API. Conversely, a microservice architecture does not necessarily use REST.

Not every interaction fits a conventional request–response pattern:

- Continuous event streams or proactive notifications may need SSE, WebSockets, or another event-delivery mechanism.
- Long-running jobs may need progress-tracking resources and asynchronous processing.
- Internal interactions requiring explicit procedure contracts or streaming may suit RPC.
- Multi-service workflows may require queues, message processing, and dedicated recovery mechanisms.

A system can combine REST for resource management with other mechanisms for events or background jobs. Choices should be based on interaction style and desired guarantees rather than expecting one architectural style to solve every problem.

REST does not automatically provide:

- Atomic transactions spanning all services.
- "Exactly-once execution" guarantees for every network operation.
- Instantaneous consistency across all replicas.
- Complete authentication and authorization.
- Good performance regardless of data model, call count, and infrastructure.

## 11. Common misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| "REST is an API returning JSON" | JSON is a representation format; REST is an architectural style |
| "Having GET, POST, and DELETE is enough REST" | Constraints must be evaluated, especially uniform interface and hypermedia |
| "Stateless means storing no data" | The server still manages resources; what to avoid is implicit conversational context to interpret the next request |
| "One resource must be one table" | A resource is a communication model and can aggregate from multiple sources |
| "GET can be used for writes if the UI only has one button" | GET has safe semantics; other tools might also invoke the URI |
| "Idempotent means responses are always identical" | This property concerns the intended effect of repeating requests |
| "Timeout means the server did nothing" | The task may have completed while the response failed to reach the client |
| "Setting an idempotency header is enough" | You must implement record storage, concurrency control, and coordination with business mutations |
| "REST guarantees every service sees data immediately" | Consistency guarantees depend on specific architecture and contracts |
| "Knowing an ID grants access to the resource" | Every request still requires appropriate authentication and authorization |

## 12. Self-check exercises

Try explaining in your own words before checking the hints:

1. A client calls `POST /orders`, times out, and reports "order placement failed, no order created." Is this conclusion certain?
2. The server stores a shopping cart in the database at `/carts/cart-7`. Does this storage alone violate statelessness?
3. An API provides `GET /deleteOrder?id=842`. Does the main issue lie in the URI name or in the interaction semantics?
4. Two DELETE calls to the same URI return 204 and 404 respectively. Does this response difference alone prove the operation is not idempotent?
5. The server returns 201 for an order currently in `PENDING_PAYMENT`. Is that contradictory?
6. An API has complete OpenAPI docs, uses JSON, and runs on Spring. What else must be known before concluding the API conforms to REST?
7. A client edits an order based on stale data. Which HTTP mechanism can help detect version conflicts?

Reference hints:

1. Not certain. The order may already have been saved; the client lacks outcome information. Check status or retry under a duplicate-prevention contract.
2. No. The cart is resource state; check whether subsequent requests carry sufficient context to be processed or depend on an implicit conversational session.
3. Using GET to request deletion violates safe semantics. Merely renaming the path still does not fix the behavior.
4. No. Consider the intended effect on the resource; identical responses are not required.
5. No. 201 confirms the order was created; payment is a subsequent business step.
6. Evaluate architectural constraints, HTTP usage, self-descriptiveness of messages, and hypermedia; tools and formats alone are insufficient proof.
7. `ETag` with `If-Match` can be used, combined with server-side version checks and atomic writes.

When designing your first endpoint, start with the resources, who is permitted to interact, state transitions, and the meaning of each response. Only then map them to URIs, methods, schemas, and Java code. This approach ensures the API contract accurately reflects business logic and the real-world limits of network communication.
