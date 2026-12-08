# Client–Server Model and Inter-Service Communication

> **Chapter:** Distributed Systems  
> **Focus:** Understanding the *client–server* model from request–response contracts to the realities of multi-service communication over a network. Distinguishing local calls from remote calls; connecting protocols, data, latency, partial failures, security, consistency, and operations.

When a user clicks **"Borrow book"** in a library application, the browser may send a request to an API. The API, in turn, needs to ask the member service whether the user is eligible, ask the catalog service whether the book is available, and record a loan in the database. From the user's perspective, this is one action. From the system's perspective, there may be **multiple processes, multiple machines, and multiple message exchanges**.

A foundational question: **which side is the client, and which side is the server?** The browser is the client when calling the API, yet the API becomes the client when calling the member service. A single process can be a **server to whoever calls it** and a **client to the services it depends on**.

This role reversal per interaction—alongside the differences between calling a function in one process and communicating across a network—forms the core knowledge of this lesson.

## 1. Learning Objectives

After this lesson, you can:

1. Define **client, server, service, endpoint, request, response** and explain how roles can switch according to communication direction.
2. Distinguish a **single-process** application, **two-tier client–server**, and **multiple distributed services**.
3. Describe the path from **domain name → IP → transport endpoint → TLS → application protocol** when a client calls a server.
4. Read an HTTP API contract: **method, path, headers, payload, status code**, response data, and schema versioning.
5. Understand that **REST/HTTP, RPC, gRPC, events/message brokers, webhooks** are distinct communication styles, not interchangeable synonyms.
6. Distinguish **synchronous execution flow** from **asynchronous**, along with slow-response, timeout, and cancellation challenges.
7. Explain **partial failure**: the caller can remain alive when the server or link fails; a timeout does not prove the operation did not run.
8. Analyze retries, exponential backoff, jitter, idempotency keys, deduplication, and the risk of duplicate processing.
9. Separate responsibilities across **authentication**, **authorization**, TLS encryption, service identity, and data permissions.
10. Design dependency graphs and choose request–response or event-driven communication based on consistency/latency needs.
11. Know how to observe **tracing, logging, metrics**, correlation IDs, and SLA/SLO targets across multiple services.
12. Explain load balancers, service discovery, caches, connection pools, backpressure, circuit breakers, and scaling limits.
13. Apply these to a concrete business flow, handle failure cases, and explain why **a service returning success does not automatically prove the final business transaction is valid**.

## 2. Client and Server Are Two Roles in an Interaction

A **client** is the party actively requesting use of another system's capability/resource. A **server** is the party providing that capability over an agreed interface.

```text
Client                           Server
  |                                |
  |---- request ------------------>|
  |                                | validate / process
  |<--- response ------------------|
  |                                |
```

Examples:

- A browser requests a web page from a web server.
- A mobile app calls an API to read transaction history.
- A service calls a database server over a query protocol.
- A program on machine A downloads a file from a file server on machine B.

### 2.1. One Program Can Play Both Roles

```mermaid
flowchart LR
    B["Browser"] -->|Client calls| A["Library API"]
    A -->|Client calls| C["Member service"]
    A -->|Client calls| D["Catalog service"]
    A -->|Client calls| E["Database"]
```

On the edge `B → A`, A is the **server**. On the edge `A → C`, A is the **client**. Do not label "this service is always a server and never a client" across every relationship.

### 2.2. A Server Is Not Necessarily a Physical Machine

The word **server** can refer to:

- A program/process providing an API.
- A container/VM running that program.
- A cluster of multiple instances jointly serving a logical endpoint.
- A piece of hardware in an administrative context.

When discussing distributed systems design, specify **server process**, **service instance**, or **host machine**, rather than assuming they always coincide.

### 2.3. Client and Server Differ in Data Ownership

A client may keep a cache for display, but does not necessarily hold authoritative decision rights over loan state. The server/API usually checks permissions and uses an authoritative data source to determine results.

Saying "the client sent `available=10`" does not mean the server should trust inventory is 10. A data-transfer protocol does not grant authority to alter business truth.

## 3. From a Monolithic Process to Multiple Processes

### 3.1. One Process with Multiple Modules

```text
One process:
  UI / Handler -> Business rules -> Data access
```

Components can call one another via function calls within the same execution space. They can still have clean module boundaries, separate tests, and share one data source.

**Not all software needs to be split into microservices.** For a small team and tightly coupled business logic, a single-process model can be simpler, easier to deploy, and more reliable.

### 3.2. Classic Client–Server

```text
Browser / Mobile App --network--> API server --network or IPC--> DB
```

The client renders UI and sends actions; the server validates, processes, and stores state. Communicating over a network adds **latency, waiting time, authentication concerns, and connection drops**.

### 3.3. Multiple Services

```mermaid
flowchart TB
    USER["Web / Mobile client"] --> GW["API gateway / reverse proxy"]
    GW --> LOAN["Loan service"]
    LOAN --> MEMBER["Member service"]
    LOAN --> CATALOG["Catalog service"]
    LOAN --> DB[("Loan database")]
    CATALOG --> CDB[("Catalog database")]
```

In the example above, one workflow is divided into **responsibility boundaries**:

- **Loan service:** manages loan orders/records.
- **Member service:** verifies member status/details.
- **Catalog service:** provides book information.
- **Corresponding databases:** hold data per ownership rules.

The diagram illustrates **one way to split**. Not every distributed system must separate these capabilities into independent servers; splitting too finely can increase network calls and operational overhead.

### 3.4. Three Questions Before Splitting Services

1. **What is the business boundary?** Which invariants must be updated together?
2. **What independent benefit is sought?** Separate deployment, independent scaling, team ownership, fault isolation?
3. **Is the distributed cost acceptable?** Network latency, API versioning, distributed tracing, security, retries, and consistency?

Turning a function into an HTTP endpoint does not automatically improve an architecture if it only adds a network hop without clear benefit.

## 4. Service, Instance, Endpoint, and Address

A **service** is a logical capability exposed via a contract, such as "look up book titles." One service can have many running **instances**.

An **endpoint** is a specific communication target defined by protocol, address, and application convention.

Hypothetical example:

```text
Service name:     catalog-service
Logical URL:      https://catalog.example.com/api/v1/books/BK-127
Scheme:           https
Host:             catalog.example.com
Port:             443 (default for this URL)
Path:             /api/v1/books/BK-127
```

Domains like `example.com` and IP addresses used in this lesson are **illustrative documentation data**; examples do not imply real live services exist there.

### 4.1. Logical Name Differs from Execution Instances

`catalog-service` might be running on:

```text
Instance A: 10.0.5.11:8080
Instance B: 10.0.5.12:8080
Instance C: 10.0.5.13:8080
```

A reverse proxy/load balancer or service discovery helps clients communicate by logical name without hardcoding each instance IP.

### 4.2. Domain Name, IP, and Port Are Not Synonyms

| Value | Question it answers |
| --- | --- |
| `catalog.example.com` | How is the service named; how is the host looked up? |
| `192.0.2.20` | Destination/routed IPv4 address in the example. |
| `2001:db8::20` | Destination IPv6 address in the example. |
| `TCP 443` | Transport protocol/port for a specific TCP connection. |
| `/api/v1/books/BK-127` | Resource/action per application protocol. |
| Gateway MAC | Link-layer address of the next hop on the corresponding LAN segment. |

IP handles routing, port identifies transport/endpoint, and path lets the application select a resource. MAC addresses serve communication over the **appropriate local link**, not end-to-end Internet routing to a remote server.

### 4.3. A URL Is an Application Address, Not a Socket

A URL can contain scheme, host, port, path, query, and fragment. A socket is a runtime/OS resource for network communication by address family/protocol and endpoint.

An HTTP client can open multiple sockets, reuse connections, or go through a proxy while targeting the same logical URL.

## 5. From an API Call to Packets on the Network

Suppose Loan service sends an HTTP request to Catalog service:

```text
GET https://catalog.example.com/api/v1/books/BK-127
```

An overview of the path:

```mermaid
flowchart TD
    A["Loan service needs data"] --> B["HTTP client / resolver"]
    B --> C["DNS/service discovery: host -> suitable IP"]
    C --> D["OS route / transport endpoint"]
    D --> E["TCP + TLS or QUIC/TLS, depending on HTTP version"]
    E --> F["Gateway / proxy / server listener"]
    F --> G["HTTP router and handler"]
    G --> H["Application looks up data"]
    H --> I["HTTP response / result data"]
```

### 5.1. DNS and Service Discovery

The application needs to resolve one or more connectable addresses. Over the Internet it may query DNS (A/AAAA); inside an internal network there may be service discovery, cluster DNS, or endpoint lists from an orchestrator.

Do not assume a service name always points permanently to a single IP. New deployments, failover, or scale-out can change instances.

### 5.2. TCP, UDP, and TLS

- HTTP/1.1 and HTTP/2 over HTTPS typically run over **TCP with TLS**.
- HTTP/3 uses **QUIC over UDP**, with TLS integrated into QUIC's architecture.
- An RPC or messaging protocol may use other transports.

**One API call is not equivalent to one packet, one TCP segment, or one new connection.** One request can span many packets, and many requests can share one connection (with possible multiplexing depending on protocol).

### 5.3. Routers Forward Packets, Not Business Rules

Routers/IP networks deliver packets to endpoints based on routes and policies. Routers do not know which book `book_id` represents to decide whether to lend it. Business validation must be done by the authoritative application/data system.

### 5.4. "Sent" Does Not Mean "Received and Processed by the Other Side"

A send call on the client can complete at the buffer/runtime level before the server application receives the message. TCP offers reliability at the byte-stream level, yet **does not automatically commit that the handler executed a transaction**.

To know business logic finished, you need an **application-level acknowledgment/result** with clear semantics.

## 6. Communication Contracts Matter More Than Network Shape

An API contract must describe:

- **Purpose** and supported operations.
- **Inputs:** format, types, limits, required fields.
- **Outputs:** data, meaning of success/failure states.
- **Authentication/authorization** and caller identity.
- **Side effects:** creates, updates, deletes, and invariants.
- **Idempotency** and retry conditions.
- **Timeouts**, cancellation, and uncertain outcome states.
- **Versioning**, compatibility, and handling of unknown fields.

### 6.1. A Simple Contract

```text
GET /api/v1/books/{book_id}
Success 200:
  {"book_id":"BK-127","title":"Book example","available":3}

Not found 404:
  {"error":{"code":"BOOK_NOT_FOUND","message":"Book not found"}}
```

Example codes are illustrative designs, not a universal standard for all applications. Another API may use different application codes while still **defining them consistently** for callers.

### 6.2. Data Types Matter

`available` is a non-negative integer, not an arbitrary string. `book_id` must be checked for syntax/length and usage permissions. Data parsed successfully from JSON **does not prove** compliance with the business schema.

### 6.3. Contracts Can Exist Independently of Implementation

The caller does not need to know whether the server uses Python, Java, or Go if both obey the protocol/schema contract. Yet **language independence** is not automatically free: serialization, numeric types, timestamps, timezones, Unicode, and compatibility errors must be specified.

### 6.4. Trust Boundaries

Even if two services belong to the same company, requests crossing a network boundary can be malformed, replayed, delayed, or sent by an unauthorized caller. The server must validate inputs and permissions under a trust model rather than treating "from the internal network" as sufficient authentication.

## 7. HTTP Request–Response: Common Ground for Many Systems

HTTP is an application-layer protocol commonly used to exchange messages between client and server. For a JSON API, a request might contain:

```http
POST /api/v1/loans HTTP/1.1
Host: library.example.com
Content-Type: application/json
Idempotency-Key: REQ-202

{"book_id":"BK-127","borrower_id":"MB-009"}
```

Illustrative response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/v1/loans/LN-001

{"loan_id":"LN-001","status":"OPEN"}
```

**This is a readable illustration**, omitting technical details like line-ending bytes, content-length framing, additional headers, or HTTP/2/HTTP/3 framing. It is not a raw byte sequence to send verbatim over an arbitrary socket.

### 7.1. Method: Desired Action per Protocol Semantics

| Method | Common meaning | Notes |
| --- | --- | --- |
| `GET` | Retrieve resource representation. | Designed to be safe; should not mutate business state solely because of GET. |
| `HEAD` | Retrieve metadata/headers like GET without response content. | Useful for checking resource metadata. |
| `POST` | Submit data for the resource to process per server rules. | Commonly used for business creation with side effects; **not idempotent by default**. |
| `PUT` | Create/replace target resource state per defined semantics. | Defined as idempotent in terms of HTTP intended effect. |
| `PATCH` | Apply partial modification. | May or may not be idempotent depending on patch style/contract. |
| `DELETE` | Request deletion of resource association/state per semantics. | Defined as idempotent in **intended effect**, not required to return the same status on every call. |

Do not infer purely from method name that an application implemented semantics properly: a server can implement semantics wrongly. For financial or loan workflows, the contract must explicitly state side effects and duplicate-request handling.

### 7.2. HTTP Status Is an Outcome at the API Boundary

| Status | General meaning | What to avoid inferring |
| --- | --- | --- |
| `200 OK` | Request succeeded per specific semantics. | Does not automatically prove third-party backend work also finished. |
| `201 Created` | One or more resources were created per response semantics. | Does not replace transaction protection. |
| `202 Accepted` | Request accepted for processing, may not be finished yet. | **Not** a promise the job finished or DB committed. |
| `204 No Content` | Succeeded with no body. | Do not try to parse JSON when there is no content. |
| `400 Bad Request` | Request cannot be processed due to an issue in the request. | Do not lump every server error into 400. |
| `401 Unauthorized` | Missing/invalid authentication credentials per HTTP context. | Does not mean the server is down. |
| `403 Forbidden` | Server understood request but denies permission. | Do not leak sensitive data via error messages. |
| `404 Not Found` | Resource not found or existence withheld per policy. | DNS and TCP may have succeeded normally. |
| `409 Conflict` | Request conflicts with current state. | Client may need to re-read state. |
| `429 Too Many Requests` | Rate limiting per policy. | Retries must follow rules/`Retry-After` when present. |
| `500 Internal Server Error` | Server encountered an unexpected error. | Does not automatically prove transaction was not written. |
| `502 Bad Gateway` | Proxy/gateway received an invalid response from upstream in context. | Identify upstream and connection path. |
| `503 Service Unavailable` | Temporarily unable to handle, possibly due to overload/maintenance. | Infinite retries can worsen overload. |
| `504 Gateway Timeout` | Gateway/proxy did not get a timely upstream response. | Upstream **may still** have executed side effects. |

### 7.3. Structured Stable Error Responses

```json
{
  "error": {
    "code": "BOOK_OUT_OF_STOCK",
    "message": "No copies available to borrow",
    "request_id": "REQ-202"
  }
}
```

`code` lets clients branch programmatically. `message` is for human interpretation and may be localized, so never match on `message` strings as the primary protocol.

### 7.4. Contracts Must Cover Application Errors Too

HTTP 409 might mean "out of stock," "data version changed," or "business key already used." The HTTP code is a broad class; **application error codes** pinpoint exact conditions.

## 8. REST, RPC, and API Design Perspectives

**REST** is an architectural style with constraints such as a uniform interface, stateless request interactions, and related principles. Do not equate "sending JSON over HTTP" with necessarily having implemented REST properly.

**RPC (Remote Procedure Call)** provides an abstraction of invoking an operation in another process, typically described via service/method and typed input/output data.

### 8.1. Two Examples Representing the Same Business Action

Resource-oriented HTTP:

```text
POST /api/v1/loans
{"book_id":"BK-127","borrower_id":"MB-009"}
```

RPC-style:

```text
LoanService.CreateLoan(
    CreateLoanRequest(book_id="BK-127", borrower_id="MB-009")
)
```

Both examples can use the **same transaction and the same business rules** on the server. The difference lies mainly in **contract abstraction, how operations are modeled, and communication tooling**.

### 8.2. gRPC Is One RPC Option, Not a Generic Name for All RPC

In many implementations, gRPC uses Protocol Buffers to define messages/interfaces and HTTP/2 as transport; it supports unary calls, streaming, and API deadlines. Additional features and transports depend on specific versions/implementations.

Not all RPC uses gRPC, and gRPC does not automatically make a network link as reliable as a local call.

### 8.3. When to Consider an HTTP Resource API

- Exposing a broad interface to browsers/mobile apps and external partners.
- Needing to leverage the HTTP proxy/cache/tooling ecosystem.
- Fitting resource, status, and content negotiation models well.
- Wanting contracts that are stable and easy to inspect with HTTP tools.

### 8.4. When to Consider RPC

- Internal services needing strongly typed interfaces.
- Many calls naturally expressed as methods.
- Wanting framework-level client code generation, streaming, or deadlines.
- Already having matching tooling for schema management, auth, observability, and versioning.

There is no rule that "RPC is always faster" or "REST is always easier." Performance also depends on payload, transport, serialization, connection reuse, network, caching, and business semantics.

### 8.5. Contract-First

One strategy is describing the contract before writing handlers:

- OpenAPI for HTTP APIs within scope.
- Protocol Buffers schema/IDL for RPC depending on tooling.
- JSON Schema or a schema registry for messages/events.

Contract documentation should describe **semantics** beyond data structure: idempotency, permissions, deadlines, retry states, and side effects.

## 9. How Do Local Calls Differ from Network Calls?

Consider:

```python
def get_book_local(book_id: str) -> dict[str, str]:
    return {"book_id": book_id, "title": "Example"}


book = get_book_local("BK-127")
```

Within the same process, a function can directly access memory and return objects per runtime mechanics. For a remote call, data must be **serialized, transmitted over transport, parsed, and authenticated** on the other side.

| Property | Local function call | Network service call |
| --- | --- | --- |
| Latency | Usually tiny compared to a simple network call. | Includes network hops, queues, server processing, TLS/proxies depending on model. |
| Data types | Can return runtime objects directly. | Needs compatible schema/encoding. |
| Failures | Language-level exceptions/process failures. | Timeouts, disconnects, DNS, TLS, network partitions, server errors, application errors. |
| Outcome on lost reply | Caller generally knows how an internal call failed within process scope. | Caller may **not know whether the server committed**. |
| Ordering | Follows process flow and concurrency. | Affected by network, retries, server load, and multiple requests. |
| Security | Same trust boundary if in-process, though authorization still matters. | Requires service identity/auth, TLS, network policies, and explicit authz. |
| Versioning | Modules can deploy together. | Client/server may run multiple versions simultaneously. |
| Resources | Stack/heap/local call overhead. | Sockets, connection pools, threads, queues, memory, bandwidth. |

### 9.1. The Fallacy "A Remote Call Is Just a Normal Function"

Code like `catalog.get_book("BK-127")` can look just like a function call, yet underneath it may be an RPC crossing two network zones and a proxy. Placing it inside a 1,000-iteration loop can spike total latency and backend load drastically.

**Syntactic transparency does not mean behavioral transparency**: networks have distinct failure modes.

### 9.2. Fan-Out

One incoming request to Loan service can trigger 5 remote calls; each call can trigger many more.

```text
One request
   -> Loan API
       -> Member service
       -> Catalog service
           -> Price service
           -> Stock service
       -> Audit service
```

At 100 requests/second, excessive fan-out can generate hundreds or thousands of downstream remote calls/second. Not just service count, but **the dependency graph and load per edge** determine scalability.

### 9.3. N+1 Remote Calls

If Loan service calls Catalog **once per book** to fetch titles for 100 books, that is N+1 remote calls—analogous to the N+1 query problem in DBs.

Possible solutions: a **batch endpoint** fetching multiple IDs at once, passing a projection of needed data, or caching per contract. You must balance payload size, request limits, and data freshness.

## 10. Synchronous vs. Asynchronous: What Exactly Are We Talking About?

"Synchronous" is often used in two different senses:

1. **Synchronous request–response flow:** the caller needs a response before proceeding to a dependent step.
2. **Blocking execution:** a thread is blocked while waiting.

An **async/nonblocking** API can still perform request–response and **wait for the logical result**. Always specify whether you are discussing **flow** or **execution mechanism**.

### 10.1. Sequential Calls

```text
Loan service               Member svc            Catalog svc
    |---- check ------------->|
    |<--- result -------------|
    |---- query book ----------------------------->|
    |<--- result ----------------------------------|
    |-- decide
```

If the two queries are independent, sequential execution makes total time roughly the sum of both call wait times.

### 10.2. Concurrent Fan-Out Then Join

```text
Loan service     |---- check member -------------->|
                 |---- query catalog ------------------------>|
                 |<--- member result -------------------------|
                 |<--- catalog result ------------------------|
                 |-- decide once enough data arrives
```

If both calls are independent and the backend has capacity, overlapping wait times can bring latency close to **the slowest call + overhead**, rather than the sum of both.

However, if the second call depends on the first's result (e.g., needing a fresh token), you cannot ignore the dependency just to go faster.

### 10.3. Async I/O Does Not Automatically Run CPU in Parallel

An event loop can multiplex thousands of network-waiting requests with coroutines. That is different from having thousands of CPU cores computing simultaneously.

If a coroutine runs heavy CPU work without yielding, it can **block the loop** even if the code uses `async def`.

### 10.4. Deadline Thinking

If the overall API has an 800 ms deadline, the service should not grant **800 ms to each sequential downstream call** and still expect to reply on time.

In practice, account for costs:

\[
T_{\text{total}}
=T_{\text{routing}}+T_{\text{dependencies}}+T_{\text{business}}+T_{\text{response}}
\]

in a sequential-segment model. With overlapping calls, \(T_{\text{dependencies}}\) may be close to the max rather than the sum, though scheduling, contention, and retries still apply.

### 10.5. Cancellation Differs from Rollback

If the client cancels waiting for a response, the server may still be running and may have already written to the DB. The caller must distinguish "no longer waiting" from "business effect undone."

## 11. Message Brokers and Event-Driven Communication

Instead of the caller waiting for a response that finishes all work, a system can send a **message** to a queue/topic and let consumers process it later.

```mermaid
flowchart LR
    A["Loan service"] -->|LoanCreated event| B["Message broker"]
    B --> C["Notification service"]
    B --> D["Analytics service"]
    B --> E["Audit projection"]
```

### 11.1. Command and Event

- **Command:** asks a party to do something. Example: `SendLoanReminder`.
- **Event:** notifies that a business fact occurred. Example: `LoanCreated`.

This is the **architectural role of the message**, not just its JSON shape. An event must have semantics of occurrence time and an authoritative source.

### 11.2. Queue and Publish–Subscribe

With a **work queue**, multiple consumers may compete to receive jobs per broker policy.

With a **pub/sub topic**, multiple subscriptions/consumer groups can receive logical copies of the same event by design.

Never claim all brokers always deliver "one event to strictly one consumer" or "to all instances": it depends on queue/topic, subscription group, partitions, and delivery policy.

### 11.3. Accepted Differs from Processed

An API might return:

```http
HTTP/1.1 202 Accepted
Location: /api/v1/jobs/JOB-102

{"job_id":"JOB-102","status":"PENDING"}
```

This is meaningful only if the application defines **where jobs are stored**, how clients query outcomes, and what happens if a worker/broker fails. If jobs sit only in an in-RAM list lost on restart, that limited reliability must be stated clearly.

### 11.4. Common Broker Guarantees

| Mechanism | Practical question to verify |
| --- | --- |
| Broker Ack | At what level did the broker accept the message? In-memory or durable log/quorum? |
| Consumer Ack | Did the consumer report receipt or completion of side effects? |
| At-most-once | May lose messages; limits repeated processing per model. |
| At-least-once | Retries improve delivery odds, yet can cause **duplicate** processing. |
| Ordering | Across whole topic, per partition/key, or per queue? |
| Retention | How long are messages kept and when can they be replayed? |

Do not assume "using Kafka/RabbitMQ/a queue" automatically solves duplicates, business ordering, or DB-write atomicity.

### 11.5. Webhook

A **webhook** is a mechanism where system A proactively sends an HTTP request to an endpoint registered by system B when an event occurs, under the sender's contract.

It is **a notification technique**, typically needing signature verification, timeouts, retry/idempotency, and receiver protection. Never assume a webhook always arrives only once.

## 12. Choosing Request–Response or Event-Driven?

| Need | Request–response often fits | Event/message often fits |
| --- | --- | --- |
| Need immediate answer to decide next step. | Yes. | May require long workflow and async outcome. |
| Look up data by ID. | Yes. | Events can update a read model, yet do not replace all queries. |
| Send email after loan commits. | Possible, though holding request on email adds latency. | Often fits well to decouple and retry. |
| Many parties need to know an event happened. | Caller can fan out, yet increases coupling. | Pub/sub can reduce direct dependencies. |
| Need transaction across multiple components. | Sequential calls do not create a distributed transaction. | Events also do not create a distributed transaction. |
| Need batch load smoothing, backpressure. | Can use server-side queues. | Brokers/workers are structurally well suited. |

### 12.1. An Often Effective Combination

An application can:

1. Receive an HTTP request to create a loan.
2. Execute a **transaction** in the Loan DB.
3. Write event-publish details into a **transactional outbox** in the same transaction.
4. Return a response based on commit outcome.
5. Have a worker publish events from the outbox to the broker.
6. Have the Notification service consume the event and send email using retry/idempotency.

This is not a mandatory sequence for every app; it shows **each communication style solving one responsibility**.

### 12.2. Eventual Consistency

After Loan DB commits, a read model in Analytics service may not reflect the update immediately. If the system chooses **eventual consistency**, it must clarify:

- Which source do users read from?
- When is new data expected to appear in projections?
- If events arrive late/duplicated/failed, how does the system recover?

There is no basis to promise all services see the same state instantaneously just because an HTTP request returned 201.

## 13. Partial Failure: One Component Fails While the Rest Stay Alive

In a single-process program, a fatal error can stop the entire process. In a distributed system, **a node, a link, or a service can fail while the caller keeps running normally**.

Example: Loan API processing a request:

```text
Loan service     Member service       Catalog service       Loan DB
     |                |                    |                   |
     |--- check ----->|                    |                   |
     |<-- valid ------|                    |                   |
     |------ query stock ----------------->|                   |
     |               network link lost    X                    |
     |<--- timeout / unknown outcome                           |
     |                                                         |
```

Loan service is still alive. Member service may be alive. Catalog service **may even still be alive and have finished**, yet the network between two components failed.

### 13.1. States Hard for the Caller to Distinguish

When a request times out, possibilities include:

1. The request **never left the caller**.
2. The request was sent but lost on the way.
3. The request reached the server but **has not started processing**.
4. The server is processing, only too slowly.
5. The server **finished**, yet the response was lost.
6. The server completed part of the side effects and crashed, depending on transaction boundaries.

The caller cannot deduce exactly one of these states from a "timeout" notice alone.

### 13.2. TCP Delivery Is Not Transaction Commit

TCP provides a reliable byte stream under its semantics while connected, yet a TCP-layer ACK does not confirm the application handler updated the DB.

An HTTP `201` response usually speaks to the **API outcome**, while data durability depends on the server's transaction and storage steps.

### 13.3. Network Partition

A **network partition** appears when components cannot communicate over the network under required conditions while some parts still run. They may not know for sure whether a partner failed or is simply unreachable.

This is a core difficulty of distributed systems: **receiving no reply within a period does not prove another machine is dead**.

### 13.4. Fault Model

During design, identify which faults the system aims to tolerate:

- Process restarts or crashes.
- Lost TCP connections or unresolvable DNS.
- A slow but live host.
- A service temporarily returning 503.
- DB commit followed by lost response.
- An AZ/region losing connectivity.
- Clock skew between nodes.

No single retry policy solves every fault type; some errors need **fail fast**, some need **retry**, and some need **status querying**.

## 14. Timeouts and Deadlines: Never Wait Forever

If Loan service waits for Catalog service indefinitely, one client request can tie up resources for a long time, eventually exhausting queues, sockets, workers, and connection pools.

### 14.1. Timeout Is a Wait Limit for One Operation

For example, the caller sets a 300 ms timeout for a catalog query. Without a proper response before the limit, the caller can stop **waiting** and branch to error handling.

**What must not be inferred:** that Catalog service definitely did nothing.

### 14.2. Deadline Is the Final Time Bound for the Whole Work

A request may carry an absolute deadline or a budget counted from start time:

```text
HTTP request budget: 800 ms
   |
   +-- network / proxy: 50 ms
   +-- member call:     150 ms
   +-- catalog call:    200 ms
   +-- DB transaction:  250 ms
   +-- response:         50 ms
   +-- reserve:         100 ms
```

Numbers only **illustrate planned allocation**, not measurements. If member and catalog run concurrently, total dependency time differs from the sum of parts; if one call consumes 600 ms, later steps may lack budget.

### 14.3. Propagating Deadlines Downstream

If the caller has only 120 ms remaining before its deadline, opening a downstream request with a 5-second timeout can create work no longer useful to the original request.

One strategy is to **propagate remaining deadline**, subtracting expected overhead. However, you must account for clocks, how the framework represents deadlines, and whether downstream tasks respect cancellation.

### 14.4. Do Not Use One Timeout for Every Phase

You can distinguish:

- DNS resolution timeout.
- Connection establishment timeout.
- TLS handshake timeout.
- Read/response timeout.
- Overall request deadline.
- Timeout to acquire a connection from a pool.

Each HTTP client/library has different semantics. Picking "timeout 500 ms" without knowing whether it is **per-read** or **end-to-end** can produce unexpected behavior.

### 14.5. Measuring Durations and Clocks

Measuring duration on one machine should prefer a **monotonic clock** per API, rather than relying on wall-clock time that NTP can adjust.

When logs come from multiple machines, timestamps can be skewed. Never deduce causal order merely by sorting all timestamps if clocks are not synchronized to the required level.

## 15. Retries: Helping Survive Transient Errors Yet Risking Doubled Side Effects

Suppose a catalog GET fails temporarily. The client can retry if the contract, deadline, and system state permit.

Yet if a loan-creation request committed on the server before its response got lost, **resending POST as a new intent can create two loans**.

### 15.1. Retry Only When Effects Are Known

A retry decision should rest on:

1. **What kind of error?** Network timeout, 503, 429, 400, 403?
2. **Is the operation safe to repeat?** Read-only, idempotent, or side-effecting?
3. **Is there a request key/identifier to deduplicate?**
4. **Is there enough deadline/budget left?**
5. **Might the backend be overloaded?** Is there a `Retry-After` or rate limit?

HTTP GET is designed to be safe, yet can still incur metered billing or operational effects depending on implementation. Client code must understand **the specific service's contract**, not just look at the HTTP method.

### 15.2. Exponential Backoff

If every retry runs immediately, a recovering backend may be swamped again by thousands of clients. **Exponential backoff** increases wait time after each failure:

\[
d_k=\min(d_{\max}, d_0\cdot 2^k).
\]

Here \(k=0,1,2,\ldots\) is the wait-interval index between attempts, \(d_0\) is the base duration, and \(d_{\max}\) is the cap.

### 15.3. Jitter

If many clients retry at exact intervals \(100,200,400,\ldots\) ms, they can keep generating synchronized waves (*thundering herd*). **Jitter** introduces randomness into delays so retry waves desynchronize.

```python
import random


def full_jitter_delay(
    attempt: int,
    base_seconds: float = 0.1,
    cap_seconds: float = 2.0,
) -> float:
    if attempt < 0 or base_seconds <= 0 or cap_seconds <= 0:
        raise ValueError("invalid parameters")
    ceiling = min(cap_seconds, base_seconds * (2 ** attempt))
    return random.uniform(0.0, ceiling)
```

This is only a **delay-calculation function**; it does not decide which errors to retry or manage deadlines. In real systems, cap **attempt count, total time, and budget** while preventing duplicated side effects.

### 15.4. Retrying at Multiple Layers Can Amplify Load

If a client retries 3 times, the gateway retries 3 times, and a downstream library also retries 3 times, one logical intent can trigger up to **27 attempts at the lowest layer** under a simple multiplicative model.

```text
3 (client) × 3 (gateway) × 3 (library) = 27 attempts
```

Designate **which layer owns retries**, instead of defaulting to "every layer retries just in case."

### 15.5. Retry Storm

An overloaded service returns errors, callers retry quickly, load rises making the service even more overloaded. This loop can cause a widespread outage. Mitigations include backoff, jitter, concurrency limits, circuit breakers, and load shedding.

## 16. Idempotency: Repeating a Request Without Duplicating Business Effects

An operation is **idempotent** per contract if reapplying the same request (within a defined context) does not alter the **final intended effect** relative to running it once.

### 16.1. Contrasting Examples

```text
PUT /profiles/MB-009
{"email":"member@example.com"}
```

If the semantics are "set email to this value," executing twice normally has the same final effect as once under the data model and appropriate conditions.

```text
POST /loans
{"book_id":"BK-127","borrower_id":"MB-009"}
```

If each POST creates a new loan, two calls **can create two loans**. To retry safely when a response is lost, additional design is required.

### 16.2. Idempotency Key

The client sends:

```http
POST /api/v1/loans HTTP/1.1
Idempotency-Key: REQ-202
Content-Type: application/json

{"book_id":"BK-127","borrower_id":"MB-009"}
```

The server can store:

```text
request_key = REQ-202
payload_fingerprint = ...
result = {"loan_id":"LN-001","status":"OPEN"}
```

Upon receiving the **same key and same content per contract** again, the server returns the recorded result or appropriate processing status instead of creating a new loan.

### 16.3. Keys Must Be Protected in a Shared Store

An in-memory dict on one API instance does not protect requests routed to another instance or across restarts.

A data model:

```sql
CREATE TABLE request_results (
    request_key TEXT PRIMARY KEY,
    request_digest TEXT NOT NULL,
    loan_id TEXT NOT NULL
);
```

With multiple writers, you need a **transaction/unique constraint** or equivalent mechanism at the authoritative data source to handle races when two requests with the same key arrive concurrently.

### 16.4. Same Key with Different Payload Needs a Policy

If `REQ-202` was first used with `BK-127` and next time with `BK-999`, the server must not silently return the same result as if the two requests were identical when the contract forbids reusing a key for a different payload.

Policy can return a conflict or explicit error; define **key scope, TTL retention, and how requests are compared**.

### 16.5. Idempotency Does Not Promise Code Runs Only Once

Handlers can execute repeatedly, brokers can redeliver messages; the goal is **coordinating business effects so they do not duplicate wrongly**. Understand the boundaries of the guarantee, especially when side effects span multiple systems.

## 17. Circuit Breakers, Bulkheads, and Concurrency Limits

A slow service can cause many callers to wait and exhaust threads, connections, or worker pools.

### 17.1. Circuit Breaker

A **circuit breaker** tracks errors per policy and can transition between conceptual states:

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: error threshold reached
    Open --> HalfOpen: after recovery test interval
    HalfOpen --> Closed: enough success signals
    HalfOpen --> Open: probe failed
```

- **Closed:** allows calls per policy.
- **Open:** temporarily rejects/short-circuits to avoid sending more load to a failing dependency.
- **Half-open:** allows a limited number of probes to evaluate recovery.

Circuit breakers aid containment, yet **do not fix the backend**. If thresholds/timers are misconfigured, they can reject requests that would have succeeded.

### 17.2. Bulkhead

**Bulkhead isolation** reserves separate resources/limits per dependency group or work type so one slow dependency cannot consume all resources for unrelated requests.

For instance, Loan API maintains separate pools/concurrency budgets for Member service and Catalog service instead of letting one dependency occupy every worker.

### 17.3. Backpressure and Admission Control

If 1,000 requests/second arrive while downstream handles 200 requests/second, queues will grow if unbounded. Measures include:

- Bounded queues.
- Semaphores/in-flight limits.
- Rate limits or early rejection with appropriate status codes.
- Waiting with explicit deadlines.
- Batching and backend optimization.

Raising the number of waiting coroutines from 1,000 to 100,000 does not make the backend process faster.

### 17.4. Fallback

If Catalog service fails, Loan API might use **permitted stale cached data** to display a book title, yet **should not rely on a stale cache to decide remaining copy count and record a loan**.

Fallbacks must be defined by **business sensitivity and data authority**, not merely to boost HTTP 200 rates.

### 17.5. Retries + Circuit Breakers + Deadlines Must Work Together

A request near its deadline should not keep retrying until the circuit breaker trips and then return a result after the client gave up. All reliability controls must jointly respect **remaining useful work and resource caps**.

## 18. State, Sessions, and the Stateless Server Model

An API server is called **stateless at the request communication level** when each request carries all information the server needs to process it per contract, without relying on a conversation session stored in one specific instance's memory.

That **does not mean the whole system is stateless**: loans, accounts, tokens/revocation, and transaction outcomes still have to be managed.

### 18.1. The Mistake of Storing Business State in Only One Instance

```text
Instance A: LOANS["LN-001"] = ...
Instance B: LOANS = {}
Load balancer sends next request to B
=> B cannot find the loan
```

If data must persist and be shared across instances, you need an **authoritative data store** decoupled from instance lifecycles or an explicit state replication/affinity mechanism.

### 18.2. Sticky Sessions

A load balancer can try to route a client to the same instance per policy (*session affinity/sticky sessions*). This can help some legacy apps, yet does not make process state durable when an instance dies or is replaced.

### 18.3. Tokens Alone Do Not Prove Every Permission

Clients can send an access token for server authentication. The server must still:

- Verify the token per mechanism and trust configuration.
- Check audience/issuer/expiry or equivalent conditions.
- Check authorization for the **specific resource**.
- Handle revocation policies and changing account data per the system model.

A valid token does not mean the caller is allowed to borrow any book.

### 18.4. Session Data and Caching

A session can live in a DB, distributed cache, or stateless token design, each carrying trade-offs in revocation, latency, privacy, and fault tolerance.

Systems should state clearly "stateless **at which layer**," avoiding the assumption that anything kept in server RAM is harmless when scaling.

## 19. Service Identity, TLS, and Inter-Service Access Control

A request crossing a network can be observed, modified, or spoofed under various threat models. Knowing only the source IP or service name **is insufficient** to verify the caller is authorized to execute a transaction.

### 19.1. Three Distinct Responsibilities

| Responsibility | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is sending the request? | Verifying access token, client certificate, service identity. |
| **Authorization** | What is that party allowed to do? | Member service may only read member status; Loan service may create loans per policy. |
| **Confidentiality/integrity in transit** | Could transmitted data be eavesdropped or tampered with? | TLS with proper endpoint verification. |

These three responsibilities **are related yet do not substitute for one another**. Establishing a TLS connection does not mean the caller has permission to modify the inventory table.

### 19.2. HTTPS with Server Verification

When Loan service calls `https://catalog.example.com`, the HTTP client should verify the TLS certificate and hostname per configured trust roots.

Connecting to a correctly routed IP without verifying hostname/certificate can expose data to an unintended endpoint.

### 19.3. mTLS

**Mutual TLS** lets both client and server authenticate identity using certificates under a trust model.

It fits certain service-to-service communications, yet:

- Certificate lifecycles, trust roots, and rotation must be managed.
- Authenticated identity must map to **business permissions**.
- An mTLS connection can still carry a malformed payload or an unauthorized operation.

### 19.4. End-User Identity Across Multiple Services

A user calls Loan API. Loan API then calls Catalog API. Catalog API needs to know:

- Is **Loan service** calling, or the end user?
- On behalf of which user is the request running?
- Does the service have permission to perform this action on the user's behalf?
- Which data may be disclosed to that role?

Never blindly trust caller-supplied headers like `X-User-Id` without a controlled gateway/trust boundary. Some designs use token exchange, delegated authorization, or service identity combined with user context per policy.

### 19.5. Secrets and Logs

Never write bearer tokens, private keys, or passwords to logs, query strings, or error responses. Request IDs aid tracing without copying sensitive credentials.

### 19.6. Zero Trust Is a Set of Principles, Not Just Enabling TLS

Treat every request crossing a trust boundary as needing authentication/authorization per appropriate policy. Do not rely solely on IPs being in a private subnet or services running in the same cluster.

## 20. Data and Versioning: Client/Server May Deploy at Different Times

In a multi-service system, Loan service may run a new version while Catalog service runs an older one. Thus API contracts need **controlled evolution**.

### 20.1. Adding Fields Is Often Easier Than Removing Them

Schema v1:

```json
{"book_id":"BK-127","title":"Example"}
```

Schema v2:

```json
{"book_id":"BK-127","title":"Example","category":"Computer Science"}
```

A client designed to **ignore unknown fields** can still read v2. Yet this is a property of a specific parser/contract, not an automatic guarantee for every schema/RPC.

### 20.2. Breaking Changes

For example, renaming `book_id` to `id` and dropping the old field. Previous-version clients may fail immediately.

Consider:

- Endpoint/schema versioning.
- Expand–migrate–contract.
- Supporting both formats during transition.
- Deprecation windows and consumer notices.
- Contract tests between producers/consumers.

### 20.3. Numbers, Times, and Currency

If one side sends `price=12.5` without currency unit or rounding rules, the other side can misprocess it. For timestamps, specify timezone/offset, precision, and business semantics.

A proper contract states **the meaning of data**, not just `number` or `string`.

### 20.4. Nullable, Optional, and Absent

Field `due_date`:

- Absent from message.
- Present with value `null`.
- Present with a valid date string.

These three states can carry different meanings per schema. A PATCH API must specify whether "absent" means keep unchanged or clear the value, rather than guessing arbitrarily.

### 20.5. Event Versioning

A `LoanCreated` message can sit in a broker for days and later be replayed by a newer consumer. If the event schema evolved, consumers must know how to read older versions still within retention.

Event schema compatibility often requires considering **both new producers and new consumers**, not just current online APIs.

### 20.6. Consumer-Driven Contract Tests

A consumer can document which fields/semantics it actually relies on. Contract tests help catch producers breaking consumers with format changes. Yet they do not replace integration tests for network, authentication, timeouts, or DB consistency.

## 21. Who Owns the Data, Who Is Allowed to Write?

In microservice design, dividing data ownership clarifies responsibilities and transaction scope.

For example:

- Member service owns member status.
- Catalog service owns book metadata.
- Loan service owns loan records.
- Stock service (if separated) may own lendable copies and reservations.

### 21.1. Avoid Letting Every Service Edit the Same Table Without Boundaries

If Loan, Catalog, and Notification services all directly update `book_stock` in the same DB, it becomes hard to tell:

- Who protects the inventory invariant?
- Who checks update permissions?
- Which services break on a schema change?
- Which service owns fixing corrupted data?

Splitting services while letting all of them directly edit one another's DB retains data coupling while adding network coupling.

### 21.2. Calling APIs Does Not Automatically Create a Cross-Service Transaction

```text
Loan service:
  1. Call Stock service: reserve one copy -> success
  2. Write Loan DB: create loan -> failed
```

The result can be a reserved copy with no loan. Two operations belong to two state sources; "both ran inside one HTTP request" does not mean they are atomic.

### 21.3. Distributed Transactions

Protocols like **two-phase commit (2PC)** coordinate transactions across participants supporting that model, yet they carry overhead, blocking states, and specific operational/failure conditions.

Do not claim any HTTP service automatically joins a 2PC transaction just by sending a header or opening a local transaction.

### 21.4. Saga

A **saga** organizes a sequence of local operations with error-handling/undo steps (*compensations*) per workflow:

```text
1. ReserveStock      -> success
2. CreateLoan        -> failed
3. ReleaseStock      -> compensation
```

Compensation **is not necessarily a perfect physical reversal**. For example, once an email is sent to a user, you cannot make the recipient "unsee the email"; you may have to send a correction notice.

### 21.5. Orchestration and Choreography

- **Orchestration:** a coordinator directs workflow steps, tracks progress/errors, and commands participants.
- **Choreography:** services react to published events without a single central coordinator for every step.

Both have trade-offs in control-flow clarity, coupling, observability, and error handling. Choose based on real complexity, not architectural fashion.

### 21.6. Defining Intermediate States

A loan may pass through:

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Reserved: copy reserved
    Reserved --> Confirmed: loan saved
    Reserved --> Compensating: loan write failed
    Compensating --> Failed: reservation released
    Pending --> Failed: insufficient stock
```

Real systems may also need states like `UNKNOWN`, `RETRYING`, or `NEEDS_MANUAL_REVIEW` if compensation fails too. Do not simply hide unknown outcomes.

## 22. Transactional Outbox and Post-Commit Events

Suppose Loan DB committed, yet the app crashed before sending `LoanCreated` to the broker. Notification service will not know to send an email without a recovery mechanism.

Conversely, if the event is published **before commit** and the commit fails, Notification service might announce a nonexistent loan.

### 22.1. Dual-Write Problem

```text
DB commit succeeds ----X---- broker send fails

or:

broker send succeeds ----X---- DB commit fails
```

Two separate systems do not automatically participate in the same local transaction.

### 22.2. Transactional Outbox Pattern

Within **one transaction in Loan DB**, write:

1. The loan record.
2. A record in an `outbox` table representing the event to emit.

After commit, a worker fetches unpublished events from the outbox and sends them to the broker:

```mermaid
flowchart LR
    A["HTTP handler"] --> T["DB transaction"]
    T --> L["loan row"]
    T --> O["outbox row"]
    O --> W["Outbox publisher"]
    W --> B["Message broker"]
    B --> N["Notification consumer"]
```

### 22.3. Outbox Does Not Guarantee Physical Exactly-Once Sending

If the publisher sends to the broker successfully but crashes before marking the event sent, it can republish. Hence **consumers still need idempotency/deduplication**, and the outbox worker needs suitable retry/claim/checkpoint strategies.

Outbox prevents **forgetting the intent to publish a committed event**, within proper transaction and operational bounds, rather than creating exactly-once delivery at every layer.

### 22.4. Event ID and Ordering

An event might contain:

```json
{
  "event_id": "EV-101",
  "event_type": "LoanCreated",
  "loan_id": "LN-001",
  "aggregate_version": 4,
  "occurred_at": "2026-11-29T09:00:00Z"
}
```

`event_id` supports deduplication; `aggregate_version` helps detect duplicates/out-of-order events for an entity per business rules; `occurred_at` helps observability yet does not guarantee absolute cross-machine order.

## 23. Service Discovery and Load Balancing

In multi-instance environments, clients need to find a **servable endpoint** without hardcoding each process's address.

### 23.1. Discovery by Name

A client can use:

- DNS records for a service domain.
- Internal cluster DNS.
- A registry/service discovery API.
- Configured sidecars/proxies/service mesh.

Each mechanism has different TTL, health, endpoint update, and client-handling policies.

### 23.2. Client-Side vs. Server-Side Load Balancing

| Type | Who picks the instance? | What to understand |
| --- | --- | --- |
| **Client-side** | Client library/sidecar picks from endpoint list. | Client needs fresh discovery/health and selection policy. |
| **Server-side** | Client calls a proxy/load balancer; proxy picks backend. | Proxy becomes a component needing monitoring/scaling/HA. |

"One hostname → one IP → one backend" is not always true. One IP may represent a load balancer, and one hostname may return multiple IPs.

### 23.3. Load Distribution Strategies

- Round-robin or weighted selection.
- Least-connections/least-loaded per available metrics.
- Consistent hashing/affinity when sharding data by key.
- Health-aware routing and zone-aware routing.

No strategy guarantees every request takes equal processing time. A long report request can occupy a worker longer than reading a book title.

### 23.4. Health Checks

**Liveness** asks whether the process can still run per suitable check. **Readiness** asks whether the instance is ready to accept new traffic. A service can be alive yet not ready because it is migrating or not yet connected to a dependency.

A health endpoint returning 200 also **does not prove every business operation succeeds**. Health checks must be informative without overloading downstream systems.

### 23.5. Connection Pooling

Establishing fresh TCP/TLS per remote call can incur overhead. HTTP clients commonly use **connection pools/keep-alive** to reuse connections per protocol.

Watch out for:

- Max connections and pool acquisition timeouts.
- Idle connections closed by the server/proxy.
- DNS changing IP while old pooled connections still point to the old endpoint.
- HTTP/2 multiplexing multiple streams on one connection, with corresponding limits.

Never equate "100 waiting requests" with "definitely 100 TCP connections."

### 23.6. Load Balancing Does Not Fix Local State

If a loan exists only in instance A's memory, the next request routed to instance B may not see the data. A load balancer only picks where to send requests; **the source of truth and replication/session strategy** solve state sharing.

## 24. Inter-Service Caching: Fewer Calls, Yet Risk of Stale Data

A Loan service frequently looking up book title `BK-127` might cache the title for a period.

### 24.1. Data Easier to Cache

- Infrequently changing metadata (book title, genre).
- Lookup results with explicit freshness contracts.
- Public data independent of user permissions.

### 24.2. Data Requiring Caution

- Remaining borrowable copy count.
- Member borrowing quota.
- Payment status.
- Recently revoked permissions.

If a cache returns **available=1** while the DB already has 0, the caller must still let the authoritative source decide the loan via a transaction/conditional update.

### 24.3. Cache Keys and Tenant Isolation

If returned data depends on user or tenant, caching solely by `book_id` can serve one user's data to another. Cache keys and policies must include necessary **permission context** and avoid storing secrets in public caches.

### 24.4. TTL and Invalidation

TTL limits cache age per policy; it does not prove a record is accurate at every moment before expiration. Event-based invalidation can improve freshness, yet events can arrive late or be lost under the failure model.

### 24.5. Cache Stampede

When a popular key expires, thousands of requests hit downstream simultaneously to recompute it. Use single-flight, bounded concurrency, jittered TTL, or stale-while-revalidate per contract.

If a service is already overloaded, a cache miss storm can amplify failures similarly to a retry storm.

## 25. Scaling Systems: Scale-Out Is More Than Raising Instance Count

If Loan service runs three instances instead of one, total request capacity **can increase**, provided other bottlenecks do not cap it.

### 25.1. Scale Up and Scale Out

- **Scale up:** increase resources on one machine/instance.
- **Scale out:** increase the number of instances/nodes distributing work.

Scale-out typically demands session/state sharing design, load balancers, DB capacity, and multi-instance monitoring.

### 25.2. Dependency Graphs Create Limits

```text
100 Loan instances ---> 1 DB primary with finite write capacity
```

Adding Loan instances can raise DB contention, queue depth, and latency instead of increasing committed loans.

### 25.3. Amdahl as a Reminder

Any non-parallelizable portion or shared contention point limits speedup. Do not expect "n machines = n times faster" when synchronizing on a hot DB row, shared CPU, or network limit.

### 25.4. Availability Does Not Automatically Scale with Instance Count

If all three instances share one database with no failover plan, a DB outage can still take down the whole service.

Inspect **failure domains**: host, zone, network, registry, secrets, identity provider, storage. Replicating only the application tier does not remove shared single points of failure.

### 25.5. Queueing and Little's Law

In a stable system under consistent measurement definitions:

\[
L=\lambda W
\]

where \(L\) is the average number of items in the system, \(\lambda\) is average throughput, and \(W\) is average time an item spends in the system.

For instance, if a service completes 200 requests/second with 0.1 second average latency, about 20 requests are in the system on average. **Increasing in-flight count** when the backend is already saturated may only raise \(W\) without raising \(\lambda\).

### 25.6. Capacity Planning

To size instances:

1. Measure representative workload and bottlenecks.
2. Define latency SLO, target throughput, and acceptable error rate.
3. Measure connection pools, DB queues, CPU, RAM, network, cache hits.
4. Scale gradually and observe saturation points.
5. Keep headroom for traffic bursts, rolling deploys, and an instance failure.

Do not use registered user count as the sole metric for worker count. You need **concurrent request rates and resource consumption**.

## 26. Python Example: Client Calling a Local HTTP Server

The goal of this example is to show clearly two **processes communicating over HTTP** without needing a cloud environment. This is **illustrative study code**, not auto-executed in documentation and not a production web server.

### 26.1. Simple Server

```python
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


BOOKS = {
    "BK-127": {"book_id": "BK-127", "title": "Book example", "available": 3},
}


class BookHandler(BaseHTTPRequestHandler):
    def send_json(self, status: int, value: object) -> None:
        payload = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        prefix = "/api/v1/books/"
        if not self.path.startswith(prefix):
            self.send_json(404, {"error": {"code": "NOT_FOUND"}})
            return

        book_id = self.path[len(prefix):]
        if "/" in book_id or "?" in book_id or not book_id:
            self.send_json(400, {"error": {"code": "BAD_BOOK_ID"}})
            return

        book = BOOKS.get(book_id)
        if book is None:
            self.send_json(404, {"error": {"code": "BOOK_NOT_FOUND"}})
            return

        self.send_json(200, book)


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 8081), BookHandler)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
```

Explanation:

- `127.0.0.1` accepts connections only via **IPv4 loopback** on the server host per the chosen bind.
- `8081` is an example TCP port, not HTTPS port 443.
- `BaseHTTPRequestHandler` provides the basic API for reading HTTP requests.
- `send_json` creates a UTF-8 body and sets `Content-Length` to **byte count**, not Unicode character count.
- `ThreadingHTTPServer` can handle multiple connections with threads per library capability, yet does not automatically make global data safe for concurrent updates.

**Important limitations:** the handler only supports GET on static data, with no TLS, no authentication, no rate limits, and no production resource quotas. Code should only be run on localhost in authorized practice environments. Do not expose this prototype as a public service.

### 26.2. Simple Client

```python
import json
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def fetch_book(book_id: str) -> dict:
    if not book_id or "/" in book_id or "?" in book_id:
        raise ValueError("invalid book_id for example")

    url = f"http://127.0.0.1:8081/api/v1/books/{book_id}"
    try:
        with urlopen(url, timeout=2.0) as response:
            if response.status != 200:
                raise RuntimeError("unexpected response status")
            payload = response.read(64 * 1024 + 1)
            if len(payload) > 64 * 1024:
                raise ValueError("response too large")
            value = json.loads(payload.decode("utf-8"))
            if not isinstance(value, dict) or value.get("book_id") != book_id:
                raise ValueError("response failed minimal schema check")
            return value
    except HTTPError as exc:
        raise RuntimeError(f"HTTP error status={exc.code}") from exc
    except URLError as exc:
        raise RuntimeError("Cannot connect to service") from exc


# Call only when the example localhost server is running:
# print(fetch_book("BK-127"))
```

This is a **minimal model**, lacking general query encoding, redirect policies, authentication, TLS, connection pooling, or retry/idempotency. It only illustrates that the caller needs to:

1. Build the endpoint.
2. Set a timeout.
3. Send the HTTP request.
4. Handle HTTP/network errors.
5. Decode and **validate the response schema**.

If you start the server in one process and run the client in another on the same machine, they communicate over the **socket/network stack** instead of passing a dict directly between processes.

### 26.3. Response Trust Boundary

A response with status 200 yet body `{"book_id":"BK-999"}` is invalid for request `BK-127` under this example's contract. The client must check **content**, not just status.

Real applications need thorough schema validation, size limits, and handling of client library errors such as decode/protocol errors, timeouts, and cancellations.

### 26.4. When Switching to HTTPS

A client using `https://...` must verify the TLS certificate/hostname per library and policy. Never disable certificate verification just to "make the error go away" in production; doing so alters the security boundary.

## 27. Observing Communication: Logs, Metrics, and Distributed Tracing

When a request traverses multiple services, knowing only HTTP 500 at the gateway is insufficient to identify the failing layer.

### 27.1. Correlation ID

A logical request can carry an ID:

```text
request_id = REQ-202
```

Services log appropriate metadata:

```text
Gateway: request_id=REQ-202 start
Loan:    request_id=REQ-202 member lookup start
Member:  request_id=REQ-202 returned 200
Loan:    request_id=REQ-202 stock reservation start
Stock:   request_id=REQ-202 returned timeout
Gateway: request_id=REQ-202 returned 504
```

The ID links events, yet must **not be used as an authentication token**. If callers can supply an ID, the system must validate format/length and prevent untrusted headers from causing log injection or collisions.

### 27.2. Trace ID and Spans

**Distributed tracing** follows a logical operation across network boundaries:

```text
Trace T-100
  Span Gateway request (0 ms -> 410 ms)
    Span Loan handler (15 ms -> 390 ms)
      Span Member RPC (25 ms -> 100 ms)
      Span Catalog RPC (25 ms -> 280 ms)
      Span DB transaction (290 ms -> 370 ms)
```

Spans have **parent–child** relationships per trace context. When calls overlap, summing all span durations **double-counts time** and does not equal end-to-end latency.

### 27.3. Per-Dependency Metrics

| Metric | Value for debugging |
| --- | --- |
| Request rate | Current load and changes after deploy. |
| Error rate | Failure ratio by service, endpoint, error type. |
| Latency p50/p95/p99 | Latency distribution, especially tail latency. |
| In-flight requests | Number of items currently executing/waiting. |
| Connection pool waiting | Pressure on the pool. |
| Queue depth/age | Backpressure and backlog condition. |
| Retry count | Potential load amplification. |
| Circuit breaker state | Is the dependency being throttled per policy? |
| DB transaction latency | Time spent writing/waiting on locks/committing. |
| Broker consumer lag | Are consumers keeping up with message rate? |

### 27.4. RED and USE as Questioning Frameworks

- **RED:** Rate, Errors, Duration for called services.
- **USE:** Utilization, Saturation, Errors for resources like CPU, disk, pools.

These are two complementary viewpoints, not the entirety of SRE methodology. A high HTTP 200 rate can still mask a **corrupt business data** bug if invariants are unmeasured.

### 27.5. Cardinality

Attaching `user_id` or `request_id` as labels on every time-series metric can create enormous series counts, making metrics systems costly. High-cardinality IDs fit better in **logs/traces** with data-protection policies.

### 27.6. Logs Must Be Protected

Do not put access tokens, passwords, cookies, sensitive user data, or payment info into logs just for debugging. Trace context also needs validation/filtering across trust boundaries to prevent spoofing and data leaks.

## 28. End-to-End Latency, Fan-Out, and Tail Latency

Suppose a Loan API request calls **two independent services**: Member takes 100 ms, Catalog takes 220 ms; other processing takes 80 ms.

### 28.1. Sequential Calls

In a model with no overlap and ignoring other overhead:

\[
T_{\mathrm{seq}}\approx100+220+80=400\text{ ms}.
\]

### 28.2. Concurrent Calls

If both calls start at the same time with no contention:

\[
T_{\mathrm{conc}}\approx\max(100,220)+80=300\text{ ms}.
\]

The benefit is **overlapping wait time**, not that two requests run across two CPU cores for the entire 220 ms.

### 28.3. Fan-Out Increases Tail Latency Risk

If a request must wait for **all** 10 dependencies, just one slow dependency slows down the entire request. If events are independent in a simplified model and each dependency meets its deadline with probability \(p\), the probability all 10 meet the deadline is \(p^{10}\), not \(p\).

For example, with \(p=0{,}99\):

\[
0{,}99^{10}\approx0{,}904.
\]

This is an **example assuming independence**, not a law measuring all real systems. Dependencies can share network/DB faults; real environments often exhibit **correlated failures** and nontrivial distributions.

### 28.4. Hedged Requests Require Caution

Some systems send a second read request when the first is slow to reduce tail latency. Yet that increases load, can worsen backend overload, and **is unsuitable for non-idempotent side effects** without a safe protocol.

Do not treat speculative/hedged retries as a default solution for every API.

### 28.5. Measuring Real Latency

Separate:

- DNS/service discovery.
- TCP connection/TLS handshake.
- Proxy queue.
- Downstream handler/DB processing.
- Response transfer.
- Client parsing.

Many segments can overlap or be cached; decomposition is valid only with traces/metrics tied to clear measurement milestones. **Never sum all span durations** to infer latency when spans overlap.

## 29. Testing Distributed Communication

Beyond business-logic unit tests, systems need testing for conditions that arise only with multiple processes and networks.

### 29.1. Contract Tests

Verify requests/responses against schema and semantics:

- Status 200/201/4xx/5xx.
- Required fields, optional fields, date/number formats.
- Error rules, permissions, and retries.
- Producer/consumer versions during rolling deploys.

### 29.2. Integration Tests

Spin up real services or an equivalent controlled environment to verify:

- Clients can resolve endpoints and connect properly.
- TLS/mTLS/auth occur per policy.
- DB transactions and event producers/consumers coordinate properly.
- No hidden dependency on localhost when running across multiple containers.

### 29.3. Fault Injection

In an authorized test environment, simulate:

- Server returning 503.
- Connection reset.
- Response delayed past deadline.
- Broker delivering duplicate messages.
- Replica returning stale reads.
- An instance stopping mid-workflow.
- DB commit succeeding while the response is lost.

Tests must verify **final state and side-effect count**, not merely "did the client see an error."

### 29.4. Retry Test with Request ID

A controlled test:

1. Send `REQ-202` with payload to borrow `BK-127`.
2. Let the DB commit succeed.
3. Intentionally drop the response on the test client side.
4. Resend the same request key.
5. Verify only **one business loan** exists, with the same result per contract.

If two web instances handle two calls in parallel, the test must verify DB uniqueness/key constraints, not just a local dict.

### 29.5. Load and Tail-Latency Testing

As concurrency increases, measure throughput, p95/p99, timeout rate, queue depth, and pool wait times. If the backend is saturated, adding workers can raise latency even if more requests are accepted.

### 29.6. Security Tests

Test missing/expired tokens, wrong service identity, insufficient permissions, oversized payloads, invalid schemas, and spoofed headers inside an authorized test environment.

Do not test by scanning or sending unauthorized load to external services.

### 29.7. Concurrency Correctness

Two callers simultaneously try to borrow the last copy. Tests must prove **at most one valid transaction** succeeds per invariant, even across two API instances and two different connections.

**HTTP 201 on both requests indicates a business bug** when only one copy remains, even if the network stack works flawlessly.

## 30. Integrated Case Study: Borrowing a Book Across Multiple Services

Design a feature:

> A user picks a book; the system verifies borrowing eligibility, checks availability, creates a loan, and sends a notification. Requests may arrive multiple times due to retries; two loans must not be created for one borrowing intent, and loans must not exceed copy count.

### 30.1. Separating Responsibilities

| Component | Primary responsibility | What must not be assumed |
| --- | --- | --- |
| Browser/mobile client | Render UI, gather input, send requests, show status. | Does not decide authoritative stock. |
| API gateway | Route requests, enforce suitable policies, attach request info. | Does not automatically know if DB transaction committed. |
| Loan service | Loan rules and state, idempotency. | Cannot treat calling Stock API as automatically inside Loan DB's transaction. |
| Member service | Member info/status per ownership. | Do not let every service edit member records directly. |
| Catalog service | Book metadata and lookup interface. | Cached metadata does not prove actual available copy count. |
| Stock owner/DB | Source of truth for available/reserved copies. | Do not trust stock counts sent by clients. |
| Broker/notification | Emit and process post-business events/emails. | Can deliver duplicates/late and needs idempotency. |

### 30.2. Overall Diagram

```mermaid
flowchart TD
    C["Client"] --> G["Gateway"]
    G --> L["Loan service"]
    L --> M["Member service"]
    L --> D["Catalog service"]
    L --> TX["Transaction owner: loan + stock or reservation workflow"]
    TX --> O["Outbox / event publisher"]
    O --> Q["Broker"]
    Q --> N["Notification service"]
    Q --> A["Analytics projection"]
```

The **transaction owner** is explicitly labeled because there are two valid designs for transaction scope.

### 30.3. Option A — Stock and Loans in One Transactional DB

If Loan service owns both available stock and loan tables, it can **check–update stock and create the loan in one transaction**:

```text
BEGIN
  verify idempotency_key not yet processed
  UPDATE book_stock SET available = available - 1
    WHERE book_id = ... AND available >= 1
  if no row updated: reject
  INSERT loan row
  INSERT idempotency result/outbox event
COMMIT
```

Advantage: clear business atomicity boundaries if the DB supports corresponding operations/constraints.

Trade-off: one service/DB owns multiple related pieces of state; stock updates are not fully split into an independent service.

### 30.4. Option B — Stock Service Separately Owns Inventory

If Stock service has its own DB, Loan service must coordinate a **reservation** and the Loan DB transaction over the network:

```text
Request -> Loan service
  1. Member check
  2. Reserve stock (reservation_id and request_key)
  3. Create loan locally
  4. Confirm reservation
  5. Publish event after appropriate commit
```

If step 3 fails, the reservation must be released. If step 4 times out, we must know whether the reservation confirmed. You may need a saga/coordinator, reservation TTLs, PENDING/CONFIRMED states, and reconciliation.

**Option B does not become a system-wide atomic transaction just because HTTP calls are made sequentially.**

### 30.5. HTTP Contract for Creating a Loan

```http
POST /api/v1/loans HTTP/1.1
Authorization: Bearer <valid-token-per-policy>
Idempotency-Key: REQ-202
Content-Type: application/json

{"book_id":"BK-127"}
```

`<valid-token-per-policy>` is merely a placeholder illustrating the header field, not a real secret. The server derives the borrower from proper identity/permissions rather than blindly trusting a user ID sent by the client.

Success response per hypothetical contract:

```json
{"loan_id":"LN-001","status":"CONFIRMED"}
```

Response when final outcome is not yet confirmed:

```json
{"request_id":"REQ-202","status":"PENDING"}
```

Define matching HTTP status codes and a job/status lookup endpoint. Never use `CONFIRMED` if steps considered mandatory by the contract **have not actually finished**.

### 30.6. Two Requests Trying to Borrow the Last Copy Simultaneously

Two clients submit concurrent requests when `available=1`. Both API instances might see "1" in a stale cache.

Rules:

- Caches can display approximate info if the UI permits.
- The loan-creation decision step must use the **authoritative stock source**.
- Only one reservation or valid conditional update may claim the last copy.
- The other request must receive a clear business outcome, never a false success loan.

### 30.7. After Commit, Should Sending Email Block the Response?

Normally email notification is post-processing. If not mandatory to validate the loan, emit an event post-commit via outbox and handle notifications asynchronously.

However, if the business contract mandates **email as required legal proof prior to confirmation**, the architecture must revisit success milestones and failure modes. Do not unilaterally decide emails are "unimportant" just to make the system fast.

### 30.8. Timeout Plan

Example 1,000 ms end-to-end deadline:

```text
0–80 ms      gateway, parse, auth context
80–280 ms    member/catalog checks (can run concurrently)
280–730 ms   reservation/DB transaction
730–900 ms   response assembly
900–1000 ms  reserve
```

This is a **hypothetical study budget**, not a real system's SLO. Measure and set per-dependency timeouts from real latencies, retry budgets, and failure models.

### 30.9. What If Member Service Does Not Respond?

If checking eligibility is a **mandatory prerequisite to lend**, Loan service must not treat "timeout → allow" without an authoritative policy permitting alternative verified info.

It can return a temporary error or leave the request pending per contract. **Fail open** fits only where risk has been assessed and an explicit policy exists.

### 30.10. What If Catalog Service Does Not Respond?

If only the book title is needed for display, a controlled stale cache may suffice. Yet if deciding whether a book is borrowable depends on Catalog-owned attributes (e.g., restricted material type), clarify **freshness and authoritative source** before deciding.

### 30.11. What If DB Commits Yet Response Is Lost?

The client gets a network timeout and retries with the **same `Idempotency-Key`**. The server looks up the recorded state/key; if the first transaction finished, return the `LN-001` result per contract instead of creating `LN-002`.

This is a **lost-reply** problem; it cannot be solved merely by raising TCP timeouts.

### 30.12. What If the Event Arrives Twice?

Notification service must track whether `event_id` was processed per policy. Because sending email is an external side effect outside the DB, updating a dedup table solely before or after sending creates different failure windows; choose states and workflows reliable enough for the required guarantee.

**Never claim email is strictly once** if the email provider lacks idempotency or matching confirmation/reconciliation protocols.

### 30.13. What If API Scales Up Instances?

Every instance must share the authoritative state/transaction ownership and idempotency store. Never keep records primarily in per-instance dicts expecting the load balancer to synchronize them.

### 30.14. Key Measurements

- Committed loans per minute.
- Duplicate-key requests deduplicated.
- Out-of-stock rate, permission rejections, downstream timeouts.
- End-to-end and dependency-span p95/p99 latency.
- DB lock/connection pool contention.
- Outbox lag and event delivery time to consumers.
- Queue age, retry counts, and stuck compensations.

A system with low p99 that creates two loans when only one copy exists is still an **incorrect system**.

### 30.15. When Are Many Microservices Unnecessary?

If a small team operates a library app with low traffic, tightly coupled transaction steps, and little independent scaling need, **a modular monolith with a transactional DB** can be simpler with fewer failure boundaries.

Separate services should be introduced only when **concrete benefits** (ownership, scaling, isolation, deployment) justify network, data consistency, versioning, and observability costs.

## 31. Common Misconceptions

| Misconception | What to understand accurately |
| --- | --- |
| "Client is always the browser, server is always the final backend." | A service is a server to its callers and a client to its dependencies. |
| "Each service is a separate physical machine." | A logical service can have many instances on various VMs/containers/hosts. |
| "One API request is one network packet." | It can span many packets, and one connection can carry many requests. |
| "Using JSON over HTTP means proper REST." | REST has architectural constraints; JSON/HTTP are just data-transfer technologies. |
| "RPC over a network is like a local function call." | Networks have latency, timeouts, partial failures, serialization, and version skew. |
| "TCP ACK means DB transaction committed." | Transport acknowledgment and application commit belong to different layers. |
| "Timeout means the server did nothing." | The request may have been processed, committed, and lost its response. |
| "Retries always make systems more reliable." | Improper retries can duplicate side effects or cause retry storms. |
| "POST can never be retried." | It can be retried safely if the API designs proper idempotency/protocols. |
| "PUT/DELETE always return the exact same status every time." | Idempotency concerns intended effect, not mandating identical response codes. |
| "Adding `async` automatically uses multiple CPU cores." | Async aids concurrency/I/O; CPU parallelism is a separate concern. |
| "Every event broker delivers strictly once." | Check delivery semantics, ACKs, duplicates, replays, and retention. |
| "`202 Accepted` means the work is done." | The request may only have been accepted for later processing. |
| "Using a message queue makes multi-DB transactions atomic." | Queues do not automatically create distributed transactions. |
| "Disabling TLS checks fixes certificate errors." | It removes endpoint authentication and reduces security. |
| "mTLS replaces all business permission checks." | Service identity does not grant all authorization. |
| "Internal networks can skip input validation." | Internal requests can still be malformed, spoofed, or unauthorized. |
| "One IP is one service instance." | Load balancers, proxies, NAT, DNS, and multi-endpoints break this assumption. |
| "When DNS changes IP, open connections switch IP automatically." | Established connections keep current endpoints; new DNS affects subsequent connections. |
| "Health endpoint 200 proves all business logic works." | Health checks only verify what they actually test. |
| "Adding instances always scales throughput linearly." | DBs, queues, locks, bandwidth, and shared dependencies can saturate. |
| "Scale-out fixes state stored only in one instance's RAM." | Requires state ownership/shared storage/session strategies. |
| "Two services sharing one DB are completely independent." | They remain coupled through schema and state-mutation privileges. |
| "Calling two DBs sequentially is one transaction." | Atomicity across two systems requires dedicated protocols/workflows. |
| "Saga compensation reverses everything as if it never happened." | External side effects may not be perfectly reversible. |
| "Outbox never emits duplicate events." | Publisher crashes can cause resends; consumers need dedup. |
| "Having a cache means data is always fresh." | TTL/event invalidation have limits; check freshness requirements. |
| "Summing trace spans equals request latency." | Spans can overlap; summing durations double-counts. |
| "HTTP 200 means business invariants are protected." | Must verify data/transactions, not just protocol status. |
| "Every service must be split into microservices." | Many well-modularized monoliths are a better fit. |

## 32. Solved Practice Exercises

The exercises below use **hypothetical** services. Do not send traffic onto the Internet or run real commands against systems you are not authorized to test.

### Exercise 1 — Who Is Client, Who Is Server?

The browser calls Loan API. Loan API calls Member API. Identify Loan API's role on each edge.

**Answer:** on Browser → Loan, Loan is **server**; on Loan → Member, Loan is **client**. Roles are determined per specific relationship.

### Exercise 2 — One Service with Three Instances

`catalog-service` runs in three processes across two machines. Are those three different logical services?

**Answer:** not necessarily. They can be **one logical service** with three instances serving the same contract; instance count and service boundaries are distinct concepts.

### Exercise 3 — Client Calling via Domain Name

A client calls `https://catalog.example.com/books/BK-127`. Classify `catalog.example.com`, `443`, and `/books/BK-127`.

**Answer:** hostname, default HTTPS port in standard connection models, and application path. The hostname resolves to an IP and uses routes/transport to connect.

### Exercise 4 — Remote Server's MAC?

Loan API in network A needs to call Member API in network B via a router. Does it need the physical network card MAC of Member server?

**Answer:** normally no. It needs the IP/transport endpoint and the link-layer address of the **next hop on the current link**; routers construct appropriate link headers at each hop.

### Exercise 5 — TCP Packet or HTTP Request?

A 1 MB HTTP request body is sent. Must it travel in strictly one TCP packet?

**Answer:** no. TCP carries a byte stream; the request can be split into multiple segments/packets, and one connection can also be reused across multiple requests.

### Exercise 6 — HTTP GET and Status 404

`GET /books/unknown` returns HTTP 404 from the application. Can we conclude DNS or the TCP connection failed?

**Answer:** no. HTTP 404 is an application-layer reply; the network request–response path may have succeeded, yet the resource does not exist or is withheld.

### Exercise 7 — POST and 201

`POST /loans` returns `201 Created`. What still needs verification from a business standpoint?

**Solution approach:** response schema, record persisted per durability contract, non-negative stock, non-duplicate request key, and caller permission to create the loan. HTTP status does not replace invariant checks.

### Exercise 8 — 202 Accepted

An email-sending job returns `202 Accepted` with `job_id`. Can we assume the email was sent successfully?

**Answer:** no. 202 can mean the job was merely accepted. You need a status endpoint/event and a way to distinguish `PENDING`, `DONE`, and `FAILED` per contract.

### Exercise 9 — REST and JSON

An HTTP endpoint accepts JSON and performs every function via `POST /execute`. Does that alone prove it adheres to REST constraints?

**Answer:** no. REST has specific architectural constraints; JSON over HTTP does not automatically prove RESTful design.

### Exercise 10 — Does RPC Eliminate Network Errors?

Loan service calls `StockService.Reserve(book_id)` like a function call. When the connection times out, can we say the method definitely did not run?

**Answer:** no. RPC is a remote-call abstraction; the server may have processed it while the response was lost.

### Exercise 11 — Two Sequential Remote Calls

Member call takes 100 ms, Catalog call takes 220 ms, other steps take 80 ms, non-overlapping. Estimated latency?

**Answer:** \(100+220+80=400\) ms in a simple model excluding overhead.

### Exercise 12 — Two Overlapping Calls

Same numbers as Exercise 11, with Member and Catalog independent and started simultaneously. Without contention, approximate latency?

**Answer:** \(\max(100,220)+80=300\) ms. Verify the two calls are **truly independent** and actually orchestrated concurrently.

### Exercise 13 — Two Sequential `await`s

```python
async def fetch_all():
    a = await get_member()
    b = await get_catalog()
    return a, b
```

Does this automatically start both calls concurrently?

**Answer:** no. `get_catalog` begins after `get_member` completes. `async def` does not automatically create concurrency across sequential `await` lines.

### Exercise 14 — 1,000 Remote Calls

A handler loops over 1,000 ISBNs and calls Catalog API separately for each book. What performance issues can appear?

**Solution approach:** many network round-trips, serialization/connection overhead, fan-out, and increased downstream load. Consider a batch endpoint or alternative data-fetch model, with suitable payload limits and freshness.

### Exercise 15 — Timeout with Unknown Outcome

The caller sends `CreateLoan`, the server commits successfully, yet the response is lost. The caller sees a timeout. Should it immediately create a new loan with a different request key?

**Answer:** no, if the intent is the same business action. Reuse the same idempotency key/query status to avoid duplicate loans.

### Exercise 16 — Partial Failure

Member service is running, Catalog service is unreachable over the network, and Loan API still receives requests. What type of failure is this?

**Answer:** **partial failure/network partition** depending on context. Part of the system operating does not prove all dependencies are available.

### Exercise 17 — Retrying GET

A read-only-designed resource GET temporarily fails with 503. Can retry be considered?

**Answer:** yes, if the contract allows, deadline remains, rate-limit policy permits, and the backend can recover. Use backoff/jitter; do not retry infinitely.

### Exercise 18 — Retrying a Loan-Creation POST

A loan-creation POST lacking idempotency receives a timeout. Why is blind retry dangerous?

**Answer:** the server may have created the loan before the response was lost. Resending can create a second loan, violating business invariants.

### Exercise 19 — Exponential Backoff

With \(d_0=100\) ms, no cap before 800 ms, and no jitter, what are the delays for \(k=0,1,2,3\)?

**Answer:** 100 ms, 200 ms, 400 ms, 800 ms. In practice add jitter/cap and an overall retry budget.

### Exercise 20 — Retry Amplification

Three independent layers, each allowing up to three attempts for a downstream operation. Maximum attempts at the lowest layer in a simple multiplicative model?

**Answer:** \(3\times3\times3=27\). Avoid uncoordinated multi-layer retries.

### Exercise 21 — Same Idempotency Key, Different Payload

`REQ-202` already created a loan for `BK-127`. The client resends `REQ-202` with payload changed to `BK-999`. What should the server do?

**Solution approach:** define and enforce a policy for **reusing a key with a different payload**, such as returning conflict/error; do not silently create a new loan or return the old book's result as if it were the same request.

### Exercise 22 — Request Key in RAM

Loan API runs two instances. Each has its own dedup dict. Two requests with `REQ-202` hit two different instances. Do separate dicts prevent system-wide duplicates?

**Answer:** no. Shared idempotency state/constraints at the authoritative source or another suitably concurrent mechanism are required.

### Exercise 23 — Circuit Breaker

Catalog service repeatedly times out while callers send thousands more requests to it. How can a circuit breaker help?

**Answer:** temporarily pause some new calls once error thresholds are reached to reduce load and protect caller/downstream; includes a recovery-probing phase. It does not fix Catalog service itself.

### Exercise 24 — Bulkhead

Slow Member service fills a shared thread pool, blocking an independent catalog-reading API too. What measure fits?

**Solution approach:** isolate resources/limits by dependency or work group (bulkhead), combined with timeouts, queue caps, and load shedding.

### Exercise 25 — Inventory Cache

The cache says one copy remains; the authoritative DB says out of stock. Which source should Loan API trust for the transaction decision?

**Answer:** the authoritative source and appropriate transaction/conditional update. A stale cache can serve display if permitted, yet never protects inventory invariants.

### Exercise 26 — State in One Instance

The load balancer sends a loan-creation request to instance A and a read request to B. A only holds loans in an in-RAM dict; B returns 404. What is wrong with the state model?

**Answer:** state needing to be shared/persisted across instances sits only in A's memory. An authoritative DB or appropriate state/session mechanism is required; sticky sessions do not protect when A dies.

### Exercise 27 — mTLS and Authorization

Loan service has a valid mTLS certificate yet sends `DELETE /members/MB-009`. Must Member service allow it just because mTLS succeeded?

**Answer:** no. mTLS handles service authentication/channel protection; permission to delete a member must be checked separately per policy.

### Exercise 28 — HTTP Header Spoofing

A service trusts an `X-User-Id: admin` header sent by callers and treats the caller as admin. What is the risk?

**Answer:** if the header is not protected by a trust boundary/gateway with identity verification, clients can spoof it. Proper tokens/identity and authentication–authorization policies are needed.

### Exercise 29 — Backward Compatibility

Catalog API v1 returns `{"book_id":"BK-127"}`; v2 changes solely to `{"id":"BK-127"}`. V1 clients always read `book_id`. What can this change cause?

**Answer:** breaking compatibility without migration, legacy-field support, or coordinated client updates. Service versions can deploy at staggered times.

### Exercise 30 — Does Adding a Field Break Clients?

Catalog API adds a `category` field in JSON. Are all old clients guaranteed to tolerate it?

**Answer:** cannot be guaranteed from the change name alone. Clients ignoring unknown fields may keep working; strict decoders or schema validators may reject it. Must run specific contract tests.

### Exercise 31 — Two DBs Without a Shared Transaction

Stock service reserves successfully, yet Loan DB fails to write the loan. Does calling both via HTTP ensure both roll back together?

**Answer:** no. Needs a workflow/compensation like releasing the reservation, retry/idempotency, or a distributed transaction if supported by participants and design.

### Exercise 32 — Compensation Does Not Undo Perfectly

A service sends a "borrow succeeded" email, then the saga fails and releases the book. Can we "unsend" an email the user already read?

**Answer:** no. A correction notice may need to be sent; compensations must be designed around **actual real-world effects**, not assuming all side effects are reversible.

### Exercise 33 — Outbox

Loan DB commits a loan, then the process crashes before sending to the broker. Under what conditions does outbox help?

**Answer:** if the event-emission intent was recorded **in the same transaction** as the loan and a publisher can re-read/retry, the unemitted event is not forgotten on process crash. Consumers must handle duplicates and the publisher must operate properly.

### Exercise 34 — Can Outbox Emit Duplicates?

A publisher sends `EV-101` successfully, then crashes before marking it sent. What might a new worker do?

**Answer:** it may resend `EV-101`. Consumers need dedup/idempotency based on event ID and side-effect boundaries, rather than expecting outbox never to duplicate.

### Exercise 35 — At-Least-Once Delivery

A broker retries a message until the consumer ACKs. The consumer updates the DB successfully yet dies before ACKing. Risk?

**Answer:** the message is redelivered, risking duplicate updates. Consumer idempotency/transactional dedup per policy is needed.

### Exercise 36 — Out-of-Order Events

A consumer receives `LoanReturned` before `LoanCreated` due to different transport paths. Should every event automatically be applied in arrival order?

**Answer:** no, if business logic requires order. Consider broker ordering guarantees, entity versions/sequences, buffering, or reconciliation protocols. Do not assume all topics/partitions have total order.

### Exercise 37 — DNS Changing Instances

A cluster changes the IP of `catalog-service`. A client holds an old TCP connection. Does expiring DNS TTL automatically force open connections onto the new IP?

**Answer:** no. An established connection keeps its current endpoint until closed/broken/re-established; the client needs appropriate reconnect policies and discovery updates.

### Exercise 38 — Readiness Differs from Liveness

A service process is running yet migrating schema and cannot yet accept traffic. Which probe should express unready status?

**Answer:** **readiness** per health-check design. The process may still be **live**. Probes must be defined so they do not overload or create circular dependencies.

### Exercise 39 — Connection Pool

A client has a pool capped at 20 connections with 200 waiting requests. Are there necessarily 200 TCP connections open simultaneously?

**Answer:** no. Logical request count differs from TCP connection count; there is pool waiting/queueing and HTTP/2 multiplexing depending on protocol.

### Exercise 40 — Scale-Out and DB Bottlenecks

Loan service scales from 5 to 50 instances, all waiting on one hot DB lock. Is throughput guaranteed to grow 10x?

**Answer:** no. Contended shared resources can throttle throughput and raise latency/queues. Measure and fix the real bottleneck.

### Exercise 41 — Availability Under a Shared Dependency

Three Loan instances run on three hosts yet share one primary DB without failover. The primary DB fails. Does the system automatically stay highly available?

**Answer:** no. The DB is a shared dependency; multiple frontend instances do not eliminate this failure point.

### Exercise 42 — Trace Span Overlap

Span A takes 100 ms, span B takes 120 ms, and they run concurrently in one request. Should they be summed to say the request waited 220 ms for both calls?

**Answer:** no. Under ideal full overlap, dependency time can be close to 120 ms. Inspect span relationships and the critical path.

### Exercise 43 — Fan-Out Reliability

One request awaits results from 10 independent services; each meets its deadline with probability 0.99 under independence. Approximate probability all 10 meet the deadline?

**Answer:** \(0{,}99^{10}\approx0{,}904\), about 90.4%. This holds only under the **independence assumption**; real systems have common-cause errors and correlation.

### Exercise 44 — Deadlines and Retries

A request has only 100 ms of budget left, yet a downstream retry policy allows waiting 500 ms. What is wrong?

**Answer:** retries can keep holding resources after the work no longer has any chance to finish within the deadline. Allocate retries/timeouts inside remaining budget and know whether work can be safely canceled.

### Exercise 45 — Monotonic Clock

To measure how many milliseconds a remote call took inside one process, rely on a wall-clock timestamp adjustable by NTP or a monotonic clock?

**Answer:** usually a **monotonic clock** for duration; wall clocks log points in time yet can jump/adjust. Use APIs matching the right unit.

### Exercise 46 — 429 and Retry Storm

A server returns 429 with `Retry-After`, yet all clients ignore it and retry every millisecond. Risk?

**Answer:** increases load and prevents rate limits from recovering; clients should obey published policies with caps, jitter, and sensible overall deadlines/budgets.

### Exercise 47 — Choosing Communication Style

Assign appropriate styles to two needs:

- Checking whether a member is allowed to borrow **before** confirming the transaction.
- Sending notification email **after** the loan is confirmed, allowing delayed processing.

**Solution approach:** the first step usually needs request–response or authoritative, sufficiently fresh data/permissions; the second usually suits event-driven/outbox + idempotent consumers so the main request is not prolonged. Other designs are possible depending on business contracts.

### Exercise 48 — 503 Differs from "Definitely No DB Commit"

A gateway returns 503/504 while Loan API is slow. Can the client conclude no loan was created?

**Answer:** no. Upstream outcomes can be uncertain; clients must use idempotency keys/status lookups to prevent duplicate retries.

### Exercise 49 — Contracts Are Not Just JSON Structure

Two endpoints both accept `{"book_id":"BK-127"}`, yet one "reads info" and the other "borrows book and deducts stock." Can they be called equivalent because the bodies match?

**Answer:** no. A contract covers **semantics, side effects, auth, errors, retry/idempotency, and durability**, not only field names.

### Exercise 50 — Classifying Four Goals

Match each solution to its primary goal:

1. Adding instances behind a load balancer.
2. Using an idempotency key for create-loan.
3. Using TLS/mTLS between services.
4. Writing an outbox record in the same transaction as the loan.

**Answer:** (1) load distribution/scalability and potentially higher availability when dependencies are suitably designed; (2) preventing duplicated business effects across retries; (3) channel protection/endpoint authentication and service identity per configuration, not granting permissions automatically; (4) tying data commit to **event-publish intent** so emitting can retry after crash, while consumers still need idempotency.

## 33. Checklist When Designing or Debugging Service Communication

| Question | What to determine |
| --- | --- |
| Who is client/server on this edge? | Defined by request direction, not machine name. |
| Does the contract match business boundaries? | Clear service ownership, operations, and invariants. |
| How is the endpoint found? | DNS, internal discovery, proxy, or registry. |
| Which IP and port are used? | TCP/UDP/QUIC transport, routes/firewalls, and live connections. |
| Does TLS verify hostname/service properly? | Do not disable certificate verification as a "quick fix." |
| What is the caller allowed to do? | Authentication and authorization separated. |
| Are request/response schemas clear? | Types, limits, required/optional fields. |
| Are API versions compatible? | Rolling deploys and schema evolution. |
| Does the operation have side effects? | Creates, deletes, writes data, or sends messages? |
| Is the operation idempotent? | Retry rules, request keys, duplicate handling. |
| Which type of timeout is it? | Connect/read/overall, deadlines, and remaining budget. |
| Does canceling the request cancel side effects? | Do not equate cancellation with rollback. |
| Which layer owns retries? | Avoid multiplying load across multiple retry layers. |
| Are there backoff, jitter, and caps? | Prevent retry storms and out-of-budget work. |
| Are circuit breakers or bulkheads appropriate? | Isolate failing dependencies; avoid pool exhaustion. |
| Are there queue/in-flight limits? | Backpressure and admission control within capacity. |
| Are there many downstream calls? | Fan-out, batching, N+1, critical path, tail latency. |
| Is stale caching present? | Use caches only for decisions permitting staleness. |
| Does data have a clear source of truth? | Do not let multiple services edit across boundaries. |
| Do transactions span multiple sources? | Define saga/2PC/outbox or recovery workflows. |
| Can events duplicate/arrive late? | Dedup, ordering, versions, reconciliation. |
| What does broker ACK mean? | At what level is the message accepted, how durable? |
| Is consumer idempotency implemented? | Do not assume physical exactly-once event delivery. |
| Are load balancing/health checks sound? | Readiness, liveness, and critical dependency readiness. |
| Are client pools bounded? | Connection reuse, idle timeouts, DNS refresh. |
| Are traces carried across services? | Trace/span IDs, propagation, data protection. |
| Are p95/p99 and error-rate metrics tracked? | Measure latency, throughput, and queue saturation. |
| Is lost-response-after-commit tested? | Verify retries do not duplicate side effects. |
| Are concurrent writes tested? | Protect business invariants at the state source. |
| Would a modular monolith be simpler? | Introduce network boundaries only for clear benefit. |

## 34. Summary

**Client–server** is a role-assignment model in communication: the client requests, the server provides a capability via a **contract**. One service can be a server to callers while acting as a client to dependencies. When a system comprises many services, these interactions form a **networked dependency graph**.

Key conclusions:

1. **Service names, IP addresses, transport ports, and application endpoints differ.** DNS/service discovery locates where to connect; sockets/transport transmit data; HTTP/RPC/messaging protocols define exchange semantics.
2. **A remote call is not a local function call.** It brings serialization, network latency, timeouts, partial failures, and version skew. Function-like syntax does not remove uncertainty.
3. **Request–response and event-driven solve different needs.** Lookups/approvals before deciding typically require fresh responses; post-processing notifications can use message brokers asynchronously.
4. **A timeout does not prove the server executed no side effects.** If a response is lost after commit, clients need idempotency keys, status querying, and clear retry contracts.
5. **Retries are not free.** Backoff, jitter, retry budgets, deadlines, circuit breakers, bulkheads, and backpressure must coordinate to avoid load amplification and prolonged outages.
6. **Security has multiple layers.** TLS/mTLS secures channels and authenticates endpoints per configuration; user/service authentication and resource authorization remain separate responsibilities.
7. **Data needs clear ownership and transaction boundaries.** Calling services sequentially does not create cross-DB atomicity. Multiple data sources may need sagas, compensations, or suitable transaction protocols.
8. **Outbox records event-publish intent in the same transaction**, yet does not stop publishers from resending; consumers need dedup/idempotency and ordering awareness.
9. **Scale-out does not automatically scale throughput linearly or system-wide availability.** Shared DBs, caches, registries, and dependencies remain potential bottlenecks/failure points.
10. **Debugging requires cross-service observability.** Logs, metrics, and distributed traces distinguish DNS, connect, TLS, timeout, proxy, DB, and business-logic errors. HTTP 200/500 alone cannot prove the whole system is right.

A design thought flow:

```text
Business intent
    |
    v
Who owns the data and invariants?
    |
    v
Client/server contract (inputs, outputs, permissions, side effects)
    |
    v
Choose request-response / RPC / event / workflow
    |
    v
Endpoint, TLS, deadlines, retries, and load limits
    |
    v
Transactions, idempotency, failure states
    |
    v
Testing, tracing, metrics, versioning, and operations
```

Before every remote call, ask: **"Which service am I asking to do what? If the service is slow, unreachable, or the response vanishes after processing, how do I know and recover state? If the request arrives twice or two callers execute concurrently, which invariants must still hold? And how do I prove correctness through observability and testing?"**

Answering these turns inter-service communication into **a contract over data, time, failures, and responsibility**, rather than merely placing functions on different machines.
