# Roles of DNS, TCP Connections, TLS, and HTTP in a Single Call

## 1. What steps does an API call go through?

Suppose a sales system needs to look up an order via another service's API:

```http
GET https://api.shop.example/v1/orders/ORD-1042?expand=items
```

From a business perspective, developers often imagine "send request, get response." However, for a **new HTTPS call over HTTP/1.1 or HTTP/2 running on TCP**, before the server can read the request, the client typically must:

1. Parse the URL and identify host, port, path, and query.
2. Find the network address to connect to, usually via **DNS**.
3. Establish a **TCP connection** to the destination.
4. Perform a **TLS handshake** to authenticate the server and establish an encrypted channel.
5. Send the **HTTP request message**; the server or gateway processes it and returns an HTTP response.

This is the high-level flow for a fresh connection, **not a sequence that must repeat on every request**: DNS may be cached, TCP/TLS connections can be reused, and **HTTP/3 uses QUIC over UDP instead of TCP**. Proxies, load balancers, CDNs, or service meshes may also add their own hops.

```mermaid
sequenceDiagram
    participant C as API Client
    participant D as DNS Resolver
    participant S as HTTPS Server / Gateway
    C->>D: Look up IP for api.shop.example (if needed)
    D-->>C: A/AAAA or DNS error
    C->>S: TCP SYN
    S-->>C: TCP SYN-ACK
    C->>S: TCP ACK
    C->>S: TLS ClientHello (SNI, ALPN...)
    S-->>C: TLS handshake, certificate, key agreement
    C->>S: HTTP GET /v1/orders/ORD-1042?expand=items
    S-->>C: HTTP 200 / 4xx / 5xx, headers, body
    Note over C,S: Simplified flow for HTTPS over TCP, new connection
```

**Each layer solves a different problem.** DNS finds the destination, TCP delivers a reliable byte stream, TLS protects the connection, and HTTP defines the semantics of the request and response. Understanding these boundaries helps distinguish **inability to connect** from **an API that responded**, enabling proper design of timeouts, retries, security, and observability.

## 2. Reading the URL before using the network

With the illustrative URL:

```text
https://api.shop.example:8443/v1/orders/ORD-1042?expand=items
└─┬─┘   └───────┬───────┘└┬─┘└──────────┬─────────┘└─────┬─────┘
scheme         host      port         path              query
```

| Component | Value | Role in the call |
| --- | --- | --- |
| Scheme | `https` | Indicates the HTTPS mechanism; the client must establish a secure connection to the target. |
| Host | `api.shop.example` | Target name used for DNS, TLS identity verification, and host-based HTTP routing. |
| Port | `8443` | TCP service port in the example; if omitted, HTTPS typically defaults to port 443. |
| Path | `/v1/orders/ORD-1042` | Identifies the resource or API route per the service contract. |
| Query | `expand=items` | Additional parameter the API can use to adjust the response. |

A URL alone **does not fully specify** the business operation: the same path may support `GET`, `PATCH`, or `DELETE` with different permissions and behaviors. **Method, URL, headers, body, responses, and errors** together form an implementable API contract.

Not every URL requires DNS. If the host is written as an IP address, the client can connect directly to that IP. If a proxy is configured, the client may need to resolve the **proxy host**, while resolution of the target host may happen at the proxy. Thus, the steps below represent a typical model and should be checked against actual infrastructure.

## 3. DNS: mapping service names to network addresses

The **Domain Name System (DNS)** helps the client find IP addresses associated with a name such as `api.shop.example`. A single hostname can map to multiple addresses, and the addresses returned can vary by region, environment, load-distribution policy, or lookup time.

Fictional example output:

```text
api.shop.example.   A      192.0.2.10
api.shop.example.   AAAA   2001:db8::10
```

Both IPs belong to documentation ranges and are illustrative only. An **A** record returns an IPv4 address, **AAAA** returns IPv6, and **CNAME** can point to another canonical name for further resolution. DNS does not carry `/v1/orders`, and it does not decide the HTTP method or JSON response values.

### 3.1. Resolvers and caching

In practice, a domain query may be answered by caches in the application, operating system, network library, or DNS resolver; if no suitable entry exists, the resolver may need to query name servers. A record's **TTL** informs caching policy, but how quickly a DNS change becomes visible in practice also depends on resolvers, cache policies, open connections, and infrastructure.

```mermaid
flowchart LR
    C["Client: api.shop.example"] --> L["Cache / DNS Resolver"]
    L -->|"no valid cached record"| DNS["DNS System"]
    DNS --> L
    L --> IP["A / AAAA and related info"]
    IP --> C
```

Clients may attempt connections over IPv6 and IPv4 according to their network library's strategy, rather than strictly picking the first record returned. Changing the IP behind DNS **does not automatically force** active connections to switch to the new IP immediately.

### 3.2. Common DNS errors

| Symptom | Possible meaning | What to check |
| --- | --- | --- |
| `NXDOMAIN` | The queried name does not exist according to the DNS answer. | Check spelling, hostname, and zone configuration. |
| `SERVFAIL` | The resolver/resolution chain could not complete the query. | Check DNS resolver, DNSSEC if applicable, and DNS logs. |
| DNS timeout | No reply received within the allowed time. | Check connectivity to resolver, network settings, and timeouts. |
| Stale/unexpected IP returned | Caching, DNS config, or environment differs from expectations. | Compare records, TTL, active resolver, and DNS per environment. |

If name resolution fails before a connection is made, the client usually receives a **network/DNS error from its library**, **not an HTTP `404` or `500`**. `404 Not Found` only applies once an HTTP component has received a request and emitted an HTTP response.

### 3.3. DNS relates to security, but does not replace TLS

An incorrect DNS answer can cause a client to attempt connecting to an unintended server. With properly configured HTTPS, the client also checks the **TLS certificate and host identity**, so changing an IP alone is usually insufficient to spoof a service. Still, TLS does not eliminate all risks such as DNS downtime, phishing via a different domain name, or applications disabling certificate verification.

When a server accepts a URL to make outbound calls, checking only the initial hostname is not enough to prevent **SSRF**: you must consider the final resolved IP address, redirects, DNS rebinding, restricted IP ranges, and network policies. This is an application-layer security concern beyond basic DNS lookups.

## 4. TCP: establishing a reliable byte transport

With HTTPS over HTTP/1.1 or HTTP/2 running on TCP, the client must open a connection to the selected **IP address and port** (typically `443` for HTTPS). TCP is a byte-stream transport protocol providing sequencing, acknowledgments, retransmission on packet loss, flow control, and congestion control.

A new TCP connection typically starts with a **three-way handshake**:

```text
Client                             Server
  | -------- SYN ------------------> |
  | <------- SYN + ACK ------------- |
  | -------- ACK ------------------> |
  |        TCP connection established|
```

The handshake establishes connection state between the two TCP endpoints. It **does not prove** that the HTTP service above works properly, that the TLS certificate is valid, or that the application is authorized to access a resource.

### 4.1. What does TCP solve?

- **Ordered byte stream:** the application reads bytes in the order TCP delivers them.
- **Detection and retransmission of lost network data** according to TCP rules (while the connection remains recoverable).
- **Flow control:** prevents the sender from transmitting faster than the receiver can consume.
- **Congestion control:** adjusts sending rate based on network conditions.
- **Multiple requests per connection:** a TCP connection can be kept open to send additional requests where supported by the protocol and libraries.

TCP **does not define** HTTP messages, knows nothing about JSON, and provides neither encryption nor server identity authentication. A successful TCP connection followed by a failed TLS handshake is an entirely normal failure mode.

### 4.2. Failure modes at the TCP stage

| Symptom | Common interpretation |
| --- | --- |
| `Connection refused` | The target or a network component actively rejected the connection; no service may be listening on that port. |
| Connect timeout | Connection could not be established before the deadline; may be due to packet loss, firewall, or unreachable network. |
| `Connection reset` | The TCP connection was reset; check whether it happened before or after the request was sent. |
| Connection closed prematurely | Server, proxy, network, or idle limits may have terminated the stream. |

**Do not infer a single root cause from a short error message**: a reset may come from the server, a load balancer, or a middlebox; a timeout does not necessarily mean the server is dead. Correlate logs and error timing across stages.

## 5. TLS: protecting the HTTPS connection and authenticating the server

Once the TCP connection is ready, HTTPS over TCP typically performs a **TLS (Transport Layer Security) handshake** before sending HTTP application data. TLS provides:

1. **Confidentiality:** eavesdroppers on the wire cannot easily read encrypted content.
2. **Integrity:** tampering with protected data in transit is detected.
3. **Server authentication:** the client verifies the server's identity based on its certificate and target hostname, when verification is properly enabled.

With TLS 1.3, a standard handshake can complete negotiation in a single network round-trip (excluding DNS/TCP steps and edge cases). Protocol versions, session resumption, and connection types have different characteristics; do not treat a fixed RTT count as a timing guarantee across all environments.

### 5.1. Key information in a TLS handshake

| Concept | Role |
| --- | --- |
| `ClientHello` | The client proposes TLS versions, cipher suites, and required extensions. |
| **SNI** (*Server Name Indication*) | Announces the hostname the client wishes to connect to, helping multi-tenant/virtual-host servers pick the right configuration/certificate. |
| **Certificate chain** | The server presents proof of identity via certificates; the client verifies the trust chain, validity period, and relevant constraints. |
| **SAN / DNS name** | Identity in the certificate must match the requested host per hostname verification rules; matching IP alone is not enough. |
| **Key agreement** | Both sides establish session encryption keys. |
| **ALPN** (*Application-Layer Protocol Negotiation*) | Both sides negotiate the application protocol over the TLS connection, e.g., `h2` or `http/1.1`. |

For example, a site might host `api.shop.example` and `admin.shop.example` on the same IP. **DNS resolves the IP**, whereas **SNI, certificate verification, and HTTP `Host`/`:authority`** each play distinct roles in selecting and verifying the service. They do not replace one another.

**Never disable certificate verification** just to "fix" a connection error in production. If a certificate is expired, the chain is incomplete, or the hostname mismatches, fix the certificate, trust store, or hostname per policy. Disabling certificate verification turns a configuration error into exposure to eavesdropping or spoofing.

### 5.2. TLS does not mean authorization to call the API

A server-side TLS certificate typically gives the client confidence it is talking to the right **target service**. It **does not grant permission** for the client to read orders or transfer funds. APIs still require application authentication/authorization, such as an OAuth 2.0 access token in the `Authorization` header and per-tenant/per-resource access policies.

**mTLS (mutual TLS)** can add client identity authentication via certificates at the TLS layer. Even with mTLS, the application must still decide which business operations the client is permitted to perform.

TLS may also terminate at an API gateway or load balancer. In that case, HTTPS protects the client–gateway leg; the gateway–backend leg needs **its own policies** for encryption, authentication, and trust. Never infer from an external HTTPS padlock that every internal hop is encrypted.

## 6. HTTP: expressing requests, returning results, and reporting business errors

Once the HTTPS channel is ready, the client sends an HTTP request. With HTTP/1.1 directly to the origin server, an example request looks like:

```http
GET /v1/orders/ORD-1042?expand=items HTTP/1.1
Host: api.shop.example
Accept: application/json
Authorization: Bearer <access-token>

```

`Host` identifies the authority in HTTP/1.1; path and query normally appear in the **origin-form request target**. A `#section` fragment in the client-side URL **is not sent in the request target**.

Fictional example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30

{
  "id": "ORD-1042",
  "status": "paid",
  "total": 125000,
  "currency": "VND"
}
```

| HTTP component | What to understand |
| --- | --- |
| **Method** (`GET`, `POST`, `PATCH`...) | Indicates the desired action and part of the safe/idempotent semantics. |
| **Target URI/path/query** | Identifies the resource and applicable parameters. |
| **Request headers** | Metadata, authentication, representation negotiation, cache conditions, correlation IDs. |
| **Request body** | Data to send, e.g., JSON for create or update operations; not all requests have a body. |
| **Response status** (`200`, `404`, `503`...) | Categorizes the HTTP processing outcome at the component emitting the response. |
| **Response headers/body** | Data type, caching, retry hints, and returned data/errors per contract. |

Do not automatically equate `200 OK` with "the entire business task succeeded": an API might return a job resource still in progress, `{"status":"processing"}`. Similarly, `202 Accepted` says the request was accepted for processing, not that the final outcome is guaranteed. **HTTP status and business fields** must be interpreted together with the API contract.

### 6.1. HTTP/2 changes framing, not contract goals

HTTP/2 still expresses method, authority, path, headers, response, and status, but transmits them as **frames and streams** over a connection instead of HTTP/1.1 text request lines. Example pseudo-headers:

```text
:method     GET
:scheme     https
:authority  api.shop.example
:path       /v1/orders/ORD-1042?expand=items
```

With HTTP/2 over TLS/TCP, the client can use multiple streams on one connection, reducing the need to open new connections. However, **TCP packet loss can affect streams sharing the connection** due to TCP's ordered byte-stream delivery.

## 7. Timeline view: DNS, TCP, TLS, send, and wait for response

A request over a **new connection** can have the following phases:

```text
Client                                                   Server
  |---- DNS --------|
                   |---- TCP connect ----|
                                       |---- TLS handshake ----|
                                                            |--- HTTP request --->|
                                                                                |--- process ---|
                                                            |<-- HTTP response ----------------|
```

A simple estimation model is:

\[
T_{total} \approx T_{DNS} + T_{TCP} + T_{TLS} + T_{send} + T_{server} + T_{receive}
\]

This is only a **learning model**; in practice some steps may overlap, be cached, be combined in the protocol, or be measured as cumulative timestamps. Do not add cumulative metrics twice.

Fictional example for a cold-connection request:

| Phase | Illustrative duration |
| --- | ---: |
| DNS lookup | 20 ms |
| TCP connect | 40 ms |
| TLS handshake | 50 ms |
| Send request + wait for server to first byte | 170 ms |
| Receive remaining body | 20 ms |
| **Illustrative total** | **300 ms** |

These numbers **are not SLAs or mandatory Internet timings**. Actual latency depends on DNS, round-trip counts, bandwidth, payload size, network distance, gateway architecture, server load, caches, and kept-open connections.

### 7.1. Why can the second request be faster?

After one request, the client/connection pool can reuse the active TCP connection and TLS session. Subsequent requests do not necessarily incur additional DNS, TCP handshake, and TLS handshake time. With HTTP/2, one connection can also serve multiple concurrent streams.

However, idle timeouts, deployments, NAT/firewalls, proxies, or connection limits can force the client to reconnect. **Do not assume** every request will reuse a connection or that a connection stays alive forever.

## 8. How do HTTP/1.1, HTTP/2, and HTTP/3 traverse the network differently?

| Property | HTTP/1.1 with HTTPS | HTTP/2 with HTTPS | HTTP/3 with HTTPS |
| --- | --- | --- | --- |
| Typical transport | TCP | TCP | **QUIC over UDP** |
| Security | TLS over TCP | TLS over TCP | **TLS 1.3 integrated into QUIC** |
| Transmission model | HTTP/1.1 messages on a byte stream | Multiple HTTP streams/frames on one TCP connection | Multiple QUIC streams |
| Request multiplexing | Limited by connections and HTTP/1.1 usage | Yes | Yes |
| Packet loss impact | TCP may hold later data on the same connection | TCP packet loss can stall streams sharing the connection | QUIC reduces cross-stream blocking on packet loss |

**Important exception:** you cannot say "every HTTPS request establishes TCP first and then TLS." That sequence applies to HTTPS connections over TCP. **HTTP/3 uses QUIC over UDP**, where transport establishment and TLS 1.3 are integrated inside the QUIC handshake. HTTP/3 still typically needs DNS to find the destination, and still has HTTPS identifiers, methods, paths, headers, bodies, and HTTP application semantics.

Clients may select the protocol via ALPN/server capabilities and advertised hints such as `Alt-Svc`. If HTTP/3 is unavailable because the network blocks UDP or due to client policy, clients may fall back to HTTP/2 or HTTP/1.1. Protocol choice should not alter the business semantics of an endpoint.

QUIC has its own packet-loss recovery and connection management; that **does not mean HTTP/3 is always faster** in every environment. Implementation maturity, network type, middleboxes, CPU, and configuration can produce different results.

## 9. Four layers, four error categories to distinguish

An error appearing "when calling the API" can occur at any stage. Whether an **HTTP response** was received is a very useful distinguishing signal.

| Failure location | Examples | What the client typically observes | Is there an HTTP status? |
| --- | --- | --- | --- |
| **DNS** | Name does not exist, resolver timeout. | `Could not resolve host`, `ENOTFOUND`, DNS timeout. | **No**, if it never reached an HTTP component. |
| **TCP / transport** | Port refused, destination unreachable, connection reset. | `ECONNREFUSED`, connect timeout, `ECONNRESET`. | Usually **no**, if no response was received. |
| **TLS** | Expired certificate, hostname mismatch, handshake failure. | Certificate verify failed, handshake error. | Usually **no**. |
| **HTTP** | Unauthorized, not found, server overloaded, gateway timeout. | Statuses such as `401`, `403`, `404`, `429`, `500`, `502`, `503`, `504`. | **Yes**, returned by an HTTP component. |

**You must distinguish "the request failed at the client" from "the server did not process the request."** When a client loses network connectivity while waiting for a response, the server may already have received and executed the operation. Missing an HTTP response **does not prove** the server did not process it.

### 9.1. HTTP 4xx/5xx are not DNS or TLS errors

- `401 Unauthorized`: the request lacks or has invalid authentication credentials per resource rules.
- `403 Forbidden`: the server understood the request but refuses to fulfill it per policy.
- `404 Not Found`: the HTTP side did not find or chooses not to reveal the resource; do not conclude the DNS name is wrong.
- `429 Too Many Requests`: request rate limit exceeded per policy; may include `Retry-After`.
- `500 Internal Server Error`: the server encountered an error preventing a successful outcome.
- `502 Bad Gateway`: the gateway/proxy received an invalid response from upstream while acting as a gateway.
- `503 Service Unavailable`: the service is temporarily unable to handle the request, e.g., overloaded or under maintenance.
- `504 Gateway Timeout`: the gateway/proxy did not receive a timely upstream response.

`504` is an **HTTP response code generated by a gateway**, distinct from **connect/read timeouts in the client library** which may return no status. `408 Request Timeout` is also an HTTP response from the server, not a generic label for every timeout encountered by a client.

### 9.2. Proxies and gateways change where errors originate

```mermaid
flowchart LR
    C["Client"] --> G["API Gateway / Load Balancer"]
    G --> S["Application Server"]
    S --> D[("Database")]
```

A client may complete TCP/TLS to the gateway and send a valid HTTP request, yet the gateway returns `502` or `504` because upstream failed. Conversely, the application server might return `404` very quickly. To diagnose, determine **which component generated the status** using gateway logs, trace IDs, and backend logs.

## 10. Timeouts: setting limits per stage and for the entire request

HTTP libraries typically provide several timeout categories; configuration names vary by language, library, and proxy.

| Timeout / deadline | Which stage does it protect? | When expired, what is known? |
| --- | --- | --- |
| DNS resolution timeout | Name resolution. | No resolution result within the allowed time. |
| Connect timeout | Establishing the transport connection to the target. | Could not connect on time; does not yet prove the application server failed. |
| TLS handshake timeout | Completing TLS negotiation. | TLS channel not established; check network/certificate/protocol. |
| Write / send timeout | Sending the request to the peer. | Possibly only part of the request reached the destination. |
| Response/read timeout | Waiting for response data or between reads. | The server may already have received and processed the request. |
| **Overall deadline** | Total time the client allows the request to run, typically spanning multiple stages. | The client stops waiting; does not confirm the server-side business outcome. |

Some HTTP clients do not separate all timeout types or measure timeouts by **idle I/O intervals** rather than total response duration; read the exact documentation of the client you use.

### 10.1. Time budget across multiple services

Suppose an external request goes through a gateway, service A, and then service B. If each layer waits 10 seconds, total duration can exceed what the client permits. Good design propagates an **overall deadline** or allocates appropriate budgets to downstream calls, including retries:

```text
Client deadline: 1500 ms
  -> Gateway processing/routing: portion of budget
  -> Service A calls Service B: uses only remaining time
  -> Retry (if any): must fit within remaining time
```

Values are illustrative only. Do not use retries to stretch a fixed-deadline request indefinitely; define when to fail fast and when to transition to stateful asynchronous processing.

## 11. Retries and idempotency after an ambiguous failure

Consider a payment creation operation:

```text
1. Client sends POST /v1/payments; request reaches the server.
2. Server creates the transaction successfully and saves it to the database.
3. Network drops before the response returns to the client.
4. Client sees a timeout, unsure whether the payment was created.
```

If the client resends the same `POST` and the server has no deduplication, the system may create **two transactions**. This is a critical problem at network failure boundaries: **a timeout does not mean the operation did not happen**.

An appropriate contract may support `Idempotency-Key`:

```http
POST /v1/payments HTTP/1.1
Host: payments.example.org
Authorization: Bearer <access-token>
Idempotency-Key: customer-42-order-1042-payment
Content-Type: application/json

{"orderId":"ORD-1042","amount":125000,"currency":"VND"}
```

The provider must publish rules for **key scope, retention duration, handling of same key with different payloads, state when two requests arrive concurrently**, and how to query the final transaction. This header **does not automatically create an idempotency guarantee merely because the client sends it**.

### 11.1. When is retrying appropriate?

- For **GET** implemented with proper safe/idempotent semantics, retrying on transient errors can be appropriate, though still bounded.
- For **PUT** and **DELETE** with HTTP idempotent semantics, inspect the specific API behavior and contract; idempotency does not mean every response is identical.
- For **POST** that creates data or charges money, do not automatically retry after a timeout/ambiguous response without deduplication and reconciliation mechanisms.
- For `429`, `503`, or transient errors, consider `Retry-After`, exponential backoff, jitter, attempt limits, and deadlines.
- For `401`, `403`, and persistent `4xx` data errors, retrying the exact same request usually does not help; fix the underlying cause.

An HTTP `500` after the server commits a transaction can also be ambiguous regarding side effects. Therefore, retry strategies must be based on **business semantics and result verifiability**, not merely a list of status codes.

## 12. Security: each layer protects a different aspect

| Layer | Appropriate controls | What not to assume |
| --- | --- | --- |
| DNS | Record management, trusted resolvers, change monitoring, DNSSEC where appropriate. | Having the right IP authenticates server identity. |
| TCP/UDP & network | Firewalls, network policies, port restrictions, egress policies. | Blocking ports suffices for application authorization. |
| TLS | HTTPS, certificate/hostname validation, modern TLS config, mTLS if needed. | TLS automatically checks access permissions per resource. |
| HTTP/API | Authorization, OAuth scopes, rate limiting, schema validation, per-tenant authorization, auditing. | Having a token means having all business permissions. |

**Reliability and security are connected:** traffic beyond limits or connections held open too long can exhaust pools; unbounded retries can create traffic storms. Managing timeouts, queues, connection pools, and rate limits improves performance while reducing overload risk.

Although TLS encrypts content over the protected connection leg, data can be **decrypted where TLS terminates**, and URLs/headers may enter access logs, traces, or monitoring. Never put access tokens or secrets in query strings; avoid logging full `Authorization` headers and sensitive payloads.

## 13. Layer-by-layer diagnosis with tools and telemetry

When an API "cannot be called," checking in order from **addressing and connectivity** up to **HTTP and business logic** isolates the issue quickly.

### 13.1. Illustrative tools

```bash
# Check domain name and addresses returned by the resolver
nslookup api.example.org

# Inspect connection, TLS negotiation, and HTTP response
curl -v https://api.example.org/health

# Measure cumulative timing milestones (Unix-like environments)
curl -sS -o /dev/null -w "dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n" https://api.example.org/health
```

On Windows PowerShell, use `curl.exe` if `curl` is aliased, and you can replace `/dev/null` with `NUL` per environment. The domains above are illustrative only. **Do not run against production endpoints with side effects** unless you are certain the method is safe; the example only uses GET.

Meaning of `curl -w` metrics:

| Metric | Measured up to which milestone from request start? |
| --- | --- |
| `time_namelookup` | Completion of name resolution as performed by libcurl. |
| `time_connect` | Transport connection to target/proxy established. |
| `time_appconnect` | Completion of application-layer handshake such as TLS, if applicable. |
| `time_starttransfer` | First byte of response received. |
| `time_total` | Entire transfer completed. |

**These metrics are typically cumulative milestones, not independent durations.** To estimate individual stages on a new connection, take differences between appropriate milestones. Redirects, proxies, connection reuse, HTTP/3, and libcurl version specifics can affect interpretation; cross-check verbose logs and client configuration.

### 13.2. Hypothesis-driven checks

1. **Cannot resolve hostname:** check URL, DNS resolver, DNS records, and environment; do not jump to fixing HTTP controllers.
2. **Have IP, but connect fails:** check port, firewall, network route, proxy, listener, security group; not a JSON error yet.
3. **TCP connects, but TLS fails:** check hostname, chain, certificate validity, SNI, TLS version, and trust store; do not skip certificate verification.
4. **TLS succeeds, but receives `401/403`:** check authentication, scopes, policies, and tokens; do not tweak DNS to fix permission errors.
5. **Receives `502/504`:** find which gateway emitted the response, request/correlation ID, upstream health, backend timeout, and cross-layer traces.
6. **Receives `200`, but wrong data:** check contract, parameters, data source, cache, tenant authorization, and business logic.

To distinguish steps between proxy/gateway and backend, you need **distributed tracing** or correlation IDs flowing across requests, timestamped logs, and per-hop metrics. A `ping` result can help check ICMP on some networks, but **does not confirm** TCP port 443, TLS, or an HTTP endpoint is working.

### 13.3. Questions to record during an incident

| Question | Data to gather |
| --- | --- |
| Which exact URL, method, and port did the client call? | Redacted request metadata (no secrets); environment and client version. |
| At which stage did the request stop? | DNS/TCP/TLS/HTTP timings, exception type, HTTP status if any. |
| Was there a proxy/gateway or HTTP/3 fallback? | Topology, access logs, ALPN/connection diagnostics. |
| Did the server receive the request? | Correlation ID, trace, request log, idempotency key. |
| Did any side effect complete? | Transaction records, business operation ID, reconciliation results. |
| Is the issue recurring or region-specific? | DNS resolver, target IP, error rate, p95/p99 latency, connection pool metrics. |

Do not log full payloads or tokens just for debugging. Use correlatable IDs and mask/encrypt sensitive data according to policy.

## 14. Integration scenario: lookup succeeds, but order creation times out

A client observes:

- `GET /v1/products/SKU-1042` returns `200` quickly.
- `POST /v1/orders` occasionally times out after 8 seconds.
- In some cases users click again and two orders are created.

Layer-by-layer interpretation:

**Step 1 — Do not jump to a DNS error:** a successful GET on the same host proves some requests reach the server, though it does not guarantee every connection or path is healthy. Check whether the POST fails during DNS, connect, TLS, sending body, or waiting for response.

**Step 2 — Measure processing time:** if TTFB is high and server logs show the request arrived, check dependencies such as stock reservation, payment, DB locks, or queues. Raising the connect timeout will not fix slow business processing.

**Step 3 — Handle uncertainty:** a client timeout **does not prove** the order was not created. The API needs a `clientOrderId` or server-enforced `Idempotency-Key`, a status lookup endpoint by operation ID, or a reconciliation mechanism. The client should avoid blind retries.

**Step 4 — Improve the contract:** if order creation is genuinely slow, consider an asynchronous design:

```http
POST /v1/order-requests HTTP/1.1
Host: orders.example.org
Idempotency-Key: order-request-1042
Content-Type: application/json

{"externalOrderId":"EXT-1042","items":[{"sku":"SKU-1042","quantity":2}]}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/order-requests/REQ-1042
Content-Type: application/json

{"requestId":"REQ-1042","status":"accepted"}
```

The client can call `GET /v1/order-requests/REQ-1042` to learn `processing/completed/failed` per the contract. Code `202` only indicates the request was accepted for processing, **not that the order was successfully created**. The provider must still ensure durable request persistence and reliable job publishing.

This scenario illustrates why API design must consider **both network protocol layers and business semantics**: raising a timeout can reduce visible errors on some calls, but does not by itself prevent duplicate creation or overload.

## 15. API design checklist across the request–response lifecycle

Before publishing an integration API, specify:

1. **Access target:** hostname, port, HTTPS requirement, base URL per environment; how DNS/proxies affect calls.
2. **Trust boundary:** where TLS terminates, how clients verify certificates, and what authentication/authorization applies between hops.
3. **Protocol:** support for HTTP/1.1, HTTP/2, or HTTP/3; any special compatibility requirements with gateways/clients.
4. **Time budget:** connect, TLS, read, overall deadline; behavior when the client disconnects mid-flight.
5. **Error codes:** distinguish transport failures without HTTP responses from HTTP 4xx/5xx; define a stable error JSON schema when responses exist.
6. **Retries:** retryable situations, idempotency key or operation ID, `Retry-After`, attempt limits, and backoff.
7. **Performance:** connection pooling, connection reuse, HTTP multiplexing, caching, p95/p99, concurrent load.
8. **Observability:** correlation ID, secret-free logs, per-layer metrics, traces across gateway and backend.
9. **Compatibility:** how changes to domain, port, TLS configuration, proxies, or HTTP versions affect consumers; migration process and interoperability testing.

A good API contract does not force consumers to know every TCP packet detail. It **publishes the requirements and guarantees consumers can rely on**, especially timeouts, errors, access control, and how to verify results when the network is unstable.

## 16. Self-check exercises

**Exercise 1.** A client calls `https://api.example.org/orders` and gets `Could not resolve host`. Was there an HTTP `404`? Which layer should be checked first?

**Exercise 2.** A client establishes a TCP connection to port 443 successfully, but reports `certificate verify failed: hostname mismatch`. Why won't changing the HTTP method from GET to POST resolve the error?

**Exercise 3.** The gateway returns `504 Gateway Timeout` while the backend may still be processing. How does `504` differ from a client read timeout with no response?

**Exercise 4.** A developer writes: "HTTPS always runs over TCP, so every HTTPS API performs a TCP three-way handshake." Is this statement completely true? Give the exception.

**Exercise 5.** `POST /payments` times out after sending the body. Can the client safely auto-retry 5 times immediately? What must be added to the contract for safe retries?

**Exercise 6.** Timings measured by libcurl: `time_namelookup=0.020`, `time_connect=0.060`, `time_appconnect=0.110`, `time_starttransfer=0.280`, `time_total=0.300` seconds. Can you sum them all to 0.770 seconds? Estimate the duration between connect completion and TLS completion in this simple example.

<details>
<summary>Reference answers</summary>

1. No. DNS failed to resolve, so the client received no HTTP response. Check the hostname, resolver, and DNS configuration.
2. The TLS handshake/hostname verification failed before the HTTP request was sent. Fix the hostname/certificate trust or TLS configuration; changing the method does not change the error.
3. `504` is an **HTTP response** emitted by the gateway when upstream does not respond in time. A client read timeout can happen without receiving any HTTP status at all, and likewise does not conclusively indicate whether the server processed the request.
4. No. HTTPS with HTTP/1.1 or HTTP/2 typically uses TLS over TCP; **HTTP/3 uses QUIC over UDP** with TLS 1.3 integrated inside QUIC.
5. Do not retry blindly because the payment may already have been recorded. You need a server-enforced idempotency key with clear scope/TTL, a transaction ID for lookup or reconciliation, and deadline/backoff-bounded retries.
6. No, the milestones are **cumulative**. Total time is `0.300` seconds. In the new-connection example, the time from transport connect completion to TLS completion is approximately `0.110 - 0.060 = 0.050` seconds; check configuration and actual measurement characteristics as well.

</details>

## 17. Standards references and key takeaways

- [RFC 1034 — Domain Names: Concepts and Facilities](https://www.rfc-editor.org/rfc/rfc1034): organization and resolution of names in DNS.
- [RFC 1035 — Domain Names: Implementation and Specification](https://www.rfc-editor.org/rfc/rfc1035): record formats and DNS protocol.
- [RFC 9293 — Transmission Control Protocol (TCP)](https://www.rfc-editor.org/rfc/rfc9293): connections, reliability, and TCP mechanisms.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS handshake and transport session protection.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): verifying service identity in TLS.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, status codes, HTTPS, caching, and HTTP semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112), [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): respective HTTP protocol versions.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000) and [RFC 9001 — Using TLS to Secure QUIC](https://www.rfc-editor.org/rfc/rfc9001): transport and TLS for HTTP/3.

**Key takeaway:** DNS resolves the address, TCP (or QUIC for HTTP/3) transports the data, TLS secures the connection, and HTTP carries the request–response contract. When a call fails, determine **which stage broke**, **whether the client received a response**, and **whether the server may have performed side effects** before choosing to retry or change configuration.
