# Defining Responsibilities Across API Gateways, BFFs, and Business Services

A sales system may serve a mobile app, an admin website, and external partners through the same set of APIs. The mobile app needs lean payloads and minimal round trips; partners need a stable integration contract; the ordering system must validate inventory, pricing, and action permissions. Without a clear division of responsibilities, logic duplicates across layers: the gateway starts checking inventory, the BFF decides selling prices itself, and the business service has to understand individual screen layouts.

Three common layers at multi-system boundaries are the **API gateway**, the **Backend for Frontend (BFF)**, and the **business service** (*domain/business service*). Each layer addresses a different set of concerns:

- The **API gateway** controls how requests enter the system and enforces shared communication policies.
- The **BFF** builds an API interface tailored to a specific client group, often by coordinating data from multiple services.
- The **business service** enforces domain rules, manages state, and protects data correctness.

Not every system needs all three layers. The value of this separation lies in clarifying **who has authority to decide what** and **who is accountable when behavior goes wrong**.

## 1. Identifying Roles Through the Questions Each Layer Answers

| Question | Primary Responsible Layer | Explanation |
| --- | --- | --- |
| Through which entry point and rate limits are requests allowed into the system? | API gateway | Policies at the network boundary and shared traffic ingress |
| Which sources must the mobile client pull from to render a screen? | BFF | Coordinating and shaping data for the client experience |
| Who is permitted to cancel a paid order? | Business service | Permissions depend on ownership, order state, and business policy |
| Does an order have sufficient stock and valid pricing to be confirmed? | Business service | Rules affecting state and transactions |
| Which backend receives traffic for an older API version? | API gateway, under policies managed by the API team | Routing; data compatibility still must be designed in the contract-owning layer |
| How should a screen display product name, image, and price in one response? | BFF | Client-specific formatting; authoritative prices come from the owning service |
| At which hop did a request fail, and how long did it take? | All layers | Each layer emits observability signals and propagates trace context |

A useful self-check is asking: *If we switch the UI from mobile to web tomorrow, does this rule need to change?* If only the response shape or call count changes, it usually belongs in the BFF. If the rule "cannot cancel a delivered order" holds across every client, it belongs in the business service. If the change concerns TLS, quotas, or ingress routing policies, it usually belongs in the gateway.

## 2. Reference Architecture: One Business Domain, Multiple Access Paths

```mermaid
flowchart LR
    Mobile["Mobile app"] --> Gateway["API gateway"]
    Web["Website"] --> Gateway
    Partner["Integration partner"] --> Gateway

    Gateway --> MobileBFF["Mobile BFF"]
    Gateway --> WebBFF["Web BFF"]
    Gateway --> Order["Order service"]
    MobileBFF --> Catalog["Catalog service"]
    MobileBFF --> Quote["Quote service"]
    MobileBFF --> Order
    WebBFF --> Catalog
    WebBFF --> Order
    Order --> Inventory["Inventory service"]
    Order --> Payment["Payment service"]
```

This diagram illustrates one deployment option, not a mandatory topology:

1. Clients send HTTPS requests to the gateway. The gateway identifies the endpoint, checks ingress policies, and forwards to the appropriate backend.
2. The gateway routes mobile/web requests to their respective BFF if the client needs a tailored API.
3. A BFF may call one or more services to build display data; for state-changing operations, the BFF delegates to the responsible service.
4. Partners using a stable business contract can go **through the gateway directly to the API service** without a BFF.
5. When creating an order, Order service coordinates with Inventory/Payment per the designed business workflow. Whether asynchronous workflows, local transactions, or compensation are needed depends on system data boundaries and consistency requirements.

In real deployments, internal calls between BFFs and services can traverse a service mesh or internal gateway. Do not blindly force every internal call back out through the public gateway; that adds unnecessary latency and dependency risk.

## 3. API Gateway: Communication Policies at the Boundary

The API gateway is typically the common entry point for public or managed APIs. It may be a dedicated product, a reverse proxy with policy plugins, or part of an API management platform. Distinguish **shared communication duties** from **business decisions**.

### Appropriate Gateway Responsibilities

| Responsibility | Implementation Example | Limit to Remember |
| --- | --- | --- |
| TLS termination, connection protection, routing | Route `POST /v1/orders` to Order API | Does not validate orders on behalf of the service |
| Coarse-grained ingress authentication | Verify JWT signature, expiry, `issuer`, and matching `audience` | Services must still enforce resource/business authorization |
| Quota and rate-limiting policies | Limit requests per client group or authenticated key | Traffic rate limits do not replace business quota checks |
| CORS, request size, header controls | Allow only permitted origins, methods, and payload sizes | Does not replace business data validation |
| Versioned and canary routing | Split traffic between `/v1` and `/v2` | Never arbitrarily alter contract semantics |
| Edge correlation and observability | Record latency, route template, HTTP code, trace context | Never log tokens or sensitive data in metrics/logs |

For example, the gateway can reject an unauthenticated request with `401 Unauthorized`, or return `429 Too Many Requests` when limits are exceeded. Yet a request with a valid token might still try to cancel someone else's order. Whether cancellation is allowed must be checked where full context on order ownership and state exists.

Gateways can perform technical protocol or header transformations, such as stripping unsafe headers or normalizing `X-Request-Id`. If the gateway must query multiple business tables to decide pricing or order status, responsibility has drifted outside its boundary.

**Rule:** The gateway decides how a request **is admitted and routed into the system**; the business service decides whether that operation **is valid and executed**.

## 4. BFF: Contracts Tailored to Client Needs

A BFF (*Backend for Frontend*) serves a frontend group with relatively distinct requirements: mobile, web, kiosk, or a specific application type. A BFF is not necessarily a separate microservice per screen; split along **development needs, release cadences, security profiles, and data shapes** distinct enough to justify operational overhead.

### When a BFF Delivers Value

Suppose a "Checkout Preview" screen needs product images from Catalog, a price quote from Quote service, and delivery info from Customer service. If mobile calls three APIs across three domains directly, the frontend must manage auth, ordering, timeouts, and response assembly. A BFF can expose one screen-oriented API:

```http
GET /mobile/checkout-preview?sku=SKU-123&quantity=2
Authorization: Bearer <access-token>
```

```json
{
  "product": {
    "sku": "SKU-123",
    "displayName": "Insulated Bottle",
    "thumbnailUrl": "https://cdn.example.test/items/SKU-123.png"
  },
  "quote": {
    "quoteId": "quote-908",
    "totalAmount": 380000,
    "currency": "VND",
    "expiresAt": "2026-11-27T14:30:00Z"
  },
  "shippingAddressPreview": "District 1, Ho Chi Minh City"
}
```

The BFF decides **which fields the frontend needs**, display ordering, or summary formatting. Quote service decides pricing, quote validity, and calculation rules. Customer service manages registered addresses. Values in this sample response are illustrative only and do not represent a real quote.

A BFF can:

- Combine data from multiple services, running independent calls in parallel where appropriate to reduce client round trips.
- Map internal contracts to mobile/web-friendly shapes, such as lists into UI cards or cursors into client-supported pagination.
- Cache display data under explicit freshness policies, especially public resources; user-specific data must partition caches properly.
- Handle frontend-specific session flows, such as keeping tokens server-side in the BFF and issuing secure browser cookies. When using session cookies, protect against CSRF and set `HttpOnly`, `Secure`, and appropriate `SameSite` flags.
- Define behavior when **non-essential components** fail to respond—such as hiding recommendations while still loading primary product info.

A BFF **should not** decide whether a customer has enough funds, an order can be cancelled, real stock exists, or prices are valid. If multiple BFFs re-implement those rules, mobile and web logic will quickly diverge. Decisions affecting data or action rights belong in the authoritative business service.

A BFF that merely proxies a simple API verbatim may add no value. When web, mobile, and partners all share the same stable contract, a gateway plus business services may suffice.

## 5. Business Services: Protecting Correctness and Owning State

A business service is designed around a clear capability, such as Orders, Inventory, Payments, or Quotes. It owns rules and data within its boundary; upstream layers may run basic input checks to shed load, but never replace final validation.

**Decisions belonging in the business service:**

- Does the applied price match policy and order creation time?
- What state is the order currently in, and which transitions are legal?
- Does the current user have permission to view, edit, or cancel that resource?
- Is a retried order creation request carrying the same `Idempotency-Key` truly the same operation?
- Which data must commit in a local transaction? If multiple systems need updates, which workflow, events, or compensating actions apply?
- When Inventory or Payment fails, which state keeps the order from reporting a false success?

Example of an order creation call from the app:

```http
POST /mobile/orders
Authorization: Bearer <access-token>
Idempotency-Key: 4dd17a9c-6f2e-4ef0-b91e-7e00c694afcb
Content-Type: application/json

{
  "quoteId": "quote-908",
  "deliveryAddressId": "addr-31"
}
```

| Layer | Handling the order creation request |
| --- | --- |
| Gateway | Enforce connection/auth policies, quotas, and routing |
| Mobile BFF | Validate client-facing input structure, map contract, and forward `Idempotency-Key` plus verified identity to Order service over a secure channel |
| Order service | Verify address ownership, quote validity, ordering policies, stock availability, and idempotency; persist or coordinate order workflow |
| Inventory/Payment | Handle inventory/payment responsibilities within their respective business boundaries |

Only after Order service creates the order successfully does the BFF return the corresponding result, such as `201 Created` and `Location` pointing to the client-facing resource. If the system only accepts the request for async processing, use `202 Accepted` with a tracking ID and processing status; the BFF must never convert that into `201` before creation is confirmed.

```mermaid
sequenceDiagram
    participant C as Mobile client
    participant G as API gateway
    participant B as Mobile BFF
    participant O as Order service
    participant I as Inventory service
    C->>G: POST /mobile/orders + Idempotency-Key
    Note over G: Coarse auth, quota, routing
    G->>B: Request cleared edge policies
    B->>O: CreateOrder(quoteId, identity, key)
    Note over O: Check permissions, quote, state, idempotency
    O->>I: Business call per order workflow
    I-->>O: Inventory outcome
    O-->>B: Order result or business error
    B-->>G: HTTP response per mobile contract
    G-->>C: HTTP response
```

This simplified diagram omits payment mechanics, distributed workflows, and compensation steps; those belong in their respective business flows. The BFF only coordinates **client-facing calls** and must not become a distributed transaction coordinator simply because it calls multiple backends.

## 6. Authentication, Authorization, and Identity Across Layers

"The gateway already checked the JWT" does not mean internal services can skip authorization. There are at least two distinct questions:

1. **Authentication:** Who is calling? Is the token or session valid?
2. **Authorization:** Is that principal permitted to perform **this action on this resource in its current state**?

The gateway typically handles authentication and shared checks, such as verifying the token's audience matches the API and basic scopes exist. Business services enforce resource-level authorization: does account A own order X, and is a locked order still editable? A BFF may check UI-level permissions for early feedback, yet BFF checks never replace service checks.

### Avoid Mistakenly Trusting Client-Supplied Headers

Suppose the frontend sends `X-User-Id: 123`. If Order service trusts this header directly, a caller can swap it to `X-User-Id: 456` to impersonate someone else. Safer design:

- The gateway strips externally supplied identity headers, verifies credentials, and passes identity context over a protected internal mechanism.
- Services accept identity context only from trusted components via service-to-service authentication or verifiable delegation tokens; never expose endpoints trusting internal headers on public networks.
- The BFF forwards the user's actual context without elevating scopes or using service privileges to bypass user restrictions.
- Services verify tenant/resource ownership against authoritative data, especially in *multi-tenant* environments.

When using token delegation or token exchange, strictly define audience, lifetime, and least-privilege scopes per hop. Specifics depend on the chosen identity architecture. Never write access tokens, API keys, or secrets to logs, metrics, or error messages.

## 7. Splitting Responsibilities for Errors, Timeouts, and Reliability

In multi-hop systems, each layer can fail for different reasons. The final HTTP response must accurately reflect the public contract without disguising business errors as fake successes.

| Situation | Decision Source | Typical Appropriate HTTP Status | Key Principle to Preserve |
| --- | --- | --- | --- |
| Missing or invalid input token | Gateway or auth layer | `401 Unauthorized` | Do not leak sensitive token details |
| Rate limit exceeded at edge | Gateway | `429 Too Many Requests` | Include `Retry-After` when determinable |
| User not permitted to cancel this order | Order service | `403 Forbidden`, or `404` if policy hides resource existence | Resource-level authorization |
| Expired quote or conflicting order state | Order service | `409 Conflict` (or `422` for semantically invalid requests per contract) | Stable error codes so clients know how to react |
| Required service unresponsive | BFF or gateway, wherever detected | `502 Bad Gateway`, `503 Service Unavailable`, or `504 Gateway Timeout` per cause | Never report order created if unconfirmed |
| Recommendations fail to load while page remains usable | BFF | Potentially `200 OK` with absent recommendations or partial flag **if contract explicitly declares it** | Never apply such degradation to mandatory data like confirmed price |

**Timeouts and retries:** Gateways should enforce upstream timeouts; BFFs need a response time budget allocated wisely across downstream calls. Services also set timeouts on dependencies. Retries can amplify load and create duplicates: for create/modify requests, retry only when idempotency semantics and duplicate-key persistence are properly implemented in the service. Never assume resending `POST` is safe just because an `Idempotency-Key` header is present; the receiver must genuinely enforce deduplication.

A BFF making three sequential calls incurs latency roughly equal to the sum of all three calls plus network and processing overhead. Running two independent calls in parallel brings latency closer to the slower call plus coordination overhead. However, higher fan-out increases open connections, load amplification, and failure points. Enforce concurrency limits, timeouts, and suitable caching/degradation policies.

Caching policies also follow responsibility boundaries: gateways suit HTTP caching of public content under proper policies; BFFs can cache scoped presentation data; business services decide which data is the source of truth and when stale data is unacceptable. For user-specific info, cache keys and access checks must prevent cross-account leaks.

## 8. API Contracts, Versioning, and End-to-End Observability

At multi-system boundaries, "one request" routinely traverses multiple contracts:

| Contract | Managed by | Primary Concerns |
| --- | --- | --- |
| Public partner API | API/product and business service teams, coordinated with gateway | URIs, HTTP methods, schemas, error codes, compatibility, long-term versioning |
| Mobile/web API | Client and BFF teams | UI-friendly data shapes, response speed, pagination, error display |
| Internal API between BFF and services | Calling and called endpoint owners | Standard schemas, permissions, timeouts, retries, contract change process |
| APIs or events between business services | Respective domain owners | Business correctness, consistency, idempotency, event compatibility |

For instance, the gateway can route `/v1/orders` to a backend supporting that version. Yet deleting `priceCurrency` or altering `status` semantics must be managed as a **contract change**; gateway URL rewrites alone never guarantee compatibility. A BFF may reshape responses for one client version, while underlying data sources and business rules still abide by internal contracts and current commitments.

### One Trace, Three Perspectives

To pinpoint why a request slowed down, all layers must propagate trace context cleanly and share consistent correlation IDs. Example:

```text
client → gateway (edge: 8 ms)
       → BFF (aggregation: 145 ms)
         → Catalog service (20 ms)
         → Quote service (120 ms)
       ← HTTP 200
```

These illustrative numbers show the BFF is not always the latency bottleneck; a single dependency can dominate response time. Collect:

- **Gateway:** request rates, HTTP status codes, edge duration, auth/rate-limit errors, target backends.
- **BFF:** response assembly duration, fan-out counts, per-dependency timeouts, authorized partial-response counts.
- **Business services:** endpoint latency, business error rates, state conflict counts, workflow states, critical dependencies.

Metrics should use bounded-cardinality labels such as `route="/orders/{orderId}"`, `method="GET"`, and `status_class="5xx"`. Avoid creating time series per `order_id`, `user_id`, or `trace_id`. Those IDs, when permitted to be stored, belong in access-controlled traces/logs. Multi-layer dashboards must distinguish edge failures, BFF failures, and business-source failures instead of blaming "the API" for every `5xx`.

## 9. Layering Mistakes That Cause Incidents

### Putting All Logic into the Gateway

The gateway turns into the place calculating prices, checking stock, storing session state, or orchestrating multiple business requests. Small ordering policy updates then require reconfiguring the entire system's ingress, making independent testing and scaling difficult. Keep the gateway focused on communication policies; keep business rules in domain-owning services.

### Turning BFFs into "Second Business Services"

Mobile BFF and Web BFF independently calculate shipping fees, discounts, or refund eligibility. When one updates before the other, the same order yields different numbers. Both BFFs should fetch authoritative prices/conditions from the owning service and only format them for display.

### Checking Permissions Only at the Gateway

The gateway knows a token is valid, not who owns an order or how cancellation rules evolve. If services skip authorization, internal paths or routing bugs bypass the single gate. Apply defense in depth: gateway handles shared auth/edge policies; services verify business permissions.

### Overloading the BFF with Too Many Calls and States

An endpoint aggregating dozens of dependencies stalls whenever one dependency hangs, resists deadline budgeting, and risks cascading failures. Separate mandatory from optional data; cap fan-out, set timeouts, apply sensible caching, and revisit service boundaries if one business task always requires coordinating too many sources.

### Adding All Three Layers Just for an Architecture Diagram

A simple API serving a single partner might only need a gateway and Order service. Add a BFF when it genuinely solves client divergence, session security, or data composition. Every extra layer adds network hops, deployment pipelines, failure modes, and operational overhead.

## 10. Placement Exercise: Deciding Where Each Responsibility Belongs

Consider an order management system serving web, mobile, and ERP partners. Try assigning each requirement before checking the answers:

| Requirement | Primary Owner | Why? |
| --- | --- | --- |
| Block clients exceeding 100 requests/minute under a shared quota | Gateway | Traffic policy at ingress |
| Combine Catalog images and Quote pricing into one compact mobile response | Mobile BFF | Optimizing client experience and payload shape |
| Prevent orders in `DELIVERED` state from reverting to `DRAFT` | Order service | Business state invariant |
| Verify the partner has permission to create orders for the right tenant | Order service, using verified identity | Resource- and domain-bound authorization |
| Convert a display field from snake_case to camelCase only for mobile | Mobile BFF | Presentation transformation without altering business meaning |
| Split `/v2/orders` traffic to the matching backend | Gateway | Routing by published version |
| Ensure retried order creation requests do not create two orders | Order service | State correctness and idempotency persistence |
| Let dashboards trace slow requests end-to-end | All three layers | Propagated trace context, each layer emitting spans/metrics |

When proposing a new feature, follow a short workflow:

1. **Define the decision:** shared ingress/routing policy, client-specific transformation, or business rule?
2. **Identify the source of truth:** which service owns the data and state? Who can genuinely verify permissions and conditions?
3. **Write the request-response contract:** URIs, methods, schemas, error codes, versioning, and compatibility obligations at each call boundary.
4. **Design failure paths:** timeouts, retries, async states, idempotency, and behavior when dependencies are unavailable.
5. **Measure intermediate layer costs:** hop counts, backend calls, latency, operations, authorization, and traceability.

**Key takeaway:** Gateways protect and route **ingress**; BFFs shape **client experiences**; business services protect **rules and true state**. When every change sits in the layer with full context and decision authority, multi-party API systems evolve independently, contain errors cleanly, and maintain consistent integration contracts.
