# Characteristics of REST, GraphQL, WebSocket, and gRPC When Planning Security Tests

## 1. Lesson Objectives

In a modern system, the same business capability may be exposed across multiple interfaces: **REST**-style HTTP APIs, **GraphQL** endpoints, real-time **WebSocket** connections, or **gRPC** service calls. Scanning only a few URLs with a DAST tool can leave major data paths and authorization checks untested.

After this lesson, learners can:

1. Explain the nature, message formats, and communication models of REST, GraphQL, WebSocket, and gRPC without treating them as four identical URL styles.
2. Build a **testing surface inventory** from API documentation and architecture: endpoints, operations, messages, RPCs, auth mechanisms, and data flows.
3. Choose suitable test cases for each interface: authentication, object authorization, input validation, session management, resource limits, and business logic.
4. Understand which code paths **SAST** can inspect, what behavior **DAST** can observe, and the limitations of tools like **Semgrep**, **CodeQL**, and **OWASP ZAP**.
5. Plan controlled testing in lab/staging environments and integrate valuable checks into CI/CD.

Running examples use an online store order system. All URLs, RPC names, and accounts are illustrative; apply hands-on testing only against authorized systems.

## 2. Distinguishing Nature and Communication Models

**REST** is an architectural style built around resources, representations, and uniform interfaces, typically implemented over HTTP. **GraphQL** is an API query language and schema-driven runtime, typically transporting requests over HTTP. **WebSocket** is a protocol maintaining a bidirectional channel after an initial handshake. **gRPC** is an RPC framework using service definitions (typically Protocol Buffers), usually transported over HTTP/2.

They can **coexist**: a system may serve REST and GraphQL over HTTP while using WebSockets for notifications; GraphQL subscriptions may also run over WebSockets or another transport. gRPC may sit behind an API gateway. Testing must identify both the **application interface** and the **transport protocol**.

| Dimension | REST over HTTP (Common) | GraphQL | WebSocket | gRPC |
| --- | --- | --- | --- | --- |
| Inventory unit | Resources, paths, HTTP methods | Schema, operations, fields, resolvers | Connection path, message types, session state | Services, RPC methods, request/response messages |
| Exchange pattern | One request and one response per call | Query/mutation over HTTP; subscriptions possibly over WebSocket/SSE | Long-lived, bidirectional, multi-message | RPC calls over HTTP/2; includes streaming |
| Common payloads | JSON, form, multipart, XML, etc. | GraphQL documents, variables, JSON responses | Text frames, binary frames, custom payloads | Protocol Buffers; metadata and framed messages |
| Discovery docs | OpenAPI/Swagger, routes, code | GraphQL schema, introspection if enabled | Message specs, state machine, source code | `.proto` files, descriptor sets, reflection if enabled |
| Permission boundary | Endpoint, HTTP method, object, operation | Operation, resolver, field, object | Handshake, subscription, individual message/event | Service/method, request object, stream |
| Easy to miss when scanning | Hidden routes, malformed bodies, other roles | Nested fields, aliases, batching, query cost | Post-handshake messages, session state, per-channel authz | Non-crawlable RPCs, streams, trailers, and gRPC status |

~~~mermaid
flowchart LR
    C["Client / test harness"] --> H["HTTP API gateway"]
    H --> R["REST routes"]
    H --> G["GraphQL schema and resolvers"]
    C <-->|"WebSocket messages"| W["WebSocket server"]
    H --> P["Internal gRPC services"]
    R --> D[("Data and services")]
    G --> D
    W --> D
    P --> D
~~~

This diagram shows one sample architecture; it does not mean GraphQL or WebSocket always sit outside a gateway or that gRPC is always internal-only. The **actual trust boundaries** define test scope.

## 3. Starting from Assets and Business Flows

Suppose the system supports viewing orders and receiving shipping updates:

| Channel | Hypothetical Interface | Same Security Constraint |
| --- | --- | --- |
| REST | `GET /api/orders/o101` | Caller may view only orders they are authorized to access |
| GraphQL | `query order(id: "o101")` | Resolver must never return another user's order |
| WebSocket | subscribe to channel `order:o101` | Must not receive events for unauthorized orders |
| gRPC | `orders.v1.OrderService/GetOrder` | RPC must verify permissions on `id=o101` |

A **BOLA/IDOR** (Broken Object Level Authorization / Insecure Direct Object Reference) check must cover all four entry points; fixing permissions in the REST controller does not protect the GraphQL resolver or WebSocket handler. This is a textbook case for **multi-interface testing**.

Before running tools, document:

- **Assets and environment:** service names, version/commit, hostnames, ports, staging/lab environment, and authorized network scope.
- **Entry interfaces:** REST paths and methods, GraphQL endpoint and operations, WebSocket URLs and message types, gRPC services/RPCs.
- **Roles:** unauthenticated, user A, user B, admin, and service accounts if applicable.
- **Test data:** A/B orders, restorable synthetic data, order states, and permitted events.
- **Dependencies:** gateway, reverse proxy, service mesh, broker, authentication provider, rate limiter; where is authorization enforced?
- **Test limits:** allowed request types, load/rate caps, schedule, contacts, and emergency stop procedure.

Running active scans or load probes against production can cause side effects; use authorized environments and test data, especially for mutations, WebSocket messages, and state-mutating RPCs.

## 4. REST: Testing Resources, Methods, and HTTP Semantics

### 4.1. Testing-Relevant Characteristics

REST APIs typically represent resources via URLs and HTTP methods:

~~~http
GET /api/orders/o101?include=items HTTP/1.1
Host: api.example.test
Authorization: Bearer <test-token>
Accept: application/json
~~~

Items to inventory:

- **Paths and path parameters:** e.g., **o101**, potentially a resource identifier requiring access authorization.
- **HTTP methods:** GET, POST, PUT, PATCH, DELETE; methods have distinct safety and idempotency semantics.
- **Query strings:** filters, pagination, sorting, expansion options; check duplicate, empty, and invalid values.
- **Request bodies and Content-Type:** JSON, forms, multipart, binary data; check parsers, schemas, and size limits.
- **Headers/cookies:** sessions, tokens, Origin, Accept, caching, conditional requests per API contract.
- **Responses:** status codes, bodies, headers, object authorization, error details, and data leakage risks.

A URL returning **200 OK** does not prove a feature is secure. A response may return unauthorized or unfiltered data. Meanwhile, **403** on unauthorized object access may be expected, while some APIs intentionally use **404** to avoid disclosing resource existence.

### 4.2. REST Testing Matrix

| Test Category | Question to Answer | Example Test Case |
| --- | --- | --- |
| Authentication | Does the endpoint require valid credentials? | Call with expired or missing token |
| Authorization | Is the caller permitted on the specific resource? | User B tries viewing user A's order |
| Input/schema | Are types, lengths, and value bounds enforced? | `page=-1`, huge `limit`, body fields outside schema |
| Injection | Do path/query/body inputs reach dangerous sinks? | Cross-check parameterized queries with SAST alerts |
| HTTP semantics | Are methods and Content-Type handled properly? | Send wrong body media type; probe unsupported methods |
| Business logic | Are state transitions and business rules enforced? | Cancel a shipped order; alter price on unowned order |
| Operational defenses | Are rate limits, caching, headers, and logs sound? | Repeat requests within allowed caps; check response caching |

**Tooling support:** OWASP ZAP captures HTTP requests/responses, discovers pages, and checks common issues. Importing **OpenAPI** (with supporting add-ons/config) expands route and parameter discovery, though it does not guarantee the scanner builds valid business states or holds right tokens/roles. SAST with Semgrep/CodeQL traces path/query/body inputs to SQL queries, file ops, or risky calls in controllers/services.

### 4.3. Lab Request Example

~~~bash
curl -i "https://api.example.test/api/orders/o101?include=items" \
  -H "Authorization: Bearer TEST_TOKEN" \
  -H "Accept: application/json"
~~~

This command illustrates syntax. **TEST_TOKEN** is a placeholder, not a real credential. When running, substitute authorized hostnames and test accounts, and never place real secrets in logs or reports.

## 5. GraphQL: Testing Operations, Fields, Resolvers, and Query Cost

### 5.1. One Endpoint Can Host Many Execution Paths

GraphQL typically multiplexes operations over a single URL, such as **POST /graphql**. What matters for testing resides in the GraphQL document and variables:

~~~http
POST /graphql HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: Bearer <test-token>

{
  "operationName": "GetOrder",
  "query": "query GetOrder($id: ID!) { order(id: $id) { id total owner { id } } }",
  "variables": {"id": "o101"}
}
~~~

Hypothetical schema:

~~~graphql
type Query {
  order(id: ID!): Order
}

type Mutation {
  cancelOrder(id: ID!): Order
}

type Order {
  id: ID!
  total: Int!
  owner: User!
  notes: String
}

type User {
  id: ID!
  email: String
}
~~~

In REST, we count **method + route** pairs; in GraphQL, count **queries/mutations/subscriptions**, sensitive fields, and resolvers. One query can traverse multiple resolvers and pull distinct object types through a single HTTP endpoint.

**Example:** authorizing **order(id)** is necessary yet insufficient; the **Order.owner.email** resolver must also return email only when the caller's role and purpose permit it. Enforce permissions in the data or service layer, never relying on whether the frontend UI displays a field.

### 5.2. GraphQL-Specific Testing Surface

| Area | Key Risk | Required Tests / Controls |
| --- | --- | --- |
| Query by ID | BOLA/IDOR | Use users A/B and objects with distinct ownership |
| Nested fields | Data leak due to missing field controls | Verify permissions on every sensitive resolver/field |
| Mutations | Unauthorized data changes, mass assignment | Check roles, allowed fields, state transitions |
| Aliases | One request repeats the same field many times | Ensure limits and permissions apply per branch |
| Deep/complex queries | Excessive CPU, memory, or DB load | Depth and real query-cost limits, timeouts, pagination |
| Multiple operations / batching | Bypassing per-HTTP-request rate limits | Enforce quotas per operation/work unit; account for batching if enabled |
| Introspection | Exposing API schema to unauthorized parties if restricted | Decide introspection policy; never treat disabling it as authz |
| Variables & input types | Validation bugs, injection inside resolvers | Validate types/constraints; use parameterized query APIs |
| Subscriptions | Event leaks, stale sessions still receiving data | Test authentication, subscription permissions, and connection lifecycle |

Valid alias example:

~~~graphql
query CompareOrders {
  first: order(id: "o101") { id total }
  second: order(id: "o102") { id total }
}
~~~

A rate limiter counting only HTTP requests can miss a single GraphQL request doing multiple units of work. Design measures for **query complexity**, depth, node counts, list fan-out, and actual backend work. Shallow depth is not automatically cheap; one field triggering a heavy DB query can still exhaust resources.

**Introspection** can supply schemas for testing, though deployments may restrict or disable it. In that case, obtain the schema contract and operation list from the dev team; never assume no GraphQL surface exists merely because introspection is off.

### 5.3. Analyzing GraphQL Responses

A GraphQL response may return HTTP **200** while containing GraphQL-level errors:

~~~json
{
  "data": {"order": null},
  "errors": [
    {
      "message": "Access denied",
      "path": ["order"]
    }
  ]
}
~~~

Do not check HTTP status alone; inspect **data**, **errors**, failing field paths, and whether partial sensitive data was returned. HTTP status and bodies vary across GraphQL-over-HTTP implementations; not every error uses status 200.

~~~bash
curl -i "https://api.example.test/graphql" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer TEST_TOKEN" \
  --data '{"operationName":"GetOrder","query":"query GetOrder($id: ID!) { order(id:$id) { id total } }","variables":{"id":"o101"}}'
~~~

**Tooling support:** with an appropriate GraphQL add-on, ZAP can load schemas/queries and scan generated requests. Standard web scans seeing only **/graphql** do not cover every resolver/field. SAST locates resolvers, data-layer calls, role checks, and sinks fed by variables. Supplement with role- and field-level integration tests.

## 6. WebSocket: Testing Connections, State, and Individual Messages

### 6.1. The Handshake Is Only the Start

WebSockets are typically established from HTTP via an **Upgrade handshake** (in HTTP/1.1). Client and server then exchange bidirectional frames over a long-lived connection. Illustrative handshake request:

~~~http
GET /ws/orders HTTP/1.1
Host: app.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: <base64-random-key>
Sec-WebSocket-Version: 13
Origin: https://app.example.test
Cookie: session=<test-cookie>
~~~

A server accepting the HTTP/1.1 handshake typically returns **101 Switching Protocols** with matching headers. HTTP/2 may establish WebSockets via a different mechanism than this Upgrade sequence. Even when the handshake succeeds, that proves nothing about whether subsequent messages are properly authenticated and authorized.

**wss://** is WebSocket protected by TLS; **ws://** does not encrypt traffic with TLS. In browsers, the **WebSocket** API does not allow JavaScript to set arbitrary HTTP request headers like `fetch` does. Systems commonly rely on cookies/sessions or custom token/registration mechanisms suited to the client; understand how the app actually transmits identity rather than assuming arbitrary `Authorization` headers can be attached.

### 6.2. Messages and the State Machine Are the Real Test Targets

After connecting, an app may exchange JSON messages per a custom contract:

~~~json
{"type":"subscribe","channel":"order:o101"}
~~~

~~~json
{"type":"order.updated","orderId":"o101","status":"shipped"}
~~~

Testing goes beyond "can connect" to verifying **state transitions**:

~~~mermaid
stateDiagram-v2
    [*] --> Disconnected
    Disconnected --> Connected: handshake + auth
    Connected --> Subscribed: authorized subscribe
    Connected --> Connected: rejected message
    Subscribed --> Subscribed: receive in-scope events
    Subscribed --> Connected: unsubscribe
    Connected --> Disconnected: disconnect / timeout
    Subscribed --> Disconnected: session expired / connection lost
~~~

| Scenario | Desired Check |
| --- | --- |
| Unauthenticated client connects | Handshake/channel auth policy is enforced |
| Browser from untrusted origin connects with cookie | Server validates `Origin` where appropriate; prevents cross-site WebSocket hijacking |
| User B subscribes to user A's order | Server rejects or withholds unauthorized events |
| Session expires while still connected | Appropriate revocation or periodic permission re-check exists |
| Message contains unknown fields or wrong types | Parser rejects safely without unhandled errors |
| Subscribe to many channels or flood messages | Subscription counts, message rates, and resource usage are capped |
| Disconnect, reconnect, replay message | No duplicate business transactions or stale event leaks |
| Server emits event | Recipients match role, channel, and tenant scope |

**Origin** is a useful signal for protecting browser-based WebSockets, especially when browsers auto-send cookies. Origin **is not** an identity authentication mechanism, and non-browser clients can forge headers; systems still need authentication, authorization, and session protection. Avoid passing sensitive tokens in WebSocket URL query strings because URLs can leak into logs or telemetry.

For binary frames, testers need payload structure specs; never assume every WebSocket message is JSON. If an event flow depends on state triggered by a REST/GraphQL mutation, test both the event-producing action and event-delivery permissions.

**Tooling support:** ZAP can observe/inspect WebSocket traffic via its WebSocket features/add-ons when proxied; WebSocket messages usually need custom scripts or application-level protocol tests. A ZAP baseline scan succeeding on the handshake path does not mean message types and the state machine were tested. Semgrep/CodeQL can audit subscription handlers, channel lookups, and authorization checks.

## 7. gRPC: Testing Services, Methods, Metadata, and Streams

### 7.1. gRPC Is Not a Typical Set of JSON URLs

gRPC typically runs over **HTTP/2** and uses Protocol Buffers to define services and message types. Minimal `.proto` contract example:

~~~protobuf
syntax = "proto3";

package orders.v1;

service OrderService {
  rpc GetOrder (GetOrderRequest) returns (Order);
  rpc WatchOrder (WatchOrderRequest) returns (stream OrderEvent);
}

message GetOrderRequest { string id = 1; }
message WatchOrderRequest { string id = 1; }
message Order { string id = 1; int64 total_cents = 2; }
message OrderEvent { string id = 1; string status = 2; }
~~~

**GetOrder** is a unary RPC: one request and one response. **WatchOrder** is server streaming: one request can yield multiple returned messages. gRPC also supports **client streaming** and **bidirectional streaming**.

| RPC Pattern | Data Exchange | What to Test |
| --- | --- | --- |
| Unary | 1 request -> 1 response | Per-method/object permissions, message validation, errors, and deadlines |
| Server streaming | 1 request -> many responses | Per-stream authorization, token lifetime, stream cancellation, event filtering |
| Client streaming | Many request messages -> 1 response | Message count limits, size caps, ordering, and input state |
| Bidirectional streaming | Both sides send independent message streams | State machine, backpressure, per-action permissions, stream closure |

Although many RPCs run over HTTP/2, scanners that speak only HTTP/1.1 + JSON REST cannot automatically invoke gRPC methods or parse Protobuf messages. **gRPC-Web** is a browser-facing variant via a proxy/compatibility layer; when gRPC-Web is present, assess its specific setup rather than treating it identically to native gRPC.

### 7.2. Contracts and Error Statuses

Inventory gRPC from **`.proto` files**, descriptor sets, or **server reflection** when enabled in deployment. Reflection may be intentionally disabled; testers still need scoped schemas provided.

Example against a lab service with reflection enabled and plaintext localhost-only access:

~~~bash
grpcurl -plaintext localhost:50051 list
grpcurl -plaintext -d '{"id":"o101"}' \
  localhost:50051 orders.v1.OrderService/GetOrder
~~~

If reflection is disabled, supply **-proto** or **-protoset** with the matching descriptor. In real environments, use TLS and proper authentication config. The lab commands above are unsuitable for production over public networks.

gRPC uses **metadata** to carry credentials, correlation IDs, or tenant context per system design. Application-level errors are typically expressed via **gRPC status**, such as:

- **UNAUTHENTICATED**: missing or invalid credentials.
- **PERMISSION_DENIED**: identity known, yet caller lacks permission for the operation.
- **INVALID_ARGUMENT**: request fails input criteria.
- **RESOURCE_EXHAUSTED**: resource/quota limit exceeded.
- **DEADLINE_EXCEEDED**: failed to complete within requested deadline.

Do not judge RPCs solely by **HTTP status**. Over HTTP/2, gRPC status often arrives in trailers (or headers in some cases); many application-level gRPC error responses still carry HTTP **200** alongside a non-zero **grpc-status**. Tests must assert gRPC status, message, returned payloads, and stream closure timing.

### 7.3. Priority Risks in gRPC

- **Method/object authentication and authorization:** valid metadata does not ensure the caller may view another user's ID.
- **Interceptors/middleware:** verify consistent enforcement across both unary and streaming RPCs.
- **Protobuf data types:** inspect default values, optional fields, and the distinction between unset and zero values in business logic; this depends on Protobuf schema/field presence.
- **Resource limits:** message sizes, concurrent streams, rates, deadlines, cancellations, and backpressure.
- **Error handling:** appropriate status codes, avoiding stack traces or sensitive data inside status messages.
- **Internal service calls:** mTLS, service identities, per-service/method permissions, and tenant boundaries.

SAST can find flaws inside method handlers or interceptors; DAST needs a **gRPC-aware client/harness** and matching schemas. Test streaming with real messages and observe state transitions, rather than treating one successful unary call as representative of the entire service.

## 8. Building a Unified Testing Matrix Across All Four Interfaces

A solid testing catalog has two axes: **interface/entry point** and **security control**. Starter template:

| Control | REST | GraphQL | WebSocket | gRPC |
| --- | --- | --- | --- | --- |
| Authentication | Headers, cookies per request | HTTP requests and subscription connections | Handshake and active session | Metadata, interceptors on RPCs/streams |
| Resource authorization | Object ID in route/query/body | Fields/resolvers, object IDs, nested data | Channels, message types, received events | Method + ID in Protobuf, per stream |
| Input validation | URL, query, JSON/form/multipart | Arguments, variables, input types | Message schema and state ordering | Protobuf fields, business constraints |
| Load controls | Per-request/endpoint rate limits | Query complexity, aliases, batching, pagination | Message rates, connection/subscription counts | Message size, concurrent streams, deadlines |
| Errors & evidence | HTTP status, body, headers | HTTP + data/errors and path | Handshake + frames + close codes/events | `grpc-status`, trailers, response/stream |
| Coverage | Method x route x role | Operation x field x role | Message x state x role | RPC x stream type x role |

From this table, derive repeatable test cases:

1. **Positive case:** authorized subject calls the right function with valid data.
2. **Negative authentication:** missing, expired, or invalid credentials.
3. **Negative authorization:** user B targets user A's resource, checking nested fields and event channels too.
4. **Input boundaries:** missing, wrong-type, empty, out-of-bounds values, and parameter combinations.
5. **Business state:** invalid state actions, duplicate requests/messages, dropped connections/streams.
6. **Load/resource boundaries:** test limits within approved thresholds without disrupting the environment.
7. **Evidence:** store sanitized request/operation/message, expected vs. actual result, test account, service version, and conclusion.

### 8.1. Example Order-Viewing Permission Test

Suppose we have test users **user A**, **user B**, and A's order **o101**:

| Channel | Authorized Case | Unauthorized Case | Evidence to Retain |
| --- | --- | --- | --- |
| REST | A calls `GET /orders/o101` | B calls same URL | HTTP status, body, returned object |
| GraphQL | A queries `order(id:o101)` | B queries same ID plus nested fields | `data`/`errors`, which fields were masked or denied |
| WebSocket | A subscribes `order:o101` | B requests subscribe `order:o101` | Received events, rejection reply, session status |
| gRPC | A calls `GetOrder(id=o101)` | B calls same RPC | `grpc-status`, body message, sanitized metadata |

**Pass condition:** B receives no unauthorized data or events on any interface. Do not force every interface to use one HTTP code: GraphQL, WebSocket, and gRPC represent errors differently. Also verify **partial** leaks via nested fields or event streams.

### 8.2. Tests That Cannot Be Copied Verbatim Across Interfaces

- Probing **405 Method Not Allowed** makes sense for HTTP REST endpoints, yet is not equivalent to testing an unauthorized GraphQL mutation.
- Counting **HTTP requests** misses the backend cost of aliased GraphQL queries or long-lived gRPC/WebSocket streams.
- Testing **CSRF** on cookie-based REST/GraphQL requires browser context and anti-CSRF policies; cookie-based WebSockets need Origin and session checks, whereas internal RPCs have a different surface.
- Scanning for missing **Content-Type** affects REST/GraphQL over HTTP; gRPC requires Protobuf formatting, metadata, and RPC status checks.
- Returning **101** on WebSocket or **200** on a gRPC HTTP stream does not prove subsequent operations succeeded or were authorized.

## 9. How Should SAST and DAST Work Be Divided?

### 9.1. SAST: Inspecting Source Code, Resolvers, and Handlers

In **Semgrep**, framework-specific rules catch dangerous patterns (SQL string concatenation, path traversal, unsafe APIs) in REST controllers, GraphQL resolvers, WebSocket handlers, or gRPC methods. **CodeQL** provides source-to-sink data-flow analysis for supported languages and query configurations.

Inputs vary by interface:

| Interface | Code Sources to Inspect | Sinks / Controls to Verify |
| --- | --- | --- |
| REST | Path/query/body/headers | SQL queries, file I/O, SSRF, HTML output, authorization |
| GraphQL | Resolver args, variables, context | Data loaders, DB queries, field resolvers, field-level policies |
| WebSocket | Handshake identity, parsed messages, channel IDs | Subscription registry, publish calls, business commands, event routing |
| gRPC | Request messages, metadata, stream messages | Method handlers, interceptors, DB/service calls, stream sends |

**Never assume** a SAST rule knows all authentication and authorization logic if project frameworks, annotations, or libraries fall outside analysis scope. Verify with code review and stateful tests. Tool alerts are hypotheses to triage; zero alerts does not mean zero risk.

### 9.2. DAST: Needs Protocol-Aware Tools

| Interface Type | Appropriate DAST Approach | Limitations to Document in Reports |
| --- | --- | --- |
| REST | ZAP proxy/spider, OpenAPI import if supported; HTTP client tests | Misses hidden routes, required data, business states, accounts |
| GraphQL | Schema-aware client, test operations/variables; ZAP GraphQL add-on if installed & supported | Single URL hides full schema; introspection limits |
| WebSocket | WebSocket-capable proxy/recorder, authenticated message/state scripts | Baseline HTTP scan does not cover post-handshake frames |
| gRPC | `grpcurl`, gRPC test clients, or `.proto`-driven harnesses; inspect status/streams | Standard HTTP crawlers do not understand Protobuf/RPC or streaming |

**ZAP baseline** typically focuses on crawling and passive scanning of reachable HTTP parts. It does not automatically perform full active scanning, authorization testing, or stateful protocol testing across all protocols. Run active scans or state-mutating probes only in approved environments and scope.

To prevent misinterpretation, reports must separate:

- **No flaws found on tested parts.**
- **Untestable** due to missing schema, token, connectivity, or valid state.
- **Scan failed** due to misconfiguration, infra issues, timeouts, or tool errors.
- **Alerts needing verification** vs. **confirmed vulnerabilities**.

## 10. Planning Workflow from Design to CI/CD

### Phase A — Discovery and Scoping

Build an **inventory** per channel mapped to business capabilities. Extract contracts from OpenAPI, GraphQL schemas, WebSocket message specs, or `.proto` files; reconcile with routes/handlers in code and gateway entry points. Define environments, accounts, test data, cleanup requirements, and permitted load caps.

Simple inventory template:

| ID | Interface | Entry Point | Auth | Priority Risk | Verification Approach |
| --- | --- | --- | --- | --- | --- |
| E1 | REST | `GET /api/orders/:id` | Bearer token | BOLA | HTTP integration test + ZAP |
| E2 | GraphQL | `Query.order` and `Order.owner` | Auth context | Field-level authorization | GraphQL integration test |
| E3 | WebSocket | `/ws/orders`, subscribe `order:id` | Cookie/session | Unauthorized subscription | Stateful WS test |
| E4 | gRPC | `OrderService/GetOrder`, `WatchOrder` | Service metadata | Object/stream authorization | gRPC client test |

### Phase B — Designing Test Cases and Fixtures

For each item, include at least **one positive case**, **one negative auth case**, **one unauthorized access case**, and **appropriate boundary cases**. For stateful channels, add disconnect/reconnect, session expiry, and message ordering. Prepare fixtures with distinct owners and reset mechanisms. Every test must assert **returned data or events**, not merely status codes or connection success.

### Phase C — Run SAST, Followed by Controlled Dynamic Testing

1. Run **Semgrep/CodeQL** on repositories with stack-matched rules; trace code paths and confirm conditions under which findings are real bugs.
2. Deploy commit-tagged builds to staging/lab; verify health and seed fixture data.
3. Run HTTP/API DAST with proper accounts, bodies, schemas, and policies. Add protocol-aware GraphQL, WebSocket, and gRPC client tests.
4. Correlate SAST and DAST: which runtime path exercises a code finding; does a runtime issue stem from app code, middleware, or deployment config?
5. Triage, fix root causes, add regression tests, and re-run affected checks.

~~~mermaid
flowchart TD
    I["Inventory: REST / GraphQL / WS / gRPC"] --> T["Threat model + roles/test data"]
    T --> S["SAST: Semgrep / CodeQL"]
    S --> D["Deploy staging"]
    D --> R["HTTP + GraphQL DAST"]
    D --> W["WebSocket stateful tests"]
    D --> P["gRPC method/stream tests"]
    R --> E["Consolidate evidence"]
    W --> E
    P --> E
    E --> V{"Finding confirmed?"}
    V -->|Yes| F["Fix + regression test"]
    F --> S
    V -->|No or needs more data| A["Triage / document limits"]
~~~

### Phase D — Integrating into CI/CD by Stability and Risk

| Trigger | Checks to Run | Pass Criteria |
| --- | --- | --- |
| Pull request | SAST, validation/authorization unit tests, contract/schema checks | No new issues meeting agreed blocking criteria |
| Post-staging deploy | REST/GraphQL smoke + baseline security, auth and BOLA tests | Key endpoints/operations work properly for test users |
| Once staging stabilizes | WebSocket message/state tests, gRPC unary/stream tests | No unauthorized data leaks, no critical flow failures |
| Approved schedule | Deeper DAST, resource-limit tests within safe caps | Report covers scope, coverage, and triaged findings |
| Pre-release | Aggregate risk, exceptions, fixes, and coverage | Policy-based gate with accountable sign-off |

Design-level **pipeline blueprint** (job names are conceptual labels, not runnable CI config):

~~~yaml
pipeline:
  pull_request:
    - sast_semgrep_and_codeql
    - unit_and_authorization_tests
    - api_schema_contract_checks
  staging:
    - deploy_test_build
    - seed_isolated_test_data
    - rest_graphql_security_smoke
    - websocket_stateful_security_tests
    - grpc_unary_and_stream_security_tests
    - collect_sanitized_reports
  scheduled_staging:
    - authorized_dast_scans
    - review_coverage_and_exceptions
~~~

In real implementation, map jobs to your CI platform, pin tool versions, manage tokens via secret stores, restrict runner permissions, sanitize reports, and automate fixture cleanup. Never put real accounts or tokens in sample configs or leak credentialed requests in public artifacts.

Start in **observe-and-triage** mode before enforcing blocks on **confirmed new findings or high-confidence criteria**. For repositories or APIs with legacy alert backlogs, use baselines and remediation plans rather than blocking everything overnight. A job unable to connect to gRPC or lacking WebSocket credentials is **untested**, never a pass.

## 11. Measuring Coverage and Prioritizing Work

Scan counts and alert counts do not measure test quality. Report **what was actually touched**:

| Interface | Appropriate Coverage Denominator | Signs of Insufficient Coverage |
| --- | --- | --- |
| REST | Method x route x role x key body types | Scanning only public pages or missing valid bodies |
| GraphQL | Queries/mutations/subscriptions x sensitive fields x roles | Calling only introspection or one trivial query |
| WebSocket | Message types x connection states x roles x channels | Completing handshake only without subscribing/receiving |
| gRPC | Services/methods x stream types x roles x error states | Calling one unary RPC without checking `grpc-status` |

Sample report phrasing: **REST 12/15 method-routes invoked under valid roles; GraphQL 8/11 operations permission-tested with 3 lacking fixtures; WebSocket 4/6 message types asserted; gRPC 3/5 methods invoked, 2 streaming methods pending**. Numbers illustrate measurement only; derive real figures from your inventory and run logs.

Prioritization varies by system. Consider ordering by:

1. **Exposure:** public APIs, cookie-authenticated WebSockets, or gateway-exposed gRPC carry different reachability risk than strictly segmented internal services.
2. **Data sensitivity:** identities, transactions, admin privileges, multi-tenant data, and real-time events.
3. **Flow complexity:** multi-resolver GraphQL, stateful WebSockets, and streaming gRPC typically need specialized tests.
4. **Bug and change history:** modules with recent permission edits, new fields, or gateway changes need early regression checks.
5. **Current testability:** availability of schemas, fixtures, owners, and finding verification paths.

## 12. Finding Report Template for Engineering Action

A finding should include:

| Field | Illustrative Example |
| --- | --- |
| Identifier | `SEC-ORDER-014` |
| Channel and location | GraphQL `Query.order` -> `Order.owner.email` |
| Build / environment | Specific commit SHA and staging deployment |
| Role / resource | User B, order `o101` owned by user A |
| Test conditions | Operation, variables, auth context, and sanitized session |
| Expected result | User B sees none of A's data |
| Observed result | Owner email returned in nested field |
| Severity and rationale | Exposure, impact, and reproducibility assessment |
| Recommended fix | Enforce permissions in resolver/data service |
| Closure evidence | A/B integration test + rerun output |

If evidence is insufficient to confirm a bug, mark **needs verification** and list what is missing. If classified **false positive**, supply technical evidence showing why no real issue exists in context. If accepting a real risk, record approver, rationale, and review date; never fold accepted risks into false positives.

For WebSocket and gRPC, attach **message/RPC sequences**, connection/stream closure timestamps, and protocol-layer error codes. For GraphQL, retain sanitized operations, variables, `data`/`errors`, and field paths.

## 13. Comprehensive Practice Exercise

Suppose you are assigned to test a staging system exposing:

- REST **GET /orders/:id** and **POST /orders/:id/cancel**;
- GraphQL **order(id)**, **cancelOrder(id)**, and **Order.owner.email**;
- WebSocket **/ws/orders** with message **subscribe(orderId)**;
- gRPC **OrderService/GetOrder** and **WatchOrder** (server streaming).

**Practice Requirements:**

1. Build an inventory covering method/operation/message/RPC, paths or schema references, and credential sources.
2. Prepare users A/B and two orders owned by each; define how data resets.
3. Write a permission test matrix verifying A views/cancels/subscribes only to A's orders and B only to B's; cover nested GraphQL fields and gRPC streams.
4. Pick a stack-appropriate Semgrep/CodeQL rule to locate ID handling or data flows to sensitive sinks; note limitations if the rule does not model authorization.
5. Use protocol-appropriate DAST or integration tests per channel, saving sanitized request/message/status evidence, conclusions, and uncovered gaps.
6. Propose at least one PR job and one staging job group in CI/CD; define justified failure gates, secret protection, and scan-failure handling.

**Completion criteria:** explain why **all four entry points to the same resource** need permission checks, demonstrate at least one authorized and one denied test per channel, record exact interface-specific error codes, and avoid equating "scanner finished" with "fully tested".

## 14. Self-Assessment Questions

**Question 1.** Why can a DAST scanner successfully hitting **POST /graphql** still miss most GraphQL security risks?

**Question 2.** WebSocket returns **101 Switching Protocols**. Can you conclude the user is authorized to subscribe to every channel?

**Question 3.** A gRPC method returns HTTP **200**, yet trailers contain **grpc-status: 7**. Did the RPC succeed or get denied?

**Question 4.** A BOLA bug was fixed in REST **GET /orders/:id**. Why must you still test GraphQL resolvers, WebSocket subscriptions, and gRPC handlers?

**Question 5.** When a WebSocket CI job receives no test credentials and sends no messages, should it report **pass**, **security fail**, or **scan failure / untested**?

**Suggested Answers:**

1. One URL can host many operations, resolvers, and fields; scanners need schemas, variables, permissions, and valid test cases to reach them.
2. No. The handshake only establishes the channel; authentication and authorization must still be tested per subscription, message, and event.
3. **`grpc-status` 7 = `PERMISSION_DENIED`**: the RPC failed at the gRPC layer; looking only at HTTP 200 misleads.
4. The same resource may be accessed via separate handlers or service layers, so consistent permission enforcement must be verified across every entry point.
5. **Scan failure / untested**; fix configuration or credentials before recording a passing test.

**Takeaway:** For REST, plan by **method and resource**; for GraphQL by **operation, field, and resolver**; for WebSocket by **message and connection state**; and for gRPC by **RPC method and stream type**. Combine SAST to inspect code paths with DAST/test clients to verify live behavior, always anchored in roles, scope, evidence, and CI/CD.
