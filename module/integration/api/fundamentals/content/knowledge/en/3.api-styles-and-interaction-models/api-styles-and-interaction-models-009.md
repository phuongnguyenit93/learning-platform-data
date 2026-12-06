# RPC and gRPC at the Conceptual Level of Operations and Contracts

## 1. Context: APIs Can Be Organized Around Operations

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is viewed as a **communication contract between systems**: the provider exposes capabilities that callers may invoke, along with rules covering data, errors, security, reliability, performance, and compatibility.

One familiar way to design APIs is around **resources**—for example, retrieving an order with `GET /orders/123` or creating one with `POST /orders`. Another approach organizes around **operations**—such as `GetOrder`, `ReserveStock`, `CalculateShippingFee`, or `ApproveInvoice`. That second mindset leads to **Remote Procedure Call (RPC)**.

With RPC, a caller invokes an operation provided by another system, much like calling a function:

~~~text
Result = Service.Operation(Parameters)

Examples:
stock = InventoryService.GetStock({ sku: "BOOK-42" })
reservation = InventoryService.ReserveStock({
  sku: "BOOK-42",
  quantity: 2,
  requestId: "checkout-9281"
})
~~~

This is a **conceptual illustration**, not mandatory RPC syntax. In reality, the call crosses a network, gets serialized, and can suffer timeouts, authentication errors, or service unavailability. A remote call **does not share the same characteristics** as an in-process function call.

**gRPC** is a specific RPC framework: it standardizes how services, calls, payloads, connections, and results are described and executed. In its most common configuration, gRPC uses **Protocol Buffers (Protobuf)** to define contracts and encode messages, runs over **HTTP/2**, and supports generating client/server code from a single shared definition.

Keep two concepts distinct:

| Concept | Nature | Central Question |
| --- | --- | --- |
| **RPC** | Interaction style: invoking an operation on a remote service | "What operations does the other system expose, what do they take, and what do they return?" |
| **gRPC** | Framework and protocol implementing RPC with explicit service contracts | "How are those operations described, called, transmitted, handled, and evolved?" |

Not all RPC uses gRPC—for instance, **JSON-RPC** is another RPC protocol. Conversely, gRPC is not synonymous with every API running over HTTP/2: gRPC defines its own message framing, metadata, status codes, and communication rules.

## 2. The RPC Mental Model: Service, Method, Request, Response

An RPC contract typically defines these elements:

1. **Service:** a group of capabilities belonging to a business domain, such as `InventoryService`.
2. **Method/operation:** an exposed action, such as `GetStock` or `ReserveStock`.
3. **Request message:** input data, field types, semantics, and validation rules.
4. **Response message:** returned outcome and guarantees of the operation.
5. **Error contract:** possible failures, error codes, and how clients should react.
6. **Interaction pattern:** single request–single response vs. multi-message streams.
7. **Operational contract:** authentication, authorization, deadlines, retries, idempotency, rate limits, and version compatibility.

Business example: an order system calls the WMS to **reserve two books**. The contract must clarify:

> `ReserveStock(sku, quantity, requestId)` asks the warehouse system to reserve a quantity of stock. If it succeeds, the response returns a reservation ID; if stock is insufficient, the client receives a specified business error. If the client receives no response, retrying must not create two reservations.

This description matters far more than merely seeing the method name `ReserveStock`. An operation signature describes the **shape** of a call; a full contract also specifies its **meaning and consequences**.

### RPC Does Not Turn the Network into an In-Process Function Call

An in-process function typically has its inputs and outcome immediately in memory. RPC must account for additional realities:

- **Network latency:** requests and responses take transit time and may stall or drop connections.
- **Partial failure:** the client runs normally while the server or gateway fails.
- **Ambiguous outcomes:** the server may execute the operation, then lose the response in transit, leaving the client unsure whether it succeeded.
- **Version skew:** client and server may run different versions of the contract at the same time.
- **Security boundaries:** requests must be authenticated and authorized by the receiving system.

Sound RPC design therefore demands reasoning about business semantics and reliability, not merely generating method-call stubs.

## 3. gRPC Describes Contracts Using `.proto` Files

A hallmark of gRPC is its **interface definition language (IDL)**. Using Protobuf, the provider authors a `.proto` file describing services, methods, and message types. Tooling generates client **stubs** and server **skeleton/base classes** across many programming languages from that single file.

### Inventory Service Contract Example

~~~proto
syntax = "proto3";

package warehouse.v1;

service InventoryService {
  // Read stock: one request, one response.
  rpc GetStock(GetStockRequest) returns (GetStockResponse);

  // Reserve stock: operation with side effects.
  rpc ReserveStock(ReserveStockRequest) returns (ReserveStockResponse);

  // Watch changes: one request, multiple responses.
  rpc WatchStock(WatchStockRequest) returns (stream StockUpdate);
}

message GetStockRequest {
  string sku = 1;
}

message GetStockResponse {
  string sku = 1;
  int64 available_quantity = 2;
  string version = 3;
}

message ReserveStockRequest {
  string sku = 1;
  int64 quantity = 2;
  string request_id = 3;
}

message ReserveStockResponse {
  string reservation_id = 1;
  string status = 2;
}

message WatchStockRequest {
  string warehouse_id = 1;
}

message StockUpdate {
  string sku = 1;
  int64 available_quantity = 2;
  string version = 3;
}
~~~

This is a valid `proto3` structural example, omitting full business rules, authentication, and error models. Fields like `request_id`, `status`, and `version` are included for design discussion; Protobuf itself **does not automatically guarantee** duplicate prevention or ordered updates.

Read the contract across two layers:

| Layer | Element in Example | Meaning |
| --- | --- | --- |
| **Operation layer** | `service InventoryService` | Group of exposed capabilities |
| | `rpc GetStock(...)` | Operation name and request/response types |
| | `returns (stream StockUpdate)` | Server sends a stream of messages instead of a single response |
| **Data layer** | `message GetStockRequest` | Input data structure |
| | `string sku = 1;` | Field `sku` of type string with field number **1** |
| | `int64 available_quantity = 2;` | 64-bit integer field with field number **2** |
| **Organization layer** | `package warehouse.v1` | Namespace, useful for organizing contract versions |

In Protobuf, numbers like `= 1`, `= 2` are **field numbers / tag numbers**, critical for binary encoding and backward compatibility. They are **not** default values. Never arbitrarily change or reuse a field number for a different meaning once a contract has been released.

### Stubs and Execution Flow

On the client side, generated code lets developers invoke a method like a strongly typed function. On the server side, the engineering team implements the handler logic for that method.

~~~mermaid
sequenceDiagram
    participant C as Order service
    participant CS as gRPC client stub
    participant S as gRPC server
    participant W as Warehouse logic
    C->>CS: ReserveStock(request)
    CS->>S: Encoded message over network
    S->>W: Validate and execute stock reservation
    W-->>S: Outcome or error
    S-->>CS: Response + RPC status
    CS-->>C: Call result or error
~~~

Developers work with `ReserveStockRequest` and `ReserveStockResponse` defined by the contract, while serialization/deserialization and transport are handled by the gRPC library. Even so, **validation, authorization, business logic, timeouts, and recovery** still must be designed and implemented explicitly.

## 4. Four gRPC Interaction Patterns

gRPC supports four call shapes distinguished by **the number of request and response messages**. This is a key advantage when choosing between short calls and continuous message exchange.

| Type | Request | Response | Fits When |
| --- | --- | --- | --- |
| **Unary RPC** | One message | One message | Order lookups, fee calculations, stock reservations |
| **Server streaming RPC** | One message | A stream of messages | Watching state updates, downloading large results in chunks |
| **Client streaming RPC** | A stream of messages | One message | Uploading telemetry series or data chunks and receiving a summary |
| **Bidirectional streaming RPC** | A stream of messages | A stream of messages | Continuous two-way exchange, event or device synchronization |

### 4.1. Unary: One Request, One Response

~~~proto
rpc GetStock(GetStockRequest) returns (GetStockResponse);
~~~

The client sends one `GetStockRequest` and receives one `GetStockResponse` on success. This maps most directly to traditional HTTP **request–response**.

~~~text
Client                         Server
  | ---- GetStockRequest ---->   |
  | <--- GetStockResponse ----   |
~~~

Best for short operations with deterministic completion. If an operation takes minutes, reconsider deadline design or switch to an asynchronous job model.

### 4.2. Server Streaming: One Request, Multiple Responses

~~~proto
rpc WatchStock(WatchStockRequest) returns (stream StockUpdate);
~~~

The client subscribes to a warehouse; the server pushes multiple `StockUpdate` messages over time.

~~~text
Client                         Server
  | ---- WatchStockRequest -->   |
  | <------ StockUpdate #1 --    |
  | <------ StockUpdate #2 --    |
  | <------ StockUpdate #3 --    |
  | <------ end of stream ---    |
~~~

The contract must state when the stream closes, whether time limits apply, how disconnects are handled, update ordering, and how to **resync missed events**. Streaming does not automatically preserve missed history across client reconnects.

### 4.3. Client Streaming: Multiple Requests, One Response

~~~proto
service TelemetryService {
  rpc UploadMeasurements(stream Measurement) returns (UploadSummary);
}

message Measurement {
  string device_id = 1;
  int64 measured_at_unix_ms = 2;
  double value = 3;
}

message UploadSummary {
  int64 accepted_count = 1;
}
~~~

The client sends multiple measurements in one call, then **closes its send stream** so the server can summarize the result. The contract must specify all-or-nothing vs. partial acceptance, volume limits, and what happens if the stream drops midway.

### 4.4. Bidirectional Streaming: Two Independent Streams

~~~proto
service SyncService {
  rpc SyncChanges(stream SyncRequest) returns (stream SyncResponse);
}

message SyncRequest {
  string event_id = 1;
  bytes payload = 2;
}

message SyncResponse {
  string event_id = 1;
  bool accepted = 2;
}
~~~

Client and server send messages at their own pace over the same RPC. There is no inherent requirement that **each client message must immediately receive one server message**. If the business flow needs 1-to-1 correlation or ordered acknowledgments, state that in the contract.

**Ordering note:** gRPC preserves message order in each direction of a single stream, yet does not unify messages across multiple connections, multiple producers, or multiple streams into a single global business order. Achieve that with **sequences/versions**, event IDs, and deduplication.

## 5. An RPC Contract Must Describe Operation Semantics

Method names and message types explain *how to call*; integrators also need to know *why to call and what the outcome guarantees*.

### 5.1. Separating Queries from Operations with Side Effects

| Method | Contract Meaning | Mandatory Questions |
| --- | --- | --- |
| `GetStock` | Read stock for an SKU | How fresh is the data? Which source is authoritative? Is it cached? |
| `ReserveStock` | Request reservation of a stock quantity | Can duplicate reservations occur? What error returns when out of stock? Do holds expire? |
| `ReleaseReservation` | Release an existing stock hold | Is repeating safe? What happens if the reservation ID does not exist? |
| `WatchStock` | Stream stock updates | Is an initial snapshot emitted? Can disconnected clients resume? |

**Method names** should use action-object verbs and avoid vague names like `Process`, `Execute`, or `HandleData`. Also avoid splitting a single business operation into too many tiny RPCs where network hops inflate latency and failure modes.

### 5.2. Data Rules Go Beyond Protobuf Types

For example, `quantity` has type `int64`, yet the type system **does not enforce** that it must be greater than 0. Likewise, `sku` is a string that could be empty.

The `ReserveStock` contract should specify:

- `sku`: required, valid product SKU; specify uppercase/normalization rules if any.
- `quantity`: positive integer; define maximum allowed limit.
- `request_id`: client-supplied unique identifier for the reservation intent; document duplicate-lock retention duration.
- `reservation_id`: identifier of the reservation created upon success.
- `status`: allowed enum/string values, meaning of each state, and future extensibility.

In `proto3`, pay attention to default scalar values and **field presence**. When a scalar field is omitted, getters in many runtimes return defaults such as an empty string or 0. If business logic must distinguish **"omitted"** from **"explicitly set to 0,"** model presence explicitly (e.g., using `optional` where appropriate) instead of inspecting raw getter values alone.

### 5.3. Atomicity and Task State

Suppose `ReserveStock` finishes synchronously. When the server returns success, what is guaranteed?

- Was the quantity reserved in the authoritative database?
- Does the reservation have an expiration time?
- Was a "reservation created" event already published?
- If payment fails afterward, who releases the reservation?

These belong to **transactional semantics** and must be documented. If `ReserveStock` merely enqueues a request, the method name and response should clarify `accepted/queued` status, result lookup, and delayed failures. **Unary RPC** describes message count, not whether the entire business workflow has completed.

## 6. How Does gRPC Handle Errors and Metadata?

When an RPC completes, gRPC provides its own **RPC status codes**, such as `OK`, `INVALID_ARGUMENT`, or `UNAVAILABLE`. This differs significantly from reading HTTP status codes in REST/JSON APIs.

### 6.1. Common gRPC Status Codes

| gRPC Code | Meaning | Example |
| --- | --- | --- |
| **OK** | RPC completed successfully | `GetStock` returns stock |
| **INVALID_ARGUMENT** | Client sent invalid input regardless of current state | `quantity = -3` |
| **UNAUTHENTICATED** | Missing or invalid authentication credentials | Invalid token |
| **PERMISSION_DENIED** | Caller lacks permission for the operation | Consumer cannot view this warehouse |
| **NOT_FOUND** | Requested entity was not found | SKU or reservation ID not found |
| **ALREADY_EXISTS** | Entity being created already exists | Duplicate identifier creation |
| **FAILED_PRECONDITION** | System is not in the required state to execute | Closed order cannot be edited |
| **ABORTED** | Operation aborted due to concurrency/transaction conflict | Concurrent update requiring full transaction retry |
| **RESOURCE_EXHAUSTED** | Quota exceeded or resources depleted | Request rate limit exceeded |
| **DEADLINE_EXCEEDED** | Call deadline expired | Upstream waited too long |
| **UNAVAILABLE** | Service currently unavailable, typically transient | Lost connection to instance |
| **INTERNAL** | Internal error or system invariant violated | Unexpected server failure |
| **UNIMPLEMENTED** | Method/operation is not supported | Calling an unimplemented RPC |
| **CANCELLED** | Call was cancelled | Client cancelled an in-flight request |

This is not an exhaustive list of gRPC codes. Choose codes accurately for each condition, and remember that **technical status codes do not replace business error descriptions**. For example, out-of-stock can map to `FAILED_PRECONDITION` accompanied by structured details/messages per domain convention; both sides must agree so clients handle errors reliably.

### 6.2. Do Not Infer gRPC Outcomes from HTTP Status Alone

gRPC typically runs over HTTP/2, yet **the RPC business outcome** is conveyed through gRPC metadata—commonly in end-of-stream **trailers** such as `grpc-status` and `grpc-message`.

Conceptual representation:

~~~text
HTTP/2 :status = 200
content-type = application/grpc
... gRPC response body ...
grpc-status = 3
grpc-message = quantity%20must%20be%20positive
~~~

Here `grpc-status = 3` corresponds to **INVALID_ARGUMENT**. HTTP **200** does not mean the gRPC method succeeded. In some cases gRPC sends status directly in headers on bodyless responses (trailers-only); the snippet above simply illustrates the separation.

**Clients must rely on the status, message, and error details surfaced by the gRPC library**, rather than assuming "HTTP 200 = RPC OK."

### 6.3. Metadata, Deadlines, and Access Control

Beyond request/response messages, gRPC supports **metadata**—key–value pairs attached to a call—typically used for operational context:

- Authentication, such as `authorization` carrying a bearer token over a secure channel.
- Tracing/correlation IDs to follow calls across services.
- Deadlines or request context.
- Response metadata/trailers returned to the client upon completion or error.

Do not stuff large business payloads into metadata. Keep tokens and sensitive data out of logs, traces, and error messages. Enforce authentication and **authorization on the server**, even when client stubs were generated from the contract.

A **deadline** is the time by which a call must finish before expiring. Clients should attach realistic deadlines; client cancellation or expiration can propagate to the server, yet the server may already have executed part or all of the operation beforehand. Thus deadlines never replace idempotency.

## 7. How Do RPC, gRPC, and REST Differ?

RPC and REST represent different focal points in interface design, not a ranking of "which is always faster." gRPC is a concrete RPC framework; REST APIs typically use HTTP with resources and standard methods, often exchanging JSON.

| Criterion | RPC/gRPC-Style API | Resource/HTTP-Style API |
| --- | --- | --- |
| **Contract focus** | Services and methods representing operations: `ReserveStock` | Resources, URIs, and HTTP methods: `POST /reservations` |
| **Schema definition** | Usually `.proto` with typed messages and code generation | Usually OpenAPI/JSON Schema and HTTP statuses |
| **Invocation style** | Stub calls remote method; status via gRPC codes | HTTP client sends method, URL, headers, body; HTTP statuses |
| **Data format** | Binary Protobuf is the common default | JSON is widely used; HTTP is not limited to JSON |
| **Streaming** | Native client/server/bidirectional streaming patterns | HTTP supports streaming via various mechanisms depending on stack |
| **Browsers and external partners** | Native gRPC in browsers is limited; often needs **gRPC-Web** plus proxy/gateway or translation layer | HTTP/JSON is straightforward to call and inspect with ubiquitous tools |
| **Compatibility** | Depends on `.proto` evolution rules, methods, and messages | Depends on URIs, methods, schemas, HTTP statuses, and versioning |
| **Common sweet spot** | Internal service-to-service, typed contracts, streaming, high throughput | Public APIs, cross-platform integration, resources, and HTTP caching |

### Same Business Capability, Two Contract Representations

**RPC-oriented:**

~~~text
InventoryService.ReserveStock({
  sku: "BOOK-42",
  quantity: 2,
  requestId: "checkout-9281"
})
~~~

**Resource-oriented HTTP:**

~~~http
POST /v1/reservations HTTP/1.1
Host: api.example.com
Content-Type: application/json

{
  "sku": "BOOK-42",
  "quantity": 2,
  "requestId": "checkout-9281"
}
~~~

Both can be designed cleanly. The decision hinges on consumer needs, contract governance, client support, streaming, operations, security, and change cost. **Having a verb in a URL does not make an API gRPC**, just as using HTTP does not automatically make an API true REST.

### Integration Diagram Combining Both Interface Styles

~~~mermaid
flowchart LR
    B["Web / mobile"] -->|"HTTP/JSON"| G["Public API Gateway"]
    P["External partners"] -->|"HTTP/JSON"| G
    G -->|"gRPC"| I["InventoryService"]
    G -->|"gRPC"| O["OrderService"]
    O -->|"gRPC"| I
~~~

An organization may expose **HTTP/JSON to external consumers** while using **gRPC between internal services**. The gateway translates requests, responses, and errors between the two contracts. When doing so, explicitly define **status mappings**, timeouts, security, schemas, and streaming support; mappings are not always one-to-one.

## 8. Designing for Compatibility When Contracts Evolve

A major advantage of `.proto` contracts is controlled message evolution, yet **not every `.proto` edit is safe**. Two common risk categories are **wire encoding compatibility** and **semantic operation compatibility**.

### 8.1. Protobuf Evolution Rules

| Change | Typical Assessment | Rationale |
| --- | --- | --- |
| **Add a new field with an unused tag number** | Usually wire-compatible if old clients need not understand it | Old clients skip unrecognized fields |
| **Rename a field while keeping tag number and compatible type** | Preserves binary wire compatibility, yet can break source code/JSON mapping | Field names appear in generated code and JSON mappings |
| **Change the tag number of an existing field** | **Unsafe** | Receivers decode the tag differently than before |
| **Reuse the tag number of a deleted field** | **Unsafe** | Old payloads are misread under the new meaning |
| **Arbitrarily change a field type** | Can break compatibility | Wire types and value semantics may mismatch |
| **Delete or rename a service/method** | Can break active callers | Clients fail to locate the operation |
| **Change unary to streaming** | Breaking call-contract change | Clients must use a different invocation API |
| **Add an enum value/status** | Verify how older clients handle unknown values | Semantic compatibility risk during staggered rollouts |

When removing a field, mark deleted numbers and names **`reserved`** to prevent accidental reuse:

~~~proto
message GetStockResponse {
  string sku = 1;
  int64 available_quantity = 2;
  reserved 3;
  reserved "legacy_inventory_label";
  string version = 4;
}
~~~

Here number **3** and name **legacy_inventory_label** are reserved for the removed field and must not be reassigned. Note that this is an isolated illustration, not a directly compatible edit to the first example: if `version` was already published at tag **3**, you must not move it to tag **4** in the same live contract.

### 8.2. Never Break Semantics Even When Payloads Still Decode

Suppose the server changes `ReserveStock` from **immediate reservation** to **merely enqueueing**, while keeping the exact same request/response schema. Older clients interpret a successful response as "stock reserved" and confirm orders prematurely. This is a **semantic breaking change** even though Protobuf still decodes cleanly.

When evolving an API:

1. Lock down the meaning of methods and returned statuses.
2. Test mixed deployments: **old client–new server** and **new client–old server**.
3. Add fields using compatibility rules and never reuse field numbers.
4. For major behavioral shifts, consider a **new method/service/package** (e.g., `warehouse.v2`) with a migration plan.
5. Publish deprecation timelines, usage telemetry, and rollback plans.

**Package versioning** organizes contracts; it does not magically ensure compatibility. Real compatibility comes from both sides communicating accurately across staggered deployments.

## 9. Reliability: Timeouts, Retries, and Side Effects

RPC feels like a local function call, yet for remote operations, **responses lost after server execution** must be anticipated from the outset.

### Example: Stock Reservation Times Out

~~~text
1. OrderService calls ReserveStock(requestId = "checkout-9281").
2. InventoryService writes the reservation to authoritative storage.
3. Connection drops before the response reaches OrderService.
4. OrderService observes DEADLINE_EXCEEDED/UNAVAILABLE.
5. OrderService does not know whether the reservation succeeded.
~~~

If OrderService retries and the server treats it as a brand-new request, the system can **reserve stock twice**.

Contract-level solutions include:

- **Idempotency/request ID:** assign a stable identifier per business intent; the server checks and returns the prior result instead of repeating side effects.
- **Result lookup:** expose `GetReservationByRequestId` or equivalent reconciliation.
- **Consistent deadlines:** clients attach deadlines; servers enforce them and propagate remaining budgets downstream where suitable.
- **Conditional retries:** retry only appropriate errors and operations, with bounded attempts, backoff, and jitter.
- **Distinguish definitive failures from uncertain outcomes:** validation errors generally should not retry; mid-flight disconnects may require status lookup first.

**gRPC does not automatically make arbitrary methods idempotent.** Retry behavior is governed by client/service configuration and policies; even when transport-level retries are enabled, the server must still guarantee business correctness.

### Streaming Also Needs a Recovery Policy

With `WatchStock`, a client may disconnect after update 104 and before update 105. For lossless recovery, the contract needs a mechanism such as a **resume token/cursor**, **sequence/version**, snapshots, and replay from a durable event source. Streaming by itself is neither a durable message queue nor a guarantee of business-level exactly-once processing.

Contracts must also specify send-rate limits, message size limits, active stream caps, **backpressure/flow-control** rules, stream cancellation behavior, and timeouts/keepalives. These directly govern performance and operability.

## 10. Security, Performance, and Observability

### 10.1. Security

- **Transport encryption** with TLS wherever data needs protection; internally consider **mTLS** for mutual authentication.
- **Authentication** via tokens or certificates per architecture using appropriate metadata.
- **Per-service/method and data authorization:** permission to call `GetStock` does not imply permission to call `ReserveStock`.
- **Server-side validation:** Protobuf types do not replace checking quantities, tenants, permissions, and business rules.
- **Resource limits:** max message size, concurrency, timeouts, and quotas prevent resource exhaustion.
- **Secret protection:** never log tokens, sensitive data, or internal stack details in gRPC errors.

### 10.2. Performance

Protobuf and HTTP/2 can bring advantages in payload compactness, multiplexing, and latency for certain workloads; however, **gRPC is not automatically faster than every HTTP/JSON API in all situations**. Real performance depends on load, message sizes, backend hops, network conditions, libraries, and business-logic cost.

When establishing requirements, measure:

- **p50/p95/p99 latency** by method and consumer.
- **RPS/QPS**, concurrency, and active stream duration.
- **Error rates by gRPC status code**, deadline exceeded, and cancellations.
- **Message sizes**, bandwidth, serialization overhead, and CPU.
- **Queue depth/backpressure**, message delivery lag, and stream throughput.

Avoid shattering one business operation into dozens of tiny RPCs if network round trips drive up total latency and failure points.

### 10.3. Operational Observability

Use distributed tracing across RPC hops, correlation IDs, and per-service/method metrics. Multi-service operations need enough telemetry to pinpoint slow hops, connection failures, denied access, and retries, while keeping sensitive payloads out of logs.

## 11. When to Consider gRPC

Never choose gRPC merely to use new technology; ground the choice in gathered integration requirements.

### Good Fits

- Internal services calling each other frequently, benefiting from **strongly typed contracts** and shared code generation.
- Systems needing **bidirectional streaming** or continuous streams directly supported by libraries.
- Polyglot engineering teams wanting unified **service contracts** and evolution rules.
- High-volume traffic where benchmarks confirm Protobuf/HTTP/2 benefits under real workloads.
- Operational readiness for HTTP/2, load balancers, proxies, observability, and deadline propagation.

### Cases Requiring Extra Scrutiny

- Public APIs serving broad external partners lacking gRPC tooling or expecting HTTP/JSON.
- **Browser** clients: do not assume browsers run native HTTP/2 gRPC like backend services; you may need **gRPC-Web**, a proxy, or a REST gateway.
- Integrations needing quick ad-hoc testing with curl, browsers, webhooks, or HTTP caching.
- Proxy/firewall, gateway, or debugging infrastructure with poor gRPC/streaming support.
- Simple resource CRUD domains that gain little from streaming contracts or code generation.

In practice, **gRPC and HTTP/JSON can coexist**: each interface serves its target consumer group while the system maintains consistent behavior and error mapping.

### Illustrative Decision Matrix

| Need | Option to Consider | What to Verify |
| --- | --- | --- |
| Internal calls between OrderService and InventoryService | gRPC unary | Deadlines, duplicate-prevention request ID, business errors, latency |
| Continuous inventory-change sync | gRPC server stream or event broker | Reconnect recovery, delivery guarantees, ordering |
| Public API for heterogeneous external partners | HTTP/JSON is often convenient | SDKs, rate limits, authentication, versioning |
| Web UI needing live updates | gRPC-Web, SSE, WebSocket, or suitable gateway | Browser/proxy support, long connections, security |
| Bulk import of millions of records | Client stream or batch API + async job | Retries, partial failures, idempotency, progress monitoring |

These rows are architectural starting points, not rigid prescriptions. Lock down choices using load measurements, consumer needs, and acceptable operational complexity.

## 12. A Practical RPC Contract Template for Reviews

When documenting a method, pair the `rpc ...` line with a concise behavioral summary:

| Item | Example for `ReserveStock` |
| --- | --- |
| **Purpose** | Reserve `quantity` units of an SKU for a bounded duration |
| **Consumer** | OrderService |
| **Inputs** | Valid `sku`, `quantity > 0`, stable `request_id` per intent |
| **Success** | Returns `reservation_id` once the reservation is durably recorded per published semantics |
| **Expected errors** | `INVALID_ARGUMENT`, `NOT_FOUND`, `FAILED_PRECONDITION`, `UNAVAILABLE` |
| **Side effects** | Decrements available stock / persists reservation record |
| **Idempotency** | Same `request_id` never creates duplicate reservations within documented key retention |
| **Deadline** | Client supplies deadline; behavior on expiration is documented |
| **Authorization** | Only consumers authorized to reserve on the target warehouse |
| **SLO/observability** | p95/p99 latency, per-method error rate, correlation IDs |
| **Evolution** | Preserve field numbers and published semantics; follow version migration process |

**A good RPC contract lets clients implement integrations without guessing server behavior.** The Protobuf file pins down types and methods, while operational/business docs supply transaction boundaries, correctness rules, errors, and integration policies.

## 13. Self-Check Exercises

**Question 1.** A service needs to return a shipping-fee calculation immediately upon request. Which gRPC pattern is simplest and most suitable?

**Question 2.** To stream continuous inventory updates to a client after subscribing to a warehouse, which streaming pattern fits? What must be addressed if the network drops?

**Question 3.** Why is seeing `HTTP/2 :status = 200` insufficient to conclude a gRPC call succeeded?

**Question 4.** A team deletes Protobuf field number 7 and assigns number 7 to a new field, keeping the type as `string`. What is the risk?

**Question 5.** `ReserveStock` times out, yet the server may already have reserved stock. Should the client retry unconditionally? What should the contract add?

**Question 6.** Should you expose native gRPC directly to browsers just because the backend uses gRPC? What factors must be checked?

### Suggested Answers

1. **Unary RPC**: one request and one response returning the calculated fee.
2. **Server streaming**; define reconnect behavior, resume/replay, missed-message detection, and update ordering.
3. Because **gRPC status** is conveyed separately—typically via `grpc-status` in trailers; HTTP 200 can still accompany a gRPC failure.
4. Older clients may interpret the new field's data as the old field's meaning, causing silent bugs; deleted field numbers and names must be marked **`reserved`**.
5. Do not retry blindly; require a **request ID/idempotency** mechanism, a way to query prior execution results, and a safe retry policy.
6. Check support for **gRPC-Web/gateways**, proxies, streaming modes, authentication, debugging tools, and consumer constraints.

## 14. RPC/gRPC Interface Design Checklist

- [ ] Services are scoped by business domain; method names clearly reflect actions and side effects.
- [ ] Each method defines request/response messages, validation, success criteria, and expected errors.
- [ ] Appropriate call mode selected: **unary**, **server streaming**, **client streaming**, or **bidirectional streaming**.
- [ ] Contract specifies ordering, recovery, data integrity, and behavior when streams cancel.
- [ ] Deadlines, retries, and idempotency are defined for state-changing operations.
- [ ] Per-method authorization, auth metadata, and resource limits are enforced.
- [ ] `.proto` edits are checked for both **wire compatibility** and **semantic compatibility**.
- [ ] Per-service/method metrics/tracing and HTTP/2/gateway operational plans exist.
- [ ] Actual consumers can use gRPC/gRPC-Web or have an appropriate HTTP/JSON facade.
- [ ] Documentation and contract tests verify the same contract across versions prior to integration.

---

**Takeaway:** **RPC** organizes communication around **remote operations**. **gRPC** provides a standardized way to define and run those operations via service/method/message contracts—typically built on **Protobuf and HTTP/2**—with rich streaming patterns. Sound design requires more than declaring data types: it requires specifying **behavior, errors, timeouts, idempotency, security, and compatibility** so two systems coordinate reliably.
