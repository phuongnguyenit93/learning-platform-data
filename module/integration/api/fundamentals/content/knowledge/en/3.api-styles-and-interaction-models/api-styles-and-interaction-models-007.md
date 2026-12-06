# REST Constraints: Client–Server, Stateless, Cache, and Layered System

## 1. REST Is an Architectural Style, Not an API Format

An e-commerce application has a web frontend, a mobile app, an order service, and a payment service. When these systems communicate over a network, they need a clear contract so each side can evolve independently while exchanging accurate data. **REST** (*Representational State Transfer*) is an architectural style for distributed systems described by Roy Fielding, in which architectural constraints work together to yield properties such as **scalability, interface simplicity, independent deployment, visibility, and caching efficiency**.

REST **is not synonymous** with HTTP, JSON, plural-noun URLs, or a CRUD API. HTTP is commonly used to implement REST-style APIs, yet merely serving `GET /orders` with JSON does not prove a system satisfies all REST constraints.

The constraints in the full REST model are:

| Constraint | Question Raised | Key Role |
| --- | --- | --- |
| **Client–server** | Which side owns UI/calling concerns and which provides resources/services? | Separates concerns and supports independent evolution. |
| **Stateless** | Does each request carry enough context to be understood independently? | Eliminates dependence on conversational session state stored on the server. |
| **Cache** | Which responses may be stored and reused, and under what conditions? | Cuts latency and load, improving performance. |
| **Uniform interface** | Do components share a single general set of interaction rules? | Reduces coupling between provider and caller. |
| **Layered system** | Can clients interact through intermediaries without knowing internal topology? | Encapsulates architecture; supports gateways, caches, load balancers, and security policies. |
| **Code-on-demand** *(optional)* | Can the server send executable code to extend client behavior when suitable? | Extends client capabilities; optional. |

This lesson focuses on **client–server, stateless, cache, and layered system**, and explains how they connect to the uniform interface. It belongs to the **API Styles and Interaction Models** chapter of `INTEGRATION_API_FUNDAMENTALS`: learning to choose interaction models as a **communication contract between systems**, balancing security, reliability, performance, and compatibility.

### Running Scenario

A shopping application needs to browse products, view a cart, and place an order:

```text
GET  https://api.shop.example/v1/products?category=book
GET  https://api.shop.example/v1/carts/cart_1042
PUT  https://api.shop.example/v1/carts/cart_1042/items/SKU-01
POST https://api.shop.example/v1/orders
```

These endpoints are **illustrative contract examples**. We will apply the four REST constraints to examine why requests are structured this way, where state lives, which responses are cacheable, and how gateways participate.

## 2. Client–Server: Separating Consumers from Resource Managers

The **client–server** constraint separates responsibilities that evolve at different rates. Clients focus on presentation, navigation, and user interaction; servers provide resources along with access rules, authentication, authorization, and business logic.

```mermaid
flowchart LR
    W["Web Client"] -->|"HTTP contract"| A["Orders / Catalog API"]
    M["Mobile Client"] -->|"HTTP contract"| A
    P["Partner Integration"] -->|"HTTP contract"| A
    A --> B["Business logic"]
    B --> DB[("Database / cache / storage")]
```

The web app might use React, mobile apps Kotlin/Swift, and the API Java or Go. As long as both sides follow the **published contract**, changing UI technology never forces the server to change, and switching the server's database never forces clients to rewrite business code tied to internal storage.

### 2.1. Responsibilities on Each Side

| Client | Server |
| --- | --- |
| Constructs requests following URI, method, headers, and schema. | Authenticates, authorizes, validates requests, and enforces business rules. |
| Manages UI state, user inputs, and interactive flows. | Owns durable resources and business state. |
| Renders data and handles loading/error states. | Returns status codes, headers, representations, and errors per contract. |
| Sends required credentials on each request. | Enforces per-resource permissions and protects sensitive data. |
| Implements retries, client caching, and timeouts per contract. | Publishes cache policies, rate limits, and maintains compatibility. |

A server can simultaneously act as a **client** when calling another service. These labels describe **roles in a single interaction**, not fixed designations across an entire architecture.

### 2.2. Benefits and Trade-Offs

**Benefits:** teams deploy and release more independently; internal data remains hidden behind the contract; one API serves web, mobile, and partners. **Trade-offs:** you must manage versioning, schemas, network failures, and access control across boundaries. A stable API only lowers coupling if it avoids leaking internal table names, classes, or rules clients shouldn't own.

For example, never have a mobile app compute post-discount totals directly from raw internal database columns. Expose a clear business representation such as `totalPayable`, `currency`, and published tax/discount rules. Pushing sensitive calculations to the client leaks implementation choices and invites inconsistencies or tampering.

Client–server also does not require each side to run on a separate machine or process. It is a **separation of concerns at the interaction boundary**.

## 3. Stateless: Every Request Must Carry Needed Context

**Stateless** means **each request from client to server must contain all the information needed for the server to understand and process it**; the server must not rely on *client conversational session state* accumulated from previous requests to interpret the current one.

Suppose an API were designed around conversational session state:

```text
POST /login                -> server stores session S with currentCustomer=42
POST /set-current-cart     -> server stores session S with cart=cart_1042
POST /add-item             -> body {"sku":"SKU-01","quantity":1}
```

The last endpoint can only be interpreted if the server looks up `currentCustomer` and `cart` stashed in session state from the prior two calls. If the session expires, the request hits a different node, or a worker restarts, the operation fails even though the JSON is valid.

Following statelessness, the client explicitly identifies the target and required context:

```http
PUT /v1/carts/cart_1042/items/SKU-01 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json

{"quantity":1}
```

The server processes based on the **current request**, verified credentials, and current resource data. It never has to remember "which cart the client selected earlier."

### 3.1. Stateless Does Not Mean the Server Stores No Data

This is the single biggest misconception:

| State Category | Where and How Is It Stored? | Does It Conflict with REST Stateless? |
| --- | --- | --- |
| **Resource state**: carts, orders, inventory counts | Provider stores in a database or authoritative store. | **No.** The server must maintain resource and business state. |
| **Application/session state**: which step the client is on or which cart it picked | Client tracks it and includes needed context in the next request. | **Consistent** with the stateless constraint. |
| **Hidden conversational session**: `currentCartId` kept only in server RAM/session per client | Requires remembering earlier requests to interpret a new one. | **Violates** REST's stateless constraint. |
| **Metrics, logs, rate-limit counters, caches, auth store** | Maintained by server/infrastructure for operations or security. | **Does not automatically violate.** What matters is they do not become hidden conversational context used to parse requests. |

For example, `POST /v1/orders` creates order `ord_81a` and persists it in the database. Later, `GET /v1/orders/ord_81a` reads that order: completely stateless-compliant because the order is an **identified resource**, not a hidden conversational step held in session.

### 3.2. Authentication Is Still Needed in a Stateless Model

Each request can carry credentials/context in an `Authorization` header, cookie, or suitable authentication mechanism. The server verifies identity and permissions **within the context of that request**. REST **neither requires JWTs nor forbids cookies**. Self-contained tokens can reduce some lookups while introducing trade-offs around revocation, lifetimes, and exposure; opaque tokens looked up on the server also fit statelessness as long as the server does not rely on hidden conversational application state.

Keep three things distinct:

- **Authentication:** who sent this request?
- **Authorization:** is that caller permitted to act on `cart_1042`?
- **Conversational state:** what did the user select in a prior call so this request makes sense?

The first two must always be enforced securely; the third should not exist as hidden per-client memory on the server.

### 3.3. Benefits, Trade-Offs, and Unreliable Networks

**Simpler scaling:** when requests are self-contained, load balancers can route consecutive requests to any instance implementing the contract without needing "session affinity" just to recall conversation steps. That helps instance replacement, retries, and recovery.

**Trade-offs:** clients may repeat metadata or tokens; requests can be larger; servers must authenticate, load resources, and re-check permissions on each call. Statelessness **does not guarantee** automatic scaling if every node contends on an overloaded database.

**Does not prohibit workflows or transactions.** Placing an order, paying, and reserving stock may require multi-step workflows with `pending/confirmed/failed` persisted as **resource state**. Clients pass `orderId` or `operationId` on subsequent calls, and the server looks up that resource.

## 4. Example: Redesigning a "Multi-Step" API to Be Stateless

Suppose a caller submits report-export choices across three steps: pick period, pick fields, confirm.

**Session-dependent design:**

```text
POST /reports/set-month         {"month":"2026-10"}
POST /reports/set-fields        {"fields":["revenue","orders"]}
POST /reports/execute           {}
```

The `execute` call cannot be understood without server session state accumulating `month` and `fields`.

**Self-contained request design:**

```http
POST /v1/report-jobs HTTP/1.1
Host: reports.example.org
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "month": "2026-10",
  "fields": ["revenue", "orders"]
}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/JOB-817
Content-Type: application/json

{
  "jobId": "JOB-817",
  "status": "queued"
}
```

The client polls `GET /v1/report-jobs/JOB-817`. `JOB-817` is a **durable job resource**, and `queued/processing/completed/failed` are stored as business state—so this does not conflict with statelessness. `202 Accepted` only acknowledges acceptance for processing; **it does not guarantee completion**.

This also demonstrates that REST-style HTTP supports **asynchronous processing**. Statelessness does not force every request to return the final business outcome within the same HTTP call.

## 5. Cache: Responses Must Declare Reuse Conditions

REST's **cache** constraint requires response data to be labeled—explicitly or via determinable rules—as **cacheable or non-cacheable**. When cacheable, clients or intermediaries may reuse the response under allowed conditions to reduce round trips and latency.

In HTTP, the primary tools are `Cache-Control`, `ETag`, `Last-Modified`, `Expires`, `Vary`, and the rules in RFC 9110/9111. Not every `200` response should be cached, and **having a cached entry does not mean it is fresh**.

Example of a slowly changing catalog with no customer-specific data:

```http
GET /v1/products/SKU-01 HTTP/1.1
Host: api.shop.example
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-SKU-01-v4"

{
  "sku": "SKU-01",
  "name": "Programming Textbook",
  "price": 180000,
  "currency": "VND"
}
```

Under this illustrative policy, an eligible cache can reuse the representation during its freshness lifetime instead of hitting the origin for every view. If prices require tighter accuracy than 60 seconds, the contract must pick a suitable freshness window or revalidation rule; **`max-age=60` does not promise the price will stay unchanged for 60 seconds**.

### 5.1. Key `Cache-Control` Directives

| Directive | Brief Meaning | When to Consider |
| --- | --- | --- |
| `max-age=60` | Maximum freshness lifetime of 60 seconds under HTTP cache age rules. | Read data where bounded staleness is acceptable. |
| `public` | Allows shared caches to store the response under HTTP rules. | Public data shared across many users. |
| `private` | Intended for a private cache only; **shared caches must not store it**. | Personalized data that a local/private cache may store. |
| `no-store` | Caches must not store any part of the governed request/response. | Sensitive data prohibited from caching by policy. |
| `no-cache` | May be stored, but must revalidate with origin before reuse per rules. | Want conditional GET bandwidth savings while always checking origin. |
| `must-revalidate` | Once stale, must successfully revalidate before reuse per rules. | Must never serve expired cached entries when validation fails. |

**Distinguish `no-cache` and `no-store`:** `no-cache` does not mean "do not store"; it requires revalidation before reuse. `no-store` instructs caches not to store the response at all. Picking the wrong one wastes resources or leaks data.

### 5.2. Conditional GET with `ETag` and `304`

Suppose the client already holds `ETag: "product-SKU-01-v4"` and asks whether the representation changed:

```http
GET /v1/products/SKU-01 HTTP/1.1
Host: api.shop.example
If-None-Match: "product-SKU-01-v4"
```

If the validator matches and GET conditions hold, the server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "product-SKU-01-v4"
Cache-Control: public, max-age=60
```

`304 Not Modified` **carries no product body**. The cache/client reuses its stored representation and updates metadata per HTTP rules. When the resource changes, the server typically returns `200 OK` with the new representation and validator.

An `ETag` is an **opaque validator**—it does not have to be a human-readable version, and clients must not parse it to infer update timestamps. Strong and weak ETags have different comparison semantics. Beyond caching, strong ETags paired with `If-Match` enable version-checked writes that prevent accidental overwrites.

### 5.3. `Vary`, Access Control, and Cache Safety

If responses differ by `Accept-Language`, the server can include:

```http
Vary: Accept-Language
```

Caches must include the specified request headers when selecting a stored representation. When an API serves data scoped by tenant, user, or permission, much greater care is required:

- Responses containing personal data permitted in local caches can use `Cache-Control: private` per policy.
- Responses containing secrets or uncacheable sensitive data should use `Cache-Control: no-store`.
- Never assume identical URLs produce identical representations for two different users.
- Requests carrying `Authorization` follow special shared-cache rules; never enable shared caching without verifying response directives and HTTP access separation.
- Caching **never replaces authorization**: the server must still determine which resources the caller may read.

For example, `GET /v1/me/profile` returns user-specific account data. Carelessly setting `Cache-Control: public, max-age=3600` risks a shared cache serving one user's profile to another. In APIs handling personal or financial data, cache misconfiguration is a **security vulnerability**, not merely a performance bug.

### 5.4. Benefits and Challenges of Caching

| Benefit | Cost or Risk |
| --- | --- |
| Fewer requests to origin, lower latency and bandwidth. | Data may be stale immediately after updates. |
| Offloads traffic when many clients read identical content. | Invalidation grows complex across interrelated resources. |
| CDNs and proxy caches place content closer to clients. | Misconfigured `Vary` or shared caches can leak data. |
| Conditional requests shrink payloads via `304`. | Revalidation still incurs a network check; validators must be handled accurately. |

Typically **GET/HEAD** responses are the natural candidates for caching depending on status, headers, and HTTP rules. Read the exact semantics rather than assuming "no POST can ever be cached," as HTTP defines specific conditions under which certain POST responses may be cached. In real APIs, publish **cache policies per resource and operation**.

## 6. Layered System: Clients Need Not Know the Entire Path

The **layered system** constraint allows each component to see and interact only with its adjacent layer; the client does not need to know whether it talks directly to the origin server or through intermediaries. Layers may provide caching, load balancing, routing, authentication, rate limiting, or backend service decomposition.

```mermaid
flowchart LR
    C["Web / Mobile / Partner"] --> E["CDN / Edge"]
    E --> G["API Gateway"]
    G --> A["Application API"]
    A --> D[("Database")]
    G --> B["Other Services"]
```

A client sends `GET https://api.shop.example/v1/products/SKU-01`. Per policy, the edge may return a fresh cached copy; otherwise the gateway forwards the request to the application service. Either way, the client receives **an HTTP response conforming to the contract**. Swapping backend servers, scaling instances, or changing upstream addresses should never force clients to learn internal topology.

### 6.1. Benefits of Layering

- **Deployment decoupling:** application servers can be grouped, moved, or replaced behind a gateway.
- **Centralized policy enforcement:** gateways can validate tokens, enforce rate limits, route traffic, and emit telemetry.
- **Performance:** CDNs/caches absorb eligible GETs; load balancers distribute connections.
- **Trust boundaries:** network policies, mTLS, ACLs, or checks can sit between tiers.
- **Failure analysis:** correlation IDs/tracing reveal which layers a request traversed.

Layering **does not mean** every API must deploy a CDN, gateway, service mesh, and microservices. A small service with just a client and server still satisfies the basic constraint. Choose layering depth to match real needs.

### 6.2. Costs of Intermediate Layers

| Issue | Consequence | Contract and Operational Mitigation |
| --- | --- | --- |
| Extra gateway/proxy hops | Higher latency and more failure points. | Monitor p95/p99 per hop; maintain realistic timeouts/deadlines. |
| Mutated headers | Broken `Host`, `Forwarded`, `Vary`, `Authorization`, or tracing. | Standardize header policies and trusted-proxy lists. |
| Misconfigured cache | Serves stale or cross-tenant data. | Define cache keys, `Cache-Control`, `Vary`, permissions, and invalidation. |
| Gateway becomes a bottleneck | `429`, `502`, `503`, `504`, or pool exhaustion. | Capacity planning, HA, downstream protection, bounded retries. |
| TLS termination at edge | Subsequent hops cross a different security boundary. | Publish internal TLS/mTLS policies and per-hop trust rules. |
| Multi-layer logging | Duplicate logs; hard to pinpoint failure origin. | Propagate correlation/trace IDs; redact tokens and sensitive bodies. |

For example, a client receives:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{"title":"Upstream failed to respond in time","status":504}
```

A `504` may come from the gateway because the backend missed its deadline. That **does not prove the backend never processed the operation**, especially after a `POST` creating an order or payment. Contracts need an idempotency key/operation ID or reconciliation lookup so clients know whether it is safe to retry.

### 6.3. Do Not Turn the Gateway into Blindly Trusted Authority

If a gateway validates tokens and forwards identity via internal headers, the backend must trust those headers **only from authenticated, explicitly trusted proxies**. Never let an external client spoof `X-User-ID: admin` and be trusted as an admin. Similarly, parse `Forwarded`/`X-Forwarded-For` along the trusted proxy chain rather than trusting client-supplied IP headers.

Layered systems enable defense in depth, yet **never absolve the application of resource-level authorization**. A gateway can verify a token is valid; the backend still decides whether that caller is allowed to view a specific order.

## 7. Four Constraints Working Together in One Request Flow

Consider a cached product read:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / Cache
    participant S as Catalog API
    participant DB as Database
    C->>G: GET /v1/products/SKU-01
    alt Cache holds matching fresh response
        G-->>C: 200 + headers + stored representation
    else No valid cached entry
        G->>S: GET /v1/products/SKU-01
        S->>DB: Read resource state
        DB-->>S: Product details
        S-->>G: 200 + Cache-Control + ETag + JSON
        G-->>C: HTTP Response
    end
```

How each constraint participates:

1. **Client–server:** client calls the `GET /products/{sku}` contract; server owns catalog data and pricing rules.
2. **Stateless:** the request identifies `SKU-01` and includes all needed context; backend does not need to remember which product the client picked earlier.
3. **Cache:** `Cache-Control`/`ETag` tell caches when representations may be reused or revalidated.
4. **Layered system:** the client talks to the public URL and receives a contract-compliant response from either the gateway/cache or application server without knowing internal topology.

This illustrates a **read flow**. For `POST /orders`, caching and retry rules differ—especially if the server commits and the response drops, requiring idempotency and business-outcome verification. Never infer from these four constraints that every HTTP operation can be retried infinitely.

## 8. Uniform Interface Connects Directly to These Four Constraints

REST depends on a **uniform interface**, not simply separating client–server and calling GET/POST. Fielding outlines four parts of that constraint:

1. **Identification of resources:** resources are uniquely identified, typically via URIs in HTTP APIs.
2. **Manipulation of resources through representations:** clients and servers exchange representations; operations follow HTTP method and media-type semantics.
3. **Self-descriptive messages:** messages include sufficient metadata to be interpreted using shared semantics rather than undocumented custom protocols.
4. **Hypermedia as the engine of application state (HATEOAS):** representations or media types supply valid links/actions guiding the client through application states.

Example response with navigation links:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=15

{
  "id": "ord_1042",
  "status": "created",
  "links": {
    "self": "/v1/orders/ord_1042",
    "cancel": "/v1/orders/ord_1042/cancellation"
  }
}
```

The `links` object above is an **API-specific convention**. For clients to genuinely follow hypermedia controls, the contract must also document relation meanings, HTTP methods, media types, preconditions, and how links change with state. Adding a `links` field alone does not automatically satisfy HATEOAS.

An API using HTTP, JSON, and resource URIs that still requires clients to hard-code workflow paths from out-of-band documentation is better described as a **REST-style/REST-inspired HTTP API**. Under Fielding's strict definition, lacking hypermedia omits a core part of the uniform interface. That does not diminish the API's practical utility; simply **describe its architectural conformance accurately**.

**Code-on-demand** is REST's *optional* constraint: servers can deliver executable code to extend client behavior when suitable (e.g., scripts run by a browser). It is not required for backend-to-backend JSON APIs and has nothing to do with returning JavaScript instead of JSON as a REST test.

## 9. Common Misconceptions When Designing REST APIs

| Misconception | Why It Is Wrong | Accurate Understanding |
| --- | --- | --- |
| "Using HTTP + JSON is REST." | Those are transport and format, not the architectural constraints. | Evaluate client–server, stateless, cache, uniform interface, and layered system; code-on-demand is optional. |
| "Stateless means the server has no database." | Confuses resource state with conversational session state. | Servers store carts and orders; each request still carries self-contained context. |
| "REST requires JWTs and forbids cookies." | REST does not mandate one specific credential mechanism. | Each request must authenticate/interpret independently; hidden conversational session state is what violates statelessness. |
| "Every GET should be cached for an hour." | Depends on data volatility, access permissions, and cache rules. | Publish `Cache-Control`, validators, and policies per resource. |
| "`no-cache` means do not store." | Confuses reuse rules with storage rules. | `no-cache` allows storage but requires revalidation; `no-store` forbids storage. |
| "With a CDN, the backend doesn't need authorization checks." | CDNs/gateways do not replace object-level authorization. | Enforce trust boundaries, authentication, and authorization across appropriate layers. |
| "REST only uses synchronous request–response." | Stateless and client–server do not forbid stateful async jobs. | Use `202` with job resources, polling, or callbacks per contract. |
| "More layers automatically improve performance." | Extra hops and proxies add latency and failure points. | Measure, keep only needed layers, and manage caches, timeouts, and capacity. |
| "A POST timeout means the server didn't create the order." | The response may be lost after the transaction committed. | Publish idempotency/operation IDs and status-reconciliation endpoints. |
| "Unpredictable resource IDs are sufficient security." | Does not prevent unauthorized callers from accessing resources once IDs leak. | Enforce per-resource and per-tenant authorization. |

## 10. REST in Contract Design, Reliability, and Compatibility

Architectural constraints reduce coupling, yet the **API contract** must still spell out operational decisions.

| Design Dimension | Questions to Answer |
| --- | --- |
| **Resources and URIs** | Are URIs stable, identifying genuine resources, and decoupled from internal storage? |
| **Methods and semantics** | Is GET safe (no intended state changes)? Do PUT/DELETE honor HTTP idempotency? |
| **Statelessness** | Does each request carry needed IDs, credentials, preconditions, and parameters? |
| **Cacheability** | Which resources cache, for how long, private vs. shared, how revalidated, and what forms the cache key? |
| **Layering** | Do gateways, meshes, and CDNs preserve methods/statuses/headers, trust boundaries, and authorization? |
| **Errors and recovery** | On timeout or `502/504`, can the client tell if an action happened and retry safely? |
| **Versioning and changes** | How do added/removed fields, status changes, cache policies, redirects, or schema updates affect existing consumers? |
| **Observability** | Are end-to-end latency, cache hit ratio, error rates, p95/p99, upstream latency, and retry counts tracked? |

### 10.1. Statelessness and Idempotency Are Not the Same Thing

A `POST /orders` request can be completely **stateless** at the interface: the body carries full order details and an access token, and the server remembers no prior conversation. Yet sending the exact same request twice can still create **two orders**. Statelessness **does not guarantee idempotency**.

If order creation needs safe retries:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Idempotency-Key: tenant-17-order-1042
Content-Type: application/json

{
  "externalOrderId": "WEB-1042",
  "items": [{"sku": "SKU-01", "quantity": 2}]
}
```

`Idempotency-Key` is an **application-contract mechanism**: the provider must define key scope, TTL, handling of identical keys with differing payloads, and retry behavior. Storing deduplication keys on the server is necessary operational/business state—it **does not create a hidden conversational session** and does not violate statelessness. Each request still carries everything required to interpret it independently.

### 10.2. Protecting Concurrent Writes While Remaining Stateless

The client reads a resource, receives an `ETag`, and sends `If-Match` when updating:

```http
PATCH /v1/orders/ord_1042 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
If-Match: "order-v5"
Content-Type: application/merge-patch+json

{"note":"Afternoon delivery"}
```

If the version changed, the server returns `412 Precondition Failed` without overwriting. This fits statelessness: the precondition travels **in the request**, while current state lives in the **server resource**, with no dependence on an earlier session.

### 10.3. Compatibility When Changing Caching or Layering

Suppose a provider moves from a single backend to a gateway + CDN. Even if URLs and JSON stay identical, changes to `Cache-Control`, `Vary`, `ETag`, redirects, auth headers, or staleness windows can alter client behavior. Therefore:

- Run contract tests across the **real request path** including gateways/caches, not only isolated controllers.
- Verify cache keys distinguish queries, representations, and caller identity where needed.
- Test retries/idempotency when responses drop or gateways time out.
- Verify headers clients depend on (such as `ETag`, `Location`, `Retry-After`) pass through intact.
- Maintain versioning/deprecation plans and notify consumers whenever public behavior changes.

## 11. A Small API Design Applying the Four Constraints

Suppose we expose a catalog and cart API. A balanced design:

| Endpoint | Behavior | Statuses and Policies |
| --- | --- | --- |
| `GET /v1/products/{sku}` | Read public product. | `200` + JSON, ETag, and `public, max-age=60` if staleness is acceptable. |
| `GET /v1/carts/{cartId}` | Read authorized user's cart. | `200` + JSON; `private` or `no-store` depending on sensitivity. |
| `PUT /v1/carts/{cartId}/items/{sku}` | Set quantity for one cart item. | Request names target, quantity, and credentials; enforces permissions and concurrency. |
| `POST /v1/orders` | Create an order from specified inputs. | `201` + `Location` when complete; supports duplicate prevention per contract for retries. |
| `GET /v1/orders/{orderId}` | Read order status. | `200`, `404`, or permission error; private/no-store caching for sensitive details. |

Example cart response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "cart-1042-v7"

{
  "id": "cart_1042",
  "items": [
    {"sku": "SKU-01", "quantity": 2}
  ],
  "total": 360000,
  "currency": "VND"
}
```

Here `no-store` is a cautious choice because carts carry user-specific data; writing `private, no-store` is mostly redundant as cache directives, though it helps readers see the intent. `ETag` can still support conditional updates if the API enables them, even when the response is not cached. In practice, check whether clients may keep the validator in memory for update preconditions.

### 11.1. What Can OpenAPI Capture?

An OpenAPI 3.1 snippet documenting response codes and cache headers for `GET /products/{sku}`:

```yaml
openapi: 3.1.0
info:
  title: Shop Integration API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
paths:
  /products/{sku}:
    get:
      summary: Read product
      parameters:
        - name: sku
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Public product
          headers:
            Cache-Control:
              schema:
                type: string
              description: Cache policy for the representation
            ETag:
              schema:
                type: string
              description: Validator if provided by the server
          content:
            application/json:
              schema:
                type: object
                required: [sku, name, price, currency]
                properties:
                  sku:
                    type: string
                  name:
                    type: string
                  price:
                    type: integer
                    minimum: 0
                  currency:
                    type: string
        "304":
          description: Representation unchanged, no body
        "404":
          description: Product not found
```

OpenAPI documents URIs, operations, parameters, responses, schemas, and headers; however, it **does not automatically verify** statelessness, cache correctness, layering, or HATEOAS. Add automated tests and architectural reviews.

## 12. Verifying the Four Constraints in Practice

### 12.1. Testing Statelessness

1. Send a request containing full URI, credentials, and body.
2. Send the same type of request from a fresh client with no prior call history (using appropriate test data/version).
3. Route across different instances or restart an instance if the test environment permits.
4. Check whether the request fails due to missing "current customer," "selected cart," or conversational progress stored in one node's RAM.

The goal is verifying **independent request interpretation**. Never test blind replay with a side-effecting `POST` unless idempotency is implemented.

### 12.2. Testing Caching

Issue a GET and inspect headers:

```bash
curl -i https://api.example.org/v1/products/SKU-01
```

If the response includes `ETag: "product-v4"`, test conditional GET:

```bash
curl -i -H 'If-None-Match: "product-v4"' https://api.example.org/v1/products/SKU-01
```

In Windows PowerShell, check quoting rules and consider `curl.exe` to avoid PowerShell's `Invoke-WebRequest` alias. A `304` result only occurs when the validator still matches and the server supports conditional requests. Also inspect `Cache-Control`, `Vary`, and `Age` through intermediate caches, and verify personal data **never enters shared caches**.

### 12.3. Testing Layered Systems

Send valid and invalid requests **through the public endpoint** and correlate gateway logs with backend logs via correlation IDs. Check:

- Does the gateway preserve method, path, query, essential headers, and status/body?
- Are `401/403` errors ever turned into `200`s or leaking cross-tenant data?
- When the backend stalls, are `502/504` errors detected and logged at the exact layer where they arose?
- Where does TLS terminate; are forwarded identity headers and network policies tightly controlled?
- Can caches serve unauthorized or stale content contrary to the contract?

### 12.4. Testing Client–Server Separation

Swap or mock internal data sources while preserving the request/response contract; if clients keep working unchanged, the API successfully isolates implementation details. If renaming a database column forces mobile updates, the provider is leaking too much internal structure through representations.

## 13. Practice Exercises

**Exercise 1 — Stateless or stateful?** A system exposes three endpoints:

```text
POST /session/select-customer  {"customerId":"C-1"}
POST /session/select-cart      {"cartId":"cart_1"}
POST /cart/add                 {"sku":"SKU-01","quantity":1}
```

Here the server keeps current customer/cart per session ID. Identify the constraint impacted and propose replacement endpoints.

**Exercise 2 — Resource state.** `POST /orders` creates an order, writes to the database, and returns `201 Created`. The server stores `paid` and `shipped` statuses for clients to read later. Does this violate statelessness? Why or why not?

**Exercise 3 — Sensitive caching.** `GET /v1/me/profile` returns account data with `Cache-Control: public, max-age=3600`. Identify the risks and adjust for sensitivity.

**Exercise 4 — Layered system.** A client receives `504 Gateway Timeout` after a `POST` to create an order. The backend persisted the order before the response timed out. Can the client safely retry the `POST` automatically? What must the contract provide for recovery?

**Exercise 5 — Evaluating a claim.** True or false: "An API with JSON, `GET /products`, `POST /orders`, and HTTPS definitely complies fully with REST." List the remaining constraints to examine.

**Exercise 6 — Cache validation.** A client holds a product representation with `ETag: "v12"`. After sending `If-None-Match: "v12"`, the server returns `304`. What should the client do with the body and its cached representation?

**Exercise 7 — Scaling and session affinity.** An API can only process a second request if routed to the exact instance holding `selectedProject` in RAM. Why does this complicate horizontal scaling? How would you redesign it?

<details>
<summary>Suggested Answers</summary>

1. Violates statelessness because `/cart/add` lacks cart context and relies on server session state. Use `PUT /v1/carts/{cartId}/items/{sku}` with body `{"quantity":1}`, while verifying access permissions on the cart and user from request credentials.
2. No. Order status is **resource state** managed by the server; subsequent requests still target `/orders/{orderId}` and carry all required context.
3. A shared cache can serve one user's profile to another or persist private data. Use `private` if private caching is permitted, or `no-store` if storage must be prevented; also check `Vary`, `Authorization`, cache keys, and authorization.
4. You cannot conclude the backend never created the order. Retries are only safe if the contract supports idempotency keys or `operationId` lookup; handle uncertain outcomes, deadlines, and backoff.
5. False. You still need to inspect client–server, stateless, cache, layered system, and especially uniform interface/HATEOAS; code-on-demand is optional.
6. `304` carries no new representation body. The client/cache may reuse the stored representation after successful revalidation and update metadata per HTTP rules.
7. Instance affinity ties requests to one node's in-memory session, hindering load balancing and recovery when a node dies. Pass `projectId` in the request and manage project state as a queryable resource rather than hiding it in one instance's RAM.

</details>

## 14. Architectural Decision Checklist

Before calling an API RESTful or applying REST constraints, answer:

1. **Client–server:** can both sides evolve UI, technology, and deployments independently behind a stable contract?
2. **Stateless:** is every request self-contained, free of hidden session state coupling it to prior requests?
3. **Resource state:** does the server store resource state behind clear URIs rather than confusing it with session state?
4. **Cache:** is each response clearly defined as cacheable or non-cacheable with accurate `Cache-Control`, `Vary`, and `ETag` headers?
5. **Cache security:** could user- or tenant-specific representations be served to the wrong caller by a shared cache?
6. **Layered system:** do intermediate layers preserve HTTP semantics, authorization, headers, and trust boundaries?
7. **Uniform interface:** to what degree are URIs, methods, representations, self-descriptive messages, and hypermedia applied?
8. **Reliability:** how are timeouts, retries, idempotency, business states, and gateway errors specified?
9. **Performance:** are cache hit ratios, latency, p95/p99, origin load, hop count, and timeout rates acceptable?
10. **Compatibility:** could changing cache policies, schemas, gateway routing, or auth break current consumers?

No single constraint solves all challenges of distributed systems. Value comes from **designing clear boundaries** and verifying them along the real execution path.

## 15. References

- [Roy Thomas Fielding, *Architectural Styles and the Design of Network-based Software Architectures* (2000), Chapter 5](https://ics.uci.edu/~fielding/pubs/dissertation/rest_arch_style.htm): origin of client–server, stateless, cache, uniform interface, layered system, and code-on-demand constraints.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, status codes, resource identification, conditional requests, validators, and headers.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, `Cache-Control`, shared/private caches, `Vary`, and cache validation.
- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI syntax, URI references, and URL components.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error format for HTTP APIs.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): specification for endpoints, requests, responses, parameters, and schemas in API contracts.

**Key takeaway:** client–server separates responsibilities; stateless makes requests self-contained; cache states when responses may be reused; layered system allows intermediaries without exposing internal topology. Together with the uniform interface, these constraints produce APIs with **clear communication contracts, scalability, security, and controlled evolution**.
