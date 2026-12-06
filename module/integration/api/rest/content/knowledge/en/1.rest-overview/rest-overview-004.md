# RESTful API, HTTP API, and RPC-Style API

## Lesson Objectives

In the **Overview** chapter of the **INTEGRATION_API_REST** module, this lesson helps you distinguish three terms that are often conflated: HTTP API, RESTful API, and RPC-style API. After this lesson, you will be able to read an API contract, recognize how the API models business logic, and explain why using HTTP or JSON is not enough to conclude that an API follows REST.

The scope of the module is designing REST APIs based on resources, URIs, HTTP methods, and status codes, with clear data contracts. This lesson builds the foundation for learning pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing using Java/Spring or equivalent technologies. Those topics appear only to the extent needed to compare the three concepts.

## 1. Three concepts answer different questions

An **HTTP API** is an API where client and server communicate over HTTP. This concept identifies the exchange protocol; it does not prescribe whether business logic must be modeled as resources or operation calls.

**REST** — Representational State Transfer — is an architectural style for distributed systems, comprising a set of constraints. When applying REST over HTTP, designs usually center around resources and leverage shared HTTP semantics. A **RESTful API** is a term for an API designed according to those constraints. In practice, the degree of conformance among APIs labeled RESTful can vary.

**RPC** — Remote Procedure Call — is an interaction model in which a client requests a remote party to execute a procedure or method. The contract typically focuses on operation names, input parameters, and return results. RPC can run over HTTP or over another transport mechanism.

| Concept | Core question | What the concept does not guarantee |
| --- | --- | --- |
| HTTP API | Which protocol do both sides exchange over? | Does not guarantee REST design, nor specify body format |
| RESTful API | Under which constraints does the system organize resources and interactions? | Cannot be concluded solely from a path containing nouns |
| RPC-style API | Which remote operation does the client ask to execute? | Does not indicate whether HTTP, JSON, or a specific RPC protocol is used |

For example, both requests below belong to HTTP APIs:

```http
GET /orders/ord-123 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
POST /rpc HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"method":"getOrder","params":{"orderId":"ord-123"}}
```

The first request reflects the resource approach: retrieving a representation of the order identified by `ord-123`. The second request reflects an operation call: executing `getOrder` with corresponding parameters. The second example is a custom RPC contract, not a complete JSON-RPC 2.0 message.

The two requests suffice to illustrate the difference in interaction models, though not enough to prove the entire first API conforms to REST.

## 2. HTTP API: shared protocol, multiple design styles

HTTP provides components shared among clients, servers, and intermediary infrastructure:

- URIs identify the target of a request.
- Methods such as `GET`, `POST`, `PUT`, `PATCH`, `DELETE` express the semantics of the request.
- Headers carry metadata such as desired format, cache access conditions, or authentication credentials.
- Status codes indicate processing outcomes at the HTTP layer.
- Bodies can carry resource representations, input data, or operation results.

An HTTP API body can be JSON, XML, plain text, binary data, or other formats. A successful response can also have no body, such as `204 No Content`.

### 2.1. HTTP API is not synonymous with JSON API

```http
GET /documents/doc-123/content HTTP/1.1
Host: api.example.test
Accept: application/pdf
```

A document-download API can return `Content-Type: application/pdf`. It is still an HTTP API even though the payload is not JSON.

Conversely, JSON can be transmitted over a non-HTTP channel. Therefore, data format and communication protocol are two separate decisions.

### 2.2. Using HTTP does not automatically mean using HTTP semantics properly

A system might expose endpoints like:

```http
POST /getOrder
POST /createOrder
POST /cancelOrder
```

This is an RPC-style HTTP API via separate endpoints. It does not become REST simply because requests and responses use JSON.

Using `POST` to send RPC calls is not inherently wrong. However, because operation names live in the URI or body, the client must understand the operation contract to know which calls read data, which mutate data, and which can be retried.

Conversely, using `GET /deleteOrder?id=ord-123` to delete an order violates the safe semantics of `GET`. Browsers, crawlers, or infrastructure may proactively fetch a URI without expecting business mutations. The mistake here is choosing an inappropriate method, not merely putting a verb in the URI.

## 3. RESTful API: resources, representations, and uniform interface

### 3.1. Resource is not synonymous with database table

A **resource** is a concept identified and exposed for interaction by an API. It can be:

- An order: `/orders/ord-123`.
- A collection of orders: `/orders`.
- An order cancellation: `/orders/ord-123/cancellations/can-456`.
- A report export job: `/report-jobs/job-789`.

A resource does not have to map directly to a table or a Java entity. A computation task, an aggregated result, or a business workflow can also be modeled as a resource if it has a meaningful identifier, state, and lifecycle.

A **representation** is data describing the state of a resource at the moment of exchange. The JSON below is a representation of an order, not the Java object or database record itself:

```json
{
  "id": "ord-123",
  "status": "PENDING",
  "items": [
    { "productId": "prd-10", "quantity": 2 }
  ]
}
```

The contract must clarify the meaning of `status`, required fields, valid values, and what the client is allowed to do. Nice field names alone do not make a clear contract.

### 3.2. Architectural constraints of REST

| Constraint | Meaning in API design |
| --- | --- |
| Client–server | Separates user-interface responsibilities from data- and service-providing responsibilities |
| Stateless | Each request carries all context needed for the server to understand it, without relying on conversational session state retained from previous requests |
| Cache | Responses indicate whether they can be stored and reused under applicable caching semantics |
| Uniform interface | Parties interact through a unified interface instead of each resource having completely custom rules |
| Layered system | The client does not need to know whether it connects directly to the origin server or passes through intermediary layers |
| Code on demand, optional | The server can supply executable code to extend client capabilities; not mandatory |

Stateless does not mean the server cannot store data. The server still persists orders, accounts, job processing states, or authorization data. What must be avoided is depending on implicit conversational state, such as requiring the client to have called `selectCurrentOrder` beforehand for an identifier-less `confirmCurrentOrder` request to be understood correctly.

REST also does not force every response to be publicly cached. One response might forbid caching; another might only be cacheable in a client's private cache. The core point is that reusability must be defined appropriately for the data and protocol.

Uniform interface is commonly explained through four aspects:

1. Resource identification.
2. Resource manipulation through representations.
3. Messages containing enough information to describe how to interpret them, combined with protocol standards and media types.
4. Hypermedia guiding the next interaction steps of the application.

Over HTTP, URIs, methods, status codes, headers, and media types work together to create a uniform interface. Merely renaming `/getOrder` to `/orders/ord-123` solves only a small part.

### 3.3. Hypermedia and practical usage of the term RESTful

A response can provide links to the resource itself and related interaction steps. The illustrative example below uses an API-defined `_links` structure:

```json
{
  "id": "ord-123",
  "status": "PENDING",
  "_links": {
    "self": { "href": "/orders/ord-123" },
    "cancellations": { "href": "/orders/ord-123/cancellations" }
  }
}
```

The client still needs to understand link relations, media types, and usage rules specified by the contract. Simply adding `_links` or an arbitrary URL does not fulfill all hypermedia requirements. Nor does the name `_links` here mean the response automatically conforms to a specific hypermedia standard.

Many APIs in practice are called RESTful because they are designed around resources and leverage HTTP, even without fully applying hypermedia. When evaluating, be specific: the API has clear resource identification and HTTP semantics, while the degree of conformance to other REST constraints needs further review. The RESTful label is not a quality certificate.

## 4. RPC: business operations at the center of the contract

With RPC, clients typically think in forms like:

```text
getOrder(orderId)
createOrder(items)
cancelOrder(orderId, reason)
calculateShipping(orderId, destination)
```

The contract defines operation names, parameters, result types, and error models. A client SDK may present these calls as local methods, yet execution still occurs over a network and can encounter timeouts, dropped connections, or server errors.

### 4.1. RPC over a single HTTP endpoint

JSON-RPC 2.0 is an example of an RPC protocol using JSON. HTTP can be chosen as the transport, though JSON-RPC itself is not exclusive to HTTP.

A JSON-RPC 2.0 request carries a call identifier:

```http
POST /rpc HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "jsonrpc": "2.0",
  "method": "orders.get",
  "params": { "orderId": "ord-123" },
  "id": 42
}
```

Corresponding success response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jsonrpc": "2.0",
  "result": {
    "id": "ord-123",
    "status": "PENDING"
  },
  "id": 42
}
```

`id` correlates the response with the request; it is not an idempotency key. Repeating an order-creation request with the same `id` does not automatically ensure the server creates only one order.

A JSON-RPC error response uses `error` instead of `result`. How RPC errors map to HTTP status codes depends on the transport contract; you cannot assume all RPC-style APIs return `200` for every situation.

### 4.2. Multi-endpoint RPC and typed RPC

RPC does not require a single `/rpc` URL. An API like `POST /orders/cancel` accepting `{ "orderId": "ord-123" }` can also embody an RPC model because the contract revolves around invoking an operation.

gRPC is another example: the contract describes services and methods, typically using Protocol Buffers and HTTP/2. From that example, do not infer that all RPC uses Protocol Buffers, all HTTP/2 APIs are gRPC, or all RPC systems have identical performance.

RPC can fit well when business logic is naturally expressed as commands like pricing calculation, delivery route optimization, or running an algorithm. It still requires a data contract, error handling, authentication, authorization, and a retry strategy.

## 5. Same business domain, two ways to build the contract

Consider an ordering system that needs to create, read, search, and cancel orders. The endpoints below are design examples, not mandatory rules for every system.

| Business capability | Resource approach over HTTP | RPC approach over HTTP |
| --- | --- | --- |
| Read order | `GET /orders/ord-123` | `POST /rpc` calling `orders.get` |
| Create order | `POST /orders` | `POST /rpc` calling `orders.create` |
| Find pending orders | `GET /orders?status=PENDING` | `POST /rpc` calling `orders.search` |
| Record cancellation request | `POST /orders/ord-123/cancellations` | `POST /rpc` calling `orders.cancel` |

The table only compares expression styles. Systems can implement asynchronous processing, authorization, or storage very differently despite having identical endpoints.

### 5.1. Creating an order via the resource approach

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

If the order was created successfully, the server can return:

```http
HTTP/1.1 201 Created
Location: /orders/ord-123
Content-Type: application/json

{
  "id": "ord-123",
  "status": "PENDING",
  "items": [
    { "productId": "prd-10", "quantity": 2 }
  ]
}
```

Here, `POST /orders` asks the collection to handle creating a new member; `Location` points to the created resource. The `PENDING` status is the order's business state. It does not conflict with `201`: the order already exists even though fulfillment has not completed.

### 5.2. Creating an order via RPC style

```http
POST /rpc HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "jsonrpc": "2.0",
  "method": "orders.create",
  "params": {
    "items": [
      { "productId": "prd-10", "quantity": 2 }
    ]
  },
  "id": 43
}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jsonrpc": "2.0",
  "result": {
    "orderId": "ord-123",
    "status": "PENDING"
  },
  "id": 43
}
```

The client calls `orders.create` and reads the operation result. That the HTTP endpoint returns `200` in this example does not mean the API created no data; the business outcome resides in the RPC contract. If HTTP resource discoverability is needed, the contract can still include the order's URI in the result.

### 5.3. Canceling an order: understand the domain before choosing a method

There are at least three ways to express a cancellation request:

- `POST /orders/ord-123/cancellations`: creates a cancellation record or request, which can have its own reason, requester, and processing status.
- `PATCH /orders/ord-123`: changes the order's status using a defined patch format, if business rules permit.
- RPC call `orders.cancel`: requests executing a cancellation operation clearly described by parameters and results.

Do not pick `DELETE /orders/ord-123` merely because you want the order to "disappear from the screen." `DELETE` expresses removing the association between the target URI and the resource's current functionality; it does not mandate physically erasing all data. In many business domains, a canceled order must remain queryable, so canceling and deleting are two different concepts.

Creating a `cancellation` resource only makes sense when it reflects a concept in the contract. Wrapping every verb in a new noun without defining an identifier, state, and lifecycle will not automatically improve an API.

## 6. Differences affecting clients and infrastructure

### 6.1. Safety and idempotency

**Safe**, under HTTP semantics, means the client does not request any application state change when invoking that method. **Idempotent** means sending the same request repeatedly has the same intended effect on the server as sending it once.

| Method | Safe per HTTP semantics | Idempotent per HTTP semantics | Notes |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Used for reading; do not use to place or cancel orders |
| `PUT` | No | Yes | Creates or replaces state at a known URI per contract |
| `DELETE` | No | Yes | Calls may return different codes, yet the intended effect remains idempotent |
| `POST` | No | Not guaranteed | An API can add a mechanism so a specific operation can be safely retried |
| `PATCH` | No | Not guaranteed | Depends on the patch operation: setting a value and incrementing a counter have different properties |

Idempotency does not require every response to be identical. The first `DELETE` may return `204` and the next `404`, while the final state remains that the target resource is no longer present.

With RPC over `POST /rpc`, retryability cannot be inferred solely from the endpoint name or request ID. The contract must specify which operations have side effects and provide duplicate-execution protection where needed.

Even in a resource-based API, a timeout after `POST /orders` still creates uncertainty: the server may have created the order while the response was lost. The REST style does not solve this automatically; a dedicated idempotency contract for order creation is needed if retrying without duplicate creation is desired.

### 6.2. Caching and system observability

`GET /orders/ord-123` has a URI and method that help clients, gateways, and monitoring tools recognize this as a read request for a resource. Actually caching the response still depends on headers, access permissions, and data policies.

A shared RPC endpoint may funnel every operation into `POST /rpc`; logs containing only method and path will then struggle to distinguish `orders.get` from `orders.cancel`. The system can add operation-name metadata to tracing and metrics per contract.

Do not conclude that RPC cannot be cached. RPC clients can still cache at the application level or use specialized mechanisms. The difference lies in the extent to which built-in HTTP semantics and infrastructure can be leveraged; `POST` itself is not an absolute synonym for uncacheable.

### 6.3. Status codes and errors

In a resource-oriented API over HTTP, common codes include:

| Code | Appropriate meaning in the example |
| --- | --- |
| `200 OK` | Order read succeeded or synchronous processing result returned |
| `201 Created` | Resource created; provide `Location` when the new resource URI is needed |
| `202 Accepted` | Accepted for processing but not yet completed; the contract must describe how to track results |
| `204 No Content` | Succeeded with no response body |
| `400 Bad Request` | Request invalid under syntax or input rules published by the API |
| `404 Not Found` | Target resource not found according to API semantics |
| `409 Conflict` | Request conflicts with current state, e.g., a shipped order cannot be canceled |

This is a sample set, not an exhaustive catalog or a single mapping for every validation error. The key point is that HTTP codes and error bodies must stay consistent with the contract.

RPC may include additional business error codes in payloads or its own status mechanisms. Do not equate "HTTP exchange succeeded" with "business operation succeeded." Conversely, do not ignore HTTP status codes simply because the body contains an `error` field.

## 7. Illustrating the boundary in Java/Spring

Spring can implement both resource-oriented APIs and RPC over HTTP. The `@RestController` annotation indicates the controller returns data directly in the response via Spring's mechanism; it does not verify REST constraints for you.

The snippets below only illustrate endpoint mapping, not a complete application. Imports, bean configuration, service implementation, validation, and error handling are omitted. `OrderService` represents the same business capability; `getRequired` must be implemented so not-found errors map appropriately.

```java
public record OrderView(String id, String status) {}

public record GetOrderRequest(String orderId) {}

public interface OrderService {
    OrderView getRequired(String orderId);
}
```

Resource-oriented controller:

```java
@RestController
@RequestMapping("/orders")
public class OrderResourceController {
    private final OrderService orders;

    public OrderResourceController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{orderId}")
    public OrderView get(@PathVariable("orderId") String orderId) {
        return orders.getRequired(orderId);
    }
}
```

RPC-style controller via an operation endpoint:

```java
@RestController
@RequestMapping("/rpc/orders")
public class OrderRpcController {
    private final OrderService orders;

    public OrderRpcController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping("/get")
    public OrderView get(@RequestBody GetOrderRequest request) {
        return orders.getRequired(request.orderId());
    }
}
```

The `public` types in the example must reside in their respective Java files; `record` syntax requires Java 16 or higher. This RPC controller uses a custom JSON contract rather than implementing the JSON-RPC 2.0 envelope shown earlier.

Both controllers can call the same service and return JSON. The difference lies in the HTTP contract the client sees: one uses a resource identifier combined with `GET`, while the other sends parameters for a `get` operation via `POST`.

Retrieving an order must verify the caller's permissions on that order in both designs. Putting data in the path or body does not replace access control.

## 8. Choosing an approach based on usage needs

| Context | Approach worth considering | Questions to clarify |
| --- | --- | --- |
| API for multiple integrators, with clear entities and lifecycles | Resources over HTTP | Can methods, status codes, links, and caching be leveraged consistently? |
| Domain consists primarily of calculations or specialized commands | RPC | Are parameters, result types, errors, and retry behavior clear? |
| Internal communication requiring code generation and typed contracts | Schema-driven RPC, such as gRPC | Do tooling, deployment environment, and streaming needs align? |
| Long-running jobs requiring progress tracking | Job resource, or RPC with tracking mechanism | How does the client fetch status, results, and final errors? |

These are reasoning prompts derived from contract characteristics, not a rule that "external APIs are always REST, internal APIs are always RPC." Decisions also depend on API consumers, client ecosystems, operational requirements, and maintenance costs.

For an operation like exporting a report, a resource-oriented design could create `POST /report-jobs`, then read `GET /report-jobs/job-789`. When creating the job resource completes, the server can return `201` even while the report is running; when it only accepts the request for later processing, `202` may be appropriate. The contract must state clearly what has completed and how to track outcomes.

An API can combine multiple approaches. For example, order resources use REST-oriented HTTP, while an internal pricing service uses RPC. When combining styles in the same public API, consistent conventions are needed so clients understand the differences; a single blanket label cannot explain every endpoint.

OpenAPI can describe many HTTP contracts, including both resource-oriented APIs and RPC-style HTTP APIs. Having an OpenAPI document or Swagger UI is not proof that an API complies with REST.

## 9. Misconceptions to avoid

| Misconception | More accurate understanding |
| --- | --- |
| "Returning JSON is REST." | JSON is a representation format; REST is an architectural style. |
| "HTTP API and RESTful API are mutually exclusive." | Within this lesson's scope, a RESTful API over HTTP is also an HTTP API. |
| "A path with nouns is definitely RESTful." | You must also examine method semantics, statelessness, caching, uniform interface, and other constraints. |
| "RPC just means using POST." | RPC focuses on operation calls; `POST` is also used validly in resource-based APIs. |
| "REST only does CRUD." | Resources can represent jobs, workflows, and computed results, not just data records. |
| "Stateless means the server cannot have state." | The server can hold resource state; requests must not depend on implicit conversational context retained from previous requests. |
| "REST is always slower than RPC." | Latency also depends on payloads, round trips, caching, business processing, and implementation; an architectural label alone is insufficient to conclude. |
| "RPC frees clients from understanding network errors." | Remote calls still face timeouts, transport failures, and uncertain outcomes after connection loss. |
| "Renaming endpoints completes converting RPC to REST." | You must revisit the resource model, contract, HTTP semantics, and how clients navigate business states. |

## 10. Classifying an API contract yourself

When encountering a new API, inspect it in order:

1. **Protocol:** Does the API communicate over HTTP? If so, it can be called an HTTP API.
2. **Unit of interaction:** Does the client work with identified resources, or send operation names and parameters?
3. **HTTP semantics:** Do methods, status codes, and headers accurately express outcomes?
4. **Contract:** Are fields, errors, side effects, and retry conditions clear?
5. **Architectural constraints:** Is there evidence of statelessness, caching, uniform interface, hypermedia, and traversing intermediary layers?

Consider three descriptions:

- `GET /products/prd-10` only reads a product, with clear responses and cache headers: exhibits good resource design, though the entire API still needs review before concluding full REST compliance.
- `POST /rpc` with `method: "products.get"`: an RPC-style HTTP API, even though the result is also a product.
- `GET /orders/ord-123?cancel=true` cancels an order: the URI has a noun, yet misuses `GET` semantics.

A useful classification must explain how the API organizes interactions and the implications for clients. A conclusion such as "resource-oriented HTTP API, uses methods properly, but lacks evidence of hypermedia" is far more valuable than slapping on a RESTful label based solely on URL appearance.
