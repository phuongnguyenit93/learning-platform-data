# Distinguishing Business Errors, Transport Errors, and Overloaded Dependencies

> **Chapter:** Errors and Resilience  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Scope:** Learn how to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build CI-stable suites.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **business rejection** (business rule refusal), **transport failure** (failure to establish/transmit/receive messages reliably), and **dependency saturation/overload** (dependency limiting capacity); understand why the three categories require different **retry policies and HTTP error contracts**.
2. Analyze failures from **the caller's perspective**, not status codes alone: a timeout may carry an **unknown outcome**, HTTP 429 may indicate a specific quota or infrastructure throttling, and HTTP 503 does not by itself identify which resource is overloaded.
3. Design **stable error codes, Problem Details, `Retry-After`, correlation IDs, idempotency keys, and timeout budgets**, and choose between 400/404/409/422/429/502/503/504 with justification.
4. Build a Spring Boot application with **real HTTP `RestClient`**, **real PostgreSQL transactions**, and deliberate exception translation: never turn every downstream 4xx into a client 4xx, or every network error into a business error.
5. Build **JUnit + Spring TestContext + PostgreSQL Testcontainers + socket-listening mock HTTP server** tests covering business errors, connection resets, read timeouts, downstream 429/503, malformed responses, retry-safe paths, and **zero side effects** when a dependency hasn't processed.
6. Apply bounded retries, exponential backoff/jitter, circuit breakers, bulkheads, concurrency caps, and rate limiting by **failure mode**, preventing retry storms and accidental duplication of non-idempotent actions.
7. Build a fault-injection/CI matrix, observe metrics, and define accurately **what integration tests prove and what remains unproven**.

## 1. Same Request Fails, Completely Different Meanings

Suppose an Inventory API receives:

~~~http
POST /v1/reservations
Authorization: Bearer <access-token>
Idempotency-Key: 5a9c3de8-3e46-4999-9b15-94063e7f3a62
Content-Type: application/json

{
  "sku": "SKU-42",
  "quantity": 2
}
~~~

The API must:

- Verify identity, tenant, and reservation permissions.
- Call **Shipping Quote Service** via HTTP GET to fetch shipping cost (a contractually read-only call).
- Use PostgreSQL to decrement stock conditionally and insert a reservation.
- Return a receipt with a stable business code.

The same HTTP request can fail at many points:

| Scenario | Root Cause Group | What Caller Knows for Certain | Default Handling Direction |
|---|---|---|---|
| Quantity is 0 | Validation/business input | Request is invalid | Fix input; never retry as-is |
| SKU has 1 left, ordering 2 | Business rejection | Database confirmed insufficient stock | Never retry infinitely; change quantity or wait for restock |
| `Idempotency-Key` reused with different payload | Business conflict | Another operation already used that key | Pick appropriate key/payload; never overwrite automatically |
| DNS fails to resolve quote service | **Transport failure** | No useful HTTP response | Conditional retry/backoff; inspect dependency network |
| TCP connect refused | **Transport failure** | Connection not established | Bounded retry; dependency may still be starting |
| Reading HTTP response times out | **Transport failure / unknown outcome** | Unknown how far downstream processed | Retry safely only when operation is idempotent |
| Quote service returns HTTP 429 | **Throttling/overload/quota** downstream | Explicit response indicating rate limit | Respect `Retry-After`/rate budget; avoid further fan-out |
| Quote service returns HTTP 503 | **Dependency unavailable/overloaded** or maintenance | Downstream unavailable normally | Backoff, circuit breaker, shed load per policy |
| PostgreSQL connection pool exhausted | **Local dependency/pool saturation** | Uncertain if new transaction started | Limit concurrency, timeout, alert; never blame client for out-of-stock |
| Kafka send ACK never arrives | **Transport / unknown publish outcome** | Broker may have appended the record | Retry with same `eventId`; consumer must be idempotent |

Core takeaway: **an HTTP status is observed at one boundary; its cause may lie at another boundary**. For instance, downstream returning 401 because a service-to-service token expired **does not mean the end user needs to log in again**. If the API forwards that 401 to the client, users get logged out en masse even though the real bug is inter-service credentials.

### 1.1. Request Processing Flowchart

~~~mermaid
flowchart TD
    A[POST reservation] --> B{Authentication & validation}
    B -->|Invalid| C[4xx: fix permissions or payload]
    B -->|Valid| D{Idempotency key READY?}
    D -->|Yes, same request| E[Return prior receipt]
    D -->|Different payload| F[409 IDEMPOTENCY_CONFLICT]
    D -->|New| G[HTTP GET Shipping Quote]
    G -->|Valid result| H[PostgreSQL transaction]
    G -->|Network error| I[Transport classification]
    G -->|429/503| J[Dependency busy classification]
    H -->|Insufficient stock| K[409 STOCK_NOT_AVAILABLE]
    H -->|Commit succeeded| L[201 RESERVED]
    H -->|DB outage| M[5xx dependency/infrastructure]
~~~

In this example, fetching the quote before the SQL transaction ensures we **do not hold database connections or row locks while waiting on the network**. Shipping Quote GET is assumed read-only; if the dependency were a side-effecting **Payment charge**, retry and transaction designs would change significantly (Section 18).

## 2. Three Failure Categories and Where Classification Decisions Live

### 2.1. Business Errors: The System Understood the Request and Rejected by Rule

A business error occurs when the service holds enough reliable information to conclude **the request is rejected by business rules**. Examples:

- Invalid quantity.
- Insufficient stock for the tenant's SKU.
- Reservation already cancelled and cannot be modified.
- Idempotency key bound to a different payload.
- Account business quota exceeded.
- Item cannot ship to a given region (when backed by a **reliable contract** for that conclusion).

A business rejection **does not mean a server bug** and normally should not be retried immediately with the same input. Still, a business condition **can change over time**: stock is short today, replenished tomorrow. Retry policies belong to the business domain; never turn 409 into an automated tight retry loop.

### 2.2. Transport Failures: Network or Protocol Yields No Reliable Response

A transport failure happens when request/response exchange fails to complete observably:

~~~text
Client → DNS → TCP → TLS → HTTP request bytes → Server
Client ← HTTP response headers/body ← Server
~~~

Distinct failure points:

- **DNS:** lookup failed or timed out.
- **TCP connect:** refused, no route, connect timeout.
- **TLS:** certificate/handshake error.
- **HTTP write:** connection reset mid-body upload.
- **HTTP read:** read timeout, closed connection, truncated response.
- **Protocol decode:** malformed headers/body or schema violation (classify as protocol/dependency error, never automatically as a business error).

**Timeouts do not prove downstream didn't act.** For side-effecting requests, the server may have committed before losing the response. For this example's read-only Quote GET, retrying is safer yet still adds load; enforce deadlines and backoff.

### 2.3. Overloaded Dependencies: Alive Yet Refusing Additional Work

Saturation/overload can occur at:

- Downstream API **429 Too Many Requests** from quotas/rate limits.
- Downstream API **503 Service Unavailable** during maintenance, load shedding, or capacity exhaustion.
- API gateway/load balancer returning 429/503 before reaching the service.
- Full worker queues; exhausted servlet threads or `WebClient` connection pools.
- Exhausted PostgreSQL pools, long transaction waits, or exceeded connection limits.
- Kafka broker throttling or full producer queues/buffers.
- **OPEN** circuit breakers, exhausted bulkhead permits, or rate limiter rejections.

Overload need not produce an explicit response from the dependency; e.g., an exhausted pool queue often surfaces as a timeout. Distinguishing them requires **request metrics, queue depths, pool occupancy, and cancellation context**, not exception classes alone.

### 2.4. Two Classification Axes Instead of One Single Label

View errors by **origin** and **outcome certainty**:

| Origin | Outcome State | Example | Action |
|---|---|---|---|
| Evaluated business rule | Explicitly rejected | Insufficient stock | Return business error, zero DB writes |
| HTTP downstream with status | Explicitly rejected/throttled via HTTP | 429 + `Retry-After` | Do not retry tightly; enforce budget and deadline |
| Transport before sending | Likely unexecuted | Connect refused | Idempotent retry within budget |
| Transport during send/wait | **Unknown outcome** | Read timeout after POST charge | Look up status/idempotency before retry |
| Internal server | Possibly partially committed | DB commit succeeded, response lost | Idempotency / status endpoint |
| Local pool/circuit | Rejected before downstream | Bulkhead full / breaker open | Fast-fail or bounded queue; measure saturation |

This is an **application decision model**, not a universal exception-mapping table across every framework.

## 3. Distinguish Using Facts Instead of Guessing from HTTP Status

### 3.1. Business 409 Differs from Dependency 503

**409 Conflict** makes sense when a command conflicts with current resource state or an idempotency key. **503 Service Unavailable** fits when the server or dependency is temporarily unable to serve; never map a PostgreSQL timeout to `STOCK_NOT_AVAILABLE`.

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Conflict",
  "status": 409,
  "detail": "Requested quantity is unavailable",
  "code": "STOCK_NOT_AVAILABLE"
}
~~~

Compare with:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "A required service is temporarily unavailable",
  "code": "DEPENDENCY_UNAVAILABLE"
}
~~~

Never put SQL exceptions, JDBC URLs, downstream hosts, Bearer tokens, or internal topologies into public `detail`.

### 3.2. HTTP 429 Has Two Contexts

**429 from the API itself because the user exceeded their quota** can return 429 to the user with `Retry-After`/rate-limit headers per policy.

**429 from a shared Shipping Quote Service**, when the user hasn't exceeded any Inventory API quota, normally should not mirror status, code, or quota headers blindly. Map it to **503 DEPENDENCY_BUSY** so the client sees temporary unavailability while Inventory protects downstream with backoff/circuit/bulkhead. If an API contract deliberately surfaces 429, clarify whether the quota is **caller-scoped** or shared internal load.

### 3.3. 502, 503, and 504 Are Not Freely Interchangeable

| Public Status | Usually Indicates | Reasonable Example | Misinterpretation to Avoid |
|---|---|---|---|
| **502 Bad Gateway** | Server acting as gateway received invalid/error upstream response | Downstream returns broken schema violating contract | Not a synonym for every Java exception |
| **503 Service Unavailable** | Temporarily unable to serve: maintenance, overload, dependency down | Quote service 503, circuit OPEN, local bulkhead exhausted | Does not promise a recovery SLA |
| **504 Gateway Timeout** | Server/gateway got no timely upstream reply | HTTP quote timeout per gateway contract | Use only when role/semantics match |
| **500 Internal Server Error** | Unexpected internal bug | `NullPointerException`, SQL mapping bug | Never hide business rejections under 500 |

Public mappings also depend on architecture; picking **503** instead of **504** for a dependency timeout can be valid when the API contract does not model a gateway role. What matters is **consistency, accurate internal classification, and preserving sound retry behavior**.

### 3.4. Downstream 401/403 Does Not Mean Client 401/403

~~~text
Client authenticated cleanly to Inventory API
Inventory calls Shipping Quote with service credential
Shipping Quote returns 401 because service token expired
~~~

The application must alert on **service-to-service auth failure** and return a public dependency/internal 5xx per contract. Returning 401 to the client makes the UI prompt the user to log in again without fixing the real fault.

### 3.5. Downstream 404/422 Is a Business Error Only Under a Trusted Contract

If Quote Service returns 422 with code `DESTINATION_UNSERVICEABLE` defined clearly by contract as "unshippable," Inventory can translate that into a domain business rejection. If 422 happened because our request serializer misspelled a field, that is an **integration defect**, not bad user input.

Rule: map downstream errors to **business outcomes** only after validating **status + machine-readable code + schema + domain scope**. Never map every 4xx to 400 and blame the client.

## 4. Stable Error Contracts for Clients and Safe for Systems

### 4.1. Separate Machine-Readable Business Codes from Messages

APIs should emit a stable **machine-readable code** for client branching while `detail` can be localized or reworded:

~~~json
{
  "type": "about:blank",
  "title": "Conflict",
  "status": 409,
  "detail": "Requested quantity is unavailable",
  "code": "STOCK_NOT_AVAILABLE",
  "traceId": "a1b2c3d4"
}
~~~

`application/problem+json` per **RFC 9457 Problem Details** defines standard fields `type`, `title`, `status`, `detail`, and `instance` where appropriate; `code` and `traceId` are API-defined extensions. Not every field must appear. Never dump stack traces or all exception fields into responses.

**Never return full exception messages** that may contain SQL queries, raw downstream payloads, user request data, JWTs, or internal hosts. `traceId` should be an opaque, secret-free identifier linking to internal logs.

### 4.2. Public Error Contract Table for Reservation API

| Situation from API Perspective | Public HTTP | `code` | Retry Identical Request? |
|---|---:|---|---|
| Invalid quantity | 400 | `INVALID_QUANTITY` | No, fix payload |
| Unauthenticated | 401 | `AUTHENTICATION_REQUIRED` | After obtaining valid credentials |
| Lacks tenant/role permission | 403 or 404 per policy | `ACCESS_DENIED` / `RESOURCE_NOT_FOUND` | No, authorization needed |
| Same idempotency key, different payload | 409 | `IDEMPOTENCY_CONFLICT` | No, use matching payload or new key |
| Insufficient stock | 409 | `STOCK_NOT_AVAILABLE` | Only when business state changes |
| Downstream HTTP 429/503 from overload | 503 | `DEPENDENCY_BUSY` | Conditionally, with backoff and deadline |
| Connect refused / DNS / transport error | 503 | `DEPENDENCY_UNREACHABLE` | Conditionally per operation semantics |
| Downstream read timeout | 504 per example contract | `DEPENDENCY_TIMEOUT` | Only when safe/idempotent |
| Invalid downstream schema | 502 | `BAD_DEPENDENCY_RESPONSE` | Do not hammer with retries; investigate |
| DB unavailable / pool exhausted | 503 per classification | `DATABASE_UNAVAILABLE` | After backoff/status lookup per outcome |
| Unforeseen internal code bug | 500 | `INTERNAL_ERROR` | Do not retry by default |

**Note:** 400/409 choices belong to this sample API; business quotas might use 422 or 429 when defined by policy. There is no universal HTTP rule forcing all stock shortages to 409. Keep contract and tests aligned.

### 4.3. `Retry-After`: Advice, Not a Guarantee

The `Retry-After` header holds delta-seconds or an HTTP-date:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 3
Content-Type: application/problem+json
~~~

It guides clients on when to try again, without guaranteeing recovery at second three. In multi-tier systems:

- Never blindly mirror downstream `Retry-After` values if huge, negative, malformed, or untrusted.
- Emit the header only when backed by meaningful retry/backoff policy.
- Clients apply **jitter** so instances don't all fire simultaneously at second three.
- Combine `Retry-After` with the request/workflow's **total deadline**; never block HTTP handlers for minutes.
- `Retry-After` does not make a side-effecting POST idempotent.

### 4.4. Avoid Exposing Dependency Topology

Public responses should say:

~~~json
{
  "status": 503,
  "detail": "A required service is temporarily unavailable",
  "code": "DEPENDENCY_BUSY"
}
~~~

Never say:

~~~json
{
  "error": "shipping-prod-us-east-1 at 10.0.8.4:8080",
  "stack": "org.apache.http.conn.ConnectTimeoutException...",
  "jdbcUrl": "jdbc:postgresql://internal-db:5432/inventory",
  "authorization": "Bearer eyJ..."
}
~~~

Sensitive diagnostics belong in redacted internal telemetry, never in public error payloads.

### 4.5. Idempotency Keys Are Part of Error Handling

For side-effecting commands:

~~~http
Idempotency-Key: 5a9c3de8-3e46-4999-9b15-94063e7f3a62
~~~

Store outcomes/operation status in a **durable store** scoped to identity/tenant and payload fingerprint. When a client loses the response after server commit, retrying with **the same key** retrieves the prior outcome instead of repeating the mutation.

Do not accept unbounded arbitrary idempotency keys; enforce size, format, TTL, and tenant scope. Never let one tenant's key look up another tenant's resource.

### 4.6. The Same Error Can Have Two Incompatible Contexts

Consider a **timeout reading a quote GET**:

~~~text
Sent GET /internal/quotes?sku=SKU-42
Did not receive full response
No business transaction occurred
→ safe to retry GET within an appropriate deadline.
~~~

Now compare with a **timeout sending `POST /payments/charge`**:

~~~text
Sent POST charge with paymentId
Received no response
Payment provider may have already charged
→ must query operation/payment status or retry with the same idempotency key.
~~~

An identical `SocketTimeoutException` **does not** imply the same recovery action.

## 5. Layer-by-Layer Failure Taxonomy for Accurate Diagnosis

### 5.1. Real Request Path to Dependencies

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as Reservation API
    participant Q as Shipping Quote
    participant D as PostgreSQL
    C->>G: POST reservation
    G->>A: Forward request
    A->>Q: HTTP GET quote
    alt Valid quote returned
        Q-->>A: 200 shippingCents
        A->>D: BEGIN / conditional UPDATE / INSERT
        D-->>A: COMMIT
        A-->>G: 201 receipt
    else Quote 429/503
        Q-->>A: HTTP 429/503
        A-->>G: 503 DEPENDENCY_BUSY
    else No response
        Q-xA: Timeout/reset/DNS
        A-->>G: 503/504 transport code
    end
    G-->>C: Public response
~~~

A gateway can return 502/503/504 **without ever forwarding the request to the application**. When clients report 504, correlate gateway access logs, request IDs, and application logs before blaming Java timeouts.

### 5.2. Network/Transport Failures and Retryability

| Failure Point | Common Symptom | Certain Downstream Did Nothing? | Notes |
|---|---|---|---|
| DNS NXDOMAIN | `UnknownHostException` or resolver error | Likely no endpoint selected | May be permanent misconfiguration; do not retry forever |
| Connect refused | `ConnectException` | That connection wasn't established | Other pooled instances may still be serving other requests |
| TCP connect timeout | `SocketTimeoutException` in connect | Request wasn't sent over that socket | Bounded GET retries; prevent storms |
| TLS handshake failure | `SSLException` | HTTP request likely never exchanged | Bad certificates rarely self-heal in 100 ms |
| Write timeout/reset | `SocketException`/`IOException` | **Not always certain** | Server may have received full request bytes |
| Read timeout | `SocketTimeoutException` in read | **No** | Server may have processed/committed; reply lost |
| Truncated HTTP body | Decoder/protocol error | No | HTTP 200 + truncated JSON is still a dependency protocol failure |
| Remote HTTP 429/503 | Response headers/status received | Explicit throttle/unavailable signal | `Retry-After`, quota, capacity |
| Local HTTP pool acquire timeout | Pool exhaustion | Request likely never sent | Caller capacity issue, not necessarily network down |

Never write a blanket `catch (IOException)` converting everything into `503 DEPENDENCY_OVERLOADED`. Broken networks, expired certificates, and exhausted pools require distinct diagnostics, alerts, and recovery actions.

### 5.3. PostgreSQL: Business, Infrastructure, and Concurrency Errors

**Constraint errors** do not all mean the same thing:

- Unique constraint on **tenant + requestId** indicates an **idempotency replay** if the payload matches, or 409 conflict if it differs.
- Check constraint `quantity > 0` indicates missed application validation; public errors should not leak constraint names.
- Foreign key violations indicate invalid request state or data bugs depending on context.
- Connection refused, pool acquisition timeout, server unavailable: **dependency/infrastructure**.
- Lock timeout/deadlock/serialization failure: **concurrency/transaction failure**; can retry the whole transaction with backoff if idempotent, while external non-DB effects do not automatically roll back.

**Never catch every `DataAccessException` and return `409 STOCK_NOT_AVAILABLE`.** Convert conditional `UPDATE ... WHERE available >= qty` returning 0 into a business rejection only when the SQL succeeded cleanly and semantics match.

### 5.4. Kafka, Caches, and Other Services

For Kafka:

- Producer future timeouts can be **unknown publish outcomes**.
- Broker quotas/unavailable partitions represent dependency/backpressure, not business rejections.
- Retrying publishes must preserve `eventId`, and consumers must be idempotent.
- Transactional outboxes persist intent alongside DB commits, but do not provide end-to-end exactly-once delivery by themselves.

For Redis/caches:

- Redis timeout does not equal "key does not exist."
- Cache misses reflect data state only when the client successfully read the key and received nil per cache contract.
- When Redis accelerates reads, falling back to the DB may fit capacity policies; when Redis enforces rate limits or locks, failing open can be dangerous.

For external HTTP services, a `404` may mean **the provider's resource wasn't found**, not that our API's resource doesn't exist. Forwarding 404 verbatim to clients often breaks our API contract.

## 6. Classification in Code: Taxonomy and Retryability Are Separate Decisions

### 6.1. An Extensible Internal Taxonomy

~~~java
enum FailureKind {
    BUSINESS_REJECTION,
    CLIENT_AUTHENTICATION,
    CLIENT_AUTHORIZATION,
    TRANSPORT_CONNECT,
    TRANSPORT_TIMEOUT,
    TRANSPORT_PROTOCOL,
    DEPENDENCY_THROTTLED,
    DEPENDENCY_UNAVAILABLE,
    LOCAL_CAPACITY_EXHAUSTED,
    DATABASE_UNAVAILABLE,
    INTERNAL_BUG
}
~~~

This taxonomy drives metrics/observability and public mappings, without hardcoding a global `retryable=true` flag on the enum. **Retryability depends on the operation** (read-only GET vs. mutating POST), idempotency keys, remaining deadline, dependency state, attempt count, and retry budget.

### 6.2. Errors Look Different from Each Side

When a local API calls downstream and gets 429:

- **Shipping Quote:** knows which rate limit or quota fired.
- **Reservation API:** observes **dependency throttled**.
- **End user:** sees **503 DEPENDENCY_BUSY** because the request cannot complete, with zero evidence the user breached Inventory's quota.

Never blame the user solely because of a downstream status code.

### 6.3. What Diagnostic Events Should Capture

A clean structured log entry:

~~~text
traceId=4eac02
operation=reserve
dependency=shipping-quote
failureKind=DEPENDENCY_THROTTLED
upstreamStatus=429
attempt=1
elapsedMs=327
retryAfterSeconds=2
tenantBucket=redacted-or-low-cardinality
outcome=REJECTED_BEFORE_DB_WRITE
~~~

Avoid logging full URLs with PII queries, `Authorization`/`Cookie` headers, raw payloads, or access keys. Keep metric labels **low-cardinality**; never use raw `userId`, `requestId`, or `traceId` as Prometheus labels.

## 7. Running Example: Reservations, PostgreSQL, and Shipping Quote HTTP

### 7.1. Minimal Architecture Covering the Full Path

~~~text
ReservationController
  → ReservationWorkflow
       ├─ ReservationStore.findExisting (read-only check)
       ├─ ShippingQuoteClient.quote (RestClient GET over real HTTP)
       └─ ReservationStore.commitReservation (@Transactional JDBC)
            ├─ INSERT reservations with idempotency key
            └─ conditional UPDATE inventory_stock

Quote mock HTTP server: real socket-listening server in integration tests
PostgreSQL: PostgreSQL Testcontainers with real schema/migrations
~~~

The goal is **not** a complete e-commerce platform, but crisp measurement points:

1. Invalid input: rejected before calling dependencies.
2. Shipping Quote busy or network error: **no stock decremented, no reservation written**.
3. Valid quote yet insufficient stock: **business rejection and rollback**.
4. Everything succeeds: PostgreSQL commits one reservation and decrements stock once.
5. HTTP response lost after commit: client retries with **same idempotency key** and receives the prior reservation.

Here **Shipping Quote GET** is contractually read-only. Even if the provider logs audits or counters, internal observability side effects do not count as booking a shipment or charging a customer. Never extrapolate this retry pattern blindly to payment charges.

### 7.2. PostgreSQL Schema and Idempotency Constraint

SQL migration:

~~~sql
CREATE TABLE inventory_stock (
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    request_id UUID NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    shipping_cents BIGINT NOT NULL CHECK (shipping_cents >= 0),
    status VARCHAR(30) NOT NULL DEFAULT 'RESERVED',
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT uq_reservation_request UNIQUE (tenant_id, request_id),
    CONSTRAINT fk_reservation_stock FOREIGN KEY (tenant_id, sku)
        REFERENCES inventory_stock (tenant_id, sku)
);
~~~

Because the unique key pairs **tenant_id + request_id**, two tenants can use the same UUID without accessing each other's reservations. The database enforces the invariant even if two threads or pods process the same idempotency key concurrently.

### 7.3. Shared DTOs and Exception Types

~~~java
import java.util.UUID;

record ReserveRequest(String sku, int quantity) {}

record ReservationReceipt(
    UUID reservationId,
    UUID requestId,
    String sku,
    int quantity,
    long shippingCents,
    String status
) {}

record QuoteResponse(long shippingCents) {}

class InvalidQuantityException extends RuntimeException {}
class StockUnavailableException extends RuntimeException {}
class IdempotencyConflictException extends RuntimeException {}

class DependencyBusyException extends RuntimeException {
    DependencyBusyException(Throwable cause) {
        super("Downstream throttled or unavailable", cause);
    }
}

class DependencyUnreachableException extends RuntimeException {
    DependencyUnreachableException(Throwable cause) {
        super("Downstream transport failed", cause);
    }
}

class DependencyTimeoutException extends RuntimeException {
    DependencyTimeoutException(Throwable cause) {
        super("Downstream did not respond before deadline", cause);
    }
}

class BadDependencyResponseException extends RuntimeException {
    BadDependencyResponseException(Throwable cause) {
        super("Downstream response violated contract", cause);
    }
}
~~~

Exceptions retain `cause` for server-side telemetry; public APIs **never print raw messages or causes**. Production code can pair error code enums with typed exceptions, never forcing controllers to guess business vs. transport errors by substring-matching exception messages.

### 7.4. Sequence Timeline Across Outcomes

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as ReservationWorkflow
    participant Q as Shipping Quote
    participant D as PostgreSQL
    C->>A: POST ReserveRequest + Idempotency-Key
    A->>D: SELECT existing reservation
    D-->>A: Not found
    A->>Q: GET quote
    alt Transport or overload
      Q-->>A: Timeout or 429/503
      A-->>C: 503/504, zero DB mutation
    else Valid quote
      Q-->>A: 200 shippingCents
      A->>D: BEGIN, INSERT reservation
      A->>D: UPDATE stock WHERE available >= quantity
      alt Insufficient stock
        D-->>A: UPDATE count=0, ROLLBACK
        A-->>C: 409 STOCK_NOT_AVAILABLE
      else Sufficient stock
        D-->>A: COMMIT
        A-->>C: 201 receipt
      end
    end
~~~

**Never place `@Transactional` over the entire `ReservationWorkflow` while it waits on outbound HTTP.** Transactions should wrap **short SQL writes**, not quote GET calls that may time out.

## 8. `RestClient` Adapter: HTTP Statuses Mean Something Different from Transport Exceptions

### 8.1. Configuring Finite Timeouts

~~~java
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class ShippingHttpConfig {

    @Bean
    RestClient shippingRestClient(
            @Value("#{environment.getRequiredProperty('app.shipping.base-url')}")
            String baseUrl) {
        SimpleClientHttpRequestFactory factory =
            new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofMillis(300));
        factory.setReadTimeout(Duration.ofMillis(500));

        return RestClient.builder()
            .baseUrl(baseUrl)
            .requestFactory(factory)
            .build();
    }
}
~~~

`RestClient` is a Spring Framework 6.1+ API compatible with Spring Boot 3.2+. Timeout numbers here are **test-oriented examples**, not production defaults. In production, choose connect, read, and total deadlines from latency budgets, and avoid running synchronous `RestClient` on Netty event loops in WebFlux.

The request factory's **read timeout** is typically a client/transport I/O bound; it is **not automatically an end-to-end deadline** covering DNS, pool queues, all retries, and post-response work. Enforce overall deadlines at the workflow/gateway layer.

### 8.2. Adapter That Never Mistakes Downstream 429 for a Business Error

~~~java
import java.net.SocketTimeoutException;

import org.springframework.http.HttpStatusCode;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

@Component
class ShippingQuoteClient {
    private final RestClient http;

    ShippingQuoteClient(RestClient shippingRestClient) {
        this.http = shippingRestClient;
    }

    public long quoteCents(String sku, int quantity) {
        try {
            QuoteResponse body = http.get()
                .uri(builder -> builder
                    .path("/internal/quotes")
                    .queryParam("sku", sku)
                    .queryParam("quantity", quantity)
                    .build())
                .retrieve()
                .body(QuoteResponse.class);

            // Catch null and missing JSON fields: primitive long
            // can default to 0 during deserialization depending on mapper.
            if (body == null || body.shippingCents() <= 0) {
                throw new BadDependencyResponseException(null);
            }
            return body.shippingCents();

        } catch (RestClientResponseException response) {
            int status = response.getStatusCode().value();
            if (status == 429 || status == 503) {
                throw new DependencyBusyException(response);
            }
            if (status == 504) {
                throw new DependencyTimeoutException(response);
            }
            // 401, 403, 404, 422, 500, 502... never
            // automatically turn into end-user errors.
            throw new BadDependencyResponseException(response);

        } catch (ResourceAccessException transport) {
            if (containsCause(
                    transport, SocketTimeoutException.class)) {
                throw new DependencyTimeoutException(transport);
            }
            throw new DependencyUnreachableException(transport);

        } catch (RestClientException protocol) {
            // E.g. HTTP 200 with unparseable JSON.
            throw new BadDependencyResponseException(protocol);
        }
    }

    private boolean containsCause(
            Throwable failure,
            Class<? extends Throwable> target) {
        for (Throwable cause = failure;
                cause != null; cause = cause.getCause()) {
            if (target.isInstance(cause)) return true;
        }
        return false;
    }
}
~~~

**Adapter advantages:** the business service receives only `shippingCents` or a boundary-typed failure without inspecting raw Shipping Quote statuses to make stock decisions. It never conflates network failures with `0 cents` or a fake "no quote", which could commit valid orders at wrong prices.

**Limitations of this illustrative code:**

- Detecting timeouts via `SocketTimeoutException` varies across HTTP client implementations; real systems should classify along the chosen client's exception chain.
- TLS certificate failures, DNS misconfiguration, and local pool exhaustion currently collapse into `DependencyUnreachable`; production telemetry should separate them for distinct retry policies.
- The adapter does not retry internally so integration tests observe **a single HTTP attempt** cleanly and avoid retrying overloaded downstreams prematurely.
- Mapping downstream 422 to business rejection requires validating a trusted **contract error code**; this code refuses to do so blindly.
- Raw downstream response bodies and headers are never echoed to users.

### 8.3. When `RestClient` Receives an HTTP Status, It Is Not a Lost Connection

If the server returns HTTP 503 with a valid body, `RestClientResponseException` carries the status and headers. If the server closes the socket without sending status, callers typically get `ResourceAccessException` or similar. Verify this using a **real socket-listening HTTP server**, not Mockito throwing hand-picked exceptions.

### 8.4. Never Lump Every Downstream 5xx into One Overload Conclusion

A downstream HTTP 500 from a JSON serializer bug or `NullPointerException` will not recover on rapid retries. The adapter maps 500/502 to `BAD_DEPENDENCY_RESPONSE` per this illustrative contract; production may pick another code after assessing failure types. Avoid reflexive `HTTP 5xx → retry 5 times` without classification, as retries can worsen broken servers.

## 9. PostgreSQL Transaction: Business Rejection Is the Result of a Successful Query

### 9.1. Read-Existing and Transaction Commit Live on a Separate Bean

~~~java
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
class ReservationStore {
    private final JdbcTemplate jdbc;

    ReservationStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<ReservationReceipt> findExisting(
            String tenant, UUID requestId) {
        return jdbc.query(
            """
            SELECT reservation_id, request_id, sku, quantity,
                   shipping_cents, status
            FROM reservations
            WHERE tenant_id = ? AND request_id = ?
            """,
            (rs, i) -> new ReservationReceipt(
                rs.getObject("reservation_id", UUID.class),
                rs.getObject("request_id", UUID.class),
                rs.getString("sku"),
                rs.getInt("quantity"),
                rs.getLong("shipping_cents"),
                rs.getString("status")
            ),
            tenant, requestId
        ).stream().findFirst();
    }

    @Transactional
    public ReservationReceipt commitReservation(
            String tenant, UUID requestId,
            ReserveRequest command, long shippingCents) {

        UUID reservationId = UUID.randomUUID();
        int inserted = jdbc.update(
            """
            INSERT INTO reservations(
                reservation_id, tenant_id, request_id,
                sku, quantity, shipping_cents, status
            )
            VALUES (?, ?, ?, ?, ?, ?, 'RESERVED')
            ON CONFLICT (tenant_id, request_id) DO NOTHING
            """,
            reservationId, tenant, requestId,
            command.sku(), command.quantity(), shippingCents
        );

        if (inserted == 0) {
            // A concurrent request already committed the same key.
            ReservationReceipt existing = findExisting(
                tenant, requestId
            ).orElseThrow(() -> new IllegalStateException(
                "Unique conflict but row not visible"
            ));
            verifySameRequest(existing, command);
            return existing;
        }

        // Never SELECT available then unguarded UPDATE,
        // because two concurrent requests could both see enough stock.
        int changed = jdbc.update(
            """
            UPDATE inventory_stock
            SET available = available - ?,
                version = version + 1
            WHERE tenant_id = ?
              AND sku = ?
              AND available >= ?
            """,
            command.quantity(), tenant, command.sku(),
            command.quantity()
        );

        if (changed != 1) {
            // SQL succeeded, stock condition unmet:
            // this is a justified business rejection.
            // RuntimeException rolls back the INSERT reservation.
            throw new StockUnavailableException();
        }

        return new ReservationReceipt(
            reservationId, requestId, command.sku(),
            command.quantity(), shippingCents, "RESERVED"
        );
    }

    static void verifySameRequest(
            ReservationReceipt prior, ReserveRequest command) {
        if (!prior.sku().equals(command.sku())
                || prior.quantity() != command.quantity()) {
            throw new IdempotencyConflictException();
        }
    }
}
~~~

**Why `INSERT` before `UPDATE`?** So a duplicate **tenant + requestId** never decrements stock a second time. If `UPDATE` finds insufficient stock, Spring `@Transactional` rolls back the `INSERT` on `RuntimeException`. A concurrent request racing on the unique key waits for the first transaction's outcome per PostgreSQL uniqueness/locking semantics.

**Attention:** this snippet fingerprints idempotency solely by **sku + quantity**. If a real request includes **destination, currency, promotions, or order owner**, the fingerprint comparison must include **every field affecting business side effects** with versioned canonicalization. Otherwise, reusing an idempotency key with a changed payload could erroneously return an old receipt.

### 9.2. Workflow Checks Replays Before Calling Dependencies

~~~java
import java.util.UUID;

import org.springframework.stereotype.Service;

@Service
class ReservationWorkflow {
    private final ReservationStore reservations;
    private final ShippingQuoteClient shipping;

    ReservationWorkflow(
            ReservationStore reservations,
            ShippingQuoteClient shipping) {
        this.reservations = reservations;
        this.shipping = shipping;
    }

    public ReservationReceipt reserve(
            String authenticatedTenant,
            UUID requestId,
            ReserveRequest command) {
        if (authenticatedTenant == null
                || authenticatedTenant.isBlank()
                || requestId == null
                || command == null
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new InvalidQuantityException();
        }

        var previous = reservations.findExisting(
            authenticatedTenant, requestId
        );
        if (previous.isPresent()) {
            ReservationStore.verifySameRequest(
                previous.get(), command
            );
            return previous.get();
        }

        // Read-only HTTP call: NOT inside a JDBC transaction.
        long quote = shipping.quoteCents(
            command.sku(), command.quantity()
        );

        // Short DB transaction: INSERT + conditional UPDATE.
        return reservations.commitReservation(
            authenticatedTenant, requestId, command, quote
        );
    }
}
~~~

**Crucial:** a retry of an **already-committed** request must not break just because Shipping Quote Service is now down. Since the workflow checks existing reservations before quoting, **replaying a committed reservation** returns the same receipt even while Quote Service returns 503.

If two requests with the **same key** arrive concurrently, both may call Quote before either inserts. Yet **only one transaction writes the reservation and decrements stock**. That trade-off is acceptable when Quote is read-only and the unique key prevents duplicate business state. If Quote had side effects or high cost, **claim/persist an idempotency operation state before the external call** with stronger coordination.

### 9.3. Quote Results Changing Over Time

Shipping rates can change between two concurrent requests sharing a key. Here the transaction that wins the `INSERT` persists its quote on the reservation; the other reads the **committed receipt** without overwriting the price.

In real payment systems, define when quotes lock in, TTLs, currency rounding, and payment authorization. A test asserting only that stock wasn't decremented twice **does not prove quote/payment correctness**.

### 9.4. Database Errors Are Not Automatically Business Rejections

Inside `commitReservation`:

- **`UPDATE` count=0 after successful SQL** → `StockUnavailableException` → business 409.
- **`INSERT` uniqueness conflict** → matching request returns receipt; mismatched payload returns 409.
- **DB connection refused** → Spring `DataAccessResourceFailureException` or equivalent → infrastructure 503.
- **SQL syntax error / unapplied migration** → programming/config 500, never pretend it's 409.
- **Deadlock/serialization failure** → retry the whole transaction properly if policy and idempotency permit.

**Never** write a blanket catch converting `DataAccessException` → `StockUnavailableException`, which masks outages and misleads clients about whether retries could help.

### 9.5. Three DB Invariants Requiring Integration Tests

1. When dependency transport/throttling fails **before the transaction**, stock and reservations stay **unchanged**.
2. When Quote succeeds yet stock is insufficient, the transaction rolls back the reservation insert: **zero orphan rows**.
3. When a reservation committed and the client retries with the same key, stock decrements **once**, reservation row count is **one**, and the receipt stays identical.

Assert these by querying real PostgreSQL **after the service finishes** from a separate transaction—not just Mockito verifications or method return values.

## 10. HTTP Controller, Authentication, and Exception Translation

### 10.1. Controller Extracts Tenant from Authenticated Principal

~~~java
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/reservations")
class ReservationController {
    private final ReservationWorkflow workflow;

    ReservationController(ReservationWorkflow workflow) {
        this.workflow = workflow;
    }

    @PreAuthorize("hasAuthority('SCOPE_reservations.write')")
    @PostMapping
    ResponseEntity<ReservationReceipt> reserve(
            @RequestHeader("Idempotency-Key") UUID requestId,
            @RequestBody ReserveRequest command,
            @AuthenticationPrincipal Jwt jwt) {
        String tenant = jwt.getClaimAsString("tenant_id");
        if (tenant == null || tenant.isBlank()) {
            throw new AccessDeniedException(
                "Verified tenant required"
            );
        }
        ReservationReceipt result = workflow.reserve(
            tenant, requestId, command
        );
        return ResponseEntity
            .status(HttpStatus.CREATED)
            .body(result);
    }
}
~~~

`Idempotency-Key` is bound to `UUID` by Spring MVC. When the header is missing or malformed, binding rejects the request before entering the business service (typically 400—test it). Size and format are constrained directly by the type.

This is a Bearer JWT API; the auth filter must validate **JWT signature/issuer/audience/scopes** per policy. **Never** read `tenantId` from the client's JSON body to key the database.

### 10.2. `SecurityFilterChain` (Stateless API)

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class ReservationApiSecurity {
    @Bean
    SecurityFilterChain security(HttpSecurity http)
            throws Exception {
        http
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS
                )
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/v1/reservations")
                    .authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults())
            );
        return http.build();
    }
}
~~~

`csrf.disable()` here is appropriate strictly because this is a stateless Bearer API not relying on browser cookies/sessions. Never copy it blindly to cookie-based web apps without separate CSRF evaluation.

### 10.3. Error Handler Never Returns Raw Stack Traces

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ReservationErrors {
    @ExceptionHandler(InvalidQuantityException.class)
    ResponseEntity<ProblemDetail> invalid(InvalidQuantityException e) {
        return problem(
            HttpStatus.BAD_REQUEST,
            "Invalid reservation request", "INVALID_QUANTITY"
        );
    }

    @ExceptionHandler(StockUnavailableException.class)
    ResponseEntity<ProblemDetail> stock(StockUnavailableException e) {
        return problem(
            HttpStatus.CONFLICT,
            "Requested quantity is unavailable",
            "STOCK_NOT_AVAILABLE"
        );
    }

    @ExceptionHandler(IdempotencyConflictException.class)
    ResponseEntity<ProblemDetail> key(IdempotencyConflictException e) {
        return problem(
            HttpStatus.CONFLICT,
            "Idempotency key was used with a different request",
            "IDEMPOTENCY_CONFLICT"
        );
    }

    @ExceptionHandler(DependencyBusyException.class)
    ResponseEntity<ProblemDetail> busy(DependencyBusyException e) {
        return problem(
            HttpStatus.SERVICE_UNAVAILABLE,
            "A required service is temporarily unavailable",
            "DEPENDENCY_BUSY"
        );
    }

    @ExceptionHandler(DependencyUnreachableException.class)
    ResponseEntity<ProblemDetail> unreachable(
            DependencyUnreachableException e) {
        return problem(
            HttpStatus.SERVICE_UNAVAILABLE,
            "A required service is temporarily unavailable",
            "DEPENDENCY_UNREACHABLE"
        );
    }

    @ExceptionHandler(DependencyTimeoutException.class)
    ResponseEntity<ProblemDetail> timeout(DependencyTimeoutException e) {
        return problem(
            HttpStatus.GATEWAY_TIMEOUT,
            "A required service did not respond in time",
            "DEPENDENCY_TIMEOUT"
        );
    }

    @ExceptionHandler(BadDependencyResponseException.class)
    ResponseEntity<ProblemDetail> badResponse(
            BadDependencyResponseException e) {
        return problem(
            HttpStatus.BAD_GATEWAY,
            "A required service returned an invalid response",
            "BAD_DEPENDENCY_RESPONSE"
        );
    }

    // CannotGetJdbcConnectionException is a subtype of
    // DataAccessResourceFailureException in Spring JDBC.
    @ExceptionHandler(DataAccessResourceFailureException.class)
    ResponseEntity<ProblemDetail> dbUnavailable(RuntimeException e) {
        return problem(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Database temporarily unavailable",
            "DATABASE_UNAVAILABLE"
        );
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String detail, String code) {
        ProblemDetail body =
            ProblemDetail.forStatusAndDetail(status, detail);
        body.setProperty("code", code);
        return ResponseEntity
            .status(status)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

**Spring MVC exception translation must also handle** JSON binding/validation errors, missing headers, unexpected exceptions, and auth filter failures at their respective layers. **`@RestControllerAdvice` does not automatically catch 401/403 thrown inside `SecurityFilterChain`** before entering MVC; configure an `AuthenticationEntryPoint` and `AccessDeniedHandler` if they must emit the same Problem Details format.

**Note on DB mapping:** driver/pool exception classes vary. Classify infrastructure 503 only for recognized connectivity/availability faults; SQL syntax/programming errors must never be swallowed into capacity errors. When PostgreSQL responds with deadlock or lock timeout, apply dedicated concurrency policies instead of declaring the database down.

### 10.4. The Right Response Is Not Enough If Side Effects Occurred

An HTTP 503 test verifies only the mapping layer. If code accidentally **decremented stock before calling Quote**, a 503 still leaves a corrupted reservation behind. Combine assertions across:

~~~text
HTTP response status + code
PostgreSQL inventory_stock.available
PostgreSQL count(reservations)
HTTP downstream request count / transport state
~~~

Where Kafka/outbox or payments exist, cross-check event intents and remote side effects too. **The right error code with corrupt state is still a severe bug.**

## 11. JUnit + Spring TestContext + PostgreSQL Testcontainers + Real HTTP Sockets

### 11.1. Why Both a Real Database and an HTTP Test Server Are Needed

We want to exercise the path:

~~~text
MockMvc → real Spring SecurityFilterChain
        → real ReservationController/Workflow
        → real RestClient → HTTP socket → test Quote HTTP server
        → real JdbcTemplate → PostgreSQL Testcontainers
        → real ControllerAdvice → public response
~~~

`MockMvc` simulates HTTP ingress inside Spring MVC without **opening an inbound client TCP socket to Reservation API**. However, **Shipping Quote HTTP server** genuinely binds a port and `RestClient` speaks real TCP/HTTP. Tests can therefore separate **downstream HTTP status responses** from **transport failures with no valid response**, while reading real PostgreSQL commits.

To test connection resets/client disconnects at **ingress** or proxy hops, use `@SpringBootTest(webEnvironment=RANDOM_PORT)` with a real HTTP client/gateway or Toxiproxy rather than claiming `MockMvc` tested ingress TCP.

### 11.2. Integration Suite Dependencies

Example build dependencies:

- Spring Boot Web, Spring JDBC, Spring Security Resource Server, and PostgreSQL driver.
- JUnit Jupiter, `spring-boot-starter-test`, `spring-security-test`.
- `org.testcontainers:postgresql` and `org.testcontainers:junit-jupiter`.
- `com.squareup.okhttp3:mockwebserver` in test scope (compatible with your build's OkHttp version).
- Flyway/Liquibase migrations from Section 7 running against real PostgreSQL.

`MockWebServer` provides a real socketed HTTP server with test-controlled responses, delays, and `SocketPolicy`. It is not the production Shipping Service; it tests **client contract and transport** against a controlled HTTP peer.

### 11.3. Test Configuration: Fake Decoder Only for Business-Path Tests

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtException;

@TestConfiguration(proxyBeanMethods = false)
class TestJwtDecoderConfig {
    @Bean
    @Primary
    JwtDecoder testJwtDecoder() {
        return jwt -> {
            throw new JwtException(
                "Use spring-security-test jwt() in this suite"
            );
        };
    }
}
~~~

Tests pass `jwt()` in `MockMvc` to construct an authenticated `Jwt` principal with explicit tenant and authorities. This tests the **filter chain and method authorization along the business path**, without testing **cryptographic signature/issuer/audience verification**. A dedicated security suite must send real signed JWTs in `Authorization` headers to prove `JwtDecoder`.

### 11.4. Class Setup: PostgreSQL and `MockWebServer`

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import okhttp3.mockwebserver.SocketPolicy;
import org.junit.jupiter.api.AfterAll;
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
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Testcontainers
@Execution(ExecutionMode.SAME_THREAD)
@SpringBootTest
@AutoConfigureMockMvc
@Import(TestJwtDecoderConfig.class)
class ReservationFailureClassificationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    enum QuoteScenario {
        OK, RATE_LIMITED, UNAVAILABLE, DOWNSTREAM_UNAUTHORIZED,
        MALFORMED_JSON, INVALID_AMOUNT, DISCONNECT, READ_TIMEOUT
    }

    static final MockWebServer quotes = new MockWebServer();
    static final AtomicReference<QuoteScenario> scenario =
        new AtomicReference<>(QuoteScenario.OK);
    static final AtomicInteger quoteRequests =
        new AtomicInteger();

    static {
        quotes.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                quoteRequests.incrementAndGet();
                if (!request.getPath().startsWith(
                        "/internal/quotes?")) {
                    return new MockResponse().setResponseCode(404);
                }
                return switch (scenario.get()) {
                    case OK -> new MockResponse()
                        .setResponseCode(200)
                        .setHeader("Content-Type", "application/json")
                        .setBody("{\"shippingCents\":490}");
                    case RATE_LIMITED -> new MockResponse()
                        .setResponseCode(429)
                        .setHeader("Retry-After", "3")
                        .setBody("{\"code\":\"THROTTLED\"}");
                    case UNAVAILABLE -> new MockResponse()
                        .setResponseCode(503)
                        .setBody("{\"code\":\"SERVICE_BUSY\"}");
                    case DOWNSTREAM_UNAUTHORIZED -> new MockResponse()
                        .setResponseCode(401)
                        .setBody("{\"error\":\"service credential expired\"}");
                    case MALFORMED_JSON -> new MockResponse()
                        .setResponseCode(200)
                        .setHeader("Content-Type", "application/json")
                        .setBody("{not-valid-json}");
                    case INVALID_AMOUNT -> new MockResponse()
                        .setResponseCode(200)
                        .setHeader("Content-Type", "application/json")
                        .setBody("{\"shippingCents\":-100}");
                    case DISCONNECT -> new MockResponse()
                        .setSocketPolicy(SocketPolicy.DISCONNECT_AT_START);
                    case READ_TIMEOUT -> new MockResponse()
                        .setSocketPolicy(SocketPolicy.NO_RESPONSE);
                };
            }
        });
        try {
            quotes.start();
        } catch (IOException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
        registry.add(
            "app.shipping.base-url",
            () -> quotes.url("/").toString()
        );
    }

    @AfterAll
    static void stopQuoteServer() throws IOException {
        quotes.shutdown();
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;
    @Autowired ReservationWorkflow workflow;

    private final String tenant =
        "tenant-test-" + UUID.randomUUID();
    private final String sku = "SKU-TEST-" + UUID.randomUUID();
    private final UUID requestId = UUID.randomUUID();

    @BeforeEach
    void seed() {
        scenario.set(QuoteScenario.OK);
        quoteRequests.set(0);
        jdbc.update(
            """
            INSERT INTO inventory_stock(
                tenant_id, sku, available, version
            )
            VALUES (?, ?, 5, 0)
            """,
            tenant, sku
        );
    }

    @AfterEach
    void cleanup() {
        jdbc.update(
            "DELETE FROM reservations WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM inventory_stock WHERE tenant_id = ?",
            tenant
        );
    }

    private MvcResult call(UUID key, int qty) throws Exception {
        return mvc.perform(
            post("/v1/reservations")
                .header("Idempotency-Key", key.toString())
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsBytes(
                    new ReserveRequest(sku, qty)
                ))
                .with(jwt()
                    .jwt(claims ->
                        claims.claim("tenant_id", tenant))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_reservations.write"
                        )
                    ))
        ).andReturn();
    }

    private int stock() {
        return jdbc.queryForObject(
            """
            SELECT available FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, tenant, sku
        );
    }

    private int reservations() {
        return jdbc.queryForObject(
            """
            SELECT count(*) FROM reservations
            WHERE tenant_id = ?
            """,
            Integer.class, tenant
        );
    }

    private String errorCode(MvcResult result) throws Exception {
        return json.readTree(
            result.getResponse().getContentAsString()
        ).path("code").asText();
    }
}
~~~

**The test methods in Sections 12–14** belong inside `ReservationFailureClassificationIT` before its closing brace. When copying into a project, merge imports/methods into that single class rather than creating duplicate classes. `MockWebServer` starts in a static initializer so `@DynamicPropertySource` always receives a live URL before Spring builds the context. Never execute tests in this class in parallel since `scenario` and `quoteRequests` are shared state.

**Lifecycle limitation:** Spring TestContext may cache an `ApplicationContext` after this class's `MockWebServer` and `PostgreSQLContainer` stop. If contexts are reused across classes, coordinate lifecycles/unique properties or evict the context cleanly (e.g. `@DirtiesContext`) rather than calling ports on stopped containers.

### 11.5. Why Not Put `@Transactional` on JUnit Methods?

Requests enter via `MockMvc` and the service manages its own transactions. To observe **real post-request commits and rollbacks**, do not wrap JUnit methods in test-managed `@Transactional`; doing so can expose uncommitted rows or auto-roll back fixtures, invalidating durable-state evidence.

**Especially with `RANDOM_PORT` HTTP servers or background workers**, the test thread's transaction never propagates to request threads. Commit fixtures before invoking the API and delete by ownership after workers finish.

## 12. JUnit: Proving Business Errors Differ from System Errors

### 12.1. Valid Request Commits One Reservation

~~~java
@Test
void happyPathCommitsOnceAfterSuccessfulQuote()
        throws Exception {
    MvcResult response = call(requestId, 2);

    assertEquals(201, response.getResponse().getStatus());
    var receipt = json.readTree(
        response.getResponse().getContentAsString()
    );
    assertEquals(
        requestId.toString(),
        receipt.path("requestId").asText()
    );
    assertEquals("RESERVED", receipt.path("status").asText());
    assertEquals(490, receipt.path("shippingCents").asLong());

    assertEquals(3, stock());
    assertEquals(1, reservations());
    assertEquals(1, quoteRequests.get());
    assertEquals(
        1L,
        jdbc.queryForObject(
            """
            SELECT version FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Long.class, tenant, sku
        )
    );
}
~~~

Here `201` is only one assertion layer; the test also confirms Shipping Quote HTTP ran once over the socket and PostgreSQL committed the exact values. Never just mock JDBC to return update count 1 and assume stock decremented.

### 12.2. Invalid Input Rejected Before Dependency Calls or DB Writes

~~~java
@Test
void invalidQuantityIsBusinessInputErrorNotDependencyError()
        throws Exception {
    MvcResult response = call(requestId, 0);

    assertEquals(400, response.getResponse().getStatus());
    assertEquals("INVALID_QUANTITY", errorCode(response));
    assertEquals(5, stock());
    assertEquals(0, reservations());
    assertEquals(0, quoteRequests.get());
}
~~~

If the service called Shipping Quote when `quantity=0`, it would waste dependency capacity and risk masking input errors as 503 when downstream is busy. Asserting `count=0` guards **validation-before-I/O**.

### 12.3. Insufficient Stock: HTTP 409 and Transaction Rollback

~~~java
@Test
void insufficientStockIsBusinessRejectionWithRollback()
        throws Exception {
    MvcResult response = call(requestId, 9);

    assertEquals(409, response.getResponse().getStatus());
    assertEquals("STOCK_NOT_AVAILABLE", errorCode(response));
    assertEquals(5, stock());
    assertEquals(0, reservations());
    assertEquals(1, quoteRequests.get());
}
~~~

**Key point:** Shipping Quote returned a valid response; PostgreSQL ran the conditional `UPDATE` and found zero matching rows. This is neither an HTTP timeout nor a connection error. Because `INSERT reservations` + conditional `UPDATE inventory_stock` share one transaction, the reservation insert rolls back cleanly when stock is short.

### 12.4. Idempotency Replay When Downstream Later Overloads

~~~java
@Test
void replayAfterCommittedSuccessDoesNotCallBusyDependency()
        throws Exception {
    MvcResult first = call(requestId, 2);
    assertEquals(201, first.getResponse().getStatus());
    assertEquals(1, quoteRequests.get());

    scenario.set(QuoteScenario.RATE_LIMITED);
    MvcResult replay = call(requestId, 2);

    assertEquals(201, replay.getResponse().getStatus());
    assertEquals(
        json.readTree(first.getResponse().getContentAsString()),
        json.readTree(replay.getResponse().getContentAsString())
    );
    assertEquals(3, stock());
    assertEquals(1, reservations());
    assertEquals(
        1, quoteRequests.get(),
        "Replay must not call quote service again"
    );
}
~~~

**Evidence level:** DB holds one reservation and decremented stock once; retrying with the same idempotency key returns the stored receipt without requiring Quote Service to still be healthy afterward.

### 12.5. Same Idempotency Key with Different Payload

~~~java
@Test
void replayWithDifferentPayloadIsConflictNotSecondWrite()
        throws Exception {
    assertEquals(201, call(requestId, 2)
        .getResponse().getStatus());
    MvcResult rejected = call(requestId, 3);

    assertEquals(409, rejected.getResponse().getStatus());
    assertEquals("IDEMPOTENCY_CONFLICT", errorCode(rejected));
    assertEquals(3, stock());
    assertEquals(1, reservations());
    assertEquals(1, quoteRequests.get());
}
~~~

This is a **business conflict** grounded in committed data, not a DB connection fault. Callers wanting to reserve a different amount must start a new operation with a new idempotency key per contract.

### 12.6. Authentication Failure Creates Zero Side Effects

~~~java
@Test
void anonymousClientCannotReserveOrCallDependency()
        throws Exception {
    MvcResult response = mvc.perform(
        post("/v1/reservations")
            .header("Idempotency-Key", requestId.toString())
            .contentType(MediaType.APPLICATION_JSON)
            .content(json.writeValueAsBytes(
                new ReserveRequest(sku, 2)
            ))
    ).andReturn();

    assertEquals(401, response.getResponse().getStatus());
    assertEquals(5, stock());
    assertEquals(0, reservations());
    assertEquals(0, quoteRequests.get());
}
~~~

This exercises the **real `SecurityFilterChain`** without validating JWT signatures because `jwt()` was omitted on the anonymous call and mocked in the decoder. Cookie/CSRF session apps follow different middleware ordering and need dedicated security tests.

### 12.7. When SKU Is Absent, Do Not Guess Dependency Outage

With this schema and SQL, the conditional `UPDATE` returns `count=0` for both:

- SKU not found under the tenant.
- SKU exists with insufficient `available`.

The API returns a unified public code `STOCK_NOT_AVAILABLE` so callers cannot probe whether a SKU exists in another tenant; that is a domain/privacy choice. Another app might return 404 for unknown SKUs and 409 for low stock if catalog enumeration isn't restricted.

**Only when SQL executed cleanly may you classify on `count=0`.** A SQL exception from a down database must never masquerade as a missing SKU.

## 13. JUnit: HTTP 429/503, Disconnects, Timeouts, and Invalid Schemas

### 13.1. Downstream Returns 429: API Returns Dependency Busy, Not Client Quota

~~~java
@Test
void downstream429MeansDependencyBusyNotClientRateLimit()
        throws Exception {
    scenario.set(QuoteScenario.RATE_LIMITED);

    MvcResult response = call(requestId, 2);

    assertEquals(503, response.getResponse().getStatus());
    assertEquals("DEPENDENCY_BUSY", errorCode(response));
    assertEquals(5, stock());
    assertEquals(0, reservations());
    assertEquals(1, quoteRequests.get());
    assertFalse(response.getResponse().getContentAsString()
        .contains("THROTTLED"));
}
~~~

Downstream returned a **real HTTP response** with status 429 and `Retry-After: 3`. Inventory maps it to 503 because it reflects **shared internal dependency capacity**, with zero evidence the caller exceeded Inventory's quota. The public body never echoes raw downstream JSON.

If an application chooses to emit a public `Retry-After` header, the handler needs **explicit config and safe clamping**; the sample advice omits that header. Never assert a header you haven't implemented.

### 13.2. Downstream HTTP 503: Same Overload/Unavailable Family

~~~java
@Test
void downstream503ProducesBusyCodeWithoutDatabaseWrite()
        throws Exception {
    scenario.set(QuoteScenario.UNAVAILABLE);

    MvcResult response = call(requestId, 2);

    assertEquals(503, response.getResponse().getStatus());
    assertEquals("DEPENDENCY_BUSY", errorCode(response));
    assertEquals(5, stock());
    assertEquals(0, reservations());
    assertEquals(1, quoteRequests.get());
}
~~~

Downstream HTTP 503 signals temporary inability to serve, **without proving** whether the cause is CPU saturation, maintenance, or another upstream outage. Shipping Service's own metrics/health distinguish those.

### 13.3. A Downstream 401 Is Not a Client 401

~~~java
@Test
void downstreamServiceCredentialFailureIsNotClient401()
        throws Exception {
    scenario.set(QuoteScenario.DOWNSTREAM_UNAUTHORIZED);

    MvcResult response = call(requestId, 2);

    assertEquals(502, response.getResponse().getStatus());
    assertEquals("BAD_DEPENDENCY_RESPONSE", errorCode(response));
    assertEquals(5, stock());
    assertEquals(0, reservations());
    assertFalse(response.getResponse().getContentAsString()
        .contains("service credential expired"));
}
~~~

In production, fire a dedicated `DOWNSTREAM_SERVICE_AUTH_FAILURE` operational alert instead of burying it solely in Bad Gateway metrics, while keeping the public body generic. Forcing the end user to log out or refresh their token will not fix an expired service-to-service credential.

### 13.4. HTTP 200 with Broken JSON Is Not Business Success

~~~java
@Test
void malformedQuoteResponseIsProtocolFailureNotZeroPrice()
        throws Exception {
    scenario.set(QuoteScenario.MALFORMED_JSON);

    MvcResult response = call(requestId, 2);

    assertEquals(502, response.getResponse().getStatus());
    assertEquals("BAD_DEPENDENCY_RESPONSE", errorCode(response));
    assertEquals(5, stock());
    assertEquals(0, reservations());
}

@Test
void quoteWithInvalidAmountIsNotAValidBusinessQuote()
        throws Exception {
    scenario.set(QuoteScenario.INVALID_AMOUNT);

    MvcResult response = call(requestId, 2);

    assertEquals(502, response.getResponse().getStatus());
    assertEquals("BAD_DEPENDENCY_RESPONSE", errorCode(response));
    assertEquals(5, stock());
    assertEquals(0, reservations());
}
~~~

A test asserting only **HTTP 200 from Shipping Quote** misses **corrupted or negative payloads**. Boundary adapter validation stops nonsense quotes from committing to reservations.

### 13.5. Socket Disconnect Before HTTP Response

~~~java
@Test
void socketDisconnectIsTransportNotBusinessStockError()
        throws Exception {
    scenario.set(QuoteScenario.DISCONNECT);

    MvcResult response = call(requestId, 2);

    // With pinned SimpleClientHttpRequestFactory and SocketPolicy:
    // disconnect carries no HTTP status.
    assertEquals(503, response.getResponse().getStatus());
    assertEquals(
        "DEPENDENCY_UNREACHABLE", errorCode(response)
    );
    assertEquals(5, stock());
    assertEquals(0, reservations());
    assertTrue(quoteRequests.get() >= 1);
}
~~~

**Compatibility note:** socket disconnects may be transparently retried by HTTP clients at the transport layer or surface as different `IOException`/EOF types across JDK/OkHttp versions. Pin HTTP client + stub versions and verify once in your real stack; if unpinned, assert **503/504 as valid failure classes per contract** plus DB invariants, then inspect the root exception rather than warping app code to force one exception type.

### 13.6. Read Timeout Differs from Downstream Returning 504

~~~java
@Test
void readTimeoutProducesTransportTimeoutCodeAndNoWrite()
        throws Exception {
    scenario.set(QuoteScenario.READ_TIMEOUT);

    MvcResult response = call(requestId, 2);

    assertEquals(504, response.getResponse().getStatus());
    assertEquals("DEPENDENCY_TIMEOUT", errorCode(response));
    assertEquals(5, stock());
    assertEquals(0, reservations());
    assertTrue(quoteRequests.get() >= 1);
}
~~~

`SocketPolicy.NO_RESPONSE` holds the socket open without replying. `RestClient`'s read timeout here is 500 ms; tests need an overall deadline larger than the configured timeout without asserting tight millisecond bounds on shared CI runners.

Distinguish this from **Quote Service returning HTTP 504**: that is an HTTP response from downstream/gateway, whereas this test is **the caller timing out while waiting for a response**. Both may publicly return 504 per contract, while logs/metrics must separate `UPSTREAM_HTTP_504` from `TRANSPORT_READ_TIMEOUT` so operators treat the right cause.

### 13.7. What the Suite Has Proven

| Evidence | Covered? | Notes |
|---|---|---|
| Real Spring MVC/controller/error advice | Yes | `MockMvc` inside `SpringBootTest` |
| Real PostgreSQL schema, SQL, transactions | Yes | `PostgreSQLContainer` |
| HTTP quote dependency over real TCP/HTTP | Yes | Socket-listening `MockWebServer` |
| Downstream 429/503 response handling | Yes | No Mockito on client |
| Socket disconnect / read timeout | Yes for pinned client/stub | Not the full production network |
| JWT cryptographic signature verification | **No** | `jwt()` test postprocessor |
| Full ingress network / gateway TLS behavior | **No** | `MockMvc` opens no ingress socket |
| Kafka events / consumer / idempotency | **No** | No Kafka in this example |
| Local DB pool saturation | **No** | Needs a dedicated test |
| Production rate limits / circuit breaker | **No** | Not yet wired into the sample app |

**Testing multiple 5xx categories does not prove the system self-heals.** Proving retries, circuit breakers, or bulkheads requires wiring those policies and testing their state transitions under controlled load/faults.

## 14. Concurrency and Uncertain Outcomes After Commit

### 14.1. Two Requests with Different Keys Competing for the Last Unit

To confirm business rejections don't break under database races, seed a fixture with 1 unit remaining. Two requests for the same tenant and SKU with **distinct idempotency keys** start concurrently:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

@Test
void competingCommandsCannotBothReserveTheLastUnit()
        throws Exception {
    jdbc.update(
        """
        UPDATE inventory_stock
        SET available = 1
        WHERE tenant_id = ? AND sku = ?
        """,
        tenant, sku
    );

    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);

    Callable<Boolean> first = () ->
        runCompetingCommand(ready, start, UUID.randomUUID());
    Callable<Boolean> second = () ->
        runCompetingCommand(ready, start, UUID.randomUUID());

    try {
        Future<Boolean> a = pool.submit(first);
        Future<Boolean> b = pool.submit(second);
        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();

        int successful = (a.get(10, TimeUnit.SECONDS) ? 1 : 0)
            + (b.get(10, TimeUnit.SECONDS) ? 1 : 0);

        assertEquals(1, successful);
        assertEquals(0, stock());
        assertEquals(1, reservations());
    } finally {
        start.countDown();
        pool.shutdownNow();
    }
}

private boolean runCompetingCommand(
        CountDownLatch ready,
        CountDownLatch start,
        UUID newRequestId) throws Exception {
    ready.countDown();
    if (!start.await(5, TimeUnit.SECONDS)) {
        throw new IllegalStateException("Start barrier timed out");
    }

    try {
        workflow.reserve(
            tenant, newRequestId,
            new ReserveRequest(sku, 1)
        );
        return true;
    } catch (StockUnavailableException expected) {
        return false;
    }
}
~~~

PostgreSQL coordinates `UPDATE ... WHERE available >= qty`. One transaction updates the row; the second re-evaluates the condition, gets 0 updated rows, and throws business rejection. **Never assume every SQL isolation level or database engine matches PostgreSQL**, especially with `SELECT`-then-`UPDATE` or caches.

**Limitation:** `CountDownLatch` only launches both tasks close together; it doesn't force interleaving right at the SQL `UPDATE`. For deterministic interleaving, place a controlled test hook/barrier immediately before the SQL statement with timeouts and `finally` so CI never hangs.

### 14.2. Two Requests with the Same Idempotency Key

~~~text
Request A: key=K, sku=S, quantity=2
Request B: key=K, sku=S, quantity=2

Both A and B see no reservation in DB.
Both may call quote GET.
A INSERTs reservation K, UPDATEs stock, COMMITs.
B hits ON CONFLICT DO NOTHING, reads A's reservation.
→ Only one transaction mutates stock.
~~~

Because `UNIQUE (tenant_id, request_id)` lives in the database, no process-local `synchronized` block is needed—local Java locks don't protect multi-pod deployments anyway.

If B uses the same key with `quantity=3`, it reads A's row and returns `409 IDEMPOTENCY_CONFLICT`. If B lacks tenant authorization, identity checks must reject before even reading A's receipt.

### 14.3. HTTP Response Lost After Commit

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Reservation API
    participant D as PostgreSQL
    C->>A: POST key=K
    A->>D: INSERT reservation + UPDATE stock
    D-->>A: COMMIT successful
    A--xC: Connection reset before 201 response
    Note over C: Uncertain whether reservation was created
    C->>A: Retry POST key=K, same payload
    A->>D: SELECT reservation by tenant+K
    D-->>A: Existing receipt
    A-->>C: 201 same reservationId
~~~

An **uncertain outcome** at the client **is not a business failure**; the server may have committed. Idempotency and status-lookup endpoints let callers converge safely.

The test in Section 12.4 simulates **committed then replayed while dependency fails**, without **cutting a real ingress TCP response**. To prove response loss at the socket layer, run `RANDOM_PORT`, inject a proxy/fault hook right after DB commit, and drop the connection—that is a dedicated ingress transport integration test.

### 14.4. Retrying After a Database Commit Timeout

SQL `COMMIT` can also leave the caller without confirmation when the DB connection drops. Never naively infer **`SQLException` during commit ⇒ guaranteed transaction rollback**.

With a durable operation ID:

1. Once the DB returns, query the record by **tenant + idempotency key**.
2. If found with matching payload → return receipt.
3. If absent, evaluate transaction state and retry policy per contract; if an earlier transaction could still be in flight, races can remain.
4. Never generate a fresh idempotency key when retrying an existing operation.

Systems needing `IN_PROGRESS`/`SUCCEEDED`/`FAILED` across long operations require a dedicated operations table; a single reservation unique constraint suffices only for synchronous flows like this demo.

### 14.5. Never Let Timeouts Mask Stock Status

When Quote Service times out, the API returns dependency timeout before touching the DB transaction. It **lacks data to judge stock**. Never convert that timeout into `STOCK_NOT_AVAILABLE` just because a stale cache or default `false` returned zero.

**Business rejection can only be declared when the business rule was actually evaluated against authoritative data.**

## 15. Context-Aware Retries Without Triggering Retry Storms

### 15.1. Safe Retries Require Multiple Conditions Together

Before retrying, ask:

1. Is the operation **read-only/idempotent**? If not, is there a real idempotency key and deduplication?
2. Is the error plausibly **transient**? DNS misconfigurations and invalid certificates don't self-heal in milliseconds.
3. Is there remaining **deadline/budget** across the whole workflow?
4. Is there a **`Retry-After`/throttling** signal?
5. Is another layer (gateway, client SDK, service mesh) already retrying?
6. Will extra attempts saturate an already unhealthy dependency?

If any answer fails, **fail fast** is safer than automatic retries.

### 15.2. Example Finite Retry Budget

Suppose the public gateway gives each request at most **1,000 ms**. Illustrative allocation:

~~~text
In-process validation + DB idempotency lookup: ≤ 50 ms (target)
Quote attempt 1: timeout ≤ 250 ms
Backoff/jitter (if transient): ~80–150 ms
Quote attempt 2: timeout ≤ 250 ms
DB business commit: remaining budget ~150–300 ms
Response serialization/network: remainder
~~~

This is an illustrative budget split, not a default SLA or guarantee each step meets its cap. **Total connect/read timeouts across all retries must stay inside the overall deadline**, backed by cancellation and real elapsed-time checks rather than adding independent timeouts past the gateway cutoff.

### 15.3. Exponential Backoff and Full Jitter

For retry number \(n\):

\[
\text{cap}(n)=\min(B_{\max},B_0\times2^n),\qquad
\text{delay}(n)\sim U(0,\text{cap}(n))
\]

E.g., `B0=100 ms`, `Bmax=2 s`. Full jitter stops clients from synchronizing retries. Still, backoff helps only when **the error is worth retrying** and budget remains—never use it to retry `INVALID_QUANTITY` or `IDEMPOTENCY_CONFLICT`.

### 15.4. Cross-Layer Retry Amplification

~~~text
Client retries up to 3 times
  × API gateway retries up to 3 times
  × Reservation Service retries Quote 3 times
  = up to 27 downstream attempts for a single initial intent
~~~

Under dependency overload, such amplification fuels **retry storms**. Pick one controlled retry owner, propagate deadlines/cancellation, and cap total attempts via a **shared retry budget** where architecture allows.

### 15.5. HTTP 429 Throttling Is Not an Invitation to Retry Immediately

When Quote Service returns 429 with `Retry-After`:

- Never immediately retry inside the same request just to "check if it cleared."
- Never make all pods sleep exactly 3 seconds and stampede together.
- Never exceed the HTTP caller's deadline.
- If the endpoint is read-only and callers handle eventual retries, returning 503 appropriately lets callers back off.
- Track repeated throttling and scale capacity or reduce concurrency by root cause instead of raising attempt counts.

### 15.6. Idempotency Protects Correctness, Not Free Capacity

Even with idempotency on Quote GET or Payment POST, firing 10 retries still burns network, CPU, connection pools, and sometimes write capacity downstream. **Idempotency protects correctness**, it is not a license for unbounded retries.

## 16. Circuit Breaker, Bulkhead, and Rate Limiter: Three Distinct Mechanisms

### 16.1. Circuit Breakers Are Not Retries

A **circuit breaker** monitors recent failures and transitions states:

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure rate/slow calls exceed threshold
    OPEN --> HALF_OPEN: Wait interval elapses
    HALF_OPEN --> CLOSED: Probe calls pass criteria
    HALF_OPEN --> OPEN: Probe calls fail
~~~

- **CLOSED:** lets requests pass and records metrics.
- **OPEN:** fast-fails requests instead of piling load on the dependency; typically surfaced as a temporary error of **this API**.
- **HALF_OPEN:** admits bounded probe requests to test recovery.

Circuit breakers **do not distinguish business errors from transport errors** if your exception predicate is misconfigured. For example, `STOCK_NOT_AVAILABLE` is a PostgreSQL business outcome—never count it against the Shipping Quote circuit's availability.

### 16.2. Illustrative Resilience4j Configuration

When using Spring Boot with version-compatible **Resilience4j** starter/Actuator/AOP:

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      shippingQuote:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 10
        minimumNumberOfCalls: 5
        failureRateThreshold: 50
        waitDurationInOpenState: 5s
        permittedNumberOfCallsInHalfOpenState: 2
  bulkhead:
    instances:
      shippingQuote:
        maxConcurrentCalls: 8
        maxWaitDuration: 0ms
~~~

**Important note:** YAML alone only supplies config **if Resilience4j is wired in**; it does **not** automatically wrap `ShippingQuoteClient` just from property presence. Apply decorators/aspects or wiring, test exception translation (`CallNotPermittedException`, `BulkheadFullException`), and position circuits/bulkheads outside retries per policy.

Thresholds like 10 calls, 50%, 5 seconds, and 8 concurrent calls are illustrative. Production tuning requires analyzing traffic, latency distributions, partial outages, and false-trip risks.

### 16.3. Bulkheads Cap Concurrent Calls

A **bulkhead** uses semaphores, bounded pools, or queues to stop one slow dependency from consuming all threads and connections.

~~~text
Quote dependency slows down
  → at most 8 concurrent requests calling Quote
  → 9th request: no permit available
  → fail fast DEPENDENCY_BUSY or LOCAL_CAPACITY_EXHAUSTED
  → prevents opening 50+ connections and crashing the service
~~~

A bulkhead test should:

1. Configure the HTTP mock server to respond **slowly under barrier control**.
2. Launch 8 requests and hold them at the boundary after acquiring permits.
3. Send a 9th request.
4. Assert the 9th fails fast and **never hits the downstream socket**.
5. Release the 8 requests and assert all permits return on both success and exception.
6. Read back the database to confirm rejected requests created zero reservations.

Never use arbitrary `Thread.sleep` to "prove the bulkhead is full"; use barriers, hooks, and counters with bounded deadlines and `finally` so CI never hangs.

### 16.4. Rate Limiters Differ from Bulkheads

- **Rate limiters** bound **requests per unit time** (e.g., 50 requests/second).
- **Bulkheads** bound **concurrent in-flight requests** holding resources (e.g., max 8 active HTTP calls).
- **Circuit breakers** trip when failure/slow-call rates indicate dependency degradation.
- **Retries** issue extra attempts under allowed error conditions.
- **Timeouts** cap wait times for a single step.

Systems often need all five, each with distinct goals and failure semantics. Raising a rate limit won't save an exhausted connection pool if downstream latency jumps from 100 ms to 10 seconds.

### 16.5. Estimating Concurrency via Little's Law

Approximately in steady state:

\[
L = \lambda W
\]

Where **L** is average active/queued work, **λ** is arrival throughput in requests/second, and **W** is average latency in seconds. For instance, 100 req/s at 0.5 s latency requires roughly **50 concurrent operations** on average.

If latency spikes to 5 s while arrival stays 100/s, required concurrency rises toward ~500, overflowing a 64-connection pool. Resulting timeouts and full pools reflect **saturation**, not bad user input.

**Separate steady state from overload:** Little's Law alone neither yields an optimal pool size nor proves saturation occurred; verify with real metrics and controlled load tests.

### 16.6. Fast-Fail on OPEN/FULL States

When a circuit is OPEN or a bulkhead is FULL, the API may return `503 DEPENDENCY_BUSY` per contract. When the API's own per-user quota trips, return `429 RATE_LIMITED`. Never blame the caller for rate-limiting just because a shared upstream breaker is OPEN.

**Never fall back to `shippingCents=0`** when Quote Service is down unless the business explicitly approves free shipping and accepts the financial impact. Meaningless fallbacks convert availability outages into persistent pricing bugs.

### 16.7. Testing Circuit Breakers by State, Not Luck

A Resilience4j integration suite can:

- Configure a small sliding window and explicit `minimumNumberOfCalls` in the test profile.
- Have the HTTP stub return 503 exactly N times.
- Assert the circuit transitioned OPEN via `CircuitBreakerRegistry` or metrics.
- Send another request and assert Quote HTTP call count **does not increase**.
- Advance time/probe deterministically without long sleeps, using controllable clocks/schedulers where supported.
- Confirm business 409s and input 400s do not count as dependency failures.
- Ensure half-open behavior produces zero unexpected DB reservations.

This suite requires **real wired Resilience4j**; never claim coverage from the base tests in Sections 11–13 where `RestClient` isn't wrapped by a breaker.

## 17. Dependency Overload vs. Local Capacity Exhaustion

### 17.1. Three Places Where the Same 503 Symptom Can Originate

~~~text
Client
  → API Gateway (may rate-limit/shed load before app)
  → Reservation Service (bulkhead/HTTP pool may be full)
  → Quote Service (may return 429/503)
~~~

A **public 503** can originate at any tier. If the request **never shows up in app access logs**, the gateway/proxy rejected it. If the app logs a pool-acquisition error before sending, Quote Service never saw it. If Quote Service truly returned 503, outbound metrics record that exact upstream status.

### 17.2. Signals Identifying Saturation

| Component | What to Measure | Overload Signature |
|---|---|---|
| Tomcat/Jetty server | Active threads, queue, accept/reject | Growing queues, rising response latency |
| `WebClient`/HTTP client | Active/idle/pending connections, acquire time | Acquire timeouts even while downstream receives nothing |
| HikariCP | Active, idle, pending, max, connection timeouts | Pending threads climb while active hits max |
| PostgreSQL | Active sessions, locks, wait events, `max_connections` | Lock waits/pool exhaustion, rising tx latency |
| Quote Service | Requests/s, in-flight, CPU, backlog, 429/503 | Explicit load shedding |
| Kafka producer | Buffer usage, request latency, broker throttles | Future timeouts / buffer exhaustion |
| Circuit breaker | OPEN/HALF_OPEN, failure/slow rates | High fast-fail counts |
| Rate limiter | Rejected tokens/requests by policy | User quota vs. shared protection |

A **connect timeout** may indicate network loss or a remote server too overloaded to accept connections. Never declare overload without corroborating capacity/correlation metrics.

### 17.3. HikariCP: Local Pool Full Differs from PostgreSQL Down

With pool max=2:

~~~text
JDBC connection A holds a long transaction
JDBC connection B holds a long transaction
Request C calls DataSource.getConnection()
  → waits connectionTimeout
  → connection unavailable to caller
PostgreSQL server is alive and serving queries for A and B
~~~

Here the fault is **local caller/pool capacity**, even though Spring throws an exception in the connection-unavailable family. Fix with **shorter transaction scopes, pool sizing, query/lock tuning, and concurrency caps**, rather than restarting PostgreSQL.

In pool-exhaustion tests, use an **isolated `ApplicationContext`/`DataSource`** with small `maxPoolSize` and `connectionTimeout`, hold connections with barriers, and issue a third request. Never exhaust a pool shared with other JUnit tests.

### 17.4. Database Lock Contention Can Masquerade as Overload

If Transaction A holds a row lock and B waits too long:

- B may hit a PostgreSQL lock timeout/cancellation.
- An HTTP client may see gateway 504 before the DB query completes.
- If B retries immediately, it queues behind the lock again and slows B/C/D further.

Track **lock waits, slow queries, transaction durations, and pending pool requests**. Integration tests can open two independent transactions and hold locks via latches/hooks rather than shrinking timeouts to 10 ms hoping a race happens.

### 17.5. Load Shedding Should Prioritize Safe Paths

When Quote Service saturates, the API may shed new traffic to protect health. Consider:

- **Idempotent replays of committed reservations** can serve receipts from DB without calling Quote; do not block them behind a global circuit.
- **Health/read-only endpoints** may need separate resource budgets.
- Requests holding active operations/transactions must not be aborted recklessly once side effects occurred.
- Retries/background jobs may need pools isolated from synchronous traffic.

This connects directly to `ReservationWorkflow`'s ordering: **checking the idempotency record before calling dependencies** improves resilience under overload.

## 18. When Dependencies Mutate State: Timeouts Become a Consistency Problem

### 18.1. Side-Effecting Payment API Example

After reserving stock, suppose the system calls:

~~~http
POST /payments/charge
Idempotency-Key: pay-ORD-501
Content-Type: application/json

{
  "orderId": "ORD-501",
  "amountCents": 199900,
  "currency": "VND"
}
~~~

If the payment API commits the charge and the HTTP response drops, the caller observes a **transport read timeout**. Meanwhile:

~~~text
Payment provider: CHARGED
Reservation API: no response received
Client: sees 504, may retry
~~~

**Never classify this as `PAYMENT_DECLINED`**, because no trustworthy business rejection arrived. Retrying `POST /payments/charge` with a new payment ID risks charging the user twice.

### 18.2. Three Payment Outcomes to Separate

| Payment Outcome | What Is Known | Safe Action |
|---|---|---|
| Provider returns contractual `DECLINED` business code | Payment method declined | Record business failure; never retry as network glitch |
| Provider returns `429/503` before processing per contract | Capacity/throttling | Backoff, queue retry with same idempotency/deadline |
| Provider gives no response after request likely arrived | **UNKNOWN** | Query status by `paymentId`/idempotency key; never declare failed |

Persist these states in a `payment_operations` table:

~~~sql
CREATE TABLE payment_operations (
    payment_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    order_id VARCHAR(120) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    status VARCHAR(30) NOT NULL
        CHECK (status IN (
            'PENDING', 'CONFIRMED', 'DECLINED', 'UNKNOWN'
        )),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (tenant_id, idempotency_key)
);
~~~

This schema illustrates workflow state only; production adds amount/currency, provider transaction ID, attempt counters, results, and reconciliation/audit fields. Everything must be tenant-scoped; never allow caller-supplied `paymentId`s to read another tenant's operation.

### 18.3. External API Calls Are Not Covered by `@Transactional`

~~~java
@Transactional
void chargeAndSave() {
    paymentClient.charge(...);
    paymentRepository.markConfirmed(...);
}
~~~

If the DB rolls back after the provider charged, the local transaction **cannot refund the charge**. Even with Spring Kafka transactions or without JTA/XA, there is no automatic distributed atomicity across an external payment gateway.

A robust design:

1. Commit **operation intent** alongside business state/outbox in the database.
2. Have a worker send the payment request with a **stable idempotency key**.
3. On explicit provider outcome, update `CONFIRMED`/`DECLINED` transactionally.
4. On timeout, persist `UNKNOWN`/retryable state per policy and **query payment status**.
5. Use sagas/compensation when refunds or reservation cancellations are required.
6. Never let client retries mint new payment keys for an existing operation.

### 18.4. Fault Injection for Ambiguous Payment Outcomes

A high-value integration test:

~~~text
Given payment operation PENDING, key K
And test Payment Server receives POST K and commits "charged K" to its own DB
When server closes socket after commit but before sending response
Then Reservation/Payment Service does NOT mark DECLINED
And operation is saved as UNKNOWN or equivalent retryable state
When reconciler queries status for K
Then provider returns CONFIRMED
And local DB transitions to CONFIRMED exactly once
And zero second charges exist with any other key
~~~

If you only mock `PaymentClient` to throw `SocketTimeoutException` before writing anything, you never test **provider side effect already occurred**. Use a remote fake HTTP server with **real state** injecting faults after remote commit, or a sandbox supporting idempotency/status lookups.

### 18.5. Kafka Has Ambiguous Outcomes Too

~~~text
PostgreSQL business COMMIT + INSERT outbox eventId E
Outbox publisher sends Kafka record E
Kafka appends record E
Publisher loses ACK → timeout
Publisher retries E
Kafka may contain two copies of E
Consumer deduplicates by eventId
~~~

This is no reason to flip the business outcome from `RESERVED` to `STOCK_NOT_AVAILABLE`. The outbox preserves publish intent and idempotent consumers absorb duplicates; if the broker overloads, the publisher manages its backlog and retries independently.

**Producer ACK ≠ consumer processed.** An outbox row marked `PUBLISHED` reflects only broker acknowledgement per config; it does not prove Order Service committed its projection.

### 18.6. Consumer Error Classification Must Stay Consistent Too

When a Kafka consumer processes an event:

- Unsupported payload schema version: **protocol/contract error**, route to DLT/quarantine per policy.
- Valid event rejected by business rule: **business rejection**, optionally emit compensation/rejection event.
- PostgreSQL connection unavailable: **dependency failure**, retry/backoff without prematurely committing offsets.
- Consumer overloaded / worker pool full: **capacity failure**, throttle parallelism or pause partitions appropriately.
- Failure after consumer DB commit before Kafka offset commit: **possible redelivery**, inbox idempotency protects side effects.

Never commit offsets and drop messages just because "it threw in the service"; enforce explicit retry, DLT, and ordering policies.

## 19. Security When Translating Errors and Deciding Retries

### 19.1. Error Handling Must Never Leak Secrets

Services routinely handle sensitive data:

- `Authorization` Bearer JWTs, refresh tokens, session cookies.
- Internal HTTP URLs, private IPs, DNS names, service credentials.
- JDBC URLs and SQL statements containing PII.
- Kafka topics/keys carrying tenant/user IDs and payloads.
- Stack traces, trace baggage, raw request/response bodies.

Public Problem Details must carry only **safe error codes and generic details**, never technical internals. `traceId` is a correlation handle, not a substitute for authentication or authorization.

### 19.2. Ordering Validation, Security, and Dependency Calls

Unauthenticated requests must never consume Shipping Quote capacity or probe stock availability. Test:

~~~text
Given client has no JWT
When POST /v1/reservations
Then HTTP 401
And zero HTTP calls to Quote Service
And zero INSERT reservation or UPDATE stock
~~~

With a valid JWT lacking required scope, return 403 per policy with **zero side effects**. If a JWT omits the tenant claim, fail closed rather than defaulting to `"public"`.

**Never run circuit breakers ahead of authentication as a prefilter leaking dependency health to unauthenticated users** unless explicitly required by the public API.

### 19.3. Resource Enumeration and Business Errors

When a SKU belongs to `tenant-B` and `tenant-A` queries it, never return:

~~~json
{
  "code": "STOCK_NOT_AVAILABLE",
  "detail": "SKU exists and has 12 units in tenant-B"
}
~~~

Filter SQL queries by `tenant_id` and return uniform messages for missing vs. low-stock SKUs to prevent resource enumeration. Test using **the same SKU across two tenants** with different stock counts, not just one tenant.

### 19.4. `Retry-After` and External Headers Are Untrusted Input

Downstream headers and bodies must never dictate public responses blindly:

- Never copy `Set-Cookie`, `Authorization`, or `Location` from dependencies to clients.
- Never echo reverse-proxy HTML debug pages or stack traces.
- If `Retry-After` parses to an invalid or extreme value, ignore or clamp per local policy.
- If downstream responds with a redirect, ensure client policies forbid blindly forwarding service credentials to arbitrary hosts.
- Never pass client-controlled URLs/hostnames as dependency targets (SSRF risk).

**The API owns its public error contract**—never delegate API design to untrusted downstream error bodies.

### 19.5. Never Fall Back to Stale Data Unless Permitted by Business Rules

When Shipping Quote is down, cached quotes are acceptable only when the contract defines **TTL, currency, region, tenant, and price validity**—never grab another tenant's cached quote.

When Inventory DB is down, never read stale Redis stock caches to approve and commit reservations outside the authoritative DB. Doing so causes overselling, corrupted ledgers, and bypassed limits.

Fallbacks require **explicit business semantics**, dedicated tests for staleness/tenant isolation, and verified return to primary paths upon recovery.

## 20. Fault Injection Matrix: Testing at the Right Failure Boundaries

### 20.1. Matrix by Injection Point and Required Observations

| Fault Injection Point | Technique | Expected HTTP / Contract | Business DB Invariant | Evidence Level |
|---|---|---|---|---|
| Input `quantity=0` | Invalid request via `MockMvc` | 400 `INVALID_QUANTITY` | Stock/rows unchanged | MVC + service + PostgreSQL |
| Insufficient stock | Low `available` PostgreSQL fixture | 409 `STOCK_NOT_AVAILABLE` | `INSERT` rolled back, stock non-negative | Real DB transaction |
| Idempotency key replay | Resend same key/payload | Same receipt | One reservation, one stock decrement | Real DB `UNIQUE` |
| Key replay, different payload | Same key, different quantity | 409 `IDEMPOTENCY_CONFLICT` | No second mutation | Real DB |
| Downstream returns 429 | `MockWebServer` HTTP 429 + `Retry-After` | 503 `DEPENDENCY_BUSY` | No mutation | Real outbound HTTP |
| Downstream returns 503 | `MockWebServer` HTTP 503 | 503 `DEPENDENCY_BUSY` | No mutation | Real outbound HTTP |
| Downstream returns 401 | `MockWebServer` HTTP 401 | 502 or internal error contract | No mutation; no client logout | Real outbound HTTP |
| Downstream malformed JSON | 200 + invalid body | 502 `BAD_DEPENDENCY_RESPONSE` | No mutation | Real JSON decoder |
| Downstream negative amount | 200 + domain-invalid body | 502 `BAD_DEPENDENCY_RESPONSE` | No mutation | Adapter validation |
| Connect refused | Closed/unreachable endpoint in isolated test | 503 `DEPENDENCY_UNREACHABLE` | No mutation | Real TCP connect |
| Socket disconnect | `MockWebServer` `DISCONNECT_AT_START` | Transport failure per client config | No mutation | Real TCP close |
| Read timeout | `NO_RESPONSE`, finite read timeout | 504 `DEPENDENCY_TIMEOUT` | No mutation | Real client read timeout |
| Public gateway timeout | Reverse proxy closes past deadline | Gateway 504 may bypass app | Check whether app/DB committed | Full ingress topology |
| Local HTTP bulkhead full | Hold permits via barrier | Fast-fail 503 per policy | Zero new dependency calls | Real decorator/limiter |
| Local JDBC pool full | Hold connections in dedicated small pool | 503 `DATABASE_UNAVAILABLE` or capacity code | Never report stock=0 | DB pool test |
| DB row lock timeout | Two transactions + lock barrier | Concurrency/dependency error per policy | No wrong reservation commit | PostgreSQL contention |
| DB commit ACK lost | Fault proxy cuts after commit | Client unknown outcome | Retry same key yields old receipt | Dedicated DB fault topology |
| Payment ACK lost after charge | Payment server commits then resets | Operation `UNKNOWN`/reconcile | No double charge | Stateful remote fake |
| Kafka send ACK lost | Kafka producer/chaos test | Outbox intent stays retryable | `eventId` preserved, inbox dedupes | PostgreSQL + Kafka + consumer |
| Circuit breaker OPEN | Real Resilience4j decorator | 503 fast-fail per contract | Zero Quote calls / zero DB writes | Circuit state test |
| Missing/invalid auth | Spring Security filter | 401/403 | Zero Quote calls / zero DB writes | Security + PostgreSQL |

Mocking a repository to throw `IOException` proves only Java branch handling. It never verifies HTTP sockets, connection pools, PostgreSQL isolation, or Kafka ACK semantics. Pick tools matching the question under test.

### 20.2. Injecting Faults on the Response Side vs. Before Sending

Payment example:

~~~mermaid
sequenceDiagram
    participant A as API
    participant P as Payment fake server
    participant D as Payment fake DB
    A->>P: POST charge K
    P->>D: INSERT charge K, COMMIT
    D-->>P: Success
    P-xA: Close connection before HTTP response
    Note over A: Outcome unknown
    A->>P: GET /payments/by-key/K
    P-->>A: CONFIRMED
~~~

Throwing a mock exception **before** the remote fake server commits fails to test **unknown outcomes**. In high-fidelity integration tests, inject the fault **after remote commit and before response**, backed by an independent fake DB/state store.

### 20.3. Toxiproxy Is Valuable When Placed at the Right Hop

**Toxiproxy** or network fault proxies simulate latency, resets, bandwidth caps, and timeouts at a **specific hop**:

~~~text
Reservation API
    → proxy endpoint
        → Shipping Quote HTTP server
~~~

To test timeouts on **upstream Quote**, point `RestClient` at the proxy rather than directly at the server. To test gateway timeouts on client ingress to Reservation API, place the proxy at **ingress**. Neither substitutes for the other because public responses and DB commit likelihood differ.

Never disable the shared Docker network or test runner network if other JUnit classes rely on PostgreSQL/Kafka; keep fault proxies test-owned, remove toxics in `finally`, and set explicit timeouts.

### 20.4. Asynchronous Negative Tests Require Progress Evidence

An async HTTP/Kafka workflow emitting no events within 300 ms **does not prove it never will**. To assert **zero side effects**, prefer:

1. Disabling auto-started schedulers/consumers in the test profile.
2. Triggering the worker deterministically once in the test.
3. Awaiting worker completion of the queue/transaction state.
4. Querying DB/outbox/broker by `commandId`/`eventId`, rather than claiming "absent" after a short sleep.

Where CDC/Kafka cannot be single-stepped, observe connector progress or offset watermarks confirming the window passed the target data. Avoid inferring absence from brief polling windows.

### 20.5. Preventing Fixture-Induced False Positives

- Generate unique **tenant, SKU, and `requestId`** per test.
- Seed stock in PostgreSQL via committed transactions before calling the API.
- Clean up `reservations` before `inventory_stock` due to foreign keys.
- Never `TRUNCATE` entire tables when test classes run in parallel.
- Reset `MockWebServer` scenarios and request counters before each method; never run tests sharing static scenario state concurrently.
- Give async tests finite deadlines and read state after workers complete.
- Always release sockets, threads, and proxies in `finally` during network fault tests.

## 21. Observability: Separating Overload Signals from Network Failures

### 21.1. Metrics by Failure Kind

| Metric | Meaning | Diagnosis |
|---|---|---|
| `http_server_requests_seconds{status,route}` | API latency and statuses | Are 409s rising or 503s rising? |
| `business_rejections_total{code}` | Business rule refusals | Excluded from dependency error rates |
| `outbound_http_calls_total{dependency,result}` | 2xx/429/503/timeout/reset | Separates HTTP status vs. no-response |
| `outbound_http_duration_seconds{dependency}` | Quote HTTP latency | Spots slow calls before timeouts |
| `dependency_retry_attempts_total` | Retry amplification | Spikes abnormally during outages |
| `circuit_breaker_state{dependency}` | CLOSED/OPEN/HALF_OPEN | Is prolonged OPEN expected? |
| `bulkhead_available_permits` | Remaining concurrency slots | Drops to 0 before downstream calls |
| `hikaricp_connections_active/pending` | JDBC pool saturation | Pending rises while active=max |
| `database_lock_wait_seconds` | Lock/transaction waits | Separates slow queries from pool size |
| `idempotency_replays_total` | Client retries after commit | Must not be counted as duplicate charges |
| `kafka_producer_error_total{cause}` | Broker send failures | Unknown ACK vs. throttling |
| `consumer_inbox_duplicates_total` | Ignored duplicate events | Retry/rebalance/circuit scenarios |

Avoid placing **`requestId`, raw `tenantId`, exact URLs, or exception messages** in metric labels: cardinality explodes and leaks data. Store trace IDs in access-controlled logs and traces, not Prometheus labels.

### 21.2. Look Beyond HTTP 5xx Rates

A service can show 0% 5xx while 30% of requests return `409 STOCK_NOT_AVAILABLE` due to depleted inventory—an inventory planning issue, not a network outage.

Conversely, a proxy might return 504 even though the app **already committed** and stalled returning the response. Evaluate health across:

- Business outcomes.
- API/gateway errors.
- Dependency status and transport metrics.
- Committed database state.
- Idempotency/replay metrics.
- Retry/backoff/circuit metrics.

### 21.3. Structured Logging and Correlation

Internal log example:

~~~text
traceId=ab23ef
operation=reserve
tenantClass=small-business
requestKeyHash=<redacted-fingerprint>
failureKind=TRANSPORT_TIMEOUT
dependency=shipping-quote
attempt=1
elapsedMs=501
dbMutated=false
publicCode=DEPENDENCY_TIMEOUT
~~~

Never log `Authorization` headers, payment cards, raw personal data, sensitive SQL parameters, or full quote responses. When investigating single requests, query ACL-protected trace storage by correlation ID within retention windows.

### 21.4. Actionable Alerting Conditions

Good runbook alerts distinguish:

- **Rising business rejections:** inventory, pricing, or product rules may have shifted.
- **Rising downstream 429s:** Quote Service capacity, quota, or rate limiter triggered.
- **Rising downstream 503s:** dependency outage, maintenance, or overload.
- **Rising transport failures:** DNS, TCP, TLS, network, or endpoint config issues.
- **Rising Hikari pending connections:** transaction scopes, pool size, or slow DB queries.
- **Prolonged circuit OPEN:** dependency unrecovered or probe config broken.
- **Rising idempotency replays after 504s:** likely ingress/gateway response delivery issues.
- **Rising consumer lag:** Kafka or downstream DB requires backpressure/scaling.

An alert saying "HTTP 5xx > 2%" tells responders nothing actionable; pairing per-dependency and failure-kind metrics pinpoints the fix.

### 21.5. Tracing an Incident

**Symptom:** users see 503 when reserving inventory, yet Reservation Service logs contain almost no exceptions.

Investigation steps:

1. Check gateway access logs: did the gateway generate 503 itself or forward an upstream response?
2. If it reached the service, correlate `traceId` and `requestId`.
3. Check whether the downstream Quote call returned `429/503` or `timeout`.
4. Check Quote Service request rate, latency, CPU/pools/queues, and quotas.
5. If zero outbound calls went out, check circuit OPEN, bulkhead FULL, or local HTTP pool exhaustion.
6. Inspect Hikari metrics to rule out database pool saturation.
7. Query reservations/stock to see whether the request committed.
8. On post-commit timeouts, instruct clients to retry with the same `Idempotency-Key` instead of creating new operations.
9. Dampen retry storms, apply load shedding/backoff, and fix root cause.
10. Add an integration regression test targeting that exact fault window rather than merely tweaking expected HTTP statuses.

Never diagnose "business error" just because a log contains the word **Conflict**, or "dependency overloaded" merely from seeing 503. Transaction, transport, and capacity facts provide proof.

## 22. CI Strategy and Evidence Scope per Suite

### 22.1. Not Every Test Needs Full Infrastructure

| Suite | Real Components | Verifies | Does Not Prove |
|---|---|---|---|
| **Unit/domain** | JUnit, business logic | Quantity validation, error code policy, fingerprints | SQL transactions, HTTP sockets |
| **Spring MVC slice** | `@WebMvcTest`, `MockMvc`, test security | Routing, binding, Problem Details | JWT crypto, PostgreSQL, Quote HTTP |
| **PostgreSQL integration** | `@SpringBootTest` + `PostgreSQLContainer` | Conditional `UPDATE`, `UNIQUE`, commit/rollback, concurrency | Downstream networking |
| **HTTP dependency integration** | `RestClient` + `MockWebServer` TCP | 2xx/429/503, disconnects, timeouts, bad JSON | Real gateway/TLS/proxy topology |
| **Combined API integration** | `MockMvc` + real service + PostgreSQL + HTTP peer | Status/code + dependency call + DB state | Ingress TCP, JWT crypto if using `jwt()` |
| **Security integration** | Signed JWT + real `JwtDecoder` + filter chain | Issuer/audience/signature/scopes | DB/HTTP if lower layers mocked |
| **Resilience integration** | Real Circuit/Retry/Bulkhead/RateLimiter | OPEN/FULL/retry budget, capacity behavior | Production throughput SLAs |
| **Chaos/proxy integration** | Toxiproxy/gateway/DB + network faults | Connect/read/write/restart fault windows | Every conceivable network failure |
| **Kafka/outbox integration** | PostgreSQL + Kafka/Testcontainers | Intent, producer ACK, replay/idempotency | All broker failovers unless explicitly tested |
| **Performance** | Representative load/metrics/topology | Latency percentiles, saturation thresholds | Exact production workloads |

A Mockito test stubbing `RestClient` has value at the **unit level**, yet proves nothing about real HTTP timeouts. A `MockMvc` test proves nothing about TCP ingress disconnects.

### 22.2. Suggested Project Structure

~~~text
src/test/java/
  ReservationDomainTest.java
  ErrorContractWebSliceTest.java
  RetryPolicyUnitTest.java

src/integrationTest/java/
  ReservationFailureClassificationIT.java
  ReservationConcurrencyIT.java
  ShippingCircuitBreakerIT.java
  PaymentUnknownOutcomeIT.java
  DatabasePoolSaturationIT.java
  KafkaOutboxRecoveryIT.java

src/main/resources/db/migration/
  V1__inventory_and_reservations.sql
~~~

This is merely a **suggested lesson layout**, not an instruction to generate extra files. **Gradle** runs an `integrationTest` source set/task only when configured via JVM Test Suite or custom tasks. Reference CI command:

~~~bash
./gradlew test integrationTest
~~~

Do not assume an `integrationTest` task exists in every build. For Maven Failsafe or custom layouts, configure CI for that tool. Never enable `ignoreFailures` to wave past side-effect test failures.

### 22.3. Docker/Testcontainers and HTTP Stub Lifecycles

For PostgreSQL Testcontainers:

- Runners need Docker or a compatible container runtime with adequate CPU, RAM, and disk.
- Pin supported PostgreSQL container image versions.
- Provide dynamic JDBC URL/user/password via `@DynamicPropertySource`.
- Run real Flyway/Liquibase migrations rather than mocking repositories.
- Never point tests at production databases or credentials.
- Isolate test data by tenant/`requestId`/SKU and clean up created rows.

For `MockWebServer`:

- Bind dynamic ports instead of hardcoding 8081 or 9000.
- Start the server before Spring beans resolve base URLs.
- Reset scenarios and request counters; avoid parallel execution over shared `Dispatcher` state.
- Shut down servers when suites finish; manage context lifecycles cleanly if Spring caches beans pointing to closed sockets.
- Never turn every stub into "static HTTP 200," which misses classification bugs.

### 22.4. Preventing Timing and Race Flakiness

Guidelines:

- Configure **network read timeouts** on `RestClient` and give tests finite deadlines exceeding them.
- Never assert exact `elapsedMs = 500` on shared-CPU CI runners.
- Use test clocks, state signals, or barriers for retries/circuits instead of fixed `Thread.sleep`.
- For concurrent stock contention, assert the **final DB invariant**, never assuming Thread A always beats Thread B.
- For conditional DB faults, inject failures at controlled transaction boundaries.
- For async Kafka/outbox flows, await progress/offset signals or DB state instead of declaring absence after 100 ms.
- When tests time out, `finally` must release threads, sockets, and permits without deleting fixtures while workers may still commit.

### 22.5. Spring TestContext Caching Does Not Replace Data Isolation

**ApplicationContext caching** speeds up suites, yet can retain:

- HTTP `RestClient` base URLs pointing to stopped `MockWebServer`s.
- Hikari `DataSource`s pointing to stopped `PostgreSQLContainer`s from earlier classes.
- Circuit breakers left `OPEN` from previous tests.
- Mutated rate limiter tokens, metrics, or clocks.
- Unreset shared mock `Dispatcher` state.

Synchronize container/server lifecycles or reset **test-owned beans**. `@DirtiesContext` only evicts the Spring context; it never deletes PostgreSQL rows, Kafka messages, fake payment charges, or external circuit/capacity state.

### 22.6. Release Gate for an Error-Mapping Change

When changing a rule like "Quote HTTP 429 → public 503" or updating retry policies:

1. Run unit tests for error classifiers and code mappings.
2. Run HTTP integration tests verifying real upstream 429/503 responses and public status/code/headers.
3. Run PostgreSQL readback tests confirming zero side effects on dependency failures.
4. Run business 409 tests ensuring stock shortages never turn into 503.
5. Run idempotency tests verifying replays after success never call busy dependencies.
6. Run bulkhead/circuit/retry suites whenever resilience configs change.
7. Check gateway/ingress topologies if proxy 502/503/504 rules or timeouts changed.
8. Review metrics/alerts and client contracts; never abruptly turn 409s into 500s.
9. Verify failed JUnit reports never leak credentials or sensitive payloads.

### 22.7. Scope of a PASS Conclusion

A PASS on **Downstream 429 → 503 + DB unchanged** does not prove:

- Production overload capacity was benchmarked.
- All `Retry-After` header formats parse cleanly.
- Circuit breakers open and close properly.
- Payment retries never double-charge.
- Kafka producers/consumers maintain exactly-once semantics.
- Ingress TCP connection resets are handled cleanly.

Test conclusions must state **which real components ran**, which boundaries were observed, and which failure windows remain uncovered—that rigor is the core value of integration testing in this module.

## 23. Practice Exercises

### Exercise A — Classify 12 Scenarios

Using Section 7's Reservation API, build a table with **business / transport / overload / internal bug / unknown outcome**, HTTP status, stable code, and retryability for:

1. Negative quantity.
2. Insufficient stock.
3. Same `Idempotency-Key` with a different SKU.
4. Quote Service 429.
5. Quote Service 503.
6. Quote Service 401 due to expired service credential.
7. Socket connect refused.
8. Read timeout after sending Quote GET.
9. Quote HTTP 200 with JSON missing `shippingCents`.
10. HikariCP fails to acquire a connection.
11. Deadlock during `UPDATE` stock.
12. PostgreSQL `COMMIT` succeeds yet response to client is lost.

**Pass criteria:** never merge 429, 503, and `IOException` into one "business error," and explicitly flag outcomes that are **uncertain** after timeouts.

### Exercise B — Testing Insufficient Stock

Given PostgreSQL has **tenant-A / SKU-1 / available=1**. When sending `reserve quantity=2` and Quote returns valid HTTP 200.

Write:

~~~gherkin
Given inventory_stock available = 1
And Shipping Quote returns HTTP 200
When POST reservation quantity = 2
Then HTTP 409 STOCK_NOT_AVAILABLE
And stock available remains 1
And no new reservation row exists
And Quote HTTP was called once
~~~

Why is asserting only HTTP 409 insufficient? If the SQL reservation `INSERT` sat outside the transaction, which state would break?

### Exercise C — Downstream HTTP 429 Is Not Client Quota

Shipping Quote returns:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 4
Content-Type: application/json

{"code":"SHIPPING_QUOTA_EXCEEDED"}
~~~

Tasks:

1. Pick the public HTTP status/error code for Reservation API.
2. Distinguish **shared service-account** throttling from end-user quotas.
3. Propose backoff, jitter, and total deadline values.
4. Write a `MockWebServer` test verifying public status/body and unchanged DB.
5. Assert raw downstream error details, hosts, and credentials are never echoed.
6. Explain when a public `Retry-After` header can be added safely.

### Exercise D — Read Timeout on GET vs. POST

Two calls:

~~~text
GET /internal/quotes?sku=SKU-1
POST /payments/charge {"paymentId":"P-1", "amountCents":120000}
~~~

Both hit `SocketTimeoutException` waiting for a response.

Describe:

- Why Quote GET can be retried within a deadline more easily than Payment POST.
- How to check whether the payment provider already charged.
- Which idempotency key must stay constant.
- Whether `UNKNOWN` state should be persisted.
- Write a fault-injection test where the remote fake server **commits the charge first, then resets the socket**.
- Why mocking an exception at method entry fails to prove unknown outcomes.

### Exercise E — Business Errors Must Not Count as Circuit Failures

A circuit breaker monitors Shipping Quote. Clients send `quantity=0` or encounter `stock=0`.

Design tests verifying:

1. With `quantity=0`, zero Quote calls occur and circuit metrics stay unchanged.
2. With `stock=0`, Quote succeeded so the circuit records a **dependency success**; business 409 is not a Quote failure.
3. With Quote HTTP 503, circuit failure count increments per predicate.
4. Past the failure threshold, the circuit opens and sends zero new Quote network calls.
5. Replaying a committed reservation still returns the receipt when workflow permits, bypassing the circuit.

### Exercise F — Bulkhead and Pool Starvation

A Quote client has `maxConcurrentCalls=4` and a mock HTTP server holds four responses open.

Using barriers/latches:

- Let four calls occupy all permits.
- Send a fifth call.
- Assert fast-fail with the proper code and zero extra HTTP server requests.
- Release the four calls and verify permits return.
- Assert rejected calls created zero DB side effects.
- Trigger an exception inside the callback and confirm permits still release.

Why does `Thread.sleep(100)` fail to provide reliable concurrency proof?

### Exercise G — Database Connection Pool Exhaustion

Configure a test-only HikariCP pool of max 2 connections; both are held busy while a third request needs the DB.

Tasks:

1. Inject pool exhaustion without hanging unrelated integration tests.
2. Separate local pool full from PostgreSQL server down.
3. Verify the public response is never `STOCK_NOT_AVAILABLE`.
4. Monitor active/pending/max/`connectionTimeout`.
5. Explain why raising pool size indefinitely does not fix DB lock waits or slow transactions.

### Exercise H — Idempotency During a Post-Commit Retry

Given a client sends POST reservation `key=K`, the server commits, yet HTTP 201 is lost.

Design a test with an ingress socket fault:

~~~text
First attempt: PostgreSQL stores reservation K, client sees reset
Second attempt: same key K and same payload
Expected: same reservationId, single stock decrement
Expected: zero new Quote calls if DB already holds receipt
~~~

If the second attempt uses K with a different payload, what code/status must return? Why never generate a new key when retrying an existing operation?

### Exercise I — API Returns 500 Containing SQL and JWT

A developer returns:

~~~json
{
  "error": "500",
  "detail": "SELECT * FROM users WHERE email='...' failed at jdbc:postgresql://db.internal:5432/app",
  "authorization": "Bearer eyJ...",
  "stackTrace": "org.postgresql.util.PSQLException..."
}
~~~

Tasks:

- List every sensitive item exposed.
- Propose safe Problem Details and a stable code matching the root cause.
- Write integration assertions verifying no `jdbc:`, `Bearer`, `stackTrace`, or private hosts appear in responses.
- Add a correlation ID and redacted server-side telemetry.
- Explain why DB errors must never blindly map to business 409.

### Exercise J — Retry Storm

Clients retry up to 3 times, gateway 3 times, Reservation Service 3 times. One user triggers one request.

1. Compute worst-case Quote attempts if layers multiply.
2. Propose a controllable retry owner and budget.
3. Choose exponential backoff with full jitter, max attempts, and total deadline.
4. Describe the impact on an overloaded dependency.
5. Design metrics and alerts catching retry amplification.
6. Verify behavior both when Quote returns 429 and when Quote returns valid business 422.

### Exercise K — Kafka Producer Loses ACK

Inventory committed a reservation and outbox `eventId` E. The publisher sends E; the broker may have appended it, yet the producer times out.

Tasks:

- Classify this as **transport / unknown publish outcome**.
- Preserve `eventId` E across retries.
- Define the consumer inbox/dedup key.
- Verify eventual processing using Kafka Testcontainers and a real PostgreSQL consumer DB.
- Explain why you must never return `OUT_OF_STOCK` or `CANCELLED` for the initial request.

### Exercise L — Release Gate on Changing Error Codes

The team wants to change the public mapping from **Quote 429 → HTTP 429** instead of 503.

Evaluate:

- Does that quota belong to the end user or an internal shared service account?
- Do client SDKs retry 429 differently from 503?
- Is `Retry-After` safe and accurate to forward?
- Which contract tests must update?
- Could this trigger retry storms or wrong login/logout flows?
- Which metrics, alerts, and dashboards need re-segmentation?
- Does the public API contract require versioning and client-team notice?

**Pass criteria:** base decisions on quota semantics and client behavior rather than blindly mirroring upstream numbers.

## 24. Review Checklist: Business Errors, Transport Failures, and Dependency Overload

### 24.1. Classification and API Contract

- [ ] **Business rejections** occur only after evaluating rules against verified data, never from timeouts or defaults.
- [ ] Input validation, authorization, business conflicts, and dependency failures have distinct **stable error codes**.
- [ ] Downstream HTTP statuses are **never mirrored blindly**; service-to-service 401 never becomes end-user 401.
- [ ] Downstream 429 distinguishes **user quotas** from **shared dependency throttling**.
- [ ] HTTP 502/503/504 follow clear gateway/contract roles rather than being swapped arbitrarily.
- [ ] Network errors classify DNS/connect/TLS/write/read/decode distinctly where needed for diagnostics.
- [ ] Timeouts after sending mutations are treated as potential **unknown outcomes**, never converted into business declines.
- [ ] Business errors (400/409/422) follow consistent policies and never retry indefinitely with identical inputs.
- [ ] Unexpected code/config bugs never masquerade as `STOCK_NOT_AVAILABLE` or `QUOTE_REJECTED`.
- [ ] Public errors use **Problem Details** with defined `code` and tracing extensions.
- [ ] Raw exception messages, stack traces, SQL, JDBC URLs, JWTs, and downstream credentials never reach clients.
- [ ] Headers such as `Retry-After` are emitted only when meaningful and safely parsed/clamped from dependencies.
- [ ] Authentication 401 and authorization 403/404 execute at the proper `SecurityFilterChain`/MVC boundaries.
- [ ] Rejected requests produce zero unauthorized DB writes or downstream side effects.

### 24.2. Transactions and Idempotency

- [ ] **PostgreSQL business transactions** never stay open across slow/unpredictable HTTP dependency calls.
- [ ] Conditional SQL `UPDATE` protects inventory invariants under concurrent load.
- [ ] Reservation `INSERT` and stock `UPDATE` commit or roll back inside one local DB transaction.
- [ ] Same tenant + idempotency key creates at most one business operation enforced by `UNIQUE`.
- [ ] Replaying the same key/payload post-commit returns the stored receipt without re-decrementing stock.
- [ ] Replaying the same key with a different payload fingerprint returns conflict without overwriting.
- [ ] Post-success replays avoid calling unavailable dependencies when a persisted result exists.
- [ ] Client retries never generate fresh keys for an existing operation with an unknown outcome.
- [ ] DB commit errors and lost HTTP responses are distinguished from guaranteed rollbacks.
- [ ] Payments/remote mutations use stable idempotency, status lookup, sagas, or outboxes per domain rules.
- [ ] Kafka events retain stable `eventId` across publish retries, paired with transactional consumer inbox deduplication.
- [ ] JDBC `@Transactional` is never claimed to make HTTP/Redis/Kafka/payment calls distributed-ACID.

### 24.3. Retries, Timeouts, and Overload

- [ ] Retries apply only to contractually safe/idempotent operations and plausibly transient faults.
- [ ] Explicit **max attempts**, total deadline, exponential backoff/jitter, and retry budgets are enforced.
- [ ] Client, gateway, service mesh, and app never amplify retries uncontrolled.
- [ ] Downstream 429/503 never trigger immediate lockstep retries (thundering herd).
- [ ] Circuit breakers record only dependency-scoped failures; business rejections never trip breakers.
- [ ] `OPEN`/`HALF_OPEN` paths enforce fast-fail/probe limits without unexpected side effects.
- [ ] Bulkheads bound concurrency and acquisition wait, releasing permits in `finally`.
- [ ] Rate limiters, bulkheads, circuit breakers, and retries are treated as **separate mechanisms**.
- [ ] Full local Hikari/HTTP pools are not blamed on remote server crashes without corroborating metrics.
- [ ] Concurrent calls, queue depths, and latencies are measured and tuned to real workloads.
- [ ] Cached/zero fallbacks are used only when contractually allowed and tenant-isolated.
- [ ] Per-attempt timeouts are never mistaken for overall workflow deadlines.

### 24.4. Integration Tests and Fault Injection

- [ ] JUnit tests cover invalid input/business rejection asserting HTTP codes **and DB state**.
- [ ] Successful POST test reads back PostgreSQL and verifies the Quote HTTP call.
- [ ] Downstream HTTP 429 and 503 tested against a **socket-listening HTTP server**.
- [ ] Disconnects and read timeouts tested with no valid HTTP response.
- [ ] HTTP 200 with malformed JSON or failed domain validation tested.
- [ ] Downstream service-to-service 401 tested not to log out end users.
- [ ] `409 STOCK_NOT_AVAILABLE` tested to roll back the reservation `INSERT`.
- [ ] Idempotent replay succeeds even when Quote Service is subsequently busy.
- [ ] Concurrent requests with distinct keys verify last-unit stock invariants.
- [ ] Post-commit unknown outcomes at ingress/payment tested when real workflows have those side effects.
- [ ] Circuit/bulkhead/rate-limit tests verify policies wired into the real app.
- [ ] Pool exhaustion and lock contention tested on isolated test DataSources/topologies where relevant.
- [ ] `MockMvc` recognized as mock ingress, never claimed as a real ingress TCP disconnect test.
- [ ] Spring TestContext cache never holds URLs/connections to stopped `MockWebServer`/PostgreSQL containers.
- [ ] Fixtures isolate tenant/`requestId` and clean up in foreign-key order without truncating shared data.
- [ ] Async/concurrency tests use barriers/progress signals and bounded timeouts instead of random `Thread.sleep`.
- [ ] JUnit reports and structured logs are redacted of credentials and raw payloads.
- [ ] CI runs real Gradle/Maven suites, container runtimes, and compatible pinned dependencies.

### 24.5. Observability and Release

- [ ] Business rejection metrics are separated from transport 5xx and dependency failure rates.
- [ ] Outbound metrics distinguish HTTP 429/503/504 from socket timeouts/resets and pool acquisition failures.
- [ ] Hikari active/pending/max, DB lock waits, and HTTP connection pools are monitored.
- [ ] Circuit states, retry attempts, bulkhead rejections, and rate-limit rejections have dashboards/alerts.
- [ ] Idempotency replay metrics expose response loss or retry storms without double-counting mutations.
- [ ] Logs include `traceId`, `operation`, `dependency`, `failureKind`, and `outcome` without secrets.
- [ ] Runbooks separate gateway-generated 504, app-generated 504, and downstream HTTP 504.
- [ ] Error contract changes undergo regression tests and client-retry impact review.
- [ ] Integration suites never claim to prove untested payment, Kafka, or production overload windows.

**Key Takeaway:** **Business errors** are decisions grounded in rules and verified facts; **transport errors** are uncertainties in sending or receiving; **dependency overload** is a capacity/throttling problem demanding flow control. One HTTP 503 can originate from multiple tiers, and a timeout can occur **after side effects already committed**. Sound design pairs **stable error contracts, explicit transactions and idempotency, deadline-bounded retries, matching circuit breakers/bulkheads, and failure-kind observability**. Use **JUnit, Spring TestContext, `MockMvc`, PostgreSQL Testcontainers, and socket-listening HTTP stub servers** to verify **status, error code, dependency calls, and database state** simultaneously, keep fixtures isolated, and state honestly what CI actually proved.
