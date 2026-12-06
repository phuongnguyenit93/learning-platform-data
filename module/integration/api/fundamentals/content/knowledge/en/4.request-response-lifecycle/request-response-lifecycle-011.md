# Interpreting a Request–Response Exchange End to End

> **Chapter:** Request–Response Lifecycle and Network Failure Boundaries  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

An API call seems simple on the surface: an application sends a request and receives a response. Yet from the moment a user clicks a button until the app displays the outcome, data may traverse HTTP libraries, DNS, network connections, TLS, proxies, API gateways, business services, databases, and dependent services. At each hop, the request can be rejected, delayed, or lose its reply. **Receiving no response does not mean the server did nothing**, and **receiving an HTTP success does not necessarily prove all business work is complete**.

In the `INTEGRATION_API_FUNDAMENTALS` module, an API is treated as a **communication contract between systems**. Understanding the request–response lifecycle is the basis for designing data exchange, HTTP semantics, error reporting, versioning, security, reliability, performance, and compatibility according to integration needs.

After this lesson, you will be able to:

1. Walk through the stages of an exchange from when a client prepares a request until it processes the response.
2. Distinguish **network boundaries**, **HTTP boundaries**, and **business boundaries**; understand what each response proves.
3. Read requests/responses including method, URL, headers, body, status code, and correlation metadata.
4. Pinpoint where failures can occur across DNS, connections, TLS, gateways, services, persistence, and response return paths.
5. Explain timeouts, retries, idempotency, and uncertainty for requests with side effects.
6. Design example contracts, measure latencies, and write acceptance criteria for a request–response journey.

## 1. What does "a single API call" actually consist of?

Conceptually, a **request** is a message sent by a caller to a system to perform an operation or query; a **response** is a message returned by the system reporting the processing outcome per protocol and contract. In HTTP, the client typically initiates the request and the server emits the corresponding response.

A single HTTP call **is not** an atomic transaction across all systems. It is just one network exchange; business processing may span multiple internal steps, data writes, or calls to other APIs. With asynchronous processing, the initial response only confirms **the request was accepted**, while the final outcome arrives later.

### 1.1. Guiding example: creating a shipment request

Suppose a sales system has an `order-service`. When warehouse staff confirm packing is done, `order-service` sends a request to a carrier's API:

> "Accept a shipment creation request for this delivery of order `order-8245`. If resent due to a network drop, process only one intent per the agreed deduplication mechanism."

The carrier creates shipments asynchronously. It accepts the request, generates a request tracking ID, returns `202 Accepted`, and allows status queries afterward. This is a **fictional learning scenario**, not the contract of any specific carrier.

A journey may consist of:

1. Warehouse records packing; `order-service` decides a shipment must be created.
2. Client builds the HTTP request with data, authentication credentials, and deduplication key.
3. HTTP library resolves a connection path and sends the request over the network.
4. Gateway and shipping service authenticate, authorize, validate data, and check business rules.
5. Server durably persists a processing request and generates HTTP `202`.
6. Response returns over network hops; client decodes it, saves the tracking ID, and displays "creating shipment."
7. Client subsequently queries or receives notification of the final outcome: succeeded or failed.

Step (7) **is not inside the same initial request–response**, yet must be specified for the contract to serve the full business goal.

## 2. Actors and boundaries along the path

A typical system may look like this:

```mermaid
flowchart LR
    U[Warehouse staff] --> C[Application / order-service]
    C --> L[HTTP client]
    L -->|DNS, connect, TLS, HTTP| G[Reverse proxy / API gateway]
    G -->|Internal HTTP / RPC| S[Shipping service]
    S --> D[(Database)]
    S --> Q[Processing queue]
    Q --> W[Shipment creation worker]
    W --> D
    S -->|HTTP response| G
    G -->|HTTP response| L
    L --> C
```

This is an **illustrative topology**; not every API requires a gateway, queue, or multiple services. In smaller environments, a client may call one server directly; in larger ones, a request may traverse multiple proxy and service layers.

| Component | Responsibility in the exchange | Misconceptions to avoid |
| --- | --- | --- |
| **User / triggering system** | Initiates a business goal. | Users do not necessarily send HTTP requests directly. |
| **API consumer / HTTP client** | Builds requests, manages credentials and deadlines, receives and interprets responses. | Clients cannot deduce side effects solely from having or lacking a connection. |
| **DNS and network** | Helps locate endpoints and transports packets. | A successful connection does not prove the server processed business logic. |
| **TLS endpoint / reverse proxy / gateway** | May terminate TLS, route, perform preliminary checks, enforce load limits. | Proxies can generate responses themselves; not every HTTP status comes from the business service. |
| **API service** | Executes contract: auth, authorization, validation, processing, or orchestration. | HTTP `2xx` can carry different meanings depending on the contract. |
| **DB / dependent systems** | Stores data or performs supporting business operations. | Writing successfully in one system does not automatically synchronize all replicas. |
| **Async worker** | Continues executing work after the acceptance response. | A `202` response is not the worker's final outcome. |

In operations, each layer may have its **own timeouts, logs, metrics, and owners**. When an incident occurs, pinpoint which hop failed rather than labeling everything "API error."

## 3. First step: decide the operation and build the request

Before sending a single byte over the network, the caller must know whether it is **querying data**, **requesting a change**, or **sending a notification**. Choices of method, resource, payload, and responses must stem from business semantics.

### 3.1. Anatomy of an HTTP request

Example request to create a shipment request:

```http
POST /v1/shipment-requests HTTP/1.1
Host: shipping.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: shipment-attempt-8245
X-Request-Id: req-8245-01

{
  "shipmentRequestId": "shipment-attempt-8245",
  "orderId": "order-8245",
  "recipient": {
    "name": "Nguyen Van A"
  },
  "package": {
    "weightGrams": 850
  }
}
```

These headers and paths are **fictional examples**; `Idempotency-Key` and `X-Request-Id` must be supported and defined by the provider in the contract. An actual SDK or HTTP library may automatically add `Host`, compute content length, compress, or select the HTTP version.

| Component | Role | What the contract must define |
| --- | --- | --- |
| **Method**: `POST` | Asks the server to process data per resource semantics. | Side effects, resource creation, idempotency if any. |
| **Request target**: `/v1/shipment-requests` | Identifies the resource/interface called. | Version, identifier rules, paths, parameters, and allowed methods. |
| **Host / destination address** | Selects the service name to connect to. | Environments, endpoints, DNS/TLS policies, and routing. |
| **Authorization** | Carries authentication or access credentials per chosen mechanism. | Token issuance, scopes, expiry, and credential rotation. |
| **Content-Type** | Declares the format of the body **being sent**. | JSON/schema, character encoding, data formatting. |
| **Accept** | Lists representations the client can accept. | How the server picks return format if multiple are supported. |
| **Idempotency-Key** | Helps the server recognize retries of the same intent per dedicated contract. | Key scope, retention window, payload comparison, and duplicate replies. |
| **X-Request-Id** | Aids log correlation and investigating a single interaction. | ID generation/propagation rules; distinct from idempotency key. |
| **JSON body** | Data needed to process the request. | Types, required fields, size limits, validation, and usage permissions. |

### 3.2. Checks to perform on the client

The client should validate basic inputs to fail fast—for example, ensuring weight is a positive integer and the delivery ID was issued. However, **client-side validation does not replace server-side validation**: the receiver must still verify all values, permissions, and business preconditions against authoritative data.

The client must also establish a **deadline** (overall wait cap), retry rules, how `shipmentRequestId` is persisted, and what metadata accompanies the request for recovery. Never generate a new intent ID for each retry of the same delivery.

### 3.3. Distinguishing URL, query parameters, headers, and body

- **Path** typically identifies a resource or collection, e.g., `/v1/shipments/{id}`.
- **Query parameters** typically express filters, pagination, or query options, e.g., `?status=IN_TRANSIT&limit=20`.
- **Headers** carry protocol or contract metadata, such as auth, content negotiation, and request conditions.
- **Body** carries the operation's representation/payload, such as shipment request details.

Never send secret tokens in the URL when standard auth mechanisms are available: URLs appear in history, logs, referrers, and monitoring tools. When requests carry personal data, send only necessary fields over encrypted channels.

## 4. From client to server: domain names, connections, and TLS

Many developers rarely see this layer because HTTP libraries handle it. Understanding it helps separate network failures from business errors.

### 4.1. Finding the target and establishing the channel

For a typical HTTPS endpoint:

1. **Name resolution:** the client needs a network address for the domain name, obtained from DNS caches, resolvers, system config, or service discovery.
2. **Establishing or reusing a connection:** for HTTP/1.1 and HTTP/2 over TCP, the client opens or reuses a TCP connection, possibly via a proxy. HTTP/3 uses QUIC over UDP with its own setup flow.
3. **TLS handshake:** for HTTPS, both sides establish an encrypted channel and the client checks the certificate/hostname against trust config. TLS may terminate at an edge gateway, after which internal services communicate over separate protected channels.
4. **Sending the HTTP request:** the library encodes headers and body according to the negotiated protocol version.
5. **Receiving the response:** returns headers/status and possibly a body, depending on method, status, and contract semantics.

DNS resolution and TLS handshakes **do not occur on every request**. Connections may be reused; HTTP/2 multiplexes streams on one connection, and HTTP/3 uses QUIC. When measuring performance, distinguish cold connections from reused connections.

### 4.2. Failures before the business service is called

| Stage | Possible failures | Diagnostic meaning |
| --- | --- | --- |
| DNS | Name cannot be resolved, lookup timed out. | Client has no path to the endpoint; business service likely received nothing. |
| Connection | Connection refused, no route, connection reset. | Cannot prove whether a proxy/server received the request from a generic error message alone. |
| TLS | Invalid certificate, hostname mismatch, security negotiation failed. | Secure channel not established; never disable certificate verification as a "fix." |
| Proxy/gateway | Cannot route, load-shed/rate-limited, upstream unavailable. | Response may be generated by the gateway before the business service runs. |
| Body transfer | Connection drops while uploading. | Server may have received part or all of the body; only server logs tell for sure. |

An **HTTP status code** exists only when a valid HTTP response arrives. DNS errors, TLS errors, or TCP resets do not map automatically to `500`, `502`, or `504`; client libraries throw communication errors instead. Distinguish HTTP codes returned by proxies from transport failures lacking responses.

## 5. Gateways, proxies, and boundary policies

Before reaching business code, a request may traverse a reverse proxy, load balancer, WAF, or API gateway. These components typically handle **routing**, **preliminary auth**, **rate limiting**, **size limits**, **logging**, or **propagating trace metadata**.

For example:

- A gateway may return `413 Content Too Large` if the body exceeds configured limits before the service reads anything.
- A gateway may return `429 Too Many Requests` under rate limits; `Retry-After` may advise when to retry if configured.
- A gateway may return `502 Bad Gateway` on invalid upstream replies, or `504 Gateway Timeout` when upstream replies too slowly.
- A gateway may verify tokens before routing, yet the service must still enforce **business authorization** per resource and tenant.

These behaviors must align with the published contract: if gateway and service emit completely different error schemas, consumers struggle to classify errors and recover.

### 5.1. Trust boundaries with multiple proxies

A header like `X-Forwarded-For` can record client addresses across proxies, yet applications must not blindly trust client-sent headers. Configure **trusted proxies** and how source IPs are extracted per infrastructure. Similarly, tokens, trace IDs, and security headers must be handled cleanly at boundaries to avoid spoofing or leaks.

## 6. Server receives request: parsing, authentication, and authorization

Once the request reaches the service, processing usually involves multiple logical layers. Exact ordering depends on framework and design; below is an illustrative sequence.

### 6.1. Reading and validating the message

The server receives method, target, headers, and body, then checks:

1. **Protocol limits:** does the body exceed size limits, is `Content-Type` supported?
2. **Decodability:** is JSON valid, encoding correct, payload parseable?
3. **Schema/validation:** are required fields present, types valid, value ranges and lengths respected?
4. **Authentication:** who is calling, are credentials valid and unexpired?
5. **Authorization:** is that identity allowed to request shipment creation for this order/tenant?
6. **Business preconditions:** is the order packed, is there no active shipment for this delivery, are warehouse and address valid?

Ordering can be adjusted for security and cost. For instance, many systems authenticate early before reading large bodies; a gateway may enforce size caps before the service.

### 6.2. Distinguishing technical errors from business errors

| Situation | Classification | HTTP responses typically considered |
| --- | --- | --- |
| Malformed JSON or broken HTTP request | Cannot understand request | `400 Bad Request`. |
| Unsupported media type | Cannot decode per contract | `415 Unsupported Media Type`. |
| Missing/invalid authentication credentials | Unauthenticated | `401 Unauthorized`; note the HTTP name can be misleading. |
| Valid identity, not permitted to act | Insufficient permissions | `403 Forbidden`. |
| Syntactically valid data violating business rules | Content rules unmet | May be `422 Unprocessable Content` or a contract-specified code. |
| Request conflicts with existing state | Conflict | `409 Conflict` when appropriate. |
| Over rate limit | Rate limiting | `429 Too Many Requests`. |
| Unexpected server failure | Server-side error | `500 Internal Server Error` or other appropriate code. |

**There is no single universal mapping from every business error to one HTTP status.** Providers must choose semantically accurate codes, document a stable error schema, and provide details helping consumers fix data, wait, retry, or escalate.

### 6.3. Example response on data rejection

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://shipping.example.test/problems/invalid-package",
  "title": "Package information is invalid",
  "status": 422,
  "code": "INVALID_PACKAGE_WEIGHT",
  "detail": "Package weight must be greater than 0.",
  "requestId": "req-8245-01"
}
```

This is an **illustrative error schema** using the Problem Details media type. Extension fields like `code` or `requestId` must be defined in the contract. Never return stack traces, credentials, or sensitive data in error messages.

## 7. Executing business logic and interacting with dependent systems

After validation, the server has not necessarily finished the request. The service may need to:

- Verify order ID and partner permissions against a source of truth.
- Check the idempotency key and state of prior matching intents.
- Save the shipment request record in the DB.
- Enqueue a task for a worker to create the shipment asynchronously.
- Call another service, inspect results, or coordinate multiple states.

In this example, the server must determine **at what level it accepted the request** before returning `202`. A reliable contract can commit that upon returning `202`, the request and tracking code are durably stored so processing can continue. However, **`202` itself does not guarantee this durability**; it must be explicitly documented and implemented.

### 7.1. Transaction boundaries do not automatically span the network

Suppose a service writes to its DB and loses the connection before replying. The caller sees only a timeout; **it cannot conclude the DB did not commit**. If the service also called external systems, those systems may have partially processed as well.

A DB transaction guarantees only what that DB committed within its own scope. It does not wrap outbound HTTP calls, message brokers, emails, or independent DBs. Multi-step flows require intermediate states, outboxes, compensation, or business reconciliation.

### 7.2. Do side effects happen before or after the response?

Three common models:

| Model | What can the first response state? | What to clarify |
| --- | --- | --- |
| **Synchronous completion** | `201 Created` when the resource is genuinely created per contract. | Which side effects committed, and is there a version/URI to read back? |
| **Asynchronous acceptance** | `202 Accepted` and `operationId` or `statusUrl`. | Processing time, terminal states, final errors, lookup, and notifications. |
| **Multi-step partial execution** | May return process-specific state. | Which steps completed, rollback/compensation support, where state is observable? |

Never return `status: SUCCESS` in the body just because a task entered a queue. Distinguish `ACCEPTED` / `PROCESSING` / `SUCCEEDED` / `FAILED` or agreed equivalents.

## 8. Server builds the HTTP response: status, headers, and body

If the request is valid and the processing record is saved per contract, the server constructs the response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/shipment-requests/shipment-attempt-8245
Cache-Control: no-store
X-Request-Id: req-8245-01

{
  "shipmentRequestId": "shipment-attempt-8245",
  "processingStatus": "PENDING",
  "statusUrl": "/v1/shipment-requests/shipment-attempt-8245"
}
```

| Component | Role in response |
| --- | --- |
| **HTTP status** | Reports the processing outcome **of this HTTP exchange** per standard and contract semantics. |
| **Content-Type** | Declares the representation format of the returned body. |
| **Location** | May point to a related resource/tracking URI per API convention; meaning depends on status and contract. |
| **Cache-Control** | Guides caches; for sensitive/status data that should not be cached arbitrarily, `no-store` is an option. |
| **X-Request-Id** | Helps receiver and operations locate logs/traces for this exchange. |
| **Body** | Carries IDs, status, data, or errors per agreed schema. |

`Content-Type` describes **what is in the response**; `Accept` expresses what format the client prefers. They do not replace each other. HTTP allows bodyless responses like `204 No Content`; therefore, clients must branch on status and contract rather than blindly calling `response.json()`.

### 8.1. Common lifecycle-related status codes

| Status | Typical situation | Proper understanding |
| --- | --- | --- |
| `200 OK` | Returns query result or successful action with representation. | Check schema to see if data represents a terminal business state. |
| `201 Created` | Resource created successfully. | Clarify new URI/ID and initial state per contract. |
| `202 Accepted` | Accepted for processing, not necessarily finished. | Client needs a way to track or determine final outcome. |
| `204 No Content` | Success with no response body. | Do not attempt to parse a JSON body. |
| `304 Not Modified` | Conditional cache validation result: representation unchanged per validator. | Not an error; usually carries no representation body. |
| `400/401/403/404/409/422` | Various invalid requests, auth, missing resources, or state conflicts. | Classify by semantics; do not reuse one code for everything. |
| `429 Too Many Requests` | Client exceeded applied rate limit. | Consider `Retry-After` and backoff if contract supports it. |
| `500 Internal Server Error` | Unexpected server failure. | Does not prove side effects did not happen. |
| `502 Bad Gateway` | Gateway received invalid upstream reply or upstream failure per gateway logic. | May occur after upstream partially executed. |
| `503 Service Unavailable` | Service temporarily unavailable. | May carry `Retry-After`; bound retries. |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream. | Does not prove upstream did not process or rolled back. |

Never conflate **transport error codes** (e.g., TLS failure), **HTTP codes** (e.g., `503`), and **business error codes** in the body (e.g., `INSUFFICIENT_STOCK`). Clients may need all three layers to choose their next action.

## 9. Response travels back over the network and is handled by the client

Generating a response on the server does not guarantee the client receives it. The response still has to:

1. Traverse proxies/gateways, which may add headers, compress, or apply policies.
2. Travel across an active network connection.
3. Have headers read first by the client library, then body read via streaming/buffering.
4. Be validated by the app for status, `Content-Type`, schema, and data.
5. Trigger business updates: persist `shipmentRequestId`, set status to "processing," poll, or await events.

### 9.1. Receiving headers does not mean reading the full body

For large or streaming responses, a client can receive status and headers before downloading the entire body. Dropping the connection mid-stream can yield incomplete JSON or truncated files. Thus **time to first byte**, **header receipt time**, **full body read time**, and **parse time** are separate milestones.

Applications must handle truncated bodies, wrong `Content-Type`, or schema mismatches. Receiving `200 OK` headers does not guarantee usable, valid data.

### 9.2. "Client received response" still differs from "user saw it"

Even after parsing succeeds, the app may need to update its own DB, refresh caches, or render UI. A successful API call does not prove warehouse staff saw the tracking number. If business requirements demand display confirmation, define an independent client/UI milestone separate from HTTP completion.

## 10. Sequence diagram of a full exchange

Combined diagram of the **initial request–response** and its boundary with subsequent async processing:

```mermaid
sequenceDiagram
    autonumber
    actor User as Warehouse staff
    participant App as Order Service
    participant Net as HTTP client / network
    participant Edge as Gateway
    participant API as Shipping API
    participant DB as DB / Queue
    User->>App: Confirm packing complete
    App->>App: Prepare JSON, token, deadline, idempotency key
    App->>Net: POST /v1/shipment-requests
    Note over Net,Edge: DNS, connect, TLS (if needed)
    Net->>Edge: HTTP request
    Edge->>Edge: Check routing / limits
    Edge->>API: Forward request
    API->>API: Parse, auth, authorize, validate
    API->>DB: Save request per idempotency rules
    DB-->>API: Recorded
    API-->>Edge: 202 + requestId + PENDING
    Edge-->>Net: HTTP response
    Net-->>App: Response received, parsed cleanly
    App-->>User: Creating shipment
    Note over App,API: Final result arrives in a separate exchange
    App->>API: GET status by requestId (later)
    API-->>App: SUCCEEDED + shipmentId (when finished)
    App-->>User: Display shipment tracking ID
```

This is one **valid hypothetical journey**. If the gateway rejects the token, the service is never called. If the server saves the request yet the response is lost on return, the client may see only a timeout even though the work was accepted. Error branches must be designed alongside the happy path.

## 11. Failure boundaries: what can be known for sure?

A failure seen from the client must be analyzed up to the **furthest point with positive evidence**.

| Failure stage | Client observation | What can be asserted | What **cannot** be inferred alone |
| --- | --- | --- | --- |
| DNS unresolved | Domain error, no HTTP response. | No suitable address found to connect on this attempt. | Business API is down. |
| Connect/TLS failed | Connection or server-auth error. | No complete HTTP exchange happened on that connection. | No retry copy was ever processed. |
| Gateway rejected with response | HTTP `401`, `413`, `429`… | The status-emitting layer decided per its policy. | Business service ran; check response source. |
| Service returned validation error | HTTP `4xx` and error body. | Server read enough to evaluate the request per contract. | Safe to retry the same payload unchanged. |
| Service processing, client timed out | Timeout or abort, no complete response. | Client received no result within its deadline. | Provider did not act, rolled back, or wrote nothing to DB. |
| Gateway returned `504` | Gateway timeout response. | Gateway got no upstream reply within its limit. | Upstream did not complete side effects. |
| Server returned `202` | Valid HTTP response with ID. | Request accepted at the published contract level. | Final business outcome succeeded. |
| Server returned `201` yet body severed | Saw status, body parse failed. | Server emitted creation status per its contract. | Client holds full ID/representation; needs lookup if missing. |
| Client parsed OK, local save failed | App logged error post-network. | Response reached the app. | Local data/UI matches server state. |

### 11.1. The most dangerous case: lost response after writing

Suppose:

```text
10:00:00.000  Client sends POST to create shipment request (key K).
10:00:00.120  Provider receives, validates, persists request K.
10:00:00.180  Provider emits HTTP 202 + requestId.
10:00:00.190  Network connection drops before client receives full response.
10:00:02.000  Client wait expires and client sees only a timeout.
```

From the client's view: **unknown** what the server did. From the provider's view: request K is recorded. If the client invents key K2 and submits a new business request, duplicates can occur. The right action depends on contract: resend **same intent and key K**, look up by stable business key, or reconcile before proceeding.

### 11.2. Does canceling the request on the client cancel business work?

`AbortController`, closing a browser tab, network loss, or proxy timeouts stop waiting for the response and sever transport. **They do not automatically roll back committed transactions or stop workers that accepted jobs.** Genuine business cancellation requires a dedicated cancel operation and state-based acceptance rules.

## 12. Timeouts as a multi-hop time budget

A call consumes time in DNS, connecting, TLS, uploading the request, waiting for service processing, receiving the response, and parsing the body. With proxies or downstream APIs, each layer can enforce its own timeout.

| Limit type | What does it track? | Consequence if exceeded |
| --- | --- | --- |
| **Connect timeout** | Time to establish a connection per client/library. | May not have sent the request over that connection. |
| **TLS handshake timeout** | Time to finish secure handshake, if configured separately. | Secure channel not ready. |
| **Read / response timeout** | Time waiting for reply or data per library definition. | Complete response not received on time; server may already have processed. |
| **Total deadline** | Overall time client allocates to an exchange or retry chain. | Client stops waiting; reveals nothing about final business state. |
| **Gateway/upstream timeout** | Time proxy waits on backend service. | Proxy may return `504` or close connection per config. |
| **Business deadline** | Deadline for business task completion per requirements. | May trigger expired state, error/compensation handling, or reconciliation. |

**No universal "timeout = 5 seconds" applies identically across every library.** Some libraries bound only read gaps, some support overall deadlines, and some layers continue working after the client expires. Engineering teams must document which layer enforces which limit.

### 12.1. Example time budget

Suppose a user journey has a **3-second** budget for the initial exchange (**illustrative only**, not an SLO). Calling dependent APIs must leave time for connections, processing, and returning the response. You cannot give every downstream a 3-second timeout and expect the whole chain to stay under 3 seconds.

With two sequential steps of latencies `L1` and `L2`, actual duration is roughly:

\[
L_{\mathrm{total}} = L_{\mathrm{client}} + L_{\mathrm{network}} + L_{\mathrm{gateway}} + L_1 + L_2 + L_{\mathrm{return}}
\]

Include parse/measurement overhead and queue waits when significant. With parallel calls, total time usually tracks the slowest branch plus overhead rather than summing all calls. Timeout, retry, and caching policies must serve the **end-to-end budget**, not merely optimize isolated services.

### 12.2. Retrying properly

Retry only when errors may be recoverable, within allowed time and load limits:

- **`GET`** generally has safe side-effect semantics in HTTP, yet retries must still be bounded to avoid overload or rate limits.
- **`POST` with side effects** must have an idempotency contract, result lookup, or other mechanism ensuring safe resends; never blindly retry after every timeout.
- **Validation or permission failures** usually require fixing data/credentials before trying again.
- For **`429`** or **`503`**, check `Retry-After` if present and apply appropriate backoff.
- Retries need **backoff, jitter, max attempts, overall deadline, and stopping once final outcome is known**.

If multiple layers auto-retry simultaneously (SDK, gateway, service), downstream call volume can surge sharply. Coordinate policies across layers.

## 13. Idempotency: preserving intent across multiple submissions

**Idempotency** in a business operation guarantees that resending the same request under agreed rules **does not create unwanted additional side effects**. Distinguish:

- **HTTP-idempotent:** e.g., `PUT` and `DELETE` are defined idempotent by method semantics, though responses across calls need not match and apps still manage concurrency.
- **Business-idempotent:** a shipment-creation `POST` API can support idempotency keys so resending the same intent creates no extra shipments. This is an **application guarantee**, not a default property of every `POST`.

Example:

```text
Attempt 1: POST /v1/shipment-requests
           Idempotency-Key: shipment-attempt-8245
           → Provider records request; response is lost.

Attempt 2: POST /v1/shipment-requests
           Idempotency-Key: shipment-attempt-8245
           → Provider returns outcome of same intent per contract.
```

Questions to finalize:

1. Does the key scope to consumer, tenant, resource type, or another boundary?
2. How long does the key persist; after expiration, could resending create a new intent?
3. If the same key arrives with a different payload, what error does the system return?
4. If the first attempt is still in progress, what status does a subsequent call get?
5. If the first reply was lost, can the client query by a durable request ID?
6. If an order legitimately has **multiple deliveries**, how is each `shipmentAttemptId` distinguished?

**`X-Request-Id`, trace IDs, and idempotency keys are not the same thing.** Request IDs normally change per attempt to aid tracing; idempotency keys stay constant for the same business intent per contract.

## 14. Request–response lifecycles that do not necessarily mutate data

Not every API is a `POST`. A lookup call shares a similar lifecycle: build request, connect, route, authenticate, read data, build response, parse, and display. However, safety, caching, and read consistency semantics can differ.

### 14.1. Example GET and conditional caching

A client queries shipment status:

```http
GET /v1/shipments/ship-501 HTTP/1.1
Host: shipping.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

A response might be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "shipment-501-repr-v17"
Cache-Control: private, max-age=30

{
  "shipmentId": "ship-501",
  "status": "IN_TRANSIT",
  "sourceVersion": 17
}
```

If the client holds a valid validator, it can send:

```http
GET /v1/shipments/ship-501 HTTP/1.1
Host: shipping.example.test
If-None-Match: "shipment-501-repr-v17"
```

When conditions match and the representation is unchanged, the server may return `304 Not Modified` without resending the representation. This is a **conditional validation reply**, not a business error.

This example uses short-lived private caching **for illustration only**. For shipment statuses or sensitive data, pick `Cache-Control` based on required freshness, user scope, permissions, and data-sharing risks. `ETag` is an HTTP representation validator; **do not equate it automatically** with business version unless explicitly defined by the provider.

### 14.2. Read results may lag behind the source

A `GET` API may read from a cache or read replica. Receiving `200 OK` does not prove the client read the latest committed state at the source unless the contract guarantees it. If a write just finished and the user needs to see their own change, agree on a **read-your-writes** guarantee or suitable read path.

## 15. Security throughout the lifecycle

A request crosses multiple trust boundaries. Security is more than placing a token in a header.

| Stage | Security considerations |
| --- | --- |
| **Building request** | Never place secret tokens or sensitive data in URLs; minimize sent fields, validate input sources. |
| **Connection** | Use valid TLS with certificate/hostname checks; manage CAs and secure internal channels properly. |
| **Gateway** | Enforce access policies, size/rate limits, and trust headers only from identified proxies. |
| **Service** | Authenticate identity, authorize per object/tenant, prevent data leaks in errors or responses. |
| **Storage/queue** | Persist only needed data, control access, enforce retention, handle personal data per applicable requirements. |
| **Logs/traces** | Log correlation IDs, statuses, and timings; avoid logging access tokens, secrets, or full sensitive bodies. |
| **Response** | Return only authorized data, accurate `Content-Type` and cache policy; never leak one tenant's response to another. |

Never disable TLS verification or skip authorization just to make requests "work." If an API supports acting on behalf of a user, identify both the calling service, the represented user, and corresponding delegated permissions.

## 16. Observing the exchange via logs, metrics, and traces

To understand where time was spent and which hop failed, teams need **evidence linked to a single exchange**.

### 16.1. Three observability pillars

| Signal | Question answered | Examples |
| --- | --- | --- |
| **Logs** | Which steps did a single call traverse, and what failed? | Request ID, method, parameterized route, status, business error code. |
| **Metrics** | How are throughput, error rates, and latency distributions changing? | Requests per second, `4xx/5xx`, p95/p99 latency, timeouts, backlog. |
| **Distributed traces** | How did a request flow across gateway, service, and downstream? | Gateway span, validation work, DB calls, and dependent API calls. |

Standardized trace context conventions such as `traceparent` can be used across services. Every system still needs trusted config, sampling, and data-redaction policies. A trace ID **does not replace** a business intent ID, and generating correlation IDs alone does not find lost-response side effects.

### 16.2. Timing milestones to measure

Depending on infrastructure, measure:

- **Client total latency:** from initiating the call until full response receipt/read or deadline.
- **DNS/connect/TLS timing:** when provided by library and OS.
- **Gateway latency:** time gateway spent processing/waiting upstream.
- **Service processing time:** time service spent receiving, authenticating, validating, calling downstream, and building response.
- **Downstream latency:** individual DB queries or dependent API calls.
- **Time to first byte:** time until first byte of response, when measurable.
- **Business completion latency:** for `202`, from acceptance until the worker reaches a terminal outcome.

**Do not blindly sum timings across layers** because intervals can overlap or run in parallel. Define start/end milestones and use consistent measurement methods when comparing.

### 16.3. Example timeline for a call

Values below are **fictional**:

| Milestone | Elapsed from client start | What happens |
| --- | ---: | --- |
| T0 | 0 ms | Application builds request and initiates call. |
| T1 | 25 ms | Secure connection ready after setup steps. |
| T2 | 45 ms | Gateway receives request. |
| T3 | 65 ms | Service finishes auth and validation. |
| T4 | 145 ms | Service durably records request per contract. |
| T5 | 165 ms | Server emits `202` response. |
| T6 | 200 ms | Client finishes reading response and extracts `requestId`. |
| T7 | 2,300 ms | Worker finishes creating shipment; result queryable. |

**Initial HTTP latency** here is 200 ms; **business completion latency** is 2,300 ms from T0. Never report "API finished in 200 ms" if the business goal is an existing shipment. Depending on contract, fast reply and final completion each need separate targets.

### 16.4. What should be recorded during an incident?

A minimal support record may include `shipmentRequestId` intent ID, per-attempt request IDs, trace ID, send/receive timestamps, HTTP status or transport error, final business status, error codes, and update milestones. Remember to **record only necessary data**, limiting exposure of personal info and tokens.

## 17. Contract compatibility across every hop

Even when transport and connectivity work cleanly, consumers can fail due to **data contract changes**:

- Client sends a `serviceLevel` enum value the server does not yet support.
- Server changes a field from string to number, breaking the client parser.
- Response switches from synchronous `201 Created` to asynchronous `202 Accepted` while consumers still show instant success.
- Provider adds an `ON_HOLD` status that older consumers lack a branch to handle.
- Gateway changes error schema or cache policy that consumers depend on.

When API versions change, evaluate **both request/response structures and lifecycle semantics**: when a request counts as accepted, when final results arrive, which errors are retryable, idempotency windows, permissions, and data freshness.

Contract documentation may include **OpenAPI**, HTTP examples, schemas, error codes, idempotency, timeout guidance, versioning rules, and consumer–provider contract tests. A spec listing only endpoint names and JSON fields is insufficient to coordinate reliable network journeys.

## 18. Guide to reading a real call

When investigating an integration error, ask in order:

1. **What is the business intent?** Query or command? Does it have side effects? Which intent ID must persist across retries?
2. **What did the client send?** Do method, route, query, headers, `Content-Type`, body, credentials, and deadline match the contract?
3. **Was a connection formed?** Was there a DNS/TLS/connect failure, or did an HTTP response arrive?
4. **Who emitted the response?** Gateway or business service? Do IDs/traces/logs confirm?
5. **How far was the request accepted?** Parsing/validation, auth, durable persistence, or full business completion?
6. **What did the response contain?** Do status, headers, and body match schema and semantics? Did the client finish reading/parsing?
7. **What if no response arrived?** Can it be looked up by ID? Is retrying the same key safe? Is reconciliation needed?
8. **What should the user see?** HTTP outcome, intermediate state, or final business outcome?

### 18.1. Common pitfalls

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| "HTTP 200/201/202 all mean final success" | UI and workflows advance too early. | Interpret protocol outcome and business outcome separately. |
| "Timeout = never ran" | Retrying commands duplicates side effects. | Use idempotency keys, result lookups, reconciliation. |
| Setting downstream timeouts only, no overall deadline | Call chain exceeds user-acceptable wait time. | Design end-to-end time budgets and retry policies. |
| Assuming DNS failure is `500` | Misdiagnosis and blaming the wrong layer. | Separate transport exceptions from HTTP responses. |
| Skipping authorization because gateway authenticated | Tenants can read/write each other's data. | Enforce authorization at the resource-authoritative system. |
| Logging full requests/responses | May leak tokens and personal data. | Log only needed metadata and correlation IDs. |
| Client always calls `response.json()` | Breaks on `204`, empty bodies, or non-JSON replies. | Branch on status, schema, `Content-Type`, and body size. |
| Conflating HTTP latency with business latency | Misjudges performance of async APIs. | Measure acceptance and final completion separately. |
| Using `X-Request-Id` as deduplication key | Retries generate new IDs, causing unintended new commands. | Define idempotency by business intent. |
| Treating received headers as complete content | Data breaks when bodies truncate mid-transfer. | Verify full body download and valid parsing. |

## 19. Hands-on exercise: tracing a request–response for certificate issuance

**Context:** An online learning platform calls a certificate service API when a learner finishes a course. PDF generation takes several seconds, so the service replies immediately with `202 Accepted` and an `issuanceRequestId`. The platform occasionally hits timeouts or `503`; learners sometimes click "Issue certificate" again. The system must issue only one certificate per **valid course completion**, while allowing learners to retake the course and earn a new certificate per business rules.

Perform the following:

1. Write the HTTP request for `POST /v1/certificate-requests` with completion attempt ID, stable request code, authentication, and JSON body.
2. Draw a diagram or milestone table from client preparing request → connect → gateway → service → DB/queue → `202` → client parse → status lookup → UI downloading certificate.
3. Identify at least **four failure points**, including one before any HTTP response and one after the provider persisted the request.
4. Write retry policies for timeouts, `422`, `429` or `503`, and explain when to stop retrying.
5. Distinguish per-HTTP-attempt `requestId`, business-intent `issuanceRequestId`, and the issued certificate ID upon completion.
6. Propose two metrics: initial HTTP response latency and time from acceptance to PDF readiness. Note quantitative thresholds requiring confirmation.
7. Write at least three Given–When–Then acceptance criteria for happy path, lost response, and business/data error.

### 19.1. Suggested approach

| Question | Acceptable handling |
| --- | --- |
| What should the deduplication ID be based on? | Could use `(learnerId, courseId, completionAttemptId)` if business owners confirm one certificate per valid completion. |
| What does the app show after `202`? | `PENDING`/`PROCESSING` per contract; do not show download button until `ISSUED` and file is actually ready. |
| Timeout after sending `POST`? | Keep the same intent key, look up or safely resend per provider-supported mechanism. |
| `422` for invalid data? | Fix the data; do not blindly retry the same payload. |
| `429`/`503`? | Check `Retry-After`, apply backoff and overall deadline cap; prior outcome may still need checking. |
| Provider issued it, final reply lost? | Look up by durable ID or reconcile to learn outcome; never re-issue with a new ID. |
| Learner retakes course? | Create a new intent only for a newly valid completion per rules, never using HTTP attempt ID as business ID. |

**Criterion AC-01 — Acceptance must not be mistaken for completion**

```gherkin
Given a valid course completion with no corresponding certificate issuance request yet
When the client sends POST requesting certificate issuance
And the service returns 202 Accepted with issuanceRequestId and status PENDING
Then the client persists the tracking ID
And the UI displays processing in progress
And shows the download button only after final status is ISSUED and the file is ready
```

**Criterion AC-02 — Lost response still prevents duplicate issuance**

```gherkin
Given the provider recorded the certificate issuance intent yet the response was lost on the network
When the client resends the same intent using the agreed idempotency key
Then the system does not create an extra certificate for the same completion
And the client can determine the request ID and current status
```

**Criterion AC-03 — Data error must have clear handling**

```gherkin
Given a certificate issuance request missing the required completion attempt identifier
When the client sends the request to the API
Then the server returns a validation error matching the contract schema
And does not record an issued certificate for the invalid request
And the consumer receives an error code to fix the data before retrying
```

## 20. Checklist before concluding an exchange succeeded

- [ ] Know the business goal and semantics of the called method/resource.
- [ ] Request has URL, headers, body, auth, permissions, and identifiers matching the contract.
- [ ] Distinguished pre-HTTP-response errors from valid HTTP status errors.
- [ ] Know which gateway/proxy can block or emit responses itself.
- [ ] Service performed appropriate authentication, authorization, validation, and business precondition checks.
- [ ] Know whether the current reply represents **acceptance**, **completion**, **rejection**, or **unknown outcome**.
- [ ] For `202`, have a path to fetch final outcome, intermediate states, and failure handling.
- [ ] For requests with side effects, have retry/idempotency rules and lookup by stable intent ID.
- [ ] Timeouts are defined per layer with an end-to-end time budget.
- [ ] Client checks status, `Content-Type`, body/schema; handles empty or truncated bodies.
- [ ] Have appropriate logs, metrics, and traces to pinpoint failing hops without leaking secrets.
- [ ] Recognize initial HTTP latency differs from business completion time.
- [ ] Version/schema/status changes do not break semantics consumers rely on.
- [ ] Have acceptance criteria covering success, validation errors, lost responses, and safe retries.

**Key Takeaways:** a request–response exchange begins with **business intent and a prepared request**, traverses **connections, protocols, gateways, validation, and server processing**, and returns to the client as **status, headers, and body**. Any step can fail or lag. A reliable API must make explicit **what a response confirms and what remains uncertain**, so systems handle timeouts, retries, errors, terminal states, and access control properly while sustaining performance and compatibility per integration needs.
