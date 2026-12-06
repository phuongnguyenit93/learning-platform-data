# Call Flow from Client Application Through Intermediaries to Server

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**. That contract does not only specify what the client sends and what the server returns: in production, an API call also passes through the network, entry gateways, routing components, security policies, and potentially downstream services. Understanding this path explains why the same endpoint sometimes returns quickly, sometimes rejects the call, and sometimes times out even though the data has already been written.

This lesson belongs to the chapter **Request–Response Lifecycle and Network Failure Boundaries**, focusing on three questions:

1. Through what hops does an HTTP call travel from the client application to the business handler?
2. Under what circumstances can intermediate components inspect, forward, modify, or generate a response themselves?
3. When an error occurs, what can the client conclude, and how should security, reliability, and performance be designed?

Running example: a **sales application** calls the **warehouse service** API to reserve two products for an order. The domain names, IDs, and payloads below are fictional to illustrate architecture; actual components may be combined, omitted, or arranged in a different order depending on the system.

## 1. The big picture: a request has many hops

```mermaid
sequenceDiagram
    autonumber
    participant C as Client application
    participant D as DNS Resolver
    participant E as Edge / Reverse proxy
    participant G as API Gateway
    participant L as Load balancer
    participant S as Warehouse service
    participant B as Database
    C->>D: Look up api.warehouse.example (if needed)
    D-->>C: IP address of entry point
    C->>E: Establish secure connection and send HTTP request
    E->>G: Forward request
    G->>G: Authenticate, rate-limit, route per policy
    G->>L: Forward to service group
    L->>S: Select healthy instance
    S->>S: Check permissions and business rules
    S->>B: Create reservation record
    B-->>S: Transaction result
    S-->>L: HTTP response
    L-->>G: Forward response
    G-->>E: Forward response
    E-->>C: HTTP status + headers + body (if any)
```

The diagram shows the **logical flow** of a successful call, not a guarantee that every box is a separate machine. In many architectures, a reverse proxy also performs load balancing, a gateway also handles authentication, or services are called through a service mesh. Some hops do not appear if the client already has the IP address, keeps a connection open, or does not use a gateway.

**Key point:** the client typically communicates directly over the network only with the **public entry point** (edge, gateway, reverse proxy, or server). The client has no direct connection to the database and does not know which internal service instance handles the request.

## 2. Step by step from client to server

### 2.1. Client application builds the request and sets wait limits

The client application can be a browser, mobile app, backend service, or scheduled job. Before sending, the client must know at least:

- **Target:** the URL, e.g., `https://api.warehouse.example/v1/reservations`.
- **Action:** the method, e.g., `POST` to create a reservation request.
- **Exchange details:** headers, body, media type, and authentication mechanism matching the contract.
- **Resource limits:** timeout, retry capability, attempt limits, and how the request is tracked.

Example request in human-readable HTTP/1.1 form:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-2026-0042
X-Request-Id: req-7c91

{
  "externalOrderId": "checkout-2026-0042",
  "warehouseId": "WH-HCM",
  "items": [
    { "sku": "SKU-101", "quantity": 2 }
  ]
}
```

The client uses `Content-Type` to state that the body **being sent** is JSON and `Accept` to request the format it **wants to receive**. `Idempotency-Key` is a convention an API may support to prevent duplicate processing on retries; HTTP does not handle this key by default. `X-Request-Id` is an example of a system-defined tracking ID, not a required HTTP header.

In real programs, the HTTP client typically adds framing details automatically to transmit the body and manages the connection pool. Integration developers need to configure request construction, data encoding, error handling, request closing/cancellation, and sensible timeouts.

### 2.2. Domain name resolution: the URL becomes a connection address

Typically, the client or runtime environment queries DNS to find an IP address corresponding to `api.warehouse.example`. The lookup may use caches in the application, operating system, or DNS resolver; sometimes the result is the IP of a CDN or load balancer rather than the machine running the business logic.

```text
Client has URL: https://api.warehouse.example/v1/reservations
                    |
                    v
DNS returns IP of entry point (e.g., edge / load balancer)
                    |
                    v
Client initiates network connection to the selected destination
```

DNS **does not understand the JSON body** and usually does not decide which server handles which order. Name resolution failures or unreachable addresses can stop the call before the HTTP request reaches the application. Do not infer the backend instance from the IP address seen at the client: DNS, CDN, proxies, and load balancers can hide the underlying deployment topology.

In configurations using an explicit HTTP proxy, details of which party resolves the hostname or establishes the connection may differ from the direct flow in the diagram. Distinguish the actual proxy setup before diagnosing DNS issues.

### 2.3. Network connection and TLS: has it reached the entry point?

With HTTPS, the client and the other end of that connection hop must establish a protected channel:

- HTTP/1.1 and HTTP/2 typically run over **TCP**, and HTTPS uses **TLS**; HTTP/2 can multiplex multiple HTTP streams concurrently over a single connection.
- HTTP/3 runs over **QUIC** with corresponding cryptographic protection; TCP is not used for HTTP/3 streams.
- Both sides can negotiate the application protocol via **ALPN**. The client typically verifies the TLS certificate and hostname before exchanging sensitive content.
- Already open connections can be **reused**, so not every request creates a new connection, TLS handshake, and DNS lookup.

If TLS terminates at the edge, that is where the client validates the certificate and exchanges HTTP over its connection. The edge may open **another** TLS connection to the gateway or backend, or use an internal channel according to configuration. Therefore, claiming "the request used HTTPS" only describes a specific hop unless downstream hops have been verified.

Common errors at this step: `DNS lookup failed`, `connection refused`, `connect timeout`, certificate errors, or TLS handshake failures. If the client has not even sent the request, there is no basis to claim business logic ran.

### 2.4. Edge, CDN, WAF, and reverse proxy: the external entry point

**Edge** refers to the entry point closest to the client from a network perspective. Depending on deployment, this may be a CDN, Web Application Firewall (WAF), reverse proxy, or a combined component.

| Component | What it can do | Effect on request–response |
| --- | --- | --- |
| **CDN / HTTP cache** | Serve a cached copy of a response when valid. | Some `GET` requests can be answered right at the edge without calling the origin service. |
| **WAF** | Inspect and block traffic according to application protection rules. | May return `403` or an error page itself before the request reaches the backend. |
| **Reverse proxy** | Accept requests, choose an upstream, forward requests/responses, enforce size and wait limits. | May modify/normalize headers; may also generate `502`/`504`. |
| **TLS termination** | Decrypt HTTPS at the receiving side and optionally open a new internal connection. | The security boundary of each hop must be defined separately. |

Not every CDN caches every endpoint. For order creation via `POST`, personalized responses, or rapidly changing inventory data, caching policies must be designed explicitly. You cannot conclude "the server ran" merely because the client received an HTTP status from the edge.

### 2.5. API gateway: applying policies and selecting routes

A gateway can select the target service based on host, path, method, and configuration. Common responsibilities include:

- Validating tokens or access keys according to the mechanism used by the system.
- Applying rate limits, quotas, request size limits, and call preconditions.
- Routing `/v1/reservations` to the warehouse service and `/v1/payments` to the payment service.
- Recording metrics, attaching request IDs/trace context; some gateways also transform protocols or representations if configured.

A gateway **can reject a request without forwarding it**. For example, an expired token leads to `401`, and exceeding the rate limit may yield `429`. Both are genuine HTTP responses, even though the order creation logic in the warehouse service never executed.

**Do not assume the gateway replaces business authorization in the service.** The gateway may authenticate the caller, but the warehouse service must still check whether the caller is permitted to reserve stock at `WH-HCM` and validate the data. Inter-service authentication, propagation of verified identity, and permission scopes must be clearly defined.

### 2.6. Load balancer or ingress: choosing where the backend runs

After determining the route, the system may need to choose **one instance** among multiple replicas of the warehouse service. The load balancer or ingress controller distributes traffic based on configuration and health status.

```text
              Gateway
                 |
          Load balancer
           /     |     \
          v      v      v
      Whse A  Whse B  Whse C
      healthy healthy unhealthy
          \      |
           \----> handle request
```

This example illustrates selecting from instances considered ready; a real deployment may have readiness probes, circuit breakers, weights, sticky sessions, or multiple load-balancing layers. **Passing a health check** only indicates that certain health/availability checks succeeded; it does not guarantee that database queries or every business flow will succeed.

Load balancing scales capacity and reduces dependence on a single instance. Conversely, if sessions or temporary data reside only in one instance's memory, the next request may land elsewhere. An API served by multiple instances should store shared state in an appropriate store, or explicitly document session constraints.

### 2.7. Application server processes business logic and calls downstream resources

Once the request reaches the service, a processing pipeline may include:

1. Reading and decoding the method, path, headers, and body; enforcing size/format limits.
2. Authenticating and performing **actual authorization** by object, warehouse, and caller.
3. Validating the JSON schema, existence of `sku`, positive quantity, and reservation rules.
4. Executing business logic, interacting with the database, or calling another service.
5. Deciding the HTTP status, headers, and response body per the contract.

The warehouse service may call databases, caches, queues, or internal services. These are **additional dependencies**, each with its own network hop, timeout, errors, and retry policy. The HTTP client only sees the final response along the path of the initial call; it does not automatically know how many internal calls the service made.

For example, the server creates a reservation record and then constructs the response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/res_8472
Cache-Control: no-store
X-Request-Id: req-7c91

{
  "id": "res_8472",
  "externalOrderId": "checkout-2026-0042",
  "warehouseId": "WH-HCM",
  "status": "reserved"
}
```

`201 Created` describes resource creation at the HTTP level; `"reserved"` describes the business state of the record. Both the response and the resource creation rules must be published in the API contract.

### 2.8. Return path: the response passes through intermediaries

After the service returns a response, the load balancer, gateway, and edge forward it to the client according to their connections/proxy mechanisms. These components may add or strip certain headers, compress the response, apply caching policies, record metrics, or substitute a response when an upstream error is detected.

**You cannot assume every response the client receives was generated by the service.** Several valid branches exist:

```text
Client -- request --> WAF ------> 403  (WAF blocked; service did not run)
Client -- request --> Gateway --> 429  (rate limit; service did not run)
Client -- GET -----> Cache -----> 200  (cache hit; service did not run this time)
Client -- request --> Gateway --> Service --> 201  (service succeeded)
Client -- request --> Proxy ----> 504  (proxy waited too long for upstream)
```

When the edge serves a cache hit, the response may reflect data created by the service **in a previous call**. With `304 Not Modified`, the cache manager/client can reuse an existing representation. Caching design for APIs involves data safety, freshness, and consistency, not just speed.

## 3. Trust boundaries and origin of information

A request may cross multiple administrative domains: client device, Internet, public edge, internal network, service cluster, and data store. This boundary affects **whom to trust and which fields to trust**.

| Information / boundary | What to understand during design |
| --- | --- |
| `Authorization` or cookie | Authentication credentials carried by the client; verify the token/session, permission scopes, and policies at the appropriate place. Do not log raw secrets. |
| `Host` / `:authority` | Indicates the HTTP target the client wants to access (HTTP/1.1 uses `Host`, HTTP/2 and HTTP/3 use the `:authority` pseudo-header); the gateway must validate allowed hosts. |
| `Forwarded` / `X-Forwarded-For` | Proxies can record the original client and hops. Client-sent headers can be **spoofed**; rely only on portions controlled by trusted proxies. |
| `X-Forwarded-Proto` | May indicate the original scheme when TLS terminates at a proxy; trusted proxies must be configured before using it to build URLs or redirects. |
| `traceparent` (W3C Trace Context) | Carries trace identifiers and relationships across hops; enforce limits, sanitize, or start a new trace per policy for untrusted sources. |
| `X-Request-Id` | Log correlation ID per system convention; hops must agree on accepting/generating and returning the ID. |

For example, if the server takes the client address directly from `X-Forwarded-For` sent by any caller, an attacker can spoof an IP to bypass policies. A trustworthy configuration must specify which reverse proxies are allowed to append this information and how untrusted values are stripped.

When a proxy terminates TLS and opens a new connection, **client-side encryption does not automatically guarantee encryption on every internal hop**. Depending on security requirements, systems may use TLS or mTLS for gateway–service and service–service traffic, network policies, certificate management, and least-privilege authorization.

## 4. Failure boundaries: what does the client actually know?

The most common source of confusion in distributed systems is that **the outcome observed at the client can differ from the business state that occurred at the server**.

| Hop where failure occurs | What the client may see | Safe conclusion |
| --- | --- | --- |
| DNS fails to resolve or connection cannot be established | DNS/connection error; no HTTP status | Usually the request did not reach the destination; check at the network hop. |
| TLS handshake fails | TLS/certificate error; no business HTTP response | Secure connection with the peer was not completed. |
| WAF/gateway blocks | `401`, `403`, `413`, or `429` depending on policy | A front-end component returned the response; the business service may not have been called. |
| Load balancer has no ready upstream | Possibly `503 Service Unavailable` | No guarantee the request was routed to any business instance. |
| Upstream returns invalid response or proxy fails to connect to upstream | Possibly `502 Bad Gateway` | The proxy failed while communicating with upstream; downstream operation state depends on when the error happened. |
| Gateway times out waiting for upstream | Possibly `504 Gateway Timeout` | The gateway did not receive a valid response in time; **insufficient data to conclude the server did not perform side effects**. |
| Service business validation fails | `400`, `409`, or `422` per contract | Error response from an executing/validating component; inspect code and body to handle. |
| Client times out or loses connection after sending body | Timeout/reset exception; possibly no HTTP response | Server state is **unknown**; the request may already have been executed. |

Note: a `4xx`/`5xx` status is not sufficient to identify **the exact component that emitted it** in every architecture. A gateway may forward the service's status as-is or replace the response. Diagnosis must rely on corresponding logs and traces.

### 4.1. Scenario where the response is lost after writing data

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Gateway / proxy
    participant S as Warehouse service
    participant D as Database
    C->>P: POST /v1/reservations (key K)
    P->>S: Forward request
    S->>D: Write reservation record
    D-->>S: Commit succeeded
    S-->>P: 201 Created
    Note over P,C: Connection to client lost / timed out
    P--xC: Client does not receive 201
    Note over C: Unknown whether reservation succeeded
```

This case is dangerous if the client automatically resends `POST` and the server has no deduplication mechanism: a payment or stock reservation can be executed twice. Design options depend on the contract:

- **Look up the result** by unique business code (e.g., `externalOrderId`) or by operation ID if the API supports it.
- **Resend with the same `Idempotency-Key` and same payload** when the API publishes an idempotency mechanism: the server needs a way to store/synchronize results to avoid duplicate processing within the defined scope and retention window.
- **Bounded retries** with backoff and jitter for transient errors; only automatically retry operations with side effects when duplicate safety is guaranteed.
- **Asynchronous reconciliation** if the transaction spans multiple systems, avoiding treating a lost response as a guaranteed failed transaction.

Idempotency does not come from adding an arbitrary header. Both sides must agree on the uniqueness scope of the key, retention period, handling of same key with a different body, and behavior while the first request is still in progress.

### 4.2. Per-hop timeouts and time budgets

A request can have multiple time limits: DNS, connect timeout, TLS handshake, gateway–upstream wait time, database query, body read timeout, and the client's **overall deadline**. If these limits are not coordinated, the request may continue executing downstream even after the client stops waiting, wasting resources and complicating retries.

An **illustrative** example, not a general recommendation:

```text
Client sets overall deadline: 2,000 ms
  - Connect and traverse edge:    150 ms
  - Gateway processing/routing:    30 ms
  - Service + database:           500 ms
  - Response return path:          80 ms
  - Buffer for variance:        1,240 ms
```

If a backend branch hangs past the deadline, total time does not simply add up neatly as in a diagram: hops can wait concurrently, retry, and queue. A reliable system typically requires propagating deadlines across calls, canceling cancelable work when the caller stops, limiting concurrency, and protecting upstreams from retry storms.

## 5. Tracing a call end to end

When a client reports "the API returned `504`", you need to determine which hop the request reached and where time was spent. **Correlation IDs** and **distributed tracing** help link records across the edge, gateway, and service.

```text
Client                 requestId=req-7c91
  Edge                 requestId=req-7c91; upstream=gw
    Gateway            requestId=req-7c91; route=/v1/reservations
      InventorySvc     requestId=req-7c91; operation=reserve
        Database       trace/span linked to InventorySvc
```

In systems using standard tracing, `traceparent` provides trace context and span relationships; it does not mean every component logs the same span ID. `X-Request-Id` can be convenient for operational support, while trace ID and span ID measure individual segments of execution. These fields are only useful when propagated and logged consistently, with proper log collection/retention policies and without leaking secrets.

Key diagnostic questions:

1. Does the client have an **HTTP status**, or only a DNS, TLS, or timeout exception?
2. Was the status generated by the edge/gateway or returned by the service? Are there logs/traces confirming it?
3. Which hop consumed the most time: connection, gateway, queueing, service, database, or response transfer?
4. Were there automatic retries at the client/proxy causing one logical call to emit multiple HTTP attempts?
5. If the operation may have caused side effects, does the client have a way to look up or reconcile the result to avoid duplicates?

For example, with `curl`, you can inspect the **connection hop as seen from the machine running the command**:

```bash
curl --verbose --max-time 10 \
  --header 'Accept: application/json' \
  'https://api.warehouse.example/v1/health'
```

The command is illustrative only: the `/v1/health` endpoint may not exist, and `.example` is a domain reserved for examples. `--verbose` may print headers and connection details; **never run a command with a real token and share the log publicly**. In addition, when run from a machine behind a proxy, the output also reflects that machine's proxy configuration.

## 6. Design choices affecting security, performance, and compatibility

| Choice | Expected benefit | Conditions and limitations |
| --- | --- | --- |
| **Centralized gateway** | Single place to manage routes, policies, and metrics. | Avoid creating a bottleneck; clearly define boundaries of responsibility with services. |
| **Multiple instances + load balancer** | Increases capacity and instance fault tolerance. | Health checks, shared data, connection management, and consistent version rollouts. |
| **Persistent connections / pooling** | Reduces DNS and TCP/TLS handshake cost per request. | Connection limits, idle timeouts, DNS lifecycle, and fair load distribution. |
| **HTTP/2 or HTTP/3** | Capable of multiplexing multiple request streams over a connection, reducing overhead under suitable conditions. | Requires end-to-end support on relevant hops; HTTP version may differ between client–edge and edge–upstream. |
| **Edge/proxy caching** | Reduces load and latency for suitable data. | Distinguish public vs. private data; control cache keys, TTL, invalidation, and `Cache-Control`/`Vary` rules. |
| **Multi-layer timeouts and retries** | Mitigates impact of transient failures. | Coordinate time budgets and attempt counts; avoid each layer retrying and causing exponential request amplification. |
| **TLS/mTLS across boundaries** | Protects hops according to the threat model. | Certificate management, workload identity, and permissions; TLS termination must be clearly documented. |
| **API versioning** | Enables multiple clients to use stable contracts simultaneously. | Gateway must route to the right version; backend must not silently break integrations by changing schemas, methods, or status semantics. |

### Why measuring only "server processing time" is not enough

A backend may complete business logic in 80 ms while the client still sees 1.5 seconds due to DNS lookup, connection handshakes, gateway queues, network congestion, or downloading a large response. Conversely, an API fast at the gateway may suffer `504` because of a slow database. To optimize accurately, measure **end-to-end latency** alongside per-hop latencies, error rates, and retries; avoid guessing from a single metric.

An approximate mental model for a single call without retries:

```text
Latency observed at client
  ≈ setup / connection
  + transmission and queueing across hops
  + application time + data dependencies
  + response transmission time
```

This is a mental model, not a strict additive rule: there are reused connections, parallel processing, stream multiplexing, and hops bypassed by caches.

## 7. Scenario exercises and reasoning

**Scenario A — client receives `429 Too Many Requests` almost immediately.** Can you conclude the warehouse service has already read the body?

No. The gateway or edge may have applied rate limiting before forwarding. Check the request ID/logs at the gateway and service. Remediation can include respecting `Retry-After` if present, pacing requests per the contract, and avoiding synchronized retries.

**Scenario B — client sends `POST` and times out; a new reservation record appears in the database.** Why can automatic retries cause errors?

The server may have committed before the response was lost. Retrying without deduplication can create a second record. The API design should provide lookup by business key and/or durable idempotency key handling.

**Scenario C — for the same URL, client A receives stale data and client B receives fresh data.** Where should you check?

Check caches in the browser, reverse proxy/CDN, `Cache-Control`, `Vary`, cache keys scoped by user permissions, TTL, and invalidation. Also check whether multiple backend instances read from a consistent data source. Differing responses do not automatically mean the two clients are calling two different APIs.

**Scenario D — backend logs show `200`, but the client sees `502`.** Does this mean the backend never succeeded?

Not necessarily. The proxy may have encountered an upstream connection error, an invalid response, an incomplete response transfer, or the error may have occurred on a different attempt. Correlate **the exact same request/trace**, timestamps, and logs at each hop to determine what happened.

## Key Takeaways

An API call flow typically travels **client → name resolution/connection setup → edge/proxy/gateway → load balancer → service and internal dependencies → response return path**. Every hop can enforce policies, modify messages, or generate an HTTP response itself. Therefore:

- **Receiving an HTTP response** does not prove the business service processed the request.
- **Not receiving a response** does not prove the server-side operation failed.
- **Security and identity** must be verified at each trust boundary, especially with TLS termination and forwarded headers.
- **Reliability and performance** depend on timeouts, retries, idempotency, cross-hop observability, and the fault tolerance of intermediaries.

When writing an integration contract, document not only sample requests/responses, but also entry points, access policies, error codes that gateways may emit, retry conditions, reconciliation methods after timeouts, and request tracking mechanisms. Those details enable integrators to handle the real behavior of distributed systems.
