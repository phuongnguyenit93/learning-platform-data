# When to Use REST and When to Choose Another Integration Approach

REST is a solid choice for many APIs, yet not every data exchange should be designed as REST endpoints. A screen aggregating data from multiple domains, a video stream, a low-latency internal computation, and a long-running payment workflow all have different requirements.

Within the scope of **INTEGRATION_API_REST**, this lesson helps you choose REST with sound reasoning, recognize its limits, and combine it with other integration styles. The focus is on high-level architectural decisions; examples use an order resource to connect those decisions to URIs, HTTP methods, status codes, and data contracts.

## 1. Learning outcomes

After this lesson, you will be able to:

- Identify situations suited to APIs built on resources and HTTP semantics.
- Compare REST with RPC/gRPC, GraphQL, messaging, events, webhooks, SSE, WebSockets, and batch exchanges.
- Distinguish requests needing an immediate answer from work that can finish later.
- Explain why caching, idempotency, authentication, authorization, and operability affect integration choices.
- Propose an approach combining multiple integration styles within the same system.

## 2. Understand the options clearly before comparing

### 2.1. REST is an architectural style, not another name for HTTP + JSON

REST organizes interactions around **resources** and their **representations**. In a resource-oriented HTTP API, for example:

```http
GET /orders/ord-1042 HTTP/1.1
Accept: application/json
```

The client requests a representation of the order resource; the server returns the corresponding status, headers, and data. The URI identifies the resource, the method expresses the type of operation, and the status code communicates the processing outcome per HTTP semantics.

REST is also tied to constraints such as client–server separation, stateless interaction, cacheability declarations, uniform interface, and layered systems. Uniform interface includes using links and controls inside representations to guide interaction. Therefore, having endpoints, JSON, and CRUD methods alone is insufficient to claim full REST compliance.

In practice, many APIs called REST APIs apply only part of these constraints. When choosing a solution, describe the exact properties you need: stable resources, clear HTTP semantics, cacheability, linking, statelessness, or an approachable contract. A label does not substitute for those properties.

**Stateless does not mean the server cannot store data.** The server still persists orders, accounts, and business state. What must be avoided is forcing a request to rely on conversational context existing only in one instance's memory from a prior request. Each request must carry enough information to be processed, including appropriate credentials.

### 2.2. Options sit along different axes

| Decision axis | Question | Examples |
|---|---|---|
| Interaction model | How do the two sides communicate? | Request–response, asynchronous messaging, publish–subscribe, continuous streaming, batch processing |
| How operations and data are modeled | Does the client see resources, functions, or a graph? | REST, RPC, GraphQL |
| Transport and delivery mechanism | How does data reach the recipient? | HTTP, SSE, WebSocket, message broker, scheduled file transfer |
| Contract | How do both sides agree on structure and behavior? | OpenAPI, GraphQL schema, Protocol Buffers, event schema, WSDL |

These categories can be combined. GraphQL can run over HTTP; webhooks typically send HTTP requests; SSE uses HTTP to open a server-to-client event stream. Using HTTP does not automatically turn them into REST.

Similarly, **asynchronous does not mean a broker is mandatory**. An HTTP API can accept work, return a tracking resource, and let the client query the result later. A broker is just one option for backend distribution and processing.

## 3. When is REST usually a suitable choice?

### 3.1. Domains with clear resources and expressible lifecycles

REST fits well when parties work with concepts that have stable identities: customers, orders, invoices, products, documents, or report export requests.

An illustrative design:

| Need | Possible HTTP interaction | Meaning |
|---|---|---|
| View an order | `GET /orders/{orderId}` | Read current representation |
| Search orders | `GET /orders?status=PAID&limit=20` | Read a filtered and bounded resource collection |
| Create an order | `POST /orders` | Request creating a new resource in the collection |
| Replace shipping address | `PUT /orders/{orderId}/shipping-address` | Set a new representation for the address resource, if lifecycle permits |
| Request order cancellation | `POST /orders/{orderId}/cancellations` | Create a cancellation request with its own rules and status |

The last example shows REST is not limited to simple CRUD. A business action can be modeled as a request resource, provided that model reflects true business meaning. Do not invent artificial resources solely to make every URI look like a noun.

### 3.2. Clients need a result within one round trip

REST is convenient when the client sends a request and needs a fast-enough response to proceed: displaying product details, checking access rights, saving contact info, or creating an order in the database.

You must define the **completion boundary**. `201 Created` for creating an order does not mean the entire shipping, payment, and email workflow is complete. It only confirms the outcome belonging to that creation operation's contract.

If a request must wait on a long chain of services, REST can still serve as the intake interface, yet you should not hold the connection open solely to wait for every stage to finish. Representing background jobs is covered later.

### 3.3. APIs with diverse clients needing broad interoperability

An HTTP API with a clear contract is easy to consume from browsers, mobile apps, partner systems, CLI tools, and many programming languages. HTTP headers, status codes, testing tools, and infrastructure help lower integration cost.

This is especially valuable for public or partner APIs when you do not control the caller's technology stack. However, **REST does not create compatibility on its own**. An API still requires:

- Clear request and response schemas, including data types, required fields, and value meanings.
- Conventions for pagination, filtering, sorting, and error formats.
- Contract evolution rules and version support windows.
- Authentication mechanisms, authorization scopes, rate limits, and usage documentation.

OpenAPI helps describe an HTTP API contract and supports tooling, but does not prove full REST compliance or correct business handling.

### 3.4. Read-heavy data benefiting from HTTP caching

Public product catalogs, rarely changing configuration data, or static content can benefit from caching in clients, proxies, or CDNs when responses declare appropriate directives.

Example of a user-specific response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "order-1042-v7"

{"id":"ord-1042","status":"CONFIRMED"}
```

The client can send `If-None-Match` when revalidating; the server can return `304 Not Modified` if conditions match. This capability makes REST over HTTP attractive when the same representation is read repeatedly.

However:

- Not every REST response is cacheable or should be cached.
- `private` permits private caches and forbids shared caches from storing the response; it does not prohibit all storage. Data requiring no storage needs an appropriate policy such as `no-store`.
- Responses containing personal data or depending on access rights need strict cache rules. Never apply public caching policies merely for speed.
- Systems sensitive to data freshness must weigh lifetimes, revalidation, and update paths.

### 3.5. Operational ecosystems already tailored to HTTP

REST is often sensible when the team already has gateways, authentication, request tracing, contract testing, and HTTP API governance in place. With Java/Spring or equivalent technology, this is frequently an approachable implementation path for both developers and integrators.

Even so, convenient libraries are only one factor. Account for timeouts, retries, pagination, errors, resource-level permissions, and contract compatibility. A controller returning JSON does not solve those requirements.

## 4. When should you consider another integration approach?

### 4.1. RPC/gRPC: explicit operation contracts, controlled internal connections

RPC views a system via operations with inputs and outputs, such as `CalculateShippingCost` or `EvaluateFraudRisk`. gRPC is an RPC platform offering service contracts, code generation, and unary or streaming interaction styles.

Consider it when:

- Both endpoints reside in an environment you control and can leverage code-generation tooling.
- The domain naturally resembles operation calls more than managing a set of resources.
- There is heavy internal traffic, strict schemas are desired, and you want to evaluate binary representation benefits.
- Client streaming, server streaming, or bidirectional streaming per service contract is required.

Accepted costs include managing generated code, schema compatibility, proxy/gateway infrastructure, and compatible observability tools. For browsers, evaluate access paths like gRPC-Web or gateways instead of assuming it can be called like a regular HTTP API.

**Do not conclude gRPC is always faster than REST.** Payload size, call count, business processing cost, connections, compression, and network conditions all matter. If performance is the primary driver, benchmark with representative load and payloads.

REST can still express calculations via computation-request resources. The deciding factor is which yields a more natural contract and reasonable operational cost, not an absolute ban on verbs.

### 4.2. GraphQL: multiple UIs needing different data shapes

Suppose an order detail page needs customer name, order status, the first five line items, and shipping details. A mobile app needs only the order ID and status. An API with fixed representations may return excess data or force multiple client calls.

GraphQL is worth considering when multiple clients need to select different fields and relationships over a shared schema. Clients can express data needs in one query rather than stitching multiple responses themselves.

Additional elements that must be designed:

- Limits on query depth, complexity, result counts, and execution time.
- Preventing N+1 problems and controlling backend database/service calls.
- Object- and field-level authorization per business needs.
- Pagination design, schema evolution, and operation-level observability.
- An appropriate caching strategy; do not assume the same URI-based caching as simple GETs.

A single GraphQL query does not guarantee the backend executes only one call, nor does it eliminate latency. Before adopting it, check whether a composite resource or a backend-for-frontend layer solves the problem with lower cost.

### 4.3. Queues and events: long-running work, multiple consumers, independent fault isolation

When placing an order must send email, update a search index, and award loyalty points, calling all services synchronously couples the request to multiple systems. Just one slow service can delay or fail the entire processing path.

Messaging-based integration fits when work can complete later, traffic spikes need smoothing, or service lifecycles should be decoupled.

Distinguish two meanings:

| Type | Example | Expectation |
|---|---|---|
| Command | `ReserveInventory` | Asks a responsible party to perform work |
| Event | `OrderConfirmed` | Announces a fact that occurred so interested parties can react |

A command can be rejected. An event describes something that already happened; a recipient might fail while handling it, yet that failure does not undo the published fact.

When choosing asynchronous processing, also answer:

- How does the sender know the message was persisted or accepted?
- If delivered or received twice, how are business effects protected?
- Within what scope is ordering guaranteed: per order, per partition, or globally?
- How stale can displayed data become?
- How will failed messages be retried, isolated, alerted on, and replayed?
- How do event schemas evolve while still supporting older consumers?

In designs subject to duplicate delivery, consumers must process idempotently. Writing to the database and publishing events must also avoid gaps like "order saved but event never sent"; a transactional outbox is one pattern worth considering here.

A broker alone does not guarantee the entire business flow executes exactly once. Do not infer end-to-end guarantees for payments, emailing, or inventory deduction from the name of a delivery mechanism.

### 4.4. Webhook: outbound notifications when changes occur

Webhooks fit when partners need notification of events without constantly polling status. For instance, a payment gateway sends an HTTP request to an endpoint registered by the store when a transaction changes state.

Webhook design requires:

- Sender verification, such as payload signatures and suitable replay protection.
- Event identities for deduplication and correlation with business resources.
- Timeouts, retry policies, and retention windows for redelivery when the receiver errors.
- Acknowledgment rules: does an ACK mean durably received or business processing completed?
- A way to query current state or reconcile when notifications are missed.

Never assume webhooks arrive in order or exactly once unless the contract specifies and the implementation guarantees it. A webhook should notify the receiver that an update occurred; REST can provide resources for the receiver to read back the authoritative state under granted permissions.

### 4.5. SSE and WebSockets: continuous updates

A progress-monitoring screen needs frequent updates. Polling with `GET` remains a simple option if delays of a few or tens of seconds are acceptable and load is manageable. When requirements change, consider:

| Need | Option to consider | Key considerations |
|---|---|---|
| Primarily server pushing updates to client | SSE | Event stream over HTTP; must handle reconnection and connection limits |
| Both sides need continuous data exchange | WebSocket | Bidirectional connection; requires application protocol, connection management, and backpressure |
| Periodic updates are acceptable | REST polling | Easy to operate; needs sensible intervals and caching/revalidation conditions where appropriate |

SSE and WebSockets do not automatically replace resources managing orders or users. They typically supplement an update channel. When a client reconnects, the system still needs a way to sync state and identify missed events.

SSE has event ID mechanisms and suitable client reconnection support, yet the server must still store and implement replay if event recovery is needed. WebSockets also do not inherently provide durable persistence, replay, or exactly-once delivery.

### 4.6. SOAP or existing integration contracts: prioritize practical interoperability

If a partner only supports a SOAP service with WSDL and corresponding security requirements, protocol selection must start from that contract. REST's popularity inside one team does not make a partner's contract disappear.

SOAP is a messaging protocol, not a resource style directly equivalent to REST. Some ecosystems use WS-* specifications for additional needs; not every SOAP service implements all of those specs.

An adapter can isolate SOAP details at the integration boundary and provide a cleaner interface to the rest of the system. The adapter must still handle error mapping, timeouts, retries, and compatibility; it does not erase the partner's constraints.

### 4.7. Batch or file exchange: large volumes, non-real-time

Syncing millions of records nightly, transferring reconciliation reports, or importing initial datasets should not necessarily happen via one REST request per record.

A batch export/import flow can fit better when scheduled latency is acceptable and control over size, checksums, file schemas, batch IDs, and rerunnability is needed. In return, you must manage failed records, format versions, file access permissions, and result reconciliation.

REST can manage batch jobs: creating an export batch, checking status, and obtaining the result download location. Actual data can transfer via another mechanism suited to volume and infrastructure.

## 5. Decision guide table

The table below is a starting point for discussion. A single requirement alone does not determine the whole architecture.

| Prominent scenario | Option to evaluate first | What to verify |
|---|---|---|
| Partner API managing customers, orders, products | REST over HTTP | Contracts, resource permissions, versioning, and rate limits |
| Reading the same representation repeatedly | REST with HTTP caching | Data freshness, cache policies, and personal data protection |
| Multiple UIs needing starkly different data shapes | GraphQL or an aggregation layer over REST | Query complexity, backend call count, and authorization |
| Internal calls with strict schemas needing streaming | gRPC | Infrastructure support, compatibility, and actual benchmarks |
| Long-running work or continuing when one party pauses | Queues/messaging, optionally paired with REST | Durability, retries, duplicates, and job state |
| Multiple services reacting independently to a change | Publish–subscribe with events | Schemas, ordering scope, and eventual consistency |
| Partners needing change notifications | Webhooks plus query/reconciliation APIs | Signatures, retries, duplicates, and missed messages |
| Screens receiving continuous one-way updates | SSE | Resyncing, intermediate timeouts, and connection counts |
| Continuous two-way interactive exchange | WebSocket | Application protocol, load pressure, and connection management |
| Partner mandates SOAP/WSDL | SOAP via adapter if needed | Actual contract and associated security requirements |
| Scheduled synchronization of large data volumes | Batch/files or bulk transfer mechanisms | Resumability, reconciliation, and partial error handling |

## 6. Decision-making process from concrete requirements

### Step 1: Define the business outcome and deadline

Instead of asking immediately "REST or gRPC?", write a testable statement:

> When a user submits an order, the system must confirm order creation within the agreed latency budget; email is sent afterward and can retry independently.

This statement separates what must be answered immediately from what is allowed to finish later. If the business requires payment confirmation before accepting an order, the processing boundary changes; do not choose asynchronous processing just to bypass that requirement.

### Step 2: Identify callers, recipients, and environment

Ask who controls clients, which languages are used, whether browsers are involved, what proxies/gateways allow, and what contracts partners already have. A great internal choice may not suit a public API.

### Step 3: Inspect data shape and communication direction

A resource read by URI, a calculation, a graph query, and an event stream have different expressions. Also identify who initiates, whether data flows one-way or two-way, and whether one or many recipients are needed.

### Step 4: Define what happens on slowness, errors, or dropped connections

With synchronous requests, timeouts create a crucial case: **the client not knowing the outcome does not mean the server did not execute the operation**. With asynchronous messages, lacking an ACK also does not prove the message was never received.

Design must clearly specify retries, deduplication, outcome queries, and recovery. Do not wait until after picking a protocol to fill in these answers.

### Step 5: Check non-functional requirements and operational capacity

Compare based on payloads, traffic, latency, scalability, infrastructure cost, security, observability, and team experience. Benchmark with identical business work when comparing performance.

Look at the entire path. Replacing REST with gRPC will not fix a database query missing an index; replacing multiple endpoints with one GraphQL query does not guarantee fewer backend calls.

### Step 6: Record the rationale and revisit conditions

A short decision record should include:

- Core requirements and assumptions.
- Alternatives compared.
- Chosen option, benefits, and accepted costs.
- Metrics or thresholds that would trigger re-evaluation.

For example: choose REST for partner APIs due to clear resources, diverse client stacks, and existing HTTP infrastructure; send emails via a queue because later completion is allowed. Evaluate gRPC for an internal flow only when measurements show serialization/transport overhead contributes significantly to latency.

## 7. End-to-end example: an ordering system combining multiple styles

### 7.1. Separating interaction paths by responsibility

```text
Web/Mobile/Partner
        |
        | Resource-oriented HTTP API
        v
Order service ---> Order database + outbox records
        |                               |
        | Read order/status             | Relay process
        |                               v
        |                         Event broker
        |                            |       |
        |                            v       v
        |                       Send email  Update read model
        |
        +--> REST to query current state
        +--> SSE to push changes to UI, if needed

External partner <--- Verified webhook with retries
```

The diagram expresses responsibilities and data flow; it does not mandate every system have all components. Outbox coordinates saving data and recording intent to emit events within the same local transaction; the relay and consumers must still handle errors and duplicates.

REST provides a stable surface for clients. Events allow downstream tasks to react independently. SSE serves live UI updates. Webhooks serve partners. No single protocol has to carry every need.

### 7.2. Creating an order and separating outcome from downstream reactions

Request example illustrating an **API-defined idempotency contract**:

```http
POST /orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: create-order-7f29

{
  "items": [
    {"productId": "prd-15", "quantity": 2}
  ],
  "shippingAddressId": "addr-81"
}
```

```http
HTTP/1.1 201 Created
Location: /orders/ord-1042
Content-Type: application/json

{
  "id": "ord-1042",
  "status": "PENDING_PAYMENT",
  "links": {
    "self": "/orders/ord-1042"
  }
}
```

Here, `201` confirms the order was created per contract. The status shows payment is still pending. Email or search replicas are not necessarily updated yet.

`Idempotency-Key` does not work merely by being sent in a header. The API must define and implement key scope, retention window, binding between key, caller, and payload, concurrent-request handling, and replay results. Downstream side effects also need appropriate deduplication mechanisms.

In an HTTP interface, `GET` must preserve safe semantics; `PUT` and `DELETE` have idempotent semantics though repeated calls may return different status codes. `POST` is not inherently idempotent. Regardless of method, automatic retries also depend on the contract and the actual error type.

### 7.3. Using REST for background jobs

Exporting a large report may exceed a reasonable single-request duration. The API can accept the request and return a tracking resource:

```http
POST /order-exports HTTP/1.1
Content-Type: application/json

{"fromDate":"2026-11-01","toDate":"2026-11-16"}
```

```http
HTTP/1.1 202 Accepted
Location: /order-exports/exp-73
Content-Type: application/json

{
  "id": "exp-73",
  "status": "QUEUED",
  "statusUrl": "/order-exports/exp-73"
}
```

`202 Accepted` indicates the request was accepted for processing, not confirming successful completion yet. The contract must specify how to track and retrieve results; this example uses `Location` and `statusUrl` by API convention.

Afterward:

```http
GET /order-exports/exp-73 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "exp-73",
  "status": "SUCCEEDED",
  "result": {
    "downloadUrl": "/order-exports/exp-73/file"
  }
}
```

If export fails, reading the job resource can still return `200 OK` with `status: FAILED` and appropriate error details, because the read request itself succeeded. The contract must distinguish failures of the HTTP call from outcomes of the background job.

Job resources must specify read permissions, terminal states, retention time, result download expiration, and progress reporting. Backend workers can use queues, while clients do not need to know those details to use the API.

## 8. Requirements that do not disappear when changing integration styles

### 8.1. Authentication and authorization

Authentication answers "who is calling?", while authorization answers "is that person allowed to perform this action on this data?" Someone with a valid token is not necessarily allowed to read every `orderId`.

REST requires permission checks by resource and operation. GraphQL may require field- and object-level permissions. RPC requires permissions by method and input data. Events and messaging require controlling publish/subscribe rights, data scope, and connection identity. The chosen protocol does not replace security design.

### 8.2. Error and retry contracts

Clients need to know which errors are fixable by changing the request, which require re-authentication, and which can be retried under a policy. With HTTP, status codes must pair with stable error bodies; with RPC or events, equivalent conventions for the mechanism in use are needed.

Do not map every error to `200`, and do not retry every server error infinitely. Bounded retries with backoff and jitter help control load, yet operations with side effects still require idempotency protection and reconciliation when outcomes are unknown.

### 8.3. Observability and testing

Regardless of the chosen approach, the system still needs to correlate steps of the same business flow, measure latency, count errors, and detect unprocessed data.

With Java/Spring or equivalent platforms, testing should follow the contract: HTTP status, headers, schemas, pagination, access permissions, and retry behavior. If events or webhooks exist, verify duplicate handling, delayed processing, and error recovery. Do not test only that a handler returns the right data on the happy path.

## 9. Arguments that easily lead to poor decisions

| Argument | Issue | Better evaluation |
|---|---|---|
| "JSON over HTTP is REST." | Ignores resource modeling and architectural constraints | State exact API properties and interaction contracts |
| "Using REST means everything must be CRUD." | Distorts business workflows | Evaluate request resources, result resources, or suitable operation interfaces |
| "Adding a broker removes all coupling." | Ignores schema, semantic, and data coupling | Design compatibility, retries, ordering, observability, and event ownership |
| "GraphQL solves performance because there is only one request." | Does not reflect backend accesses and costs | Measure the full execution path and constrain queries |
| "gRPC is always faster." | Ignores workload and specific infrastructure | Benchmark identical payloads, business logic, and load conditions |
| "WebSockets replace every API." | Increases connection-management and application-protocol obligations | Use when true two-way streaming is needed; keep appropriate resources |
| "Stateless means not storing order state." | Confuses session state with resource state | Persist business state durably and let requests carry enough processing context |
| "If the client times out, recreating is definitely safe." | Can cause duplicate side effects | Use idempotency, outcome queries, and reconciliation |
| "REST is inherently more secure than alternatives." | Equates protocol with security controls | Evaluate authentication, authorization, encryption, and actual attack surface |

## 10. Self-assessment exercises

For each scenario, choose an initial approach and state one condition that would make you change your decision.

### Scenario A: Partner catalog API

Partners use multiple languages, mostly read products, and occasionally update authorized details. Public data may lag by a few minutes; some prices vary per partner.

**Analysis hint:** REST is a strong candidate due to clear resources and broad interoperability. Separate cache policies for public data versus partner-specific prices; design pagination, update permissions, and error contracts. Do not share-cache private data merely because it belongs to products.

### Scenario B: After an order is confirmed, five systems react

Sending emails, adding loyalty points, and updating reports can lag; order confirmation needs a fast response.

**Analysis hint:** Use REST for client-facing operations and events for downstream reactions. Clearly define when an order is confirmed, permissible lag, reliable event publication, and consumer duplicate handling. If one stage must succeed before confirmation, bring that condition inside the business boundary.

### Scenario C: Operations dashboard receives continuous machine status

The server pushes statuses; users only occasionally send a configuration command.

**Analysis hint:** SSE can handle updates and an HTTP API can handle configuration. If continuous two-way interactive streams are needed, evaluate WebSockets. In either case, provide a way to fetch full state after reconnecting.

### Scenario D: Multiple UIs need different data aggregations

A web page, mobile app, and internal dashboard use different field sets from multiple data domains.

**Analysis hint:** Compare GraphQL against composite endpoints or interface-specific backends. Base the choice on call count, reusability, permission rules, and operational cost. Counting client requests alone is not enough to choose.

### Scenario E: Internal service continuously sends intermediate results

Both sides are managed by the same organization, need strict typed contracts, and stream progressive results within one job.

**Analysis hint:** gRPC streaming is worth evaluating. Check library and infrastructure support, stream limits, cancellation, timeouts, schema compatibility, and recovery on connection drop. Compare with splitting work into resources if long-term storage and querying of results are needed.

## 11. Checklist before finalizing an approach

- [ ] Identified the resources or business operations and completion boundaries.
- [ ] Separated immediate outcomes from work allowed to process later.
- [ ] Identified client types, communication direction, and recipient count.
- [ ] Compared at least one suitable alternative where REST shows drawbacks.
- [ ] Described access permissions, data contracts, and contract evolution.
- [ ] Specified timeouts, retries, deduplication, and how to determine outcomes on lost responses.
- [ ] Accounted for caching, pagination, or bulk data where relevant.
- [ ] Accounted for operational, observability, and testing costs including failure paths.
- [ ] Documented assumptions and evidence to collect if performance drives the choice.

REST is usually a solid choice for a resource-oriented HTTP interface with a clear contract serving diverse clients. When requirements shift toward internal operations, flexible queries, long-running jobs, event distribution, continuous updates, or batch data, select and combine corresponding mechanisms based on semantics, latency, processing guarantees, and operational cost.
