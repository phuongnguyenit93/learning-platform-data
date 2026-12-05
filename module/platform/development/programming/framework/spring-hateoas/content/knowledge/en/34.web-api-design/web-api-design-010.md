# Reviewing API Design

Reviewing a Web API design is the process of checking whether the HTTP contract enables clients to understand resources accurately, perform operations properly, handle errors, and evolve safely. An API may work fine in a demo yet still be hard to use if URLs expose internal structure, HTTP methods violate semantics, responses are inconsistent, hypermedia links lack clear relationships, or errors cannot be processed automatically by clients.

With Spring HATEOAS, a review must also examine representation models, link relations, URI templates, and affordances. These components let clients discover resources and actions from responses. They only deliver value when they accurately reflect capabilities the server truly supports, enforce permissions on every request, and remain stable as part of the API contract.

This lesson outlines a review workflow applicable to new or running APIs. You will evaluate resource models, URIs, HTTP semantics, representations and content negotiation, hypermedia, error handling, security, performance, backward compatibility, and testability. At the end, you will find a sample review of an orders API, a scoring rubric, and a pull-request checklist.

After this lesson, you will be able to:

- Define the scope and criteria for an API design review.
- Evaluate how resources, collections, relationships, and URIs are modeled.
- Verify methods, status codes, headers, and idempotency against HTTP semantics.
- Evaluate representations, media types, and content negotiation.
- Inspect link relations, URI templates, and affordances in Spring HATEOAS.
- Evaluate how the API represents errors using Problem Details.
- Identify security risks at object, property, function, and business-flow levels.
- Check caching, concurrency, pagination, and resource limits.
- Spot breaking compatibility changes and establish contract tests.
- Use a rubric to record evidence, risk severity, and remediation guidance.

## 1. Objectives of an API Design Review

A review does not merely ask whether an endpoint returns valid JSON. It examines the entire client journey:

1. The client starts from a known URI or entry point.
2. The client receives a representation and understands the current resource.
3. The client discovers links and available operations.
4. The client sends a request with the right method, headers, and payload.
5. The client understands success or error outcomes.
6. The client can continue working when the server changes its implementation without breaking the published contract.

A well-designed API should satisfy the following quality areas:

| Area | Review question |
|---|---|
| Resource model | Does the API accurately model business concepts and boundaries? |
| HTTP semantics | Are methods, status codes, and headers semantically sound? |
| Representation | Can clients understand the returned data and media types? |
| Hypermedia | Can clients discover links and operations from responses? |
| Error handling | Do errors provide proper HTTP codes and machine-readable details? |
| Security | Does the API protect data and actions according to permissions? |
| Reliability | Does the API handle retries, concurrency, caching, and load limits properly? |
| Evolution | Do changes preserve compatibility and have contract tests? |

Reviews should rely on concrete evidence: sample requests/responses, controller mappings, representation assemblers, Spring HATEOAS configuration, tests, and API documentation. Never evaluate an endpoint solely from a method name or a single JSON snapshot.

### 1.1. Distinguishing Design Review from Implementation Review

A design review inspects the contract visible to clients: URIs, methods, media types, relations, payloads, statuses, errors, and compatibility rules.

An implementation review inspects how code fulfills that contract: transactions, queries, validation, mapping, exception handling, logging, and security enforcement.

These two activities are related but do not replace each other. Clean controller code can still publish a semantically flawed API; conversely, a strong API contract can still be implemented inefficiently or insecurely.

## 2. Identify Use Cases and Clients Before Evaluating Endpoints

Before examining URLs, determine who uses the API and what tasks they need to accomplish.

For example, an order system might serve these clients:

- Shopping app: view orders, track deliveries, request cancellations.
- Support app: look up orders, inspect history, handle complaints.
- Payment service: accept payment requests and report statuses.
- Admin tool: search and execute privileged operations.

The same domain may expose different representations or affordances depending on role and state. Reviews must verify each use case rather than assuming one response suits every client.

You can build a use-case table:

| Actor | Task | Related resources | Condition |
|---|---|---|---|
| Customer | View order | Order | Owner of the order |
| Customer | Request cancellation | Order, Cancellation | Order still allows cancellation |
| Support agent | View history | Order, OrderHistory | Holds support permission |
| Payment service | Record payment | Payment | Service-to-service authentication |

This table helps spot endpoints or links advertised without a clear use case, and identifies actions that depend on business state.

## 3. Evaluating the Resource Model and URIs

A REST API should model domain concepts as identifiable resources. URIs identify resources; HTTP methods describe the operation applied to the target resource.

Example:

~~~text
/orders
/orders/42
/orders/42/items
/orders/42/payments
/orders/42/cancellations
~~~

These URIs represent a collection, an order, and related resources.

### 3.1. Checking Resource Boundaries

For each URI, ask:

- Does it represent a recognizable business concept?
- Does the resource have its own lifecycle or state?
- Is its relationship to the parent resource clear?
- Does the client need an identifier for the resource after creation?
- Is it exposing internal table names, schema names, or package structures?

For example, `orders` is a collection resource. A cancellation request can be its own resource if the system stores request status, creation timestamp, requester, and processing outcome. If cancellation is simply a command without an independent lifecycle, an action endpoint may fit better, provided its semantics and response are clearly defined.

### 3.2. URIs Should Be Stable and Predictable

Useful conventions include:

- Use nouns for resources, such as `/orders` and `/customers`.
- Use one consistent rule for plurals, lowercase letters, and separators.
- Use path variables for resource identifiers.
- Use query parameters for filtering, searching, pagination, and sorting.
- Avoid putting table names or implementation details into public URIs.

No single pluralization rule is mandatory for all APIs. What reviewers check is consistency and the ability to keep URIs stable when the implementation changes.

### 3.3. Never Use GET to Perform State Changes

An endpoint like:

~~~http
GET /orders/42/cancel
~~~

is a design smell if the request actually cancels an order. `GET` is a safe method; crawlers, prefetchers, or caches may send `GET` requests automatically.

A clearer design creates a cancellation request:

~~~http
POST /orders/42/cancellations
Content-Type: application/json

{
  "reason": "Customer request"
}
~~~

Or use a contractually defined action resource model. The review point is that state-changing operations must use a method with matching semantics, and clients must understand the outcome.

### 3.4. Reviewing the Query Contract

Query parameters need stable names and meanings. Example:

~~~http
GET /orders?status=shipped&createdAfter=2026-01-01&page=0&size=20
~~~

Review questions:

- Which filters are supported?
- Do multiple filters combine using AND or OR?
- What error is returned for invalid values?
- Is there a maximum page size limit?
- Is the default sort order deterministic?
- Is cursor pagination supported when collections grow very large?
- Do URI templates advertise the exact variables the server handles?

With Spring HATEOAS, link templates can declare query variables:

~~~java
UriTemplate template = UriTemplate.of("/orders")
    .with(TemplateVariable.requestParameter("status"))
    .with(TemplateVariable.requestParameter("createdAfter"))
    .with(TemplateVariable.requestParameter("page"))
    .with(TemplateVariable.requestParameter("size"));

Link search = Link.of(template, IanaLinkRelations.SEARCH);
~~~

Required imports:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.TemplateVariable;
import org.springframework.hateoas.UriTemplate;
~~~

A template must not advertise a parameter if the endpoint does not accept or handle that variable. Links must reflect the actual contract.

## 4. Evaluating HTTP Methods and Status Codes

The HTTP method is the primary source of request semantics. A review checks not only mapping annotations, but also whether actual behavior matches the advertised method.

| Method | Review meaning | Verification question |
|---|---|---|
| GET | Read the current representation | Does it cause any business state changes? |
| HEAD | Read metadata equivalent to GET | Are headers consistent with GET? |
| POST | Process content or create a subordinate resource | Does the response clearly indicate the outcome and new resource? |
| PUT | Create or replace target state per PUT semantics | Does the request supply the complete desired state? |
| PATCH | Partially modify the target | Are the patch format and semantics clearly defined? |
| DELETE | Delete or remove the target relationship | Are the outcome and retry behavior clear? |
| OPTIONS | Discover supported protocol options | Should `Allow` or CORS policy be advertised? |

### 4.1. Safe and Idempotent

These two properties directly impact retries, crawlers, caches, and client libraries:

- Safe: the client does not request any state change on the resource. `GET`, `HEAD`, `OPTIONS`, and `TRACE` are defined as safe in HTTP.
- Idempotent: sending the same request multiple times has the same intended effect as sending it once. `PUT` and `DELETE` are idempotent per HTTP semantics; `POST` is not idempotent by default.

For example, a client sends a `POST` to create an order and loses the connection before receiving the response. Automatic retries could create a duplicate order. The API should design appropriate retry handling when required by the use case, such as a well-defined idempotency key storing the result by key and expiration window.

Do not declare `POST` idempotent merely because a service happens to check duplicates in some cases. Define the exact idempotency key, its scope, and behavior when the same key is sent with a different payload.

### 4.2. Status Codes Must Reflect HTTP Outcomes

Common scenarios:

| Scenario | Typically appropriate status |
|---|---|
| Successful GET with representation | `200 OK` |
| Resource created successfully | `201 Created`, usually with `Location` |
| Request accepted for asynchronous processing | `202 Accepted` |
| Success with no response body | `204 No Content` |
| Syntactically or structurally invalid request | `400 Bad Request` |
| Unauthenticated | `401 Unauthorized`, usually with `WWW-Authenticate` |
| Unauthorized | `403 Forbidden` |
| Resource does not exist or is not disclosed | `404 Not Found` |
| Conflict with current state | `409 Conflict` |
| Request precondition not met | `412 Precondition Failed` |
| Syntactically valid content that cannot be processed | `422 Unprocessable Content` |
| Unexpected server error | `500 Internal Server Error` |
| Service temporarily unavailable | `503 Service Unavailable` |

Do not return `200 OK` for every outcome with `success=false` inside the body. Generic HTTP clients, caches, proxies, and monitoring rely on status codes to interpret outcomes.

### 4.3. Location After Creating a Resource

When `POST` creates a new resource, the response should normally indicate the resource's URI via the `Location` header:

~~~http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/hal+json
~~~

The body can contain the new representation with a `self` link. Clients can continue navigating from the newly created resource.

### 4.4. Concurrent Updates and Conditional Requests

If two clients read the same order and both update it, the later request can overwrite the earlier one's changes. `ETag` and conditional requests help detect this conflict.

For example, the server returns:

~~~http
HTTP/1.1 200 OK
ETag: "order-42-v7"
~~~

The client updates with:

~~~http
PUT /orders/42
If-Match: "order-42-v7"
Content-Type: application/json
~~~

If the resource has changed and the `ETag` no longer matches, the server can return `412 Precondition Failed`. This prevents lost updates instead of silently overwriting data.

## 5. Evaluating Representations and Content Negotiation

A representation is the data a client receives at a given point in time. It does not have to mirror an entity or database row.

With Spring HATEOAS, common model types include:

| Type | Purpose |
|---|---|
| `RepresentationModel<T>` | Base model capable of holding links |
| `EntityModel<T>` | Wraps a single payload along with links |
| `CollectionModel<T>` | Represents a collection |
| `PagedModel<T>` | Represents a collection with pagination metadata |

Avoid letting persistence entities automatically become the public contract when they contain internal fields, unsuitable relationships, or change frequently. Representation DTOs help control exposed data and stabilize the contract.

### 5.1. Checking Media Types

Clients send `Accept` to request their preferred representation. The server returns `Content-Type` indicating the actual media type.

HAL example:

~~~http
GET /orders/42
Accept: application/hal+json
~~~

HAL-FORMS has its own media type:

~~~http
GET /orders/42
Accept: application/prs.hal-forms+json
~~~

HAL and HAL-FORMS are not interchangeable names for the same format. HAL advertises resources and links; HAL-FORMS adds `_templates` to describe operation forms.

Reviews should confirm:

- Which media types does the API support?
- How are unsupported `Accept` headers handled?
- Is the request body's `Content-Type` validated via `consumes`?
- Can clients distinguish HAL and HAL-FORMS responses?
- Do caches account for `Vary: Accept` when responses vary by media type?

### 5.2. Representations Must Not Leak Implementation Details

Check JSON responses for:

- Table names or foreign keys used only for persistence.
- Internal fields like `passwordHash`, access tokens, or secrets.
- Lazy proxies or uncontrolled object graphs.
- Fields likely to change during refactors that clients do not need.
- Personal data exceeding what the use case requires.

Use separate request DTOs and response representations when input and output payloads serve different purposes. Request validation should never rely on whether an entity happens to deserialize.

## 6. Evaluating Hypermedia with Spring HATEOAS

HATEOAS adds value when representations help clients discover downstream resources and actions. Merely adding a `self` link to JSON is not enough to claim an API supports hypermedia workflows.

An order representation might contain:

~~~json
{
  "id": "42",
  "number": "ORD-2026-0042",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "collection": {
      "href": "/orders"
    },
    "customer": {
      "href": "/orders/42/customer"
    }
  }
}
~~~

Review checklist items:

- Does the `self` link point to the resource being represented?
- Do relations accurately describe target meaning?
- Are links free from client-side hardcoding or unstable routes?
- Are relationship links advertised when meaningful in context?
- Can clients follow links to continue the workflow?
- Are IANA standard relations preferred when their definitions fit?
- Do custom relations have stable identifiers and clear documentation?

### 6.1. Using WebMvcLinkBuilder to Avoid Duplicating URIs

Spring HATEOAS provides `WebMvcLinkBuilder` and `methodOn(...)` to construct links from controller mappings:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).one(orderId)
).withSelfRel();
~~~

This keeps links aligned with current controller mappings. Reviews should catch hardcoded URI strings scattered across controllers, assemblers, and services.

Note: ordinary method parameters do not automatically become query template variables. `methodOn(...)` primarily uses mappings and path variables to generate URIs. Query parameters must be declared and handled through an appropriate mechanism.

### 6.2. Using RepresentationModelAssembler to Centralize Mapping

When multiple endpoints return the same resource, an assembler keeps payloads and links consistent:

~~~java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {

        OrderRepresentation payload = new OrderRepresentation(
            order.getId(),
            order.getNumber(),
            order.getStatus().name()
        );

        Link self = linkTo(
            methodOn(OrderController.class).one(order.getId())
        ).withSelfRel();

        return EntityModel.of(payload, self);
    }
}
~~~

Key imports:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

This is an illustrative example. In a real application, the assembler can add links based on order state, relations to customers, payments, or cancellations. Reviews should ensure the same resource type does not build links differently across controllers without good reason.

### 6.3. Reviewing Affordances and Available Actions

A `PENDING` order may allow requesting cancellation; a `SHIPPED` order may no longer offer that capability. Affordances let the server describe the method and input clients can submit.

Example:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).one(orderId)
).withSelfRel();

if (order.canRequestCancellation()) {
    self = self.andAffordance(
        afford(methodOn(OrderController.class).cancel(orderId, null))
    );
}

return EntityModel.of(representation, self);
~~~

The target controller method can be declared on a controller with base mapping `/orders`:

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {

@PostMapping(
    value = "/{id}/cancellations",
    consumes = MediaType.APPLICATION_JSON_VALUE
)
ResponseEntity<?> cancel(
        @PathVariable UUID id,
        @Valid @RequestBody CancelOrderRequest request) {
    // Verify permissions, check state, and create the cancellation request.
    return ResponseEntity.accepted().build();
}
}
~~~

Imports related to affordances and requests:

~~~java
import java.util.UUID;

import jakarta.validation.Valid;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

When a client requests HAL-FORMS, the affordance can be rendered into a template describing the HTTP method, target, and properties.

Reviews should ask:

- Is the action advertised properly according to business state?
- Does the input model contain only fields clients are permitted to send?
- Does `consumes` match the advertised `contentType`?
- Does the template accurately reflect the controller's method and target?
- Does the server re-verify permissions and state when receiving the request?

Hiding an affordance only improves client UX. It does not replace server-side authorization.

### 6.4. Checking Links Behind a Reverse Proxy

If the application runs behind a proxy or load balancer, absolute links may be built from the internal host if forwarded headers are not handled properly. Conversely, trusting forwarded headers from untrusted sources can allow forged links.

Deployment reviews must verify that proxies are trusted and forwarded header handling is configured accurately. Never blindly enable forwarded header processing for arbitrary requests from the Internet.

## 7. Evaluating Errors with Problem Details

Status codes communicate the broad HTTP outcome class. Error bodies should help clients identify the problem type and understand how to recover.

RFC 9457 defines Problem Details for HTTP APIs using the `application/problem+json` JSON media type. Spring HATEOAS also includes a `Problem` type for building responses in this format.

Validation error example:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Order data is invalid",
  "status": 422,
  "detail": "The requested delivery date is not available.",
  "instance": "/orders/requests/8f9d",
  "errors": [
    {
      "pointer": "#/deliveryDate",
      "detail": "Choose a date within the next 30 days."
    }
  ]
}
~~~

Key components:

| Component | Role |
|---|---|
| `type` | URI identifying the problem type |
| `title` | Short, stable summary of the problem type |
| `status` | Status code associated with the problem |
| `detail` | Explanation for this specific occurrence |
| `instance` | Occurrence identifier |
| Extension members | Machine-readable data specific to the problem type |

Reviews should verify:

- The HTTP status accurately reflects the error.
- `type` is stable and identifies a single problem kind.
- `detail` helps clients fix the request without exposing stack traces.
- Clients do not have to parse prose inside `detail` to extract error codes.
- Extension fields have stable names and data types.
- No secrets, SQL, class names, or internal info appear in error responses.

When an error is completely generic and the status code is already self-explanatory, there is no need to invent a custom problem type for every case.

## 8. Reviewing API Security

Security must be reviewed across resources, properties, and operations. Having API authentication does not guarantee that requests are properly authorized.

### 8.1. Object-Level Authorization

For an endpoint:

~~~http
GET /orders/42
~~~

the server must verify that the current user is permitted to read order 42. Never treat knowledge of an ID as proof of ownership or access rights.

Apply the same check to `PUT`, `PATCH`, `DELETE`, file downloads, and every endpoint accepting an object identifier.

### 8.2. Property-Level Authorization and Mass Assignment

If a request binds directly to an entity, a client might attempt to send extra fields such as:

~~~json
{
  "deliveryAddress": "New address",
  "status": "PAID",
  "approvedBy": "admin"
}
~~~

An API intended only to update the delivery address must not bind status or approver fields from this payload.

Use request DTOs containing only permitted fields, validate inputs, and enforce permissions on the server. Do not rely on the UI or projections to prevent clients from submitting other properties.

### 8.3. Function-Level Authorization

Actions such as approve, refund, cancel, or export require dedicated permission checks. A user might be permitted to read orders without having permission to issue refunds.

Review every affordance and action endpoint, confirming server-side authorization holds even when clients call URIs directly.

### 8.4. Resource Limits and Business Flows

The API should enforce limits on:

- Request body and upload sizes.
- Page size, filter count, and query length.
- Call rates for expensive operations.
- Frequency of account creation, order placement, OTP dispatch, or refunds.
- Concurrent requests and processing timeouts.

Sensitive flows may require rate limits, quotas, additional verification, or anti-automation controls. Assess risk based on business impact rather than endpoint count alone.

### 8.5. Validating Client-Supplied URLs

If the API accepts URLs to fetch images, invoke webhooks, or import remote data, evaluate SSRF risk. Never access arbitrary URLs without allowlisting, IP/redirect validation, and protocol restrictions.

### 8.6. Never Use Hypermedia Links as a Security Mechanism

The server can omit a `refund` link when a user lacks refund permission. Even so, a client can call the endpoint directly if it knows the URI.

Authorization must be enforced on every request. Links only communicate which actions are advertised in the current representation.

## 9. Evaluating Caching, Concurrency, and Performance

An API design review must examine operational behavior under large datasets, concurrent clients, and intermediary caching.

### 9.1. Cache Policies and Validators

`GET` responses can be cached when policy allows. Review:

- Does `Cache-Control` match public vs. private data?
- Does the response contain user data that shared caches must not store?
- Do `ETag` or `Last-Modified` validators help check for changes?
- Does `Vary` list headers that alter representations, such as `Accept` or `Accept-Language`?
- Are permission-dependent responses cached safely?

Never apply the same cache policy blindly across all resources. Sensitive or personal data typically requires stricter policies.

### 9.2. Pagination and Large Collections

Never return hundreds of thousands of items in a single response. The API must define a maximum page size, deterministic ordering, and navigation links.

With Spring HATEOAS, `PagedModel` can represent collections with page metadata and links such as `first`, `prev`, `next`, and `last`.

Review cases:

- Empty collections have a clear representation.
- Oversized page requests are rejected or capped by policy.
- Sort fields are allowlisted.
- Pagination does not skip or duplicate items when data changes during traversal.
- `next` and `prev` links accurately preserve the active query.

### 9.3. Avoiding N+1 Queries and Oversized Payloads

Representations with many embedded resources can be convenient for clients while driving up database queries and payload sizes. Review using realistic data volumes:

- Query count when reading a collection.
- Number of associations loaded.
- Response payload size.
- Serialization time.
- Number of links or embedded objects per item.

Embed only data required by the use case. Advertise links to related resources so clients can fetch them on demand instead of embedding the full graph every time.

### 9.4. Retries and Asynchronous Processing

If an operation takes a long time, consider returning `202 Accepted` with a link to a status-tracking resource. Clients can poll that resource or rely on a callback if supported by the contract.

Avoid holding synchronous requests open for long waits. Never encourage clients to retry `POST` without duplicate-prevention mechanisms when the first attempt's outcome is uncertain.

## 10. Evaluating Contract Evolvability

The API will change as business requirements evolve. A review should identify which changes can be deployed without breaking existing clients.

Changes that commonly carry breaking risks:

- Removing or renaming fields.
- Changing a field's data type.
- Changing query parameters or filter semantics.
- Adding a required field to an existing request.
- Changing methods, status codes, or media types.
- Removing a relation clients follow.
- Changing the meaning of a custom relation.
- Changing default sorting or pagination silently.
- Changing the response shape of collections or embedded resources.

Changes that are usually more compatible when clients ignore unknown data:

- Adding optional response fields.
- Adding new link relations.
- Adding optional affordances.
- Adding a new filter without changing existing filter semantics.

These are not absolute guarantees. A client may enforce strict schemas or rely on field ordering. Inspect how clients consume representations before concluding a change is safe.

### 10.1. Keeping Relations Stable Across URL Changes

Hypermedia clients should look up links by relation and follow server-advertised hrefs. If an endpoint moves from `/orders/42/history` to `/order-history/42`, the relation describing order history can remain unchanged if its semantics remain intact.

Never reuse an existing relation for a new meaning. When semantics change incompatibly, define a new relation and plan a migration.

### 10.2. Versioning Is a Contract Decision

An API can be versioned via URI, media type, or a controlled compatibility strategy. No single choice fits every system.

Reviews should confirm:

- When does a change require a new version?
- How long are older clients supported?
- Is there a deprecation policy and clear notice of end-of-support?
- Are contract tests maintained for every active version?
- Do hypermedia links guide clients to matching versioned resources or profiles?

Do not version every endpoint reflexively if compatibility can be preserved. Conversely, do not silently alter the semantics of a version currently used by clients.

## 11. Evaluating Testability and Documentation

A reviewable API needs automated tests covering its contract, not just unit tests for services.

### 11.1. Contract Tests with MockMvc

Example testing an order resource:

~~~java
mvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$.status").value("PENDING"));
~~~

Key imports:

~~~java
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

Tests should verify status, media type, key fields, and link relations—not merely check that the body contains some arbitrary JSON string.

### 11.2. Testing Affordances and States

If cancellation is only available when an order is pending, test both states:

- `PENDING`: the representation advertises the cancellation affordance.
- `SHIPPED`: the representation omits that affordance.

Then call the endpoint directly in both states to confirm the server rejects invalid operations. Testing links and testing authorization/state transitions are two distinct checks.

### 11.3. Testing Errors and Headers

Beyond JSON bodies, verify:

- Status codes.
- `Content-Type: application/problem+json` when returning Problem Details.
- `Location` after creating resources.
- `ETag` and conditional request responses.
- `Cache-Control` and `Vary`.
- `Allow` where needed for method discovery.
- `Retry-After` when the server asks clients to wait.

### 11.4. Documentation and Examples

Documentation should cover:

- Entry point or how to discover the API.
- Supported media types.
- Authentication and authorization model.
- Sample requests and responses.
- Error model and problem types.
- Query parameter, pagination, and sorting contracts.
- Key link relations and affordances.
- Rate-limiting, retry, and versioning policies.

OpenAPI can describe endpoints, schemas, and status codes. For hypermedia APIs, documentation must also explain relation semantics, URI templates, and how clients discover workflows.

## 12. Sample Review of an Orders API

Suppose an initial API exposes these endpoints:

~~~text
GET    /orders/42/cancel
POST   /orders/42/updateStatus
GET    /orders?state=all
GET    /orders/42
~~~

Response from `GET /orders/42`:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "canCancel": true,
  "cancelUrl": "/orders/42/cancel",
  "customerPasswordHash": "..."
}
~~~

Issues we can identify:

| Issue | Risk | Remediation |
|---|---|---|
| `GET /cancel` mutates state | Crawlers or prefetchers can cancel orders | Use `POST` for cancellation requests |
| `POST /updateStatus` accepts arbitrary statuses | Clients can set arbitrary business states | Design explicit transitions and enforce permissions |
| `state=all` lacks clear filter semantics | Query contract is hard to extend | Use explicit, documented filters |
| `cancelUrl` is an ad-hoc field | Clients must interpret custom URL fields | Advertise standard/custom link relations or affordances |
| Password hash appears in response | Sensitive data exposure | Remove from the representation |
| `canCancel` can drift from server state | UI shows invalid actions | Use affordances to advertise, while server still validates |

An improved design:

~~~text
GET    /orders
GET    /orders/42
POST   /orders/42/cancellations
GET    /orders/42/cancellations/{cancellationId}
~~~

Order representation:

~~~json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "collection": {
      "href": "/orders"
    }
  }
}
~~~

When the order allows cancellation requests, the server can attach a `POST` affordance to the `self` link. HAL-FORMS clients can discover the template and allowed properties. Once the order moves to a non-cancellable state, the affordance is no longer advertised.

When the client submits:

~~~http
POST /orders/42/cancellations
Content-Type: application/json

{
  "reason": "Customer request"
}
~~~

The server must verify ownership, check order state, and validate `reason`. If it creates a cancellation resource, return `201 Created` with `Location`; if it accepts an asynchronous job, return `202 Accepted` with a link to track status.

This design clarifies the cancellation resource and uses HTTP methods appropriate for state-changing actions.

## 13. API Design Scoring Rubric

Use the rubric below for consistent reviews across endpoints. Each category is scored from 0 to 2:

- 0: missing, semantically wrong, or carries severe risk.
- 1: partially present but inconsistent or lacking evidence.
- 2: clear, consistent, and backed by tests or documentation.

| Category | Review focus |
|---|---|
| Resource model and URIs | Clear resources, collections, relationships, and query contract |
| HTTP semantics | Accurate methods, statuses, headers, safe/idempotent behavior |
| Representations | Appropriate DTOs, media types, and content negotiation |
| Hypermedia | Accurate relations, links, templates, and affordances |
| Error handling | Consistent status codes and Problem Details |
| Security | Authentication, object/property/function authorization, resource limits |
| Reliability and performance | Caching, ETag, pagination, retries, queries, and payload sizes |
| Evolution and testing | Compatibility, versioning, contract tests, and documentation |

The maximum score is 16. You can use this internal interpretation guide:

| Total score | Reference assessment |
|---|---|
| 0–7 | Core design areas need redesign |
| 8–11 | Usable in limited scope after addressing identified risks |
| 12–14 | Relatively solid design; finish missing items |
| 15–16 | Strong evidence across all review categories |

Scores do not replace risk judgment. A critical authorization flaw, data leak, or side-effecting `GET` must still block release regardless of a high total score.

Each review comment should record:

1. Evidence: endpoint, request/response, code snippet, or test.
2. Impact: affected clients, data, or business flows.
3. Severity: blocker, high, medium, or low per team policy.
4. Recommendation: specific contract or implementation change.
5. Verification: test or acceptance criteria.

## 14. Pull Request Checklist

Use this checklist when reviewing a new API or changes to an existing API.

### Resources and HTTP

- [ ] Resources accurately reflect business concepts.
- [ ] URIs do not depend on internal table or package names.
- [ ] Query parameters have clear meanings and limits.
- [ ] `GET` does not mutate business state.
- [ ] `POST`, `PUT`, `PATCH`, and `DELETE` follow HTTP semantics.
- [ ] Status codes reflect actual outcomes.
- [ ] Resource creation includes `Location` when appropriate.
- [ ] Retries and idempotency are designed for operations that need them.

### Representations and Hypermedia

- [ ] Responses do not expose entity internals or sensitive data.
- [ ] `Accept` and `Content-Type` are handled consistently.
- [ ] The `self` link points to the right resource.
- [ ] Relations accurately reflect target semantics.
- [ ] URI templates advertise only supported variables.
- [ ] Affordances accurately reflect method, target, and inputs.
- [ ] State-dependent actions are advertised conditionally.
- [ ] The server re-checks permissions and state upon receiving requests.

### Errors, Security, and Operations

- [ ] Status codes and Problem Details follow a consistent structure.
- [ ] Authorization is enforced at object, property, and function levels.
- [ ] Request DTOs prevent unintended mass assignment.
- [ ] Payload, pagination, query, and rate limits are enforced.
- [ ] Cache policies, `ETag`, and `Vary` are configured properly.
- [ ] Errors never leak stack traces or secrets.
- [ ] Forwarded headers are trusted only from controlled proxies.

### Evolution and Tests

- [ ] Response, query, and link changes are assessed for compatibility.
- [ ] Custom relations maintain stable URIs and semantics.
- [ ] Contract tests verify status, media types, payloads, and links.
- [ ] Tests cover state transitions and authorization.
- [ ] Tests cover errors, conditional requests, and cache headers where needed.
- [ ] Request/response and workflow documentation is updated.

## 15. Conclusion

Reviewing an API design requires examining the contract from both the client and operational perspectives: whether resources are modeled clearly, HTTP methods and status codes are semantically sound, representations are stable, hypermedia helps discover workflows, errors are machine-readable, and security is enforced on the server.

In Spring HATEOAS, `RepresentationModel`, `EntityModel`, `CollectionModel`, `WebMvcLinkBuilder`, and affordances help build hypermedia contracts. Reviews must confirm that links and templates accurately reflect endpoints, state, and inputs—while never treating omitted links as authorization. Combining contract tests, Problem Details, conditional requests, cache policies, and compatibility discipline lets teams catch client-hostile designs before an API ships.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/): representation models, link relations, URI templates, controller link builders, affordances, HAL, HAL-FORMS, and Problem Details.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): method semantics, safe/idempotent methods, status codes, content negotiation, and conditional requests.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): machine-readable `application/problem+json` error format.
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html): link relations and link attributes.
- [OWASP API Security Top 10](https://owasp.org/www-project-api-security/): risk categories such as broken object/property/function authorization, unrestricted resource consumption, and SSRF.
- [Spring Framework — Web MVC](https://docs.spring.io/spring-framework/reference/web/webmvc.html): request mapping, request handling, and response handling foundations in Spring MVC.
