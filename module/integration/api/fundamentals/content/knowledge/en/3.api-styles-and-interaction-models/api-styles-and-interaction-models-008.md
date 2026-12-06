# Uniform Interface, Resource Representations, and the Role of Hypermedia Links

## 1. Viewing an API as an Interaction Contract

Suppose a customer-support application needs to track an order. Right after creation, users can view details, pay, or cancel within an allowed window. Once the order is handed to a carrier, the cancel option may disappear; once delivered, users may request after-sales support. If the application assembles URLs itself and infers valid actions solely from a `status` field, the two sides easily drift out of sync whenever the workflow changes.

The **uniform interface** is a central architectural constraint of REST: components communicate through consistent conventions for resources, representations, messages, and state transitions. **Hypermedia** enables responses to include links or action descriptors so clients discover valid next steps in the current context.

This lesson belongs to the **API Styles and Interaction Models** chapter of `INTEGRATION_API_FUNDAMENTALS`. When designing an API as a communication contract between systems, you must specify not only JSON shapes, but also resource addressing, HTTP method semantics, errors, security, caching, versioning, and inter-system coupling.

After this lesson, you will be able to:

- Explain the four components of REST's *uniform interface* constraint.
- Distinguish **resource**, **resource state**, **representation**, and **application state**.
- Design responses containing hypermedia links and controls expressing next steps.
- Evaluate hypermedia links for compatibility, performance, security, and reliability.
- Recognize when an HTTP API uses resources and methods well without implementing REST's full hypermedia navigation model.

## 2. Four Components of the Uniform Interface

In Roy Fielding's REST model, the *uniform interface* comprises four sub-constraints. They reinforce one another; using JSON and noun URLs alone is insufficient to claim full compliance with all REST constraints.

| Sub-Constraint | Design Meaning | API Evaluation Question |
|---|---|---|
| **Identification of resources in requests** | Clients use resource identifiers, typically URIs, to name the target entity. | Does the URL clearly identify a resource rather than an internal function name? |
| **Manipulation of resources through representations** | Clients receive representations containing contract-defined information to understand and propose state changes when allowed. | Are representations, fields, and modification rules documented clearly? |
| **Self-descriptive messages** | Messages carry enough protocol semantics and metadata for receivers to interpret them per contract. | Are methods, statuses, media types, caching, preconditions, and relations clear? |
| **Hypermedia as the engine of application state (HATEOAS)** | Next interaction states are guided by links/actions in the current representation. | Do clients learn next steps from responses or assemble every URL from hardcoded workflow rules? |

REST also includes client–server, stateless, cacheable, layered system, and optional *code-on-demand*. This lesson focuses on the uniform interface and the role of representations and hypermedia; using HTTP does not automatically satisfy the other constraints.

### 2.1. Resource Identification: Naming "What"

A resource is a service-published concept that can be identified: a product, an order, an order collection, a cancellation request, or a report. Resources do not have to map one-to-one with database tables or rows.

```http
GET /v1/orders/o_204 HTTP/1.1
Host: api.example.test
Accept: application/json
```

`/v1/orders/o_204` identifies a single order. `GET` requests a representation of that order; `POST` to `/v1/orders/o_204/cancellation-requests` can express creating **a cancellation request**. The HTTP method provides operation semantics, while the URI names the target.

Path naming alone does not determine sound design. Still, using stable, meaningful resources helps avoid HTTP endpoints like `GET /runCancelOrder?id=204` that cause write side effects even though GET is defined as safe.

### 2.2. Manipulation Through Representations: Exchanging Meaningful Content

The client does not need to know which table OMS uses to store orders. It receives a representation and uses the published contract to request changes:

```http
GET /v1/orders/o_204 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "o_204",
  "status": "CONFIRMED",
  "totalAmount": 350000,
  "currency": "VND"
}
```

The representation informs the client of current state and values at read time. To request a valid change, the client uses the method, path, and payload permitted by the contract. **Never assume a field appearing in JSON means the client is allowed to edit it.** For example, `totalAmount` is usually computed by the order system and protected by business rules.

### 2.3. Self-Descriptive Messages: Understanding Communication Semantics

A response carries `HTTP/1.1 200 OK`, `Content-Type: application/json`, `ETag`, `Cache-Control`, and JSON content. Status, media type, and headers tell the receiver how to interpret, revalidate, or cache the representation. When an action is rejected, the status and error schema are also part of the contract.

A message with valid JSON that lacks clear conventions for field types, `status` meanings, or action links still lacks enough information for durable integration. Self-descriptiveness relies on HTTP semantics, media types, link relations, and published definitions—business rules do not magically appear from JSON key names.

### 2.4. Hypermedia Drives Application State

Clients receive representations alongside **available controls** (*hypermedia controls*): links to related resources, pagination links, or action descriptors for requesting state changes. These represent valid navigation options at the current moment, letting the server supply paths instead of forcing clients to guess every endpoint.

For example, an order within its cancellation window can advertise a cancellation action. Once shipped, the server stops advertising that action. Even so, **the server must enforce permissions and business preconditions whenever a command arrives**: including or omitting a link never replaces security checks, since state can change between requests.

## 3. Resources, Representations, and State: Three Distinct Concepts

### 3.1. One Resource Can Have Multiple Representations

A **resource** is the conceptual entity identified by the API. A **representation** is the content and metadata transferred to describe the current or intended state of that resource in a given context. JSON, XML, HTML, or a document format can all be representations of the same resource.

For `/v1/products/p_204`:

```http
GET /v1/products/p_204 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"id":"p_204","name":"Insulated Flask","price":249000}
```

Another client might send `Accept: text/html`; if supported, the server returns HTML for the **same resource**. If the server cannot produce an acceptable representation, it may respond with `406 Not Acceptable` depending on content-negotiation rules.

`Accept` states preferred formats; `Content-Type` declares the transmitted format; `Vary: Accept` helps caches distinguish variants by client preference. Do not confuse the URI with raw JSON bytes: the resource continues to exist even as JSON and HTML differ or representation versions evolve.

### 3.2. Resource State Differs from Application State

**Resource state** consists of facts managed by the server, such as `order.status = CONFIRMED`. **Application state** is the client's current position in an interaction flow: viewing an order list, inspecting an order, proceeding to payment, viewing shipping, submitting cancellation, or reading results.

```mermaid
flowchart LR
    A[Client viewing order list] -->|order link| B[Client viewing order o_204]
    B -->|payment link| C[Client viewing payment details]
    B -->|request-cancellation action| D[Client tracking cancellation request]
    D -->|order link| B
```

The client does not have to embed the entire URL map in source code: returned representations point to related resources and valid next steps. That does not mean the server owns UI state, nor that the app can act without understanding domain meaning. The client still handles rendering, choosing steps, and confirming user intent.

### 3.3. Stable Identifiers with Time-Varying Representations

A stable URI like `/v1/orders/o_204` might return `CONFIRMED` today and `SHIPPED` tomorrow. Clients should expect data versions to change even when the URI remains fixed. If the system exposes `ETag`, clients can use `If-None-Match` to check whether a representation changed per HTTP rules.

Fields such as `id`, `status`, `createdAt`, and `updatedAt` must specify types, time zones, units, and optionality. When evolving schemas, adding optional fields is generally more compatible than changing existing field meanings; still, changing **relationships or workflows** can affect clients even when the JSON schema stays unchanged.

## 4. Hypermedia: Links, Relations, and Actions

To guide interactions, responses must give clients not only target URLs, but also **the relation of each target to the current resource**, and—for state changes—how to submit the action.

### 4.1. Links Point to Related Resources

An order list can return `self`, `next`, `prev`, and per-order links. In HTTP, link relations can also appear in the `Link` header per RFC 8288:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </v1/orders?cursor=c_2>; rel="next"
Link: </v1/orders>; rel="self"

{
  "items": [
    {"id": "o_204", "status": "CONFIRMED"},
    {"id": "o_205", "status": "SHIPPED"}
  ]
}
```

`rel="next"` points to the next page in the result set. Clients follow the supplied URL instead of guessing cursors by incrementing page numbers. Common relations like `self`, `next`, and `prev` have standardized meanings; for domain-specific relations, define clear relation identifiers—such as a descriptive URI—rather than vague strings like `doIt`.

Links may also live inside JSON, depending on the published media type or API profile. For example, [HAL](https://stateless.group/hal_specification.html) uses `_links` for relations and `_embedded` for related resources. A hypermedia format establishes formal rules for interpreting links; **merely adding a `links` key to plain JSON does not automatically achieve universal interoperability** unless relation meanings are documented.

### 4.2. Actions Invite Operations Under the Contract

A bare URL does not tell a client whether to send POST, PATCH, or DELETE, which content type to use, or which fields are required. Some hypermedia formats include action descriptors (*actions/forms*) specifying name, method, target URL, media type, and input fields.

For illustration, the following uses a **custom JSON schema invented for this example**, not the built-in syntax of HAL, Siren, or a universal JSON standard. Production APIs must publish a full specification or adopt a media type supporting such structures:

```http
GET /v1/orders/o_204 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=0, must-revalidate
ETag: "order-o_204-v4"

{
  "id": "o_204",
  "status": "CONFIRMED",
  "totalAmount": 350000,
  "currency": "VND",
  "_links": {
    "self": {"href": "/v1/orders/o_204"},
    "items": {"href": "/v1/orders/o_204/items"},
    "payment": {"href": "/v1/orders/o_204/payment-summary"}
  },
  "_actions": [
    {
      "name": "request-cancellation",
      "href": "/v1/orders/o_204/cancellation-requests",
      "method": "POST",
      "contentType": "application/json",
      "fields": [
        {"name": "reason", "type": "string", "required": true}
      ]
    }
  ]
}
```

The client can follow `_links.items.href` to view line items, or—when the user chooses to cancel—use the `_actions` descriptor to submit the request. The format and semantics of `request-cancellation`, `reason`, and rejection errors must be documented in the contract. The server should omit actions invalid in the current state, yet **hiding an action is never enough for authorization**. Every incoming POST must still authenticate, authorize, validate, and deduplicate.

### 4.3. State Changes Alter Available Controls

When an order is `CONFIRMED`, the server advertises `request-cancellation`. Once the order becomes `SHIPPED` and policy disallows cancellation, the next GET response may include only `_links.self`, `_links.items`, and `_links.delivery`, with no cancellation action in `_actions`. A clean contract makes clear that available controls depend on **current state and caller permissions**.

Suppose the client received the cancel action, and the order transitioned to `SHIPPED` before the POST arrived. The server must re-check preconditions at execution time and may return `409 Conflict` or an appropriate business error. Hypermedia guides choices at read time; it does not freeze state until execution.

## 5. A Complete Interaction Flow: Viewing an Order and Requesting Cancellation

Consider the flow using the illustrative contract in Section 4:

```mermaid
sequenceDiagram
    participant U as User
    participant C as Customer support client
    participant O as Orders API
    U->>C: Open order o_204
    C->>O: GET /v1/orders/o_204
    O-->>C: 200 + order + _links + _actions
    C-->>U: Display order and permitted actions
    U->>C: Choose request cancellation
    C->>O: POST to request-cancellation href
    O-->>C: 202 Accepted + request Location
    C->>O: GET Location
    O-->>C: 200 + cancellation request status
    C-->>U: Display processing result
```

The cancellation request might look like:

```http
POST /v1/orders/o_204/cancellation-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Idempotency-Key: cancel-o_204-req_42

{"reason":"CUSTOMER_REQUEST"}
```

If processed asynchronously, the server can return:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/orders/o_204/cancellation-requests/cr_42

{
  "requestId": "cr_42",
  "status": "PENDING",
  "_links": {
    "self": {"href": "/v1/orders/o_204/cancellation-requests/cr_42"},
    "order": {"href": "/v1/orders/o_204"}
  }
}
```

`202 Accepted` **does not mean the order is cancelled**. The client follows `Location` or `_links.self` to track request status, then re-reads the order via the `order` link when needed. `Idempotency-Key` here is an application-contract example for preventing duplicate creations on POST retries; HTTP does not automatically make POST endpoints support this header. The server must document key scope, lifetime, and mismatched-payload handling.

Compared to returning only `{ "status": "CONFIRMED" }`, the hypermedia version tells the client **related targets and next valid interaction steps** in context. It reduces hardcoded paths and duplicated navigation logic, though the client still must understand cancellation semantics, confirm user intent, and handle errors.

## 6. How Hypermedia Affects Inter-System Coupling

An API might have clients construct `/v1/orders/${id}/cancel` and render a cancel button for every order; whenever the server changes the URL or cancellation rules, client code breaks. When the server advertises links and actions using defined relations, clients learn **target URLs from responses** and display only actions permitted under the contract.

Still, hypermedia **does not eliminate all coupling**. Clients still depend on media types, link relations, field data types, methods, security policies, and status semantics. If the server silently redefines `request-cancellation` to mean "instant irreversible cancel" without updating the contract, compatibility still breaks even if the link stays identical. A generic client cannot infer arbitrary business rules from ad-hoc JSON keys.

Common trade-offs:

| Design Approach | Strengths | Limitations |
|---|---|---|
| Clients build URLs from static docs | Simple to implement; suits small, stable endpoint sets | Coupled to URI structure; often duplicates navigation logic in clients |
| Server returns relation links (`self`, `next`, `items`) | Reduces hardcoded paths; simplifies pagination and related lookups | Clients must understand relations and media types; schemas still required |
| Server returns both links and action/form descriptors | Expresses state- and permission-aware actions at read time; supports evolving flows | Higher complexity in design, documentation, testing, and client generation |
| HTTP API organized as RPC actions | Often intuitive for specific business commands | To gain uniform-interface benefits, resource and protocol semantics need careful thought |

REST is an architectural style, not a universal grading rubric for every integration. In systems with short flows, dedicated clients, and stable contracts, an HTTP API with clean resources/methods and minimal hypermedia may be the pragmatic choice. Describe a design's real properties and limits accurately instead of claiming every HTTP JSON API implements HATEOAS.

## 7. Media Types, Link Relations, and How Clients Interpret Controls

Hypermedia needs a **shared vocabulary**. A raw URL string does not explain whether it leads to details, the next page, job status, or a cancellation action. At minimum, the contract must define relations, data types, handling rules, permissions, and missing-field behavior.

### 7.1. Common Ways to Represent Hypermedia

| Representation Style | Typical Example | Notes |
|---|---|---|
| HTTP `Link` header | `Link: </v1/orders?cursor=c_2>; rel="next"` | Standardized by Web Linking RFC 8288; clients must understand the `next` relation |
| HAL | `application/hal+json`, `_links`/`_embedded` fields | Useful for resources and links; basic HAL does not fully describe POST/PATCH forms |
| Siren | `application/vnd.siren+json`, `links`, `actions` | Describes actions with methods, targets, fields, and content types |
| JSON:API | `application/vnd.api+json`, `links`, `relationships`, `data` | Prescribes resource and relationship conventions; follow JSON:API consistently rather than mixing formats arbitrarily |
| Custom JSON profile | `_links`, `_actions` as in this lesson | Must be documented for independent clients; invented keys are not an interoperability standard |

Never mash together fields from HAL, Siren, and JSON:API randomly and claim conformance to all three. Each media type brings structural and semantic rules. If you adopt a standard, validate responses against it; if you define a custom profile, document it thoroughly enough for independent teams to implement.

### 7.2. Link Relations Are More Stable Than Path Names

A client wanting the next page looks for the `next` relation and follows the provided URI. It does not care whether that URI is `?cursor=abc`, `/pages/2`, or routed through another gateway. What must stay stable is the meaning of `next` and access security on the target.

For domain-specific relations, you can use a relation URI—for example `https://api.example.test/rels/cancellation-request` in contract docs. A relation URI does not have to be a callable endpoint; clients must distinguish a **relation identifier** from a **target `href`**. Relations should retain stable meanings, document input/output expectations, and never change semantics silently.

### 7.3. URI Templates and Base URLs

Depending on the agreed format, a server may return concrete links like `/v1/orders/o_204/items` or URI templates like `/v1/orders{?status,cursor}`. Clients must expand templates strictly according to the format/contract rather than concatenating strings arbitrarily and breaking encoding. If a server returns absolute URLs or links to another host, clients must enforce an allowlist of permitted origins before attaching credentials or invoking actions.

## 8. Self-Descriptiveness Must Align with HTTP Semantics

Hypermedia builds on top of the protocol. Methods and status codes must accurately reflect what happened; a clear action name cannot fix misused HTTP methods.

### 8.1. HTTP Methods Have Distinct Meanings

| Method | Typical HTTP Meaning | Relationship to Hypermedia |
|---|---|---|
| GET | Retrieve representation; safe and idempotent | Links to read resources, lists, and task status |
| HEAD | Metadata equivalent to GET without a response body | Checking validators, size, and media type when supported |
| POST | Ask target resource to process payload per its semantics | Forms/actions creating requests or triggering business tasks; requires duplicate rules |
| PUT | Create or replace target resource state per PUT semantics; idempotent | Action replacing full representation when supported by the API |
| PATCH | Apply partial modification using a defined patch document | Partial-update action; not guaranteed idempotent by HTTP defaults |
| DELETE | Request removal of target resource association; idempotent | Delete action when business rules and permissions permit |

Never use `GET /orders/o_204/cancel` to trigger cancellation merely because it is convenient as a plain link. GET is safe and may be prefetched, cached, crawled, or probed by monitors. State-changing actions must use appropriate methods, targets, and business rules.

### 8.2. Statuses and Headers Are Part of the Contract

An API should define status codes and error behavior by context:

- `200 OK` when returning a representation; `201 Created` when creating a resource, optionally with `Location`.
- `202 Accepted` when accepted for deferred processing, paired with status tracking.
- `304 Not Modified` when conditional request matches an unchanged representation; carries no body.
- `400 Bad Request` for invalid input; `401 Unauthorized` for missing/invalid auth; `403 Forbidden` when disallowed.
- `404 Not Found` when absent or intentionally concealed; `409 Conflict` when current state disallows the operation.
- `429 Too Many Requests` when rate-limited; `503 Service Unavailable` when temporarily unable to serve, optionally with `Retry-After`.

For error bodies, `application/problem+json` per RFC 9457 works well:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "Order o_204 is already shipped"
}
```

Error types and codes must be stable and exclude unnecessary sensitive internals. Upon receiving `409`, a client can re-GET the resource to refresh its available actions rather than blindly resending the cancel request. Retrying `POST` after a timeout requires explicit idempotency rules; **no action URL guarantees "execute at most once" on its own**.

## 9. Caching, Security, and Link Consistency

### 9.1. Hypermedia Controls Can Change Over Time

If an order representation is cached for several minutes while the order transitions to `SHIPPED`, a client could still see the cancel action in its stale response. Choose cache policies matching data sensitivity and volatility: e.g., `Cache-Control: private, max-age=0, must-revalidate` when private caches must revalidate, or `no-store` for sensitive responses that must not be stored.

`ETag` and conditional GET (`If-None-Match`) aid efficient revalidation; `Vary` separates header-dependent variants. Even with cache controls, clients must tolerate **state changing between read and write**. The server revalidates preconditions when executing actions and rejects stale attempts per contract status codes.

### 9.2. Links Can Leak Information and Target Unintended Destinations

Presence of `payment`, `refund`, or `review` paths can reveal whether a resource exists or which workflows are active. Servers should only expose links/metadata consistent with caller permissions and purpose. Still, **missing a link does not prove lack of permission, and seeing a link does not grant permission**. Every target endpoint must authenticate and authorize independently.

Integration clients should never blindly execute every action returned by a server. Especially for links pointing to different hostnames, validate origins, send credentials only to permitted hosts, and guard against arbitrary links targeting internal addresses or leaking tokens. Execute state-changing actions only upon valid user or authorized system intent.

### 9.3. Hypermedia Does Not Replace Reliability Contracts

When a network timeout occurs, the client does not know whether a POST created the cancellation request. Following `Location`/`self` helps inspect status, but requires stable identifiers and duplicate protection. A robust integration also specifies timeouts, backoff/jitter, rate limiting, logs/tracing with correlation IDs, and retryable error rules.

If a read model syncs asynchronously from other domains, document freshness expectations wherever business decisions depend on it. A `payment-summary` link does not guarantee instant consistency with Payments; define when the authoritative payment source must be queried.

## 10. Versioning and Compatibility as the API Evolves

Hypermedia decouples clients from **specific URL shapes**, while still leaving core contracts that must stay stable:

1. **Relation semantics:** `next` still means next page; `request-cancellation` still requests cancellation under published rules.
2. **Media type and control layout:** never silently change `_actions` from an array to an object if clients depend on the old schema.
3. **Method and payload:** a POST creating a cancellation request cannot quietly turn into a DELETE on the order without compatibility management.
4. **States and errors:** standardize behavior when an action becomes invalid; document new fields and enum values under compatibility policies.
5. **Access control:** if a link moves to another service, design authorization and token-audience policies securely.

An API may use `/v1` in URIs, versioned media types, or other contract-management strategies. Avoid bumping URIs for minor compatible additions; conversely, keeping the same URI while changing relation semantics is a breaking change.

When adding features, servers may introduce new links/actions that older clients ignore if the contract allows extensions. **Ignoring unrecognized fields** must be documented explicitly; clients should never assume every newly appearing action is safe to invoke automatically. Run producer–consumer contract tests covering absent actions, conflict errors, pagination, and permission changes.

## 11. Deciding How Much Hypermedia to Use in Integration APIs

Choose based on actual needs rather than chasing the "RESTful" label.

| Scenario | Practical Approach | Rationale |
|---|---|---|
| Large lists with cursor pagination | Return `next`/`prev` as links | Prevents clients from synthesizing cursors or coupling to pagination internals |
| Order workflows with many states | Consider state- and permission-driven actions | Clients see advertised next steps without duplicating complex transition logic |
| Internal app with few endpoints deployed together | Fixed HTTP endpoints and schemas may suffice | Hypermedia tooling/maintenance may outweigh benefits when flows are tiny and static |
| Public API serving many independent clients | Consider standardized media types and link relations | Reduces URL coupling and creates an extensible contract |
| Cross-domain operations requiring strong transactional guarantees | Explicit commands with status, idempotency, and reconciliation | Hypermedia guides interaction; it does not solve distributed consistency alone |
| Event-driven or streaming protocols | Dedicated event/stream contracts, optionally linking to read APIs | Events and HTTP hypermedia serve different interaction models |

Even in simple APIs, adding `self` and `next` adds immediate clarity. For complex workflows, structured action descriptors become valuable, though they demand consistent media types and tooling. If clients still hard-code every rule from `status` because actions lack sufficient detail, reassess whether your hypermedia investment is paying off.

### Contract Review Checklist

- **Resources:** are URIs meaningful and stable without exposing internal database layouts as part of the contract?
- **Representations:** are JSON/schemas, units, types, required fields, and content negotiation clear?
- **Messages:** do methods, statuses, media types, caching, ETags, error codes, and `Location` follow HTTP semantics?
- **Navigation:** are `self`, `next`, related resource links, and actions clearly specified?
- **Permissions:** do links/actions reflect caller context while target endpoints still authorize independently?
- **Evolution:** how do clients handle missing links, stale actions, new versions, and schema extensions?
- **Operations:** are timeouts, retries, idempotency, freshness, and observability properly defined?

## 12. Case Exercise: Refund Request Management API

An integration team designed three endpoints:

```text
GET  /v1/refunds/r_501
GET  /v1/refunds/r_501/approve
GET  /v1/refunds?page=3
```

The read response for a refund request looks like:

```json
{
  "id": "r_501",
  "status": "PENDING_REVIEW",
  "amount": 150000,
  "currency": "VND"
}
```

**Requirements:** Reviewers may approve when status is `PENDING_REVIEW`; regular viewers may only read. Lists use server-issued cursors, and approval workflows may change in the future.

**Questions:**

1. What is wrong with `GET /v1/refunds/r_501/approve`? Propose an alternative contract.
2. Which hypermedia controls should the response add so reviewers and viewers are guided appropriately?
3. For cursor-paginated lists, how should `next` be designed so clients do not guess the next page?
4. If a reviewer sees the "Approve" button, but another reviewer approves first, how should the server respond?
5. Does a response with `application/json` and custom `_links`/`_actions` fields automatically conform to HAL or Siren?

**Suggested Answers:**

- **(1)** Approval changes business state and must not use GET. Model it as `POST /v1/refunds/r_501/approval-requests` or another published POST action; define permissions, outcomes, and idempotency in the contract. New multi-level approval policies can later fit cleanly without breaking GET semantics.
- **(2)** For viewers, return `self` and permitted read links; for reviewers in valid states, include an action `request-approval` with `href`, POST method, and payload fields. The server still enforces authorization and state on POST.
- **(3)** Return a `next` relation with a server-provided URL, such as `/v1/refunds?cursor=c_abc`; clients follow the provided link instead of calculating `page=4`.
- **(4)** Return a conflict error or suitable business status (`409 Conflict` is a good option) so the client can re-GET the updated state; if using optimistic locking, define an appropriate validator/precondition.
- **(5)** No. Custom fields require documented schemas and semantics; using HAL or Siren requires conforming strictly to their media types and format rules.

Extension exercise: write an updated JSON response for `status = APPROVED` removing the approval action, adding a receipt link, and noting which fields require user-permission protection. Then build a test checklist covering disappeared links, representation version changes, and repeated POST calls.

## 13. Takeaways

The **uniform interface** lets components communicate through shared conventions for resource identification, manipulation via representations, self-descriptive messages, and hypermedia. A **resource** is an identifiable concept; a **representation** is the exchanged content and metadata; **hypermedia** provides links and controls allowing clients to discover valid interactions from current state.

Hypermedia reduces coupling to specific URL structures and hardcoded navigation flows, yet never replaces business semantics, authentication, authorization, validation, caching, retries, or versioning. For integration APIs, select a pragmatic level of hypermedia, document media types/relations/actions unambiguously, and test both state transitions and failure paths.

**References:** Roy T. Fielding, [*Architectural Styles and the Design of Network-based Software Architectures*, Chapter 5](https://www.ics.uci.edu/~fielding/pubs/dissertation/rest_arch_style.htm) (REST constraints); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (methods, statuses, representations); [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288) (links/relations); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457); [IANA Link Relation Types](https://www.iana.org/assignments/link-relations/link-relations.xhtml).
