# Choosing Sufficient Observation Points to Distinguish Transport Errors from Business Errors

> **Chapter:** Service Protocols  
> **Module Scope:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learning how to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. This lesson practices JUnit Jupiter, Spring TestContext, Testcontainers, fixtures, transactions, and isolated data to build stable integration tests in CI.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Classify signals by **transport**, **protocol**, **codec/schema**, **business decision**, and **committed side effect**, instead of lumping every failure into one generic exception.
2. Identify **minimal yet sufficient observation points** to distinguish connection-setup failures, HTTP/gRPC error statuses, contract-violating messages, and valid business rejections.
3. Write assertions covering **sent inputs**, **received outputs/signals**, **business outcomes**, and **durable state** when required by the scenario.
4. Use JUnit, Spring TestContext, WebClient/MockWebServer, and PostgreSQL Testcontainers to verify the flow API → external dependency → service → database/outbox.
5. Understand the relationships among broker acks, consumer message processing, idempotency, transactions, and DLQs in messaging integration tests.
6. Design fault injection, timeouts, retries, correlation IDs, and diagnostics so a FAIL points straight to the **failing layer** without misleading conclusions about the system.

## 2. The Problem: Different Causes and Consequences Behind "HTTP Errors"

Suppose an application receives an order creation request and, before writing to PostgreSQL, must check fulfillment eligibility through a `Fulfillment Provider` service:

~~~http
GET /eligibility/BOOK-73?quantity=2
X-Correlation-Id: it-req-73
Accept: application/json
~~~

The provider may return a **valid business decision**:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"BOOK-73","eligible":false,"reason":"OUT_OF_STOCK"}
~~~

Or an **HTTP response indicating the service is temporarily unavailable**:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json

{"title":"Service unavailable","status":503}
~~~

Or the TCP connection fails to establish, the response cuts off mid-body, or the JSON is malformed. For an order-creation endpoint, all of those situations may result in **not creating the order**, yet **not for the same reason**:

- `eligible=false`: The provider is healthy, understood the request, and made a **business rejection decision**.
- `HTTP 503`: The client received a valid HTTP response announcing the dependency is unavailable; this is an **HTTP/protocol-layer or dependency outage signal**, not a TCP connect timeout.
- TCP connect timeout/refused: There is no HTTP status to read; the client never completed an HTTP exchange with that endpoint.
- `HTTP 200` with corrupted JSON or missing fields: HTTP worked, yet **the message violated the contract**.
- `HTTP 200` valid body followed by DB write failure: The dependency call succeeded; **the failure lies in local persistence/transactions**.

If a test only asserts `POST /orders returns 4xx/5xx`, it cannot tell these five cases apart. If the service converts all of them into `"OUT_OF_STOCK"`, the test can PASS on status while the system **lies about business truth**.

~~~mermaid
flowchart TD
    U[Client calls Order API] --> A[Order Controller]
    A --> G[Fulfillment Gateway]
    G --> N[DNS / TCP / TLS / HTTP]
    N --> P[Fulfillment Provider]
    P -->|eligible=true| W[OrderWriter @Transactional]
    W --> DB[(PostgreSQL orders + outbox)]
    P -->|eligible=false| B[Business rejection]
    N -->|Connection or protocol error| T[Dependency failure]
    P -->|Invalid payload| C[Contract violation]
    B --> R1[HTTP 422 per contract]
    T --> R2[HTTP 503 per contract]
    C --> R3[HTTP 502 per contract]
~~~

The HTTP codes `422/503/502` in the diagram are **the application's illustrative contract**, not automatic Spring rules or mandatory across all products. What matters is that each outcome carries distinct meaning and is verified at its matching boundary.

## 3. Layered Model of a Service Call

A call is never just `client.call()` and `response`. It traverses independently failable layers:

~~~mermaid
flowchart LR
    REQ[Built request] --> POOL[Pool acquisition]
    POOL --> DNS[DNS]
    DNS --> TCP[TCP connect]
    TCP --> TLS[TLS if HTTPS]
    TLS --> HTTP[HTTP status + framing]
    HTTP --> CODEC[Deserialize + schema]
    CODEC --> RULE[Business decision]
    RULE --> TX[Local transaction]
    TX --> SIDE[DB / outbox / broker effect]
~~~

| Layer | Observable Signal | Example Failure | What Must **Not** Be Inferred |
|---|---|---|---|
| **Pool / resolution** | Acquire latency, DNS result | Pool exhausted, DNS failure | Does not prove TCP connect was attempted |
| **Transport** | TCP/TLS/connect/read event | Connect refused, TLS error, socket reset | No HTTP status exists if no response arrived |
| **Protocol** | HTTP status/headers, gRPC status/metadata | HTTP 503, gRPC UNAVAILABLE | Do not assume it was a TCP connection error |
| **Framing / codec** | Body completion, JSON/Protobuf decode | Truncated body, bad JSON, gRPC framing error | No valid business object despite 200 header |
| **Contract / semantic** | Required fields, enums, versions, units | Missing currency, unknown decision | Successful parse does not prove valid meaning |
| **Business** | `eligible=false`, reason/decision | Out of stock, limit exceeded | Not a dependency outage |
| **Persistence** | Commit/rollback/SQLSTATE | Unique violation, FK error | Remote transport may be completely healthy |
| **Messaging** | Broker ack, consumer outcome, DLQ | Message deserialize fail, handler reject | Broker receipt does not prove consumer committed |

### 3.1. Describe Outcomes Along Two Axes

Never classify purely as `success/failure`. Answer independently:

1. **Was communication complete?** Connection, protocol response, body framing, decoding.
2. **What did the business decide?** Approved, intentionally rejected, unknown due to missing signals, or contract violation.

| Communication | Decision | Label to Use | Example |
|---|---|---|---|
| Complete and valid payload | Approved | `APPROVED` | `eligible=true` |
| Complete and valid payload | Rejected | `BUSINESS_REJECTED` | `eligible=false, OUT_OF_STOCK` |
| Complete HTTP yet 503 | **No** valid business decision | `DEPENDENCY_UNAVAILABLE` | HTTP 503 |
| Incomplete response | Provider decision **unknown** | `TRANSPORT_UNCERTAIN` | Timeout, reset |
| HTTP 200 yet invalid payload | **Undetermined** due to contract error | `UPSTREAM_BAD_RESPONSE` | JSON missing field |
| Provider approved | DB write failed | `PERSISTENCE_FAILED` | SQL constraint / commit fail |

Crucially: `eligible=false` must never become `DEPENDENCY_UNAVAILABLE`; and a TCP timeout **must never become** `OUT_OF_STOCK` without proof the provider made that decision.

### 3.2. What Does "Sufficient Observation Points" Mean?

A set of observation points is **sufficient for a test requirement** when it:

- Separates scenarios expected to produce different business outcomes.
- Checks the relevant **real** boundary rather than only an internal mock.
- Provides enough evidence to tell whether application-owned side effects committed.
- Avoids unnecessary infrastructure: an HTTP client test need not boot Kafka; a consumer test does need a broker.

There is no single fixed observation checklist for every system. An HTTP client test may only need recorded requests + signals/statuses + parsed contracts. An API–DB test adds SQL probes **after the transaction boundary**. A messaging integration test adds consumer/downstream state.

## 4. Choosing Oracles for Each Claim a Test Wants to Prove

| Claim to Prove | Minimum Observation Points | Evidence That Is **Insufficient** |
|---|---|---|
| Client sent right outbound HTTP request | HTTP stub server records method, path, headers, and body | Mockito `verify(webClient.get())` without traversing sockets |
| Provider intentionally rejected | Complete response + valid schema + business reason + API mapping | Generic HTTP `4xx` without contract |
| Provider currently unavailable | Complete HTTP `503` or phase-verified transport failure | Catching `Exception.class` without reading status/cause |
| TCP connect timeout | Fresh connection + fault at TCP SYN + connect timeout cause | Mock server returning HTTP 504 |
| Truncated JSON must be rejected | HTTP socket fault + terminal publisher error + no domain value emitted | Receiving `200 OK` headers |
| API creates no order when provider rejects | API response + post-call SQL query by requestKey | Mock writer not called (DB could still be written via another path) |
| API creates order after provider approves | API response + committed orders/outbox + matching requestKey | In-memory Java `OrderReceipt` object |
| Kafka consumer processed event | Broker delivery + consumer correlation + downstream committed state | Producer `send()` succeeded |
| Retries cause no duplicate side effects | Stable idempotency key + remote committed outcome count | Counting HTTP attempts |

### 4.1. A Weak Observation Point Can Cause False Passes

~~~java
// Weak assertion: 503 can originate from many different layers.
assertThat(response.statusCode()).isEqualTo(503);
~~~

When the goal is **separating business rejections from transport failures**, check all of:

- Which request the stub received and which scenario it returned.
- Whether the gateway emitted a **business result** or an **error signal**.
- Whether the controller mapped the right response code/error contract.
- That order/outbox rows stayed empty in both cases, yet **for different reasons**.

Both scenarios yielding `order count = 0` does not prove the service classified them properly.

### 4.2. Never Treat Exception Messages as a Protocol

Strings like `"Connection timed out"` or `"upstream failed"` change across OSes, drivers, codecs, languages, or wrappers. Better assertions rely on:

- Structured HTTP/gRPC status codes.
- Published, meaningful **domain exceptions/typed failures**.
- Root cause types or phases when tests specifically verify transport.
- SQLSTATE/constraints when verifying databases.
- Correlation IDs and event types/consumer outcomes when verifying messaging.

Log messages aid diagnostics, yet **should never be the sole oracle** of business behavior.

## 5. HTTP Timeline: Which Milestones Have Actually Been Observed?

~~~mermaid
sequenceDiagram
    participant A as Application
    participant N as HTTP client/network
    participant P as Provider
    A->>N: Build & subscribe request
    N->>P: TCP/TLS connect and send HTTP request
    P-->>N: Status + headers
    P-->>N: Body chunks
    N-->>A: Decode complete and validate contract
    A-->>A: Emit business outcome or error
~~~

Distinct milestones:

1. **Publisher constructed:** with reactive `WebClient`, this does not yet prove the request was sent.
2. **Server received request:** stub holds `RecordedRequest`; proves server saw the request, not that handlers committed business state.
3. **Client received headers/status:** protocol-level HTTP response exists; body may still be incomplete.
4. **Full body read per framing:** JSON/Protobuf may still fail to decode.
5. **Schema validated:** body yields a valid object, yet may carry a business rejection.
6. **Service transaction completed:** only now can independent queries conclude local commit/rollback.
7. **Broker/consumer completed:** a separate boundary, never inferred from HTTP `200/201`.

### 5.1. HTTP Status Is a Protocol Signal, Not a TCP Error

~~~text
HTTP 503 Service Unavailable
HTTP 429 Too Many Requests
HTTP 504 Gateway Timeout
~~~

All are **HTTP responses** when the client received a valid status line/headers. A `504 Gateway Timeout` from a reverse proxy differs from a Netty TCP connect timeout or client read timeout. A stub returning `HTTP 504` **does not** test the connect timeout path.

### 5.2. Status `200` Is Insufficient for Business Decisions

~~~json
{"sku":"BOOK-73","eligible":false,"reason":"OUT_OF_STOCK"}
~~~

HTTP `200` can represent a **successful exchange** carrying an **unapproved business result**. Never write `if (status == 200) saveOrder()` while ignoring `eligible` and `reason`. In other APIs, business rejections may arrive as HTTP `409/422` with structured error bodies; classify strictly by **provider contract**, not an implicit "4xx means transport error" rule.

### 5.3. Complete Responses Differ from Header-Only Responses

Suppose the server sends:

~~~text
HTTP/1.1 200 OK
Content-Length: 100
...
{"sku":"BOOK-73","eligible":false
[socket closes before 100 bytes]
~~~

This is a **body/framing failure** because `Content-Length` does not match actual bytes. Never infer a business reason from an incomplete fragment. When an HTTP/1.1 response terminates by closing the connection *under valid framing rules*, closing can be normal; partial-response tests must control **Content-Length/chunked framing** or body decoders rather than assuming every socket close is an error.

### 5.4. A POST Request May Have Been Processed Even When the Response Is Lost

Calling `POST /payments`:

~~~text
Client sends complete POST.
Provider commits charge.
Return response is lost due to reset/timeout.
~~~

The client has no certain business outcome even though the provider committed. **A missing response neither means the provider rejected nor means no side effects occurred.** Retry only under an idempotency/reconciliation contract, as covered later.

## 6. Classifying HTTP Failures by Phase

| Test Setup | Failure Point | Required Observable Evidence | Must Not Be Mislabeled As |
|---|---|---|---|
| Unresolvable DNS | Name resolution | Matching resolver/root cause, no HTTP status | Business rejection |
| Unbound localhost port | TCP connection refused | Fast connection refused | TCP connect timeout |
| Controlled SYN DROP | TCP connection timeout | Fresh connection and real connect deadline expiry | HTTP 504 |
| Invalid TLS certificate | TLS handshake/validation | SSL exception, no HTTP response | API 403 |
| Server takes request then withholds headers | Response wait/read timeout | Server saw request, client saw no HTTP status | TCP connect timeout |
| Server sends HTTP 503 | HTTP protocol/error status | Status 503 and body/headers if present | Socket timeout |
| Server sends 200 then cuts body | HTTP framing/transport | Body decoder terminal error, no domain value emitted | Business rejected |
| HTTP 200 + malformed JSON | Codec | JSON deserialization error | TCP failure |
| HTTP 200 + `eligible=null` | Contract | Parses yet fails validation | Out of stock |
| HTTP 200 + valid `eligible=false` | Business decision | Complete DTO and valid reason | Dependency outage |
| HTTP 200 + `eligible=true` then DB fails | Persistence | SQL/transaction error, rolled back per contract | Provider unavailable |

To distinguish **connection refused** from **connect timeout**, you cannot simply point at an unbound localhost port and expect `CONNECT_TIMEOUT_MILLIS` to expire: the OS normally sends RST immediately. True connect-timeout tests require controlled network faults during the TCP connect phase, such as dropping SYN packets in an isolated network namespace. If CI cannot support stable network-fault injection, separate timeout-option verification from transport tests rather than creating flaky tests hitting arbitrary public IPs.

### 6.1. Read Timeout Differs from Total Deadline

An HTTP client may spend time across:

- Waiting for pool acquisition.
- Resolving DNS.
- Connecting TCP/TLS.
- Waiting for status/headers.
- Reading chunked body data.
- Deserializing the body.

`CONNECT_TIMEOUT_MILLIS` guards **TCP connect**, not the entire chain above. Reactor Netty `HttpClient.responseTimeout` guards response-read timeouts per its version's semantics without replacing an absolute transaction deadline. For a response trickling byte-by-byte steadily, read-idle timeouts might never fire even while total duration grows unacceptable. An overall operation deadline in the right place (such as Reactor `timeout` or caller request deadline) remains necessary.

### 6.2. HTTP Streaming Needs Clear Stopping Criteria

When `WebClient` returns `Flux<DataBuffer>`, receiving the first chunk is not a complete response. For finite JSON objects, use a decoder consuming the full body and asserting completion. For SSE/long-lived streams, there is no "complete body" in the usual sense; tests must specify the **observation window**, event count, cancel criteria, and consumer state. Never write `take(1)` and claim all events were processed.

### 6.3. HTTP Application Errors Sometimes Use Status 200

Some legacy APIs return:

~~~json
{"status":"FAILED","errorCode":"LIMIT_EXCEEDED"}
~~~

with HTTP `200`. Though rarely an ideal modern API design, tests must honor **the published contract**. Ensure business errors carry typed codes rather than parsing free-form strings like `"not allowed"`.

## 7. gRPC: Transport/Status and Business Result Are Also Two Layers

For gRPC, verification should examine:

1. HTTP/2/TLS connection and stream opening to the server.
2. gRPC status, trailers, metadata, and deadlines.
3. Decoded protobuf message and presence/schema.
4. Business result fields/`oneof` per contract.
5. Local/downstream side effects for write RPCs.

### 7.1. A Rejection Can Arrive on a Successful gRPC Status

Illustrative protobuf:

~~~proto
syntax = "proto3";

service Eligibility {
  rpc Check(CheckRequest) returns (CheckReply);
}

message CheckRequest {
  string sku = 1;
  int32 quantity = 2;
}

message CheckReply {
  bool eligible = 1;
  string reason = 2;
}
~~~

If the server returns `gRPC Status.OK` with `eligible=false, reason="OUT_OF_STOCK"`, that is **a successfully delivered business rejection**, not `UNAVAILABLE`. Another API might use `FAILED_PRECONDITION` for business rejections; whichever is valid depends on the service's contract. Because proto3 scalar `bool` defaults to `false` when omitted, consumers **need a validation/presence policy** if "omitted eligible" vs. "eligible=false" matters; asserting `false` alone is insufficient.

### 7.2. Selected gRPC Statuses and Oracle Design

| gRPC Status | Transport/API Meaning | Caution |
|---|---|---|
| `OK` | RPC completed cleanly at gRPC layer | Business reply can still be a rejection |
| `UNAVAILABLE` | Service/link temporarily unavailable | Does not guarantee remote didn't process |
| `DEADLINE_EXCEEDED` | Deadline expired | Server side effects may already have occurred |
| `CANCELLED` | Operation cancelled via client/server context | Does not guarantee remote rollback |
| `INVALID_ARGUMENT` | Invalid input per API contract | Usually client/validation, not TCP failure |
| `FAILED_PRECONDITION` | Current state forbids operation | May represent a business rule per contract |
| `ALREADY_EXISTS` | Resource already exists | May be valid under idempotency; test per contract |
| `INTERNAL`/`UNKNOWN` | Execution failure or unmapped error | Needs trailers/root cause; never turn into business reject |

gRPC status codes carry standard conventions yet **do not replace** business specifications. For example, `ALREADY_EXISTS` may reflect a valid duplicate retry or a true conflict depending on how the server defines idempotency.

### 7.3. Observation Points for gRPC Tests

~~~java
// Java gRPC pseudocode depending on real generated stubs.
StatusRuntimeException error =
    assertThrows(StatusRuntimeException.class,
        () -> blockingStub
            .withDeadlineAfter(500, TimeUnit.MILLISECONDS)
            .check(request));

assertThat(error.getStatus().getCode())
    .isEqualTo(Status.Code.UNAVAILABLE);
~~~

This example fits only when **actually injecting `UNAVAILABLE`**; setting a short deadline against a slow server yields `DEADLINE_EXCEEDED` instead. Do not expect `UNAVAILABLE` for every deadline. With a real or in-process gRPC server, inspect metadata/trailers or business replies per contract and state explicitly **whether real TCP transport was involved**: in-process gRPC tests do not verify networking.

### 7.4. HTTP/2 Status 200 Does Not Prove gRPC Succeeded

gRPC rides on HTTP/2 with its own framing and `grpc-status` in trailers (or trailers-only). If a client/interceptor only checks HTTP/2 `:status 200` without reading gRPC status, RPC failures slip by. A valid gRPC oracle must include **terminal gRPC status** and the business message, never inferring `OK` from outer HTTP status.

## 8. Messaging: Broker Ack, Consumer Decode, and Business Processing

In asynchronous messaging, transmission crosses multiple checkpoints:

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant DB as PostgreSQL
    participant PUB as Outbox Publisher
    participant B as Kafka Broker
    participant CON as Consumer
    participant P as Payment DB
    API->>DB: COMMIT order + outbox
    PUB->>DB: Read committed outbox
    PUB->>B: Publish event E
    B-->>PUB: Producer acknowledgement
    B->>CON: Deliver message E
    CON->>CON: Deserialize, validate, apply business rule
    CON->>P: COMMIT effect for E
    CON-->>B: Commit offset / acknowledgement per policy
~~~

| Observation | Supported Conclusion | Not Proven |
|---|---|---|
| Outbox row committed | Event ready for publisher per design | Broker received it |
| Producer future/callback succeeded | Broker acknowledged per `acks`/client config | Consumer processed it |
| Consumer poll received message | Broker delivered message to consumer | Payload parses validly |
| Deserializer produced DTO | Message structure is readable | Business rules accepted it |
| Handler returned normally | Handler logic reached completion point | Downstream DB committed, if outside transaction/callback |
| Downstream DB has row for eventId | Corresponding durable side effect exists | Exactly one physical message was delivered |
| DLQ received message with reason | Message routed to error path per policy | Original producer/transport failed upfront |

### 8.1. Transport/Broker Failure vs. Business Rejection

- Broker unreachable, auth/TLS failure, leader unavailable, or publish timeout: **transport/broker infrastructure** failure.
- Broker received message, consumer deserializer fails on bad schema: **message contract/codec** failure.
- Consumer decodes valid event yet detects `creditLimitExceeded` and skips payment: **business rejection**.
- Consumer business logic succeeds yet PostgreSQL commit fails: **persistence/transaction** failure.
- Duplicate event skipped by idempotency guard: not necessarily an error; may be **properly handled duplicate delivery**.

Never assume a consumer "business-rejected" a message merely because it landed in a DLQ; DLQs also receive deserialization errors, exhausted retries, dependency outages, and poison pills. Tests must inspect **reason codes/headers/DLQ metadata** alongside downstream state.

### 8.2. Testing a Valid Business Rejection

~~~text
Given real broker and consumer are running
  And event E has a unique eventId and valid schema
  And business state does not qualify for processing
When publishing E and awaiting consumer completion by correlation ID
Then event parses cleanly
  And business outcome = REJECTED with structured reason
  And zero unintended payments exist
  And event is acked/retried/DLQ'd per published policy
~~~

A `REJECTED` event must not be confused with a Kafka timeout. Asserting only "no payment row after 100 ms" is an **unbounded negative assertion** insufficient to prove rejection: the consumer may simply be slow or haven't polled yet.

### 8.3. Consumer Timeout Does Not Mean Business Failure

When waiting for a payment row times out:

- The producer might not have published because the outbox stalled.
- The broker holds the message while the consumer has not polled.
- The consumer polled yet threw a deserialization error.
- The consumer is retrying a dependency.
- The consumer committed to another database or the probe queried the wrong key.
- Or business rules actually rejected it.

Use event IDs and traces/correlation to identify the **last observed milestone**, rather than inventing `BUSINESS_REJECTED` from a test-runner timeout.

## 9. Database/Transactions: Final Evidence Is Not a Java Return Value

A coordinator might execute:

~~~text
1. Receive HTTP reply eligible=true from provider.
2. Build OrderReceipt in memory.
3. Write orders.
4. Write outbox.
5. COMMIT transaction.
~~~

If a test checks only `OrderReceipt` at step 2, it has not verified step 5. With Spring proxy-based `@Transactional`, commit can still fail after the method body returns; with WebFlux/R2DBC, subscription and transaction completion also depend on Reactor Context.

### 9.1. Durable-State Oracle

~~~sql
select count(*)
from orders
where request_key = :requestKey;

select count(*)
from outbox_events
where request_key = :requestKey;
~~~

These queries must run **after** the commit/rollback decision boundary on an appropriate observing connection/transaction. If the JUnit test itself is wrapped in `@Transactional` sharing the persistence context, the query can read **uncommitted** rows before rolling back at test end. When proving commits, avoid wrapping the whole scenario in a test-managed transaction if it alters the commit behavior under test.

### 9.2. Same Row Count = 0, Different Causes

| Scenario | API Mapping | DB Result | Conclusion |
|---|---|---|---|
| Provider returns valid `eligible=false` | `422 OUT_OF_STOCK` | 0 orders/outbox | Valid business rejection |
| TCP/response transport error | `503 DEPENDENCY_UNAVAILABLE` | 0 orders/outbox | No reliable provider decision |
| Complete HTTP 503 | `503 DEPENDENCY_UNAVAILABLE` | 0 orders/outbox | Upstream reported unavailable via HTTP |
| HTTP 200 bad JSON | `502 UPSTREAM_BAD_RESPONSE` | 0 orders/outbox | Invalid contract |
| Provider `eligible=true`, writer SQL fails | `500/409` per contract | 0 orders/outbox if rolled back | Local persistence failure |
| Provider `eligible=true`, writer commits | `201` | 1 order + 1 outbox | Business success and local durability |

**You cannot distinguish these scenarios by row count alone.** You need API error codes or typed results, HTTP/protocol observations, and SQL probes together.

### 9.3. Remote Side Effects Are Outside the PostgreSQL Transaction

In `POST /payments`, the provider may commit a charge before the client times out. Rolling back `orders` in the application never rolls back the remote payment. To know the true state, use **provider queries by idempotency key, callbacks/webhooks, or reconciliation**. No assertion inside local PostgreSQL can prove a remote payment did not happen.

## 10. Designing an Observation-Point Selection Table Before Writing Tests

Before each scenario, fill out a brief table:

| Question | Example Decision |
|---|---|
| **Which boundary fails?** | TCP connect, HTTP status, JSON schema, business decision, DB commit |
| **Where is fault injection?** | HTTP stub socket, structured response, SQL constraint |
| **Where are signals captured directly?** | RecordedRequest, status/body, exception/cause, SQL probe |
| **What is the observable termination point?** | Publisher terminal signal, HTTP exchange, transaction commit, consumer ack |
| **Which business outcomes must be separated?** | OUT_OF_STOCK vs DEPENDENCY_UNAVAILABLE vs BAD_RESPONSE |
| **Are there cross-system side effects?** | Local order/outbox or remote payment |
| **How is data isolated?** | Per-test requestKey, sku, eventId, isolated schema/container |
| **Which timeouts belong to system vs. test?** | HTTP read deadline vs. StepVerifier/JUnit timeout |

Rule: **an observation set that cannot refute a buggy implementation is insufficient**. Asserting only HTTP `503` cannot refute a buggy implementation returning `503` for `OUT_OF_STOCK`.

## 11. Preparing HTTP and Real-Database Integration Tests

The following examples use a **Spring MVC** application calling an HTTP provider via `WebClient` and writing PostgreSQL via Spring JDBC. They illustrate **design patterns**, not claims that application code/migrations already exist in a given repository. To run the snippets, supply a Spring Boot app, component scanning, migrations, beans, and matching dependencies.

### 11.1. Environment Scope

- Java 17+, Spring Boot 3.1+ if using `@ServiceConnection`.
- Spring Boot Web MVC, WebClient/Reactor Netty, Spring JDBC, JUnit Jupiter, AssertJ, Jackson.
- MockWebServer for the HTTP provider stub over **real TCP sockets**, requiring no Docker for the client portion.
- PostgreSQL Testcontainers for real orders/outbox state, requiring a Docker daemon reachable from the JUnit process.
- Kafka is omitted from this API–DB example; Kafka/consumer flows have their own suite.
- Do not put `@Transactional` on the JUnit class/method when reading data after service commits.

Illustrative Gradle Groovy DSL:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'io.projectreactor:reactor-test'
    testImplementation 'com.squareup.okhttp3:mockwebserver'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:postgresql'
    testRuntimeOnly 'org.postgresql:postgresql'
}
~~~

The MockWebServer examples use API 4.x (`okhttp3.mockwebserver`). Other major versions may differ in packages, constructors, or fault APIs. Align dependency versions via your project BOM/dependency management; never mix incompatible major versions.

### 11.2. Schema with Isolation Keys

~~~sql
create table test_orders (
    id uuid primary key,
    request_key varchar(120) not null unique,
    sku varchar(100) not null,
    quantity integer not null check (quantity > 0)
);

create table test_outbox (
    id uuid primary key,
    order_id uuid not null references test_orders(id),
    request_key varchar(120) not null,
    event_type varchar(80) not null
);

create index idx_test_outbox_request
    on test_outbox(request_key);
~~~

A per-test `request_key` lets queries isolate the exact data under test. Two tables suffice to illustrate order/outbox atomicity; production systems may add inventory, customer, FKs, outbox payloads/versions/createdAt, and more. Seed those fixtures properly instead of dropping constraints to make tests pass easily.

### 11.3. PostgreSQL Container Managed by Spring TestContext

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class PgProtocolITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

When Spring Boot and `spring-boot-testcontainers` support connection details, Spring wires JDBC URL, mapped port, and credentials from the PostgreSQL container automatically. Before Spring Boot 3.1, `@ServiceConnection` did not exist; use `@DynamicPropertySource` with appropriate Testcontainers lifecycles. Either way, run a smoke query through the **application's DataSource**, not just checking the container started.

## 12. HTTP Client Returning Typed Results Instead of Inferring Business State from Exceptions

### 12.1. DTO Capable of Detecting Missing Fields

~~~java
import java.util.Set;

record EligibilityReply(
    String sku,
    Boolean eligible,
    String reason
) {}

final class BadProviderContractException extends RuntimeException {
    BadProviderContractException(String message, Throwable cause) {
        super(message, cause);
    }
    BadProviderContractException(String message) {
        super(message);
    }
}

final class ProviderHttpFailure extends RuntimeException {
    private final int status;
    ProviderHttpFailure(int status, Throwable cause) {
        super("Provider returned HTTP " + status, cause);
        this.status = status;
    }
    int status() { return status; }
}

final class ProviderTransportFailure extends RuntimeException {
    ProviderTransportFailure(String message, Throwable cause) {
        super(message, cause);
    }
}

final class OrderBusinessRejected extends RuntimeException {
    private final String code;
    OrderBusinessRejected(String code) {
        super("Business decision rejected: " + code);
        this.code = code;
    }
    String code() { return code; }
}
~~~

Using `Boolean` instead of primitive `boolean` ensures missing `eligible` in JSON becomes `null` and fails validation. Still verify whether your Jackson setup permits coercion or unknown fields; for fields with sensitive presence rules, write dedicated tests for absent fields and explicit nulls.

### 12.2. Gateway Attaching Errors to Their Exact Layer

~~~java
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.TimeoutException;

import org.springframework.core.codec.DecodingException;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

public final class FulfillmentGateway {
    private static final Set<String> DENIALS =
        Set.of("OUT_OF_STOCK", "REGION_NOT_SUPPORTED");

    private final WebClient client;

    public FulfillmentGateway(WebClient client) {
        this.client = client;
    }

    public Mono<EligibilityReply> check(
            String sku, int quantity, String correlationId) {
        return client.get()
            .uri(uri -> uri.path("/eligibility/{sku}")
                .queryParam("quantity", quantity)
                .build(sku))
            .header("X-Correlation-Id", correlationId)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .bodyToMono(EligibilityReply.class)
            .switchIfEmpty(Mono.error(
                new BadProviderContractException("Empty body")))
            .map(reply -> validate(sku, reply))
            // Illustrative overall outbound operation deadline.
            .timeout(Duration.ofSeconds(2))
            .onErrorMap(
                WebClientResponseException.class,
                e -> new ProviderHttpFailure(
                    e.getStatusCode().value(), e))
            .onErrorMap(
                WebClientRequestException.class,
                e -> new ProviderTransportFailure(
                    "HTTP transport exchange failed", e))
            .onErrorMap(
                TimeoutException.class,
                e -> new ProviderTransportFailure(
                    "Provider response deadline expired", e))
            .onErrorMap(
                DecodingException.class,
                e -> new BadProviderContractException(
                    "Provider payload cannot be decoded", e));
    }

    private static EligibilityReply validate(
            String expectedSku, EligibilityReply value) {
        if (value == null ||
            !expectedSku.equals(value.sku()) ||
            value.eligible() == null) {
            throw new BadProviderContractException(
                "Missing or mismatched eligibility fields");
        }

        if (!value.eligible() &&
            (value.reason() == null ||
             !DENIALS.contains(value.reason()))) {
            throw new BadProviderContractException(
                "Unrecognized business denial code");
        }
        return value;
    }
}
~~~

**Design point:** only when `bodyToMono` reads/decodes a response and `validate` passes does the service have a **business decision**. `eligible=false` throws no transport exception; `HTTP 503` wraps into `ProviderHttpFailure`; TCP/read errors wrap into `ProviderTransportFailure`; JSON/semantic errors become `BadProviderContractException`.

This is a **simplified policy to teach layering**, not a universal classifier across every client/version. Truncated responses can surface as request/transport exceptions or codec errors depending on framing; inspect underlying causes in dedicated tests. `ProviderHttpFailure` preserves HTTP status so production mapping can distinguish `404/429/5xx` per contract rather than turning **every** provider 4xx into `503`.

### 12.3. Separating Codec Errors from Business Rejections

~~~json
{"sku":"BOOK-73","eligible":false,"reason":"OUT_OF_STOCK"}
~~~

Valid JSON, valid schema, business result `DENIED`.

~~~json
{"sku":"BOOK-73","eligible":null,"reason":"OUT_OF_STOCK"}
~~~

Parsing succeeds, yet **contract validation** fails. Never treat `null` as `false`.

~~~json
{"sku":"BOOK-73","eligible":false,"reason":"???"}
~~~

An **unknown business code/contract version** error in this model, not out-of-stock. Versioned event/protocol systems might allow unknown codes under their own policy; tests must reflect that contract.

### 12.4. Configuring WebClient with Transport Timeouts

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

static WebClient eligibilityClient(String baseUrl) {
    HttpClient http = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
        .responseTimeout(Duration.ofMillis(800));

    return WebClient.builder()
        .baseUrl(baseUrl)
        .clientConnector(new ReactorClientHttpConnector(http))
        .build();
}
~~~

Place `eligibilityClient` in an appropriate configuration/factory class. `500 ms` connect, `800 ms` response, and `2 s` gateway total timeout **are illustrative figures**, not production SLAs. Testing real connect timeouts requires a fresh connection with fault injection during TCP connect; MockWebServer accepting a socket and delaying the body is not a connect timeout.

### 12.5. Reactor Publishers Need a Subscriber

~~~java
Mono<EligibilityReply> result =
    gateway.check("BOOK-73", 2, "it-corr");

// Insufficient to claim a request was sent:
assertThat(result).isNotNull();

// StepVerifier subscribes and observes the terminal signal:
StepVerifier.create(result)
    .assertNext(reply -> {
        assertThat(reply.eligible()).isFalse();
        assertThat(reply.reason()).isEqualTo("OUT_OF_STOCK");
    })
    .verifyComplete();
~~~

Tests require matching JUnit/AssertJ/Reactor Test imports. `StepVerifier` observes the business reply, yet **does not prove** local order transactions ran—that belongs to the API–DB test oracle below.

## 13. MockWebServer: Observing HTTP Requests Over Real Sockets

MockWebServer (4.x API, `okhttp3.mockwebserver`) runs a real HTTP socket server, recording requests and returning scripted responses or faults. It tests HTTP client communication against a **provider stub**, not compatibility with the real production provider or full HTTPS/TLS paths.

~~~java
import java.io.IOException;

import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class FulfillmentGatewayHttpIT {
    private MockWebServer server;
    private FulfillmentGateway gateway;

    @BeforeEach
    void setup() throws IOException {
        server = new MockWebServer();
        server.start(); // OS picks ephemeral port.
        gateway = new FulfillmentGateway(
            eligibilityClient(server.url("/").toString()));
    }

    @AfterEach
    void teardown() throws IOException {
        server.shutdown();
    }

    // @Test methods using server and gateway follow below.
}
~~~

`eligibilityClient` is the factory method from Section 12.4, placed where tests can call it; in production Spring wiring, define a configuration bean with the same logic. Using `@BeforeEach`/`@AfterEach` gives each gateway test a clean response queue with no Docker needed at this tier.

### 13.1. Case A: Valid Business Rejection

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

@Test
void businessRejectedIsValidProtocolReply() throws Exception {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("""
            {"sku":"BOOK-73","eligible":false,
             "reason":"OUT_OF_STOCK"}
            """));

    StepVerifier.create(
            gateway.check("BOOK-73", 2, "it-business"))
        .assertNext(reply -> {
            assertThat(reply.eligible()).isFalse();
            assertThat(reply.reason()).isEqualTo("OUT_OF_STOCK");
        })
        .verifyComplete();

    RecordedRequest sent =
        server.takeRequest(2, TimeUnit.SECONDS);
    assertThat(sent).isNotNull();
    assertThat(sent.getMethod()).isEqualTo("GET");
    assertThat(sent.getPath())
        .isEqualTo("/eligibility/BOOK-73?quantity=2");
    assertThat(sent.getHeader("X-Correlation-Id"))
        .isEqualTo("it-business");
}
~~~

**Evidence:** stub really received GET with the right path/header and returned HTTP `200` with a valid body; gateway completed with typed reply `eligible=false`. Zero HTTP transport exceptions occurred. This is a **business rejection**, not a dependency outage.

### 13.2. Case B: HTTP 503 — Response Received, No Business Decision

~~~java
@Test
void provider503IsHttpFailureNotBusinessDenial() {
    server.enqueue(new MockResponse()
        .setResponseCode(503)
        .setHeader("Content-Type", "application/problem+json")
        .setBody("""
            {"title":"Service unavailable","status":503}
            """));

    StepVerifier.create(
            gateway.check("BOOK-73", 2, "it-http503"))
        .expectErrorSatisfies(error -> {
            assertThat(error)
                .isInstanceOf(ProviderHttpFailure.class);
            assertThat(((ProviderHttpFailure) error).status())
                .isEqualTo(503);
        })
        .verify(Duration.ofSeconds(4));
}
~~~

HTTP `503` here is a **remote/protocol error status**, not a TCP timeout; the client has an explicit status to classify. If the app retries, retry policies should inspect status and remaining deadline, never grep `"timeout"` in exception messages.

### 13.3. Case C: Complete JSON with Invalid Business Field

~~~java
@Test
void unknownDenialCodeIsContractViolation() {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("""
            {"sku":"BOOK-73","eligible":false,
             "reason":"UNRECOGNIZED"}
            """));

    StepVerifier.create(
            gateway.check("BOOK-73", 2, "it-bad-code"))
        .expectError(BadProviderContractException.class)
        .verify(Duration.ofSeconds(4));
}
~~~

This test intentionally uses **parseable** JSON that violates the business vocabulary. It is neither labeled `OUT_OF_STOCK` nor reported as a transport timeout.

## 14. Fault Injection: Break Only the Layer Under Test

### 14.1. Delay Headers: Server Saw Request, Client Misses Response Deadline

~~~java
@Test
void responseDelayFailsBeforeBusinessDecision() throws Exception {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeadersDelay(4, TimeUnit.SECONDS)
        .setHeader("Content-Type", "application/json")
        .setBody("""
            {"sku":"BOOK-73","eligible":false,
             "reason":"OUT_OF_STOCK"}
            """));

    StepVerifier.create(
            gateway.check("BOOK-73", 2, "it-delayed"))
        .expectError(ProviderTransportFailure.class)
        .verify(Duration.ofSeconds(5));

    assertThat(server.takeRequest(2, TimeUnit.SECONDS))
        .isNotNull();
}
~~~

The server **saw the request**; the test delayed status/headers, not TCP connect. Because the gateway has both response read timeout and overall deadline, the trigger may be socket read timeout or `Mono.timeout` depending on timing/configuration. If a test specifically proves **Netty `responseTimeout`** rather than overall deadline, space timeouts apart, check root cause/metrics, and control event-loop scheduling. Here the oracle simply requires: no valid decision, never report `OUT_OF_STOCK`.

### 14.2. Disconnect Mid-Body: HTTP `200` Does Not Mean Full Body Arrived

~~~java
import okhttp3.mockwebserver.SocketPolicy;

@Test
void partialBodyNeverBecomesBusinessDecision() {
    String body =
        "{\"sku\":\"BOOK-73\",\"eligible\":false," +
        "\"reason\":\"OUT_OF_STOCK\",\"padding\":\"" +
        "x".repeat(1000) + "\"}";

    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody(body)
        .setSocketPolicy(
            SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY));

    StepVerifier.create(
            gateway.check("BOOK-73", 2, "it-partial"))
        .expectErrorSatisfies(error -> {
            assertThat(error).isNotNull();
            assertThat(error)
                .isNotInstanceOf(OrderBusinessRejected.class);
            // Depending on codec/version: premature-close network
            // or decoding error, never a business result.
        })
        .verify(Duration.ofSeconds(5));
}
~~~

This snippet uses MockWebServer 4.x; the long body and mid-body disconnect aim to produce a response **incomplete per framing**. If an HTTP client/server framework buffers or handles framing differently, tune the fault setup so the server **genuinely sends fewer bytes than framed**, and verify the socket/root cause. Never claim every `socket close` is an error, as HTTP/1.1 allows closing to delimit bodies under certain framing modes.

### 14.3. Malformed JSON: Codec Failure Differs from Transport

~~~java
@Test
void malformedJsonDoesNotBecomeBusinessRejection() {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody(
            "{\"sku\":\"BOOK-73\",\"eligible\":"));

    StepVerifier.create(
            gateway.check("BOOK-73", 2, "it-malformed"))
        .expectError(BadProviderContractException.class)
        .verify(Duration.ofSeconds(5));
}
~~~

Here the HTTP body finished cleanly yet JSON cannot parse. The gateway reports a **bad provider contract**, not that the provider decided out-of-stock.

### 14.4. HTTP `503` Differs from Connection Refused and Timeout

~~~java
@Test
void server503IsNotTcpConnectionTimeout() {
    server.enqueue(new MockResponse()
        .setResponseCode(503)
        .setBody("Service unavailable"));

    StepVerifier.create(
            gateway.check("BOOK-73", 2, "it-503"))
        .expectErrorSatisfies(error -> {
            assertThat(error).isInstanceOf(
                ProviderHttpFailure.class);
            assertThat(((ProviderHttpFailure) error).status())
                .isEqualTo(503);
        })
        .verify(Duration.ofSeconds(5));
}
~~~

A server returning `HTTP 503` means the client talked to an HTTP endpoint/proxy. If an unbound port returns `Connection refused`, there is no `ProviderHttpFailure(503)`. In the public API contract, both may yield a **client-facing 503**, yet **diagnostic categories** must separate status-based unavailability from transport unavailability.

### 14.5. Fault Injection → Oracle Mapping Table

| Fault Injection | What Is Proven When It Fails Properly | What Cannot Be Claimed |
|---|---|---|
| Stub returns `200/eligible=false` | Valid typed reply, no error signal | Provider outage |
| Stub returns `503` | HTTP status received, typed HTTP failure | TCP connect timeout |
| Long `setHeadersDelay` | Stub received request, client timed out response/deadline | DNS/TCP error |
| `DISCONNECT_DURING_RESPONSE_BODY` | Decoder/transport reports error, no DTO emitted | Business rejection |
| Syntactically invalid JSON | Codec fails after HTTP response | Network outage |
| Missing required field | Contract validation fails | Provider decided to reject |
| Closed localhost port | TCP refused | Connect timeout elapsed |
| Controlled SYN blackhole | Connect phase timed out on fresh connection | HTTP 504 |
| DB constraint violation | Transaction rollback/SQL error | Provider transport error |

**Fault injection rule:** vary **one layer at a time**, keeping other layers stable so you know what the test verifies. A test combining bad JSON, a slow server, and an unreachable DB can FAIL anywhere without telling you which oracle broke.

## 15. Routing HTTP Results Through Services and PostgreSQL Transactions

To test business mapping and side effects, the sample app uses three beans:

1. `FulfillmentGateway` talks to the real HTTP stub, returning `Mono<EligibilityReply>` or a typed error.
2. `OrderCoordinator` blocks inside the Spring MVC request thread awaiting the gateway; business rejections never invoke the writer.
3. `OrderWriter`, a separate Spring bean with `@Transactional`, writes order and outbox inside **the same database transaction**.

### 15.1. Writer Bean Committing Order and Outbox Atomically

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderWriter {
    private final JdbcTemplate jdbc;

    public OrderWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public UUID create(
            String requestKey, String sku, int quantity) {
        UUID orderId = UUID.randomUUID();

        jdbc.update(
            "insert into test_orders(" +
            "id, request_key, sku, quantity) " +
            "values (?, ?, ?, ?)",
            orderId, requestKey, sku, quantity);

        jdbc.update(
            "insert into test_outbox(" +
            "id, order_id, request_key, event_type) " +
            "values (?, ?, ?, ?)",
            UUID.randomUUID(), orderId,
            requestKey, "OrderCreated");

        return orderId;
    }
}
~~~

This illustrative code pairs with Section 11.2's schema. `OrderWriter` must be Spring-injected **via proxy**, never instantiated with `new OrderWriter(...)`. If the outbox insert fails, the transaction must roll back the order insert. Never annotate outbox writes with `REQUIRES_NEW` just to "always log events": the outbox could commit while the order never did, emitting an event for a non-existent order.

### 15.2. Coordinator Separating Business Decisions from Dependency Errors

~~~java
import java.time.Duration;
import java.util.UUID;
import org.springframework.stereotype.Service;

record CreateOrderCommand(
    String requestKey, String sku, int quantity
) {}

@Service
public class OrderCoordinator {
    private final FulfillmentGateway gateway;
    private final OrderWriter writer;

    public OrderCoordinator(
            FulfillmentGateway gateway, OrderWriter writer) {
        this.gateway = gateway;
        this.writer = writer;
    }

    public UUID place(CreateOrderCommand request) {
        if (request.requestKey() == null ||
            request.requestKey().isBlank() ||
            request.sku() == null ||
            request.sku().isBlank() ||
            request.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Invalid create-order request");
        }

        // Runs on Spring MVC worker thread (blocking stack).
        // DO NOT copy block() onto a WebFlux Netty event-loop.
        EligibilityReply reply =
            gateway.check(
                request.sku(),
                request.quantity(),
                request.requestKey()
            ).block(Duration.ofSeconds(3));

        if (reply == null) {
            throw new BadProviderContractException(
                "No eligibility reply");
        }
        if (!reply.eligible()) {
            throw new OrderBusinessRejected(reply.reason());
        }
        return writer.create(
            request.requestKey(),
            request.sku(),
            request.quantity());
    }
}
~~~

Points to notice:

- `OrderBusinessRejected` is thrown **only after** receiving a complete valid response with `eligible=false`.
- `ProviderTransportFailure`, `ProviderHttpFailure`, and `BadProviderContractException` pass through the coordinator with their distinct identities, never disguised as `OUT_OF_STOCK`.
- `writer.create` runs only when the provider approves.
- Outbound HTTP finishes **before opening the writer transaction**, avoiding holding JDBC connections/locks while waiting on external services.
- `block(Duration)` fits only this blocking Spring MVC example; in WebFlux, compose `Mono` with reactive transactions/R2DBC for end-to-end non-blocking flows.

### 15.3. Controller and Structured Error Mapping

~~~java
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record OrderCreated(UUID orderId) {}

@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderCoordinator coordinator;

    OrderController(OrderCoordinator coordinator) {
        this.coordinator = coordinator;
    }

    @PostMapping
    ResponseEntity<OrderCreated> create(
            @RequestBody CreateOrderCommand body) {
        UUID id = coordinator.place(body);
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new OrderCreated(id));
    }
}

@RestControllerAdvice
class OrderErrorMapping {
    @ExceptionHandler(OrderBusinessRejected.class)
    @ResponseStatus(HttpStatus.UNPROCESSABLE_ENTITY)
    Map<String, String> rejected(OrderBusinessRejected error) {
        return Map.of(
            "category", "BUSINESS_REJECTED",
            "code", error.code());
    }

    @ExceptionHandler({
        ProviderTransportFailure.class,
        ProviderHttpFailure.class
    })
    @ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
    Map<String, String> unavailable(RuntimeException error) {
        return Map.of(
            "category", "DEPENDENCY_FAILURE",
            "code", "FULFILLMENT_UNAVAILABLE");
    }

    @ExceptionHandler(BadProviderContractException.class)
    @ResponseStatus(HttpStatus.BAD_GATEWAY)
    Map<String, String> badProviderContract(
            BadProviderContractException error) {
        return Map.of(
            "category", "CONTRACT_FAILURE",
            "code", "BAD_FULFILLMENT_RESPONSE");
    }
}
~~~

Real applications should also enforce `@Valid`/Bean Validation and input error mapping per contract; this example focuses on outbound error layering. In particular, `ProviderHttpFailure` carries the HTTP status, so production mapping can distinguish provider 404/409/429/5xx instead of collapsing all into client-facing `503`. The status table here was chosen **to keep classification clear in the lesson**.

### 15.4. Why Not Collapse Everything Into `503`?

If business denial `OUT_OF_STOCK` also returned `503`, clients might retry a request guaranteed to remain out of stock, adding load. If transport timeouts returned `422 OUT_OF_STOCK`, users would falsely be told the item is out of stock. If broken JSON contracts became `200 eligible=false`, operations would miss a widespread integration outage.

Error responses exposing stable **categories** and **codes** let consumers decide retries, UI messaging, and alerts accurately. Separate internal logs must still capture root causes to tell HTTP 503 apart from TCP timeouts without exposing raw socket stack traces to users.

## 16. Spring TestContext: Wiring the HTTP Stub into the Real Application

To run tests through controller, service, and transaction layers, keep `FulfillmentGateway` as a real Spring-injected bean. Replace only the **remote provider** with an HTTP stub; never replace the gateway with a Mockito mock returning `EligibilityReply` directly.

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import okhttp3.mockwebserver.MockWebServer;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

@TestConfiguration(proxyBeanMethods = false)
class FulfillmentStubITConfig {

    @Bean(initMethod = "start", destroyMethod = "shutdown")
    MockWebServer fulfillmentStub() {
        return new MockWebServer();
    }

    @Bean
    FulfillmentGateway fulfillmentGateway(MockWebServer stub) {
        HttpClient netty = HttpClient.create()
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
            .responseTimeout(Duration.ofMillis(800));

        WebClient client = WebClient.builder()
            .baseUrl(stub.url("/").toString())
            .clientConnector(new ReactorClientHttpConnector(netty))
            .build();

        return new FulfillmentGateway(client);
    }
}
~~~

Because `MockWebServer` is a Spring bean managed by `ApplicationContext` init/destroy hooks, it starts before the gateway bean calls `stub.url(...)` and shuts down when the context closes. If production code already defines a `FulfillmentGateway` bean, override the **base URL** via test property or use `@Primary`/qualifiers/conditional config intentionally so two beans never clash; never depend on accidental component-scan ordering.

**Never share the same response queue across parallel tests.** The example below runs sequentially in its class so each scenario enqueues one response, sends one request, and consumes it. When multiple classes reuse a Spring context/server, design explicit stub isolation instead of relying solely on `@Execution(SAME_THREAD)` on one class.

## 17. JUnit: A Suite Proving Both Error Paths and Side Effects

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import java.util.UUID;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;

@Execution(ExecutionMode.SAME_THREAD)
@SpringBootTest
@AutoConfigureMockMvc
@Import({PgProtocolITConfig.class, FulfillmentStubITConfig.class})
class OrderProtocolBoundaryIT {

    @Autowired MockMvc mvc;
    @Autowired MockWebServer provider;
    @Autowired JdbcTemplate jdbc;

    private String requestKey;

    @BeforeEach
    void newOwnerKey() {
        requestKey = "it-proto-" + UUID.randomUUID();
    }

    @AfterEach
    void cleanupOwnRows() {
        if (requestKey == null) return;
        jdbc.update(
            "delete from test_outbox where request_key = ?",
            requestKey);
        jdbc.update(
            "delete from test_orders where request_key = ?",
            requestKey);
    }

    private long orders() {
        return jdbc.queryForObject(
            "select count(*) from test_orders where request_key = ?",
            Long.class, requestKey);
    }

    private long outbox() {
        return jdbc.queryForObject(
            "select count(*) from test_outbox where request_key = ?",
            Long.class, requestKey);
    }

    private void sendAndAssert(int statusCode, String category,
            String code) throws Exception {
        String body = """
            {"requestKey":"%s","sku":"BOOK-73","quantity":2}
            """.formatted(requestKey);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().is(statusCode))
            .andExpect(jsonPath("$.category").value(category))
            .andExpect(jsonPath("$.code").value(code));
    }

    private void assertProviderSawExpectedRequest()
            throws Exception {
        RecordedRequest req =
            provider.takeRequest(2, TimeUnit.SECONDS);
        assertThat(req).isNotNull();
        assertThat(req.getMethod()).isEqualTo("GET");
        assertThat(req.getPath())
            .isEqualTo("/eligibility/BOOK-73?quantity=2");
        assertThat(req.getHeader("X-Correlation-Id"))
            .isEqualTo(requestKey);
    }

    @Test
    void businessDenialMapsTo422NotInfrastructure503()
            throws Exception {
        provider.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody("""
                {"sku":"BOOK-73","eligible":false,
                 "reason":"OUT_OF_STOCK"}
                """));

        sendAndAssert(
            422, "BUSINESS_REJECTED", "OUT_OF_STOCK");

        assertProviderSawExpectedRequest();
        assertThat(orders()).isZero();
        assertThat(outbox()).isZero();
    }

    @Test
    void provider503MapsToDependencyFailureNotOutOfStock()
            throws Exception {
        provider.enqueue(new MockResponse()
            .setResponseCode(503)
            .setHeader("Content-Type", "application/problem+json")
            .setBody("""
                {"title":"Service unavailable","status":503}
                """));

        sendAndAssert(
            503, "DEPENDENCY_FAILURE", "FULFILLMENT_UNAVAILABLE");

        assertProviderSawExpectedRequest();
        assertThat(orders()).isZero();
        assertThat(outbox()).isZero();
    }

    @Test
    void invalidPayloadMapsTo502NotBusinessRejection()
            throws Exception {
        provider.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody("""
                {"sku":"BOOK-73","eligible":null,
                 "reason":"OUT_OF_STOCK"}
                """));

        sendAndAssert(
            502, "CONTRACT_FAILURE", "BAD_FULFILLMENT_RESPONSE");

        assertProviderSawExpectedRequest();
        assertThat(orders()).isZero();
        assertThat(outbox()).isZero();
    }

    @Test
    void approvedRequestCommitsExactlyOneOrderAndOutbox()
            throws Exception {
        provider.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody("""
                {"sku":"BOOK-73","eligible":true,"reason":"OK"}
                """));

        String body = """
            {"requestKey":"%s","sku":"BOOK-73","quantity":2}
            """.formatted(requestKey);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.orderId").isNotEmpty());

        assertProviderSawExpectedRequest();
        assertThat(orders()).isEqualTo(1);
        assertThat(outbox()).isEqualTo(1);
    }
}
~~~

### 17.1. What This Test Actually Verifies

| Case | Real Outbound HTTP | Controller Outcome | Committed Orders | Committed Outbox |
|---|---|---|---:|---:|
| `eligible=false` | `200` and valid JSON | `422 BUSINESS_REJECTED / OUT_OF_STOCK` | 0 | 0 |
| Provider `503` | `503` with HTTP status | `503 DEPENDENCY_FAILURE` | 0 | 0 |
| `eligible=null` | `200` parseable JSON violating contract | `502 CONTRACT_FAILURE` | 0 | 0 |
| `eligible=true` | `200` and valid JSON | `201` | 1 | 1 |

Looking solely at orders/outbox columns, the three failure cases look identical. **Failure classification** comes from simultaneously observing the outbound request, provider response, gateway type, and API category/code. SQL probes add proof that failure paths **did not falsely commit** local rows.

### 17.2. Limitations of the Illustrative Suite

- Schema and Spring Boot app must actually exist; snippets do not create migrations or main applications.
- This example does not test TLS, DNS, or SYN blackholes; a localhost HTTP stub does not prove those phases.
- `@AutoConfigureMockMvc` uses in-process Spring MVC and **does not** open a real inbound HTTP socket; outbound `WebClient` still uses real sockets to MockWebServer. To test inbound HTTP networking, use `@SpringBootTest(webEnvironment = RANDOM_PORT)` and an HTTP client.
- This example does not test Spring transaction rollback on a **SQL error after an insert**: add a separate fault case failing the outbox/constraint write and query post-rollback.
- Kafka broker/consumer is outside scope here; committed outbox rows do not prove events were published.
- `@Execution(SAME_THREAD)` on one class does not lock other test classes sharing the context or async tasks; manage queue ownership and Spring TestContext caching across the suite.

### 17.3. Adding an HTTP Response Timeout Case at the API Layer

An additional test can enqueue `MockResponse.setHeadersDelay(4, SECONDS)`, assert the API returns `503 DEPENDENCY_FAILURE`, and verify zero order/outbox rows. That proves **no valid provider decision arrived** and the local writer stayed idle. Yet API status `503` alone still **cannot distinguish** response timeout from upstream HTTP 503; verify the gateway exception category, stub timing/recorded request, and root cause from the exact phase.

### 17.4. Adding a SQL Rollback Case After Approval

Inject a controlled failure during the outbox write after inserting `test_orders`—for example, a fault/constraint violation inside the **real transaction**—and assert `orders() == 0 && outbox() == 0` before cleanup. That tests **transactional atomicity**, unlike the three cases where the writer never ran.

If JUnit opens an outer transaction, queries on the same persistence context see uncommitted rows; avoid claiming durability from assertions executed prior to commit or after cleanup.

## 18. Choosing Integration Levels: Fewer Components, Sufficient Evidence

A strong suite does not shove every test into a `@SpringBootTest` booting the entire system. Choose by **the question you need answered**:

| Level | Real Components | Valid Stub / Double | Primary Oracle |
|---|---|---|---|
| Mapping unit | Exception → typed error mapper | No HTTP needed | Error category and code |
| HTTP socket IT | WebClient, Reactor Netty, MockWebServer | Provider logic | RecordedRequest, HTTP status, error signal/DTO |
| HTTP contract IT | Serializer/deserializer + contract fixtures | Provider sandbox or contract stub | Field presence, schema, business decision |
| API–DB IT | MVC/WebFlux, service, JDBC/R2DBC, PostgreSQL Testcontainers | HTTP provider stub | API category/code + committed rows |
| gRPC integration | Generated stub, gRPC server, status/trailers | Server handler per target | gRPC status + typed business reply |
| Messaging IT | Testcontainers broker, consumer, downstream DB | Upstream producer if not under test | EventId + decode outcome + committed effect |
| End-to-end | Multiple real services | Minimal stubs per environment | Cross-service business state |

**Warning:** socket-backed `MockWebServer` is still **consumer-side HTTP integration**: provider business logic is faked. A `gRPC in-process server` verifies gRPC dispatch/serialization without proving real TCP/TLS. A Kafka producer test with a mock consumer never proves downstream commits.

### 18.1. Minimal Oracle Sets by Scenario

**Scenario A — business denial over HTTP:** RecordedRequest + complete HTTP response + `eligible=false`/reason + API `422` mapping. Add DB probe if ensuring no order is created is part of the goal.

**Scenario B — transport timeout:** fault injection in the exact phase + typed transport failure/root cause + zero business decision. Add DB/remote state probes if proving zero side effects.

**Scenario C — contract violation:** HTTP payload parse/validation failure + typed contract failure + API `502` mapping. No need to test TCP SYN drops unless testing transport faults.

**Scenario D — order commit:** provider approves + API `201` + committed PostgreSQL order/outbox. Proving Kafka delivery requires a separate messaging test.

**Scenario E — Kafka business rejection:** broker/consumer decodes event + handler records valid business denial code + side effects/DLQ per policy; never infer rejection from missing DB rows after a few milliseconds.

### 18.2. How Do You Know Observation Points Are "Sufficient" Without Excess?

Imagine a buggy implementation:

- If you remove the DB/Redis probe and the test still PASSES when handlers create stray orders → missing persistence oracle.
- If changing status `422` to `503` leaves the test PASSING → missing business classification oracle.
- If converting JSON `eligible=null` into `false` leaves the test PASSING → missing field presence oracle.
- If charging the same payment twice leaves the test PASSING → missing remote idempotency oracle.
- If a fake Kafka producer returning success leaves the test PASSING → the test does not verify a real broker.

For each goal, add **the minimal set of observation points sufficient to make broken implementations FAIL**. This prevents brittle tests and avoids booting unrelated containers.

## 19. Retries, Idempotency, and Uncertain Outcomes

### 19.1. Distinguishing Retryable Failures from Business Refusals

| Outcome | Retry Immediately? | Why |
|---|---|---|
| Valid `eligible=false, OUT_OF_STOCK` | Usually **no** | Provider issued a business decision; immediate retry won't restock |
| HTTP 503 | Potentially, bounded | Availability error; honor deadlines and circuit breakers |
| HTTP 429 | Per `Retry-After`/policy | Avoid hammering beyond rate limits |
| Connect timeout | Potentially, if idempotent | No HTTP response received; side effects likely zero though verify |
| Response timeout after sending POST | **Never retry blindly** | Remote may have committed before losing the response |
| Schema-invalid JSON | Usually do not auto-retry | Contract break tends to repeat; alert provider |
| Business validation 422 | No | Requires fixing input/state, not waiting on network |
| DB serialization/deadlock | Retry transaction appropriately | Cap attempts; external side effects must be idempotent |

Never wrap an entire flow in a naive `retryWhen(Throwable.class)`. Retrying **API → HTTP provider → local DB → Kafka** without idempotency causes late failures to repeat earlier steps.

### 19.2. Timeline of a Remote POST That Committed While Client Lost Response

~~~mermaid
sequenceDiagram
    participant A as Application
    participant P as Remote Payment Service
    participant R as Remote DB
    A->>P: POST /charges; Idempotency-Key=K
    P->>R: COMMIT charge K
    R-->>P: Commit OK
    P--xA: Response lost due to socket reset
    Note over A: Outcome UNKNOWN, not DECLINED
    A->>P: GET /charges/by-key/K or retry same K
    P-->>A: Existing charge result
~~~

A local PostgreSQL rollback in Order Service **never** deletes a payment in Remote DB. Thus verification must query remote state by idempotency key/operation ID or use reconciliation events. Any design lacking query/reconciliation after a POST timeout carries business risk that must be assessed.

### 19.3. Integration Scenario for Idempotency

~~~gherkin
Scenario: Payment response is lost yet operation committed
  Given remote provider has no charge for key K
  When client sends POST payment with Idempotency-Key K
    And provider creates exactly one charge and commits
    And response drops before client decodes it
    And client reconciles or retries per contract with the same K
  Then remote has only one logical charge for K
    And request payloads across attempts match in meaning
    And local order/payment state reconciles with remote result
~~~

MockWebServer returning two identical responses does not prove remote idempotency. Verifying side effects requires a **stateful fake provider backed by a datastore** or a real observable sandbox/provider. HTTP request counts supplement attempt evidence only.

### 19.4. Bounded Retries and Total Deadlines

Example with WebClient/Reactor:

~~~java
// Policy pseudocode: isTransientFailure must be implemented explicitly.
Mono<EligibilityReply> result =
    gateway.check(sku, quantity, correlationId)
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(100))
                .filter(this::isTransientFailure)
        )
        .timeout(Duration.ofSeconds(3));
~~~

`Retry.backoff(2, ...)` allows at most two retries **after the initial attempt**. The outer deadline caps the whole operation. Because `gateway.check` in Section 12 already carries an inner `timeout(2s)`, that acts as a per-attempt timeout depending on how the retried subscription is constructed. Never blindly sum three attempts × two seconds while ignoring backoff. Tests should count requests received by the stub and verify the deadline/exception category when the budget runs out.

**Important:** `isTransientFailure` is illustrative policy logic that must be tailored per provider. Never retry `OrderBusinessRejected`, `BadProviderContractException`, or invalid inputs just because they are unchecked exceptions. For side-effecting POSTs, an idempotency contract is a prerequisite before enabling retries.

## 20. Observability: From One Request to Multi-Boundary Evidence

Illustrative trace:

~~~text
traceId=... correlationId=it-proto-...
OrderController POST /orders
  FulfillmentGateway GET /eligibility/BOOK-73
    poolAcquire=OK
    tcpConnect=OK
    httpStatus=200
    bodyDecode=OK
    businessDecision=REJECTED
    reason=OUT_OF_STOCK
  OrderWriter invoked=false
OrderController responseStatus=422
db.ordersCommitted=0
db.outboxCommitted=0
~~~

An infrastructure failure trace:

~~~text
traceId=... correlationId=it-proto-...
OrderController POST /orders
  FulfillmentGateway GET /eligibility/BOOK-73
    httpStatus=none
    terminalError=ProviderTransportFailure
    rootCause=ReadTimeoutException
  OrderWriter invoked=false
OrderController responseStatus=503
db.ordersCommitted=0
db.outboxCommitted=0
~~~

These fields are a **suggested log/trace schema**; Spring/WebClient do not emit fields like `businessDecision`, `db.ordersCommitted`, or `poolAcquire` unless instrumented. Never log an inferred phase as driver-verified. Without telemetry, tests assemble evidence directly from HTTP stubs, typed errors, and SQL probes.

### 20.1. Correlation ID vs. Idempotency ID vs. Event ID

| ID | Purpose | Where Stored for Tracking |
|---|---|---|
| `traceId` | Link spans across systems | Framework tracing context |
| `correlationId` | Track one business request/flow | HTTP headers, logs, outbox metadata |
| `requestKey` | Represent one submitted business intent | Unique constraint, API/logs |
| `idempotencyKey` | Deduplicate side effects at external dependencies | Remote provider records |
| `eventId` | Identify one logical event | Broker headers/payload, consumer dedup table |
| `orderId` | Identify domain aggregate | Orders DB, events, downstream projections |

Never collapse every ID into a single UUID without considering **lifetime and cardinality**. One order can emit multiple eventIds; one business request can send multiple outbound attempts sharing one idempotency key. Recording the right IDs aids debugging lost responses when remote side effects committed.

### 20.2. Increase Observability Without Leaking Sensitive Data

- Log HTTP **method, URL template, status, and duration** rather than tokens, PII-laden queries, or full payment payloads.
- Log controlled business reason codes; never log unfiltered free-form provider messages as trusted reasons.
- Never write raw `Authorization`, session cookies, access tokens, or private keys into CI test logs/artifacts.
- Record correlation without using personal data directly as cache keys, request keys, or trace metric labels.
- For provider requests carrying secrets, allowlist metadata and redact before saving diagnostics.

### 20.3. Never Use Exact Millisecond Comparisons as the Sole Oracle

"Timeout must happen at exactly 500 ms" flakes under schedulers, GC, TCP buffering, and CI load. Checks should verify:

1. Fault injection occurs in the targeted phase.
2. The system emits the right signal/root cause category.
3. No contradictory business outcome is emitted.
4. Execution finishes within a finite test deadline.
5. Zero unintended side effects remain afterward.

Measure precise elapsed-time distributions only in performance/resilience suites with statistical tooling and stable environments; never turn unit/integration correctness tests into ad-hoc benchmarks.

## 21. Why Can Transport Errors Get Mistaken for Business Errors in Real Code?

### 21.1. Anti-pattern: Catching Every Exception and Returning "Out of Stock"

~~~java
try {
    return gateway.check(sku, quantity, id).block();
} catch (Exception ignored) {
    return new EligibilityReply(
        sku, false, "OUT_OF_STOCK");
}
~~~

This turns DNS failures, HTTP 503s, malformed JSON, and programming bugs into **fake business rejections**. A test asserting only `orders == 0` PASSES. A proper test asserts distinct API categories/codes for `eligible=false` vs. provider timeout; if the app still returns `OUT_OF_STOCK` during an outage, the test MUST FAIL.

### 21.2. Anti-pattern: Treating Every HTTP 4xx as a Business Outcome

Provider HTTP `401/403` may indicate broken integration client credentials/permissions; `404` may mean a missing SKU or wrong route; `409/422` may carry structured business payloads. Never map all `4xx` responses to `INVALID_ORDER` unless the contract specifies it. With `retrieve()`, `WebClientResponseException` carries the status code so adapters can map strictly per provider docs.

### 21.3. Anti-pattern: Testing Enums/Results Without Testing the Network

~~~java
when(fulfillmentPort.check(...))
    .thenReturn(Mono.just(
        new EligibilityReply("BOOK-73", false, "OUT_OF_STOCK")));
~~~

This is a **mocked unit/slice test**, useful for controller mapping logic. Yet it does not verify WebClient URIs, timeouts, codecs, headers, or HTTP statuses. To prove transport/protocol behavior, use a socket-backed stub or provider integration—never label a Mockito-only test as "HTTP integration".

### 21.4. Anti-pattern: Marking Business Done Upon Producer Ack

If the Kafka broker accepted `PaymentRequested` yet the consumer deserializer fails, no payment occurred. Tests must await consumer outcomes by eventId or DLQ reason; never treat `sendResult.isSuccess` as proof a cross-system transaction finished.

### 21.5. Anti-pattern: Cleaning Up Before Observing the DB

~~~java
try {
    callOrderApi();
} finally {
    deleteRowsFor(requestKey);
}
assertThat(countOrdersFor(requestKey)).isZero();
~~~

If the app erroneously committed an order, cleanup deletes it before the assertion runs, producing a false PASS. Assert durable data **before teardown**, then delete child outbox rows before parent order rows by ownership key.

## 22. Fault-Layered Test Matrix

Each case uses **one controlled fault** and observation points that distinguish outcomes:

| ID | Given / Fault Injection | Primary Observation Point | Expected Category | Additional Evidence |
|---|---|---|---|---|
| PROTO-01 | Valid `200 eligible=true` | Gateway typed reply + HTTP `201` | `APPROVED` | 1 order + 1 outbox committed |
| PROTO-02 | `200 eligible=false OUT_OF_STOCK` | Typed business decision + HTTP `422` | `BUSINESS_REJECTED` | No order/outbox written |
| PROTO-03 | Provider HTTP `503` | HTTP 503 status over socket | `DEPENDENCY_FAILURE` | Do not conclude TCP timeout |
| PROTO-04 | Provider delays headers past response deadline | Request recorded, terminal network/deadline error | `TRANSPORT_UNCERTAIN` | No business DTO emitted |
| PROTO-05 | Provider returns HTTP `200` with truncated body | Framing/decoder terminal error | `UPSTREAM_BAD_RESPONSE` or transport per root cause | No order created |
| PROTO-06 | Provider returns malformed JSON | Codec/deserialize failure | `CONTRACT_FAILURE` | Never confused with OUT_OF_STOCK |
| PROTO-07 | Provider returns JSON missing `eligible` | Semantic/required field validation | `CONTRACT_FAILURE` | Never defaulted to false |
| PROTO-08 | Provider returns unknown reason | Business vocabulary validation | `CONTRACT_FAILURE` | Tag contract version if needed |
| PROTO-09 | DNS lookup failure | Resolver/root cause | `DEPENDENCY_FAILURE` | No HTTP status |
| PROTO-10 | Fresh connection hits SYN DROP | Connect timeout/root cause | `TRANSPORT_UNCERTAIN` | Run on isolated network-fault runner |
| PROTO-11 | Localhost port refuses connection | Connection refused | `DEPENDENCY_FAILURE` | Never called timeout |
| PROTO-12 | Pool wait expires | Pending acquire exception/metrics | `DEPENDENCY_FAILURE` | Never assume TCP connected |
| PROTO-13 | Invalid TLS certificate | TLS handshake/verification | `DEPENDENCY_FAILURE` | Never converted to business refusal |
| PROTO-14 | Provider approves, SQL outbox fails | SQLSTATE/transaction rollback | `PERSISTENCE_FAILED` | 0 orders + 0 outbox after rollback |
| PROTO-15 | Kafka producer broker unavailable | Producer error/acks | `BROKER_UNAVAILABLE` | Never assume consumer rejected |
| PROTO-16 | Kafka event invalid schema | Consumer decode error/DLQ reason | `MESSAGE_CONTRACT_FAILURE` | No invalid downstream rows |
| PROTO-17 | Consumer decodes valid event, business rule rejects | Typed consumer decision + DLQ/ack policy | `BUSINESS_REJECTED` | Explicit processing completion marker |
| PROTO-18 | gRPC reply `OK`, `eligible=false` | gRPC status + response message | `BUSINESS_REJECTED` | Never called gRPC outage |
| PROTO-19 | gRPC `UNAVAILABLE` | Terminal gRPC status/trailers | `DEPENDENCY_FAILURE` | No business decision |
| PROTO-20 | gRPC `DEADLINE_EXCEEDED` | Client deadline + terminal status | `TRANSPORT_UNCERTAIN` | Remote side effects may exist |
| PROTO-21 | Remote POST commits, response lost | Stateful remote probe/idempotency key | `OUTCOME_UNKNOWN` before reconcile | No duplicate charge |
| PROTO-22 | Consumer receives duplicate eventId | Dedup state + downstream commit | `ALREADY_PROCESSED` per contract | Single business side effect |

**Note on PROTO-05:** if the socket cuts mid-response, the gateway may map it as a transport error; if HTTP framing completes yet JSON is truncated, it is a codec/contract error. Tests should assert **the classification matching the implemented root cause** rather than hardcoding one type regardless of client/protocol. Neither yields a valid business decision.

### 22.1. Do Not Jam All Cases Into One IntegrationTest

Split suites purposefully:

- **HTTP socket suite:** PROTO-01 through PROTO-08 at gateway level without a DB.
- **API–DB suite:** PROTO-01/02/03/06/07/14 with Spring TestContext and PostgreSQL Testcontainers.
- **Network-fault suite:** PROTO-09 through PROTO-13 on a runner controlling DNS/TCP/TLS/pool.
- **Messaging suite:** PROTO-15/16/17/22 with broker + consumer + downstream probes.
- **gRPC suite:** PROTO-18/19/20 with generated stubs and real/in-process gRPC server per boundary.
- **Remote idempotency suite:** PROTO-21 with a stateful provider or real sandbox.

Do not spin up PostgreSQL + Kafka just to distinguish `HTTP 503` from `eligible=false`. Conversely, never use Mockito-only tests to claim HTTP transport or TCP faults were checked.

## 23. CI: Isolating Data and Ensuring Tests Do Not Fabricate Signals

### 23.1. Request Ownership and Response Queues

Tests running multiple requests should assign:

~~~text
runId:         ci-<unique>
requestKey:    runId + testCaseId
sku:           it-sku-<unique>
eventId:       unique UUID if emitting events
correlationId: tied to requestKey or trace context
~~~

Never reuse static request keys in PostgreSQL, because unique constraints or cached responses from previous runs create order dependence. Never run `delete from test_orders` without a WHERE clause or `TRUNCATE` a shared schema in parallel runs.

With MockWebServer:

1. Each test enqueues exact responses for its expected attempts.
2. Call `takeRequest(timeout)` to prove requests **actually crossed the socket**.
3. Never let leftover responses from test A get consumed by test B.
4. When Spring TestContext caches a context owning a server bean, tie server lifecycle to context lifecycle.
5. If suites run in parallel, use separate server instances or explicit queue/correlation routing; `@Execution(SAME_THREAD)` affects only the JUnit scope where applied.

### 23.2. Database Fixtures Must Never Mask Transaction Bugs

An API–DB test should:

1. Seed and commit required parent/reference data **before the request**.
2. Call the real controller/service/HTTP dependency per target boundary.
3. Wait until the API/publisher transaction finishes deciding.
4. Query PostgreSQL by `requestKey` to assert committed outcomes.
5. Clean up rows owned by the request, child/outbox before parent/order.

If a test wraps the entire method in `@Transactional`, `REQUIRED` services join the **test-managed transaction**, reading uncommitted rows and rolling back afterward—defeating commit/after-commit verification. That pattern still helps for repository slice and rollback tests, provided you document its narrower scope.

### 23.3. Infrastructure Prerequisites

| Infrastructure | Pre-CI Check | Scope Impacted |
|---|---|---|
| MockWebServer | Dynamic port binding, server starts before requests | HTTP client integration |
| PostgreSQL Testcontainers | Docker daemon, image, JDBC, migrations | API–DB/transaction integration |
| Kafka Testcontainers | Dynamic bootstrap servers, isolated topics/groups | Messaging integration |
| gRPC test server | Status/trailers, dynamic port, TLS if needed | gRPC protocol integration |
| Network fault injector | Isolated runner, fault cleanup, lawful privileges | DNS/TCP/TLS resilience |
| Test discovery | Does Maven/Gradle run `*IT`? | Overall pipeline claims |

Never open unauthenticated Docker TCP APIs or alter shared host firewalls just to test TCP timeouts. Docker sockets carry high privileges; isolate runners/fault injectors with guaranteed cleanup. If CI lacks Docker, never mark a mandatory integration suite PASS merely because all tests were skipped.

### 23.4. Test Deadlines Differ from Application Deadlines

| Clock | Owner | Question Answered |
|---|---|---|
| TCP connect timeout | HTTP client transport | Can it connect? |
| Response/read timeout | HTTP client | Did response bytes arrive on time? |
| Application total deadline | API/service | Did the whole operation finish within budget? |
| Retry/backoff budget | Resilience policy | Are attempt count and total duration bounded? |
| JUnit/StepVerifier/test timeout | Test harness | Is the test prevented from hanging forever? |
| Consumer polling timeout | Integration probe | Did the consumer finish within the configured window? |

A JUnit timeout does not prove outbound HTTP `responseTimeout` worked; the test might be stalled waiting on a PostgreSQL lock, server shutdown, or Docker startup. Set harness timeouts **boundedly higher** than application deadlines, with diagnostics showing where execution stalled.

### 23.5. What Should Failure Reports Print?

A helpful failure report captures:

~~~text
CASE=PROTO-04
requestKey=it-proto-...
expectedBoundary=response-headers
fault=MockWebServer headers delay 4s
serverReceivedRequest=true
observedHttpStatus=(none)
clientErrorCategory=ProviderTransportFailure
rootCause=ReadTimeoutException or TimeoutException
localOrdersCommitted=0
localOutboxCommitted=0
elapsedMs=(observed)
~~~

Never log raw credentials/tokens or verbatim personal payloads just for extra detail. Root cause examples **depend on client/library version**; log the actual instrumented outcome rather than hardcoding one Netty exception name across every failure.

## 24. Practice Exercises

### Exercise A — Choosing Sufficient Oracles Instead of One Generic Status

Given three Fulfillment Provider outcomes:

~~~text
A: HTTP 200 + {"eligible":false,"reason":"OUT_OF_STOCK"}
B: HTTP 503 + {"title":"Service unavailable"}
C: TCP connection reset before HTTP status
~~~

Requirements:

1. Identify which outcome is a **structured business rejection**.
2. Identify which outcome carries a **real HTTP status** and which does not.
3. Assign distinct API error categories/codes per contract.
4. Design observation points proving no order/outbox committed erroneously.
5. Explain why `assert HTTP status == 503` alone cannot separate B from C if the API maps both to 503.

**Solution guide:** A is a business rejection; B is HTTP-level dependency unavailability; C is a transport failure where provider side effects remain unknown. Gateway tests check status/exceptions; API tests check structured errors; DB tests check rows by `requestKey`.

### Exercise B — Identifying False Positives

Given test:

~~~java
when(eligibilityClient.check(any()))
    .thenReturn(new EligibilityReply(
        "BOOK-73", false, "OUT_OF_STOCK"));

mockMvc.perform(post("/orders").content(validJson))
    .andExpect(status().isUnprocessableEntity());
~~~

**Question:** Does this test prove socket/TLS/HTTP parsing work? If not, what is missing?

**Solution guide:** No. It proves controller/service mapping against a mock. To test protocol behavior, replace the mocked client with `WebClient`/real `MockWebServer` and verify `RecordedRequest`, HTTP status/body, and full decoding. For durability, add PostgreSQL Testcontainers + SQL probes.

### Exercise C — Classifying Incomplete JSON on HTTP 200

A provider sends `HTTP 200`, `Content-Length: 180`, yet closes the socket after 100 bytes containing `eligible=false`. A developer parses the fragment and returns `OUT_OF_STOCK`.

Explain:

- Why `eligible=false` is not a trustworthy business decision.
- Which observation point proves the body was incomplete.
- Why this is neither HTTP `503` nor a normal contract rejection.
- Whether gateway integration tests should expect `onError` or `onNext`.
- What API–DB tests must verify so no order commits.

**Hint:** rely on response framing/errors rather than decoding partial fragments as domain objects. The signal may be premature-close or a codec error, yet zero complete `EligibilityReply` values may be emitted.

### Exercise D — gRPC Status Differs from Business Decision

Two results:

~~~text
1. grpc-status = OK
   CheckReply { eligible: false, reason: "OUT_OF_STOCK" }

2. grpc-status = UNAVAILABLE
   no valid CheckReply
~~~

Describe sufficient observation points to distinguish them, including trailers/status, message decoding, and business rules. Is checking HTTP/2 `:status 200` enough? **No:** terminal gRPC status and business reply belong to two separate layers.

### Exercise E — Kafka Produces Ack Yet Payment Table Is Empty: What Failed?

The producer received a broker ack, yet after 5 seconds the downstream payment table is still empty. List at least five possibilities **other than business rejection**: consumer hasn't polled, deserializer error, wrong group/offset, listener retrying, downstream DB commit failed, probe queried wrong key. Propose `eventId`/correlation, consumer attempt status, DLQ reasons, and downstream queries to confirm a real business decision occurred.

### Exercise F — Remote Payment Times Out After Charging

The application sends `POST /charges` with idempotency key K. The provider commits the charge yet the response drops. The test retries using a **different key K2** and ends up with two charges.

Fix the design:

1. Retry with the same K and semantically identical payload, or query status by K.
2. Bound attempts/deadlines; never retry every exception.
3. Build a stateful provider/sandbox integration test counting **remote committed charges**, not only HTTP requests.
4. Define local state `UNKNOWN/PENDING_RECONCILIATION` when final outcome proof is missing.
5. Track local order/outbox and remote payment across their separate transactions.

### Exercise G — Picking Only Two Observation Points

A repository integration test must prove that the `request_key` SQL unique constraint is enforced for real. No HTTP provider is involved. From the list below, pick the two most useful observation points:

~~~text
(a) Mockito verify controller method.
(b) PostgreSQL Testcontainers with real migrations.
(c) Duplicate-key SQL insert raises constraint error.
(d) HTTP MockWebServer received request.
(e) Kafka broker ack.
~~~

**Answer:** (b) and (c). HTTP and messaging signals do not distinguish unique-constraint enforcement; adding extra containers only slows tests and obscures failures.

## 25. Observation-Point Design Evaluation Checklist

- [ ] I maintain a **transport / protocol / codec / contract / business / persistence / messaging** vocabulary for every scenario.
- [ ] Fault injection targets the exact phase under test instead of faking TCP timeouts with HTTP `504`.
- [ ] Tests verify **complete** HTTP/gRPC statuses and bodies/trailers per contract.
- [ ] HTTP `200` responses are never treated as business success before deserialization and validation succeed.
- [ ] Business rejections carry valid typed codes/reasons rather than exception message substrings.
- [ ] DNS/TCP/TLS/pool/read timeouts are never misclassified as business refusals.
- [ ] Truncated responses never emit a valid domain object.
- [ ] With `WebClient`, publishers are genuinely subscribed and produce terminal signals in tests.
- [ ] Gateway tests use socket-backed provider stubs rather than Mockito alone when HTTP protocol behavior is in scope.
- [ ] API–DB tests use real Spring-managed beans/proxies and real PostgreSQL Testcontainers.
- [ ] Order/outbox rows are queried **after the transaction boundary and before cleanup**.
- [ ] Tests avoid test-managed `@Transactional` wrappers that alter the commit semantics under verification.
- [ ] Fixture keys/IDs are unique per case to avoid reading/deleting rows from other tests.
- [ ] HTTP response queues never mix across parallel tests or cached contexts.
- [ ] gRPC tests inspect terminal status/trailers and typed business replies rather than HTTP/2 status alone.
- [ ] Messaging tests separate broker acks, consumer decoding, business handling, DLQs, and downstream commits.
- [ ] Remote POST timeouts treat outcomes as **uncertain** until verified by reconciliation/idempotency probes.
- [ ] Retries classify error types, cap attempts, apply backoff, and honor total deadlines.
- [ ] CI fault injection cleans up properly without breaking shared Docker/networking.
- [ ] Test timeouts are bounded and logs record causes/correlation for diagnosis without leaking secrets.
- [ ] I know **which claims the test proved** and which remain outside its scope.

## 26. Summary

**A single status code or exception never suffices to identify which layer failed.** Transport errors happen when a complete exchange cannot be established or maintained; HTTP/gRPC protocols carry their own statuses and framing; JSON/Protobuf enforce decoding and schemas; and business rejection is **a valid business decision** made after processing a request. All four may stop an order from being created, yet they demand different categories, retry policies, and explanations. In messaging, broker acks and consumer commits are likewise separate milestones.

Choose observation points according to **the claim you need to prove**: recorded HTTP requests to prove traffic crossed sockets, statuses/root causes to separate protocol from transport, DTOs/decision codes to confirm semantics, and post-transaction SQL/broker/consumer probes to confirm side effects. With JUnit, Spring TestContext, and PostgreSQL Testcontainers, a test suite with isolated fixtures, phase-accurate fault injection, finite deadlines, and correlation IDs distinguishes network failures from business rejections reproducibly instead of passing falsely when unrelated failures share the same HTTP status.
