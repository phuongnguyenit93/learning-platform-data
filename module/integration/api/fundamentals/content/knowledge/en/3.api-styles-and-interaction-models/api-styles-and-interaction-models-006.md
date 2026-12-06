# REST as an Architectural Style and the Limits of the "RESTful" Label

## 1. Why Understand REST Before Designing APIs?

In integration projects, people often say, "The system already has a REST API—just call the URL and send JSON." While that paints a familiar HTTP picture, it is **not enough to understand the architecture, usage rules, or compatibility guarantees** of the API. Two services both labeled "RESTful" can differ dramatically: one leverages HTTP status codes, caching, and navigation links; the other exposes a single `POST /api` endpoint taking a function name in the body.

**REST** (*Representational State Transfer*) is an **architectural style** described by Roy Fielding in his 2000 dissertation. REST defines **architectural constraints** on how components in a distributed system interact. Its goal is to achieve properties such as scalability, independent component evolution, visibility, and evolvability. REST **is not** a new protocol, a programming library, the JSON format, or a rule forcing every URL to use nouns.

In the **INTEGRATION_API_FUNDAMENTALS** module, the key is viewing an API as a **communication contract between systems**: request–response behavior, data schemas, HTTP semantics, errors, security, reliability, performance, and compatibility must all be designed together. REST can help structure that contract, but slapping on a "RESTful" label does not prove those commitments are clear.

After this lesson, you will be able to:

1. Explain the core constraints that make up the REST style.
2. Distinguish **resource**, **representation**, and **HTTP operations**.
3. Explain why the **uniform interface**—especially **hypermedia**—is the centerpiece most often omitted when an API is called RESTful.
4. Recognize the limits of the "RESTful" label and evaluate an HTTP API design against real integration needs.

## 2. REST Is a Set of Architectural Constraints

REST is formed by combining the constraints below. Each constraint shapes how loosely coupled clients, servers, and intermediaries remain.

| Constraint | Meaning | Intended Benefits and Caveats |
| --- | --- | --- |
| **Client–server** | Separates UI/caller concerns from data management and business processing | Both sides evolve more independently; still requires a stable contract |
| **Stateless** | Every request contains enough context for the server to understand and process it without relying on client session state from prior requests | Easier horizontal scaling across instances; clients must supply auth context, parameters, etc. as needed |
| **Cache** | Responses must indicate whether they may be stored and reused under caching semantics | Reduces latency and load; requires careful control of freshness and sensitive data |
| **Uniform interface** | Components interact through a consistent interface defined by four sub-constraints | Improves understandability and substitutability; reduces coupling to internal implementation |
| **Layered system** | Clients interact through layers without needing to know what lies behind them | Allows adding gateways, proxies, caches, or security layers |
| **Code-on-demand** *(optional)* | Servers may supply executable code to extend client behavior when suitable | Can extend client capabilities; not required for REST APIs |

**Key distinction:** a system using HTTP and JSON may still apply only a subset of these constraints. Evaluating each constraint individually is far more accurate than declaring an API "REST" or "not REST" based solely on its URLs.

### 2.1. Client–Server: Clear Separation of Responsibilities

For instance, an order service owns order-creation and state-transition rules; a sales application decides how to present data to users. The caller relies on the **external contract** without needing to know whether the server uses SQL, NoSQL, or downstream services.

Separating responsibilities allows teams to deploy independently, but it **does not** allow providers to arbitrarily rename fields, alter status meanings, change error codes, or shift security policies. Those exact boundaries form the contract that must stay stable.

### 2.2. Stateless: The Server Still Stores Business Data and State

A common misconception is "REST must have no state." In reality, **stateless refers to conversational session state between client and server**: the current request must not depend on the server remembering an implicit interaction step from a previous client request.

An example that clashes with statelessness:

~~~text
Request 1: POST /start-checkout   -> server stores "active cart" only in session
Request 2: POST /confirm         -> server must recall Request 1 from that session
~~~

A more distributable alternative:

~~~text
POST /checkouts
  -> Creates a checkout resource, returns /checkouts/chk-51

POST /checkouts/chk-51/confirmations
  -> Request explicitly identifies the target resource and carries required credentials
~~~

The server **still stores** orders, checkouts, tokens, and durable business data. The stateless constraint does not forbid persistence, does not mandate JWTs, and does not mean users must re-enter credentials manually on every action. The core requirement is that the server can interpret each request from the request itself and managed resource state, rather than hidden conversational state tied to whichever server handled the previous call.

### 2.3. Cache: Responses Must Have Explicit Caching Semantics

HTTP provides caching mechanisms for suitable responses, yet REST **does not mean every GET is cached forever**. The server must advertise rules via headers such as `Cache-Control`, `ETag`, and `Last-Modified`, and clients or intermediate caches must honor HTTP caching semantics.

Example of a public resource response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-catalog-v8"

{
  "version": 8,
  "products": [
    { "id": "p-1", "name": "Notebook" }
  ]
}
~~~

`public, max-age=60` permits eligible caches to reuse the response for 60 seconds under applicable rules. For personal or access-controlled data, explicitly choose `private` or `no-store`; never copy public cache directives blindly. Responses to requests with `Authorization` are also subject to special restrictions on shared caches.

Caching improves performance and resilience, but policies that overlook freshness or access control can serve stale data or leak sensitive information.

### 2.4. Layered System and Code-on-Demand

A request may travel through **CDN → API gateway → order service → inventory service**. The caller uses the published API contract without needing to know the internal layers. However, each layer can affect authentication, timeouts, headers, caching, and error formatting; externally observable behavior must be aligned.

REST includes **code-on-demand** as an **optional** constraint—for example, sending executable scripts to a browser. For B2B or system-to-system integration APIs, this capability is rarely relevant. Omitting code-on-demand does not disqualify a design from REST.

## 3. Uniform Interface: The Core Most Often Simplified Away

A defining contribution of REST is the **uniform interface**: instead of inventing bespoke command protocols per service, components share one generic interaction model. In Fielding's formulation, the uniform interface has **four sub-constraints**:

1. **Identification of resources:** identifying resources via URIs or an appropriate naming mechanism.
2. **Manipulation of resources through representations:** clients receive and send representations to inspect or request changes to resource state.
3. **Self-descriptive messages:** each message contains enough information for components to interpret it under interface and media-type semantics.
4. **Hypermedia as the engine of application state (HATEOAS):** the client's application state is driven by controls and links embedded in server representations.

An API using `GET`/`POST` properly and returning JSON may already leverage HTTP well, yet that **does not prove** it fulfills REST's full uniform interface—especially when clients must assemble every URL and workflow step from static documentation.

### 3.1. Resource vs. Representation of a Resource

A **resource** is an identified concept: order `ord-501`, the orders collection, a refund request, or job status. A **representation** is data describing the state of a resource at a moment in time—typically JSON, XML, HTML, or another media type.

Example:

~~~http
GET /v1/orders/ord-501 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-501-v3"
Cache-Control: private, no-store

{
  "id": "ord-501",
  "status": "CONFIRMED",
  "total": {
    "amount": 250000,
    "currency": "VND"
  }
}
~~~

The URI identifies **the order**; the JSON is **one representation** of that order. Fields in the body do not have to expose every attribute stored on the server. The API can serve alternative representations via content negotiation, provided the contract defines the semantics of each.

**Content-Type** declares the format of the actual payload; **Accept** tells the server which formats the client can accept. Business fields like `status` and `amount` still need explicit schemas and definitions: returning valid JSON alone does not ensure shared business semantics.

### 3.2. URIs Identify Resources, Not Necessarily Database Tables

A design might use:

| Illustrative URI | Identified Resource or Collection |
| --- | --- |
| `/v1/orders` | Order collection |
| `/v1/orders/ord-501` | Order `ord-501` |
| `/v1/orders/ord-501/items` | Line items of the order |
| `/v1/orders?status=CONFIRMED` | Filtered collection representation |
| `/v1/orders/ord-501/cancellation-requests` | Collection of cancellation requests for the order, if modeled that way |

A resource can represent a computation or workflow, with no requirement for a one-to-one mapping to database tables. Query parameters can specify filters or collection views; document conventions clearly. Clean URI naming is helpful, yet **pretty URIs are a practical convention, not the definition of REST**.

### 3.3. HTTP Methods Express Operation Semantics

When building REST over HTTP, leverage HTTP's built-in semantics rather than redefining every operation inside a JSON body:

| Method | Common Meaning | Safe / Idempotent per HTTP |
| --- | --- | --- |
| `GET` | Retrieve a resource representation | Safe, idempotent |
| `HEAD` | Retrieve metadata equivalent to GET, without a response body | Safe, idempotent |
| `POST` | Submit content to be processed by the target resource per its semantics | Not idempotent by default |
| `PUT` | Create or replace the target resource's state using the provided representation | Idempotent |
| `PATCH` | Apply a set of partial modifications | Not idempotent by default |
| `DELETE` | Request removal of the association between the target resource and its current functionality | Idempotent |

**Safe** means the client is not requesting a business-significant state change; server logging or metrics do not violate safety. **Idempotent** describes the **intended effect** of multiple identical requests, not whether responses return the exact same status code or body.

For instance, the first `DELETE /v1/orders/ord-501/draft` might return 204, and the second might return 404. Because the desired target state ("the draft no longer exists") still holds, the operation remains idempotent. Conversely, `POST /v1/payments` can create a new payment on every call unless the API defines duplicate protection in the contract.

### 3.4. Self-Descriptive Messages Are More Than a JSON Body

An HTTP message also carries:

- **Method, target, and status:** communication outcome at the HTTP layer.
- **Media type:** `Content-Type` for interpreting the representation; `Accept` for content negotiation.
- **Caching/conditions:** `Cache-Control`, `ETag`, `If-None-Match`, `If-Match`.
- **Access and error control:** `Authorization`, `WWW-Authenticate`, `Retry-After`, `Allow` where appropriate.
- **Hypermedia links/controls** in the media type or `Link` headers using defined relations.

`Content-Type: application/json` only specifies JSON syntax; the client still needs a contract for field structure and meaning. With specialized media types or well-defined *profiles*, clients can also understand controls embedded in the representation. Thus "self-descriptive" does not mean "arbitrary JSON explains the whole business domain on its own."

## 4. HATEOAS: Server Guides the Next Interaction Step

**HATEOAS** (*Hypermedia as the Engine of Application State*) is typically the most neglected part of REST. The idea is that clients receive **links and controls** in responses to learn which next steps are valid or meaningful, rather than hard-coding every workflow and assembling URLs in client code.

For example, the server returns a `CONFIRMED` order along with currently valid actions:

~~~http
HTTP/1.1 200 OK
Content-Type: application/vnd.example.order+json

{
  "id": "ord-501",
  "status": "CONFIRMED",
  "links": [
    {
      "rel": "self",
      "href": "/v1/orders/ord-501",
      "method": "GET"
    },
    {
      "rel": "request-cancellation",
      "href": "/v1/orders/ord-501/cancellation-requests",
      "method": "POST",
      "contentType": "application/json"
    }
  ]
}
~~~

**This is an illustrative custom hypermedia convention**, not a mandatory `links` structure or `method` property required by all REST APIs. For clients to process it, the API must publish a media type or specification defining `rel`, `href`, `method`, and each action's request schema. Alternatively, adopt a published hypermedia format or profile instead of inventing one.

Once the order transitions to `SHIPPED` and policy forbids cancellation, the server can **omit the `request-cancellation` control from the representation**. The client is guided by current state, avoiding assumptions tied to hard-coded URLs.

However, **omitting a link does not replace authorization checks**. Any client can still send a request directly to a URL; the server must still enforce authentication, authorization, and business rules.

### 4.1. What Hypermedia Offers—and Its Limits

Hypermedia is valuable when:

- Workflows vary by state: payment, cancellation, approval, refunds.
- Clients want to discover the next step from responses instead of hard-coding numerous URLs.
- The system wants to relocate resource paths while keeping published **link relations** and semantics stable.

To work, both server and client must understand the **media type**, **link relations**, request payloads, and action semantics. Hypermedia does not magically enable an uninformed client to understand an unfamiliar domain. Breaking changes to relation semantics or business policies will still break clients.

### 4.2. Are JSON and GET/POST Already HATEOAS?

No. The following response only returns raw data:

~~~json
{
  "id": "ord-501",
  "status": "CONFIRMED"
}
~~~

The client might consult documentation to construct `/v1/orders/ord-501/cancel`; that approach can still be practical and easy to operate, yet it **does not exhibit hypermedia driving application state**. To describe the architecture accurately, call it a "resource-oriented HTTP JSON API" or "REST-inspired API" when full REST constraints are not applied.

## 5. Caching and Conditional Requests in a Resource-Oriented API

REST benefits from HTTP caching and conditional requests, especially for repeated reads. Understand two distinct goals:

1. **Avoid re-downloading unchanged data** with `If-None-Match`.
2. **Avoid overwriting someone else's newer update** with `If-Match`.

### 5.1. Conditional GET to Save Bandwidth

On the initial read, the server returns an `ETag`:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-501-v3"
Cache-Control: private, max-age=30

{
  "id": "ord-501",
  "status": "CONFIRMED"
}
~~~

To check whether the data has changed, the client sends:

~~~http
GET /v1/orders/ord-501 HTTP/1.1
If-None-Match: "order-501-v3"
~~~

If the current representation still matches, the server can return **304 Not Modified** with **no response body**. The client reuses its cached representation per HTTP caching rules. If the data changed, the server returns the updated representation and a new `ETag`.

`Cache-Control: private, max-age=30` is an **example policy**, appropriate only when privacy rules allow local caching. For highly sensitive content, `no-store` may be needed instead of storing locally.

### 5.2. Conditional Writes to Prevent Lost Updates

Suppose two staff members both read an order at version `"order-501-v3"`. The first edits it successfully, advancing the ETag to `"order-501-v4"`. The second sends an update based on the stale version:

~~~http
PATCH /v1/orders/ord-501 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-501-v3"

{
  "deliveryNote": "Deliver during business hours"
}
~~~

The server may respond:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/precondition-failed",
  "title": "Resource version has changed",
  "status": 412,
  "detail": "Order has been updated. Please fetch the latest version before editing."
}
~~~

`If-Match` typically uses a **strong ETag** to protect updates. Using `application/merge-patch+json` and `deliveryNote` here only works if the API explicitly supports that PATCH format and checks field-level edit permissions. PATCH **is not considered idempotent by default**, even if a specific value assignment produces no further change when repeated.

Such version checks prevent **lost updates** across concurrent users or apps, though they do not replace server-side transactions, business validation, and conflict handling.

## 6. HTTP Statuses and Errors Are Part of the Contract

A REST-style API typically leverages HTTP statuses to report outcomes; however, returning accurate statuses alone does not mean full REST compliance. Common cases:

| Situation | Typical Status | Meaning for the Client |
| --- | --- | --- |
| Resource read succeeded | **200 OK** | Response carries a representation |
| Resource created | **201 Created** | May include `Location` pointing to the new resource |
| Accepted for later processing | **202 Accepted** | Does not guarantee business completion; requires a way to track status |
| Operation succeeded with no body | **204 No Content** | Do not attempt to parse a JSON body |
| Malformed request syntax | **400 Bad Request** | Fix the request |
| Missing or invalid authentication | **401 Unauthorized** | Authenticate via valid mechanism; HTTP auth requires an appropriate challenge |
| Insufficient permission for resource/action | **403 Forbidden** | Unauthorized; `404` may be used instead to hide resource existence |
| Resource not found | **404 Not Found** | Verify ID, state, or permissions |
| Conflicting business state | **409 Conflict** | Refresh state, change operation, or adjust data |
| Syntactically valid but semantically invalid data | **422 Unprocessable Content** | Fix data constraints per contract |
| `If-Match` condition no longer holds | **412 Precondition Failed** | Re-read representation before updating |
| Rate limit exceeded | **429 Too Many Requests** | Slow down; honor `Retry-After` if present |
| Service temporarily unavailable | **503 Service Unavailable** | Consider safe, bounded retries |

Errors can be represented using **Problem Details** per RFC 9457 with `Content-Type: application/problem+json`, `type`, `title`, `status`, `detail`, and extension fields such as `code` or `requestId` per contract. Integration teams need to distinguish **request errors**, **permission errors**, **business-state errors**, and **system errors**, and know how to respond to each.

Never assume every failure returns a standard JSON error body: a gateway or network failure might not produce the expected format. Clients must handle transport-level failures as well.

## 7. What the "RESTful" Label Helps With—and Its Limits

In practice, "RESTful API" is used broadly to describe **resource-oriented HTTP APIs that use meaningful methods and status codes**. That shorthand is convenient in conversation, yet **it is not a compliance certification you can deduce from a project's label**.

A service is often called RESTful even when it:

- Returns JSON with no **hypermedia** or navigation relations.
- Uses `POST` for every action and passes `action` in the body.
- Uses HTTP methods properly yet returns `200` or `500` for every error.
- Keeps hidden server session state, making subsequent requests depend on earlier ones.
- Omits caching rules, validation, security, retry guidance, or versioning.

Do not conclude "without HATEOAS an API is useless." An HTTP API that does not implement every REST constraint can still be **well-suited to its integration goals** if its contract is clear, behavior is consistent, security is strong, and operational cost is acceptable. The problem arises when "RESTful" is treated as **proof in place of technical evaluation**.

### 7.1. Richardson Maturity Model Is a Discussion Aid, Not a REST Standard

A familiar discussion framework is the **Richardson Maturity Model**:

| Level | Characteristic | Illustrative Example |
| --- | --- | --- |
| **Level 0 – The Swamp of POX** | Uses HTTP as a tunnel to one generic endpoint | `POST /api` with `{"action":"getOrder"}` |
| **Level 1 – Resources** | Identifies distinct resources | `/orders/501`, `/customers/18` |
| **Level 2 – HTTP Verbs** | Uses HTTP methods and response codes semantically | `GET /orders/501`, `DELETE /drafts/9` |
| **Level 3 – Hypermedia Controls** | Responses include links and controls for next steps | Representations include appropriate `self`, `next`, `cancel` relations |

This is a **high-level model for discussing web capability usage**, not a REST certification rubric, and it omits constraints like statelessness, caching, and layered systems. Looking at "Level 2" alone does not tell you whether an API meets or fails your architectural requirements.

### 7.2. Signals Worth Checking Beyond the Label

When a provider says "we have a REST API," ask:

1. **Operation contract:** are endpoints, methods, request/response schemas, and error cases clearly documented?
2. **Resource identity:** how do resources exist and transition state, and are URIs stable?
3. **HTTP semantics:** is `GET` truly safe, and are `PUT`/`DELETE` genuinely idempotent?
4. **Statelessness/caching:** are requests self-contained, and are caching and invalidation rules documented?
5. **Flow discovery:** do clients receive links/controls or rely entirely on hard-coded URLs?
6. **Security and reliability:** how are object-level permissions, rate limits, timeouts, idempotency, and error tracing handled?
7. **Compatibility:** when URIs, schemas, statuses, or transitions change, how are existing clients affected?

Those questions yield concrete engineering evidence rather than debating whether URLs pass a "100% RESTful" naming check.

## 8. REST, HTTP RPC, and GraphQL: Choosing by Problem

Each API style fits a different set of needs. Do not treat every HTTP API as REST, and do not force an operation into CRUD when the domain naturally speaks in actions.

| Criterion | Resource/REST-Style HTTP API | HTTP RPC (Command-Oriented) | GraphQL |
| --- | --- | --- | --- |
| **Communication focus** | Resources, representations, method semantics, and controls | Invoking a named operation | Selecting data via schema and operations |
| **Common example** | `GET /orders/501`, `POST /orders` | `POST /calculateShipping` | `query { order(id: "501") { status } }` |
| **Potential strengths** | Leverages web semantics, caching, proxies, and stable resources | Straightforward when the domain centers on explicit commands | Clients pick exact fields and nested graphs |
| **Trade-offs** | Resource modeling and hypermedia require consistent design | Method/status semantics and caching are easily overlooked | Resolvers, query cost, field-level auth, partial `data` errors |
| **When it fits** | Integrations with clear resources, diverse clients, and long-term evolution | Integrations needing a focused set of stable operations | Multiple clients needing different field subsets over the same graph |

Within one large system, multiple styles can coexist. Choose based on **domain fit, partner capabilities, performance, reliability, security, and development/maintenance cost**. Exposing `POST /orders/501/cancel` does not automatically break functionality, though if modeling around resources, you might represent **the cancellation request** as a resource: `POST /orders/501/cancellation-requests`. Whatever you pick, stay consistent and document it.

## 9. Design Scenario: Order Integration API

Suppose a partner system needs to **view orders, create orders, and request cancellations**. We want a practical interface while understanding the limits of calling it RESTful.

### 9.1. Resource Catalog and Expected Behavior

| Need | Illustrative Design | Contract Details to Clarify |
| --- | --- | --- |
| View order | `GET /v1/orders/{id}` | Partner-scoped permissions, schema, `ETag`, 404/403 |
| Filter and paginate | `GET /v1/orders?status=CONFIRMED&cursor=...` | Filters, sort order, page limits, next link/cursor |
| Create order | `POST /v1/orders` | Schema, idempotency, 201 vs. 202 matching real execution |
| Edit allowed fields | `PATCH /v1/orders/{id}` | Patch media type, field edit permissions, `If-Match` condition |
| Submit cancellation | `POST /v1/orders/{id}/cancellation-requests` | Allowed states, async processing, 409 errors |
| Track cancellation | `GET /v1/orders/{id}/cancellation-requests/{requestId}` | Status values and result retention window |

**This is an illustrative model**—no endpoint, limit, or method is prescribed automatically for every sales system. If cancellation executes immediately and is not treated as a separate resource, another consistent model may be chosen.

### 9.2. Designing Creation and Retries

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: partner-a-order-981

{
  "externalOrderId": "order-981",
  "items": [
    { "sku": "BOOK-01", "quantity": 2 }
  ]
}
~~~

If the server creates the order successfully:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord-501
Content-Type: application/json

{
  "id": "ord-501",
  "status": "PENDING"
}
~~~

If the client times out after the server persisted the order, **resending POST can create a duplicate**. `Idempotency-Key` only helps when the server defines and enforces key scope, retention TTL, and handling of mismatched payloads for the same key. REST does not make POST idempotent automatically.

When the system only **accepts the request** for later processing, an alternative design returns **202 Accepted** with a tracking URI. Clients must be instructed that `202` does not confirm business completion.

### 9.3. State Transitions and Hypermedia

For a `PENDING` order, the API might include controls for payment or cancellation; for a `SHIPPED` order, only read/tracking controls. With hypermedia, the client reads available action relations from the response rather than assuming every state supports the same cancel URL.

In practice, state-driven flows also require:

- **Permission checks** before advertising and when executing an action.
- **Conflict rules** with documented statuses and error codes, such as `409` once shipped.
- **Race-condition control** when state changes between read and write, e.g., via `If-Match`.
- **Compatibility planning** when changing link relations, response schemas, or status sets.

### 9.4. Testing the Contract Rather Than Just Endpoints

A solid test suite should verify:

| Scenario | What Must Be Confirmed |
| --- | --- |
| `GET` authorized order | Status, schema, `Content-Type`, and links/ETag match contract |
| `GET` another tenant's order | No data leaked; status matches authorization policy |
| `POST` create order | `201` or `202` matches behavior, with result lookup available |
| Retry after timeout | No duplicate transaction when idempotency policy is followed |
| `PATCH` with stale ETag | `412` returned and newer update is preserved |
| Cancel request on shipped order | Responds per business rules, e.g., `409` |
| Representation/version change | Existing clients still handle published fields and relations |
| Rate limits/outages | `429`/`503` with proper retry guidance; prevents client retry storms |

Testing this way validates **real integration readiness**: request–response, data, HTTP, errors, security, reliability, and compatibility working together as contracted.

## 10. API Evolution: REST Does Not Eliminate Compatibility Challenges

Even when clients discover resources via hypermedia, the following changes still break integrations:

- Removing or changing the meaning of a `status` field clients depend on.
- Changing `amount` from VND to another currency unit while keeping the same numeric type.
- Switching from `201` (created) to `202` (accepted for async processing) without updating client workflows.
- Removing a link relation or altering preconditions for executing an action.
- Changing `409` to `500` for the same conflict, shifting client behavior from "fix request" to "retry."
- Flipping `public` to `private` (or vice versa) without considering cache and privacy impact.

Putting `/v1` in a URI is one **versioning strategy**, not a requirement of REST. Some APIs version via URI paths, others via media types or schema evolution policies. Whatever approach you pick:

1. Define which changes count as backward-compatible.
2. Test older clients, including error paths and edge states.
3. Publish deprecation schedules, migration windows, and versioned documentation.
4. Preserve the meaning of active methods, resources, headers, media types, relations, and error codes.

Adding an optional response field is usually low-risk for clients that ignore unknown fields, though never guaranteed: strict validators can fail. Always verify real client behavior.

## 11. Misconceptions to Avoid

| Misconception | More Accurate Understanding |
| --- | --- |
| **"REST = HTTP + JSON."** | REST is an architectural style defined by constraints; HTTP and JSON are simply common technology choices |
| **"Putting nouns in URLs makes it RESTful."** | Clear resource names help, yet cannot substitute for uniform interface, statelessness, caching, and hypermedia |
| **"REST forces CRUD for every operation."** | Model resources around the business domain; not every workflow maps directly to CRUD |
| **"REST servers hold no state."** | Servers store resource state; statelessness requires requests to be independent of hidden client conversational context |
| **"GET is always cacheable."** | Caching depends on status, headers, policy, and security; sensitive data often requires `no-store` |
| **"POST can always be retried safely."** | POST is not idempotent by default; design duplicate protection for side effects |
| **"HATEOAS means returning any list of URLs."** | Requires documented link relations/controls bound to state and media types |
| **"Using proper HTTP codes automatically makes it REST."** | HTTP semantics matter, yet do not satisfy every REST constraint |
| **"If it isn't full REST, the API is poorly designed."** | Quality depends on needs, risk, consistency, cost, and practical integrability |
| **"REST doesn't need versioning or an error contract."** | Compatibility and error handling remain essential whenever two systems evolve independently |

## 12. Self-Check Questions

**Question 1:** An API uses `GET /orders/501`, returns JSON, and responds with 200. Can you claim it fully satisfies REST?

**Answer:** Not yet. That shows only a sliver of protocol design. You must check constraints like statelessness, caching, uniform interface—especially hypermedia—and how clients navigate state.

**Question 2:** Does stateless mean every request must carry a JWT and the server cannot store orders?

**Answer:** No. Stateless constrains conversational session state; the server still stores resource data. Authentication mechanisms can vary as long as each request carries needed context without relying on hidden server-side session conversations.

**Question 3:** `DELETE` returns 204 on the first call and 404 on the second. Does that mean it isn't idempotent?

**Answer:** Not necessarily. Idempotency evaluates the intended effect on resource state, not whether repeated responses return identical status codes.

**Question 4:** A server returns a `cancel` link, yet the API skips authorization checks when a client calls that link. Is that safe?

**Answer:** No. Hypermedia guides interaction flow—it **is not an access-control mechanism**. The server must still check authorization and current state when the action arrives.

**Question 5:** Why does a "RESTful" API still need timeout and idempotency testing?

**Answer:** Architectural style does not make the network reliable or make repeated writes safe automatically. The contract must specify and verify duplicate protection, post-timeout status lookup, and retry policies.

## 13. Checklist for Evaluating an API Called "RESTful"

- [ ] Resource catalog, clear identifiers, and representation schemas are published.
- [ ] HTTP methods, status codes, and headers follow consistent semantics across endpoints.
- [ ] Requests carry sufficient context for the server to process without hidden conversational session state.
- [ ] Caching policies match data freshness, access control, and security requirements.
- [ ] Media types and hypermedia relations/controls are documented when targeting full REST.
- [ ] Write operations define concurrency conflict handling, preconditions, and safe retries.
- [ ] Authentication and authorization are enforced per resource/action, not just at the gateway or UI.
- [ ] Rate limits, pagination, timeouts, and observability are published as needed.
- [ ] Error codes, error format, and client recovery actions are documented.
- [ ] Versioning policies and compatibility tests cover schema and behavioral changes.
- [ ] Architectural trade-offs are judged against actual business needs rather than the "RESTful" label alone.

## 14. Takeaways

**REST is an architectural style of coordinated constraints**, not synonymous with HTTP, JSON, or noun-based URLs. The **uniform interface** comprises four parts, with **hypermedia driving application state** being the part most frequently omitted. In practice, "RESTful" usually denotes a spectrum of HTTP APIs applying REST conventions to varying degrees; the label itself proves neither full compliance nor integration quality.

When designing an API as a contract between systems, what delivers value is precisely specifying **resources and representations, methods/statuses/headers, permissions, errors, caching, timeouts, retries, performance, and compatibility**. REST offers valuable architectural principles, while final choices must serve specific business needs and operational realities.

**References:** Roy T. Fielding, *Architectural Styles and the Design of Network-based Software Architectures* (2000), Chapter 5; RFC 9110 (HTTP Semantics); RFC 9111 (HTTP Caching); RFC 5789 (PATCH Method for HTTP); RFC 9457 (Problem Details for HTTP APIs); Richardson Maturity Model (a discussion aid, not a REST conformance standard).
