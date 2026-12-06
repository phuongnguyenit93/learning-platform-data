# Distinguishing the REST Architectural Style from the HTTP Protocol and JSON Format

## Lesson Objectives

In the **Overview** chapter of the **INTEGRATION_API_REST** module, this lesson helps you distinguish three concepts that frequently appear together yet serve three different roles:

- **REST** establishes architectural constraints on how components of a distributed system interact.
- **HTTP** provides communication semantics: methods, status codes, headers, and message-processing rules.
- **JSON** provides a syntax for representing data that parties can exchange.

After this lesson, you should be able to explain why an API using HTTP and returning JSON is not sufficient to be considered REST-compliant, as well as read an API exchange and identify which decisions belong to architecture, protocol, or data format.

This distinction forms the foundation for subsequent parts of the module: resource and URI design, HTTP methods and status codes, data contracts, pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and API testing with Java/Spring or equivalent technologies.

## 1. Three questions, three roles

Suppose a sales application needs to retrieve information about an order.

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

The server returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30

{
  "id": 42,
  "status": "CONFIRMED",
  "totalAmount": 250000,
  "currency": "VND"
}
~~~

This is the HTTP/1.1 message presentation for readability. You should not assume every HTTP version transmits messages in this exact text format.

| Question | Related concept | Expression in the example |
|---|---|---|
| What does the system organize interaction around? | REST | The order is a resource; the client accesses a representation through the resource's URI |
| Which operation does the client request and how does the server report the outcome? | HTTP | The `GET` method, status code `200`, headers, and caching rules |
| Which syntax encodes the data in the body? | JSON | An object containing the fields `id`, `status`, `totalAmount`, `currency` |

These aspects are related. REST can leverage HTTP semantics to implement a uniform interface; HTTP can carry a JSON representation. However, the presence of any single component does not prove the remaining components are designed properly.

A more accurate phrasing than "This API is JSON REST" is:

> This API is designed around resources over HTTP and uses JSON as a data representation format.

To claim a system is fully REST-compliant, you must evaluate additional architectural constraints, not just inspect sample requests and responses.

## 2. REST is an architectural style

**REST** stands for **Representational State Transfer**. REST describes a set of architectural constraints for distributed systems. It is not a transport protocol, a Java library, or a file format.

### 2.1. Resource differs from representation

A **resource** is a concept that an API identifies and makes available for interaction, such as an order, a customer, or a product list.

A **representation** is data describing the state of a resource at a point in time, exchanged between client and server.

For an order with URI `/orders/42`:

- The resource is order number 42.
- The JSON in the response is a representation of the order.
- An XML or HTML representation can also describe that same resource.
- The database record is a persistence detail; the API does not have to expose the raw table structure externally.

For example, the database might store `customer_id`, `internal_version`, and various internal processing details. The public representation only needs to contain fields matching the contract and the client's access permissions.

This is why REST design is not merely turning every table into a CRUD endpoint.

### 2.2. Core constraints of REST

| Constraint | Practical meaning |
|---|---|
| Client–server | Separates user-interface responsibilities from resource-providing responsibilities so both sides can evolve independently per contract |
| Stateless | Each request contains all context needed for processing; the server does not rely on implicit conversational state kept for a client from a previous request |
| Cache | Reusability and caching conditions for responses must be properly specified; some responses are cacheable while others must be restricted or forbidden |
| Uniform interface | Components interact through a uniform interface rather than each operation having completely custom conventions |
| Layered system | Interactions allow intermediary layers such as proxies or gateways to participate without the client needing to know the full backend topology |
| Code on demand, optional | The server may send executable code to extend client capability; this constraint is optional and rarely appears in typical data APIs |

**Uniform interface** encompasses four notable aspects:

1. Resource identification.
2. Manipulation of resources through representations.
3. Self-descriptive messages so recipients know how to process them.
4. Hypermedia driving application state transitions.

Therefore, simply naming URIs with nouns and using `GET`, `POST`, `PUT`, `DELETE` is not enough to prove the entire architecture conforms to REST.

In practice, the term "REST API" is often used broadly for resource-oriented HTTP APIs. When evaluating a system, specify which characteristics it satisfies. In particular, many such APIs do not implement hypermedia as an application navigation mechanism.

### 2.3. Stateless does not mean the server stores no data

A server can still store orders, shopping carts, permissions, or drafts in a database. That is resource state or business data.

What to avoid is forcing a new request to depend on implicit conversational context, such as:

~~~text
Request 1: select store A and record it in the client's session.
Request 2: fetch the product list, without indicating which store.
The server must remember request 1 to understand request 2.
~~~

A more context-explicit design could be:

~~~http
GET /stores/A/products HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

The path specifies the resource scope. If authentication is required, the request must also carry appropriate credentials.

The mere presence of cookies or tokens does not determine whether a system is stateless. You must examine whether the server is forced to remember client conversational state to interpret a request. Similarly, using JWT does not automatically make an entire API REST-compliant.

## 3. HTTP is an application protocol

HTTP defines how clients and servers express requests, outcomes, and related metadata. HTTP is not merely a pipe for a JSON string.

An HTTP request has key components such as:

- **Method**: type of request, such as `GET` or `POST`.
- **Request target/URI**: destination to which the request is directed.
- **Headers**: metadata, conditions, authentication credentials, content acceptance, etc.
- **Body if present**: payload sent with the request.

A response has a status code, headers, and optionally a body. The body is not required to always be JSON, and may not even exist.

### 3.1. Methods have semantics, not just operation names

| Method | General semantics | Safe | Idempotent per HTTP semantics |
|---|---|---|---|
| `GET` | Retrieve a representation of the target resource | Yes | Yes |
| `POST` | Request the target resource to process the submitted payload according to its own semantics | No | Not guaranteed |
| `PUT` | Create or replace the state of the target resource with the submitted payload | No | Yes |
| `PATCH` | Apply a set of changes to the target resource | No | Not guaranteed |
| `DELETE` | Remove the association between the target URI and its current functionality/resource | No | Yes |

**Safe** means the requested semantics are primarily read-only, requesting no change to business state. The server can still write logs or statistics when handling a `GET`.

**Idempotent** means the intended effect on the server of multiple identical requests is equivalent to a single request. This does not require every call to return the same body or status code. For example, the first delete might return `204`, while a repeated delete might return `404`, yet the resource is not "deleted an extra time" with a new business effect.

A specific `PATCH` operation can be designed to be idempotent. For instance, "set status to CONFIRMED" differs from "increment quantity by 1." The method name itself does not guarantee every `PATCH` implementation is idempotent.

In the table, `POST` does not solely mean "create record"; creating a resource is a very common use of it. When duplicate creation on retry must be prevented, the API needs additional design, such as an idempotency key mechanism and duplicate-handling policy.

The following example uses syntactically valid HTTP but violates method expectations:

~~~http
GET /orders/42/delete HTTP/1.1
Host: api.example.com
~~~

If this request actually deletes the order, it violates the safe semantics of `GET`. Browsers, crawlers, prefetchers, or intermediaries may process a `GET` link expecting the operation to be read-only. Returning JSON does not fix this problem.

### 3.2. Status codes communicate outcomes at the HTTP layer

Some common examples:

| Code | Meaning to distinguish |
|---|---|
| `200 OK` | Request succeeded, usually with a body representing the result |
| `201 Created` | Request succeeded and created one or more resources |
| `204 No Content` | Request succeeded and the response has no body content |
| `400 Bad Request` | Server cannot or will not process due to an error attributed to the request |
| `401 Unauthorized` | Request lacks valid authentication credentials for the target resource |
| `403 Forbidden` | Server understood the request but refuses to fulfill it |
| `404 Not Found` | Current representation of the target resource was not found, or the server chooses not to disclose its existence |
| `500 Internal Server Error` | Server encountered an unexpected condition preventing it from fulfilling the request |

Do not assume every business error must use the same code. Choose codes according to specific semantics, then describe the error in the body following a consistent contract.

If a client calls to retrieve a nonexistent order, a clear representation could be:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "ORDER_NOT_FOUND",
  "message": "The requested order was not found."
}
~~~

Status `404` is HTTP information; the `code` and `message` structure is the API's data contract; the braces and strings are JSON syntax.

Conversely, if an API always returns `200` and puts every real outcome into a `success` field in the body, tools observing only HTTP status codes will struggle to distinguish success from error. That may be a system's private convention, but it should not be regarded as full use of HTTP semantics.

### 3.3. Headers have meaning independent of JSON

In the opening example:

~~~http
Content-Type: application/json
Cache-Control: private, max-age=30
~~~

- `Content-Type` describes the media type of the representation in the body.
- `Cache-Control` governs how caches are allowed to handle the response.
- `private` restricts storing the response to private caches; shared caches must not store that response.
- `max-age=30` specifies the freshness lifetime in seconds under this caching policy.

A JSON field `"cache": true` does not replace HTTP caching headers. Intermediaries are under no obligation to understand such a custom convention.

Similarly, a `"status": 404` field in JSON does not turn a `200 OK` response into an HTTP `404 Not Found` response.

For sensitive data or immediate-freshness requirements, caching policies must be tailored individually; do not copy `max-age=30` onto every endpoint.

## 4. JSON is a data format

JSON describes data using objects, arrays, strings, numbers, booleans, and `null`. This format does not define resources, HTTP methods, authorization, or business state-transition rules.

The following is a JSON document:

~~~json
{
  "id": 42,
  "createdAt": "2026-11-17T09:30:00Z",
  "totalAmount": 250000,
  "currency": "VND",
  "items": [
    {
      "productId": 7,
      "quantity": 2
    }
  ],
  "paid": false,
  "note": null
}
~~~

Just by looking at this document, you cannot tell:

- Whether it is an order-creation request or an order-read response.
- Whether it is exchanged over HTTP, a message queue, or stored in a file.
- Whether the client is permitted to modify `paid`.
- Which unit `totalAmount` uses and whether fractional values are allowed.
- How `note: null` differs from omitting the `note` field.
- When an order is allowed to transition from one status to another.

These aspects must be defined in the contract and business design.

### 4.1. Valid JSON is not necessarily valid data

~~~json
{
  "quantity": -3,
  "currency": "UNKNOWN",
  "createdAt": "tomorrow"
}
~~~

The snippet above is syntactically valid JSON. It can still be invalid under the API contract:

- `quantity` must be a positive integer.
- `currency` must belong to the allowed set of values.
- `createdAt` must follow the agreed date-time format.

JSON has no dedicated date-time type; date-time strings require a contract convention. JSON also does not specify monetary calculation rules, rounding, or precision of number-parsing libraries.

Therefore, distinguish at least three levels:

1. **Syntax**: whether the body can be parsed as JSON.
2. **Schema/contract**: whether fields, types, required values, and constraints are correct.
3. **Business logic**: whether operating on this data is valid in the current situation and for the current caller.

OpenAPI can describe many aspects of an HTTP contract and data schemas. Having an OpenAPI file does not automatically prove the overall architecture complies with REST or that all business rules have been implemented.

### 4.2. Some syntax reminders

In standard JSON:

- Property names and string values use double quotes.
- Comments are not allowed.
- Trailing commas after the last element are not allowed.
- Values are not limited to objects; arrays and other JSON values can also be a JSON document.

The JavaScript snippet below is not standard JSON:

~~~javascript
{
  id: 42, // order ID
}
~~~

Just because a testing UI displays an object does not mean the actual body has valid JSON syntax or the right `Content-Type` header.

## 5. Relationships between REST, HTTP, and JSON

### 5.1. Using HTTP and JSON is not enough to be REST

Consider an endpoint centralizing all commands:

~~~http
POST /rpc HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json

{
  "action": "getOrder",
  "arguments": {
    "orderId": 42
  }
}
~~~

This design uses HTTP and JSON. The interface is organized around invoking command names in the body, closer to RPC than a resource interface utilizing uniform HTTP semantics.

RPC is a design choice with its own use cases. The point here is that one cannot conclude "REST" simply from the presence of `POST` and JSON. Likewise, the mere presence of `POST` is not enough to conclude an API is non-REST.

A resource-oriented design for reading the same order could be:

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Changing the URI and method expresses the read intent via the HTTP interface, but a full REST evaluation must still examine the constraints outlined in section 2.

### 5.2. REST does not require JSON

A resource can have multiple representations:

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.com
Accept: application/xml
~~~

If the server supports XML for this resource, it can return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/xml

<order>
  <id>42</id>
  <status>CONFIRMED</status>
</order>
~~~

The XML format does not strip the system of its REST characteristics. Conversely, switching XML to JSON does not automatically improve the architecture.

Two headers frequently confused:

| Header | Question it answers |
|---|---|
| `Content-Type` | Which media type does the content carried by this message belong to? |
| `Accept` | Which media types does the request sender accept for the response? |

In a request with a JSON body, the client may send both `Content-Type: application/json` and `Accept: application/json`: one header describes the outbound data, and the other describes the desired inbound data.

The server can only select a representation it actually supports. If it cannot provide a matching representation and chooses not to ignore the negotiation request, the server may return `406 Not Acceptable`. Sending a request body in a media type the endpoint does not support typically results in `415 Unsupported Media Type`. Headers do not automatically convert data.

When a response is selected based on `Accept`, cache configuration typically needs `Vary: Accept` so caches distinguish representations by this header.

### 5.3. HTTP is not used solely for REST

HTTP can also serve:

- HTML pages and static assets.
- RPC APIs.
- GraphQL.
- File uploads or downloads.
- Other interfaces with their own contracts.

Thus, "HTTP API" describes communication transport, whereas "REST API" makes an additional claim about system design.

REST is described at the architectural style level, not tied to a specific HTTP version. Within this module, examples implement REST over HTTP; HTTP semantics must be applied consistently.

### 5.4. JSON is not used solely in HTTP

A message in a queue, a configuration file, or a data export record can all contain JSON. They do not become REST just because they use the same format as a web API.

The relationship to remember is:

~~~text
REST: organizes interactions via architectural constraints.
  ↓ Can be implemented by leveraging the HTTP interface.
HTTP: carries requests, outcomes, headers, and optionally a body.
  ↓ The body can use a JSON media type.
JSON: represents data structures according to a defined syntax.
~~~

The arrows describe a common combination, not equivalence or sufficiency.

## 6. Example walkthrough of creating and retrieving an order

The client creates an order:

~~~http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json

{
  "customerId": 15,
  "items": [
    {
      "productId": 7,
      "quantity": 2
    }
  ]
}
~~~

The server responds:

~~~http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/json

{
  "id": 42,
  "status": "PENDING",
  "totalAmount": 250000,
  "currency": "VND",
  "links": [
    {
      "rel": "self",
      "href": "/orders/42"
    }
  ]
}
~~~

Then the client can read the new resource:

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Analyzing each layer:

| Decision | Layer to understand |
|---|---|
| Treat the orders collection and individual orders as resources | Resource-oriented design in REST |
| Use `POST` on the orders collection to request creation | Mapping operations to HTTP semantics |
| Use `201` to report that a resource was created | HTTP |
| Use `Location` to indicate the URI of the newly created resource | HTTP |
| Represent the order as an object and items list as an array | JSON |
| Specify that `quantity` must be positive and the server calculates the total | Data contract and business logic |
| Provide a link with relation `self` | A hypermedia element in the representation |

The `links` structure above is an illustrative API convention, not a special field defined by JSON itself. Clients wishing to use it must understand the contract for link relations.

A `self` link only illustrates the ability to point to a resource. It is not enough to prove the full hypermedia mechanism driving application state transitions. For instance, if an API provides links for currently permitted actions, the client still needs to understand relation semantics, how to submit requests, and required payloads.

The request body also does not have to match the response body. The client submits an intent to create an order; the server returns the established state after authorization checks, validation, and business processing.

## 7. Relation to Java/Spring

The minimal example below focuses on an endpoint for reading an order:

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping(
        value = "/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<OrderView> getById(@PathVariable("id") long id) {
        OrderView order = new OrderView(id, "CONFIRMED", 250000L, "VND");
        return ResponseEntity.ok(order);
    }

    public record OrderView(
        long id,
        String status,
        long totalAmount,
        String currency
    ) {
    }
}
~~~

The snippet uses Java with `record` support, inside a Spring MVC application configured with an appropriate JSON converter. Data is constructed directly to clarify concepts; a real application needs to retrieve data through a business layer and handle nonexistent cases.

Roles in the example:

- `@RequestMapping` and `@GetMapping` declare URI/HTTP method mappings.
- `ResponseEntity.ok(...)` creates a response with status code `200`.
- `produces` declares the media type the endpoint can produce.
- Spring's HTTP message converter, commonly combined with Jackson, converts Java objects into JSON.
- `OrderView` describes the exchanged data on the Java side.

The `@RestController` annotation name does not verify REST constraints. A controller can still design command-based URIs, misuse `GET` to mutate data, or return inappropriate status codes.

Similarly, changing `produces` to XML is not enough to support XML if the application lacks an appropriate converter and data model.

When testing, test each aspect individually: method and URI, HTTP status, headers, body, and business rules. Testing only that JSON contains an `id` field will miss many critical bugs.

## 8. Misconceptions to avoid

| Claim | More accurate understanding |
|---|---|
| "Returning JSON is REST." | JSON only describes the data format; architecture and interaction style must be evaluated |
| "Using HTTP is REST." | Many other interface styles also use HTTP |
| "REST requires JSON." | A resource can be represented in multiple media types |
| "REST is just CRUD." | Resources and business interactions are broader than direct operations on database tables |
| "Having nouns in URIs is enough." | URIs are only one part; there are also message semantics, caching, statelessness, hypermedia, and other constraints |
| "HTTP's only job is transferring the body." | Methods, statuses, and headers all carry semantics that clients and intermediaries rely on |
| "Valid JSON means a valid request." | It must also satisfy schema, access permissions, and business rules |
| "Stateless means no database." | The server still persists resources; what matters is avoiding reliance on implicit conversational state |
| "Having OpenAPI or `@RestController` achieves REST." | Tools and annotations do not substitute for architectural design |
| "JSON or REST automatically guarantees security." | HTTPS, authentication, and authorization must be designed and implemented separately |

## 9. Self-check

### Questions

1. An API uses `POST /rpc` and JSON containing `action: "findProduct"`. From that information alone, can you conclude the API complies with REST?
2. `GET /products/7` returns XML. Does XML prevent the design from following REST?
3. A response has the status line `200 OK` and body `{"status": 404}`. What is the actual HTTP status code?
4. A JSON request has `{"quantity": -1}`. If JSON parsing succeeds, is the request completely valid?
5. Two `DELETE /orders/42` calls return `204` and `404`, respectively. Does this code difference prove the operation is not idempotent?
6. An application uses `@RestController`, JWT, and JSON. What else needs to be checked before calling it a full REST implementation?

### Suggested answers

1. Not yet. The example only shows HTTP and JSON, with a command-invoking interface closer to RPC. Architectural constraints must be evaluated; do not infer REST from body format.
2. No. XML is a representation choice; architecture is not determined by choosing XML over JSON.
3. The HTTP status code is `200`. The field in the body is data under a custom contract.
4. No. Values must also satisfy the schema and business rules; if quantity must be positive, this request fails validation.
5. No. Idempotency considers the intended effect on the server, not requiring two identical responses.
6. Examine how resources are identified and interacted with, HTTP semantics, self-descriptive messages, statelessness, caching policies, intermediary layers, and hypermedia. At the same time, authentication and authorization must be checked independently.

When reading or designing an API, articulate three things separately: **how the system organizes interactions, how the protocol expresses requests and outcomes, and what format represents the data**. This clarity helps you choose the right tool to solve the right problem in upcoming lessons.
