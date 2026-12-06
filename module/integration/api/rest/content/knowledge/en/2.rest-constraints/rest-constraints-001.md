# Client-Server and Separation of Concerns Between UI and Data

## 1. Lesson Objectives

In the **REST Constraints** chapter of the **INTEGRATION_API_REST** module, this lesson focuses on the **client-server** constraint: the client and the server hold distinct responsibilities and communicate over a clear contract so they can evolve relatively independently.

After this lesson, you will be able to:

- Identify the client, server, and data storage in a REST API scenario.
- Distinguish presentation responsibility, business responsibility, and storage responsibility.
- Design an HTTP contract so that user interfaces consume data without depending on database structure.
- Explain why input validation on the UI does not replace validation on the server.
- Apply this separation when organizing a Java/Spring application or equivalent technology.

## 2. Starting from an Ordering System

A store has three places that use the same order data:

1. A website for customers to place orders and view progress.
2. A mobile app for customers to perform the same operations.
3. An admin screen for staff to process orders.

These interfaces have different layouts. The website uses tables, the mobile app uses compact cards, and the admin screen requires filters and staff actions. However, the rules determining selling price, total amount, and valid order statuses must be consistent.

If each interface accessed the database directly and applied ordering rules on its own, the same order could be processed in different ways. Changing a column in the database could also force all three interfaces to change accordingly.

A suitable organization is to place order management capabilities behind an API:

```mermaid
flowchart LR
    Web[Client: website] -->|HTTP request| API[Server: REST API]
    Mobile[Client: mobile app] -->|HTTP request| API
    Admin[Client: admin UI] -->|HTTP request| API
    API -->|Reads and writes via persistence layer| DB[(Database)]
    API -->|HTTP response| Web
    API -->|HTTP response| Mobile
    API -->|HTTP response| Admin
```

The website and mobile app do not need to know which tables the data lives in, what primary key types are used, or which storage technology persists them. They need to know how to send requests and how to interpret API responses.

That is the direct value of separating responsibilities: the UI is optimized for the user, while the server manages resource access and shared rules.

## 3. What Does the Client-Server Constraint Say?

### 3.1. Two Roles and One Communication Boundary

In an interaction:

- The **Client** initiates a request to use a capability provided by another party.
- The **Server** receives the request, performs appropriate processing, and returns a response.

REST's client-server constraint separates user interface concerns from data management and storage concerns. When both sides communicate through an agreed interface, internal changes on one side are less likely to force changes on the other.

For example, a UI can switch from a list to a table without changing the total-calculation algorithm. The server can change its storage mechanism while keeping the order representation that clients currently use.

This ability to change independently is **conditional**: both sides must remain compatible with the communication contract. If the server renames a required field or changes the meaning of a status, clients can still be affected.

### 3.2. A Client Is Not Necessarily a Browser

A client can be:

- A web application running in a browser.
- A mobile app or desktop application.
- A Java program calling another service's API.
- A testing tool sending HTTP requests.

A component can also play both roles in different interactions. The order service is a server to the mobile app, but acts as a client when calling the payment API.

### 3.3. It Is a Responsibility Boundary, Not a Machine-Count Requirement

The client and server can run on the same machine in a development environment. Splitting them into two repositories, deploying them on two machines, or using microservices is not a prerequisite for satisfying the client-server constraint.

Conversely, placing the frontend and backend on separate machines is not enough to prove good separation of concerns. If the frontend still needs to know table names, internal query formats, or make authoritative business decisions, the two sides remain tightly coupled.

Client-server is also only one REST constraint. A system where a client calls a server over HTTP does not automatically satisfy all REST constraints.

## 4. How Should Responsibilities Be Divided?

### 4.1. Responsibility Table for the Ordering Application

| Concern | Usually Handled by Client | Usually Handled by Server |
|---|---|---|
| Presentation | Layout, navigation, date and currency formatting according to display context | Providing data and semantics clear enough for the client to present |
| Input | Collecting selections, reporting early errors, holding in-progress input state | Validating the request before accepting it for processing |
| Ordering rules | Displaying hints, calculating estimates for user reference | Determining valid prices, purchase eligibility, total amount, and state transitions |
| Resource access | Sending requests with appropriate authentication credentials | Authenticating and authorizing each operation and resource |
| Storage | Holding interaction data, such as filters or drafts | Managing authoritative data and update consistency |
| Operation outcome | Displaying results, errors, and next options | Returning HTTP status codes along with structured response bodies |

This is a typical division for this application. It should not be interpreted as an absolute rule that the client may never hold data or that the server may never generate UI content.

### 4.2. Client Data and Authoritative Data Have Different Roles

The client may hold a temporary shopping cart, loaded lists, search filters, or an unsent draft. An application may even support offline actions.

Such data must be distinguished from the system's authoritative data. When the client sends a request to create an order, the server must re-verify conditions at processing time. Prices displayed by the client may be stale; inventory may have changed; the user may have lost permission to perform the operation.

For example:

```text
Client is displaying:
  Product P-100 has unit price 125,000 VND.
  User selects quantity 2.
  Estimated total is 250,000 VND.

When creating the order:
  Client sends product ID and quantity.
  Server retrieves the applicable price at processing time.
  Server calculates the total and saves the order according to business rules.
  Client displays the result accepted by the server.
```

If the system needs to honor a quoted price for the customer, the design can introduce a price quote or price version. Regardless of the mechanism chosen, deciding whether a price is accepted must still be enforced on the server.

### 4.3. Validating Data on Both Sides

Suppose product quantity must be a positive integer:

- The client validates immediately as the user types to provide fast feedback.
- The server validates again because requests may arrive from other clients, older app versions, or programs crafting requests directly.

This duplication is intentional. Client-side validation improves user experience; server-side validation protects the rules that every API caller must obey.

A disabled button or an input field restricted to positive numbers cannot be treated as proof that the server will never receive a negative quantity.

## 5. The HTTP Contract Keeps Both Sides Coordinated

Separation of concerns works only if the communication boundary has clear semantics. In a REST API, clients typically work with resource URIs, HTTP methods, status codes, and data representations.

For the ordering problem, part of the contract might look like:

| Need | Request | Normal Outcome |
|---|---|---|
| Create an order | `POST /orders` | `201 Created`, returns order representation and `Location` of the new resource |
| View an order | `GET /orders/{orderId}` | `200 OK`, returns order representation the caller is allowed to view |
| View order list | `GET /orders` with documented parameters | `200 OK`, returns list scoped by access permissions |

This information is incomplete without data definitions. Both sides also need to agree on:

- The type and meaning of each field, required fields, and fields allowed to be absent.
- Status values the client may receive and how to handle unknown values.
- Currency units, timestamp formatting rules, and monetary amount rules if used by the API.
- Authentication conditions, access permissions, and error structure.
- Which changes remain compatible with existing clients.

The contract can be described using OpenAPI along with request and response examples. That documentation serves both sides; it must accurately reflect the implemented behavior.

### 5.1. Order Creation Request

The example below omits authentication credentials to focus on the data boundary. A real API must still enforce the chosen authentication and authorization mechanisms.

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{
  "items": [
    {
      "productId": "P-100",
      "quantity": 2
    }
  ]
}
```

The client sends the intent to purchase products. In this contract, the client does not send table names, SQL statements, final total amount, or order approval authority.

The server identifies the user from the authentication context, checks order-creation permission, validates products and quantities, determines applicable prices, and persists the required updates according to business rules.

### 5.2. Order Creation Response

Suppose the server accepts the order at 125,000 VND per unit:

```http
HTTP/1.1 201 Created
Location: /orders/ord_8421
Content-Type: application/json

{
  "id": "ord_8421",
  "status": "PENDING",
  "items": [
    {
      "productId": "P-100",
      "quantity": 2,
      "unitPrice": 125000
    }
  ],
  "totalAmount": 250000,
  "currency": "VND"
}
```

In this example, the contract specifies that `unitPrice` and `totalAmount` are represented as integer Vietnamese dong. Clients should never have to guess whether an amount is in dong, thousands of dong, or minor currency units.

`201 Created` describes the outcome of the HTTP request. The `status: "PENDING"` field describes the business state of the order. These two kinds of status serve different purposes.

The client can navigate to the detail screen, display the order ID, and format the total amount as `250.000 ₫`. The server does not need to know whether that screen uses a table, a card, or a dialog.

### 5.3. Response When Data Is Invalid

With quantity equal to `0`, the example contract chooses to return `400 Bad Request` and an agreed error structure:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "code": "INVALID_ORDER_INPUT",
  "message": "Order creation input is invalid.",
  "fieldErrors": [
    {
      "field": "items[0].quantity",
      "code": "MUST_BE_POSITIVE",
      "message": "Quantity must be greater than 0."
    }
  ]
}
```

This is an illustrative API error structure, not a mandatory format for every REST API. The client can use `field` to bind the error to the corresponding input field and use `code` for more stable handling than parsing message text.

The server should avoid exposing SQL statements, stack traces, or storage schema details in client-facing responses. Such information belongs to internal diagnostics.

## 6. Resource Representations Are Not Copies of Database Tables

A common design mistake is serializing a persistence object directly to JSON and treating it as the API contract.

Suppose the orders table has these columns:

```text
orders
  id
  customer_id
  status_code
  total_amount
  internal_review_note
  row_version
```

The client may need the order ID, status, and total amount, but not necessarily the internal review note or record version. The column name `status_code` does not have to appear in the API either.

An appropriate representation can aggregate from multiple sources:

```json
{
  "id": "ord_8421",
  "status": "PENDING",
  "totalAmount": 250000,
  "currency": "VND",
  "itemCount": 2
}
```

In this example, `itemCount` is the total number of product units in the order. That meaning must be documented clearly because another client might misinterpret it as the number of line items.

An API resource can be composed from multiple tables, computed values, or other services. Clients interact with the resource's meaning through the provided representation instead of depending directly on the storage model.

When the contract stays unchanged, the server can rename columns, adjust queries, or add internal caching. Those changes must still preserve the behavior committed to clients.

## 7. Applying in a Java/Spring Application

### 7.1. Distinguishing the External Boundary from Internal Layers

In a Java/Spring application, a familiar organization is:

```text
Client
  |
  | HTTP: URI, method, headers, JSON, status
  v
Controller / HTTP adapter
  |
  | Passes data and call context to application processing
  v
Application service / domain
  |
  | Applies business rules, coordinates updates
  v
Repository / persistence adapter
  |
  v
Database
```

The client-server constraint sits at the boundary between the caller and the API provider. Splitting controller, service, and repository is the server's internal organization, not the constraint itself.

The controller should handle HTTP concerns and delegate work appropriately. Rules such as calculating totals or checking state transitions should be enforced where all relevant flows use them consistently. The repository handles persistence access according to the application design.

### 7.2. Using DTOs for Data Crossing the API Boundary

The following Java example only describes the data shapes for the contract above. The `record` types do not perform input validation, authentication, HTTP mapping, or persistence on their own.

```java
import java.math.BigDecimal;
import java.util.List;

record CreateOrderLineRequest(String productId, int quantity) {}

record CreateOrderRequest(List<CreateOrderLineRequest> items) {}

record OrderLineResponse(
        String productId,
        int quantity,
        BigDecimal unitPrice
) {}

record OrderResponse(
        String id,
        String status,
        List<OrderLineResponse> items,
        BigDecimal totalAmount,
        String currency
) {}
```

A DTO is an object that transfers data across a boundary. Request and response are separated because what the client is allowed to propose differs from what the server returns after processing.

In this contract:

- The request contains the product ID and quantity selected by the user.
- The response adds the server-assigned order ID, status, accepted unit price, and total amount.
- Neither DTO needs to expose ORM relationships or internal notes.
- Using `BigDecimal` in Java supports accurate monetary calculations according to chosen rules; the example contract still only accepts integer dong amounts.

The server must also verify that `items` is non-empty, each element is valid, quantities are positive, and other business constraints are met. Defining DTOs does not replace those checks.

### 7.3. Order Creation Processing Flow

The following pseudocode describes responsibilities, not a complete implementation:

```text
HTTP adapter:
  Read request and authentication context.
  Verify input payload can be parsed.
  Pass request to order creation service.

Order creation service:
  Verify caller is authorized to create orders.
  Validate products, quantities, and ordering conditions.
  Fetch valid prices from server-managed source.
  Calculate total and create order per business rules.
  Persist changes with appropriate consistency guarantees.
  Return created order result.

HTTP adapter:
  Map result to response DTO.
  Return 201 Created and Location.
  Map expected errors to HTTP status codes and structured error payloads.
```

Details of transactions, inventory contention, and duplicate request handling must be designed specifically for the problem. The client-server constraint identifies where responsibility lies for enforcing those decisions; by itself it does not solve them.

## 8. Clients Are Autonomous in UI, Yet Still Depend on the Contract

### 8.1. Examples of Changes That Can Be Made Independently

| Change | Condition for the Other Side to Keep Working |
|---|---|
| Website changes order display to cards | Still reads the fields and preserves data semantics |
| Mobile app adds locale-based currency formatting | Does not alter the amount or unit defined by the API |
| Server changes how orders are stored | Preserves the contract and committed business behavior |
| Server adds optional field `estimatedDeliveryDate` | Existing clients handle the new field or ignore unused fields |

Adding a field is usually less risky than removing or redefining an old field, though client parsing still needs to be checked. A client performing strict schema validation might reject even an added field.

### 8.2. Examples of Changes That Affect Clients

If the server changes from:

```json
{
  "totalAmount": 250000,
  "currency": "VND"
}
```

to:

```json
{
  "amount": "250.000 VND"
}
```

then clients using `totalAmount` for calculations or formatting will no longer work properly. Separating client and server does not eliminate the need to manage contract changes.

Similarly, changing the meaning of `PENDING` from "order created, awaiting processing" to "order not yet saved, awaiting confirmation" can cause bugs even if field names and JSON types stay the same.

## 9. Common Misconceptions to Avoid

### 9.1. "Every screen on the client needs a dedicated endpoint on the server"

An API may need to support practical client access patterns, but it does not have to mirror every screen's layout in its resource model. One screen may use multiple resources; one resource may serve multiple interfaces.

For example, a detail page and a confirmation dialog can share the `/orders/{orderId}` representation. If every screen forces the server to change how it stores data, the responsibility boundary is weakening.

In some systems, an intermediary server aggregating data tailored for a specific client type can be useful. It still needs to communicate over clear contracts with all involved parties.

### 9.2. "Using JSON means UI and data are already separated"

JSON is only a representation format. A JSON response can still expose a database model or require clients to understand fragile internal conventions.

Conversely, the client-server constraint does not forbid the server from returning HTML. What matters is how responsibilities and the communication interface are divided, not merely the wire format.

### 9.3. "The server cannot hold any state because of the client-server constraint"

Client-server and stateless are two distinct constraints. Order data is still stored by the server as usual. Evaluating conversational session state across requests falls under the stateless constraint.

One should not jump from "separate client and server" to "the server cannot store any data."

### 9.4. "Hiding a button in the UI counts as authorization"

Hiding a button improves user experience. Permission to perform an operation must still be checked by the server when receiving the request.

If a user changes the URI from `/orders/ord_8421` to someone else's order ID, the server must decide whether they have access. That decision must not rely on whether the UI previously rendered a link.

### 9.5. "If the client can compute the total, the server can trust that total"

The client can compute the total for instant feedback, but data sent from the client can be tampered with. In the contract under consideration, the server looks up prices and calculates the total itself. If another API lets clients propose a price, the server still needs to verify permissions and acceptance rules for that price.

## 10. Benefits and Costs of the Client-Server Boundary

### 10.1. Benefits

- **Multiple interfaces share business capabilities:** website, mobile app, and integrating systems can all work with order resources.
- **Clearer scope of change:** layout changes do not necessarily touch storage; storage changes do not necessarily touch layout.
- **Focused testing points:** the server can be tested over HTTP without running the entire UI.
- **Consistent enforcement of critical rules:** different clients all go through server-side checks.

### 10.2. Costs to Anticipate

- **Network latency and failures:** a request may be slow, fail, or lose its response even after the server processed it.
- **Compatibility management:** older mobile apps may keep calling the API after the server has been updated.
- **Stale displayed data:** data shown on screen may no longer be current when the user triggers an action.
- **Call-count design:** a UI making too many tiny requests may be slow; a single response containing everything may be too large.

Clients need to clearly represent loading, success, and failure states. For order creation, a lost response is not enough to conclude the order was not created. Duplicate prevention must work together with idempotency design; client-server separation does not provide that guarantee by itself.

Caching, idempotency, and pagination concerns build on top of the HTTP contract. Within the scope of this lesson, the core point is identifying which side decides authoritative data and which side presents results to the user.

## 11. Self-Check on Responsibility Separation

Apply the following questions to an API you are designing:

1. Does the client have to know the server's tables, columns, or storage technology?
2. Does switching the UI from web to mobile force rewriting ordering rules?
3. If the UI is bypassed and HTTP is called directly, does the server still validate input and access permissions?
4. Does the request contain any fields letting the client dictate server-controlled data, such as admin roles or final total amount?
5. Does the response leak internal data that the caller does not need or is not allowed to see?
6. Are units, data types, and status meanings documented clearly enough for another client to implement independently?
7. When changing how data is stored, can the server preserve the contract currently used by existing clients?

These questions help uncover unnecessary coupling and clarify parts of the contract that need refinement. They do not replace checking all REST constraints.

## 12. Practice Exercise

A book management system has a website and a mobile app. The initial design has both clients send requests like:

```http
POST /execute-sql HTTP/1.1
Content-Type: application/json

{
  "sql": "UPDATE books SET title = 'New Title' WHERE id = 42"
}
```

Do three things:

1. Identify the responsibilities the client is currently taking on.
2. Propose a resource-based contract for updating a book's title.
3. Divide data validation and authorization checks between the client and the server.

### Suggested Solution

The client currently knows the table name, column name, and how to update storage. The server is also accepting a data-access instruction far broader than the intent to "rename a book." Storage schema changes would directly break the client.

An alternative contract could be:

```http
PATCH /books/42 HTTP/1.1
Content-Type: application/merge-patch+json
Accept: application/json

{
  "title": "New Title"
}
```

This example chooses JSON Merge Patch and only permits updating documented fields. The client sends the intent to rename a resource. The server parses the payload, checks book-editing permissions, validates the title, maps it to the internal model, and saves the data according to application rules.

The client can immediately warn when the title input field is empty. The server must still validate again upon receiving the request. If returning the updated representation, the API can use `200 OK`; if succeeding without a response body, the API can choose `204 No Content`. The contract should specify exact behavior so clients handle it consistently.

When designed this way, the website and mobile app can use different input UIs while performing the same book-updating capability provided by the server.
