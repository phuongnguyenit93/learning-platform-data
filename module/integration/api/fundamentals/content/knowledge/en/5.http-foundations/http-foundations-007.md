# HTTP Statelessness and Application-Layer State

## 1. Why Can a "Stateless" API Still Manage Orders?

Suppose a sales system calls an API to create an order:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [
    { "sku": "BOOK-01", "quantity": 2 }
  ]
}
~~~

The server accepts the request, checks permissions, creates the order, and returns the order ID:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord-781
Content-Type: application/json

{
  "id": "ord-781",
  "status": "PENDING"
}
~~~

A few minutes later, the sales system calls `GET /v1/orders/ord-781` to check the status. The server still knows that order `ord-781` exists and is `PENDING`. So why do we say **HTTP is stateless**?

Because **stateless does not mean the server cannot store data**. HTTP does not inherently require the server to maintain a hidden conversation across requests to understand the next operation. The order status is **resource/business state** that can be persisted durably. The new request provides **the resource identifier, authentication credentials, and any required data** to be processed in the right context.

In the **INTEGRATION_API_FUNDAMENTALS** module, distinguishing these kinds of state helps design request–response contracts between systems: the same URL can be used by many clients and many servers, while data, authentication, errors, retries, performance, and compatibility remain explicit.

**After this lesson**, you will be able to explain what HTTP statelessness means, distinguish request/session/resource/connection state, design resilient multi-step workflows, and evaluate options for sessions, tokens, caching, retries, and storage.

## 2. What Does "Stateless" in HTTP Actually Mean?

At the application layer, HTTP operates via **request and response messages**. Each request carries a method, target, metadata via headers, and optionally a body. HTTP **does not define by default an ongoing business session** that the server must remember in order to interpret the next request.

This has three important consequences:

1. **A request must be interpreted based on information inside the request and published resources/rules**, rather than assuming it is "step two" following some previous message.
2. **Separate requests are not automatically joined into one business transaction.** To create an order, confirm it, and pay for it, the API must define how to identify the order and enforce state transition conditions.
3. **An application can still build a stateful session mechanism on top of HTTP**, such as using a session cookie and a server-side session table. In that case, HTTP remains the transport protocol, while the application adds conversational state management.

Do not equate these three statements:

| Statement | Assessment |
| --- | --- |
| "HTTP does not inherently manage business sessions across requests." | **True** under protocol-level statelessness at the application layer |
| "An HTTP server cannot remember anything." | **False**: servers can store resources, accounts, orders, caches, rate limits, and sessions |
| "Any API running over HTTP automatically satisfies REST's stateless constraint." | **False**: an application may rely on hidden session state across calls |

### 2.1. Distinguishing HTTP Statelessness from REST's Stateless Constraint

**HTTP** specifies communication syntax and semantics. **REST** is an architectural style with its own constraints: in a RESTful interaction, **each request from client to server must contain all information necessary for the server to understand and process it; the server does not store client interaction session context to depend on a prior request**. The server still maintains **resource state**.

Thus, HTTP can **carry** an application that relies on server-stored sessions, yet that design does not fully satisfy REST's stateless constraint. Conversely, an API passing a bearer token on every request with explicit resource identifiers satisfies that constraint more readily, though all other REST constraints still need checking to evaluate RESTfulness.

### 2.2. Long-Lived Connections Do Not Make HTTP Business-Stateful

HTTP/1.1 can **reuse TCP connections**, HTTP/2 can **multiplex multiple streams** over one connection, and HTTP/3 uses QUIC transport. Connections hold technical state such as security handshakes, flow control, or transport session parameters. They do not automatically create a **shopping session** or guarantee that the next request will hit the exact same machine that handled the previous one.

Never design transactions assuming "both requests use the same connection so the server will remember my cart." Connections can drop, be replaced, or pass through gateways and load balancers.

## 3. Five Kinds of State That Are Easily Confused

The word "state" appears at many layers. The table below separates them when evaluating an API.

| State Type | Examples | Usually Lives Where? | Conflicts with HTTP Statelessness? |
| --- | --- | --- | --- |
| **Message/request state** | Method, `orderId`, body, `Authorization`, `If-Match` | Inside the request being processed | No; this is information sent by the client |
| **Transport/connection state** | TCP/TLS, HTTP/2 streams, QUIC flow control | Network stack, proxies, servers | No; this is transport mechanics |
| **Resource/business state** | Order `ord-781` is `PAID`, inventory has 12 left | Database, business services | No; HTTP does not forbid storing data |
| **Interaction session state** | "This user is on step 2", cart stored only by session ID | Cookie/client, server session store, or both | HTTP lets apps create sessions; hidden server sessions make REST statelessness hard |
| **Operational/supporting state** | Per-account quotas, idempotency keys, cache, logs, job progress | Cache, data store, observability systems | Not inherently; check whether requests depend on hidden session context |

**Core distinction:** a server storing **order `ord-781`** is storing the state of an **explicitly identified business object**. A server remembering "which order the client just picked in the previous request" when the current request specifies no ID is storing **hidden conversational context**.

To test a design, ask: **If the current request is routed to another server that has never seen this client before, does that server have enough context from the request, shared data, and contract to process it correctly?** If the answer is "the prior request had to run on this exact machine", the design depends on local session state.

## 4. Two-Step Flow Example: Hidden Session vs. Explicit Resource

### 4.1. Flow Relying on Implicit Server Memory

Consider a hypothetical API:

~~~http
POST /v1/checkout/select-order HTTP/1.1
Cookie: sid=sess-123
Content-Type: application/json

{ "orderId": "ord-781" }
~~~

Followed by:

~~~http
POST /v1/checkout/confirm HTTP/1.1
Cookie: sid=sess-123
~~~

In this example, `confirm` does not specify which order is being confirmed. The server must read **session state** tied to `sid` and trust that an order-selection step ran earlier. The flow can still run over HTTP, yet hard questions emerge:

- What happens if `confirm` arrives before `select-order`?
- If two browser tabs share the same session and pick two different orders, which one gets confirmed?
- What if the session lives in one server's RAM and the next request lands on another server?
- If the session expires right before confirmation, does the client know how to recover?
- After a timeout, can the client determine which operation already completed?

A system may decide to use server-side sessions for valid reasons, but it must publish the lifecycle and handle these cases. This is not an HTTP syntax error; it is an **application state design choice**.

### 4.2. Modeling the Workflow with an Identified Resource

Another approach is creating a **checkout resource**:

~~~http
POST /v1/checkouts HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{ "orderId": "ord-781" }
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/checkouts/chk-51
Content-Type: application/json

{
  "id": "chk-51",
  "orderId": "ord-781",
  "status": "READY"
}
~~~

The confirmation step carries an explicit identifier:

~~~http
POST /v1/checkouts/chk-51/confirmations HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: partner-a-confirm-chk-51

{ "acceptedTermsVersion": "2026-11" }
~~~

The server processes the request based on caller permissions, request payload, and the stored state of **checkout `chk-51`**. The client can call `GET /v1/checkouts/chk-51` to inspect progress; any server with access to the relevant data can process it under the same contract.

The path `confirmations`, field `acceptedTermsVersion`, and `Idempotency-Key` here are **illustrative design elements**. A production API must specify schemas, repeatability, state conflicts, permissions, and resource retention. Adding a header named `Idempotency-Key` alone does not make a server deduplicate automatically.

### 4.3. Statelessness Does Not Eliminate Multi-Step Workflows

A system can still have states like `READY → CONFIRMED → COMPLETED`, enforce transition rules, and store history. The difference is that **the workflow is represented and identified explicitly**, rather than relying on an invisible context existing only within a connection or session.

~~~text
Client                       API / Data Source
   |                                 |
   |-- POST /checkouts ------------->| create resource chk-51
   |<-- 201 + Location --------------|
   |                                 |
   |-- GET /checkouts/chk-51 ------->| read status READY
   |<-- 200 + status ----------------|
   |                                 |
   |-- POST /checkouts/chk-51/confirmations -->
   |<-- 2xx or business error per contract
   |                                 |
   |-- GET /checkouts/chk-51 ------->| read new status
   |<-- 200 + status ----------------|
~~~

## 5. Authentication: Cookies, Server Sessions, and Tokens

An API must determine **who is calling and what they are allowed to do**. Stateless does not mean "no login required", "must use JWT", or "cannot use cookies".

### 5.1. Cookies and Server Sessions

A web application might sign in and receive:

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-session-id; Secure; HttpOnly; SameSite=Lax; Path=/
Content-Type: application/json

{ "signedIn": true }
~~~

On subsequent requests, the browser sends the matching cookie:

~~~http
GET /v1/profile HTTP/1.1
Host: api.example.com
Cookie: sid=opaque-session-id
~~~

The server looks up `sid` in a session store to determine identity, permissions, and session expiration. This is an **application-layer stateful mechanism** and works completely over HTTP. If the session store lives on only one machine, routing requests across servers may require **session affinity** or a shared session store; each choice carries its own cost and failure modes.

In the cookie example, `Secure` ensures the cookie is sent only over appropriate secure connections; `HttpOnly` restricts access from JavaScript; `SameSite` helps mitigate certain cross-site contexts. These attributes **do not replace** HTTPS, authorization checks, and **CSRF** defenses when authenticating with cookies. The `SameSite` mode must be chosen to match the application and login flow.

### 5.2. Bearer Token on Every Request

System-to-system integration APIs commonly require every request to send:

~~~http
GET /v1/orders/ord-781 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

The server uses the token, configuration, and relevant data to authenticate the caller and then check permissions for order `ord-781`. The token can be an **opaque string** requiring lookup or a **structured token** such as a signed JWT, depending on the auth architecture.

**JWTs do not automatically make an entire system strictly stateless.** Some JWT verification can happen locally with the right keys, yet the system may still need data on permissions, token revocation, account changes, signing keys, tenants, or access policies. JWTs also require validating signature, `iss`, `aud`, expiration, and related claims—never merely decoding the payload and trusting it.

Conversely, an **opaque token** requiring lookup or introspection can still be sent independently on every request. Needing a shared auth store differs from a server having to remember "which step of a previous conversation the client is on."

### 5.3. Statelessness and Authentication Ask Two Different Questions

| Question | Focus |
| --- | --- |
| Does the current request contain enough info to be understood? | **Request context / stateless constraint** |
| Is this identity valid? | **Authentication** |
| Is this identity permitted to view order `ord-781`? | **Authorization** |
| Must valid credentials be sent on subsequent requests? | **Authentication scheme contract** |

If credentials are missing or invalid, the API can return **401 Unauthorized** with a `WWW-Authenticate` challenge matching the HTTP authentication scheme. If the identity is valid yet lacks permission on the resource, typically return **403 Forbidden**, or 404 when policy requires hiding the resource's existence.

Never put tokens in URLs/query strings since URLs often appear in logs, history, and intermediaries. Never put secrets into error responses. Every request must verify permissions on the **specific resource/tenant**, even if the client was authenticated previously.

## 6. Business State Still Must Be Stored and Kept Consistent

HTTP statelessness does not guarantee server data is valid or safe from concurrency races. For example, two systems update a delivery address simultaneously; without version checks, the later change can silently overwrite the earlier one.

An API can use **ETag and If-Match** for conditional updates:

~~~http
GET /v1/orders/ord-781 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "ord-781-v4"
Cache-Control: private, no-store

{
  "id": "ord-781",
  "status": "PENDING",
  "deliveryNote": "Deliver during business hours"
}
~~~

The client submits an update based on the version it read:

~~~http
PATCH /v1/orders/ord-781 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "ord-781-v4"

{ "deliveryNote": "Deliver after 5 PM" }
~~~

If the resource has already been updated to a newer version by someone else, the server can respond:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/resource-version-changed",
  "title": "Resource version changed",
  "status": 412,
  "detail": "The data has changed; fetch the latest version before updating.",
  "code": "RESOURCE_VERSION_CHANGED"
}
~~~

In this example, the client **carries the version condition in the current request**. The server uses the **durable state of the resource** to decide whether to allow the update. This remains aligned with a design that does not rely on a hidden conversational session.

**Note:** `If-Match` typically uses strong ETags to enforce write preconditions. `PATCH` and the `application/merge-patch+json` media type must be published as supported by the API; never infer support from the path alone. ETags do not replace transactions, permission checks, or business rules.

### 6.1. Independent Requests Do Not Mean Unrelated Requests

Clients can send an order ID, transaction ID, or `requestId` from an earlier response to reference real data. **Explicitly documented data dependencies** differ from **hidden conversational dependencies**. For example, a second request using an order ID created by the first request is normal; a problem only arises if the server requires "calling the first request on the exact same process" without stating so in the contract.

### 6.2. Application State Does Not Mean State Only Lives on the Client

There can be **client-side state** like a draft cart, UI selections, or tokens; and **server-side state** like orders, named carts, job progress, or business decisions. Where state lives depends on data nature, security, consistency, recoverability, and cross-device coordination needs.

If the client holds prices, access rights, or payment outcomes in submitted payloads, the server must still verify critical values. Statelessness does not mean "trust every state the client sends."

## 7. Timeouts and Retries: Independent Requests Do Not Mean Operations Did Not Run

A common flawed assumption is: "I didn't receive a response, so the server didn't do anything and I can retry." In reality:

~~~text
Client                     API                     Database
   |                        |                         |
   |-- POST /orders ------->|                         |
   |                        |-- INSERT order -------->|
   |                        |<-- COMMIT succeeded ----|
   |   connection dropped   |                         |
   X<-- 201 Created --------|                         |
   |                        |                         |
   |-- POST /orders again ->| May create second order |
~~~

HTTP does not automatically guarantee **exactly-once execution** of business actions. On a timeout, at least three outcomes are possible: the server never received the request; the server received it and failed; or the server completed it and the response was lost. The client usually **cannot tell for sure** from the network error alone.

### 7.1. Using Idempotency Per the Contract

An API may support an `Idempotency-Key` header to recognize repeated submissions of **the same business intent**:

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: partner-a-create-781

{
  "externalOrderId": "partner-a-781",
  "items": [{ "sku": "BOOK-01", "quantity": 2 }]
}
~~~

When implementing this mechanism, the server must clearly decide:

1. **Key uniqueness scope:** per account/partner, per operation, or system-wide?
2. **Key retention period:** how long are results kept, and within what window can clients retry?
3. **Same key with different payload:** reject with a contract error or handle per what rule?
4. **In-flight request:** what status is returned, and how does the client poll/check?
5. **Atomicity:** key recording and side effects must be coordinated to prevent duplicate execution under concurrent requests.

This is an **application-layer** mechanism and may require storing key state in a database or shared store. It **does not conflict** with HTTP statelessness: the request carries the intent ID itself, and the server looks up the **identified transaction state**.

A complementary option is a partner-unique `externalOrderId` combined with an order lookup API. Do not assume that merely having a field named like an ID implies the server enforces a uniqueness constraint.

### 7.2. Safe and Idempotent Method Properties

| Method | Typical Semantics | Retryability |
| --- | --- | --- |
| **GET** | Read resource; *safe* and idempotent per HTTP | Usually retryable on transient errors if contract and load allow |
| **PUT** | Replace/create target resource state; idempotent in intended effect | Safer to retry the exact request, though preconditions/races still matter |
| **DELETE** | Request removal of resource association; idempotent in intended effect | Repeated calls may return different statuses while target effect stays unchanged |
| **POST** | Submit content for resource processing; not idempotent by default | Needs deduplication policy or outcome lookup for write operations |
| **PATCH** | Apply partial modification; not idempotent by default | Depends on patch semantics and update preconditions |

**Idempotent** means multiple identical requests have the **intended effect** of a single request, not that responses must be identical or that no logs are produced. `POST` does not become idempotent simply by running over HTTP or being labeled RESTful.

When retrying, clients must distinguish permanent request errors (validation, missing permissions) from transient failures (503, timeouts). Policies must bound retry count, total duration, and apply **exponential backoff + jitter** where appropriate to avoid amplifying load.

## 8. Caching: A Useful Kind of HTTP State

Stateless does not mean "cannot cache". Caches store **received representations** according to HTTP rules to reduce latency and origin load.

Example with a public catalog:

~~~http
GET /v1/catalog HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-v8"

{
  "version": 8,
  "products": [
    { "id": "BOOK-01", "name": "Notebook" }
  ]
}
~~~

If the client already holds the representation with that ETag, it can validate:

~~~http
GET /v1/catalog HTTP/1.1
If-None-Match: "catalog-v8"
~~~

When the representation has not changed, the server may return **304 Not Modified** without resending the body. The client reuses its stored copy. When data changes, the server returns 200 with the new representation and ETag. This is **cache state**, not the server remembering "which step the client is on".

For user-specific data or sensitive information, apply proper cache directives such as `Cache-Control: private` or `no-store` depending on protection level and application needs. `Authorization` headers and shared cache rules must follow HTTP; never mark personalized responses `public` just for performance.

Besides HTTP caching, systems may use internal caches for permission lookups, frequently read data, or computed results. Internal caches must enforce refresh policies and tenant isolation, yet having a cache does not turn HTTP into a sessionful protocol.

## 9. Statelessness Aids Scaling, Yet Data Architecture Still Matters

Consider an API running across multiple instances behind a load balancer:

~~~text
                          +---------------------+
Client ---- HTTP -------->|    Load Balancer    |
                          +---+------+-----+----+
                              |      |     |
                              v      v     v
                            API A  API B  API C
                              |      |     |
                              +------+-----+
                                     |
                                     v
                           Database / shared store
~~~

If requests carry sufficient information and every instance can access required resources, the load balancer can route to any server **without remembering which machine the client hit previously**. This is the architectural benefit commonly tied to statelessness: easier load balancing, instance recovery, and rolling replacements.

However:

- **Business data still needs consistency.** Two instances editing the same order can hit race conditions; transactions, version checks, or coordination are required.
- **Shared session stores** allow stateful apps to run across machines, yet introduce availability and latency dependencies.
- **Sticky sessions / session affinity** can reduce instance switching in some models, yet create single-node dependencies and complicate failure recovery.
- **Caching, rate limiting, and idempotency** may need coordination across instances; keeping them only in per-instance RAM can make limits and deduplication inconsistent.
- **Statelessness does not guarantee speed or zero errors.** Each request might still query a database, validate tokens, or call another service. Account for latency, load, timeouts, circuit breakers, and observability.

An API can be stateless at its request-handling tier while relying on **durably stateful** components behind it. That stateful layer is essential to the business and must be engineered for fault tolerance.

### 9.1. Request IDs and Tracing Are Not Business Sessions

A gateway may attach `X-Request-Id` or trace context to each request. These identifiers help link logs/traces across services and investigate 500/503 errors; they **do not prove user identity** and must never serve as credentials. Multiple requests in one business workflow can each carry their own request ID.

### 9.2. Rate Limiting Requires State Without Breaking Request Independence

To enforce "60 requests/minute per client", the server must track call counts within a time window. This is **operational state**, not hidden conversational context like "next step of the cart". When exceeding quota, the API can return **429 Too Many Requests**, optionally with `Retry-After` per contract. Across multiple instances, rate counters need appropriate coordination or distribution.

## 10. Scenario: Asynchronous Order Processing with Explicit State

Long operations like generating shipping labels or exporting reports do not have to finish within the same HTTP connection. The API can accept the request and create a **job resource**:

~~~http
POST /v1/reports HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: report-partner-a-2026-11

{ "month": "2026-11" }
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job-507
Content-Type: application/json

{
  "jobId": "job-507",
  "status": "QUEUED",
  "statusUrl": "/v1/report-jobs/job-507"
}
~~~

The client polls in a separate request:

~~~http
GET /v1/report-jobs/job-507 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

The response may show the job is `RUNNING`, `SUCCEEDED`, or `FAILED`. These values are the **business state of the job**, stored and published by the server. The client does not need to keep a connection open for the server to remember the earlier request; it only needs the job ID, access permissions, and polling rules.

**202 Accepted** means the request was accepted for processing; it **does not guarantee** the job will succeed. The contract must describe terminal states, result retention, polling limits, how to retrieve the report, and failure handling. Never turn `202` into a false signal meaning "the report is already generated".

## 11. Error Design and Resilience by Request Context

An integration client must distinguish **invalid requests**, **missing authentication**, **missing permissions**, **state conflicts**, and **system failures**. That does not depend on whether the API uses sessions.

| Scenario | Typically Appropriate HTTP Status | Client Action |
| --- | --- | --- |
| Missing/invalid credentials | **401 Unauthorized** | Obtain valid credentials via an authorized flow |
| Valid identity lacking permission on order | **403 Forbidden** or 404 to hide resource | Check permissions; do not loop indefinitely |
| Request missing ID or invalid data | **400 Bad Request** or **422 Unprocessable Content** per contract | Fix the request |
| Order state forbids confirmation | **409 Conflict** | Re-read state and adjust workflow |
| `If-Match` no longer matches | **412 Precondition Failed** | Fetch new resource version |
| Quota exceeded | **429 Too Many Requests** | Slow down and follow wait hints if present |
| Service temporarily unavailable | **503 Service Unavailable** | Consider controlled, safe retries |
| Gateway waited too long on upstream | **504 Gateway Timeout** | Cannot conclude whether side effects occurred |

A consistent error format like **Problem Details** (RFC 9457) can supply `type`, `title`, `status`, `detail`, and API-defined extension `code` or `requestId` fields. Avoid branching program logic on human-readable messages, as wording may change or be localized.

When a request was partially processed or the connection dropped mid-flight, **network/timeout errors do not reliably indicate business state**. Lookup and deduplication mechanisms per the contract are required.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Stateless means the server cannot save orders." | The server still saves resources; stateless refers to interaction session context |
| "HTTP/2 keeps one connection open so HTTP becomes business-stateful." | Connections/streams hold transport state, not automatic business sessions |
| "Cookies cannot be used on stateless HTTP." | Cookies add application-layer state; HTTP supports transporting cookies |
| "Using cookies always means server-side sessions." | Cookies can hold self-describing values or IDs pointing to a session store, depending on design |
| "Using JWT makes a system completely stateless and secure." | Permissions, revocation, key rotation, storage, and claim checks still apply |
| "Stateless means no database or cache is needed." | Persistent data and caches remain essential for business logic and performance |
| "Every request is independent so any POST can be retried." | Independent requests do not guarantee idempotency or non-execution |
| "Step 1 already ran, so step 2 doesn't need an ID." | If step 2 acts on a resource, identify it via an explicit contract |
| "A stateless system has no rate limits." | Rate limits are operational state stored outside individual request handlers |
| "HTTP statelessness means all HTTP APIs are RESTful." | REST imposes additional architectural constraints and conditions |

## 13. Case Study Exercises

### Scenario A: Two Servers Handle Two Requests

A client sends `POST /v1/checkouts` and receives `chk-51` from API A. Next, the load balancer routes `POST /v1/checkouts/chk-51/confirmations` to API B. API B reads `chk-51` from a shared database.

**Question:** Does the fact that API B has never seen this client before necessarily cause an error?

**Explanation:** No. If the request carries the ID, credentials, and required payload, API B can authenticate, authorize, and query the resource state in the database. Consistency and side effects still need control, yet there is no need to "remember" the client from the prior call.

### Scenario B: A Request That Omits the ID

A client first calls `POST /select-order` so the server stores `ord-781` in a session. Next, it calls `POST /confirm` without specifying an order. On a new server, the session existed only in the old machine's RAM.

**Question:** Is the problem in HTTP or in the application design?

**Explanation:** It is a **dependency on local session state** chosen by the application. HTTP delivers valid requests, yet the architecture cannot process them independently on another machine without session affinity, shared storage, or updating the contract to pass the resource ID explicitly.

### Scenario C: Retry After Timeout

A client uses `POST /v1/orders` to create an order. The server committed, yet the response was lost. The client plans to resend the exact same body without a deduplication key.

**Question:** Does "HTTP statelessness" guarantee the order will not be created twice?

**Explanation:** No. Statelessness does not guarantee exactly-once execution. Contract-level idempotency or a lookup API using a unique business identifier is required.

### Scenario D: JWT and Changed Permissions

An unexpired JWT is sent on every request by a client, yet the user's permission to view orders was just revoked.

**Question:** If JWT signature verification succeeds, can viewing orders be allowed by default?

**Explanation:** No. The system must enforce its designed authorization policy. It may need current permission lookups, token revocation, or an explicitly accepted validity window; verifying a signature alone does not answer authorization completely.

## 14. Checklist for Designing Stateless-Oriented HTTP APIs

- [ ] Every request contains all necessary resource identifiers, data, and authentication context.
- [ ] The server clearly separates **resource state** from **interaction session state**.
- [ ] Multi-step workflows expose explicit IDs/states and recovery steps after interruptions.
- [ ] Requests do not rely on landing on the same instance or same connection, unless intentionally accepted and documented as a constraint.
- [ ] If cookies/sessions are used, TTL, storage, cookie flags, CSRF defense, and expiration recovery policies exist.
- [ ] If bearer/JWT tokens are used, signature/claim validation and current authorization checks are enforced appropriately.
- [ ] Write operations define deduplication rules, update preconditions, and post-timeout status lookup.
- [ ] Caching/ETags have proper policies for freshness, access control, and sensitive data.
- [ ] Rate limits, timeouts, retries, and handling of 429/503/504 are clearly published.
- [ ] HTTP codes and error payloads are consistent so clients act deterministically without parsing prose wording.
- [ ] Logs/tracing track requests without treating request IDs as authentication credentials.
- [ ] Tested against load balancing, post-timeout requests, race conditions, and business state transitions.

## 15. Key Takeaways

**HTTP statelessness** means the protocol does not inherently maintain a business session between requests. **REST statelessness** is a stricter architectural constraint requiring every request to carry complete interaction context, while the server still stores resources and business data. **Network connections, login sessions, tokens, carts, orders, caches, idempotency records, and rate-limit counters** are distinct kinds of state that must be understood at their respective layers.

Good integration API design does not try to "eliminate all state"; it decides **which state exists, who owns it, how it is identified, how long it lives, and how it recovers**. When those rules are explicit, clients and servers handle request–response flows, errors, retries, security, performance, and version changes predictably.

**Reference reading:** RFC 9110 (*HTTP Semantics*); RFC 9111 (*HTTP Caching*); RFC 6265 (*HTTP State Management Mechanism*, cookies); RFC 9457 (*Problem Details for HTTP APIs*); Roy T. Fielding, *Architectural Styles and the Design of Network-based Software Architectures*, Chapter 5 (REST). Endpoints, policies, and data in this lesson are illustrative examples and should be verified against actual API contracts.
