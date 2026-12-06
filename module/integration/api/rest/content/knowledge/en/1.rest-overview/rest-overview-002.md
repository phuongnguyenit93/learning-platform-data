# How Resources, Representations, Clients, and Servers Relate to Each Other

When an application calls `GET /orders/ord_42` and receives JSON, what is actually happening? The order is not being moved from the server to the user's machine. The server sends a **representation of the order resource** so the client can understand the current state and decide on the next step.

This is the foundation of the **INTEGRATION_API_REST** module: designing APIs based on resources, URIs, HTTP methods, status codes, and clear data contracts. Properly understanding this relationship provides a common model to rely on when learning pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and API testing.

After this lesson, you will be able to:

- Distinguish between resources, URIs, representations, and HTTP messages.
- Identify the roles of client and server in each interaction.
- Explain why the same resource can have multiple representations.
- Trace a cycle of creating, reading, and modifying a resource without equating an API to a database table.
- Apply this model to a simple Java/Spring API.

## 1. Four concepts to distinguish

| Concept | Meaning | Example in an ordering system |
| --- | --- | --- |
| Resource | A concept that can be identified and interacted with through an API | An order; a collection of orders; shipping details of an order |
| Representation | Data describing a resource in a format understood by both parties | JSON describing an order; an HTML document to display the same order |
| Client | The component that initiates a request in an interaction | Web application, mobile app, test runner, another service |
| Server | The component that receives, interprets requests, and provides responses | Order management service providing an HTTP API |

Two accompanying concepts to remember:

- A **URI** identifies the resource toward which a request is directed, such as `https://api.example.test/orders/ord_42`.
- An **HTTP message** carries a method, target URI, headers, status code, and body when present. A representation can be transferred in the body, but the message also contains many other control details.

You can visualize it as follows:

```text
Client -- HTTP request targeting URI --> Server
Client <-- HTTP response, possibly with representation -- Server
                                           |
                                  manages resources
                                           |
                             data and business rules
```

The resource is the object both parties are talking about. The representation is the information about that object being transmitted. The client and server are the two roles participating in the exchange.

## 2. A resource is not synonymous with a database row

Consider order `ord_42`. In business terms, an order has an identity, a buyer, line items, a status, and a lifecycle. That is the resource the API can expose at:

```text
/orders/ord_42
```

Internally, the server may assemble information from the `orders` and `order_items` tables, from a pricing service, and from a shipping system. The client does not need to know those details to read the order.

A resource can also be:

- A collection: `/orders`.
- A related resource: `/orders/ord_42/shipment`.
- A computed result: `/products/prd_7/availability`.
- A trackable processing job: `/export-jobs/job_9`.

Not every resource requires a separate table. Conversely, not every internal table needs a public endpoint.

### Identity and state are two different things

Order `ord_42` can transition from `DRAFT` to `CONFIRMED`, yet it remains the same order. A stable URI allows the client to continue locating the resource across multiple state changes.

```text
Identity: ord_42
URI:      /orders/ord_42

State at t1: DRAFT
State at t2: CONFIRMED
```

Customer names, total amounts, or statuses appearing in JSON do not automatically become identifiers. When choosing a URI, rely on how a resource is identified in the API contract, not on mutable data.

URIs and resources also do not necessarily have a strict one-to-one relationship: a system may provide multiple URIs leading to the same resource. In practical design, defining a canonical URI usually makes links and caching easier to manage.

## 3. A representation is how a resource is described during exchange

A JSON representation of an order might look like:

```json
{
  "id": "ord_42",
  "status": "DRAFT",
  "totalAmount": 289000,
  "currency": "VND",
  "items": [
    {
      "productId": "prd_7",
      "quantity": 1
    }
  ]
}
```

This JSON describes certain aspects of the order at the time the response is generated. It is not the server's entire internal state. The server may also store change history, fraud prevention details, or internal notes that the API contract does not expose.

Therefore, three layers must be distinguished:

```text
Resource in the business domain
          |
          | select exposed information
          v
Exchange data model, e.g., OrderResponse
          |
          | encode according to media type
          v
JSON/HTML/... bytes in the HTTP message
```

### Same resource, multiple representations

An order can be presented as JSON for a mobile app and as HTML for a browser. Those are two representations of the same resource if the API designs them that way.

Representations can also vary by:

- Selected language.
- Requested set of fields, if the API supports field selection.
- Caller permissions.
- Time of reading, because the resource state may have changed.

For example, support staff might see additional contact information; an unauthorized caller might have the entire request rejected. Varying by permissions does not mean the server can arbitrarily return sensitive data: authorization checks happen before creating the appropriate representation.

When a client receives data and modifies a property in its own memory, the resource on the server has not changed yet. To change it, the client must send a request accepted by the server.

## 4. Client and server are roles in an interaction

A client is not just a user interface. A Java program using an HTTP client to call an API is also a client. Similarly, a server is not synonymous with a database or a single physical machine.

Suppose there is a flow:

```text
Mobile app ---> Order service ---> Payment service
```

- When the mobile app calls the order service, the app is the client and the order service is the server.
- When the order service calls the payment service, the order service becomes a client of the payment service.

A single component can simultaneously fulfill both roles in different interactions.

### Responsibilities of each side

| Client | Server |
| --- | --- |
| Choose the resource to interact with | Identify the target resource |
| Choose the method matching the intent | Execute the semantics of the method properly |
| Send required headers, input data, and credentials | Authenticate, authorize, and validate data |
| Interpret status codes and the response contract | Apply business rules and construct the response |
| Manage the interaction flow, e.g., the currently open screen | Manage resource state and persistence |

The client does not determine the final outcome simply by sending `"status": "CONFIRMED"`. The server must still verify whether the order meets the conditions for confirmation. Likewise, `"totalAmount"` sent by the client does not obligate the server to trust that value if the total amount is data the server is responsible for calculating.

## 5. Reading a resource over an HTTP round trip

The HTTP examples below omit some transport headers to focus on the exchange content. `api.example.test` is an illustrative domain name.

The client requests a JSON representation:

```http
GET /orders/ord_42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

The server responds:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "order-42-v3-json"

{
  "id": "ord_42",
  "status": "DRAFT",
  "totalAmount": 289000,
  "currency": "VND"
}
```

Breaking down the components of the exchange:

| Component | Role in the example |
| --- | --- |
| `GET` | Requests to read a representation of the target resource |
| `/orders/ord_42` | Target identifier of the request on this server |
| `Accept: application/json` | Indicates the client accepts a JSON representation |
| `200 OK` | Indicates the request was processed successfully according to its semantics |
| `Content-Type: application/json` | Describes the actual data type of the response body |
| JSON body | Order representation sent to the client |
| `Cache-Control` | Caching policy declared by the server for this response |
| `ETag` | Validator for the selected representation, usable in conditional requests |

`Cache-Control` here is only an illustrative policy, not a suitable default for every order API. Sensitive data or different freshness requirements need corresponding policies.

### `Accept` and `Content-Type` answer two different questions

- `Accept`: which media types can the request sender receive in the response?
- `Content-Type`: which media type does the body currently being sent have?

If an order-creation request has a JSON body, the request typically needs `Content-Type: application/json`. If the client also wants a JSON response, it additionally sends `Accept: application/json`. Request headers and response headers describe bodies in each respective direction of exchange.

When the server actually selects JSON or HTML based on `Accept`, the response may need:

```http
Vary: Accept
```

This header informs caches that representation selection depends on `Accept`. It does not grant caching permission by itself, nor does it replace a `Cache-Control` policy.

If the server does not support the request's media type, `415 Unsupported Media Type` is the relevant response. If it cannot provide a representation the client accepts, the server may return `406 Not Acceptable` according to the API's content negotiation policy.

## 6. Creating a resource: submitted data vs. created resource

The client can request creating an order by sending a request to the orders collection:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{
  "items": [
    {
      "productId": "prd_7",
      "quantity": 1
    }
  ]
}
```

In this example:

1. The target resource of the request is the orders collection `/orders`.
2. The body contains input data for creating a new order.
3. The server authenticates the caller, validates products, quantities, and business conditions.
4. The server determines the identifier, initial status, and total amount according to the contract.
5. The server creates the new resource and returns the result.

```http
HTTP/1.1 201 Created
Location: /orders/ord_42
Content-Type: application/json

{
  "id": "ord_42",
  "status": "DRAFT",
  "totalAmount": 289000,
  "currency": "VND"
}
```

`Location` tells the client the URI of the new resource in this example. A value starting with `/` is a relative reference resolved against the request URI; it does not need to repeat the entire hostname.

The creation body does not necessarily match the read body. The client does not yet have an `id`, and the total amount may be server-calculated data. Therefore, models such as `CreateOrderRequest` and `OrderResponse` typically have different responsibilities.

### Not every body is the full representation of the target resource

The body of `POST /orders` is data for processing by the orders collection; it is not the entire orders collection. Similarly, the body of a `PATCH` request may be a document describing changes, according to the chosen media type.

Thus, when reading an API, ask simultaneously:

- Which resource is the URI targeting?
- What does the method mean?
- What data does the contract specify the body carries?

Looking at the JSON alone will not be enough to answer all three questions.

## 7. Methods and status codes clarify how interaction works

The URI answers "which resource to interact with"; the method helps answer "in what way to interact."

| Request | Typical intent | Possible responses |
| --- | --- | --- |
| `GET /orders/ord_42` | Read order representation | `200` with representation; `404` when the resource is not found as exposed by the API |
| `POST /orders` | Ask the orders collection to process order creation | `201` and URI of the new resource upon successful creation |
| `PUT /profiles/me/preferences` | Create or replace the state of the preferences resource with the submitted representation | `201` if newly created; `200` or `204` on successful update |
| `PATCH /orders/ord_42` | Apply changes described in the patch document | `200` with response or `204` on success with no content |
| `DELETE /orders/ord_42` | Request removing the association between the target URI and the resource's current functionality, if allowed by the API | `204` when successfully executed with no content; other results possible per contract |

These are examples, not an exhaustive list of all valid outcomes. Business rules might prohibit deleting or updating a confirmed order.

`PUT` means replacing state according to the resource's contract. That does not mean the client gets to overwrite every internal database column or alter server-managed fields.

`DELETE` also does not guarantee that all physical data has been wiped from every storage location. The system may need to retain history for business reasons; the API contract must clarify the observable behavior of the resource.

### Resource existence does not mean every response has JSON

A `204 No Content` response has no body. A `HEAD` request also receives a response without a body even though the resource may exist and `GET` may return its representation.

If `GET` fails and the server returns a body describing the error, that body describes the request's problem, not a successful order with an added `error` field. The client must inspect the status code and content type before decoding data as `OrderResponse`.

## 8. Resource state and client interaction state

Two types of state are frequently confused:

| Type of state | Example | Typically responsible component |
| --- | --- | --- |
| Resource state | Order is `DRAFT`, saved shipping address | Server manages according to business rules |
| Client application interaction state | Which tab the user has open, which filter is selected, which link will be opened next | Client manages the interaction flow |

With REST's stateless interaction style, each request must carry enough information for the server to understand and process it without relying on remembering previous conversational steps of the client.

For example, a request to read an order must include the order's URI and authentication credentials if required by the API. The client should not simply send "read the order selected in the previous step" and expect the server to remember its previous screen.

Stateless does not mean the server cannot use a database. The server still stores orders, access permissions, and required business data. The distinction lies between durably managed resource state and conversational context that a request depends on to be understood.

A shopping cart can also be a resource stored on the server if it has a clear identifier and contract. Storing the cart does not automatically make the API lose statelessness; one must examine whether requests themselves carry sufficient interaction context.

## 9. Links between resources help the client proceed

A representation can contain links to related resources:

```json
{
  "id": "ord_42",
  "status": "CONFIRMED",
  "links": {
    "self": "/orders/ord_42",
    "shipment": "/orders/ord_42/shipment"
  }
}
```

The client can use the `shipment` link to fetch shipping information. This approach expresses relationships between resources instead of forcing the client to deduce every URI from scattered identifiers.

In the example, `links`, `self`, and `shipment` are conventions of the illustrative contract. Plain JSON does not inherently define the meaning of these names. The API needs to document link relations, how URIs are resolved, and supported interactions, or use a media type with suitable conventions.

In REST, hypermedia also plays the role of guiding available interaction steps through representations. Merely adding a `links` field is not enough to conclude that an API satisfies all REST constraints.

### Resource collections also have their own representations

A request to read the orders collection might return:

```http
GET /orders?status=DRAFT&page=0&size=2 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```json
{
  "items": [
    {
      "id": "ord_42",
      "status": "DRAFT"
    },
    {
      "id": "ord_43",
      "status": "DRAFT"
    }
  ],
  "page": 0,
  "size": 2,
  "hasNext": true,
  "links": {
    "next": "/orders?status=DRAFT&page=1&size=2"
  }
}
```

This is a representation of a query result over the orders collection, not the full representation of an individual order. Query parameters are part of the URI; filtering and pagination help specify the requested result. The API still needs to clearly define page numbering, sort order, and response structure.

Summary representations in a list may contain fewer fields than detail representations. Clients should not assume that every item in a list contains enough data for a detail screen.

## 10. Illustration with Java/Spring

On the server side, the HTTP handling layer can be separated from business services and external response models. The example below assumes a configured Spring MVC application, using Java with `record` support and a JSON converter. Types are shown concisely in the same code snippet to illustrate relationships; during implementation they can be separated into appropriate Java files.

```java
import java.net.URI;
import java.util.Optional;

import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

record OrderResponse(
        String id,
        String status,
        long totalAmount,
        String currency,
        URI self
) {}

interface OrderQueryService {
    Optional<OrderResponse> findVisibleOrder(String orderId);
}

@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderQueryService orderQueryService;

    OrderController(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @GetMapping(
        value = "/{orderId}",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<OrderResponse> getOrder(
            @PathVariable("orderId") String orderId) {
        OrderResponse response = orderQueryService
                .findVisibleOrder(orderId)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Order not found"
                ));

        return ResponseEntity.ok(response);
    }
}
```

Relationship between the code and the model:

| Code element | Meaning |
| --- | --- |
| `/orders/{orderId}` | URI template for identifying an order resource |
| `@GetMapping` | Maps read interaction via `GET` |
| `OrderQueryService` | Boundary for calling business logic and fetching appropriate data |
| `OrderResponse` | Public representation model for reading an order |
| Spring's JSON converter | Encodes the response object into a JSON body |
| `ResponseEntity.ok(...)` | Creates a success response with code `200` |

The snippet does not provide an implementation of `OrderQueryService`. The implementation must coordinate with authentication, authorization checks, and actual data sources; the name `findVisibleOrder` does not automatically create those checks. Consistent error body generation also needs to be designed separately.

The `totalAmount` field uses an integer in the example under a contract representing money in the specified unit for VND. For multi-currency systems, units and calculation rules must be explicitly documented rather than inferred solely from the `long` type.

Not returning persistence entities directly helps prevent accidentally exposing internal columns or letting database schema changes alter the API contract. A DTO is an implementation choice for that goal, not a specific requirement of REST.

## 11. Misconceptions that easily lead design astray

### "The resource is the JSON received"

JSON is a representation. A resource has an identity and state in the business model; it can be described using other data formats.

### "The URI must reveal which controller or table is handling it"

A URI is a public identifier. Renaming a controller, splitting services, or changing databases should not force clients to change URIs if the public contract has not changed.

### "Whatever field the client sends, the server saves"

A request is an interaction proposal according to the contract. The server decides which fields are writable, which fields are computed, and which operations are valid. For example, a buyer cannot mark an order as paid simply by editing JSON.

### "HTTP 200 means the data remains fresh at all times afterward"

A representation reflects data at the time it was generated or retrieved from cache per policy. Another client could update the resource immediately afterward. Cache validators and concurrent update controls help address this when needed.

### "Client and server are always two fixed programs"

Roles are determined per interaction. A service receiving external requests can still act as a client when calling another system.

### "Having HTTP endpoints returning JSON satisfies all characteristics of REST"

HTTP and JSON are common implementation vehicles. Evaluating REST also requires examining how uniform interface, statelessness, caching, layering, and interaction-guiding representations are organized. This lesson focuses on the foundational concepts for understanding those constraints.

## 12. Self-practice exercise

Suppose you need to design a library API with operations to view a book and create a loan.

1. Propose URIs for a book, the loans collection, and a specific loan.
2. Write a summary JSON representation for a book and a detailed representation with additional information.
3. Identify the client and server when the library app calls the lending service, and then when the lending service calls the notification service.
4. Write a request to create a loan and a success response containing `Location`.
5. Indicate which fields the client is allowed to send and which fields the server must decide itself.
6. Explain why changing `status` in JSON in the browser does not change the loan on the server.

One direction for comparison:

- Book: `/books/book_7`.
- Loans collection: `/loans`; new loan: `/loans/loan_12`.
- `POST /loans` receives the book ID and input fields permitted by the contract; the server determines the borrower from the authentication context when appropriate, validates conditions, and issues the loan ID.
- On successful creation, the response can be `201 Created`, `Location: /loans/loan_12`, and the loan representation.
- The client cannot unilaterally determine book availability or loan approval simply via a property in the request.

When reading or designing an endpoint, articulate it completely: **which client is sending which method to which resource, what the body means, which conditions the server checks, and how the response describes the outcome**. Once you can state that sentence clearly, the relationship between resource, representation, client, and server becomes concrete.
