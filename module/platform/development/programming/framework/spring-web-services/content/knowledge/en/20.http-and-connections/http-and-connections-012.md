# Timeouts, Retries, Idempotency, and the Risk of Duplicate Business Side Effects

In SOAP over HTTP(S) integrations, a `WebServiceTemplate.marshalSendAndReceive(...)` call can fail due to slow connections, slow server processing, mid-flight disconnects, or dropped responses. A particularly dangerous question arises: **If the client never received a reply, does that mean the server never executed the business action?** The answer is **you cannot infer that from a timeout alone**.

This lesson belongs to the **HTTP and Connections** chapter of the `SPRING_WEB_SERVICES` module. We will distinguish timeout types, identify which stages can produce business side effects, choose bounded retry conditions, design **idempotency keys** and server-side deduplication, handle SOAP Faults and HTTP errors, protect transactions with JDBC/transactional outbox, and run interoperability tests covering XSD/WSDL, JAXB, SOAP clients, interceptors, WS-Security, and certificates.

> **Core principle:** **A timeout is not proof the server never processed the request. Retrying is not safe by default.** For operations that create orders, transfer funds, cancel orders, or trigger partner actions, safe retries require an **idempotency contract, a stable identifier key, and deduplication wherever business side effects occur**.

## 1. Opening Story: Client Times Out, Server Still Creates the Order

Suppose a SOAP client calls `CreateOrder`:

```mermaid
sequenceDiagram
    autonumber
    participant C as SOAP client
    participant G as API Gateway
    participant S as Spring-WS server
    participant D as Database
    C->>G: CreateOrder(requestId=R-101)
    G->>S: Forward request
    S->>D: INSERT order 9001
    D-->>S: COMMIT succeeded
    S-->>G: CreateOrderResponse(orderId=9001)
    Note over G,C: Connection drops / response lost
    G--xC: Fails to deliver response
    Note over C: Read timeout, outcome unknown
    C->>G: Retry same operation
    G->>S: CreateOrder(new requestId?)
    S->>D: INSERT order 9002
    D-->>S: COMMIT
    S-->>C: CreateOrderResponse(orderId=9002)
```

If the server does not check for duplicate requests, **one business intent can create two orders**. The client ultimately receives the second response and assumes only one order exists, while the first order already sits in the database.

Duplicate side effects go beyond an extra database row:

- Charging a customer twice or issuing two payment transfers.
- Decrementing inventory twice.
- Sending duplicate emails or SMS notifications.
- Publishing two events to a broker and triggering downstream cascades.
- Cancelling or overwriting state in a third-party system.
- Creating two provisioning requests for the same customer.

**The root fix is not setting read timeout to infinity.** Sensible timeouts are still essential to bound waits; **idempotency** is what handles responses lost after effects commit.

## 2. What Is a Timeout? Classifying by Stage

A SOAP call over HTTPS traverses DNS, pool wait, socket creation, TLS handshake, body transmission, server processing, and response receipt. Each stage has its own time bound.

| Limit type | Stage | Common symptoms | Can we conclude the server never processed it? |
| --- | --- | --- | --- |
| **Pool lease / connection request timeout** | Waiting for a connection from the HTTP client pool | Pool exhausted, excessive concurrency | Usually never sent via this exchange, though verify implementation |
| **Connect timeout** | Establishing TCP connection | Unable to connect to host/port | Usually SOAP Body not sent; error may be wrapped or occur at proxy |
| **TLS handshake timeout/failure** | Setting up secure HTTPS channel | `SSLHandshakeException`, certificate failure | Usually no SOAP Body sent to endpoint, yet it is a transport error, not a SOAP Fault |
| **Write/send timeout** | Writing request onto socket/network | Partial request write, socket reset | **Uncertain** how many bytes arrived or whether processed |
| **Read/response timeout** | Waiting for response data | Client sent request and never got complete reply | **Cannot conclude** business logic did not run |
| **Overall call deadline** | End-to-end budget of one call | Time budget expired before step-level timeouts fired | Depends on actual stage; client cancellation does not auto-roll back server |
| **Total retry budget/deadline** | Covers all attempts and backoff | Transaction budget exhausted | Says nothing about commits from earlier attempts |

Never confuse **connect timeout** with **read timeout**. A slow database query can trip read timeout even when TCP connect took 2 ms. Conversely, pool exhaustion cannot be fixed by tuning SQL query time.

### A Timeout Is a Wait Limit, Not a Distributed Transaction Rollback

When `WebServiceTemplate` reports a timeout:

1. The client may stop waiting or close its connection.
2. A gateway may tear down its downstream socket.
3. The server **may still be processing** or may have already committed its transaction.
4. External side effects (emails, payments, message brokers) may have fired before the server returned.
5. No default SOAP/HTTP mechanism automatically rolls back distributed systems merely because a client timed out.

Therefore, state-changing requests need **status checks or safe replay mechanisms**, not just client exception catching.

## 3. Four Failure Points and Degrees of Uncertainty

```mermaid
flowchart LR
    A["Client builds XML"] --> B["Open connection/TLS"]
    B --> C["Send SOAP Body"]
    C --> D["Server validates and processes"]
    D --> E["Business commit"]
    E --> F["Server returns SOAP response"]
    F --> G["Client receives/unmarshals"]
```

| Failure point | Examples | Safe inference |
| --- | --- | --- |
| Before leaving the client | JAXB marshalling fails, URI blocked | Operation not sent on that exchange; fix client/contract |
| Mid-transmission | Connection reset mid-Body | Outcome **uncertain** unless proven the server rejected/ignored incomplete payload |
| After server received, before reply | Slow server work, gateway read timeout | **May have committed or still be running** |
| After commit, before client finishes reading | Truncated response or client JAXB parse failure | Business action **may have succeeded** despite client error |

**Never infer certainty from a single exception class.** `WebServiceIOException` wraps many distinct `IOException` causes. Telling pre-send from post-send failures requires inspecting transport logs with correlation IDs and server state—and often remains inherently uncertain.

## 4. SOAP over HTTP: `POST` Is Not Automatically Idempotent

Nearly all SOAP HTTP endpoints use **POST**, even for read queries like `GetOrder`. Business semantics and retry safety depend on the **operation**, never solely on the HTTP method.

| Operation | Typical behavior | Baseline retry policy |
| --- | --- | --- |
| `GetOrder` / `CheckStatus` | Read-only; no business state changes | Bounded retries if security/policy allows |
| `CreateOrder` | Creates a new resource | Retry only with idempotency key/dedup or status reconciliation |
| `ChargePayment` | Records or transfers funds | Never retry blindly; require idempotency key and strict reconciliation |
| `CancelOrder` | Transitions state; may refund or emit events | Evaluate side effects and idempotency even if "cancel" sounds repeatable |
| `SendNotification` | Sends email/SMS/push | Can spam duplicates; deduplicate per business event |
| `UpdateCustomer` | Overwrites with same values | May be DB-idempotent, yet downstream audits/events can duplicate |

**Idempotency** means repeating **the same business intent** produces no additional business side effects beyond the first execution. Do not equate idempotency with "the second response is byte-identical" or "no exception was thrown."

### Operation Idempotency vs. System-Wide Idempotency

Even if `UPDATE orders SET status='CANCELLED'` changes the row only once, application code might still:

- Send an "order cancelled" email on **every call**.
- Record a processing fee row on **every retry**.
- Emit an `OrderCancelled` event without a dedup key to a broker.
- Trigger two external refund requests.

Claiming an operation is idempotent requires checking **all committed effects**—database rows, events, external APIs, and observable state.

## 5. Contract-First: Declaring the Idempotency Key in XSD

Example order-creation XML contract:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="https://example.com/orders/v1"
           targetNamespace="https://example.com/orders/v1"
           elementFormDefault="qualified">

    <xs:simpleType name="RequestKey">
        <xs:restriction base="xs:string">
            <xs:minLength value="16"/>
            <xs:maxLength value="128"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="CreateOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="idempotencyKey"
                            type="ord:RequestKey"/>
                <xs:element name="customerReference" type="xs:string"/>
                <xs:element name="sku" type="xs:string"/>
                <xs:element name="quantity" type="xs:positiveInteger"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="CreateOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

This XSD is illustrative; production schemas add tighter bounds, character patterns, business constraints, and versioning. `RequestKey` validates **syntax only**, not uniqueness or caller authorization to use that key.

SOAP 1.1 Body:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1">
    <soap:Body>
        <ord:CreateOrderRequest>
            <ord:idempotencyKey>req-2026-000000000091</ord:idempotencyKey>
            <ord:customerReference>C-1042</ord:customerReference>
            <ord:sku>BOOK-007</ord:sku>
            <ord:quantity>2</ord:quantity>
        </ord:CreateOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Successful response:

```xml
<ord:CreateOrderResponse xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-9001</ord:orderId>
    <ord:status>ACCEPTED</ord:status>
</ord:CreateOrderResponse>
```

In document/literal WSDL, input/output operations reference the **global elements** `CreateOrderRequest` and `CreateOrderResponse`. `SOAPAction` (if used by the binding) must also stay consistent, e.g., `urn:example:orders:v1:CreateOrder`.

**Generate the key once per business intent and keep it unchanged across retries.** Generating a fresh key per retry makes the server treat each retry as an **independent intent**, creating multiple orders.

### Can You Put the Key in a SOAP Header Instead of the Body?

Yes. Another contract may define `ctx:IdempotencyKey` in a SOAP Header or complementary protocol. When choosing a Header:

- Publish clear rules in WSDL/WS-Policy/integration docs.
- Read the header by exact QName and reject missing, duplicate, or malformed values.
- Treat the key strictly as a **request identifier**, never as authentication proof.
- If tamper resistance is needed, ensure the Header sits inside the verified **WS-Security signature scope**.
- Keep server and client synchronized during contract upgrades.

Never assume `wsa:MessageID` suffices as an idempotency key: it belongs to addressing/correlation, whereas retention, scope, uniqueness, business fingerprinting, and deduplication must be **defined and persisted by the application**.

## 6. Generating, Retaining, and Scoping Idempotency Keys

A sound strategy:

```text
Unique key = (authenticated_actor, operation, idempotency_key)
Request fingerprint = hash(canonical business fields / normalized request)
```

Multi-tenant systems may also include **authorized tenant** or resource scope in the composite key. Never take principals or tenants from unverified self-declared headers.

| Component | Why it matters |
| --- | --- |
| Authenticated actor | Prevents one sender from colliding with or reading results from another sender's key |
| Operation | Prevents `CreateOrder` and `CancelOrder` colliding even if given the same key string |
| Authorized tenant / resource | Stops accidental key reuse across authorization or data boundaries |
| Idempotency key | Identifies **one business intent** across retry attempts |
| Request fingerprint | Catches **same key reused with a different business payload** |
| TTL / retention | Defines how long the server commits to remembering keys |
| State / result | Tracks whether the request is running, done, or needs reconciliation |

**The fingerprint must not simply hash raw SOAP XML bytes**: changing namespace prefixes, insignificant whitespace, or WS-Security timestamps on retry alters raw XML bytes even when business fields are identical. Instead, hash **canonicalized business fields** per published schema rules—watching ordering, defaults, decimals, and version normalization.

Equally, never conflate two distinct requests just because they share a `customerReference` or `sku`. An **idempotency key** needs sufficient entropy and means "one intended action," not "one customer."

## 7. Three Cases When the Server Receives the Same Key

| Key state | Payload / fingerprint | Safe handling |
| --- | --- | --- |
| **Absent** | Valid request | Atomically claim key; record state and execute exactly once |
| **Succeeded** | **Matches** first request | Return the **same business result** (or equivalent status/query per contract); create no new effect |
| **Exists** | **Differs** from first request | Return explicit error such as `IDEMPOTENCY_KEY_REUSED`; never execute the new payload |
| **In progress** | Matches first request | Wait briefly with bounds, return `IN_PROGRESS`, or point to status query; never run parallel side effects |
| **Recoverable failure** | Matches first request | Follow state-machine/transaction policy; never blindly replay side effects |
| **Retention expired** | Any | Contract must state: may be treated as a new request; callers must not retry past TTL |

A retried HTTP response need not be byte-for-byte identical to the first: the server may sign WS-Security with a fresh timestamp or emit new HTTP headers. What stays invariant is the **business outcome and zero duplicate side effects**.

## 8. Preventing Race Conditions: Check-Then-Insert Is Not Enough

Anti-pattern:

```java
// WRONG in multithreaded / multi-instance deployments.
if (!repository.existsByIdempotencyKey(key)) {
    orderService.createOrder(request);
    repository.saveKey(key);
}
```

Two concurrent requests across two pods can both observe the key missing and **both create an order**. Non-atomic read–check–write cannot enforce exclusive execution ownership.

### Durable Solution: Database Unique Constraint

Illustrative PostgreSQL DDL:

```sql
CREATE TABLE soap_idempotency (
    actor_id           VARCHAR(128) NOT NULL,
    operation_name     VARCHAR(80)  NOT NULL,
    request_key        VARCHAR(128) NOT NULL,
    request_hash       CHAR(64)     NOT NULL,
    state              VARCHAR(24)  NOT NULL,
    order_id           VARCHAR(80),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (actor_id, operation_name, request_key)
);

CREATE INDEX idx_soap_idempotency_state
    ON soap_idempotency (state, updated_at);
```

This schema illustrates only the **UNIQUE constraint point**. Production schemas require valid state enums, TTL rules, row-level locking/isolation levels, retention cleanup, indexes, stored response payloads, and GDPR/data-protection compliance.

### Minimal State Machine

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> PROCESSING: Atomic claim by key
    PROCESSING --> SUCCEEDED: Commit business outcome
    PROCESSING --> FAILED_FINAL: Permanent business failure
    PROCESSING --> NEEDS_RECONCILIATION: External outcome uncertain
    NEEDS_RECONCILIATION --> SUCCEEDED: Reconcile confirms success
    NEEDS_RECONCILIATION --> FAILED_FINAL: Reconcile confirms no effect
    SUCCEEDED --> SUCCEEDED: Duplicate same fingerprint
    FAILED_FINAL --> FAILED_FINAL: Duplicate according to contract
```

If a duplicate arrives while state is `PROCESSING`, **never invoke the application service a second time** simply because the original call has not returned yet. Return an `IN_PROGRESS` business fault or status response per WSDL/contract. In `NEEDS_RECONCILIATION`, never guess "not run yet" and re-trigger external side effects.

## 9. Transaction Boundaries: Single Database vs. Calling External Systems

When all business effects live in **one database**, a single transaction can combine:

1. Claiming the idempotency key (constraint/locking).
2. Mutating the `orders` table.
3. Updating idempotency state to `SUCCEEDED` with the order ID.
4. Committing **the same transaction**.
5. Returning the stored result on retry instead of creating another order.

Illustrative service contract:

```java
public interface IdempotentOrderExecutor {
    CreateOrderResult execute(
            VerifiedActor actor,
            String key,
            String businessFingerprint,
            CreateOrderCommand command);
}
```

This is a **design interface**, where `VerifiedActor`, `CreateOrderResult`, and `CreateOrderCommand` are application-defined types. Implementations must enforce concurrency and atomicity with real database transactions/unique constraints; `synchronized` inside one JVM fails across multiple instances.

### Danger Zone: Database Transaction + External API

Suppose a service does:

```text
(1) Call partner to charge payment -> succeeds
(2) Write local DB "payment succeeded" -> crashes
(3) Retry -> calls partner to charge a second time
```

A local database transaction **cannot roll back an external payment API**. Even with `@Transactional`, external side effects sit outside the local ACID transaction unless a specialized distributed protocol is supported by both systems.

Risk mitigations:

- Require downstream partners to support matching **idempotency keys**.
- Before retrying monetary calls under uncertain outcomes, query **transaction status at the partner**.
- Use a **transactional outbox** so outbound events commit atomically with local state.
- Design explicit sagas/compensations for non-atomic multi-step actions.
- Run periodic reconciliation for keys stuck in `PROCESSING` or `NEEDS_RECONCILIATION`.

Never claim "exactly-once delivery" merely because you have HTTP retries and a unique index; the realistic guarantee is **at-least-once attempts with effectively-once business effects within designed boundaries**.

## 10. How Transactional Outbox Prevents Lost or Duplicate Events

When `CreateOrder` must create an order and publish an `OrderCreated` event, commit both in **one local transaction**:

```text
BEGIN
  INSERT orders (..., order_id='ORD-9001')
  INSERT soap_idempotency (..., state='SUCCEEDED', order_id='ORD-9001')
  INSERT outbox (event_id='evt-...', aggregate_id='ORD-9001', payload=...)
COMMIT
```

A separate worker relays events from `outbox` to the broker. Note:

- The worker may publish an event and crash before marking it sent, causing **redelivery**.
- Consumers need an **inbox/deduplication** table or idempotent handling keyed by `event_id`.
- An outbox guarantees **at-least-once publication**, not single-delivery consumption by itself.
- Under concurrent transactions for the same key, constraints/state machines must ensure only one order and one business event exist.

If a downstream system cannot deduplicate, design compensation/reconciliation and document the exact reliability boundary.

## 11. Retry Rules: When to Retry and When Not To

| Failure / scenario | Retry verbatim? | Conditions |
| --- | --- | --- |
| JAXB request marshalling fails | **No** | Fix binding/model; no valid request left client |
| XSD request invalid | **No** | Fix XML per WSDL/XSD |
| SOAP Fault `Client` / `Sender` from validation | **No** | Request itself must change |
| Expired token | Do not resend identical stale token; may refresh credential | Requires auth policy and no unguarded duplicate side effects |
| Connect/pool timeout prior to send | Yes | Bound attempts/budget and verify target |
| Read timeout after sending request | **Only with idempotency/reconciliation** | Server may have already committed |
| HTTP 429/503 from gateway | Conditionally, **not by default** | Honor policy, valid `Retry-After`, and whether server was reached |
| SOAP Fault `Server` / `Receiver` | Conditionally, per business code | Confirm transient error and safe operation |
| Business SOAP Fault `ORDER_NOT_FOUND` | Usually **no** | Unless contract specifies eventual consistency/retry rules |
| SOAP Fault `IN_PROGRESS` for same key | Per policy | Wait boundedly or query status; keep same key |
| Timeout on money transfer or order creation | **Never retry blindly** | Keep key, query status, enforce server dedup |
| Invalid TLS certificate | **No** | Fix truststore/cert; never disable verification |
| SOAP response violates XSD/QName | **No** via blind retry | Likely a server/client contract version mismatch |
| Gateway returns HTML instead of SOAP | Not per SOAP Fault rules | Investigate transport/gateway first |

**Even `Receiver/Server` does not guarantee retrying helps.** A server with a broken JAXB configuration will keep throwing server errors on every retry, amplifying load. Distinguish **transient vs. permanent**, **pre- vs. post-side-effect**, and **idempotent vs. non-idempotent**.

## 12. Backoff, Jitter, Deadlines, and Retry Budgets

Responsible retries strictly bound:

- **Maximum attempts** (including the initial attempt), e.g., 3; never loop infinitely.
- **Exponential backoff** or controlled delay schedules to avoid hammering failing systems.
- **Jitter** so clients do not retry in lockstep.
- **Overall deadline** and retry budget, not just per-HTTP-call timeouts.
- **Error classification**, skipping permanent or contract failures.
- **Circuit breakers/rate limiting** at the policy layer under high traffic.
- **Idempotency** and transaction status checks for state-changing operations.

Common strategy:

```text
capForAttempt(k) = min(maxBackoff, baseBackoff * 2^(k-1))
actualDelay(k)  = random(0, capForAttempt(k))  // full jitter

Illustrative example:
baseBackoff = 200 ms, maxBackoff = 2000 ms
k=1: delay in [0, 200] ms
k=2: delay in [0, 400] ms
k=3: delay in [0, 800] ms
```

These are **illustrative only**. Tune numbers to SLOs, `Retry-After`, partner quotas, overall deadlines, and transaction semantics. Include backoff delays inside the overall budget so retries never exceed the upstream caller's deadline.

### Why Does Jitter Matter?

If 5,000 clients all hit HTTP 503 and sleep for exactly 1 second, they slam the server simultaneously—a **thundering herd**. Jitter spreads traffic out, while rate limits and retry budgets cap total amplification.

When one layer retries up to 3 attempts and a lower layer silently retries 3 times, one logical call can generate **up to 9 attempts** on the wire. Assign **one clear retry owner** and prevent compounding retries across gateways, HTTP clients, message listeners, and services.

## 13. Spring-WS: Configuring Timeouts on the HTTP Message Sender

`WebServiceTemplate` orchestrates the SOAP call, while timeouts live on the configured **`WebServiceMessageSender`/HTTP client**. Example on Spring-WS versions offering `HttpUrlConnectionMessageSender`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.http.HttpUrlConnectionMessageSender;

@Configuration
public class OrdersClientConfiguration {

    @Bean
    public HttpUrlConnectionMessageSender ordersHttpSender() {
        HttpUrlConnectionMessageSender sender =
                new HttpUrlConnectionMessageSender();
        sender.setConnectionTimeout(3_000);
        sender.setReadTimeout(8_000);
        return sender;
    }

    @Bean
    public WebServiceTemplate ordersTemplate(
            Jaxb2Marshaller ordersMarshaller,
            HttpUrlConnectionMessageSender ordersHttpSender) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        template.setDefaultUri("https://orders.partner.example/ws");
        template.setMessageSender(ordersHttpSender);
        return template;
    }
}
```

In this example:

- `ordersMarshaller` is an existing JAXB/OXM bean aligned with your XSD/WSDL and `jakarta.xml.bind` or `javax.xml.bind` stack.
- Timeouts use **milliseconds** per this sender API; 3 s / 8 s are illustrative.
- `setDefaultUri` sets the **SOAP endpoint**, not the WSDL URL and not a timeout.
- An Apache HTTP client/pooling sender configures timeouts with different APIs and parameter types. Never copy classes/setters from another Spring-WS/HttpClient version without checking.
- There is no standard `WebServiceTemplate.setRetryAllFailures(true)` method turning every error into a safe retry. Implement retries in the caller layer, a configured resilience library, or a controlled transport wrapper.

**Missing timeouts pin workers indefinitely; overly short timeouts multiply indeterminate outcomes.** Tune from p95/p99 latency, load, and partner SLOs.

## 14. SOAP Client Code: Keeping the Same Key Across All Attempts

In the section 5 XSD, `idempotencyKey` is **mandatory**. The client generates the key when the order intent begins, **before the retry loop**.

```java
import java.math.BigInteger;
import java.util.UUID;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class CreateOrderSoapGateway {
    private static final String CREATE_ACTION =
            "urn:example:orders:v1:CreateOrder";

    private final WebServiceTemplate template;

    public CreateOrderSoapGateway(WebServiceTemplate template) {
        this.template = template;
    }

    public String newBusinessRequestKey() {
        return UUID.randomUUID().toString();
    }

    public Object sendOnce(
            String key,
            String customerRef,
            String sku,
            int quantity) {

        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        CreateOrderRequest request = new CreateOrderRequest();
        request.setIdempotencyKey(key);
        request.setCustomerReference(customerRef);
        request.setSku(sku);
        request.setQuantity(BigInteger.valueOf(quantity));

        return template.marshalSendAndReceive(
                request,
                new SoapActionCallback(CREATE_ACTION));
    }
}
```

`CreateOrderRequest` is assumed generated from XSD with root mapping and matching setters. Returning `Object` simplifies the sample; production clients must handle `CreateOrderResponse` or `JAXBElement` per generated model and verify response QName and business status.

**Common mistake:**

```java
// WRONG: generating a brand-new intent on every retry.
for (int attempt = 0; attempt < 3; attempt++) {
    gateway.sendOnce(
            UUID.randomUUID().toString(), customerRef, sku, quantity);
}
```

Even with identical order fields, the server sees **three distinct idempotency keys** and creates three orders. Generate `key` **once** and reuse it across every indeterminate retry.

## 15. Bounded Retry Loop with Explicit Error Classification

A straightforward approach for a **synchronous client** extracts retry policy into a dedicated service, retrying only properly classified failures using application-defined abstractions:

```java
import java.util.concurrent.ThreadLocalRandom;
import org.springframework.ws.client.WebServiceIOException;
import org.springframework.ws.soap.client.SoapFaultClientException;

public final class CreateOrderRetryService {
    private final CreateOrderSoapGateway gateway;
    private final RetryTransportPolicy retryPolicy;

    public CreateOrderRetryService(
            CreateOrderSoapGateway gateway,
            RetryTransportPolicy retryPolicy) {
        this.gateway = gateway;
        this.retryPolicy = retryPolicy;
    }

    public Object createOrder(
            String customerRef, String sku, int quantity) {

        // Generate ONE key for the entire business intent.
        String key = gateway.newBusinessRequestKey();

        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                return gateway.sendOnce(key, customerRef, sku, quantity);

            } catch (SoapFaultClientException fault) {
                // Do not retry blindly: fault may be permanent
                // or in-progress status requiring a separate query.
                throw fault;

            } catch (WebServiceIOException transport) {
                if (attempt == 3
                        || !retryPolicy.safeToRetry(transport, key)) {
                    throw transport;
                }

                long capMillis = 200L * (1L << (attempt - 1));
                long delayMillis = ThreadLocalRandom.current()
                        .nextLong(capMillis + 1L);

                try {
                    Thread.sleep(delayMillis);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(
                            "SOAP retry interrupted", interrupted);
                }
            }
        }
        throw new IllegalStateException("Unreachable retry state");
    }
}
```

`RetryTransportPolicy` is **not a built-in Spring-WS interface**; the application implements it based on **operation contract, server-guaranteed idempotency, exception causes, remaining time budget, and safety rules**. Without durable server-side deduplication, `safeToRetry(...)` for `CreateOrder` after an indeterminate outcome must return `false`.

Limitations/improvements needed before production:

1. This code is **thread-blocking synchronous**; under high throughput, use appropriate resilience libraries or schedulers for complex orchestration.
2. This sample retries only a subset of `WebServiceIOException` conditionally. Other HTTP status errors, transport exceptions, or wrappers require a **classifier/policy** tuned to your Spring-WS version.
3. Do not assume every `SoapFaultClientException` is permanent; an `IN_PROGRESS` business code may require **status querying** or delayed polling instead of direct retrying.
4. Add an **overall deadline**, circuit breaker, and metrics before production.
5. In multi-tier stacks, ensure the HTTP client and gateways are not also retrying silently and exceeding the code's attempt cap.
6. `UUID` provides probabilistic uniqueness only; the server still needs unique constraints, scoping, and payload-conflict checks.

### Why Not Catch Broad `Exception`?

Because `JAXBException`/client marshalling, schema errors, authentication, business SOAP Faults, `SSLHandshakeException`, and bad URIs have **completely different fixes**. Retrying every exception masks permanent bugs and amplifies load. Moreover, an order-creation call may have already succeeded when the client timed out: **server-side idempotency is what prevents retries from duplicating side effects**.

## 16. Spring-WS Server: An Endpoint with a Key Still Needs a Truly Idempotent Service

Contract-first endpoint example:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public final class OrdersEndpoint {
    private static final String NS =
            "https://example.com/orders/v1";

    private final IdempotentOrderExecutor executor;
    private final VerifiedActorResolver actorResolver;

    public OrdersEndpoint(
            IdempotentOrderExecutor executor,
            VerifiedActorResolver actorResolver) {
        this.executor = executor;
        this.actorResolver = actorResolver;
    }

    @PayloadRoot(namespace = NS, localPart = "CreateOrderRequest")
    @ResponsePayload
    public CreateOrderResponse create(
            @RequestPayload CreateOrderRequest request) {

        VerifiedActor actor = actorResolver.requireVerifiedActor();

        CreateOrderCommand command =
                CreateOrderCommand.fromValidated(request);

        String fingerprint = command.businessFingerprint();
        CreateOrderResult result = executor.execute(
                actor,
                request.getIdempotencyKey(),
                fingerprint,
                command);

        CreateOrderResponse response = new CreateOrderResponse();
        response.setOrderId(result.orderId());
        response.setStatus(result.status());
        return response;
    }
}
```

`IdempotentOrderExecutor`, `VerifiedActorResolver`, `CreateOrderCommand`, `CreateOrderResult`, and `VerifiedActor` are **application-defined components**. This code demonstrates **separation of responsibilities**, not automatic transaction/deduplication magic. Adding `@ResponsePayload` does not make an endpoint idempotent.

Conditions for safe deployment:

- `VerifiedActor` comes from verified authentication/WS-Security/TLS policies—**never copied blindly from an unverified SOAP Header like `UserId`**.
- Requests pass XSD validation and tenant/resource authorization; fingerprints hash **canonicalized business fields**.
- `executor.execute` enforces **unique constraints/locking** and transactions across **multiple pods/instances**.
- Committed outcomes are persisted cleanly so retries return or query the stored result.
- Outbound side effects never re-fire when replaying the same key.

### In-Progress Outcomes and Permanent Rejections

If the same key arrives while the first request is still running, handle per **published rules**: return `IN_PROGRESS`, a business fault with structured detail/retry hint, or a bounded short wait. Never let two concurrent requests charge or create orders in parallel.

When a key is reused for a **different payload**, return an error such as `IDEMPOTENCY_KEY_REUSED` and **never modify the original order**. This catches client bugs that mutate payloads while reusing an earlier intent's key.

## 17. SOAP Faults, Business Outcomes, and Indeterminate State

Separate three outcome groups cleanly:

| Outcome | Meaning | Client action |
| --- | --- | --- |
| **Successful SOAP response** | Contract-valid response, e.g., `orderId=ORD-9001` | Complete workflow |
| **Business SOAP Fault** | Server rejected input/permission/state, or returned `IN_PROGRESS` per contract | Branch on error code/detail; never guess from `faultstring` |
| **Transport timeout / no response** | Client **does not know** whether the server committed | Retain key; query status or retry only with guaranteed dedup |

SOAP 1.1 commonly uses `Client`/`Server`, and SOAP 1.2 uses `Sender`/`Receiver`. Protocol fault codes classify the layer yet are **insufficient** to drive retries. Stable business error codes and operation status lookups are essential for safe automated recovery.

Example namespaced business Fault detail:

```xml
<detail xmlns:err="https://example.com/orders/faults/v1">
    <err:OrderFault>
        <err:code>IDEMPOTENCY_KEY_REUSED</err:code>
        <err:message>Key is already bound to a different request</err:message>
    </err:OrderFault>
</detail>
```

This is a SOAP 1.1 Fault fragment, **not a complete Fault**. Declare `err:OrderFault` and `wsdl:fault` in XSD/WSDL so generated clients understand structured errors. In SOAP 1.2, details live inside `env:Detail` with a different Fault layout. Never force clients to parse localized prose in `faultstring`/`Reason` to decide retries.

### `IN_PROGRESS` Must Not Trigger a Retry Storm

When the server returns `IN_PROGRESS`, the client can:

1. Wait with jitter within the overall deadline.
2. Query `GetOperationStatus` / `GetOrderByRequestKey` if published in the contract.
3. Once state transitions to `SUCCEEDED`, consume the stored business result.
4. If state stays unclear when the deadline expires, flag **pending/unknown** for reconciliation instead of polling forever.

Whether `IN_PROGRESS` returns as a success status response or a business Fault is a **contract choice**; there is no standard built-in SOAP Fault code with that name.

## 18. Replay Protection and WS-Security: `MessageID` Is Not an Idempotency Key

In WS-Addressing, `wsa:MessageID` is typically a message identifier for addressing and correlation. WS-Security uses timestamps, tokens, nonces, and XML Signatures to authenticate and protect against replay.

These identifiers have **different scopes**:

| Field | Primary goal | Does not guarantee on its own |
| --- | --- | --- |
| `wsa:MessageID` | Correlating messages / request–reply | Database-level business deduplication |
| WS-Security nonce/timestamp | Blocking replays inside a security window/policy | Preventing duplicate orders across valid client retries |
| Business idempotency key | Identifying one **intent to produce an effect** | Authenticating the sender |
| Internal correlation ID | Linking logs and traces | Proving whether a transaction committed |
| Database transaction / unique key | Atomic claim and state persistence | Preventing double charges on external APIs lacking dedup |

**A legitimate retry may need a fresh SOAP message with a new timestamp, nonce, and signature** to satisfy security policies, while the **business idempotency key stays unchanged**. Re-sending the exact previously signed SOAP Envelope unchanged can get rejected by replay-protection interceptors; that is security policy working as intended, not a bug in business idempotency.

If the key sits in a SOAP Header and requires integrity protection, ensure the **Header is covered by the verified signature**. Signing only the Body leaves an unsigned Header key exposed to tampering.

## 19. Timeouts and Retries Across Gateways, Proxies, and Load Balancers

A request traverses multiple hops:

```text
Application -> WebServiceTemplate -> HTTP client
            -> outbound proxy -> API gateway/load balancer
            -> Spring-WS server -> application service -> database
```

Each hop may enforce its own timeouts or retries:

- Client sets an 8 s read timeout.
- Gateway sets a 5 s upstream timeout.
- Reverse proxy retries on a fresh connection after an upstream reset.
- HTTP client library enables network-layer retries.
- Application retries the SOAP call up to 3 times.
- Downstream consumer retries events from the outbox.

**Do not count attempts with a single counter if lower layers retry out of sight.** Define explicitly which layer may retry which operations. For state-changing SOAP POSTs, restrict or disable retries **at gateways and HTTP clients** to avoid unkeyed or out-of-policy replays.

### End-to-End Transaction Deadlines

Suppose a service calls SOAP while its own incoming HTTP request has a 10 s deadline. If each SOAP attempt has an 8 s read timeout and retries three times with backoff, total elapsed time far exceeds the upstream deadline. The initial caller times out while the backend keeps firing outbound requests, increasing duplicate risk.

Propagate **remaining time budget** to outbound policies, cap per-attempt timeouts inside the remaining deadline, and cancel/release resources promptly on expiration. **Client cancellation never auto-rolls back a server transaction**; persist indeterminate states for reconciliation.

## 20. Observability: Measuring Attempts, Business Intents, and Outcomes Separately

Logging only "HTTP 200/500" or `SoapFaultClientException` makes it impossible to distinguish one order intent from multiple transmissions.

Safe minimal structured log:

```text
traceId=svc-7a21
businessOperation=CreateOrder
requestKeyHash=2c6f...                  // No need to log raw key
attempt=2
destination=orders-primary
soapVersion=1.1
requestQName={https://example.com/orders/v1}CreateOrderRequest
transportOutcome=read-timeout
businessOutcome=UNKNOWN
retryDecision=STATUS_QUERY_REQUIRED
```

Track **three distinct counters**:

1. **Business intents**: number of **unique** order-creation intents.
2. **Transport attempts**: total HTTP SOAP transmissions (can exceed intents).
3. **Committed effects**: orders actually created, payments recorded, or business events emitted.

Measure separately:

- Rates of connect/read/pool timeouts and fault codes.
- Mean and p95 attempts, plus total retry budget consumed.
- Same-key duplicates, payload conflicts, and long-lived `IN_PROGRESS` records.
- `NEEDS_RECONCILIATION` counts and unresolved age.
- Response p95/p99 latency and connection pool active/idle/pending counts.
- Actual duplicate business side effects detected, blast radius, and root cause.

**Never use raw idempotency keys, PII, tokens, `orderId`, `username`, or arbitrary `faultstring` as high-cardinality metric labels.** For log correlation, use hashes or internal IDs under strict access and retention controls.

## 21. System Testing: You Must Inject Failures **After Commit**

A unit test mocking `WebServiceTemplate` to throw `SocketTimeoutException` **does not prove the server is idempotent**. You need integration tests that deliberately drop responses after the side effect commits.

### Critical Test Scenario

```mermaid
sequenceDiagram
    autonumber
    participant C as SOAP client
    participant S as Spring-WS server
    participant D as Database
    C->>S: CreateOrder(key=K)
    S->>D: Atomic claim + create ORD-9001
    D-->>S: Commit SUCCEEDED
    S--xC: Drop response after commit
    Note over C: Timeout, result UNKNOWN
    C->>S: CreateOrder(key=K) retry
    S->>D: Lookup K + fingerprint
    D-->>S: SUCCEEDED, ORD-9001
    S-->>C: CreateOrderResponse(ORD-9001)
    Note over D,S: Never creates ORD-9002
```

Tests must assert **exactly one order exists in the database** for that business key, and the retry returns the **same business result** or reconciliation status, even if SOAP Header timestamps/signatures differ.

### Layered Testing Toolkit

| Layer | Tool / approach | Limitations |
| --- | --- | --- |
| Spring-WS client | `MockWebServiceServer` | Tests payloads/actions and mocked Faults; skips real TCP/TLS |
| Spring-WS server | `MockWebServiceClient` | Tests endpoints/interceptors/contracts; skips post-commit network drops |
| HTTP transport | Test HTTP server, fault-injection/proxy tests | Simulates controlled resets/timeouts, proving sender behavior |
| Database | Integration tests with real transactions/unique constraints | Verifies atomic claims and concurrent duplicates |
| Broker / outbox | Test broker/consumer and redelivery | Verifies events never duplicate business effects |
| Interoperability | Clients generated from live WSDL | Tests Faults, JAXB, SOAP 1.1/1.2, WS-Security, and timeouts |

### Never Test Failures Against Production

Run fault injection in **isolated environments** using synthetic orders/test accounts and controlled idempotency keys. Never replay real money transfers or payments just to "test retries" without dedicated safety workflows.

## 22. Matrix of 36 Timeout, Retry, and Idempotency Test Cases

| Code | Scenario | What to verify |
| --- | --- | --- |
| R01 | JAXB marshalling fails pre-send | No retries; zero server side effects |
| R02 | Invalid URI / transport sender | Fails fast; never routes to arbitrary host |
| R03 | Pool lease timeout before acquiring connection | Classified accurately as pool saturation |
| R04 | Connect timeout | Bounded policy retry; never mistaken for SOAP Fault |
| R05 | Untrusted TLS certificate | Never disables hostname/cert checks to retry |
| R06 | Read timeout before server commits | Client records `UNKNOWN` until proven |
| R07 | **Read timeout after server commits** | Retry with same key returns same result; only one order |
| R08 | HTTP response reset after commit | Server deduplicates; zero extra side effects |
| R09 | Client mints a new key per retry | Test catches the bug creating multiple intents |
| R10 | Same key, same request, server already `SUCCEEDED` | Returns stored business result; no new inserts/orders/events |
| R11 | Same key with different quantity | Returns `IDEMPOTENCY_KEY_REUSED`; original order untouched |
| R12 | Same key from a different authenticated principal | Never leaks another principal's result |
| R13 | Same key across different tenant/operation | No scope collision or privilege escalation |
| R14 | Two same-key requests arrive **simultaneously** on two pods | Unique constraint/locking allows only one effect |
| R15 | Second request sees `PROCESSING` state | Service never runs twice; responds per policy |
| R16 | `PROCESSING` stalls due to mid-transaction crash | Recovery/reconciliation prevents duplicates |
| R17 | DB transaction rolls back before commit | Never leaves a fake `SUCCEEDED` record |
| R18 | External payment succeeds then server crashes | Never double-charges; queries downstream status by key |
| R19 | Outbox publisher sends then crashes | Redelivery creates no duplicate downstream effect |
| R20 | `Client`/`Sender` SOAP Fault from invalid XSD | Never retries verbatim |
| R21 | Business SOAP Fault `ORDER_NOT_FOUND` | Does not retry unless contract specifies |
| R22 | `Server`/`Receiver` SOAP Fault from DB timeout | Classified transient yet retried safely only with key |
| R23 | HTTP 503/429 from gateway | Honors policy/`Retry-After`; never retries infinitely |
| R24 | Gateway auto-retries SOAP POST | Actual attempts multiply; block or control at gateway |
| R25 | Both HTTP client and service retry 3 times | Test catches amplification beyond 3 attempts |
| R26 | Backoff without jitter across 1,000 clients | Reproduces herd; apply jitter and retry budget |
| R27 | Overall deadline smaller than sum of per-attempt budgets | Never starts a new attempt past deadline |
| R28 | `InterruptedException` during backoff sleep | Restores interrupt flag and exits cleanly |
| R29 | Valid `SOAPAction` with wrong QName | Business logic does not run; contract validation rejects |
| R30 | Retry reuses stale WS-Security timestamp/nonce | Security rejects replay; build fresh message keeping same key |
| R31 | Unsigned Header idempotency key | Security policy detects/refuses to treat as trusted identity |
| R32 | Key TTL expires while client still retries | Behavior matches retention contract; prevents unintended duplicates |
| R33 | Retried SOAP response re-signed | Business outcome stays identical despite changed bytes/signature |
| R34 | Java and .NET clients generated from WSDL | Both honor published key, Fault, and retry contract |
| R35 | Total network loss with no SOAP Envelope | Client classifies transport/`UNKNOWN`, no fake SOAP Fault |
| R36 | One business intent taking 3 HTTP attempts | Metrics separate `intents=1`, `attempts=3`, `effects=1` |

**Tests R07/R08/R14/R18/R19 are the most critical** for proving duplicate-effect prevention in the real world. Tests that merely call Java methods directly or assert HTTP 200 miss the exact failure modes the system must prevent.

## 23. Troubleshooting Common Incidents

| Symptom | Layer-accurate hypothesis | Action |
| --- | --- | --- |
| Client reports read timeout, server logs success | Response arrived late or dropped | Look up by idempotency key/correlation; never retry blindly |
| Duplicate orders appear after retries | Unstable key or non-atomic server dedup | Fix client key reuse and DB unique constraints |
| Two pods process the same key simultaneously | Check-then-insert race | Enforce atomic claim/locking and `PROCESSING` state |
| Retry with same key and altered data succeeds | Missing fingerprint validation | Enforce fingerprint match and reject key reuse |
| Different client reads another's response for same key | Key not scoped by principal | Add authentication/authorization scoping |
| Server stays stuck in `PROCESSING` | Crash or stale lease lacking reconciliation | Build recovery worker and uncertain-state handling |
| Saved `SUCCEEDED` but event never published | Missing outbox / atomic publication | Write event to outbox in the same transaction |
| Duplicate emails/payments despite single order | Downstream lacks deduplication | Pass `eventId`/idempotency key to downstream effects |
| Retry loop triggers traffic spike | Missing backoff/jitter or multi-layer retries | Enforce retry budgets/circuit breakers and single retry owner |
| Timeouts fire too often under high load | Real SLOs differ from assumptions | Measure p95/p99 and pool stats; tune to deadline |
| SOAP Fault treated as timeout | Broken client exception classification | Separate SOAP Faults, transport errors, and OXM errors |
| TLS errors retried continuously | Policy catches broad `IOException` | Exclude permanent handshake/cert failures |
| SOAP Header has `MessageID` yet two orders created | Addressing confused with idempotency | Use dedicated business key + server persistence |
| Same SOAP Body hashes differently on retry | Hashing raw XML or security timestamps | Canonicalize business fields per contract |
| Expired key lets old retry execute as new | Retention shorter than retry/reconcile window | Align TTL and published retention policy |
| Failover to DR creates duplicate order | DR lacks shared idempotency state | Coordinate state/route pinning and reconciliation |

### Investigation Sequence When a Duplicate Order Occurs

1. Extract the **business intent / idempotency key** for both executions along with verified principal/tenant.
2. Inspect every attempt: timestamps, destination, `SOAPAction`, QName, transport status, Fault/detail.
3. Reconstruct database commit order and when the client did or did not receive responses.
4. Compare request fingerprints and deduplication decisions; inspect unique constraints and transactions.
5. Check whether gateways or HTTP clients retried silently, and check concurrent pods.
6. Trace downstream effects: outbox, broker redeliveries, external payments/emails.
7. Compensate/reconcile the duplicate transaction safely—do not merely patch code for future calls.
8. Add a regression test dropping the response **after commit**, not just pre-send failures.

## 24. Hands-On Exercise: Hardening a Recovery Policy

**Scenario:** A Spring Boot app uses `WebServiceTemplate` to call `CreateOrder` at a partner. `HttpUrlConnectionMessageSender` sets 3 s connect timeout and 8 s read timeout. On `WebServiceIOException`, the app retries against a DR endpoint up to 4 times, generating a new UUID each time. The partner only logs `requestId` with no unique constraint. After a day of flaky networking, duplicate orders and duplicate confirmation emails appear.

**Task:** identify at least six defects to fix and design a test suite proving duplicate effects cannot recur.

**Guided solution:**

1. **Stop blind retries** on order creation until partner-backed deduplication or reconciliation exists.
2. Generate **one idempotency key per business intent** prior to the first send and preserve it across every retry.
3. Put the key in the **XSD/contract** or specified header; never substitute `SOAPAction` or `MessageID`.
4. Enforce **atomic claim and unique constraints** on the server, scoped by authenticated actor/operation/tenant, storing request fingerprints and states.
5. Return the stored result or status on same-key/same-payload duplicates; reject conflicting payloads.
6. When the server committed and the response dropped, query **`GetOrderByRequestKey`/`GetOperationStatus`** or retry with the same key per contract.
7. Fail over to DR only if it shares the **same contract and idempotency state domain** or uses route pinning/reconciliation—never merely swap URIs.
8. Use a **transactional outbox + consumer deduplication** to stop duplicate emails/events; pass keys or reconcile external payments too.
9. Add jittered backoff, max attempts, overall deadline, circuit breaker/retry budget, and eliminate silent gateway retries.
10. Separate SOAP Faults, XSD/JAXB errors, TLS failures, connect/read timeouts, and business errors so only eligible failures retry.
11. Emit traces with hashed keys, attempt counts, `UNKNOWN`/`PENDING`/`SUCCEEDED` outcomes, and committed effects.
12. Test post-commit dropped responses, concurrent multi-pod duplicates, key conflicts, TTL expiry, failover, and broker redelivery.

**Passing criteria:** For a single key and valid payload, even if the client sends 3 attempts after losing the first response, **only one order and one confirmation email effect occur**, and the result can be queried or replayed cleanly per contract. Until proven by tests, never claim the system is retry-safe.

## 25. Timeout, Retry, and Idempotency Implementation Checklist

1. **Distinguish timeout types**: pool lease, connect, TLS, send, read, and overall deadline; know which stage may have reached the server.
2. **Never equate timeout with business failure**: read timeouts can occur after server commit.
3. **Define idempotency by business effects**, never from HTTP `POST` or operation names.
4. **Publish the key in the contract** (XSD/Body or explicitly governed SOAP Header), along with scope and TTL/retention.
5. **Generate the key once** per intent and preserve it across all retries; never mint a new key per attempt.
6. **Enforce server unique constraints + atomic claims**, handling concurrency across multiple instances.
7. **Persist fingerprints and results/states** to distinguish replays, payload conflicts, and in-flight work.
8. **Design recovery/reconciliation** for indeterminate states and external side effects.
9. **Protect events and downstream effects** via outbox, consumer deduplication/idempotency, or compensation.
10. **Classify errors accurately**: XSD/JAXB, SOAP Faults, security, HTTP status, and transport exceptions.
11. **Bound retries with backoff, jitter, and overall deadlines**; designate one retry owner per policy.
12. **Set timeouts on the message sender/HTTP client**, never expecting `WebServiceTemplate` or `setDefaultUri` to provide them automatically.
13. **Never retry bad tokens/certificates** or disable TLS/WS-Security to force calls through.
14. **Separate idempotency keys, `MessageID`, nonces, timestamps, and correlation IDs** without conflating roles.
15. **Never trust raw unverified headers as principals**; enforce tenant/operation authorization.
16. **Never fail over blindly to DR**, especially when dedup state is unshared or data residency rules apply.
17. **Keep SOAP Faults/responses contract-aligned**: stable business error codes and WSDL/XSD-defined detail QNames.
18. **Track intents, attempts, and committed effects separately**, with reconciliation workflows for `UNKNOWN` outcomes.
19. **Test post-commit dropped responses and concurrent duplicates**, not merely mocked `IOException`s.
20. **Test over real transport**: proxies, gateways, TLS/mTLS, timeouts, SOAP 1.1/1.2, WS-Security, and interop clients.

**Conclusion:** In Spring-WS, timeouts cap how long clients wait; retries absorb transient failures; and **idempotency backed by durable server-side transaction state** is what stops one intent from producing duplicate business side effects when responses are lost. For contract-first SOAP, align all four layers: **transport with timeouts and error classification**, **XSD/WSDL publishing keys and structured faults**, **application services with atomic deduplication and reconciliation**, and **clients with retry budgets, backoff, and one consistent key across attempts**. Only after testing *server committed yet client never received the response* can an enterprise integration genuinely claim retry safety.
