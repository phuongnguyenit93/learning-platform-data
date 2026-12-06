# From Business Requirements to a Resource Exchange

A requirement like "allow customers to order books" is not yet an API contract. It does not specify what data the customer sends, which resource the system creates, when it counts as a success, or what the client application should do upon receiving an error or losing connectivity.

In REST API design, we translate that requirement into a well-defined exchange: an actor sends an HTTP request to a resource's URI, the server verifies business conditions, and then returns an HTTP response describing the outcome. HTTP methods, status codes, headers, and representation data together form the contract; writing syntactically valid JSON alone is not enough.

This lesson belongs to the **Overview** chapter of the **INTEGRATION_API_REST** module and focuses on going from business language to a resource exchange contract. Examples can be implemented using Java/Spring or equivalent technology. Topics such as pagination, caching, idempotency, OpenAPI, authentication, authorization, and testing are placed in their proper spots in the flow; detailed implementation mechanisms can be studied separately afterward.

After this lesson, you should be able to:

- Separate user goals from endpoint naming and database structure.
- Identify the resource, identifier, representation, and state changes produced by a request.
- Write a successful request/response pair along with major failure branches.
- Explain what has completed when the server returns success and what the client application still cannot conclude.

## 1. Clarify requirements before choosing endpoints

Suppose a bookstore states the requirement:

> Logged-in customers can submit a book order using a saved shipping address. After submitting successfully, the customer sees the order ID, total amount, and status for future lookup.

We need to lock down additional rules for this example:

1. An order contains at least one book title; the quantity for each title is a positive integer. A product appears only once in the input list.
2. The shipping address must belong to the currently logged-in user and remain active.
3. Each product must exist and be currently available for sale at the time of checking.
4. Prices are retrieved by the server from the catalog. Prices are locked into each order line at creation time; the customer cannot submit a total amount for the server to trust.
5. The example uses VND only, with no shipping fees, additional taxes, or promotions. The total amount equals the sum of line totals.
6. A newly created order has status `PENDING_CONFIRMATION`, meaning the store has received the information and still must confirm it. Creating an order does not equate to payment completed, inventory reserved, or guaranteed delivery.
7. When the API reports successful creation, the entire order and its lines have been durably saved. The buyer is allowed to read back their own order.

These decisions clarify the scope of success. If the business later requires reserving inventory or collecting payment immediately upon ordering, the contract and consistency guarantees will need further review.

| Phrase in requirement | Question to resolve | Decision in the example |
|---|---|---|
| "Logged-in customers" | Who is acting? | Identify the buyer from authentication credentials |
| "Submit a book order" | Which resource is created? | An `Order` resource |
| "Saved shipping address" | Which addresses can the customer use? | Only addresses belonging to the buyer themselves |
| "Total amount" | Who determines prices? | Server calculates and stores prices at creation time |
| "Submitting successfully" | Accepted or finished creating? | Order created and saved, returning `201 Created` |
| "Future lookup" | Which identifier does the customer use? | URI of the newly created order |

Do not start by mapping every verb to an endpoint. If it is unclear what "submitting successfully" means, choosing between `/orders`, `/createOrder`, or `/submit` has not solved the hardest part yet.

## 2. Identify actor, resource, and representation

### 2.1. The acting subject differs from submitted data

The **actor** is the authenticated buyer. In the example, the application sends an access token via the `Authorization` header. The server verifies the token and resolves the buyer's identity using the chosen authentication mechanism.

The request does not need a `buyerId` field to decide whom the order belongs to. If the server trusted an arbitrary `buyerId` submitted by the customer, someone could attempt to create orders under another person's identity.

Authentication and authorization solve two separate questions:

- Authentication: are the credentials valid and whom do they represent?
- Authorization: is that person allowed to use this address or read this order?

A valid token does not automatically grant access to every resource.

### 2.2. The central resource is the order

We choose `Order` as the central resource because it has an identity, observable data, and a business lifecycle. A specific order remains the same order when its status or part of its representation changes through permitted operations.

| Element | Example | Role |
|---|---|---|
| Resource collection | `/orders` | Receives order creation requests |
| A specific resource | `/orders/ord_1001` | Identifies an order to read it back |
| Related resources | Product `p_101`, address `addr_27` | Data referenced during creation |
| Input representation | JSON containing products, quantities, address ID | Expresses the buyer's intent |
| Output representation | JSON containing order ID, locked prices, total amount, status | Describes the outcome established by the server |

An API resource does not have to correspond one-to-one with a database table. The order representation can be assembled from an orders table, an order-lines table, and related data. Conversely, having an `order_items` table in the database does not mean this problem requires exposing a public endpoint for individual order lines.

An address might also change later. During implementation, the system must preserve the shipping details locked for the order according to business rules; storing only a reference and always reading the latest address could alter the meaning of a previously placed order.

### 2.3. Choose URI and method by desired effect

| Intent | Method and URI | Effect |
|---|---|---|
| Create an order, letting the server issue the ID | `POST /orders` | Creates a new resource in the collection |
| Read an order with a known ID | `GET /orders/{orderId}` | Retrieves the representation of an authorized order |

`POST /orders` expresses the intent to create an order in this contract; the server assigns the identifier. Do not use `GET /orders/create?...` to create an order, because `GET` carries safe read semantics: the client is not requesting a business state mutation via that method.

`GET` may still cause the system to write logs or update operational metrics. What to avoid is turning a read into placing an order, collecting money, or altering business data that the client did not request per the method's semantics.

## 3. Write the input contract

An HTTP request must state the method, target, headers, and body if present. The illustrative example below uses HTTPS; the token string is a placeholder, not real credentials.

```http
POST /orders HTTP/1.1
Host: api.bookshop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "items": [
    { "productId": "p_101", "quantity": 2 },
    { "productId": "p_202", "quantity": 1 }
  ],
  "shippingAddressId": "addr_27"
}
```

In this request:

- `Content-Type` describes the format of the body being sent.
- `Accept` indicates the representation format the client wishes to receive.
- `Authorization` carries authentication credentials under the chosen mechanism.
- The body contains only the data needed to describe the order-creation intent.

The two headers `Content-Type` and `Accept` serve different directions of the exchange; do not treat them as one.

### 3.1. Specify each field clearly

| Field | Data type | Required | Constraints |
|---|---|---|---|
| `items` | Array of objects | Yes | At least one element |
| `items[].productId` | String | Yes | Non-empty, references a product available for sale |
| `items[].quantity` | Integer | Yes | Greater than or equal to 1 |
| `shippingAddressId` | String | Yes | Active address belonging to the buyer |

This contract rejects duplicate products in `items` rather than silently summing quantities. Fields outside the contract are also rejected with a validation error. This is a decision of the example API that must be reflected in documentation and tests; it is not identical default behavior across all frameworks.

The following fields are server-determined and must not be accepted as values for creating an order:

- `id`, `createdAt`: identifier and creation timestamp.
- `buyerId`: derived from the authenticated actor.
- `status`: initial status per business rules.
- `unitPrice`, `lineTotal`, `totalAmount`: server-computed results.

Separating the input DTO from the persistence model helps prevent accidentally allowing clients to assign internal fields directly. In Java/Spring, this is why you should accept a dedicated request DTO rather than binding the body straight into the order entity.

### 3.2. Distinguish structurally valid data from business-valid data

JSON with mismatched brackets is a syntax error. `quantity: 0` is syntactically valid JSON that violates the contract. A `productId` with a valid string type can still point to a discontinued product.

Making this distinction helps design accurate error messages and tests. A quantity validation annotation on a DTO does not replace checking address ownership or product availability in the business layer.

## 4. Define success with a concrete response

Suppose the current price of `p_101` is 120,000 VND, and `p_202` is 90,000 VND. The server calculates:

```text
Line 1: 2 × 120,000 = 240,000 VND
Line 2: 1 ×  90,000 =  90,000 VND
Total:                330,000 VND
```

After fully saving the order and its lines, the server returns:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /orders/ord_1001
Cache-Control: no-store

{
  "id": "ord_1001",
  "status": "PENDING_CONFIRMATION",
  "currency": "VND",
  "items": [
    {
      "productId": "p_101",
      "quantity": 2,
      "unitPrice": 120000,
      "lineTotal": 240000
    },
    {
      "productId": "p_202",
      "quantity": 1,
      "unitPrice": 90000,
      "lineTotal": 90000
    }
  ],
  "shippingAddressId": "addr_27",
  "totalAmount": 330000,
  "createdAt": "2026-11-17T02:30:00Z"
}
```

### 4.1. Status code, headers, and body complement one another

`201 Created` indicates that the request has been fulfilled and created a resource. The `Location` header indicates where the newly created resource is identified; the relative URI in the example is resolved against the request URI. The body provides a useful representation so the application can update the UI immediately.

Do not simply return `200 OK` with `{"success": true}` and force the client to guess the order ID or where to read it back. `200` can express many successful operations, but in this resource-creation contract, `201` conveys the outcome more specifically.

`Cache-Control: no-store` is the choice for order data in this example: caches obeying this directive must not store the response. This is not an authentication or encryption mechanism. HTTPS and permission checks still need to be enforced. When learning caching, clearly distinguish privacy choices for personal data from public resources like a book catalog.

### 4.2. Technical success must match business state

`201 Created` does not mean the order has been confirmed by the bookstore. The two outcome layers are:

- HTTP: the order resource has been created as requested.
- Business: that resource is currently in `PENDING_CONFIRMATION` state.

The UI should display "Order received, awaiting confirmation," avoiding interpreting it as "Paid" or "Stock reserved." If the buyer sees a "Order placed successfully" message, the accompanying details must still clarify this status.

If the business only accepts a job for later processing and has not finished creating the order, a `202 Accepted` contract with a tracking mechanism may be needed. Do not replace `201` with `202` solely because an email is sent asynchronously internally: in this example, the order was created synchronously, while emailing is a secondary task.

### 4.3. Money and time require conventions

Monetary amounts in the example are integers in Vietnamese dong, paired with `currency: "VND"`. Do not interpret `120000` as 120,000 minor units of another currency. With multiple currencies or more complex calculations, clearly specify scale and rounding rules; do not arbitrarily use binary floating-point types like `double` for money.

`createdAt` uses a timestamp format with timezone information; the `Z` suffix in the example denotes UTC. The server determines the creation time, while the application can convert it to the user's display timezone.

## 5. Trace an exchange from start to finish

```mermaid
sequenceDiagram
    actor Buyer as Buyer
    participant Client as Client App
    participant API as REST API
    participant Store as Data Store
    Buyer->>Client: Confirm book order
    Client->>API: POST /orders + token + JSON
    API->>API: Authenticate and validate input structure
    API->>Store: Read products and eligible address
    Store-->>API: Data for business validation
    API->>API: Check authorization, lock prices, compute total
    API->>Store: Save order and lines in transaction
    Store-->>API: Commit succeeded
    API-->>Client: 201 Created + Location + order representation
    Client-->>Buyer: Display order ID and pending confirmation status
```

The diagram depicts the happy path. An error during authentication, validation, or persistence must branch to an appropriate error response.

### 5.1. What responsibilities are needed inside the server?

| Step | Responsibility | Example output |
|---|---|---|
| Receive HTTP | Read URI, headers, body; detect format | Request DTO or syntax error |
| Authenticate | Verify credentials | Buyer identity |
| Input validation | Check types, required fields, quantities, unknown fields | Contract-compliant input data |
| Business & permission checks | Verify products, address, and usage rights | Data eligible for order creation |
| Business processing | Lock prices, calculate totals, set initial status | Order model to persist |
| Persistence | Save order and order lines consistently | Committed identifier and data |
| Return HTTP | Map outcome to status code, headers, and body | Contract-compliant response |

In a Spring application, these responsibilities are typically distributed across security filters, controllers, validators, services, repositories, and exception handlers. The table shows logical responsibilities; it does not require every application to split into the exact same number of classes or follow a single rigid internal order.

### 5.2. Transaction boundaries define what success means

You must not save the order header, return `201`, and only then discover the order lines failed to save. Assuming storage in the same database, the header and lines must be saved within the same appropriate transaction. If the transaction fails, there is no complete order to report as successfully created.

Data that can change concurrently also requires a consistency strategy during implementation. For example, if the store guarantees prices must be accurate at order-confirmation time, reading prices and saving much later may be insufficient; you must specify the lock-in point and corresponding concurrency controls.

This example does not commit to reserving inventory. Thus, checking "product is on sale" must not be interpreted as "sufficient quantity has been reserved for the buyer." Inventory reservation requires separate rules and stock-update mechanisms.

### 5.3. Stateless does not mean not saving orders

To process a request, the server gets required data from the message and from stored resource state. The order-creation request does not rely on a hidden server-side conversation such as "the product the customer mentioned in the previous request."

The server still saves orders, addresses, and products. REST's stateless constraint concerns conversational state with the client, not prohibiting business state in the database. Using tokens alone is also not enough to prove the entire system satisfies this constraint.

## 6. Read back the resource using the received URI

After receiving `Location: /orders/ord_1001`, the application can send:

```http
GET /orders/ord_1001 HTTP/1.1
Host: api.bookshop.example
Authorization: Bearer <access-token>
Accept: application/json
```

If the caller is the order owner and the order exists, the response is `200 OK`, `Content-Type: application/json`, `Cache-Control: no-store`, along with the order representation. Before any business changes occur, the representation holds the same values as the creation response above.

The server still checks permissions on the `GET` request. Having created an order in a previous request does not exempt subsequent requests from authentication or authorization.

A newly created order must be readable back as promised by the example. If the system uses read replicas or an eventually consistent read model, the read path and consistency contract must be designed to honor that promise, rather than letting the application encounter random `404` responses right after creation.

At an overview level, methods, URIs, and JSON help describe this exchange. An API using these elements does not automatically satisfy all REST constraints. When expanding, one must also consider constraints such as uniform interface, caching, layered systems, and how resources are linked.

## 7. Design failure branches before implementing

A useful contract must help clients handle failures as well. The table below is the convention chosen for the example API, not an assertion that every system must map every scenario identically.

| Scenario | HTTP status | Illustrative application error code | How the client reacts |
|---|---|---|---|
| Malformed JSON body | `400 Bad Request` | `MALFORMED_JSON` | Fix how the request is constructed |
| Unsupported body format | `415 Unsupported Media Type` | `UNSUPPORTED_MEDIA_TYPE` | Send the proper `Content-Type` and body |
| Missing or invalid token | `401 Unauthorized` | `AUTHENTICATION_REQUIRED` | Re-run the authentication flow |
| Authenticated but not allowed to perform operation | `403 Forbidden` | `ACCESS_DENIED` | Do not blindly repeat the same request |
| Reading nonexistent order or not allowed to know it exists | `404 Not Found` | `ORDER_NOT_FOUND` | Display order not found |
| Invalid quantity, unavailable product, or invalid address | `422 Unprocessable Content` | `VALIDATION_FAILED` | Correct data according to error details |
| Unexpected error while processing or saving | `500 Internal Server Error` | `INTERNAL_ERROR` | Report failure, keep info for lookup |

In this contract, reading someone else's order also returns `404` to avoid disclosing its existence. For a `shippingAddressId` that does not exist or does not belong to the buyer, the validation error uses the same message "Invalid shipping address"; it does not leak information about the actual owner.

A `401` response must include an appropriate `WWW-Authenticate` header for the authentication scheme, such as a `Bearer` challenge in the example. `403` is used when authenticated but lacking permission; prompting the user to log in again will not resolve that case on its own.

A validation response might look like:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json
Cache-Control: no-store

{
  "code": "VALIDATION_FAILED",
  "message": "Order creation data is invalid.",
  "errors": [
    {
      "field": "items[0].quantity",
      "code": "MIN_VALUE",
      "message": "Quantity must be greater than or equal to 1."
    }
  ],
  "requestId": "req_7b32"
}
```

`code` lets applications handle errors reliably without parsing prose in `message`. `field` points to the location needing correction; `requestId` helps correlate logs. The HTTP status remains an actual error code, not returning `200 OK` for all errors and telling the client to inspect only the body.

This is a custom error structure of the example API. If adopting Problem Details for another system, follow the structure and media type of that standard; do not merely change `Content-Type` while keeping an arbitrary body.

Stack traces, SQL queries, access tokens, and sensitive data must not appear in error responses. Internal logs should also avoid recording tokens or full shipping details unnecessarily.

## 8. Lost response: why order creation needs idempotency considered

There is a scenario different from validation errors:

1. The application sends `POST /orders`.
2. The server creates and commits `ord_1001`.
3. The connection drops before the application receives the response.
4. The application does not know whether the order was created.

A timeout only indicates the client did not receive a result within the wait window. It does not prove order creation failed. Resending the same body with a regular `POST` can create a second order; `POST` carries no idempotency guarantee under general HTTP semantics.

The basic contract in this lesson does not yet provide duplicate-creation protection. Therefore, the application should not automatically retry order creation indefinitely when a response is lost. An extended design can use an idempotency key, but must specify at least:

- Which actor and operation the key is scoped to, and how long it remains valid.
- How the recorded result will be replayed for the same key and same payload.
- How the same key with a different payload is rejected.
- How two concurrent requests sharing the same key are handled.
- Whether storing the key and result is consistent with creating the order.

Adding a header named `Idempotency-Key` without a corresponding handling mechanism does not make an operation safe to retry. A `GET` reading an order once the URI is known has different characteristics: repeating the read does not request creating another order.

## 9. Turn the contract into acceptance criteria and tests

The contract must be clear enough for client and server implementation teams to work independently. Each business rule should lead to an observable outcome via the API.

| Test case | Expected observable outcome |
|---|---|
| Create valid order with sample data | `201`, has `Location`, total 330,000 VND, status pending confirmation |
| Read URI in `Location` by order owner | `200`, matching ID, quantities, and locked prices |
| Read same order by another user | `404`, no order details leaked |
| Send `quantity: 0` | `422`, identifies invalid field, no order created |
| Send `quantity: 1.5` | `422` per data-type contract, not silently rounded |
| Send same product twice | `422` per chosen rule |
| Send extra `totalAmount` or `buyerId` | `422` per policy rejecting out-of-contract fields |
| Missing or invalid credentials | `401` and appropriate challenge |
| Use another user's address | `422`, no order created and owner not disclosed |
| Saving an order line fails in transaction | No `201` returned, no partial order left behind |
| Change catalog price after creating order | Existing order still reflects locked price |

Testing "no order created" or "no partial order" requires inspecting persistence state or using appropriate test observability. Looking only at the error response does not prove the server did not write unintended data.

When implementing with Spring, configure error mapping to match this contract. For example, default deserialization or validation errors might return `400`; if the contract selects `422` for syntactically valid JSON with wrong field types, map and test it explicitly so documentation and actual behavior do not diverge.

When documenting in OpenAPI, describe at least the two operations `POST /orders` and `GET /orders/{orderId}`, security schemes, input/output schemas, read-only fields, the `Location` header, and error responses. Rules like "address must belong to buyer" and "prices are locked at creation" still need business-language descriptions and examples; data-type schemas do not fully express them on their own.

Pagination only appears when adding a requirement to list orders, such as `GET /orders`. Do not add page parameters to single-order create or read operations just to make every endpoint look alike.

## 10. Practice with a new requirement

Apply the same reasoning to the requirement:

> A logged-in student wants to enroll in a class with available seats and view their enrollment details again.

Before writing code, draft a short contract answering these questions:

1. Is the created resource the class, the student, or the enrollment? How is it identified?
2. Where does the student's identity come from? Which fields does the request require, and which fields must not be client-assigned?
3. Does "enrolled successfully" mean a seat is reserved, pending approval, or payment is completed?
4. Which HTTP status code, representation, and URI for reading back does the server return?
5. If the class runs out of seats right during processing, how do you prevent creating an invalid enrollment?
6. If the response is lost, will retrying create a duplicate enrollment?

An initial design direction is an `Enrollment` resource, created via `POST /enrollments` with `classId`, deriving the student from authentication credentials, and returning `201` with `Location: /enrollments/{id}` once created. However, rules for seat reservation, duplicate enrollments, and payment must be finalized before the contract can be completed. Naming the resource is just one step in that chain of decisions.

When reviewing your design, trace a concrete journey: what the user wants to achieve, how the request expresses intent, what state changes, which response proves the result, and what the user can do next with the received resource.
