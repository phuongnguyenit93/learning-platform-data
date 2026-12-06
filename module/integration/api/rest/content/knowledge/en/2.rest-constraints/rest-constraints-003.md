# Distinguishing Application State from Resource State

## 1. Lesson Objectives

In the **REST Constraints** chapter of the **INTEGRATION_API_REST** module, distinguishing application state from resource state clarifies a commonly confusing statement: a REST API can require stateless communication while the server still stores orders, accounts, and payment results.

After this lesson, you will be able to:

- Distinguish a client's current position in an interaction flow from the business condition of a resource.
- Explain why storing resource data on the server does not conflict with the stateless constraint.
- Spot a request that depends on hidden conversational context from earlier requests.
- Design URIs, requests, and responses so the client supplies sufficient context while the server controls data and business state transitions.
- Apply this distinction in a Java/Spring application or equivalent technology.

## 2. A Scenario with Multiple Kinds of State

A user opens a shopping app and performs these steps:

1. View the order list.
2. Select order `ord_8421`.
3. Open the payment dialog.
4. Choose a payment method.
5. Submit a request to create a payment.
6. Track processing results.

Meanwhile, the server manages an order with data:

```json
{
  "id": "ord_8421",
  "status": "AWAITING_PAYMENT",
  "totalAmount": 250000,
  "currency": "VND"
}
```

Two groups of information exist at the same time:

| Information | Meaning in This Scenario |
|---|---|
| Client is displaying the detail screen | Current position in the interaction |
| User just opened the payment dialog | Interaction step of the client |
| Client is waiting for an HTTP response | Request execution status at the client |
| Order is awaiting payment | Business condition of the order resource |
| A payment is being processed | Business condition of the payment resource |

Closing the dialog does not make the order paid. If the order is paid from another device, the current screen does not automatically become the latest data either.

The two groups of state are related, but they are not the same thing.

## 3. What Is Application State?

### 3.1. The Client's Position and Context in the Interaction

In the context of REST architecture, **application state** describes where the client is in using the application: which resource it is interacting with, which representations it has received, and which next actions it can choose.

Part of that state may be reflected in URLs, data in client memory, or representations and controls the client is currently using.

Illustrative client-side example:

```json
{
  "currentView": "ORDER_DETAIL",
  "selectedOrderId": "ord_8421",
  "paymentDialogOpen": true,
  "selectedPaymentMethodId": "pm_17",
  "requestInProgress": false
}
```

This is a UI state model for illustration, not a mandatory JSON structure in REST. It helps show that the user can switch screens or open and close dialogs without altering the order's official data.

This concept is also broader than display variables in a UI. A background Java program still has interaction progress: fetching a job list, picking a resource, receiving a response, and deciding what request to send next.

### 3.2. The Client Manages Its Own Interaction Progress

In stateless REST communication, the client holds and passes the context needed for subsequent requests. The server does not need to remember which screen that same client just opened to understand a new request.

For example, after the user selects an order, the client can send:

```http
GET /orders/ord_8421 HTTP/1.1
Host: api.example.test
Accept: application/json
```

The request already specifies the resource to read. The server does not need to look up a session variable named `lastSelectedOrderId` to tell which order is being asked about.

The HTTP examples in this lesson omit authentication credentials to focus on resource context. In real implementations, each request must carry credentials per the chosen mechanism and undergo proper access checks.

## 4. What Is Resource State?

### 4.1. Current Condition of the Managed Entity

**Resource state** is information describing the current condition of a resource exposed by the API. For an order resource, this can include line items, total amount, shipping address, and payment status.

Resource state is not just a field named `status`:

```json
{
  "id": "ord_8421",
  "status": "AWAITING_PAYMENT",
  "items": [
    {
      "productId": "P-100",
      "quantity": 2
    }
  ],
  "totalAmount": 250000,
  "currency": "VND"
}
```

In this representation, item quantity and total amount are also information about the order's state. An API without a `status` field still has resources and resource state.

The server manages authoritative state in this example. The client may hold a copy for display, but that copy can lag behind current server data.

### 4.2. A Representation Is Not the Entire Resource

A JSON response is a **representation** of the resource at request-processing time. The server may expose only part of the data, aggregate from multiple sources, or provide different representations based on caller permissions.

For instance, a customer may see delivery status; staff may see additional authorized business data. Neither party needs to receive the entire database record.

A resource also does not have to correspond to a single table, a data row, or a Java object. A report computed on demand can still be a resource. Whether data is long-lived or short-lived, in memory or in a database, is insufficient to classify it as application state or resource state.

## 5. Direct Comparison

| Criterion | Application State | Resource State |
|---|---|---|
| Typical question | Which step is the client on and how will it interact next? | What is the condition of the managed entity? |
| Example in this lesson | Which order is open, which dialog is open | Order awaiting payment, what the total amount is |
| Role in REST communication | Client manages interaction context and sends needed info | Server manages authoritative data and enforces change rules |
| Difference across two devices | Each device can be on a different screen | Reading the same resource, though copies may come from different points in time |
| When closing a screen | May be cleared or restored by the client | Does not automatically change just because a screen closed |
| When someone else updates data | Client needs to handle that displayed data is stale | Authoritative state changes according to valid operations |

Data sitting on the client is not necessarily only application state. For instance, order JSON in client memory is a copy of a resource representation; "currently viewing detail page" is interaction context.

Similarly, data stored on the server must be evaluated by how it is used. Looking only at storage location cannot determine whether a design complies with statelessness.

## 6. Stateless Does Not Mean the Server Stores No Data

### 6.1. What Requests Must Carry Themselves

In stateless communication, each request from a client must contain the information needed for the server to understand it, instead of relying on conversational context from earlier requests kept privately on the server.

That information can reside in:

- HTTP method and URI identifying the operation and resource.
- Necessary headers, such as content type or authentication credentials.
- Query parameters defined by the contract.
- Request body describing data the client proposes to process.

This does not require resending the entire order, full account data, or transaction history on every request. The server still reads existing resources, checks permissions, and applies system business rules.

### 6.2. Dependence on Another Resource vs. Dependence on a Hidden Conversation

Compare two ways of interpreting a payment-creation request:

```text
Approach A:
  "Pay for the order this client selected in the previous request."
  Server needs to remember the interaction session's selectedOrderId.

Approach B:
  "Create a payment for order ord_8421."
  Request identifies the order to process.
  Server reads the current state of order ord_8421.
```

Approach A depends on hidden conversational context. Approach B depends on a resource explicitly identified in the request.

An order may have to be created before payment. That business dependency does not make the payment request stateful in the conversational-session sense. The server needs an existing, valid order, not a memory of which screens the client visited.

### 6.3. Types of Data the Server Can Still Manage

Storing orders, accounts, configurations, access policies, logs, or cached data does not automatically violate statelessness. One must examine whether the server has to retain client-specific conversational context to understand the next request.

Likewise, using tokens does not automatically make an entire API stateless. If a request carries a token yet the server still looks up "the order selected in the session" to know what entity to act upon, conversational coupling remains.

Evaluating login and session mechanisms requires inspecting the concrete design. In this lesson, the dividing line is context needed to understand a request versus the state of the resource the request acts upon.

## 7. Fixing a Session-Dependent Flow

### 7.1. Initial Design

Suppose a system implements two requests:

```http
POST /checkout/select-order HTTP/1.1
Content-Type: application/json

{
  "orderId": "ord_8421"
}
```

The server writes into the session:

```text
session.selectedOrderId = "ord_8421"
session.currentStep = "PAYMENT"
```

Then the client sends:

```http
POST /checkout/pay HTTP/1.1
Content-Type: application/json

{
  "paymentMethodId": "pm_17"
}
```

The second request does not identify which order to pay. The server must look up `selectedOrderId` and possibly `currentStep` from the session to interpret it.

Several consequences may arise:

- Two tabs selecting two different orders share a session, overwriting the selected-order variable.
- Another client cannot send the payment request directly without first running the select-order step to establish context.
- Distributing requests across multiple servers must account for where the conversational session lives.
- Testing one request requires setting up interaction history even though the order resource already exists.

Sharing sessions across servers can help operate this design, but does not remove the dependency on conversational context. A system may still deliberately choose a session-based design; when doing so, its characteristics should be stated accurately.

### 7.2. Designing Requests That Explicitly Identify the Resource

For the problem above, the client can keep the selected order in its own interaction state and send:

```http
POST /orders/ord_8421/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{
  "paymentMethodId": "pm_17"
}
```

The example contract specifies:

- `ord_8421` in the URI identifies the order for which to create a payment.
- `paymentMethodId` proposes a payment method the caller is permitted to use.
- The server verifies identity and permissions on both the order and the payment method.
- The server reads the amount from authoritative data, verifies the order is still eligible for payment, and creates a payment resource per business rules.

The client does not send a `currentStep` field to prove it passed through the payment screen. Visiting a screen is not an authorization condition either.

### 7.3. Distinguishing Payment Creation from Payment Completion

The server can return:

```http
HTTP/1.1 201 Created
Location: /payments/pay_512
Content-Type: application/json

{
  "id": "pay_512",
  "orderId": "ord_8421",
  "status": "PENDING",
  "amount": 250000,
  "currency": "VND"
}
```

`201 Created` indicates the payment resource was created successfully. By itself it does not claim the money has finished settling. At this point, the payment is still `PENDING` and the order may remain `AWAITING_PAYMENT`.

Only when the server receives a valid payment outcome through the system's mechanism does it transition the related resources to their corresponding states. The client must not decide the order is paid just because a dialog closed or a success animation played.

## 8. Application State and Resource State Coordinate Through Representations

### 8.1. The Server Can Indicate Next Actions

The client needs to know what it can do after receiving a representation. In REST, links and controls inside representations can guide those transitions.

For example, an API using a custom-defined representation structure:

```json
{
  "id": "ord_8421",
  "status": "AWAITING_PAYMENT",
  "totalAmount": 250000,
  "currency": "VND",
  "actions": [
    {
      "rel": "self",
      "href": "/orders/ord_8421",
      "method": "GET"
    },
    {
      "rel": "create-payment",
      "href": "/orders/ord_8421/payments",
      "method": "POST"
    }
  ]
}
```

The name `actions`, each element's structure, and the meaning of `create-payment` are conventions of this example representation, not universal mandatory JSON fields for REST. Clients must understand representation semantics and required payloads per contract.

The server can use current resource state and permissions to offer appropriate controls. The client uses that information to decide its next interaction step, such as showing the payment option.

This does not require the server to store whether the client's dialog is open or closed. The server advertises interaction capabilities; the client drives the flow of using those capabilities.

### 8.2. Advertised Actions Do Not Replace Checks at Execution Time

A representation can become stale immediately after being returned. Another user may cancel the order, or another payment attempt may have finished.

Therefore, even if the client just saw the `create-payment` action, the server must still re-check upon receiving `POST`. If the current state forbids the operation, the API can return `409 Conflict` per contract and guide the client to reload data.

Checking and updating must also be properly protected against concurrent requests. Reading valid state and then updating without considering concurrent changes can still cause business errors.

## 9. A Complete Flow Viewed Through Both Types of State

```mermaid
sequenceDiagram
    participant C as Client
    participant S as REST API
    participant D as Data Store
    C->>S: GET /orders/ord_8421
    S->>D: Read order and check permissions
    D-->>S: Order is AWAITING_PAYMENT
    S-->>C: 200 + order representation and matching actions
    Note over C: Open dialog, choose payment method
    C->>S: POST /orders/ord_8421/payments
    S->>D: Check conditions and create payment
    S-->>C: 201 + PENDING payment
    Note over C: Display processing state
    Note over S,D: On valid outcome, update resources
    C->>S: GET /orders/ord_8421
    S->>D: Read current state
    D-->>S: Order is PAID
    S-->>C: 200 + current order representation
```

In this flow:

- Opening the dialog, choosing a payment method, and switching to a processing screen belong to the client's interaction progress.
- Whether the order is awaiting payment or paid is resource state.
- Each request explicitly specifies the resource to process; the server does not need to remember the client's prior screen.
- The client updates what it displays based on responses, instead of turning UI state into evidence of business outcomes.

Sending requests in a sequence does not break stateless communication. The deciding factor is whether the server must remember an earlier conversation to understand the current request.

## 10. Organizing Data in a Java/Spring Application

### 10.1. Separate the UI Model from the API Contract

Do not copy screen state verbatim into an API request:

```json
{
  "currentView": "PAYMENT_DIALOG",
  "wizardStep": 3,
  "confirmButtonEnabled": true,
  "selectedOrderId": "ord_8421",
  "paymentMethodId": "pm_17"
}
```

Most fields here only describe how the client is presenting the interaction. The server should not rely on `confirmButtonEnabled` or `wizardStep` as grounds to allow payment.

With the URI already identifying the order, the body may only need:

```json
{
  "paymentMethodId": "pm_17"
}
```

The request still requires appropriate headers and credentials. Simplifying the body does not mean omitting conditions needed to understand or authorize the operation.

### 10.2. Illustrative Java DTOs

```java
import java.math.BigDecimal;

record CreatePaymentRequest(String paymentMethodId) {}

record PaymentResponse(
        String id,
        String orderId,
        String status,
        BigDecimal amount,
        String currency
) {}
```

This example only describes exchanged data. The `record` types do not provide input validation, authorization, HTTP handling, or persistence by themselves.

In a Java/Spring implementation, responsibilities can be divided as follows:

| Component | Responsibility in the Payment Creation Scenario |
|---|---|
| HTTP controller or adapter | Extract order ID from URI, read body and auth context, map HTTP response |
| Application service | Coordinate payment creation with caller, order ID, and proposed payment method |
| Domain or business logic | Check order status, business permissions, and payment preconditions |
| Persistence layer | Read/write resources and support appropriate consistency mechanisms |
| Client | Hold current screen, in-progress inputs, and pending-response status |

The application does not need to store `selectedOrderId` in a conversational session for the service to know which order is being processed. The order ID is already an explicit input to the operation.

### 10.3. Client-Sent Data Does Not Automatically Become Authoritative

If a client adds `"status": "PAID"`, the server must not treat it as proof of successful payment. The API needs to define accepted fields clearly and specify how out-of-contract fields are handled.

This rule also applies to total amount, customer ID, or access permissions. The client can propose an operation; the server decides whether changing the resource is valid.

## 11. Easily Misclassified Cases

### 11.1. Shopping Cart Stored on the Server

A shopping cart with its own ID, line items, and permission-scoped read/update capabilities can be modeled as a resource:

```http
GET /carts/cart_901 HTTP/1.1
Accept: application/json
```

The client sends the cart ID explicitly. The server reads the cart state and verifies the caller has permission to use that cart.

Conversely, if the server must remember "which cart this client selected in the previous step" to interpret a request without a target identifier, the design still has hidden conversational context.

Calling an object a "resource" or giving it a URI is not enough to solve the issue. Examine whether requests fully specify intent and target or still work only thanks to interaction history retained by the server.

### 11.2. Multi-Step Business Workflows

A loan application with states `DRAFT`, `SUBMITTED`, and `APPROVED` is an example of a resource with a business lifecycle. Those states have meaning regardless of which screen the user currently has open.

Meanwhile, "currently on the second tab of the form" usually belongs to the client's interaction progress.

If the product requires saving entry progress across multiple devices, a draft resource with a clear contract can be designed. In that case, define what data is stored and how permissions are enforced. Neither assume every wizard step is business state, nor assume every multi-step workflow violates statelessness.

### 11.3. List Filters and Saved Searches

A filter currently selected on screen may belong to interaction context. The client can express it in the request:

```http
GET /orders?status=AWAITING_PAYMENT HTTP/1.1
Accept: application/json
```

If the user wants to save a search for reuse or sharing, the system can provide a saved-search resource. The same underlying data can be turned into a business capability with its own contract.

The distinction lies in meaning and usage, not merely variable names or storage location.

### 11.4. HTTP Status Codes and Business State

The following three pieces of information belong to three different layers of meaning:

| Information | Meaning |
|---|---|
| `200 OK` | HTTP request was processed successfully per the method's semantics |
| `order.status = "AWAITING_PAYMENT"` | Order is awaiting payment |
| `paymentDialogOpen = true` | Client currently has the payment dialog open |

A `GET` returning `200 OK` can carry the representation of a cancelled order. A `POST` returning `201 Created` can create a payment that is still pending. HTTP codes should not replace the entire business state model.

### 11.5. Client Loses Response After Sending Request

If a payment creation request times out, the client knows it has not received a result; it cannot yet conclude the server failed to create the payment.

"Pending," "timed out," or "show retry button" are processing states on the client. Whether the payment exists and how far it progressed are questions about resource state on the server.

Result lookup and duplicate-request handling must be designed and agreed separately, such as coordinating with an idempotency mechanism. Separating the two types of state prevents treating client network status as an official business outcome.

## 12. Self-Check and Application

### 12.1. Design Check Questions

1. Does the current request explicitly identify the resource to read or modify?
2. Does the server have to remember what the client selected in a previous request to understand this request?
3. Does stored data carry independent business meaning, or does it merely help the server remember the client's conversational position?
4. Is the client using screen state as evidence of authorization or business outcomes?
5. Does the server re-verify resource state and permissions when executing the operation?
6. When two devices interact with the same resource, does the system distinguish displayed copies from authoritative data?
7. If a response is lost, does the client have a way to distinguish an unknown outcome from a definite failure?

### 12.2. Classification Exercise

For the ordering application above, classify each item and explain why:

| Information | Appropriate Classification in Described Scenario |
|---|---|
| User is viewing the order detail page | Client-side application state |
| Client holds previously received order JSON | Copy of a resource state representation |
| Order `ord_8421` has status `PAID` on server | Resource state |
| Payment dialog is showing a loading spinner | Client-side interaction and processing state |
| Server keeps `session.selectedOrderId` to interpret `/checkout/pay` | Conversational context kept on the server |
| Server stores payment `pay_512` with status `PENDING` | Payment resource state |
| A request receives `409 Conflict` | HTTP outcome of the request, not one of the two states being distinguished |

### 12.3. Contract Revision Exercise

An application-review API currently works like this:

```text
POST /review/select
  body: { "applicationId": "app_17" }
  server stores session.selectedApplicationId

POST /review/approve
  body: { "comment": "Eligible" }
  server approves the application held in the session
```

Propose a request that does not need `session.selectedApplicationId` and identify which data the server must verify.

One approach is to model the review decision as a resource belonging to the application:

```http
POST /applications/app_17/review-decisions HTTP/1.1
Content-Type: application/json
Accept: application/json

{
  "decision": "APPROVE",
  "comment": "Eligible"
}
```

In this approach, the URI identifies the application, the body describes the proposed decision, and authentication credentials identify the caller per the chosen mechanism. The server checks approval permissions, current application status, and business conditions before accepting the decision.

"Currently viewing the review screen" remains managed by the client. The review decision and application status are business data controlled by the server. Every request operates on an explicitly specified resource instead of relying on an application implicitly selected in an earlier conversational session.
