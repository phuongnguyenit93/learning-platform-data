# Separating Protocol Testing, Business Testing, and Load Testing

## 1. Why Separate Three Layers of Communication Testing?

A client sends `GET /v1/products/P-42` to a server, receives `HTTP/1.1 200 OK`, and gets a JSON body. Can we declare the integration correct? **Not yet**:

- The HTTP message may be **protocol-valid**: status, headers, framing, content coding, and response termination all obey rules.
- The JSON may parse cleanly yet be **business-wrong**: product P-42 costs 120,000 VND, yet the server returns 12,000 VND.
- Data may be accurate when a single user calls, yet the system **degrades under load**: p95 latency breaches targets, the gateway times out, or connection pools exhaust.

Three core questions:

1. **Protocol / conformance testing:** do client and server exchange HTTP properly regarding URL, method, status, headers, body, framing, version, and connections?
2. **Business / functional testing:** do responses and side effects obey product, order, authorization, state, and system invariants?
3. **Load / performance testing:** when user volume, request rate, and concurrency scale under a defined workload, does the system maintain latency, throughput, error rate, resource usage, and correctness?

> **Principle:** A single test may touch all three layers, yet it must **explicitly define objectives and assertions for each layer**. `200 OK` does not prove prices are right; right prices do not prove HTTP framing is valid; and both passing on one request do not prove the system can handle 1,000 requests/second.

This lesson belongs to the **Communication Testing** chapter, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. The module scope covers understanding the complete HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections; and practicing reading messages, analyzing caching, redirects, content negotiation, and transport errors so client–server communication is semantically accurate.

### Learning Objectives

After this lesson, you will be able to:

- Classify a test case by its **primary goal**: protocol, business, or load, avoiding coverage confusion.
- Design separate test oracles: expected HTTP message, expected business state, and expected SLO/performance targets.
- Build matrices combining method/status/headers/framing/cache/redirect/negotiation with product–order business rules.
- Create isolated, restorable test data without cross-test state pollution causing false results.
- Know when to use unit, component, integration, contract, end-to-end, and load tests.
- Write Java `HttpClient`/`curl` checks with explicit assertions.
- Design read/write workloads, arrival rates, concurrency, warm-up, p95/p99, error budgets, and resource monitoring.
- Distinguish HTTP errors, business errors, network errors, timeouts, test-harness errors, and infrastructure bottlenecks.

## 2. An End-to-End Example: Looking Up Products and Creating Orders

Assume the API runs on **localhost/a dedicated sandbox** in the examples; `api.shop.example` is an illustrative domain name, not a live endpoint.

### 2.1. Product Lookup

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

Expected contract:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
ETag: "p42-v7"
Content-Length: 62

{"id":"P-42","price":120000,"currency":"VND","available":true}
```

*This is a human-readable display, not a raw byte dump:* real HTTP/1.1 uses CRLF for lines. The ASCII JSON body in the example is exactly **62 bytes**, so CL is 62; whenever content, charset, or coding changes, recompute **actual content bytes** rather than counting Markdown characters.

### 2.2. Creating an Order

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-test-001
Content-Length: 33

{"productId":"P-42","quantity":2}
```

Example final response:

```http
HTTP/1.1 201 Created
Location: /v1/orders/O-501
Content-Type: application/json
Content-Length: 65

{"id":"O-501","total":240000,"currency":"VND","status":"CREATED"}
```

Business rules for **this case study**, not rules for every store:

- Product `P-42` exists, price **120,000 VND**, status available.
- `quantity` is an integer **1–10** per order.
- Total before tax/promotions in the test environment = `price × quantity`.
- Successful order creation returns `201`, `Location` pointing to the new order, and initial status `CREATED`.
- `quantity=0` is rejected with `422 Unprocessable Content` per the contract under test.
- If the API supports `Idempotency-Key`, repeating the same key and payload creates no duplicate order per the server's published policy.

These assumptions establish a clear **test oracle**. If a real system's contract differs, derive expected values from the real contract; never force illustrative values onto production.

## 3. Three Testing Layers Looking at the Same Request

| Question | Protocol testing | Business testing | Load testing |
|---|---|---|---|
| `GET /v1/products/P-42` | GET right method/URI, 200, JSON media type, complete body framing | Returns P-42, price 120,000 VND, available | Does 100 req/s for 5 minutes keep p95 under hypothetical threshold? |
| `POST /v1/orders` | Content-Type, request length, 201, Location, parseable JSON response | Total 240,000 VND, creates **one** order, status CREATED | Steady order rate, DB/queue do not overload |
| `If-None-Match` | 304 no-body, ETag/validator semantics accurate | Client displays right cached version | Cache-hit ratio, origin offload, latency under workload |
| Upload body missing bytes | Parser catches incomplete CL/chunked | Does not create order from incomplete request | Timeout/reset rate under concurrent uploads |
| 429 rate limit | Valid status/Retry-After if implemented | Does not count rejected requests as created orders | Does 429 fit policy and get tracked separately in capacity tests? |
| Redirect 307 | Client follows Location, preserves method/body per semantics | Does not create unintended duplicate orders | Extra latency from redirects/gateways under high user volume |

**Same endpoint does not mean same pass criteria.** A load test measuring 200 p95 latency **without checking JSON** can report success even if the server returned wrong prices. A business test may pass with mocked HTTP framing, yet still needs protocol tests on the real stack.

## 4. Test Objectives and the "Oracle" for Each Layer

A **test oracle** is the source of truth telling us what the right outcome is. Not every expectation comes directly from HTTP status.

| Layer | Test inputs | Oracle | Things measured/compared |
|---|---|---|---|
| Protocol | Raw requests/HTTP client options and network conditions | HTTP semantics, API wire contract, version constraints | Header grammar, status, no-body, length, chunk end, redirects, content coding |
| Business | Test fixtures + prepared system state | Business rules, domain specs, DB/event state | Prices, totals, permissions, inventory, transitions, idempotency, side effects |
| Load | Workload mix, arrival rate, concurrency, duration, dataset, environment | Agreed SLO/SLA/test thresholds | p50/p95/p99, goodput, HTTP/network errors, 5xx, saturation |

### "Received 201" Belongs to Which Oracle?

- It is a **protocol/response-contract** assertion when resource creation specifies returning 201.
- It is not yet a **business** assertion that the order has the right total and was created only once.
- It is not yet a **load** assertion if run once without a workload, duration, or resource metrics.

### Must the Three Test Suites Be Completely Separate Codebases?

No. They can share HTTP clients, fixture factories, correlation IDs, and schema validators. What must be separated are **objectives, assertions, test ownership, execution schedules, and failure reporting**. Never mix everything into one hard-to-debug script.

## 5. Classification Matrix: Which Layer Does a Test Belong To?

| Test case | Primary layer | Secondary layer |
|---|---|---|
| `Content-Length` header conflicts with body bytes | Protocol | Security, gateway integration |
| H1 chunked missing last chunk | Protocol | Failure recovery |
| HTTP/2 stream reset before END_STREAM | Protocol | Resilience |
| `304` contains no body | Protocol | Cache/client state |
| `Content-Encoding: gzip` decompresses cleanly | Protocol/representation | Load CPU |
| Product P-42 price matches fixture | Business | Response contract |
| Ordering 2 items totals 240,000 VND | Business | JSON schema |
| User A's order cannot be read by user B | Business/security | 403/404 response semantics |
| Retrying POST with same idempotency key creates no duplicate | Business | Transport failure/retry |
| 300 concurrent users still meet p95 target | Load | 2xx/body validation |
| Cold/warm cache impact on p95 | Load | Cache semantics |
| Burst fills DB pool, 503 appears | Load/capacity | HTTP error semantics |
| Client retries 3 times on gateway timeout | Multi-layer | Protocol + business + load amplification |

**Multi-layer** is not a test-design flaw; simply assign **goal labels** and avoid mistaking a PASS in one layer for full coverage of the others.

## 6. Designing Given–When–Then Test Cases and Assertion Depth

Protocol example:

> **Given:** Response declares `Content-Length: 100`.
>
> **When:** server sends only 70 bytes then closes the connection.
>
> **Then:** HTTP client reports error/incomplete body; does not mark download complete.

Business example:

> **Given:** P-42 costs 120,000 VND, quantity 2, and user has ordering permission.
>
> **When:** client sends POST to create order.
>
> **Then:** creates exactly one order, total 240,000 VND, status CREATED, retrievable via Location.

Load example:

> **Given:** isolated sandbox, seeded dataset of 100,000 products, and workload of 100 GET req/s for 5 minutes.
>
> **When:** load generator sustains the scripted arrival rate.
>
> **Then:** p95 and error rate meet **approved hypothetical thresholds**, without breaking business consistency or causing unacceptable saturation.

**Never silently alter Given/fixtures or expected values to match actual outputs.** When business rules change, review and update test oracles as part of contract changes.

## 7. Key Boundaries: HTTP Validity, API Contract, Domain Invariant

Three concepts frequently lumped together:

- **HTTP protocol validity:** message conforms to RFC semantics, e.g. `204` has no content, H1 chunked terminates properly, header field syntax is valid.
- **API contract validity:** system's endpoint promises specific schemas, statuses, field names, media types, or error formats. RFCs do not mandate that `/v1/orders` must return `201` or include a `total` field.
- **Domain invariant:** business rules must hold, e.g. no negative quantities, accurate totals, no cross-user order access, no duplicates on supported idempotent retries.

A well-structured test suite separates these tiers clearly:

```mermaid
flowchart TD
    A["HTTP request / response"] --> B{"Protocol semantics valid?"}
    B -- "No" --> P["Protocol failure"]
    B -- "Yes" --> C{"API contract matches?"}
    C -- "No" --> Q["Contract failure"]
    C -- "Yes" --> D{"Domain invariants preserved?"}
    D -- "No" --> R["Business failure"]
    D -- "Yes" --> E["Functional transaction PASS"]
    E --> F["Still must measure behavior under workload when required"]
```

**Contract tests** often bridge the first two layers: verifying HTTP/API promises at the client–server boundary, while domain tests inspect underlying state and side effects.

## 8. Do Not Mix Environments and Test Data Across the Three Layers

Tests interfere with each other easily if sharing the same database:

| Test suite | Recommended environment | Risk if shared indiscriminately |
|---|---|---|
| Unit/domain | In-process, fixed fixtures | Unnecessary network dependencies |
| Protocol edge | Local HTTP server/controlled proxy | Sending malformed HTTP into production |
| Contract/integration | Test environment with real API/gateway, isolated seeds | Fixtures altered by other tests |
| End-to-end business | Sandbox with user roles and DB isolation | Duplicate orders, missing cleanup |
| Load/performance | **Dedicated controlled environment** near production sizing/config | Traffic disrupting other tests, noisy metrics |

**Never run load or malformed framing tests against APIs outside your testing authority**. Use localhost in lessons; for company infrastructure, obtain approved schedules and limits, test accounts, quotas, cleanup, and observability.

### Spotting a Flaky Test

If an order-creation test assumes "P-42 is always in stock" while another load test buys out P-42, the test passes and fails intermittently. That is a **fixture isolation** issue, not proof that the HTTP protocol is broken.

## 9. Protocol Criteria: Requests Right from URL, Method, and Headers

Things to check:

1. **URL/URI and percent-encoding:** paths, queries, Unicode, reserved characters, normalization, and routing.
2. **Method semantics:** GET/HEAD do not inadvertently trigger side effects; POST/PUT/PATCH/DELETE obey contract; do not assume all methods are idempotent.
3. **Request headers:** Host/authority, Accept, Content-Type, Authorization, conditional headers, field syntax, and limits.
4. **Body framing:** CL, H1 chunked, H2/H3 DATA/stream end; never construct ambiguous HTTP/1.1 lengths.
5. **Content encoding:** gzip/br if supported; encoded size differs from decoded size.
6. **No-body rules:** HEAD, 1xx, 204, 205, 304, CONNECT.
7. **Connection behavior:** persistent connection reuse, timeouts, cancellations, mid-body disconnects.
8. **Intermediary behavior:** gateways/CDNs may translate HTTP versions, reframe, buffer, or transcode.

### Representative URL Tests

| Input | HTTP/API expectation |
|---|---|
| `/v1/products/P-42` | Matches product route |
| `/v1/products/P%2F42` | Do not confuse encoded slash with delimiter across differing decode tiers; route policy must be explicit |
| `/v1/products/P-42?lang=vi` | Query may alter representation per contract |
| Malformed URL encoding | Returns appropriate error without crashing parser |
| Path traversal-style input | Safe normalization/routing; no access outside permitted scope |

**Not every variant has one universal expected HTTP status.** API/router contracts decide 400/404/redirect where appropriate; HTTP protocol tests verify there is no parser ambiguity or routing mismatch between gateway and origin.

## 10. Status Code Testing: Does the Status Express the Right Meaning?

| Status | Typical case | Required assertions |
|---|---|---|
| `200 OK` | Lookup succeeds | Valid body if contract requires; do not assume prices are right |
| `201 Created` | Order created | Location present if promised by API; order actually exists |
| `202 Accepted` | Report job created | Do not interpret as job finished |
| `204 No Content` | Success with no content | Do not try to parse JSON body |
| `301/302/303/307/308` | Redirect | Location, method rewriting/preservation per status/client |
| `304 Not Modified` | Conditional GET | No body, reuse valid cached representation |
| `400 Bad Request` | Malformed request | Safe error and no side effects |
| `401/403` | Authentication/authorization | No private data leaked; appropriate challenge for 401 |
| `404 Not Found` | Product/resource absent or concealed | Do not disclose forbidden resources |
| `409 Conflict` | State/version conflict | Do not commit state violating contract |
| `412 Precondition Failed` | Unmet If-Match | Do not update resource |
| `415 Unsupported Media Type` | Unsupported request format | Do not process wrong body type |
| `422 Unprocessable Content` | Syntactically valid data violating rules | Error schema and no order created |
| `429 Too Many Requests` | Rate limit | Handle Retry-After if present; do not record order as created |
| `500/502/503/504` | Server/gateway error | Distinguish error layer and retry policy |

### Common Mistake: Asserting "Status Under 500 Means PASS"

`422`, `403`, or `429` can be the **expected behavior** of a negative test, yet **not success** of a purchase test. Test outcomes are decided by each case's oracle, never a blanket predicate across all requests.

## 11. Testing HTTP Message Framing and Body Completeness

A message read until EOF is not necessarily complete. Framing tests should use a **controlled test HTTP server/proxy**, because high-level HTTP clients handle raw bytes internally before returning application bodies.

| Protocol case | How to trigger on test server | Expected result |
|---|---|---|
| H1 response `Content-Length: 100` yet sends only 70 bytes | Close connection missing 30 bytes | Client reports **incomplete**, never treats status 200 as full success |
| H1 chunked with valid last chunk | Split into arbitrary chunks, end `0\\r\\n\\r\\n` | Client receives accurate content after dechunking |
| H1 chunked missing last chunk | Cut before terminal chunk | **Incomplete**; never treat EOF as last chunk |
| H1 `Transfer-Encoding` alongside `Content-Length` | Emit malformed input at edge test | Reject/handle ambiguity safely |
| H1 request with neither CL nor TE | Header-only POST | Per framing, request body length is **0** |
| H1 close-delimited response | No CL/TE, close after content | Framing may complete; business completeness checked separately |
| H2 stream reset before `END_STREAM` | Stream reset | Do not mark full response |
| H3 QUIC request stream reset | Simulate stream error | Do not mark full response |
| Complete gzip bytes yet decoder fails | Corrupted encoded content | Framing may PASS, **representation FAILS** |
| Valid NDJSON yet missing footer/count | Valid HTTP end before final record | **Business incomplete**, not blamed on framing |

### Three-Test Failure Isolation Trio

1. **Missing CL bytes:** HTTP parser knows bytes are missing.
2. **JSON missing closing brace yet CL matches:** HTTP parser completes, JSON parser fails.
3. **Syntactically valid JSON yet missing order item:** HTTP and JSON both PASS, business invariant FAILS.

These are three **distinct failure classes**. Dashboards with a single "request failed" label slow debugging down; keep classes like `HTTP_INCOMPLETE`, `REPRESENTATION_INVALID`, and `BUSINESS_MISMATCH` (names are illustrative conventions).

## 12. Testing Content Negotiation and Content Coding

Servers may choose different representations per `Accept`, `Accept-Language`, or codings per `Accept-Encoding`:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Encoding: gzip, br

```

### Protocol/API Assertions

- If returning `Content-Type: application/json`, post-decoding bytes must be valid JSON per contract.
- If `Content-Encoding: gzip`, decoders must read gzip content properly rather than parsing compressed bytes as raw JSON.
- `Content-Length`, if present, describes **encoded content bytes**, not JSON `String.length()`.
- If cached representation selection depends on `Accept-Encoding`, check `Vary: Accept-Encoding` per cache semantics.
- If the requested media type has no match, the server may use `406 Not Acceptable` depending on semantics; **do not assume 406 for every differing Accept header**.
- Request `Content-Encoding: gzip` describes the **coding of the request body**, not because the client sent `Accept-Encoding: gzip`.

### Business Assertions

Reading P-42's price from identity JSON must be **semantically equivalent** to the same selected resource when gzip/br is supported. Never compare encoded byte strings against decoded text; compare domain fields after decoding/parsing.

### Load Assertions

Gzip/br can shrink egress bytes yet consume CPU/memory, shifting p95 latency. Benchmark both **identity and encoded variants** in realistic scenarios instead of assuming "compression is always faster".

## 13. Testing Conditional Requests, ETag, and Caching

Example flow:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
ETag: "p42-v7"
Cache-Control: private, max-age=60
Content-Type: application/json
Content-Length: 62

{"id":"P-42","price":120000,"currency":"VND","available":true}
```

When the client holds a stored representation and wants to revalidate:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
If-None-Match: "p42-v7"

```

The server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Cache-Control: private, max-age=60

```

**Protocol test:** `304` has no response content; validator/cache headers follow HTTP caching rules. **Business test:** the client merges 304 metadata with the **right version's** stored representation and never shows stale prices after the server updated ETag/price. **Load test:** measure cache hit/revalidation rates and reduction in origin body serving.

### Critical Test When Updating a Product

1. Seed P-42 version `v7`, price 120,000.
2. Client caches the corresponding representation.
3. In the sandbox, update P-42 to version `v8` and a new price per fixture.
4. Send `If-None-Match: "p42-v7"`.
5. Must not return `304` when the selected representation changed per validator semantics.

**Never benchmark caches using data that returns 304 100% of the time and claim business throughput increased** if real products change frequently. State cold, warm, and invalidated key ratios explicitly in the workload.

## 14. Redirects: Preserving Method and Avoiding Duplicate Side Effects

Every redirect is a separate HTTP response that can trigger a subsequent client request:

| Status | Key testing perspective |
|---|---|
| `301/302` | Some clients and contexts may switch POST to GET per permitted behavior/semantics; verify your client |
| `303 See Other` | Typically switches to GET for the result resource (for non-HEAD methods) |
| `307 Temporary Redirect` | **Preserves method and request body** when followed |
| `308 Permanent Redirect` | **Preserves method and request body** when followed |

### Protocol Case

```text
POST /v1/orders
  ← 307 Temporary Redirect; Location: /v2/orders
POST /v2/orders (same method + body, per redirect policy)
  ← 201 Created
```

Check target URL, redirect count, method preservation, authorization forwarding policy, loop detection, and request body replayability. On cross-origin redirects, never forward credentials outside policy.

### Business Case

Order creation requests must not create **two** orders because the client re-sent during redirects or retries. For POSTs whose bodies cannot be replayed, clients may need to raise an error rather than following; that is not itself an HTTP standard bug.

### Load Case

One logical request can generate **2 HTTP requests** on redirect. Distinguish `logical_transactions_per_second` from `network_http_requests_per_second`; end-to-end latency must include redirect hops if UX incurs them.

## 15. Testing Connection Reuse, Cancellation, and HTTP Versions

HTTP is more than status + JSON: transport connections can carry multiple exchanges, or multiple streams in H2/H3.

### HTTP/1.1

- Complete CL/chunked responses allow keep-alive reuse when all conditions hold.
- Connections with framing ambiguity, unread bodies, or premature EOFs **must never be reused as clean connections**.
- If the server sends a final response early before the full request body is sent/read, safely drain/discard or close the connection.

### HTTP/2 and HTTP/3

- Multiplex multiple streams over one connection.
- Stream resets/cancellations should isolate impact to the affected stream where possible.
- One DATA frame does not equal one JSON/NDJSON record.
- Flow control, stream limits, and connection errors affect latency/load; never assume HTTP/2 is faster than HTTP/1.1 in every case.

### Worthwhile Tests

| Scenario | Assertion |
|---|---|
| 100 sequential GETs on one HttpClient | No body mixing across responses, right resource every time |
| One incomplete response followed by next request | No desynchronization; broken connection evicted |
| Client cancels upload midway | No complete business object created from partial body |
| H2 concurrent streams with one reset | Other streams receive accurate payloads |
| H2/H3 gateway downgrades to H1 | Valid CL/chunked framing on each hop |
| Server idle timeout | Client classifies as timeout rather than inventing 500 without response |

**Not every framework exposes connection IDs directly**. Use network traces or connection metrics when needed; never equate API call counts with TCP connection counts.

## 16. Negative Protocol Tests Must Run Only Within Authorized Boundaries

Malformed HTTP tests belong strictly on **test servers/proxies your team is authorized to test**. Never send request-smuggling payloads at public infrastructure.

| Group | Example case | Classification expectation |
|---|---|---|
| Header grammar | Invalid token in header name, overly long line | Safely rejected per parser/limits |
| Length conflicts | Conflicting multiple CLs, CL + TE | Prevent request desynchronization |
| Incomplete framing | Chunked missing last chunk, CL short on bytes | Report incomplete, no commit |
| Request timeout | Headers/body trickle too slowly | Bounded timeout, cleanup |
| Invalid media type/coding | Header declares gzip yet body invalid | Error/unsupported/decoder failure per contract |
| URL ambiguity | Encoded slashes/path traversal | Consistent route normalization |
| Unexpected no-body content | 204/304 attempting to carry body | Proper message framing, no fake body parsed |
| Redirect loops | Continuous A→B→A | Client stops at redirect limits |
| Oversized body | Payload exceeds actual byte quota | Safe rejection/cancellation, bounded resources |

**Test oracles need not be a fixed HTTP code.** When connections drop or messages are malformed, clients may raise transport exceptions with no response status. What matters is remaining bounded, never processing bad data, and logging clearly.

## 17. Business Testing: Beyond Schema-Valid JSON

Business assertions inspect the **meaning** of data and side effects.

### For GET Product

- `id` in body matches requested P-42, not a different record.
- Price matches fixture 120,000 VND, currency VND, `available=true`.
- Users lacking permission to view private products **never** receive data even if the response schema is valid.
- ETag/selected representation changes when data version updates per contract.

### For POST Order

- `quantity=2` at price 120,000 yields `total=240000` without tax/discounts.
- Initial status equals `CREATED`; never jumps straight to `PAID` before payment.
- Only one order created per idempotent operation per contract.
- `quantity=0` or over 10 is rejected without creating an order or losing stock.
- Order ID in `Location` matches response body ID and re-read resource.

### Post-Check Side Effects

```mermaid
flowchart TD
    A["POST /v1/orders, quantity=2"] --> B["HTTP 201 + JSON"]
    B --> C["GET Location to read order back"]
    C --> D["Compare total, status, productId, owner"]
    D --> E["Inspect DB/events/outbox via API or test hooks"]
    E --> F["Assert exactly one business transaction"]
```

**If you assert only the response body, a bug that writes wrong DB data while echoing input will still PASS.** Post-checks should query an authoritative source, not just "GET through the same cache" if caching could serve stale data.

## 18. Business Test Fixtures: Pre-State, Post-State, and Isolation

Before testing, define data explicitly:

```text
Product P-42
  unit price: 120000 VND
  availability: true
  version: v7

User U-100
  role: BUYER
  permissions: create orders, read own orders

Order data
  no existing order with idempotency key order-test-001
```

After testing:

- Confirm right resource creation and invariants.
- Delete/quarantine test-created orders or roll back transactions (if supported by fixtures/test environment).
- Prevent subsequent tests from reusing consumed idempotency keys or mutated product stock.
- Ensure **unique run IDs** on writes so parallel tests do not collide.

### Independence Principle

A business test should not depend on running "test A then test B" to obtain state. Use explicit fixture setup or test data factories; if a workflow depends on earlier steps, group it into **one controlled ordered test scenario** rather than implicitly coupled independent tests.

### Never Use Production Customer Data in Load Tests

Using real data without permission risks exposure and business impact. Use synthetic/anonymized data per policy, test accounts, expiring credentials, and lifecycle cleanup.

## 19. Authorization and Negative Business Flows

These cases distinguish **authn (who you are)** from **authz (what you may do)**:

| Case | Contract expectation | Side effect |
|---|---|---|
| No token, login-required endpoint | `401` with appropriate challenge | Never read/return private order |
| Valid token yet user A tries reading B's order | `403` or `404` per privacy contract | Never leak B's data |
| BUYER user creates own order | `201` if request valid | Creates resource owner=A |
| User lacking role attempts admin operation | `403` | No permission/data change |
| Nonexistent Product ID | `404` per contract | No order pointing to invalid resource |
| Quantity=0 | `422` per case study | No order created |
| Quantity exceeds stock at commit | `409`/`422` per contract | No overselling |
| Replay same idempotency key + request | Stable outcome per contract | No duplicate |
| Same key yet different payload | `409` or contract-defined error | Never silently reuse another payload's result |

**Do not check error codes alone.** For auth/privacy, verify **no sensitive data leaks** in bodies, headers, logs, or side effects of rejected requests.

## 20. Business State Machines and Concurrency Races

An order may transition through states:

```mermaid
stateDiagram-v2
    [*] --> CREATED: create order
    CREATED --> PAID: payment succeeded
    CREATED --> CANCELLED: cancel before payment
    PAID --> FULFILLED: deliver goods
    PAID --> REFUND_PENDING: refund requested
    REFUND_PENDING --> REFUNDED: refund completed
    FULFILLED --> [*]
    CANCELLED --> [*]
    REFUNDED --> [*]
```

**This is a hypothetical lesson state machine**, not a workflow universal to all systems.

### Key Tests

1. Newly created orders start only in `CREATED`.
2. Forbid `CANCELLED → PAID` if banned by business rules.
3. Repeated payment callbacks never double-credit payment.
4. Two buyers competing for stock of 1: both cannot reserve stock without conflict handling.
5. Replayed `POST` with the same idempotency key never creates a second order.
6. Concurrent updates with `If-Match`/version may receive `412 Precondition Failed` when validators fail.

### Separate Business Races from Performance

Two concurrent requests producing **negative inventory** is a **business consistency failure**, even if p95 latency looks great. Load tests may **surface** this bug, yet correctness tests should reproduce it with small, controlled concurrency before scaling to thousands of users.

## 21. Idempotency, Retries, and Ambiguous Business Outcomes

Suppose a client creates an order:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Order API
    participant DB as Database
    C->>S: POST /v1/orders + key order-test-001
    S->>DB: Commit O-501
    DB-->>S: Commit OK
    S--xC: 201 response lost
    Note over C: Client uncertain of outcome
    C->>S: Retry with same key per contract
    S-->>C: Return recorded outcome / handle replay
    Note over C,DB: Never create O-502 just because old response was lost
```

**Protocol test:** connection reset/body error occurs; client classifies properly and never treats partial response as complete. **Business test:** retry creates no duplicate order, total unchanged, stored state accurate. **Load test:** do retry storms amplify traffic and DB contention when the backend slows down?

### Oracle for Idempotency

The server must **actually support** idempotency keys and define scope/TTL/request equivalence policies. Tests can:

1. Create an order with a run-unique key.
2. Replay the exact same key and payload.
3. Verify only **one** real order was created.
4. Compare resource ID, total, and status per contract.
5. Send the **same key with a different payload** to check conflict policy.
6. Fire two concurrent requests with the same key to catch races in the dedup store.

**Never add the header and assume idempotency** if the server has not defined it. Nor does a mock server "echoing static JSON on repeats" prove the database did not write duplicates.

## 22. Business Tests for Long-Running, Async, and Eventual-Consistency Flows

An API may return `202 Accepted` and process orders via a queue:

```text
POST /v1/orders
  ← 202 Accepted, Location: /v1/jobs/J-42

GET /v1/jobs/J-42
  ← 200, {"state":"PENDING"}

GET /v1/jobs/J-42
  ← 200, {"state":"DONE","orderId":"O-501"}
```

**Protocol test:** 202 is the final HTTP response of the submission request, not `100 Continue`; Location and JSON match API contract. **Business test:** final job yields exactly one order, accurate total, and valid status. **Load test:** queue depth, job completion latency, stale jobs, and throughput under sustained arrival.

### Never Use `Thread.sleep(500)` and Assume DONE

For eventual consistency, tests need **bounded polling with a deadline**, sensible backoff, and final-state assertions. A test failing because the queue took 700 ms instead of 500 ms is flaky if the contract allows a few seconds; without a deadline, however, tests can hang forever.

| What to measure | Protocol | Business | Load |
|---|---|---|---|
| Job submission request | Valid 202/Location | Job bound to user and payload | Time-to-accepted |
| Job polling | Valid cache/headers/status | Valid state progression | Poll requests/s |
| Final result | Schema/response complete | Order right total/quantity | End-to-end job p95/p99 |
| Timed-out/expired job | Right HTTP error | Proper cleanup/compensation | Queue saturation/recovery |

## 23. What Does Load Testing Actually Measure?

Load testing is not "blasting 10,000 requests as fast as possible". It requires a **workload model**, one or more **SLO/capacity** targets, controlled environments, and controlled data.

### Variables to Define

- **Request rate / arrival rate:** how many HTTP requests or **logical transactions** begin per second?
- **Concurrency:** how many requests/users/sessions are active at one moment?
- **Think time:** how long do real users pause between viewing a product and ordering?
- **Workload mix:** ratio of GET, POST, conditional GET, cold/warm cache, compressed/uncompressed.
- **Payload distribution:** body sizes, JSON line counts, URI/cardinality, response sizes.
- **Duration:** warm-up, steady-state, ramp-up, ramp-down, and recovery periods.
- **Success criteria:** latency percentiles, error ratio, throughput, CPU/RAM/DB/connection pools, and business correctness.
- **Environment:** application version, instance count, gateway/CDN/cache policy, DB size, network path, rate-limit config.

### Distinguishing Performance Test Types

| Type | Question | Load shape |
|---|---|---|
| Load | At expected load, are SLOs met? | Agreed steady load |
| Stress | Where does the system degrade? | Controlled ramp past expected load |
| Spike | How does it handle sudden surges/drops? | Burst arrival rate |
| Soak/endurance | After hours, are there leaks/queue buildups? | Extended steady-state |
| Capacity | Maximum sustainable level? | Multiple load tiers and limits |
| Scalability | How does adding instances affect throughput/latency? | Comparing topologies/capacities |
| Failover/resilience under load | Does it recover when losing a dependency? | Approved fault injection under load |

**Concurrent users does not equal RPS**. A user with 10-second think time generates fewer requests than a zero-wait user; one request can also trigger multiple API calls or automatic retries.

## 24. Open-Loop vs Closed-Loop Workloads: Avoid the Wrong Model

### Closed-Loop (Virtual Users)

A fixed set of virtual users runs:

```text
GET product → wait response → think time → POST order → wait response → repeat
```

When the server slows down, each user **naturally sends fewer requests**. Thus, arrival rate drops precisely when the system bottlenecks.

### Open-Loop (Arrival Rate)

The tool schedules requests independently of prior completion speed:

```text
Every second, start ~100 logical requests,
even if previous requests are still in flight.
```

When the server slows down, concurrency and queues grow; this typically reflects workloads whose arrival rate is largely independent of latency.

| Goal | Worthwhile model |
|---|---|
| Simulate users waiting for results before next action | Closed-loop |
| Test capacity under fixed arrival rate | Open-loop |
| Test user journeys with think time | User sessions/closed-loop with realistic distributions |
| Test queues under independent bursts | Open-loop/rate-based |

**No single model fits every product.** Choose based on real traffic rather than tool defaults; reports must state which model ran.

## 25. From RPS to Concurrency: Applying Little's Law Carefully

In a relatively stable steady state, for a system with arrival rate `λ` and average time a request spends in the system `W`, the approximate relation is:

\[
L = \lambda W
\]

where:

- `L`: average number of requests **currently in the system** (in-flight concurrency).
- `λ`: balanced arrival/completion rate in steady state, unit requests/s.
- `W`: average time a request spends in the system, unit seconds.

For example, measuring **100 requests/s** and **0.2 seconds average latency** in a stable system gives:

\[
L = 100 \times 0{,}2 = 20
\]

An average of **20 in-flight requests** does not mean "spawn exactly 20 virtual users". User think time, parallel requests, retries, and queueing can make VUs and in-flight requests differ substantially.

### When Should the Formula Not Be Applied Directly?

- Arrival rate is ramping rapidly or queues are unstable.
- Sampling bias/timeouts exclude slow requests from statistics.
- Retries make actual HTTP RPS differ from logical transaction rate.
- Substituting **p95** instead of **average** in the formula (contradicts the theorem).
- Ignoring rejected requests or requests still waiting to complete.

**Never use this formula to prove capacity**, only to sanity-check model/metric consistency.

## 26. Latency Percentiles, Error Rate, and Goodput

A load test must define metrics precisely enough to compare:

| Metric | Definition to lock down | Interpretation pitfall |
|---|---|---|
| p50 | 50% of sampled requests have latency ≤ this value | Looking only at median hides tail |
| p95 | 95% of sampled requests finish within threshold | Computing over successful requests while silently dropping timeouts |
| p99 | Tail latency sensitive to outliers | Comparing against average as if identical |
| Error rate | Requests classified as errors / attempts per defined counting rule | Arbitrarily dropping 429, 5xx, network errors, or parser errors |
| HTTP RPS | HTTP requests issued/completed per second | Confusing with business transactions/s |
| Goodput | **Valid business transactions** completed/s | Counting every 200 as a valid order |
| Throughput bytes/s | Content/encoded/wire bytes per measured layer | Comparing encoded vs decoded |
| Saturation | CPU, DB pool, queue depth, memory, disk, network | Looking only at p95 without spotting bottlenecks |

### Goodput Example

In 60 seconds:

- Load generator sends **6,000 GET attempts**.
- 5,700 receive valid `200` with right product ID/price.
- 100 receive `200` yet schema-invalid bodies.
- 100 time out / fail on network.
- 100 receive `503`.

By this case's definition, **goodput = 5,700 / 60 = 95 valid GETs/s**. Never report "100 req/s succeeded" simply because the tool sent 6,000 requests. The **business-correct success rate = 5,700/6,000 = 95%**; error buckets must be reported separately.

### Defining Percentiles

Specify the sample population: latencies of all completed attempts, only successful transactions, or end-to-end logical transactions including retries? **Counting only fast successful requests** hides the longest timeouts. Report **completion rates and timed-out requests** alongside p95/p99.

## 27. Setting Illustrative SLOs and Pass/Fail Criteria

An SLO is an agreed target for a service/workload. Numbers below are **teaching examples only**, not default SLOs for any system.

| Scenario | Hypothetical load | Illustrative criteria |
|---|---|---|
| Product lookup | 100 logical GET/s for 5 min | p95 ≤ 300 ms; correctness ≥ 99.5%; HTTP/network error ratio ≤ 1% |
| Conditional GET with warm cache | 100 GET/s, 70% sending validator | Cache/validator semantics right; p95 ≤ 180 ms |
| Sandbox order creation | 10 logical POST/s for 5 min | p95 ≤ 800 ms; zero duplicates; accurate totals; error ratio ≤ 0.5% |
| Lookup spike | 100 → 300 → 100 GET/s | No unrecoverable DB/connection pool exhaustion |
| Read soak | 50 GET/s for 2 hours | No unrecoverable memory leaks/queue growth |

**These thresholds must be reviewed per product, environment, and UX.** A test environment with 1/10th of production instances cannot be extrapolated linearly to match production; pre-warmed caches and 100 DB rows do not match production tables with millions of rows.

### Error Budget Calculation

With 6,000 attempts and error ratio target ≤ 1%, total errors per metric definition **must not exceed 60 attempts**. Yet the metric must explicitly decide whether contract rate-limit 429s, user cancellations, and test harness errors count against this budget or sit in separate buckets.

Never alter error buckets after seeing results to "pass SLO". Lock classification **before running**.

## 28. Designing a Workload Mix Resembling Real Behavior

Do not run only GET P-42 from one connection/cache and conclude an order API has high capacity. A realistic workload might comprise:

| Request group | Example share | Data | Characteristics |
|---|---:|---|---|
| GET product detail | 70% | 1,000 seeded product IDs | Read-heavy, hot/cold cache distribution |
| GET product search | 15% | Controlled diverse queries | DB index/search behavior |
| POST create order | 10% | Unique keys, sandbox product stock | Writes/transactions and idempotency |
| GET order status | 5% | Order IDs from fixtures/jobs | Read-after-write and eventual consistency |

**Ratios are hypothetical**; replace with real traffic. At 1,000 requests/s with 10% POST, that is **100 POST attempts/s**, potentially creating **30,000 orders in 5 minutes** if all succeed. Plan cleanup/storage/DB quotas **before running**.

### Distribution Matters More Than Total Count

- Product IDs may follow hot-key distributions (some products read far more often).
- Payload sizes may vary across 1 KB, 10 KB, 1 MB by route.
- Auth may require token refreshes, session cookies, or varying scopes.
- Write traffic involves contention; do not use 100% unique products if production frequently contends on the same inventory.
- Some GETs hit cache/CDN while others bypass; report **cache hit/miss**.

**Never rely on random POSTs with quantity=0 generating 100% HTTP 422 and call that order-creation load capacity.** Negative workloads test rate-limiting/error handling, not successful write capacity.

## 29. Warm-Up, Ramp-Up, Steady-State, Recovery

```mermaid
flowchart LR
    A["Preflight: seed data, validate correctness"] --> B["Warm-up: JIT, pools, caches"]
    B --> C["Ramp-up: gradually increase arrival rate"]
    C --> D["Steady-state: hold load and collect metrics"]
    D --> E["Ramp-down: stop new requests"]
    E --> F["Recovery: queues/CPU/DB return to baseline"]
    F --> G["Cleanup: destroy test resources and report"]
```

### Why Warm Up?

- Java JIT compilation, class loading, and connection pools make cold starts slower.
- Cold caches and warm caches behave differently.
- TLS session/connection reuse, HTTP/2 multiplexing, and DNS caching shift latency.
- Database plan caches and thread pools take time to stabilize.

Do not silently discard cold starts if UX must survive cold starts; **report cold-start and steady-state tests separately**. What is wrong is mixing both and interpreting a single p95 as representative of both.

### Monitor Recovery

A system still serving 100 RPS at test end while holding a 2-million-message queue and growing DB backlog **cannot be called sustainable**. After ramp-down, measure queue drain time, resource recovery, error counts, and stalled jobs.

## 30. Coordinated Omission, Retries, and Artificially Pretty Numbers

**Coordinated omission** occurs when a load generator **stops issuing requests while the server slows down** (especially in closed-loop), yet reports latencies only over issued/completed requests—hiding wait times an actual arrival schedule would incur.

Example:

- Target system receives 100 requests/s steadily.
- Server stalls for 5 seconds.
- All 10 closed-loop workers block waiting, so **500 new requests are never issued** during those 5 seconds.
- Load tool output may fail to reflect the true backlog/latency of a hypothetical open-loop workload.

### How to Address It

1. Pick a load model matching reality (open arrival rate or closed user sessions).
2. Measure **scheduled vs started vs completed** requests.
3. If supported by the tool, use coordinated-omission-corrected latency histograms and document the method.
4. Report timeouts, dropped/queued starts, and saturation alongside p95/p99.
5. Ensure the load generator itself is not CPU/network bottlenecked.

### Retry Amplification

If 100 logical operations/s each average 2 retries on 503, upstream can see **300 HTTP requests/s**. Load tests must measure both:

- **Logical transaction arrival rate**.
- **Actual HTTP attempt rate** after redirects/retries.
- Success/error/cost per transaction **and** per attempt.

Never auto-retry POSTs indefinitely to inflate goodput; it can duplicate DB writes or worsen congestion.

## 31. Java: Building a Localhost Fixture Server for Both Protocol and Business Tests

To test **without external service dependencies**, use `com.sun.net.httpserver.HttpServer` from JDK module `jdk.httpserver`. The example below illustrates HTTP contracts and idempotency in **sandbox 127.0.0.1:8115**; it is **not** a production implementation with real authentication, persistence, or transactions.

Endpoints:

| Endpoint | Purpose | Response |
|---|---|---|
| `GET /v1/products/P-42` | Seeded product | `200` JSON, `ETag` |
| Above GET with `If-None-Match: "p42-v7"` | Conditional cache | `304` no body |
| `POST /v1/orders` valid payload | Create order by key | `201`, `Location`, and JSON |
| Same idempotency key + payload | Replay | Same order ID, no duplicate created |
| Same key + different payload | Conflict | `409` |
| `quantity=0` | Negative business case | `422`, no order written |
| `GET /v1/orders/{id}` | Read-after-write | `200` JSON for matching ID |

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public class ShopFixtureServer {
    private static final String PRODUCT_JSON =
        "{\"id\":\"P-42\",\"price\":120000," +
        "\"currency\":\"VND\",\"available\":true}";
    private static final String VALID_ORDER =
        "{\"productId\":\"P-42\",\"quantity\":2}";
    private static final String INVALID_ORDER =
        "{\"productId\":\"P-42\",\"quantity\":0}";
    private static final Map<String, Order> ORDERS =
        new ConcurrentHashMap<>();
    private static final AtomicInteger NEXT = new AtomicInteger(501);

    private static final class Order {
        final String id;
        final String payload;
        Order(String id, String payload) {
            this.id = id;
            this.payload = payload;
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8115), 0);
        server.createContext("/v1/products/P-42",
            ShopFixtureServer::product);
        server.createContext("/v1/orders",
            ShopFixtureServer::orders);
        server.start();
        System.out.println("Fixture: http://127.0.0.1:8115");
        System.out.println("Stop with Ctrl+C");
    }

    private static void product(HttpExchange ex) throws IOException {
        try {
            if (!ex.getRequestMethod().equals("GET")) {
                ex.getResponseHeaders().set("Allow", "GET");
                respond(ex, 405, "", "text/plain");
                return;
            }
            String accept = ex.getRequestHeaders()
                .getFirst("Accept");
            if (accept != null &&
                !accept.contains("application/json") &&
                !accept.contains("*/*")) {
                respond(ex, 406, "", "text/plain");
                return;
            }
            ex.getResponseHeaders().set("ETag", "\"p42-v7\"");
            ex.getResponseHeaders().set("Cache-Control",
                "private, max-age=60");
            if ("\"p42-v7\"".equals(ex.getRequestHeaders()
                    .getFirst("If-None-Match"))) {
                ex.sendResponseHeaders(304, -1);
                return;
            }
            respond(ex, 200, PRODUCT_JSON,
                "application/json; charset=utf-8");
        } finally {
            ex.close();
        }
    }

    private static void orders(HttpExchange ex) throws IOException {
        try {
            String path = ex.getRequestURI().getPath();
            if (path.startsWith("/v1/orders/")) {
                if (!ex.getRequestMethod().equals("GET")) {
                    respond(ex, 405, "", "text/plain");
                    return;
                }
                String id = path.substring("/v1/orders/".length());
                for (Order order : ORDERS.values()) {
                    if (order.id.equals(id)) {
                        respond(ex, 200, orderJson(order),
                            "application/json; charset=utf-8");
                        return;
                    }
                }
                respond(ex, 404, "", "text/plain");
                return;
            }
            if (!path.equals("/v1/orders") ||
                    !ex.getRequestMethod().equals("POST")) {
                respond(ex, 405, "", "text/plain");
                return;
            }
            String type = ex.getRequestHeaders()
                .getFirst("Content-Type");
            if (type == null ||
                !type.toLowerCase().startsWith("application/json")) {
                respond(ex, 415, "", "text/plain");
                return;
            }
            String key = ex.getRequestHeaders()
                .getFirst("Idempotency-Key");
            if (key == null || key.isBlank() || key.length() > 120) {
                respond(ex, 400, "", "text/plain");
                return;
            }
            byte[] bytes;
            try (InputStream in = ex.getRequestBody()) {
                bytes = in.readNBytes(2049); // Bounded demo body.
            }
            if (bytes.length > 2048) {
                respond(ex, 413, "", "text/plain");
                return;
            }
            String body = new String(bytes, StandardCharsets.UTF_8);
            if (body.equals(INVALID_ORDER)) {
                respond(ex, 422, "", "text/plain");
                return;
            }
            if (!body.equals(VALID_ORDER)) {
                respond(ex, 400, "", "text/plain");
                return;
            }
            Order prior = ORDERS.get(key);
            if (prior == null) {
                Order candidate = new Order(
                    "O-" + NEXT.getAndIncrement(), body);
                Order raced = ORDERS.putIfAbsent(key, candidate);
                prior = raced == null ? candidate : raced;
            }
            if (!prior.payload.equals(body)) {
                respond(ex, 409, "", "text/plain");
                return;
            }
            ex.getResponseHeaders().set(
                "Location", "/v1/orders/" + prior.id);
            respond(ex, 201, orderJson(prior),
                "application/json; charset=utf-8");
        } finally {
            ex.close();
        }
    }

    private static String orderJson(Order order) {
        return "{\"id\":\"" + order.id + "\"," +
            "\"total\":240000,\"currency\":\"VND\"," +
            "\"status\":\"CREATED\"}";
    }

    private static void respond(HttpExchange ex, int status,
            String text, String type) throws IOException {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set("Content-Type", type);
        if (bytes.length == 0) {
            ex.sendResponseHeaders(status, -1);
        } else {
            ex.sendResponseHeaders(status, bytes.length);
            try (OutputStream out = ex.getResponseBody()) {
                out.write(bytes);
            }
        }
    }
}
```

### Limitations of the Fixture Server

- Runs strictly in JVM memory, **no DB persistence**; restarting wipes state.
- "JSON" parsing compares only **two fixed fixture strings**; production must use real JSON parsers and schema validation.
- No auth, TLS, auditing, input hardening, persistent storage, business transactions, or distributed idempotency.
- `Accept` header check is simplistic, not a general content negotiation algorithm.
- A **skipped** order ID when two requests race before `putIfAbsent` does not create a duplicate order; the fixture only illustrates key uniqueness.
- `/v1/orders/...` has no access control; **never expose this code outside localhost**.
- The HTTP server receives parsed request URIs; do not use it to test raw URL ambiguities, malformed chunking, or HTTP/2/H3 wire protocols.

**Pedagogical purpose:** test code can send real requests to a stable HTTP endpoint, yet **assertion scope and what PASS means must remain explicitly documented**.

## 32. Java 11+ HttpClient: Protocol Smoke Tests and Business Assertions

Start the fixture server from Section 31, then run the independent client test on the same machine:

```bash
javac --add-modules jdk.httpserver ShopFixtureServer.java
java --add-modules jdk.httpserver ShopFixtureServer
```

In another terminal, save the following class as `LayeredApiChecks.java`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class LayeredApiChecks {
    private static final String ROOT = "http://127.0.0.1:8115";
    private static final HttpClient CLIENT = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    private static void check(boolean ok, String description) {
        if (!ok) throw new AssertionError(description);
    }

    public static void main(String[] args) throws Exception {
        HttpRequest product = HttpRequest.newBuilder()
            .uri(URI.create(ROOT + "/v1/products/P-42"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET().build();
        HttpResponse<String> p = CLIENT.send(
            product, HttpResponse.BodyHandlers.ofString());

        // Protocol/API-contract assertions.
        check(p.statusCode() == 200, "GET must return 200");
        check(p.headers().firstValue("Content-Type")
            .orElse("").startsWith("application/json"),
            "JSON media type required");
        check(p.headers().firstValue("ETag")
            .orElse("").equals("\"p42-v7\""), "ETag");

        // Demo business assertion. Production: parse JSON by schema.
        check(p.body().contains("\"id\":\"P-42\""),
            "Wrong product id");
        check(p.body().contains("\"price\":120000"),
            "Wrong price");
        check(p.body().contains("\"currency\":\"VND\""),
            "Wrong currency");

        HttpRequest conditional = HttpRequest.newBuilder()
            .uri(product.uri())
            .timeout(Duration.ofSeconds(5))
            .header("If-None-Match", "\"p42-v7\"")
            .GET().build();
        HttpResponse<byte[]> cached = CLIENT.send(
            conditional, HttpResponse.BodyHandlers.ofByteArray());
        check(cached.statusCode() == 304, "Expected 304");
        check(cached.body().length == 0, "304 must have no body");

        String requestJson =
            "{\"productId\":\"P-42\",\"quantity\":2}";
        String key = "lesson-" + System.nanoTime();
        HttpRequest order = HttpRequest.newBuilder()
            .uri(URI.create(ROOT + "/v1/orders"))
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .header("Idempotency-Key", key)
            .POST(HttpRequest.BodyPublishers.ofString(requestJson))
            .build();
        HttpResponse<String> created = CLIENT.send(
            order, HttpResponse.BodyHandlers.ofString());
        check(created.statusCode() == 201,
            "Expected Created");
        String location = created.headers()
            .firstValue("Location")
            .orElseThrow(() -> new AssertionError(
                "Missing Location"));
        check(location.startsWith("/v1/orders/O-"),
            "Bad Location");
        check(created.body().contains("\"total\":240000"),
            "Wrong order total");
        check(created.body().contains("\"status\":\"CREATED\""),
            "Wrong initial order status");

        HttpResponse<String> replay = CLIENT.send(
            order, HttpResponse.BodyHandlers.ofString());
        check(replay.statusCode() == 201,
            "Replay outcome changed");
        check(replay.headers().firstValue("Location")
            .orElse("").equals(location),
            "Duplicate order created on replay");

        HttpRequest readBack = HttpRequest.newBuilder()
            .uri(URI.create(ROOT + location))
            .timeout(Duration.ofSeconds(5))
            .GET().build();
        HttpResponse<String> read = CLIENT.send(
            readBack, HttpResponse.BodyHandlers.ofString());
        check(read.statusCode() == 200, "Read-after-write");
        check(read.body().equals(created.body()),
            "Persisted order mismatch");

        HttpRequest badQuantity = HttpRequest.newBuilder()
            .uri(order.uri())
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .header("Idempotency-Key", "bad-" + System.nanoTime())
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"productId\":\"P-42\",\"quantity\":0}"))
            .build();
        HttpResponse<String> rejected = CLIENT.send(
            badQuantity, HttpResponse.BodyHandlers.ofString());
        check(rejected.statusCode() == 422,
            "Quantity 0 must be rejected");

        System.out.println("PROTOCOL checks: PASS");
        System.out.println("BUSINESS checks: PASS");
        System.out.println("LOAD checks: NOT RUN");
    }
}
```

Run:

```bash
javac LayeredApiChecks.java
java LayeredApiChecks
```

### Why Doesn't the Example Report "LOAD PASS"?

The program runs only a handful of sequential requests for demonstration:

- Checks status/media type/ETag/304/no-body, which are **protocol/contract** checks.
- Checks ID, total, state, idempotency, and order read-back, which are **business** checks.
- **Creates no scheduled workload, concurrency, duration, or SLO checks**: it must never be treated as a load test.

Because the fixture server uses hardcoded JSON strings without a real DB, **this is a self-contained smoke test**, not proof that the production service handles all schemas/transactions properly. In production, use a JSON parser, independent domain data oracle, auth, and a test environment with real persistence.

### About `status 304` in `HttpClient`

Java `HttpClient` returns the final `304` response with an empty body; the example itself has no full HTTP cache. Real applications must bind validators to the **right-variant stored representation**, apply updated headers, and enforce expiration per cache rules. Testing `304` does not prove caching works end-to-end.

## 33. `curl`: Separating a Protocol Assertion from a Business Assertion

With the fixture server running at `127.0.0.1:8115`:

```bash
# 1) Inspect status, Content-Type, and ETag:
curl --http1.1 -i http://127.0.0.1:8115/v1/products/P-42

# 2) Conditional GET: test status 304 and no body:
curl --http1.1 -i \
  -H 'If-None-Match: "p42-v7"' \
  http://127.0.0.1:8115/v1/products/P-42

# 3) Create order with test-issued key:
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: curl-demo-001' \
  --data-binary '{"productId":"P-42","quantity":2}' \
  http://127.0.0.1:8115/v1/orders

# 4) Resend same key + payload: verify Location stays unchanged.
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: curl-demo-001' \
  --data-binary '{"productId":"P-42","quantity":2}' \
  http://127.0.0.1:8115/v1/orders

# 5) Quantity 0: negative business test.
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: curl-invalid-001' \
  --data-binary '{"productId":"P-42","quantity":0}' \
  http://127.0.0.1:8115/v1/orders
```

**Note:** Restarting the server process resets in-memory idempotency keys. To run multiple passes in the same process with independent test data, use fresh/unique test-run keys. Never use real user keys.

### Different Assertions from the Same Output

For a successful POST:

- **Protocol/API contract:** status 201, valid `Location` path, `Content-Type: application/json`, and parseable response body.
- **Business:** `total=240000`, status CREATED, single order ID, re-reading the resource matches.
- **Load:** completely untested by calling once with curl.

### Printing Status for Scripts to Read

```bash
curl --http1.1 -sS -o /dev/null \
  -w 'http_code=%{http_code}\n' \
  http://127.0.0.1:8115/v1/products/P-42
```

On Windows PowerShell you can use `curl.exe`; `/dev/null` in the Unix shell example must be replaced with an appropriate Windows device/path. **Never equate HTTP code with curl exit status**: a 404 response need not make curl exit nonzero without error-handling flags, while connection failures may produce no HTTP status.

### Do Not Use `curl -I` to Inspect GET Bodies

`curl -I` sends HEAD. HEAD **has no response content**, even though `Content-Length` may indicate a hypothetical GET. To test bodies/JSON/full framing, send an actual GET and read the body.

## 34. Bounded Load Scenario with k6: Measuring Read Path and Business Correctness

This is an example for a popular load-testing tool, run only when **k6 is already installed in your test environment**. The lesson **does not require** downloading/installing it or running commands against unauthorized systems.

To avoid generating tens of thousands of orders in the fixture, the initial workload **reads products only** at a low arrival rate with clear bounds:

```javascript
import http from "k6/http";
import { check } from "k6";
import { Rate } from "k6/metrics";

const businessOk = new Rate("business_ok");

export const options = {
  scenarios: {
    product_reads: {
      executor: "constant-arrival-rate",
      rate: 20,                  // 20 scheduled iterations / second
      timeUnit: "1s",
      duration: "30s",
      preAllocatedVUs: 5,
      maxVUs: 25,
      gracefulStop: "5s"
    }
  },
  thresholds: {
    http_req_duration: ["p(95)<300"],
    http_req_failed: ["rate<0.01"],
    business_ok: ["rate>0.995"]
  }
};

const url = "http://127.0.0.1:8115/v1/products/P-42";

export default function () {
  const response = http.get(url, {
    headers: { Accept: "application/json" },
    timeout: "3s",
    tags: { route: "product_detail" }
  });

  let data = null;
  try {
    data = response.json();
  } catch (_) {
    // Parse errors count as business failures, never ignored.
  }
  const mediaType =
    response.headers["Content-Type"] || "";
  const valid = response.status === 200 &&
    mediaType.includes("application/json") &&
    data !== null &&
    data.id === "P-42" &&
    data.price === 120000 &&
    data.currency === "VND" &&
    data.available === true;

  check(response, {
    "HTTP status 200": r => r.status === 200,
    "product business fields correct": () => valid
  });
  businessOk.add(valid);
}
```

Run only after the **Java fixture server has started**, in an authorized local environment:

```bash
k6 run load-products.js
```

### Why Does This Script Not Yet Prove Production Load Capacity?

- Runs strictly on **localhost** on one machine, serving data from memory.
- Uses **one product** with virtually no DB, real cache/edge, auth, TLS, payload variety, or hot-key distribution.
- 30-second duration is too short to detect soak/leaks.
- 20/s arrival rate and 300 ms p95 are **illustrative values**, not production SLOs.
- k6 needs enough VUs; if the **load generator's** capacity is insufficient, dropped iterations/start delays must be reported.
- The script checks JSON and prices, yet does not verify inventory or order-creation logic.

**Therefore you can conclude only:** the fixture GET path satisfies the test **under the recorded conditions**, provided thresholds and assertions pass. Do not extrapolate production concurrency/capacity.

### Note on Docker and Loopback

If running k6 inside a separate container, `127.0.0.1` inside the container **is not** the host machine running the Java server. Configure appropriate networking in an authorized environment; never point the URL at a public endpoint just to make the test "run".

## 35. Load Tests for POST Must Control Side Effects and Data

Extending workloads to order creation is not just swapping `http.get` for `http.post`:

1. **Each logical order needs a distinct key**, unless intentionally testing replay.
2. Product inventory/stock must be seeded for the planned POST volume.
3. Sandbox accounts/tokens need valid permissions without using live credentials.
4. DB/storage capacity must suffice without leaving expired artifacts or breaking other tests.
5. Tests must verify **total/status/order ID**, not just status 201.
6. Verify **dedup/idempotency** under concurrency.
7. Afterward, compare actual order counts against successful logical transactions and clean up.
8. On retries/timeouts, separate ambiguous operations from confirmed failures.

### Small POST Snippet with Unique Keys

```javascript
// Illustrative k6 snippet for an authorized write scenario.
// Never use to blast load into production.
const key = "load-" + __VU + "-" + __ITER;
const payload = JSON.stringify({
  productId: "P-42",
  quantity: 2
});
const res = http.post(
  "http://127.0.0.1:8115/v1/orders",
  payload,
  {
    headers: {
      "Content-Type": "application/json",
      "Idempotency-Key": key
    }
  }
);
// Must validate status/Location, JSON, total, and reconcile DB/state
// before claiming business goodput.
```

`__VU`/`__ITER` are convenient k6 context variables for demos, yet real unique keys should incorporate a **run ID** across multiple runs or agents, because VU/iteration pairs repeat on new runs. In distributed runs, use cluster-wide unique ID generation.

### Checking Downstream System Pressure

A successful POST can trigger:

- DB transactions.
- Message/outbox events.
- Inventory locks/updates.
- Audit logs, search indexing, or async notifications.

**A fast 201 response does not prove all side effects finished processing**, especially when queues accumulate backlog. Measure eventual consistency lag, queue age, failures/DLQ, and reconcile committed order counts.

## 36. Observing Performance and Isolating Bottlenecks by Layer

```mermaid
flowchart LR
    U["Load generator"] --> C["Client/HTTP stack"]
    C --> E["Edge/CDN"]
    E --> G["Gateway / API"]
    G --> S["Business service"]
    S --> D["Database / cache / queue"]
```

| Location | Metrics/telemetry to capture | Common misattribution |
|---|---|---|
| Generator | Scheduled/started/completed, CPU, network, dropped iterations | Generator bottleneck blamed on server |
| HTTP Client | DNS/connect/TLS, time to headers, body read time, timeouts, retries | Measuring response headers only without reading body |
| Edge/CDN | Cache-hit/miss, compression, 304, 429, request size | Hot cache leaving origin nearly unloaded |
| Gateway | Routing, upstream latency, 502/504, connection pools, request buffering | Mixing gateway errors with business 500s |
| App service | p95/p99, thread/event loop, GC, CPU, heap, connection queues | Low latency while callbacks/queues fall behind |
| Database | Query p95, locks, pool waits, deadlocks, CPU/IO | Concentrating contention on one product ID |
| Queue/worker | Enqueue/dequeue rate, queue age/depth, DLQ | Fast HTTP 202/201 while backlog grows |
| Business store | Orders created, duplicate counts, inventory consistency | High throughput with corrupted data |

### Use Correlation IDs

One logical transaction may span GET, redirects, POST, retries, DB transactions, and events. Attach **correlation IDs** to logs/traces to cross-check root causes. Never log tokens/cookies or raw sensitive orders just to "make debugging clearer".

### Comparing Cold/Warm, H1/H2, and gzip/identity Requires Control

Change **only one primary variable at a time** when establishing cause and effect. Changing cache hit ratios, HTTP versions, instance counts, and datasets simultaneously shifts latency without revealing which change mattered.

## 37. Test Pipeline: Which Layer Runs When?

A pipeline can be organized as follows:

```mermaid
flowchart TD
    A["Commit / PR"] --> B["Unit domain rules + static checks"]
    B --> C["Component API / protocol smoke"]
    C --> D["Contract/integration tests in sandbox"]
    D --> E["Fewer but deeper end-to-end business flows"]
    E --> F{"Release candidate?"}
    F -- "Yes" --> G["Controlled load / capacity tests"]
    F -- "No" --> H["PR gate complete"]
    G --> I["Review SLO, correctness, resources, changes"]
    I --> J["Decision / deploy gate per policy"]
```

### Example Allocation

| Stage | Primary tests | Suggested cadence |
|---|---|---|
| Local developer | Unit/domain + fast HTTP smoke | Every change |
| Pull request | Protocol invariants + business contract + focused integration | Every PR |
| Nightly | Broad edge cases, redirect/cache, concurrency correctness | Team schedule |
| Release candidate | Steady-state load, spike, cold/warm caches, resource monitoring | Before major releases |
| Post-deploy | Light synthetic probes, health and business smoke | Controlled |
| Production observability | SLO/error/latency/goodput traces | Continuous, **never load-attack production** |

**There is no need to run a 2-hour soak on every pull request.** Fast protocol/business smoke tests catch basic bugs early; heavy performance tests need dedicated environments and schedules to avoid flaky/noisy gating.

### When Does a Load Test "Pass" Yet Still Block Release?

For example, p95=200 ms meets a 300 ms threshold, yet:

- 2 duplicate orders were created by retries.
- 304 served the wrong version and caches displayed stale prices.
- 5xx rates spiked after ramp-down.
- Queue depth grew without recovering.

**A holistic release gate** evaluates **correctness + error budget + capacity + security** per policy, never a single percentile.

## 38. Classifying Failures to Pinpoint the Right Root-Cause Layer

A failure report should record **test intent, observed result, expected result, and the first point where failure was detected**.

| Observation | Typical first-detection layer | Diagnostic step |
|---|---|---|
| HTTP 200 yet CL declares 100 and only 70 bytes arrive | Protocol/transport | Inspect HTTP framing, origin/proxy disconnect |
| HTTP 200, body length matches yet gzip fails | Representation/content coding | Inspect encoded bytes, decoder, gateway transcoding |
| HTTP 200, JSON parses yet P-42 price is wrong | Business | Fixtures/versions/DB cache; do not blame chunked |
| HTTP 201 creates two orders with same key | Business/idempotency | Dedup store, concurrent races, retry policy |
| HTTP 304 carries a body | Protocol | Conditional response handling |
| GET returns stale product due to old cache | Business/cache contract | ETag invalidation, selected representation |
| p95 1,200 ms at 100/s target load | Load | CPU/DB/network/queue/generator metrics |
| Pretty p95 yet 30% timed-out requests uncounted | Load measurement | Sampling, timeout buckets, coordinated omission |
| 503 rises on cache bypass | Load/capacity | Cache miss / origin saturation |
| Post-load DB backlog keeps growing | Load/operational recovery | Queues, worker throughput, and resource leaks |
| User B sees User A's order | Business/security | Authz, object ownership, data exposure |
| Curl receives no status and connection reset | Transport/protocol | Never fabricate HTTP 500 without a final response |
| Redirected POST creates two orders | Protocol/client follow + business | Request replay, idempotency, redirects |
| Load generator hits 100% CPU and drops iterations | Test harness | Scale generator; do not assume service hit max capacity |

### A Practical Triage Flow

```mermaid
flowchart TD
    A["Test failed"] --> B{"Valid final HTTP response and complete body?"}
    B -- "No" --> C["Check network, framing, status, proxy, and timeouts"]
    B -- "Yes" --> D{"Response media type/schema/contract right?"}
    D -- "No" --> E["Protocol/API contract mismatch"]
    D -- "Yes" --> F{"Business invariants and side effects right?"}
    F -- "No" --> G["Domain/business correctness"]
    F -- "Yes" --> H{"Defined workload and SLO present?"}
    H -- "No" --> I["Functional PASS; load untested"]
    H -- "Yes" --> J{"Latency, goodput, errors, saturation met?"}
    J -- "No" --> K["Performance/capacity issue"]
    J -- "Yes" --> L["PASS under recorded test conditions"]
```

**This routes by detection point, not a claim that the root cause always lives in that exact layer.** A proxy bug can corrupt business JSON; a DB deadlock can surface as HTTP 504. Start triage at the detection layer and follow traces to root cause.

### Information to Include in a Failure Report

- Test ID, primary layer, test run ID, and environment/version.
- Request method, route, expected status/headers/schema/invariants.
- HTTP version, cache hit/miss, redirect count, and actual status.
- Error type: `HTTP_INCOMPLETE`, `PARSER_ERROR`, `BUSINESS_MISMATCH`, `TIMEOUT`, `SLO_BREACH`...
- Correlation ID, timings, byte counts, and relevant metrics.
- If under load: request rate, VUs/concurrency, duration, load model, error buckets, p95/p99, and generator health.
- Fixture state/version, cleanup status, and reproducibility.

**Never attach raw credentials or customer data to bug reports as evidence.** Use synthetic payloads, redacted traces, and non-sensitive IDs.

## 39. 36-Scenario Matrix to Practice Layer Classification

Legend: **P** = protocol/API contract, **B** = business, **L** = load. A single row may touch multiple layers, yet the **Primary goal** column governs how PASS is evaluated.

| ID | Primary goal | Check | Core assertion |
|---|---|---|---|
| T01 | P | GET P-42 | 200, JSON media type, complete body |
| T02 | B | GET P-42 | ID, price 120000, currency VND, available true |
| T03 | P | Conditional GET matching ETag | 304 no body |
| T04 | B | ETag changes after update | Never display stale price |
| T05 | P | HEAD product | No content in response, matching metadata |
| T06 | P | POST lacking contract Content-Type | 415/validation per API |
| T07 | B | POST quantity=2 | Total=240000, state CREATED, one order |
| T08 | B | POST quantity=0 | 422, no order created |
| T09 | B | POST quantity>10 | Error per rule, no order created |
| T10 | B | Replay same key + payload | No duplicate order |
| T11 | B | Same key, different payload | Conflict per contract, no new outcome |
| T12 | P+B | POST 201 + Location | Valid path, GET resource matches body |
| T13 | P | Redirect 307/308 | Preserves method/body when followed |
| T14 | B | Redirect/retry POST | Does not create two orders for one operation |
| T15 | P | GET `Accept: application/json` | Representation matches format |
| T16 | P | GET gzip | Valid content decoding; CL at encoded layer |
| T17 | P | H1 CL short on bytes | Incomplete body |
| T18 | P | H1 chunked missing terminal chunk | Incomplete framing |
| T19 | P | H2 reset before END_STREAM | Not full success |
| T20 | P | H3 stream error | Not full success |
| T21 | P | CL + TE in malformed H1 | No message desync |
| T22 | P | `204`/`304` no body | Do not parse fake content |
| T23 | B/security | User A reads User B's order | Rejected, no data leaked |
| T24 | B | Two buyers compete for stock=1 | No oversell / double reserve |
| T25 | B | Repeated payment callback | Never double-charge payment |
| T26 | P+B | Interrupted POST body | Do not commit incomplete request |
| T27 | L | Steady GET 100 req/s | p95/errors/goodput meet illustrative SLO |
| T28 | L | GET spike 100→300 req/s | Defined degrade/recover behavior |
| T29 | L | Cold cache vs warm cache | Layered comparison of p95 and origin rate |
| T30 | L | Read 50 req/s for 2h | No notable leaks/queue buildup |
| T31 | L+B | POST 10 operations/s | Goodput, totals, duplicate count, and DB saturation |
| T32 | L | Retries under 503/timeout | No unbounded amplification |
| T33 | L | Generator VU/CPU saturation | Dropped starts reported, no false "capacity passed" |
| T34 | P+L | Redirects under load | Count logical transactions vs HTTP attempts |
| T35 | B+L | 202 job, queue backlog | Right job outcome, completion latency/age |
| T36 | P+B+L | End-to-end order path under controlled load | HTTP complete + invariants + SLO met |

### You Do Not Need All 36 Cases on Every Pull Request

Run **fast smoke tests** on PRs, broader contract/integration suites nightly, and heavy performance runs for release/capacity reviews. Every test needs an owner, oracle, test data, timeout, and matching environment.

## 40. Anti-Patterns in Communication Testing

| Anti-pattern | Why it is dangerous | Replace with |
|---|---|---|
| Only `assert status == 200` | Ignores body, business, and performance | Per-layer assertions |
| Treating every 2xx as business success | 202 hasn't finished job, 204 has no body | Read semantics and contract |
| Treating every 4xx as protocol failure | Negative test 422 may be expected | Case-specific oracle |
| Reading `HEAD` like a `GET` body | HEAD has no content | Test headers separately |
| Treating 304 as empty-JSON error | 304 has no response body | Test cache behavior |
| Comparing Content-Length to Java String length | UTF-8 and compression alter bytes vs chars | Compare at exact byte layer |
| Treating each chunk as one NDJSON record | Framing differs from record delimiters | Incremental line parser |
| Using a JSON-returning mock and calling it end-to-end | Skips real HTTP gateway/DB | State test scope explicitly |
| Hardcoding order ID O-501 across runs | Mutating fixtures/parallelism causes flakiness | Capture Location, unique run IDs |
| Replaying POST with new keys and calling it idempotency testing | Validly creates new resources | Replay same key/payload |
| Not cleaning up orders after tests | State leaks, DB bloat | Staging, TTL, cleanup |
| Using production accounts/data for load | Security/business risks | Dedicated sandbox |
| Sending malformed framing to external services | Request smuggling / infra disruption risk | Controlled local tests |
| Running 1 request and claiming "good p95" | No distribution/workload | Workload with duration and samples |
| Looking only at average latency | Hides tail | p50/p95/p99 and timeouts |
| Excluding failures/timeouts from latency reports | Artificially prettifies SLOs | Report error/completion rates alongside |
| Confusing 100 VUs with 100 RPS | Think time/latency shifts arrival | Report VUs, arrival, and actual HTTP RPS |
| Closed-loop claiming fixed 1,000 req/s capacity | Rate drops when service slows | Pick right arrival model |
| Load script 100% cache-hot GETs | Never tests DB/write path | Realistic workload mix |
| Having every VU share one POST idempotency key | Turns 100 operations into one replay | Unique key per intended operation |
| Ignoring 429/503 as "normal under load" | Can mask capacity failures | Lock error buckets beforehand |
| Retrying forever to hide errors | Amplification/duplicates | Bounded retries and idempotency |
| p95 passes yet queue depth climbs | Unsustainable | Resource + recovery metrics |
| Benchmarking on localhost and claiming production capacity | Network, TLS, DB differ from reality | Document environment and limits |
| Changing dataset/cache/instances together | Cannot isolate what shifted metrics | Controlled grounded A/B |
| Load generator overloaded itself | Corrupted measurements | Monitor generator and dropped starts |
| Adjusting SLO thresholds after seeing results | Loses objectivity | Review/approve pre-test |
| "Fixing" flaky tests by increasing sleeps | Masks races and timeout design | Bounded polling, isolation |

## 41. Structuring Result Reports So the Three Layers Never Blur

A concise report can follow this template:

```text
RUN ID: communication-2026-11-29-demo
ENV: sandbox, build X, seeded P-42 v7
PROTOCOL:
  - GET 200/Content-Type/ETag: PASS
  - Conditional 304 no body: PASS
  - H1 truncated response: NOT RUN (separate controlled harness)
BUSINESS:
  - P-42 price/currency: PASS
  - POST total=240000/state=CREATED: PASS
  - Idempotency replay: PASS
  - DB consistency after concurrent orders: NOT RUN
LOAD:
  - Model: constant-arrival-rate, 20 iterations/s, 30s
  - p95 threshold: < 300 ms (illustrative)
  - business_ok threshold: > 0.995 (illustrative)
  - HTTP error rate threshold: < 0.01 (illustrative)
  - Test execution/result: NOT RUN in this lesson
LIMITATIONS:
  - Local in-memory fixture, no auth/TLS/real DB/CDN
  - No claim of production capacity
```

**The sample above illustrates report structure**, not a claim that Java/k6 was executed while authoring this lesson. In real execution, replace PASS/FAIL/NOT RUN with sourced numbers (tool reports, traces, logs, and fixture states) and record the matching commit/build/config.

### Should We Combine Them into One "Quality Score"?

An overview dashboard is fine, yet never average protocol PASS, business FAIL, and p95 PASS to declare a release "66% safe". A severe breach letting users view others' orders **cannot be offset by fast latency**. Release gates need explicit rules and independent failure groups.

## 42. Classification Exercises and Suggested Answers

### Exercise 1 — `200 OK`

Client receives `200 OK` for `GET /v1/products/P-42`. What has been proven, and which two verification groups remain?

**Answer:** We know the server returned a final HTTP 200, yet haven't proven body/framing/media type are valid, price/availability are accurate, or p95/error rate hold under workload. Protocol/contract, business, and load tests are needed per goal.

### Exercise 2 — Classifying a CL Test

Response declares `Content-Length: 100` and closes the connection after 70 bytes. Which layer does this test belong to?

**Answer:** **Protocol/transport completeness**. The client must catch the incomplete body despite status 200; this does not yet test prices or SLOs.

### Exercise 3 — Classifying a Price Test

Response 200, valid JSON, yet P-42 has `price: 12000` instead of 120000. Which layer failed?

**Answer:** **Business/contract**. The HTTP message may be completely valid.

### Exercise 4 — Classifying a p95 Test

At 100 GET/s for 5 minutes, p95=420 ms against an illustrative SLO ≤300 ms while returned data is accurate. What failed?

**Answer:** **Load/performance testing** against the defined SLO. Functional correctness may still PASS.

### Exercise 5 — Order Total

P-42 costs 120,000 VND and `quantity=2`, no tax/discounts. Expected total?

**Answer:** **240,000 VND**. Assert in **business tests**, not just checking status 201.

### Exercise 6 — Quantity 0

Per the example contract, POST `quantity=0` returns 422 and creates no order. Does the test FAIL because status is not 2xx?

**Answer:** **No**, if the test expects 422 and verifies no side effects occurred. This negative test **PASSES** when behavior is accurate.

### Exercise 7 — 304

Client sends `If-None-Match: "p42-v7"` and server returns 304 with a JSON body. What bug is this?

**Answer:** **Protocol**: 304 carries no response content. Check no-body framing.

### Exercise 8 — Stale Cache

Server updates product to v8, yet clients still show v7's price because the cache failed to revalidate properly. How do you classify this?

**Answer:** **Business/cache correctness**, likely alongside an API/cache protocol contract issue; trace validators and selected representations.

### Exercise 9 — 307 Redirect

POST receives a 307 redirect. Client switches to GET and fails to create the order. What is the issue?

**Answer:** **Protocol/client redirect handling**: 307 requires preserving method/body when followed; the consequence impacts **business**.

### Exercise 10 — Two Orders After Retry

A POST committed yet its response was lost; client retried and created another order. What kind of bug is this?

**Answer:** **Business/idempotency/retry policy**; the transport error was the trigger. Check key contracts, dedup, and status lookups.

### Exercise 11 — 100 Virtual Users

A load tool runs 100 VUs, each waiting 10 seconds between requests. Can you claim it generates 100 requests/second?

**Answer:** **No**. Arrival rate depends on think time, request latency, and requests per iteration; measure directly.

### Exercise 12 — Little's Law

Steady workload of 100 requests/s, mean time in system 0.2 seconds. Roughly how many average in-flight requests?

**Answer:** **20**, from `L = λW`. Do not interpret this as 20 virtual users.

### Exercise 13 — Goodput

In 60 seconds there are 6,000 GET attempts, with only 5,700 returning right status + schema + price. What is goodput by definition?

**Answer:** **95 business-correct GET/s**; correctness success ratio **95%**.

### Exercise 14 — Error Budget

With 6,000 attempts and a 1% error limit under the agreed metric, how many failed attempts at most are allowed?

**Answer:** **60**. Error bucket definitions must be locked before the test.

### Exercise 15 — POST Workload

1,000 HTTP requests/s with 10% POST for 5 minutes, all creating one order successfully. Roughly how many orders are created?

**Answer:** **30,000 orders** (100 POST/s × 300 seconds). Sandbox capacity and cleanup are needed before running.

### Exercise 16 — Retry Amplification

100 logical operations/s, each adding two retries. How many HTTP attempts/s can upstream see?

**Answer:** **300 HTTP attempts/s**, if every operation actually sends all three attempts.

### Exercise 17 — Closed vs Open Loop

To evaluate the backend when 100 new requests arrive every second even during slow responses, which model should you use?

**Answer:** **Open-loop/arrival-rate** fits better. Closed-loop clients slow themselves down waiting on responses.

### Exercise 18 — Coordinated Omission

During a 5-second server stall, closed-loop workers all block and issue no new requests; p95 still looks clean. What must be reported?

**Answer:** **Scheduled/started/completed rates**, dropped starts, timeouts, and latency distributions under an appropriate model; never ignore coordinated omission.

### Exercise 19 — HTTP 503 Under Load

A test returns a high rate of 503s, yet status 503 is protocol-valid. Can the load test be called PASS?

**Answer:** No, if 503s exceed error budgets/SLOs. **Protocol legality** does not compensate for **availability failure**.

### Exercise 20 — Generator Bottleneck

Load tool CPU hits 100% and dropped iterations climb while server CPU sits at 20%. Can you conclude the server failed the target arrival rate?

**Answer:** **Not yet**. The generator may lack capacity to produce load; fix sizing/model and remeasure.

### Exercise 21 — Business Concurrency

Two buyers purchase a product with stock of 1, and both orders succeed in reserving stock. What bug is this?

**Answer:** **Business consistency/race**. Small concurrency tests can reproduce this before running heavy load.

### Exercise 22 — HTTPS and Content-Length

A gzipped response has CL=30,000 encoded bytes yet decodes to 100,000 JSON bytes. Is this a body length mismatch?

**Answer:** **Not** from those two numbers alone; you are comparing **encoded vs decoded bytes** across two different layers.

### Exercise 23 — Time to Final Business Result

A `202 Accepted` API responds in 40 ms, yet the job takes 10 seconds to reach DONE. Which metric reflects how long users wait for results?

**Answer:** **End-to-end job completion latency**, not merely HTTP 202 latency.

### Exercise 24 — Access Control

User A receives 200 valid JSON containing User B's order. Can the protocol be valid, and what bug is this?

**Answer:** HTTP syntax/semantics may be valid, yet this is a severe **business/security authorization failure**.

### Exercise 25 — Partial Response

A client downloads 600 NDJSON lines before an H2 stream resets. Should the entire report be committed if all 600 lines are valid?

**Answer:** **No**. The HTTP stream never finished; if the whole dataset is required, use staging/rollback/end markers.

### Exercise 26 — Unrealistic Idempotency Test

A mock always returns `{"id":"O-501"}` for every POST. Does this prove the DB does not create duplicates?

**Answer:** **No**. You must observe **real side effects** or the system under test's store/state, not static echoed JSON.

### Exercise 27 — Caching in Load Tests

A load test sends every request to P-42 with 100% CDN cache hits. Can you conclude the write path and DB search handle the load?

**Answer:** **No**. The workload never exercised those two paths. Diverse traffic mixes, cache metrics, and datasets are required.

### Exercise 28 — Choosing CI Gates

Should a 2-hour soak run on every one-line PR change?

**Answer:** Not required. PRs can use fast correctness/contract gates; heavy load/soaks run on schedules/releases in dedicated environments.

### Exercise 29 — "p95 Passes" Yet Business Fails

Load test hits p95=200 ms yet 1% of orders have wrong totals. Can you release?

**Answer:** Never assume a safe release. **Correctness gates** and performance gates are independent; business mismatches must be addressed per policy.

### Exercise 30 — Classifying a Complex Case

A bug causes a gateway to switch POST to GET after redirect, creating 0 orders and raising p95. Assign all three layers?

**Answer:** Broken protocol/client redirect handling is the initial technical symptom; business fails to create the expected order; load p95 absorbs extra latency/requests. **Separate assertions** to investigate and evaluate each.

## 43. Checklist for Building a Three-Layer Communication Test Suite

1. **Objective:** does the test target protocol, business, or load? Is the primary layer labeled?
2. **Oracle:** do expectations come from HTTP semantics, API contracts, domain rules, or approved SLOs?
3. **Test fixtures:** are product/price/user/order versions seeded independently?
4. **Isolation:** can parallel tests collide on keys, stock, or shared state?
5. **Cleanup:** are test orders/files/jobs cleaned up, with failed cleanups monitored?
6. **URLs:** do paths/queries/encoding/normalization have positive/negative cases?
7. **Methods:** do GET/HEAD/POST/PUT/PATCH/DELETE obey contract semantics?
8. **Statuses:** are 1xx, 2xx, 3xx, 4xx, and 5xx verified per each case's oracle?
9. **Headers:** are Content-Type, Accept, authorization, validators, ETag, and cache policies accurate?
10. **Body completeness:** are H1 CL/chunked, H2/H3 stream ends, and connection errors tested?
11. **Content coding:** are gzip/br/UTF-8 decoded accurately without comparing bytes to characters?
12. **No-body:** do HEAD/1xx/204/304/205/CONNECT have appropriate tests?
13. **Caching:** do conditional GET/304/Vary/ETag and invalidation have dedicated assertions?
14. **Redirects:** are 301/302/303/307/308 and method/body replays tested?
15. **Version conversion:** do gateways bridging H1↔H2↔H3 preserve semantics and framing?
16. **Error handling:** are HTTP error bodies, timeouts, resets, and malformed responses classified?
17. **Business fields:** are product ID, price/currency, quantity, total, and order state checked?
18. **Authz:** is User A blocked from User B's resources without leaks in logs/bodies?
19. **State transitions:** are forbidden transitions blocked, with race tests included?
20. **Idempotency:** do same-key/payload retries avoid duplicates, and key conflicts follow policy?
21. **Side effects:** are DB/events/outbox verified from independent sources rather than echoed bodies?
22. **Async business:** do 202/jobs poll with deadlines and measure end-to-end completion?
23. **Workload model:** do open/closed loops match reality, with think time when appropriate?
24. **Traffic mix:** are GET/POST/search/status and cache hit ratios realistically represented?
25. **Dataset:** are cardinality/hot keys/sizes/stock/permissions realistic enough?
26. **Arrival/concurrency:** are scheduled, started, completed, RPS, and in-flight measured separately?
27. **Duration:** are warm-up/ramp/steady/recovery boundaries explicit?
28. **Latency:** are p50/p95/p99 and timeouts reported with sample populations/definitions?
29. **Errors:** do HTTP 429/5xx, network, parse, and business mismatches have consistent buckets?
30. **Goodput:** are **business-correct transactions**/s counted rather than HTTP attempts alone?
31. **Generator:** are generator CPU/network/dropped iterations free of measurement bottlenecks?
32. **Resources:** are app CPU/heap/GC, DB pool/locks, queue depth/age, and cache/gateway metrics captured?
33. **Recovery:** does backlog drain back to acceptable levels after ramp-down?
34. **SLOs:** are thresholds defined pre-test, matched to environment/load, and never edited post-hoc?
35. **CI scheduling:** do fast tests gate PRs while heavy ones run in scheduled dedicated stages?
36. **Permission/safety:** do load/malformed tests run strictly on authorized systems with rate limits?
37. **Observability:** are correlation IDs, environment/build/config, and triage data complete?
38. **Reporting:** are PASS/FAIL/NOT RUN reported for **each layer**, stating scope limitations?

### Final Decision Matrix

| Protocol | Business | Load | Conclusion |
|---|---|---|---|
| PASS | PASS | NOT RUN | Functional evidence within test scope; **no** capacity conclusion yet |
| PASS | FAIL | PASS | **Failed correctness**; fast p95 does not compensate |
| FAIL | PASS | PASS | **Failed protocol**; potential interoperability risk |
| PASS | PASS | FAIL | Functionally sound in test scope, **failed load SLO** |
| PASS | PASS | PASS | Passed **within tested scope and conditions**; not automatic proof of all production loads |

**Key takeaway:** treat communication testing as **three complementary yet non-interchangeable perspectives**. **Protocol** testing proves HTTP request–response exchanges obey URL, method, status, header, body, caching, redirect, content negotiation, framing, and connection semantics; **business** testing proves data and side effects preserve domain invariants; and **load** testing proves latency, error rate, goodput, and resource behavior meet targets under a defined workload. Share fixtures, traces, and tools where helpful, yet **keep oracles, assertions, reports, and PASS criteria separate**. Never let status 200 substitute for verifying prices/orders; never let a few functional requests claim capacity; and never let a clean p95 excuse wrong data.
