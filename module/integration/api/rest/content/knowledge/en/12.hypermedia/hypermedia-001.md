# HATEOAS and the Role of Links in API Workflows

Imagine a client application that has just created an order successfully. The order is in the **AWAITING_PAYMENT** state, so the user can pay or cancel. After payment, the pay action is no longer appropriate; instead, the user can view the shipment, invoice, or request support. If the client constructs all URLs itself from a fixed list of endpoints and guesses actions based on status strings, every workflow change on the server can force multiple web/mobile versions to be updated.

**HATEOAS** (*Hypermedia as the Engine of Application State*) proposes a different approach: **the current response carries links and/or hypermedia controls that help the client find the next step**. The client knows where it is, where it can go, and how to perform the appropriate action based on machine-readable information in the representation. The server retains authority over business state transitions, while the client adheres to the contract for **link relations, media types, methods, and input data**.

This lesson belongs to the **Hypermedia** chapter of the **INTEGRATION_API_REST** module. The focus is on designing REST APIs around resources, URIs, HTTP methods and statuses, with Java/Spring examples, data contracts, pagination, caching, authorization, OpenAPI, and API flow testing. We will distinguish between **having URLs in JSON** and **truly using hypermedia to drive state transitions**, then design and verify an ordering flow.

## 1. Learning Objectives

After this lesson, you can:

1. Explain **hypermedia**, **HATEOAS**, **application state**, **resource state**, **link relations**, and **affordances** with REST examples.
2. Distinguish between links used solely for reference and links/actions that help clients transition between application states.
3. Read and design representations with **self**, **collection**, **next**, **prev**, and custom business relations.
4. Distinguish **link discoverability** from **discovery of methods, content types, and payload templates**.
5. Generate hypermedia responses in Spring with **Spring HATEOAS**, maintaining proper HTTP status, ETag, and access control.
6. Design clients that follow relations rather than building URIs themselves; test state variants, security, caching, and compatibility.

## 2. What Is HATEOAS in the REST Model?

In the REST architecture, **hypermedia** is a constraint: client interactions can be driven by **resource representations carrying state-transition controls**, together with the shared rules of media types and HTTP. Put simply, when a client receives a resource, that representation can provide the **next choices** for the user/application to take.

A web browser is a familiar example: a user opens the home page, follows a link to a category, proceeds to product details, and submits a form. They do not need to know every internal path of the website before starting. Hypermedia APIs apply the same principle to software clients.

### 2.1. Four Concepts Often Confused

| Concept | Meaning | Order Example |
|---|---|---|
| **Resource** | An identifiable concept accessed over HTTP | Order o-918 |
| **Resource state** | The state represented at a given point in time | status = AWAITING_PAYMENT |
| **Application state** | The current position/step in the client's interaction with the application | The client is viewing the order and wants to pay |
| **Hypermedia control** | Machine-readable information helping the client determine the next choice | Relation pointing to the payment intent creation endpoint |

**Resource state** is not synonymous with **application state**. A resource may transition from awaiting payment to paid; the client may also be on the cart screen, order details screen, or shipment tracking screen. HATEOAS focuses on how the client **navigates the interaction flow**, not merely how state is stored in a database.

### 2.2. Having a URL Does Not Make It HATEOAS

A simple payload:

~~~json
{
  "id": "o-918",
  "status": "AWAITING_PAYMENT",
  "paymentUrl": "/v1/orders/o-918/payment-intents"
}
~~~

The payload contains a URL, yet the client still has to guess **what paymentUrl means**, whether to use GET or POST, whether it can be called once paid, and where the input data schema is. Field documentation can clarify these things; however, an arbitrary URL property does not yet form a **hypermedia contract with agreed relations and navigation semantics**.

A representation with more explicit relations:

~~~json
{
  "id": "o-918",
  "status": "AWAITING_PAYMENT",
  "_links": {
    "self": {
      "href": "/v1/orders/o-918"
    },
    "collection": {
      "href": "/v1/orders"
    },
    "https://api.example.test/rels/create-payment": {
      "href": "/v1/orders/o-918/payment-intents"
    }
  }
}
~~~

This is a **HAL**-style representation. Relation names are placed inside **_links**; relations such as **self** and **collection** have recognized meanings in the linking ecosystem, while the URI **https://api.example.test/rels/create-payment** identifies an **API-defined business relation**. In the example, documentation for that relation specifies that the client uses **POST** to create a payment intent; a HAL link **by itself only provides the relation and href**, not the full method/payload description.

**Core takeaway:** HATEOAS does not require the server to discard all API documentation or the client to know zero rules. It requires the client to rely on **controls provided in the current state** instead of hardcoding all paths and state transitions into guessed URIs.

## 3. Components of a Hypermedia Control

### 3.1. Target URI: Where to Go?

The **target URI** identifies the destination of a link. The client should treat this value as **opaque**: use the URI published by the server, without splitting strings to infer structure or manually replacing path segments.

~~~json
{
  "_links": {
    "self": {"href": "/v1/orders/o-918"},
    "next": {"href": "/v1/orders?cursor=eyJvZmZzZXQiOjIwfQ"}
  }
}
~~~

The server can change the path from **/v1/orders/o-918** to **/v2/purchases/918**, change hosts, or change pagination style while clients following links depend far less on path conventions. This **does not waive the responsibility to maintain compatibility across the entire contract**: methods, representations, permissions, and relation semantics still must be managed.

### 3.2. Link Relation: Why Follow the Link?

A **link relation (rel)** describes the relationship between the current context and the target resource. Clients should look up links by relation, not by array index or a fixed string at the end of the URI.

| Relation | Common Meaning | Usage |
|---|---|---|
| **self** | Identifies the current resource representation/context | Refresh or re-reference the resource |
| **collection** | The collection to which the resource belongs | Return to the list |
| **item** | A member belonging to a collection | Navigate from list to detail |
| **next** | The next page or part of a series | Pagination |
| **prev** | The previous page/part | Backward pagination |
| **describedby** | Resource describing related semantics/specifications | Locate supplementary documentation |
| **Business relation** | Specific action/state transition | Pay, request cancellation, download invoice |

Some common relations are registered in the **IANA Link Relations registry** and standardized via **RFC 8288 (Web Linking)**. Custom relations should have **stable identifiers and documentation**. In HAL, **extension relation URIs** or **CURIEs** can be used for concise naming, rather than treating arbitrary strings as standard relations.

Examples of two custom relations:

~~~text
https://api.example.test/rels/create-payment
https://api.example.test/rels/request-cancellation
~~~

The contract should state clearly: under what circumstances the relation appears, what the target resource is, which method is used, media type, input schema, preconditions, idempotency, and valid responses.

### 3.3. Affordance: What Can Be Done and How?

An **affordance** describes an interaction capability, potentially including method, input fields, content type, or constraints. In an HTML document, a **form** has an action, method, and fields. In an API, the degree of affordance depends on the chosen **media type** and extensions.

**HAL** primarily expresses links and resource embedding; it **does not fully standardize** a way to express form actions/payloads for every write operation. **Siren** has the concept of actions specifying method, href, type, and fields; **JSON:API** standardizes links/relationships but does not by itself solve every business form/action. Other formats also vary in expressive power.

Therefore, these two statements are **different**:

- "The response has a link relation pointing to where a payment intent can be created."
- "The response fully describes POST, Content-Type, valid fields, and execution preconditions so the client can submit the action on its own."

For HAL, the second statement usually requires **OpenAPI/relation documentation** or an additional affordance mechanism. Clients must not be programmed to automatically GET every link they see, especially relations involving deletion, payment, or external side effects.

### 3.4. Entry Point and Discoverability

The client needs a published **starting point** (entry point) along with knowledge of supported media types, authentication, and known relations. Example:

~~~http
GET /v1 HTTP/1.1
Host: api.example.test
Accept: application/hal+json
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Cache-Control: private, no-store

{
  "_links": {
    "self": {"href": "/v1"},
    "https://api.example.test/rels/orders": {"href": "/v1/orders"},
    "https://api.example.test/rels/catalog": {"href": "/v1/products"}
  }
}
~~~

The client starts at **/v1**, finds the needed relation, and **follows the returned href**. In a real system, the entry point, authorization policy, and key relations still need documentation so clients know where to begin and what each option means.

## 4. API Usage Flow: From Order to Next Step

Consider the business workflow:

1. The user places an order.
2. The order is accepted and awaiting payment.
3. After payment, the order can move to fulfillment/shipping.
4. When eligible, the user can request cancellation or download an invoice.
5. Once completed, invalid actions are no longer advertised as affordances in the current state.

### 4.1. Illustrative State Diagram

~~~mermaid
stateDiagram-v2
    [*] --> AWAITING_PAYMENT: POST /orders
    AWAITING_PAYMENT --> PAYMENT_PROCESSING: Create payment intent
    AWAITING_PAYMENT --> CANCELLED: Cancellation request approved
    PAYMENT_PROCESSING --> PAID: PSP confirms payment
    PAYMENT_PROCESSING --> PAYMENT_FAILED: PSP confirms failure
    PAYMENT_FAILED --> AWAITING_PAYMENT: Valid new payment attempt created
    PAID --> FULFILLING: Begin fulfillment
    PAID --> CANCELLED: Cancel/refund per policy
    FULFILLING --> COMPLETED: Delivered/received
    COMPLETED --> [*]
    CANCELLED --> [*]
~~~

This diagram illustrates **one** workflow and does not show every detail such as inventory reservation, capture/refund, and distributed state. A "request cancellation" operation may create a **cancellation request** resource before the order actually becomes **CANCELLED**; submitting the request must not be equated with completing the cancellation.

### 4.2. After Creating the Order

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/hal+json
Idempotency-Key: checkout-71

{
  "cartId": "cart-71",
  "deliveryMethod": "pickup"
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/o-918
Content-Type: application/hal+json
ETag: "order-v1"
Cache-Control: private, no-store

{
  "id": "o-918",
  "status": "AWAITING_PAYMENT",
  "total": {"amount": 359000, "currency": "VND"},
  "_links": {
    "self": {"href": "/v1/orders/o-918"},
    "collection": {"href": "/v1/orders"},
    "https://api.example.test/rels/create-payment": {
      "href": "/v1/orders/o-918/payment-intents"
    },
    "https://api.example.test/rels/request-cancellation": {
      "href": "/v1/orders/o-918/cancellation-requests"
    }
  }
}
~~~

**Location** identifies the URI of the newly created order, while **self** clarifies that identity inside the representation. The other relations tell the client **which continuations are appropriate at the time the response is returned**. The method to create a payment intent and cancellation request in this example is **POST** in both cases, specified in the relation/API contract—not inferred from the URI suffix.

**Idempotency-Key** is an application-level contract for handling POST retries; sending this header **does not automatically make** every POST idempotent. The server must define key scope, TTL, payload fingerprinting, and how to respond when a key is reused with different data.

### 4.3. Client Follows the Relation to Create a Payment Intent

The client reads the **https://api.example.test/rels/create-payment** relation from **_links**, then sends a POST according to the published schema:

~~~http
POST /v1/orders/o-918/payment-intents HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: pay-918-attempt-1

{"provider":"supported-psp"}
~~~

The server may respond:

~~~http
HTTP/1.1 201 Created
Location: /v1/payment-intents/pi-501
Content-Type: application/json

{
  "id": "pi-501",
  "status": "PENDING",
  "orderId": "o-918"
}
~~~

In a complete implementation, the payment intent may return a partner checkout URL, expiration, and required status fields. The client **must not treat creating a payment intent as proof of payment**; it must rely on trusted state from the system and PSP.

### 4.4. Response After State Changes

Once the system confirms the order is **PAID**, a GET on the same URI may return:

~~~http
GET /v1/orders/o-918 HTTP/1.1
Host: api.example.test
Accept: application/hal+json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
ETag: "order-v3"
Cache-Control: private, no-store

{
  "id": "o-918",
  "status": "PAID",
  "total": {"amount": 359000, "currency": "VND"},
  "_links": {
    "self": {"href": "/v1/orders/o-918"},
    "collection": {"href": "/v1/orders"},
    "https://api.example.test/rels/receipt": {
      "href": "/v1/orders/o-918/receipts/r-100"
    },
    "https://api.example.test/rels/shipment": {
      "href": "/v1/orders/o-918/shipment"
    }
  }
}
~~~

The **create-payment** relation disappears because it is no longer applicable; **receipt/shipment** relations appear based on current state and permissions. The client can **discover the next step from the response**, rather than hardcoding rules such as "if status is PAID, construct the shipment URI."

**Security note:** the absence of a link **does not replace server-side authorization and validation**. A user may hold an old URI, tamper with a request, run multiple concurrent clients, or receive a link before the state changes. Every POST/DELETE must still verify authentication, authorization, actual state, and race conditions at execution time.

### 4.5. Workflow from the Client Perspective

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client
    participant A as Orders API
    participant P as Payment Adapter
    U->>C: Place order
    C->>A: POST /orders
    A-->>C: 201 + Location + self/create-payment/cancel links
    C->>A: GET self link
    A-->>C: AWAITING_PAYMENT + create-payment rel
    U->>C: Choose payment
    C->>A: POST to href of create-payment rel
    A->>P: Create payment intent
    P-->>A: Payment reference
    A-->>C: 201 payment intent
    Note over A,P: Confirm payment via separate trusted channel
    C->>A: GET self to refresh
    A-->>C: PAID + receipt/shipment links
    C-->>U: Display next steps
~~~

Notice that the client follows the **returned rel and href**, instead of constructing URLs itself. Still, the client needs to understand **how to execute the action** from the relation, media type, and API contract. If methods/forms should be communicated directly in the response, choose or extend a media type with suitable affordance expressiveness.

## 5. When Should a Link Be Shown, and When Should It Be Hidden?

**Link availability** is how the server signals currently available options. In real applications, it typically depends on:

| Condition | Example | Impact on Response |
|---|---|---|
| **Resource state** | AWAITING_PAYMENT, PAID, CANCELLED | Only advertise corresponding actions |
| **Caller permissions** | Order owner, store staff, guest account | Different callers see different links |
| **Business rules** | Cancellation window expired, goods in transit | May omit the request-cancellation relation |
| **System health** | Payment partner under maintenance | May temporarily hide affordance or return appropriate error |
| **Features and versions** | Feature flag / unsupported partner | Do not advertise unexecutable affordances |

Two representations of the same resource may differ in their link sets when users have different permissions or states. Therefore, responses with permission-dependent links must apply **authorization**, **cache policies**, and **Vary** if specific headers affect content. Never let a shared cache accidentally serve an administrator's affordances to another user.

### 5.1. Having a Link Does Not Guarantee Success

Between the moment a client receives a link and submits an action, the state can change:

~~~text
10:00:00  GET /orders/o-918 -> includes request-cancellation
10:00:02  Staff transitions order to FULFILLING
10:00:03  Client POSTs cancellation request using old link
10:00:03  Server re-checks -> rejects per current policy
~~~

This is a classic **time-of-check/time-of-use** scenario. The server must verify state at execution time, potentially returning **409 Conflict**, **412 Precondition Failed** if HTTP conditional requests are used, or an appropriate business error. The client should refresh **self** and re-render affordances.

If the server issues an **ETag**, the client may use **If-Match** in a conditional action when specified by the contract:

~~~http
POST /v1/orders/o-918/cancellation-requests HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "order-v1"
Idempotency-Key: cancel-o-918-01

{"reason":"CUSTOMER_CHANGED_MIND"}
~~~

If the API uses If-Match to compare the order version, checking the condition and creating the cancellation request must be performed **atomically or with equivalent race protection**; sending If-Match by itself does not guarantee consistency. For a subresource-creation endpoint, clearly publish **which resource's version** the validator in If-Match represents and how the server applies it; do not assume all clients and servers share the same precondition interpretation for a target resource at a different URI.

### 5.2. Absence of a Link Is Not Absolute Proof of Denial

A relation may be absent because:

- The user lacks permission.
- The state does not allow it.
- The server does not support the feature.
- The representation version does not publish that relation.
- A transient error occurred or the application lacked data to decide.

Clients should **not display an action** when the required affordance is absent, yet the server must still check permissions on every request. Do not design security around "the client does not know the URI."

### 5.3. How Should Clients React to Unknown Relations?

For extensible evolution, clients should **ignore unrecognized relations** and continue processing those they understand. They should not crash just because the server adds **https://api.example.test/rels/return-policy**. Conversely, if an affordance is mandatory for a business journey and is missing, the client should report that the flow cannot continue or guide the user to a designed valid alternative.

## 6. Common Hypermedia Representation Formats

There is no universal HTTP JSON key named **links** or **_links** with the same meaning across every API. For clients to know how to read hypermedia, the server must choose or publish a **media type and representation rules**.

### 6.1. HAL: Links and Embedded Resources

**HAL (Hypertext Application Language)**, commonly paired with media type **application/hal+json**, uses two key members:

- **_links:** a map from relation to a single link or list of links. A link typically has **href**, and may include **templated**, title, type, profile, etc. per the spec.
- **_embedded:** related resources embedded in the representation, convenient when a client needs to read a list without issuing an extra request per item.

Collection example:

~~~json
{
  "count": 2,
  "_links": {
    "self": {"href": "/v1/orders?limit=2"},
    "next": {"href": "/v1/orders?limit=2&cursor=eyJpZCI6Im8tOTE4In0"}
  },
  "_embedded": {
    "orders": [
      {
        "id": "o-917",
        "status": "PAID",
        "_links": {
          "self": {"href": "/v1/orders/o-917"}
        }
      },
      {
        "id": "o-918",
        "status": "AWAITING_PAYMENT",
        "_links": {
          "self": {"href": "/v1/orders/o-918"}
        }
      }
    ]
  }
}
~~~

The **orders** key inside _embedded in this example is an API convention and must be documented; it is not a fixed mandatory name in every HAL document. HAL helps clients discover **resources and links**; if write forms/actions with full methods and fields are needed, an additional contract is required.

### 6.2. JSON:API

**JSON:API** uses a **data, attributes, relationships, links, included** model and media type **application/vnd.api+json**. It consistently expresses relationships between resources, pagination, and related resources.

~~~json
{
  "data": {
    "type": "orders",
    "id": "o-918",
    "attributes": {
      "status": "AWAITING_PAYMENT"
    },
    "links": {
      "self": "/v1/orders/o-918"
    },
    "relationships": {
      "customer": {
        "links": {
          "related": "/v1/orders/o-918/customer"
        }
      }
    }
  }
}
~~~

This is a simplified JSON:API-style representation. Real documents must follow the chosen spec version, including media type rules, resource objects, and error format. **Do not arbitrarily mix** HAL's _links into a JSON:API payload and still call it standard JSON:API.

### 6.3. Siren and Action Metadata

**Siren** uses components such as entities, links, and **actions**. A simple example for a payment action:

~~~json
{
  "class": ["order"],
  "properties": {
    "id": "o-918",
    "status": "AWAITING_PAYMENT"
  },
  "links": [
    {"rel": ["self"], "href": "/v1/orders/o-918"}
  ],
  "actions": [
    {
      "name": "create-payment",
      "title": "Create payment intent",
      "method": "POST",
      "href": "/v1/orders/o-918/payment-intents",
      "type": "application/json",
      "fields": [
        {"name": "provider", "type": "text", "value": "supported-psp"}
      ]
    }
  ]
}
~~~

Notable difference: an action can specify **POST, href, content type, and fields** directly in the representation. Even so, the client still needs to understand the action's semantics, security requirements, and possible outcomes. Never automatically execute state-changing actions merely because the server returned an action.

### 6.4. HTTP Link Header

Hypermedia does not have to live inside a JSON body. HTTP has the **Link header** per **RFC 8288**, for example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </v1/orders/o-918>; rel="self"
Link: </v1/orders>; rel="collection"

{"id":"o-918","status":"AWAITING_PAYMENT"}
~~~

An HTTP response can carry multiple Link values. The Link header is especially useful when the response body is not hypermedia JSON—such as a PDF document or file download—and you want to point to metadata or documentation. However, **the Link header still does not describe a POST payload by itself**.

In real designs, decide whether links belong in headers, body, or both; avoid producing two inconsistent sets of relations. Verify that proxies/CDNs preserve and forward Link headers per contract.

### 6.5. Choosing a Representation

| Representation | Strengths | Limitations / Considerations |
|---|---|---|
| **HAL** | Lightweight, common in Spring HATEOAS examples; clear links and embedded | Links do not fully define action method/schema |
| **JSON:API** | Clear conventions for resources, relationships, included, and pagination | Spec compliance required; custom business actions need an appropriate solution |
| **Siren** | Describes actions with method, type, and fields | Clients/tooling must understand Siren; weigh complexity |
| **HTTP Link header** | Works with many response types without altering the body | Hard to describe complex state/actions using links alone |
| **Custom JSON** | Tailored to the product | Must standardize relations, URIs/templates, behavior, and client tooling yourself |

**Choose the media type based on use cases and client capabilities**, not because a format has appealing fields. If an API already has consumers expecting plain JSON, switching to HAL/JSON:API can be a breaking change requiring controlled content negotiation/versioning.

## 7. Hypermedia in Pagination and Resource Queries

Pagination is where HATEOAS delivers clear benefits: **the client does not need to know how the server computes the next page**.

### 7.1. Following next/prev Instead of Incrementing Offset

An endpoint:

~~~http
GET /v1/orders?status=PAID&limit=2 HTTP/1.1
Host: api.example.test
Accept: application/hal+json
~~~

May return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Cache-Control: private, no-store

{
  "_links": {
    "self": {
      "href": "/v1/orders?status=PAID&limit=2"
    },
    "next": {
      "href": "/v1/orders?status=PAID&limit=2&cursor=c-991"
    }
  },
  "_embedded": {
    "orders": [
      {"id":"o-915","_links":{"self":{"href":"/v1/orders/o-915"}}},
      {"id":"o-916","_links":{"self":{"href":"/v1/orders/o-916"}}}
    ]
  }
}
~~~

The client takes **next.href** as the next URI and stops when the next relation is absent, per the pagination contract. It does not compute **page + 1**, assume the cursor can be decoded, or drop the **status=PAID** filter when following the new link.

A cursor can encode **stable ordering, a continuation point, or query state**. Even when using hypermedia, the server must still define pagination consistency when data changes (such as keyset pagination), avoid duplicates/omissions, and protect the cursor from tampering if it carries sensitive information.

### 7.2. URI Templates and Placeholders

Some hypermedia formats support **URI templates**, for example:

~~~json
{
  "_links": {
    "https://api.example.test/rels/find-orders": {
      "href": "/v1/orders{?status,limit,cursor}",
      "templated": true
    }
  }
}
~~~

Clients use a URI template processor compliant with **RFC 6570** to insert parameters validly; **never concatenate strings arbitrarily** when values contain spaces, special characters, or `&`. The server must publish allowed parameters, types, limits, and default behaviors. If a client does not yet support URI templates, do not assume it can follow a template like an ordinary URL.

### 7.3. Distinguishing a next Link from Page Numbers

In a system where new records arrive continuously, **page 3** does not necessarily hold the same contents over time. A next link lets the server maintain an appropriate continuation mechanism such as a cursor, but **does not automatically guarantee data consistency**. Requirements like snapshots, total count ordering, or notifying users of new records still need to be designed and tested.

## 8. Implementing HAL with Java/Spring HATEOAS

**Spring HATEOAS** provides abstractions such as **Link**, **EntityModel**, **CollectionModel**, **PagedModel**, **RepresentationModelAssembler**, and APIs for building links from Spring MVC mappings. They help attach relations to representations, reduce manual URI concatenation, and serialize hypermedia formats.

The example below uses **Spring Boot 3, Spring MVC, and Spring HATEOAS**. To focus on hypermedia, the code assumes authentication, data layer, exception handling, and the payment intent creation service already exist. Pay attention to how **available actions are determined** and **links are placed in the response**.

### 8.1. Adding the Dependency

With Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-hateoas</artifactId>
</dependency>
~~~

Choose a Spring Boot version suited to the project so dependency management selects a compatible Spring HATEOAS version; do not mix arbitrary library versions manually.

### 8.2. A REST Controller Generating Links by State

~~~java
import java.net.URI;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.*;

record OrderView(String id, String status, long version) {}
record PaymentRequest(String provider) {}
record PaymentCreated(String id) {}

interface OrdersService {
    OrderView getVisibleOrder(String id);
    boolean canCreatePayment(String id);
    PaymentCreated createPayment(String id, PaymentRequest request, String key);
}

@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private static final String CREATE_PAYMENT_REL =
            "https://api.example.test/rels/create-payment";

    private final OrdersService service;

    OrderController(OrdersService service) {
        this.service = service;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    ResponseEntity<EntityModel<OrderView>> get(@PathVariable String id) {
        OrderView order = service.getVisibleOrder(id);

        EntityModel<OrderView> model = EntityModel.of(
                order,
                linkTo(methodOn(OrderController.class)
                        .get(order.id())).withSelfRel()
        );

        if ("AWAITING_PAYMENT".equals(order.status())
                && service.canCreatePayment(order.id())) {

            model.add(
                linkTo(methodOn(OrderController.class)
                        .createPayment(
                                order.id(), null, null))
                    .withRel(LinkRelation.of(CREATE_PAYMENT_REL))
            );
        }

        return ResponseEntity.ok()
                .contentType(MediaTypes.HAL_JSON)
                .cacheControl(CacheControl.noStore())
                .eTag("\"order-v" + order.version() + "\"")
                .body(model);
    }

    @PostMapping(
            value = "/{id}/payment-intents",
            consumes = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<Void> createPayment(
            @PathVariable String id,
            @RequestBody PaymentRequest request,
            @RequestHeader("Idempotency-Key") String key) {

        PaymentCreated payment = service.createPayment(id, request, key);
        return ResponseEntity.created(
                URI.create("/v1/payment-intents/" + payment.id())
        ).build();
    }
}
~~~

**Key points explained:**

- **linkTo(methodOn(...))** uses Spring MVC mappings to build the target method's URI, reducing reliance on manually written path strings across multiple places.
- **withSelfRel()** marks the link to the order itself.
- **withRel(LinkRelation.of(...))** assigns a stable business relation, decoupled from the action URI.
- The server **only includes the create-payment link** when state and permissions allow it at representation generation time.
- **GET** returns a state-versioned ETag and **Cache-Control: no-store** for sensitive order data; **POST** creating a payment intent returns **201 Created** with Location.
- **OrdersService.createPayment** must still verify permissions, state, idempotency, and handle transactions at execution time; never rely on GET conditions as safety guarantees for POST.

The code above is an **architectural illustration**, without implementations of OrdersService, entities/database, validation, security filters, error handlers, or transactional workflows, so it **does not run standalone as a complete application**. In particular, returning valid HAL JSON requires proper Spring HATEOAS/Jackson configuration in the project.

For a real public controller, **canCreatePayment** must evaluate against the **authenticated user and actual resource**, avoiding link generation based on guessable IDs. The POST action must reject invalid operations even when a user calls the URI directly without following the link.

### 8.3. Should Every Link Be Added to Every Response?

No. A representation should provide **relations useful for the current use case**, avoiding turning responses into catalogs of hundreds of endpoints. Common choices:

- **Self:** for the client to refresh the resource and retain identity.
- **Collection/parent:** to navigate back to the collection.
- **Navigational links:** customer, items, shipment, invoice, next/prev when relevant.
- **State transition links:** pay, request cancellation, confirm delivery when valid.
- **Documentation/profile:** when clients need schemas or specialized relation definitions.

Avoid returning an action when it would definitely fail with a business error in the current state. Conversely, do not arbitrarily drop **self** if clients need to refresh the resource after an asynchronous operation.

### 8.4. CollectionModel and PagedModel

For list endpoints, Spring HATEOAS provides **CollectionModel** for a group of entity models and **PagedModel** to represent pagination metadata along with next/prev relations. Spring Data Web can be combined with **PagedResourcesAssembler** where appropriate.

When using them, distinguish:

1. **How the representation is returned**: collection, embedded items, metadata, and relations.
2. **How data is queried**: offset/limit, keyset/cursor, ordering, and filter conditions.
3. **Access constraints**: only resources within the user's authorized scope.

The framework helps **build links**, but does not automatically guarantee cursor consistency, query performance, total count accuracy, or access control on embedded items.

## 9. How Should a Hypermedia Client Be Written?

A hypermedia client needs to know **the relations it uses** and how to execute the corresponding actions, while avoiding hardcoding specific URIs.

### 9.1. Client Following Returned Links

Simple TypeScript example:

~~~typescript
type Link = { href: string };

type OrderResource = {
  id: string;
  status: string;
  _links?: Record<string, Link | Link[]>;
};

const CREATE_PAYMENT_REL =
  "https://api.example.test/rels/create-payment";

function getHref(order: OrderResource, rel: string): string | undefined {
  const value = order._links?.[rel];
  if (!value) return undefined;
  return Array.isArray(value) ? value[0]?.href : value.href;
}

async function createPaymentIntent(
  order: OrderResource,
  responseUrl: string,
  provider: string,
  idempotencyKey: string
) {
  const href = getHref(order, CREATE_PAYMENT_REL);
  if (!href) {
    return { available: false as const };
  }

  // Resolve relative URI; validate trusted origin / HTTPS policy in real clients.
  const target = new URL(href, responseUrl);

  // POST is known from the relation contract, not inferred from the HAL href.
  const response = await fetch(target, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Accept": "application/json",
      "Idempotency-Key": idempotencyKey
    },
    body: JSON.stringify({ provider })
  });

  if (!response.ok) {
    // Parse API error contract; refresh order on 409/412 when appropriate.
    throw new Error("Payment intent request failed");
  }

  return { available: true as const, payment: await response.json() };
}
~~~

This example focuses on **relation traversal** and omits auth, CSRF protection, timeouts, trusted URL policies, Problem Details, and payment reconciliation logic. If the server is allowed to return absolute hrefs, the client needs **trusted origin/allowlist** rules and must not automatically send access tokens to arbitrary hosts appearing in a response. For browsers, CORS and credential behavior must also be designed and tested.

Key point: the client **does not assemble** a URI using a formula like /orders/{id}/payment-intents. When the server moves the payment intent endpoint to another URI while keeping the relation and contract, a client following the current link continues to work.

### 9.2. Endpoint-Coupled Clients vs. Hypermedia Clients

| Scenario | Fixed-URI Client | Hypermedia Client |
|---|---|---|
| Server changes shipment URI | Must update code or rely on redirects | Can follow the new shipment href |
| State disallows cancellation | Client must know all business rules | Client does not see cancel affordance, still handles race errors |
| Server switches from offset to cursor | Client page math can break | Client follows next |
| Unrelated new feature added | Client typically unaware | Can ignore unknown relations |
| Relation changes meaning or action schema breaks | Requires update | **Still requires update** |
| Authorization lost | Request can be rejected | **Still rejected**; links do not grant permission |

HATEOAS **reduces coupling to URIs and navigation flow**, rather than eliminating all coupling. Clients still need to understand **media types, relations, schemas, business semantics, authentication, and error contracts**.

### 9.3. Do Not Execute Actions Simply Because a Relation Is Present

A client can render a "Pay" button when receiving the link, but should only send POST when the user explicitly confirms and input is valid. Never automatically trigger every action in a response, especially payments, cancellations, money transfers, deletions, or sending emails. **GET/HEAD must remain safe**; if a client or crawler can mutate state merely by following a GET link, the API violates HTTP semantics and introduces operational risk.

### 9.4. When a Needed Relation Is Absent

The client can:

- Refresh self because state may have changed.
- Display an appropriate message ("Payment is not available right now").
- Show an alternative action backed by another relation (e.g., contact support).
- Record application-level telemetry noting the journey currently lacks the needed affordance.

Do not guess hidden URIs and attempt calls to "bypass" a missing link. If the product requires an action to always be available yet the response omits it, that is a **contract/logic issue** to verify with the server.

## 10. Designing a Hypermedia Contract: HTTP, Documentation, and Compatibility

A hypermedia API still requires a clear contract. **URIs can be discovered**, but **relation semantics, methods, data schemas, and state transition rules** must be defined so clients can be implemented and tested.

### 10.1. Documentation Template for a Business Relation

| Contract Field | Illustrative Value |
|---|---|
| **Relation URI** | https://api.example.test/rels/create-payment |
| **Meaning** | Create a payment intent for an order in an eligible state |
| **When present** | Authorized caller, order is AWAITING_PAYMENT |
| **Target href** | Returned dynamically in _links; client uses the exact provided value |
| **HTTP method** | POST |
| **Request Content-Type** | application/json |
| **Sample payload** | { "provider": "supported-psp" } |
| **Idempotency** | Idempotency-Key header required, scoped per payment attempt |
| **Success** | 201 Created + Location to payment-intent resource |
| **Common errors** | 400, 401, 403, 409, 422, 429, 503 per contract |
| **Race condition** | If state changed, server rejects; client GETs fresh self |
| **Security** | Check order permission and idempotency at execution time |

A relation with a **stable identifier** should survive across multiple target URI versions. If the method or business meaning changes incompatibly, consider a **new relation or explicit contract version** instead of silently altering the old relation's semantics.

### 10.2. OpenAPI Remains Useful

OpenAPI helps describe **operations, request/response schemas, security, error statuses, and examples**. However, a traditional OpenAPI spec primarily lists endpoints and methods; it does not automatically ensure clients **follow links present in each response**.

You can combine:

1. **OpenAPI** to describe POST create-payment, GET order, GET shipment, DELETE/cancel where applicable, and errors.
2. **Media type + relation documentation** so clients understand the meaning of self, next, create-payment, and so on.
3. **Contract tests** to ensure the server exposes only valid relations per state/permission.
4. **Client tests** to prove clients follow returned hrefs rather than assembling URIs.

Some OpenAPI versions include a **links object** allowing you to describe relationships between one operation's response and another operation. However, OpenAPI links **do not replace** actual hypermedia controls in runtime responses; clients must be built to consume links returned by the server.

### 10.3. Adding New Relations Is Usually Easier Than Changing Old Ones

For example, the server adds **https://api.example.test/rels/request-return** after order completion. Older clients can ignore the new relation; newer clients can display the return feature. However, if the server changes **create-payment** to point to an endpoint expecting XML instead of JSON without updating docs/contracts, older clients still have the link and may send invalid requests.

To make changes safely, evaluate:

- Does the relation preserve its original meaning?
- Are HTTP method and content type compatible?
- Does the response schema retain fields clients already use?
- Can the new link be added without removing the old link during a transition period?
- Can older offline/mobile clients handle unknown relations and fall back gracefully?

### 10.4. Changing Paths Does Not Permit Breaking Security Policies

A client might follow a link from **/v1/orders/o-918** to a URL on another host. Rules are needed for the **authority/origin** of hrefs: enforce HTTPS, define trusted hosts, handle redirects safely, and never automatically send Authorization or cookies to hosts outside the allowlist.

If a relation leads to an external system (e.g., a PSP-hosted checkout page), define a **separate contract for redirect URLs**, expiration, signatures/nonces, tab-opening policy, and trusted result verification. The mere inclusion of a URL in a response does not mean the destination should automatically receive unconditional client trust.

## 11. Caching, ETag, Errors, and Hypermedia

Links do not sit outside HTTP mechanics; they are **part of the representation** and are affected by caching, resource state, and authorization.

### 11.1. When Links Change with State

Suppose a GET on an order in AWAITING_PAYMENT includes the create-payment link. After the PSP confirms payment, a new GET returns PAID and the create-payment link disappears. If a cache serves a stale representation, the UI may continue showing a payment button that is no longer valid.

Solutions include:

- **Cache-Control: no-store** or private with appropriate refresh policies for private, rapidly changing resources.
- **ETag** tied to the representation version, covering meaningful changes including the link set.
- Clients may use **If-None-Match** to revalidate representations when caching is permitted.
- Every write action still **re-checks state and permissions**, even if the client holds a cached representation within its freshness window.

Example:

~~~http
GET /v1/orders/o-918 HTTP/1.1
Host: api.example.test
If-None-Match: "order-v3"
Accept: application/hal+json
~~~

When the server permits revalidation and the representation has not changed, it may return **304 Not Modified** according to conditional rules and the cache contract. Earlier examples used **no-store** for sensitive orders; **do not combine client caching of a no-store response with the assumption that it is retained for revalidation**. Thus, the 304 example here illustrates **an API configured with appropriate private/revalidation caching**, not the default behavior of a no-store pattern.

### 11.2. Consider Vary When Representations Depend on Permissions or Headers

A representation may vary by **Accept** (plain JSON vs. HAL), language, or other headers. When responses are cacheable, set **Vary** accurately for headers that alter the representation.

**Vary: Authorization** does not by itself guarantee data protection across all caches, especially with cookies and varied auth schemes. For personal orders, choosing **private/no-store** and explicit CDN/gateway cache controls is usually easier to verify. Do not rely on Vary as an authorization mechanism.

### 11.3. Links Do Not Replace HTTP Status Codes

| Scenario | Appropriate Response |
|---|---|
| Order created successfully | 201 Created + Location and optionally hypermedia body |
| Task accepted but incomplete | 202 Accepted + link to job/status |
| Resource GET succeeded | 200 OK + representation/self link |
| Resource does not exist or must not be disclosed | 404 Not Found per contract |
| User unauthenticated or unauthorized | 401/403 per semantics |
| State changed after receiving link | 409 Conflict or 412 on precondition mismatch, per contract |
| Operation hits rate/capacity limits | 429 or 503 depending on cause and policy |
| Resource deleted | 404 or 410 per policy, even if client holds old href |

A proper client must read both the **status/error contract** and **hypermedia controls** on success. Never turn every response into HTTP 200 and rely solely on JSON links or status fields to report errors.

### 11.4. Asynchronous Operations Can Also Use Hypermedia

When a client sends POST to start a long-running task:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/jobs/j-900
Content-Type: application/hal+json

{
  "id": "j-900",
  "status": "RUNNING",
  "_links": {
    "self": {"href": "/v1/jobs/j-900"},
    "https://api.example.test/rels/cancel-job": {
      "href": "/v1/jobs/j-900/cancellation-requests"
    }
  }
}
~~~

When the job finishes, the representation can add a **result** relation and drop cancel-job. The client follows **self** to refresh and proceed to the result. However, **202 does not guarantee the task will succeed**; the server must publish job TTL, failure/timeout behavior, and lookup/reconciliation mechanisms if the network drops.

## 12. Security and Authorization in HATEOAS APIs

### 12.1. Check Permissions at Both Times

Checking permissions when **generating links** improves UX by showing only relevant actions. Checking permissions when **processing requests** protects resources. These two checks serve different roles.

~~~mermaid
flowchart TB
    A["GET order"] --> B["Authenticate + check view permission"]
    B --> C["Read current state"]
    C --> D["Build self + valid affordances"]
    D --> E["Client sees create-payment link"]
    E --> F["POST to link"]
    F --> G["Authenticate + check execute permission"]
    G --> H["Re-check state/idempotency"]
    H --> I{"Valid?"}
    I -->|Yes| J["Commit transaction / create intent"]
    I -->|No| K["409/403/412 per contract"]
~~~

**Never assume hard-to-guess URIs equal security**. A client may have received a link earlier, guessed an ID, or obtained a URL from someone else. The server must enforce permissions by **resource, tenant, user, and state**, especially in multi-tenant APIs.

### 12.2. Do Not Expose Sensitive Actions

A response representation may expose links to cancel, refund, or view invoices. When building responses for unprivileged roles:

- Do not include admin/refund affordances in the payload outside the caller's scope.
- Check read permissions for both **embedded** resources and related links.
- Do not let shared caches replay another account's links or documents.
- Do not embed long-lived secret tokens in URLs since URLs leak into history, logs, or referers.
- Restrict redirects and URLs constructed from untrusted data.

### 12.3. A Link Relation Is Not an Authorization Scope

A relation like **request-cancellation** describes **action semantics**. A scope like **orders:cancel** only indicates a potentially required permission, not whether a specific resource is in a cancellable state. Both aspects must be checked together. Never treat link presence/absence as sole evidence in security audits.

### 12.4. Hypermedia with Privacy-Sensitive Data

A server might return **_embedded.customer** or a link to the customer. Even when the client receives only a URI, links can still leak IDs or data structure if uncontrolled. Before outputting links or embedded objects, verify **data classification, ownership, and policy**; embedded content may require separate authorization from the parent resource.

## 13. Testing HATEOAS as a Business Flow

A unit test checking only that **_links** exists in JSON is insufficient. You must verify **actual client traversal of relations**, relation changes across states, authorization, and action effects.

### 13.1. Key Test Matrix

| Scenario | Action | Expected Outcome |
|---|---|---|
| **Entry point** | GET /v1 as authenticated user | Relations to permitted resources present |
| **Create order** | POST /v1/orders | 201 + Location + self matching new resource |
| **Awaiting payment** | GET AWAITING_PAYMENT order | create-payment present when user is authorized |
| **After payment** | GET PAID order | No create-payment; receipt/shipment links per policy |
| **Different roles** | GET same order with two roles | Relation sets match permissions, no unauthorized actions leaked |
| **Replay old link** | POST via URI from old state | Server re-checks, returns contract error if state changed |
| **URI change** | Server changes href, keeps rel/contract | Client still follows relation and completes flow |
| **Pagination** | Follow next until absent | No manual page/offset math, filters preserved |
| **Bad cursor** | Use expired/invalid cursor | Clear error, no sensitive cursor contents leaked |
| **Unknown affordance** | Add new relation to response | Older client does not crash or trigger wrong action |
| **External URL** | Href points outside origin policy | Client does not forward secret tokens or execute automatically |
| **Cache** | GET before/after state transition | Stale actions not retained to cause invalid effects; revalidation works |
| **Race** | State changes between GET and POST | Action rejected against current preconditions |
| **Timeout** | Create payment intent, response lost | Idempotency/reconciliation preserves single effect |
| **Format** | Accept HAL or plain JSON | Content-Type and schema match negotiation |

### 13.2. Example Checking HAL JSON with MockMvc

Suppose the controller from Section 8 is wired with a stub OrdersService, an order **o-918** in AWAITING_PAYMENT, and an owner permitted to create a payment intent.

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderHypermediaTest {
    @Autowired
    MockMvc mvc;

    @Test
    void pendingOrderHasPaymentAffordance() throws Exception {
        mvc.perform(get("/v1/orders/o-918")
                .accept("application/hal+json"))
           .andExpect(status().isOk())
           .andExpect(content().contentTypeCompatibleWith(
                "application/hal+json"))
           .andExpect(jsonPath("$._links.self.href").exists())
           .andExpect(jsonPath(
                "$._links['https://api.example.test/rels/create-payment'].href"
           ).exists());
    }
}
~~~

This is an **illustrative test** and will not run standalone without stub/auth configuration and test data. With Spring Security enabled, tests must supply an actual **principal and authorities** or corresponding test authentication. To verify the relation disappears when PAID, prepare a PAID fixture and assert the JSONPath for create-payment **does not exist**.

### 13.3. Testing Navigation Rather Than Hardcoded href Strings

A stronger integration test can perform:

1. Call the entry point, retrieve the **orders** relation.
2. Create an order in the test environment per contract.
3. Use **Location/self** to fetch the newly created order.
4. Read **create-payment href** from the response, send POST with an idempotency key.
5. Refresh **self**, simulate PSP confirmation via a valid test flow.
6. Verify create-payment disappears and receipt appears when eligible.
7. Verify all accesses passed authorization and order state invariants hold.

In this test, **do not reconstruct URIs from order IDs** outside the entry point/required contract. If a test still hardcodes every href, it fails to prove HATEOAS link discovery.

### 13.4. Testing URI Changes Without Client Knowledge

Change the route configuration in the test environment:

~~~text
Before: /v1/orders/o-918/payment-intents
After:  /v1/payment-requests?orderRef=o-918
Rel:    https://api.example.test/rels/create-payment (unchanged)
~~~

If the client is implemented **using rel/href** and the POST contract is unchanged, the payment journey continues to pass. If the client builds the old URI itself, the test immediately exposes the coupling. Carefully evaluate compatibility, idempotency, and semantics; changing paths alone is no reason to silently alter relation semantics.

### 13.5. Link Security Testing

- A user without view permission must receive the policy response (403/404), **not merely JSON with empty links**.
- A user who can view an order but lacks payment permission may not see create-payment; direct POST must still be rejected.
- Requests using an old link after a state transition must be re-validated.
- Absolute hrefs outside the trusted origin allowlist must not leak Authorization/tokens from the client.
- Caches/gateways must never serve user A's permissioned relations to user B.

## 14. Design Exercise: Return Request Management API

An e-commerce marketplace has order states:

**AWAITING_PAYMENT → PAID → FULFILLING → COMPLETED**; orders can move to **CANCELLED** when eligible. Customers can submit a **return request** within 7 days after COMPLETED; support staff can view history and approve or reject return requests. A return request is a **separate resource** following **REQUESTED → APPROVED/REJECTED → REFUNDED** per workflow.

Goal: a web client and a mobile client can follow returned relations without guessing next-step URLs. Users must neither see nor invoke unauthorized actions.

### 14.1. Tasks

1. Design the **entry point** leading to the user's orders collection.
2. For an order in AWAITING_PAYMENT, propose the returned relations and explain each action's method.
3. For an order in COMPLETED **still within 7 days**, add the appropriate relation to create a return request. After expiration, how must the relation change?
4. For a COMPLETED order with a return request, design the return request resource and relation sets across **REQUESTED**, **APPROVED**, and **REFUNDED**.
5. Write two minimal HAL responses: one for an eligible order, one for an expired order or unauthorized user.
6. Specify handling when a user saves the return-request link before expiration and sends POST **after** expiration.
7. Propose tests covering statuses, authorization, caching, race conditions, and idempotency.

### 14.2. Suggested Solution

An order still eligible for return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Cache-Control: private, no-store

{
  "id": "o-300",
  "status": "COMPLETED",
  "completedAt": "2026-11-15T10:00:00Z",
  "_links": {
    "self": {"href": "/v1/orders/o-300"},
    "collection": {"href": "/v1/orders"},
    "https://api.example.test/rels/request-return": {
      "href": "/v1/orders/o-300/return-requests"
    }
  }
}
~~~

An order past the return window:

~~~json
{
  "id": "o-200",
  "status": "COMPLETED",
  "completedAt": "2026-10-01T10:00:00Z",
  "_links": {
    "self": {"href": "/v1/orders/o-200"},
    "collection": {"href": "/v1/orders"}
  }
}
~~~

The client sees that **request-return** is absent in the second representation and **does not display the return action**. The server must still validate the 7-day window, permissions, and order state when handling POST. If a user POSTs after expiration, return **409 Conflict** or another business error code per contract; never accept it merely because the URI was issued in an earlier response.

A return request resource:

~~~json
{
  "id": "rr-70",
  "orderId": "o-300",
  "status": "REQUESTED",
  "_links": {
    "self": {"href": "/v1/return-requests/rr-70"},
    "https://api.example.test/rels/order": {
      "href": "/v1/orders/o-300"
    },
    "https://api.example.test/rels/approve-return": {
      "href": "/v1/return-requests/rr-70/approval-decisions"
    }
  }
}
~~~

**Note:** the approve-return relation above **only appears for authorized approvers**, such as authorized staff. For customers, the response may contain only self/order and role-appropriate options. Approval can create a decision resource via POST; once APPROVED, approve-return disappears and a refund-tracking link can appear. Once REFUNDED, the resource keeps self and related history while dropping duplicate approval/refund actions.

### 14.3. A Good Answer Must Explain the Trade-Offs

- **Stable relations, clear meanings** allow routes to change while clients keep navigating.
- **State-driven actions** help UIs present valid choices, without replacing server authorization.
- **Dedicated return request resources** track their own state, avoiding conflating "requested" with "refunded."
- **Idempotency keys/transactions** prevent duplicate return requests on retries.
- **GET self and cache policies** refresh affordances when conditions change.
- **Media type/method contracts** tell clients the POST method and schema for return requests; HAL links alone are not enough to infer form payloads.

## 15. Common Anti-Patterns and Misconceptions

### 15.1. "Any JSON Containing a URL Is HATEOAS"

**Problem:** some responses include fields like paymentUrl, cancelEndpoint, or nextPage without documented relations. Clients must learn each property's ad-hoc meaning and guess methods and preconditions.

**Fix:** use a **consistent media type/contract** with clear relations. If using custom JSON, standardize how clients distinguish **links, actions, methods, types, and inputs**; switching to HAL is unnecessary if an existing custom format is well-defined and tested.

### 15.2. "Using HAL Automatically Makes an API RESTful"

**Problem:** the API returns _links, yet all real operations still funnel through a single POST /execute endpoint with arbitrary action names and improper HTTP semantics. Or the backend allows GET to trigger payments because links are easy to follow.

**Fix:** hypermedia must accompany **resource modeling, HTTP method semantics, stateless interaction, appropriate caching, and accurate status codes**. HATEOAS does not replace other REST constraints.

### 15.3. "A Link Self-Describes Its HTTP Method"

**Problem:** a client sees an href pointing to /cancellation-requests and sends GET assuming all links use GET, or sends DELETE because of the word "cancel."

**Fix:** with HAL, action methods and schemas must be published via **relation contracts/OpenAPI** or a suitable affordance mechanism. With Siren, actions can supply additional metadata. Never guess methods from path names alone.

### 15.4. "If the Link Is Hidden, Permission Checks Are Unnecessary"

**Problem:** the frontend hides the "Cancel order" button when the relation is absent, yet the server still accepts POSTs to the old URI from unauthorized users or expired orders.

**Fix:** always verify authentication, authorization, resource state, and race conditions **at execution time**. Returning links is only part of UX and discovery contracts.

### 15.5. "The More Links, the Better"

**Problem:** responses carry hundreds of unused relations and excessive embedded data, and computing permissions for every action drives up latency and leaks information.

**Fix:** select links by **use case, resource boundaries, and permissions**. Measure payload size, N+1 queries, permission-check overhead, and cacheability. Let clients drill deeper via needed relations instead of embedding everything.

### 15.6. "If the Client Knows the URI, It Does Not Need to Read the Response"

**Problem:** the server returns a next link and create-payment href, but the client ignores them and builds URIs from IDs. Changing routes or cursors breaks the client.

**Fix:** test a real journey that **extracts hrefs from representations and follows relations**. Treat URIs as discovered data; avoid manual string manipulation on paths.

### 15.7. "Adding a New Relation Is Always Safe"

**Problem:** clients assume _links has a fixed set of keys, parse into overly strict objects, or crash upon encountering an unknown relation.

**Fix:** clients should ignore unknown relations. Servers adding relations with standard semantics are usually making additive changes; never silently alter the **meaning, method, or schema** of an existing relation.

### 15.8. "Hypermedia Eliminates API Versioning"

**Problem:** teams change schemas, drop important attributes, or alter payment flows assuming clients following links will automatically adapt.

**Fix:** HATEOAS reduces coupling to URIs and navigation order; it **does not remove semantic coupling**. Compatibility policies, migrations, and testing older clients remain necessary.

### 15.9. "Absence of an Action Means the Operation Is Definitely Forbidden"

**Problem:** clients translate a missing relation into "You do not have permission," when the real cause is an order state change, temporary partner maintenance, or incomplete representation data.

**Fix:** show a neutral message or prompt to refresh; if detailed reasons are needed, design an appropriate **machine-readable reason/code** without leaking sensitive information.

### 15.10. "HATEOAS Means Removing All Endpoint Documentation"

**Problem:** clients do not know what a business relation means or what schema a POST requires, yet the API docs simply say "just follow the links."

**Fix:** publish **entry points, media types, relation semantics, affordance/action contracts, auth, error handling, and examples**. Hypermedia reduces the number of URIs clients must hardcode, not the need to document meaningful machine contracts.

## 16. Review Checklist for a Hypermedia API

- [ ] Resources and business states are modeled clearly.
- [ ] The API publishes an entry point; clients know the media type and initial relations required to start.
- [ ] Relations have stable meanings, using standard names or documented extension relation URIs.
- [ ] Clients follow **returned hrefs** instead of building paths or guessing cursors.
- [ ] Links serve business journeys rather than listing endpoints without semantics.
- [ ] For write actions, the contract documents **HTTP method, content type, schema, idempotency, responses, and preconditions**.
- [ ] Links/actions appear only when state and permissions at response generation time allow them.
- [ ] The server **still checks permissions, state, and race conditions** at execution time.
- [ ] GET/HEAD do not cause side effects if clients or crawlers follow links automatically.
- [ ] Resource-creating operations return **201 + Location**; incomplete tasks return **202 + status link** where appropriate.
- [ ] self, collection, next/prev, related resource, and action links are used consistently.
- [ ] Pagination follows next/prev links; cursors are opaque and preserve filters, ordering, and authorization.
- [ ] Cache/ETag/Vary/no-store reflect that representations and link sets can vary by user and state.
- [ ] Tokens are not placed in hrefs, and credentials are never sent with external links outside policy.
- [ ] Content negotiation preserves proper media types; HAL and JSON:API are not arbitrarily mixed.
- [ ] Clients ignore unknown relations and have fallbacks when needed relations are absent.
- [ ] OpenAPI/relation documentation and contract tests stay updated alongside server code.
- [ ] Full journeys, URI changes, state changes, missing permissions, races, retries, and caching are tested.

## 17. References

- **Roy T. Fielding — Architectural Styles and the Design of Network-based Software Architectures**, REST chapter: origin of REST constraints and the hypermedia concept; https://ics.uci.edu/~fielding/pubs/dissertation/top.htm
- **RFC 8288 — Web Linking**: link relations, Link headers, and relation identifiers; https://www.rfc-editor.org/rfc/rfc8288.html
- **IANA Link Relation Types registry**: common registered relations; https://www.iana.org/assignments/link-relations/link-relations.xhtml
- **RFC 6570 — URI Template**: URI template syntax and expansion rules; https://www.rfc-editor.org/rfc/rfc6570.html
- **RFC 9110 — HTTP Semantics**: methods, statuses, headers, representations, and conditional requests; https://www.rfc-editor.org/rfc/rfc9110.html
- **HAL specification**: _links and _embedded model, application/hal+json media type; https://stateless.group/hal_specification.html
- **JSON:API specification**: resources, relationships, and links; https://jsonapi.org/format/
- **Siren specification**: links, actions, and fields; https://github.com/kevinswiber/siren
- **Spring HATEOAS Reference**: EntityModel, CollectionModel, PagedModel, link builders, and media types; https://docs.spring.io/spring-hateoas/docs/current/reference/html/
- **OpenAPI Specification**: operation contracts, schemas, responses, and links object; https://spec.openapis.org/oas/latest.html

**Key takeaway:** HATEOAS places **links and hypermedia controls** at the center of interaction flows. A well-designed API tells clients **what the current resource relates to and which actions to consider next**, while HTTP methods, schemas, permissions, and business rules remain strictly defined. Clients follow **available relations/hrefs**, and servers enforce **state and authorization at execution time**—reducing hardcoding to fixed URIs without sacrificing the correctness or security of the REST API.
