# Correlating Client-Side Responses with Server-Side Events or State

A `MockMvc` test returning `200 OK` does not guarantee that business state was committed to the database. An API returning `202 Accepted` even less means an asynchronous job has finished. The reverse is equally dangerous: an unauthorized request receives `403 Forbidden`, yet the service might have already created a job, published a message, or updated data **before** being rejected. Therefore, a valuable integration test must correlate **the HTTP response observed by the client** with **the events, transactions, and state that actually occurred on the server**.

This lesson belongs to the **End-to-End Integration** chapter of the **SPRING_SECURITY_TESTING** module, focused on verifying authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive stacks. Learners use `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and permitted or rejected cases. In this lesson, we connect requests and identities to HTTP statuses/bodies/headers, database state, outboxes, message brokers, and workers/consumers, while highlighting the difference between mock-principal tests and real Bearer token tests.

> **Invariant:** A successful response must match server-side state per the contract; a rejected response must leave behind zero unauthorized business mutations. Security audit events for denied access may still be valid; never confuse security audits with successful business events.

## 1. Two Sides to Correlate in Every Test Case

### 1.1. What does the client observe?

At the HTTP boundary, the client can observe:

- **Status codes**: `200`, `201`, `202`, `204`, `401`, `403`, `404`, `409`, `5xx`, etc.
- **Response body**: resource ID, result, status, error code, job information.
- **Response headers**: `Location`, `ETag`, `X-Correlation-ID`, `Retry-After`, cookies/sessions per flow.
- **Completion timing**: whether the response succeeds before timeout, and whether a stream closed or is still emitting.
- **Subsequent request results**: what re-reading the resource shows, and whether another user can gain unauthorized access.

A DTO containing `status="APPROVED"` can be constructed **before commit**; if the transaction rolls back, asserting JSON alone is insufficient. A body `{"status":"QUEUED"}` from a `202` API only means the job was accepted if the server also persisted a durable **processing intent** per contract.

### 1.2. What does the server actually do?

Depending on architecture, the server may:

- Run `SecurityFilterChain` or `SecurityWebFilterChain` for authentication and authorization.
- Check object-level authorization by owner/tenant inside the service.
- Write to the database and commit the transaction.
- Write a transactional outbox row or enqueue a business command.
- Publish a message to a broker; a consumer receives it and updates a read model.
- Write an audit log on request success or rejection.
- Send emails, webhooks, payments, or mutate caches.

These actions **do not always finish at the exact same moment** as the HTTP response.

```mermaid
sequenceDiagram
    participant T as Client/Test
    participant S as Spring Security
    participant A as Application Service
    participant D as Database
    participant O as Outbox
    participant W as Worker/Consumer
    T->>S: POST /api/orders/{id}/approve
    S->>S: Verify authentication and scope
    S->>A: Allow service invocation
    A->>D: Check owner and write APPROVED
    A->>O: Save ORDER_APPROVED inside transaction
    D-->>A: Commit
    A-->>T: 200 + orderId + status + correlationId
    O->>W: Event published after commit
    W->>D: Read model updated
    T->>D: Correlate state and events
```

**State clearly what was verified:** seeing an outbox row does not prove the broker received it; seeing a broker message does not prove the consumer finished; seeing `202` does not prove the worker succeeded.

## 2. The HTTP Contract Dictates State Expectations

| Response | Meaning in common designs | Required server-side evidence |
|---|---|---|
| `200 OK` | Synchronous operation processed | Corresponding state written/committed, consistent body |
| `201 Created` | Resource created | Resource exists, `Location` and ID match |
| `202 Accepted` | Job/command accepted | Job/command exists; completion happens later |
| `204 No Content` | Operation succeeded without body | Accurate state, empty body |
| `401 Unauthorized` | Lacks valid authentication | No protected business operation triggered |
| `403 Forbidden` | Valid identity, insufficient authority | No unauthorized resource mutation |
| `404 Not Found` | Resource missing or hidden per policy | No leakage of another tenant's data |
| `409 Conflict` | Invalid transition/version | No false success event emitted |
| Timeout or `5xx` | Request failed or outcome unknown | Must check transaction, rollback, retry/idempotency |

Never assume a `5xx` or **client timeout** means the server did not commit: the response can be lost after the database already committed. If the API permits retries, verify **idempotency** and state keyed by command ID.

### 2.1. Example of a meaningful `202` response

```http
POST /api/exports HTTP/1.1
Authorization: Bearer <test-access-token>
X-Correlation-ID: trace-export-001
Idempotency-Key: export-command-001
```

```http
HTTP/1.1 202 Accepted
Location: /api/exports/jobs/job-123
Content-Type: application/json

{"jobId":"job-123","status":"QUEUED"}
```

At response time, the server should have persisted job `job-123` as `QUEUED`; the final exported file **need not exist yet**. To prove end-to-end execution, the test must wait for the worker to transition it to `COMPLETED`, verifying the right owner/tenant and corresponding event.

## 3. Correlation ID: Linking Responses, Rows, and Events

One request can leave multiple traces:

```text
X-Correlation-ID = e2e-order-001
         |
         +-- HTTP 200 / body.orderId
         +-- orders[id].status=APPROVED
         +-- outbox[correlationId].type=ORDER_APPROVED
         +-- broker[correlationId].eventId
         +-- projection[orderId].status=APPROVED
```

Use specific IDs instead of `findLatestEvent()` or `repository.count()`, especially when tests run in parallel.

| Value | Meaning | Is it a credential? |
|---|---|---|
| `correlationId` | Traces a flow | No |
| `requestId` | Single HTTP call | No |
| `idempotencyKey` | Identifies a business command across retries | No; must be scoped to actor/tenant |
| `orderId`/`jobId` | Identifies a resource | No |
| `eventId` | Deduplicates re-delivered events | No |
| `actorSubject` | Authenticated identity of the actor | Must come from a trusted source |
| `tenantId` | Ownership/permission scope | Must be verified |

Example:

```java
String cid = "e2e-" + UUID.randomUUID();
String idempotencyKey =
        "approve-" + UUID.randomUUID();
```

If clients are allowed to supply correlation IDs, the server must constrain format/length. **Never treat a client-sent ID as authentication proof or a role**, and never trust `X-Actor-Id` to populate an event's `actorSubject`.

### 3.1. One relational assertion beats four disconnected assertions

```text
response.orderId          == persistedOrder.id
response.status           == persistedOrder.status
response.correlationId    == outbox.correlationId
outbox.aggregateId        == persistedOrder.id
outbox.actorSubject       == authenticatedPrincipal.name
```

An outbox event with the right type belonging to a different order is still a bug. A body with the right `status` carrying another tenant's `orderId` is also a bug. The goal of the test is **correlating causal relationships**.

## 4. Choose the Right Integration Level and Scope of Proof

| Level | Tooling | What it can prove | What it does not prove |
|---|---|---|---|
| Unit | JUnit, mock services | Local rules | HTTP/filters/DB |
| In-JVM HTTP | `MockMvc` + Spring context | Servlet filters, controller/service/repositories if kept real | Network sockets, issuer/JWT if using mock principal |
| Real HTTP server | `@SpringBootTest(RANDOM_PORT)`, WebTestClient/TestRestTemplate | Serialization/network/filters and persistence in test environment | External systems if stubbed |
| Broker/consumer integration | Testcontainers, fake/sandbox broker | Publish/delivery/consumer up to asserted boundary | Entire production ecosystem |
| Browser/IdP E2E | Browser + sandbox IdP + application | Redirects/login/sessions and business logic per scenario | Full OAuth2/OIDC protocol certification |

`mockJwt()`/`jwt()` supply mocked authentication for testing authorization, **without running a JWT decoder to verify signatures**. When you need to prove invalid tokens are blocked before business logic, add HTTP tests sending genuinely signed Bearer JWTs processed by the application's real decoder/validators/converter.

A passing `MockMvc` test with a real database is a **useful integration test**, yet it is not E2E from browser through IdP to message consumer unless those pieces actually executed.

## 5. Sample Scenario: Approving an Order

Consider the API:

```http
POST /api/orders/{orderId}/approve
Authorization: Bearer <token>
X-Correlation-ID: e2e-order-123
```

Business contract:

1. Requires authority `SCOPE_orders.approve`.
2. Only the owner (or an explicitly defined admin per policy) may approve.
3. Only `PENDING` orders transition to `APPROVED`.
4. On success, write `APPROVED` and outbox `ORDER_APPROVED` **inside the same database transaction**.
5. Response `200` returns order ID, status, and correlation ID.
6. On `401/403` or `409`, no transition or approval-success event occurs.
7. A publisher may emit the outbox post-commit; a consumer updates the projection asynchronously.

Response:

```json
{
  "orderId": "b16671d8-6c28-43ca-9321-a442e4e3b977",
  "status": "APPROVED",
  "correlationId": "e2e-order-123"
}
```

Outbox:

```json
{
  "eventId": "47bead34-fd05-46b9-ade3-a3d0d60da945",
  "eventType": "ORDER_APPROVED",
  "aggregateId": "b16671d8-6c28-43ca-9321-a442e4e3b977",
  "actorSubject": "alice",
  "correlationId": "e2e-order-123"
}
```

**Distinction:** The outbox is the persisted intent to publish an event; `ORDER_APPROVED` on the broker is the published event; the read model state is the consumer's effect. These layers can share a correlation ID while completing at different times.

## 6. Service Transactions and Outbox

Illustrative Spring MVC service using real repositories:

```java
@Service
public class OrderApprovalService {

    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public OrderApprovalService(
            OrderRepository orders,
            OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public ApprovalReceipt approve(
            UUID orderId,
            String actorSubject,
            String correlationId) {

        OrderEntity order = orders.findById(orderId)
            .orElseThrow(() ->
                new ResponseStatusException(
                    HttpStatus.NOT_FOUND));

        if (!order.getOwnerSubject().equals(actorSubject)) {
            throw new AccessDeniedException(
                "Not authorized for this order");
        }

        if (order.getStatus() != OrderStatus.PENDING) {
            throw new ResponseStatusException(
                HttpStatus.CONFLICT);
        }

        order.setStatus(OrderStatus.APPROVED);
        orders.save(order);

        outbox.save(OutboxEvent.orderApproved(
            UUID.randomUUID(),
            order.getId(),
            actorSubject,
            correlationId));

        return new ApprovalReceipt(
            order.getId(),
            OrderStatus.APPROVED,
            correlationId);
    }
}
```

Illustrative models:

```java
public record ApprovalReceipt(
        UUID orderId,
        OrderStatus status,
        String correlationId) {}

public enum OrderStatus {
    PENDING, APPROVED, CANCELLED
}
```

Typical imports:

```java
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
```

`OrderEntity`, `OutboxEvent`, repositories, and the `orderApproved(...)` factory are components **to be defined by the application** matching its real schema; the example shows the architecture rather than a standalone runnable project.

### 6.1. Transaction boundaries must be sound before testing

- Orders and the outbox must be managed by **the same transaction manager/backing resource** for atomic commits.
- A Java transaction **does not automatically span an external message broker**.
- Never publish business events to a broker before commit if the contract requires rollbacks to leave no success event.
- If using JPA `@Version`, assert the persisted version only **after flush/commit**, not from a pre-flush DTO.
- `@Transactional` must be invoked through a Spring proxy; self-invocation can bypass transactional advice.
- Never assume `ResponseEntity.ok(...)` guarantees transaction success if code builds a response and fires off out-of-transaction work.

## 7. Controller Returning Evidence to the Client

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderApprovalService approvals;

    OrderController(OrderApprovalService approvals) {
        this.approvals = approvals;
    }

    @PostMapping("/{id}/approve")
    ResponseEntity<ApprovalReceipt> approve(
            @PathVariable UUID id,
            Authentication authentication,
            @RequestHeader("X-Correlation-ID")
                    String correlationId) {

        ApprovalReceipt receipt = approvals.approve(
            id,
            authentication.getName(),
            correlationId);

        return ResponseEntity.ok()
            .header("X-Correlation-ID", correlationId)
            .body(receipt);
    }
}
```

Imports:

```java
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
```

The correlation header in this example is mandatory to simplify correlation. Production may generate an ID when the header is absent; in that case, tests must capture the ID from the response. For requests blocked **before reaching the controller**, do not assert headers added by the controller unless a correlation filter runs before the security chain.

`authentication.getName()` must read the identity authenticated by Spring Security; never trust an `actorSubject` supplied by the client in the body or header.

## 8. SecurityFilterChain Checks Scope Before Business Services

Example of a purely stateless Bearer API:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http)
        throws Exception {

    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(
                HttpMethod.POST,
                "/api/orders/{id}/approve")
                .hasAuthority("SCOPE_orders.approve")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults()))
        .build();
}
```

Imports:

```java
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
```

CSRF is disabled in this example strictly because **it assumes the API does not use browser cookie-borne automatic authentication** and the threat model was evaluated. If the app uses sessions/cookies, never copy CSRF-disabling settings. When testing POSTs with CSRF enabled, send `.with(csrf())` so CSRF-induced `403`s are not confused with missing-scope rejections.

`hasAuthority("SCOPE_orders.approve")` is endpoint-level authorization. **Object-level authorization** lives in the service: Alice holding the scope still cannot approve Bob's order. Both layers need separate tests.

## 9. MockMvc Integration: Re-Reading DB and Outbox After the Response

Basic dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

With Testcontainers or a production-compatible test database, create two orders: Alice's and Bob's, both in `PENDING` state.

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderApprovalSecurityIT {

    @Autowired MockMvc mvc;
    @Autowired OrderRepository orders;
    @Autowired OutboxRepository outbox;

    UUID aliceOrderId;
    UUID bobOrderId;

    @BeforeEach
    void seed() {
        outbox.deleteAll();
        orders.deleteAll();

        aliceOrderId = orders.save(
            OrderEntity.pendingFor("alice")
        ).getId();

        bobOrderId = orders.save(
            OrderEntity.pendingFor("bob")
        ).getId();
    }
}
```

This is the test skeleton for the examples below. `pendingFor(...)` and `findByCorrelationId(...)` are domain helpers/methods. When running multiple tests in parallel **against the same database**, avoid indiscriminate `deleteAll()` calls: isolate schemas/containers/namespaces or clean up by fixture ID.

**Be careful with `@Transactional` on test classes:** MockMvc may run inside a test-managed transaction, whereas async workers/consumers or servers on separate ports use separate transactions. That can mask real commit bugs or roll back data when the test ends. To prove state committed, re-read the DB from an independent transaction after the response and clean up explicitly.

### 9.1. Positive case: response, row, and event must match

```java
@Test
void approvalResponseMatchesStateAndOutbox()
        throws Exception {

    String cid = "approve-" + UUID.randomUUID();

    mvc.perform(post(
            "/api/orders/{id}/approve",
            aliceOrderId)
            .with(jwt()
                .jwt(j -> j.subject("alice"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_orders.approve")))
            .header("X-Correlation-ID", cid))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "X-Correlation-ID", cid))
        .andExpect(jsonPath("$.orderId")
            .value(aliceOrderId.toString()))
        .andExpect(jsonPath("$.status")
            .value("APPROVED"))
        .andExpect(jsonPath("$.correlationId")
            .value(cid));

    OrderEntity persisted = orders
        .findById(aliceOrderId).orElseThrow();

    assertThat(persisted.getStatus())
        .isEqualTo(OrderStatus.APPROVED);

    assertThat(outbox.findByCorrelationId(cid))
        .singleElement()
        .satisfies(event -> {
            assertThat(event.getEventType())
                .isEqualTo("ORDER_APPROVED");
            assertThat(event.getAggregateId())
                .isEqualTo(aliceOrderId);
            assertThat(event.getActorSubject())
                .isEqualTo("alice");
            assertThat(event.getCorrelationId())
                .isEqualTo(cid);
        });
}
```

Static imports:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;
```

This test verifies the response, persisted state, and outbox in a single approval flow. Because `jwt()` injects authentication directly, it **only** checks the flow from authenticated request to persistence; it does not prove the JWT decoder accepts validly signed tokens.

### 9.2. Missing scope: 403 and no state written

```java
@Test
void missingScopeCannotChangeOrderOrOutbox()
        throws Exception {

    String cid = "deny-scope-" + UUID.randomUUID();

    mvc.perform(post(
            "/api/orders/{id}/approve",
            aliceOrderId)
            .with(jwt()
                .jwt(j -> j.subject("alice"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_orders.read")))
            .header("X-Correlation-ID", cid))
        .andExpect(status().isForbidden());

    assertThat(orders.findById(aliceOrderId)
        .orElseThrow().getStatus())
        .isEqualTo(OrderStatus.PENDING);

    assertThat(outbox.findByCorrelationId(cid))
        .isEmpty();
}
```

An isolated `403` status could come from CSRF or another security matcher; pairing it with the `200` valid-scope test on the same endpoint confirms the exact cause.

### 9.3. Valid scope, wrong owner: object-level authorization

```java
@Test
void aliceCannotApproveBobsOrder()
        throws Exception {

    String cid = "deny-owner-" + UUID.randomUUID();

    mvc.perform(post(
            "/api/orders/{id}/approve",
            bobOrderId)
            .with(jwt()
                .jwt(j -> j.subject("alice"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_orders.approve")))
            .header("X-Correlation-ID", cid))
        .andExpect(status().isForbidden());

    assertThat(orders.findById(bobOrderId)
        .orElseThrow().getStatus())
        .isEqualTo(OrderStatus.PENDING);

    assertThat(outbox.findByCorrelationId(cid))
        .isEmpty();
}
```

If the product intentionally hides other users' resources with `404`, adjust the expected status to match the contract. Whether the status is `403` or `404`, the crucial postcondition is that Bob's order and events remain untouched.

Add a positive test where Bob approves Bob's own order with the right scope to catch "all orders get rejected" bugs that cause negative tests to falsely pass.

### 9.4. No credentials: 401 and no event created

```java
@Test
void anonymousRequestDoesNotApprove()
        throws Exception {

    String cid = "deny-anon-" + UUID.randomUUID();

    mvc.perform(post(
            "/api/orders/{id}/approve",
            aliceOrderId)
            .header("X-Correlation-ID", cid))
        .andExpect(status().isUnauthorized());

    assertThat(orders.findById(aliceOrderId)
        .orElseThrow().getStatus())
        .isEqualTo(OrderStatus.PENDING);

    assertThat(outbox.findByCorrelationId(cid))
        .isEmpty();
}
```

Never put `@WithMockUser` on a test meant to send an anonymous request. If the system enables HTTP Basic, sessions, CSRF, or custom entry points, verify those rules matching the configuration and separate causes behind each status code.

### 9.5. Conflict: no false success event emitted

```java
@Test
void alreadyApprovedOrderIsNotApprovedAgain()
        throws Exception {

    OrderEntity order = orders
        .findById(aliceOrderId).orElseThrow();
    order.setStatus(OrderStatus.APPROVED);
    orders.save(order);

    String cid = "conflict-" + UUID.randomUUID();

    mvc.perform(post(
            "/api/orders/{id}/approve",
            aliceOrderId)
            .with(jwt()
                .jwt(j -> j.subject("alice"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_orders.approve")))
            .header("X-Correlation-ID", cid))
        .andExpect(status().isConflict());

    assertThat(outbox.findByCorrelationId(cid))
        .isEmpty();
}
```

Some APIs make approve idempotent and return `200` instead of `409`; tests must match the contract. In either case, ensure retries do not create **unintended duplicate approval side effects**.

## 10. Security Audits Differ from Business Events

A rejected request may still produce an audit entry:

```text
SECURITY_ACCESS_DENIED
actorSubject=alice
resourceId=bob-order-id
correlationId=deny-owner-...
```

This is valid behavior when required by policy. What must never happen is:

```text
ORDER_APPROVED
actorSubject=alice
aggregateId=bob-order-id
```

| Channel | May appear when rejected? | Proper test assertion |
|---|---|---|
| Authentication failure audit | Yes | Logs error category without leaking credentials |
| Access denied audit | Yes | Actor and resource match policy |
| Business outbox `ORDER_APPROVED` | No | Zero rows for the rejected command |
| Payment/email/business job | No | No unauthorized enqueue or side effect |
| Tracing/metrics | Yes | Not misclassified as a success event |
| DB Order `APPROVED` | No | Remains `PENDING` for the rejected resource |

Do not use `verifyNoInteractions(auditPublisher)` to prove a request stayed out of business logic if the application intentionally audits rejected requests. Measure **the business command gateway** or order/outbox tables instead.

### 10.1. Preventing actor spoofing via headers

If a request sends:

```http
X-Actor-Id: admin
Authorization: Bearer <alice-token>
```

The server must take `actorSubject` from the real authentication, never trusting `X-Actor-Id`. A test can confirm the resulting event still records Alice as actor, or that the request is rejected if policy forbids that header. With OIDC, stable identities should typically bind to `(issuer, subject)`, not merely a self-reported email.

## 11. Testing Real HTTP Requests and Genuinely Signed JWTs

`MockMvc` checks the HTTP stack inside the JVM without opening a socket. To observe requests over a real network, use:

```java
@SpringBootTest(
    webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApprovalRealHttpIT {

    @LocalServerPort
    int port;

    WebTestClient http;

    @BeforeEach
    void bind() {
        http = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .responseTimeout(Duration.ofSeconds(3))
            .build();
    }
}
```

`WebTestClient.bindToServer()` can send HTTP requests to either a running **Servlet server or Reactive server**. With Spring Boot WebFlux, it is particularly convenient; with Spring MVC, you can use `TestRestTemplate` if the project prefers.

### 11.1. Real positive token, followed by re-reading state

```java
String cid = "real-http-" + UUID.randomUUID();

String signedJwt = testTokens.validJwt(
        "alice", Set.of("orders.approve"));

http.post()
    .uri("/api/orders/{id}/approve", aliceOrderId)
    .headers(h -> h.setBearerAuth(signedJwt))
    .header("X-Correlation-ID", cid)
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "X-Correlation-ID", cid)
    .expectBody()
    .jsonPath("$.orderId")
        .isEqualTo(aliceOrderId.toString())
    .jsonPath("$.status")
        .isEqualTo("APPROVED");
```

`testTokens` is a test JWT signing helper, not the `jwt()` mock. Keep the production-configured `JwtDecoder` or `ReactiveJwtDecoder`, issuer/audience/timestamp validators, and authorities converter active. The IdP's JWKS can be stubbed via a local server holding the fixture's public key.

After the request, query the DB/outbox **against the exact datasource used by the running server** and assert similarly to section 9. If the server runs in a separate process/container, do not assume an autowired repository in the test process sees the same database; use a clearly defined observation port.

### 11.2. Invalid tokens: state must also remain unchanged

Create independent cases:

- JWT signed with an unknown private key, unexpired claims, valid issuer/audience → `401`.
- Validly signed JWT with wrong issuer → `401` with a real issuer validator.
- Validly signed JWT with wrong audience → `401` with a real audience validator.
- Validly signed JWT with valid identity lacking scope → `403`.
- Validly signed JWT with valid scope but wrong owner → `403`/`404` per policy.

For every case, assert the order remained unchanged and zero business events were emitted. A single token failing signature, issuer, and audience simultaneously only proves the request was rejected—**it cannot distinguish which validator actually worked**.

## 12. `202 Accepted`: Waiting Conditionally for Workers and Read Models

Suppose an endpoint creates a report-export job:

```mermaid
stateDiagram-v2
    [*] --> QUEUED : HTTP 202
    QUEUED --> RUNNING : Worker picks up command
    RUNNING --> COMPLETED : File ready
    RUNNING --> FAILED : Processing error
    QUEUED --> CANCELLED : Per policy
```

**Step 1: verify acceptance**

```java
MvcResult result = mvc.perform(
        post("/api/exports")
            .with(jwt()
                .jwt(j -> j.subject("alice"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_exports.create")))
            .header("X-Correlation-ID", cid))
    .andExpect(status().isAccepted())
    .andExpect(jsonPath("$.status")
        .value("QUEUED"))
    .andReturn();

JobAccepted accepted = objectMapper.readValue(
    result.getResponse().getContentAsString(),
    JobAccepted.class);

assertThat(jobRepository.findById(accepted.jobId()))
    .isPresent()
    .get()
    .extracting(ExportJob::getOwnerSubject)
    .isEqualTo("alice");
```

`JobAccepted`, `ExportJob`, repositories, and the endpoint are contract examples. An API returning `202` should only confirm that the job was persisted. Without a durable row/command, the response creates false expectations for clients.

**Step 2: wait for server-side completion**

```java
await()
    .atMost(Duration.ofSeconds(5))
    .pollInterval(Duration.ofMillis(50))
    .untilAsserted(() -> {
        ExportJob job = jobRepository
            .findById(accepted.jobId())
            .orElseThrow();

        assertThat(job.getStatus())
            .isEqualTo(ExportStatus.COMPLETED);
        assertThat(job.getCorrelationId())
            .isEqualTo(cid);
        assertThat(job.getOwnerSubject())
            .isEqualTo("alice");
    });
```

Imports:

```java
import static org.awaitility.Awaitility.await;
import java.time.Duration;
```

`untilAsserted` stops immediately once the condition holds and fails if the deadline expires. Never use `Thread.sleep(5000)` or poll the **job-creation** endpoint again; only poll status/repositories using read operations.

### 12.1. Listening for the event matching the correlation ID

```java
await()
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() ->
        assertThat(eventSink.events())
            .anySatisfy(event -> {
                assertThat(event.getEventType())
                    .isEqualTo("EXPORT_COMPLETED");
                assertThat(event.getCorrelationId())
                    .isEqualTo(cid);
                assertThat(event.getJobId())
                    .isEqualTo(accepted.jobId());
            }));
```

Test collectors/consumers must subscribe **before** the request triggers the event, or use a durable subscription with offsets. Subscribing after publish can miss events even when the system works properly.

**Scope of proof:** An existing outbox row does not prove the broker received it; broker receipt does not prove the consumer updated the projection. To assert both, observe both boundaries.

## 13. Testing That Rejections Create Zero Asynchronous Side Effects

This is a weak check:

```java
mvc.perform(post("/api/exports")
        .with(user("mallory").roles("GUEST"))
        .with(csrf()))
    .andExpect(status().isForbidden());

assertThat(jobRepository.count()).isZero();
```

A worker might simply not have written the job yet when the test checks. The test risks a **false negative**: `403` is right, yet an unauthorized job-creation message was already enqueued.

### 13.1. Verify zero enqueues at the business gateway

If every job must pass through `ExportCommandGateway`:

```java
mvc.perform(post("/api/exports")
        .with(user("mallory").roles("GUEST"))
        .with(csrf()))
    .andExpect(status().isForbidden());

verifyNoInteractions(exportCommandGateway);
```

This is a skeleton: the gateway must genuinely be the **sole dispatch point** for jobs in the flow. If security auditing is active, do not run `verifyNoInteractions` on the audit gateway because auditing denials is valid.

### 13.2. Waiting for absence over a meaningful window

```java
await()
    .during(Duration.ofMillis(300))
    .atMost(Duration.ofSeconds(2))
    .pollInterval(Duration.ofMillis(25))
    .until(() ->
        outbox.findByCorrelationId(denyCid).isEmpty());
```

This verifies that the "no event" condition holds throughout an **observation window**. It does not prove an event can never appear after the window closes. Choose the window based on contract/worker latency. For high security risk, combine with "no enqueue" assertions or a test-controlled gate.

### 13.3. Test-controlled gate instead of blind sleeping

A fake worker can hold queued commands until the test opens a gate:

1. Register the fake/collector before the request.
2. Send the unauthorized request.
3. Assert the enqueue gateway received no command with that correlation ID.
4. Open the gate and wait for any **already-received** commands to finish processing.
5. Read DB/outbox to confirm zero changes from the rejected request.

This reduces reliance on wall-clock timing and helps prove upstream authorization blocked the unauthorized command.

## 14. Transactional Outbox, Rollbacks, and Publish Failures

An anti-pattern when consistency is required:

```java
order.setStatus(APPROVED);
orders.save(order);
messagePublisher.publish("ORDER_APPROVED", orderId);
```

If the event reaches the broker while the DB rolls back, consumers may process an order that was never actually approved. If the DB commits while publishing fails, the client sees success while consumers stay unaware of the change. A transaction annotation **does not automatically cover an external broker**.

Transactional outbox:

```text
BEGIN DB TRANSACTION
  update orders set status = APPROVED
  insert outbox(eventId, ORDER_APPROVED, orderId, actor, cid)
COMMIT
       |
       v
Publisher reads outbox after commit
       |
       v
Broker (may retry/deliver multiple times)
       |
       v
Idempotent consumer / read model
```

Cases to separate:

| Induced failure | Contract response | Order DB | Outbox | Consumer |
|---|---|---|---|---|
| No error | Success | APPROVED | Has event | Receives later |
| Repository error before commit | `5xx`/matching error | Rolled back | Rolled back | No success event |
| Outbox insert error | Must not report approval success | Rolled back | No event | None |
| Transient broker error post-commit | Response may already have succeeded | APPROVED | Event pending/retry | Receives later |
| Consumer error | HTTP need not change | APPROVED | Has event | Retry/DLQ per policy |
| Re-delivered event | No new HTTP request | APPROVED | Old event present | No duplicate business effect |

Never write a test assuming a post-commit broker failure will roll back the database unless the architecture supports distributed transactions. Tests must verify **the guarantees the system actually advertises**.

## 15. Idempotency: Client Retries Must Not Duplicate Business Effects

A client can lose the response after the server commits and retry with the same `Idempotency-Key`. If the API supports idempotency, tests must verify:

- The same actor/tenant and same key receive **the same command/job** or contract-defined response.
- Two success outbox events are never created for a single logical transition.
- Two payments/emails/exports are never triggered due to retries.
- Keys are scoped to actor/tenant and endpoint so another tenant's client cannot reuse a key to leak results.
- If the payload changes under an existing key, handle conflict per policy.

| Scenario | Expected |
|---|---|
| First request with key A | One transition/job |
| Retry key A, identical payload | Zero duplicate side effects |
| Retry key A, different payload | Conflict/contract violation |
| Request key B when order is already approved | `409` or idempotent response per policy |
| Broker delivers duplicate `eventId` | Consumer deduplicates, final state unchanged |
| Two tenants use identical key string | Zero cross-tenant data mixing |

Do not conflate correlation IDs (for tracing) with idempotency keys (for deduplicating retries). With an at-least-once message broker, physical publish counts can exceed one; tests should assert **net business effects** rather than rigidly asserting `times(1)` when retries are valid.

## 16. Reactive WebFlux: HTTP and State in One Reactive Chain

In WebFlux, the security context belongs to the subscription's Reactor Context. If a service calls `.subscribe()` on its own to emit an outbox record and returns `Mono.just(success)`, the response can arrive before the write completes, detaching emit failures from the request.

Controller:

```java
@RestController
@RequestMapping("/api/reactive/orders")
class ReactiveOrderController {

    private final ReactiveOrderService service;

    ReactiveOrderController(
            ReactiveOrderService service) {
        this.service = service;
    }

    @PostMapping("/{id}/approve")
    Mono<ResponseEntity<ApprovalReceipt>> approve(
            @PathVariable UUID id,
            Mono<Principal> principal,
            @RequestHeader("X-Correlation-ID")
                String cid) {

        return principal
            .flatMap(p -> service.approve(
                id, p.getName(), cid))
            .map(receipt -> ResponseEntity.ok()
                .header("X-Correlation-ID", cid)
                .body(receipt));
    }
}
```

With R2DBC and a `ReactiveTransactionManager` on the same database, the service can compose:

```java
public Mono<ApprovalReceipt> approve(
        UUID id, String actor, String cid) {

    return orders.findById(id)
        .switchIfEmpty(Mono.error(
            new ResponseStatusException(
                HttpStatus.NOT_FOUND)))
        .flatMap(order -> {
            if (!order.getOwnerSubject().equals(actor)) {
                return Mono.error(
                    new AccessDeniedException(
                        "Not the owner"));
            }

            if (order.getStatus() != OrderStatus.PENDING) {
                return Mono.error(
                    new ResponseStatusException(
                        HttpStatus.CONFLICT));
            }

            order.setStatus(OrderStatus.APPROVED);

            return orders.save(order)
                .flatMap(saved -> outbox.save(
                    OutboxEvent.orderApproved(
                        UUID.randomUUID(),
                        saved.getId(),
                        actor,
                        cid))
                    .thenReturn(new ApprovalReceipt(
                        saved.getId(),
                        OrderStatus.APPROVED,
                        cid)));
        })
        .as(transactionalOperator::transactional);
}
```

`transactionalOperator` must manage transactions over **the same datasource** used by orders and the outbox. Never do:

```java
outbox.save(event).subscribe(); // Detached subscription, loses boundary
return Mono.just(receipt);
```

If an API is intentionally async fire-and-forget, return `202` once durably enqueued and test the worker separately; do not return `200` "completed" before the work finishes.

### 16.1. WebTestClient mock JWT for verifying policies and state

```java
client.mutateWith(
        mockJwt()
            .jwt(j -> j.subject("alice"))
            .authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_orders.approve")))
    .post()
    .uri("/api/reactive/orders/{id}/approve",
         aliceOrderId)
    .header("X-Correlation-ID", cid)
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.status")
        .isEqualTo("APPROVED");
```

Static import:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockJwt;
```

This test binds to the Spring Security test runtime, not an HTTP client calling a remote server with a mocked context. After the response, assert via reactive repositories:

```java
StepVerifier.create(orders.findById(aliceOrderId))
    .assertNext(order ->
        assertThat(order.getStatus())
            .isEqualTo(OrderStatus.APPROVED))
    .expectComplete()
    .verify(Duration.ofSeconds(2));

StepVerifier.create(
        outbox.findByCorrelationId(cid).collectList())
    .assertNext(events -> {
        assertThat(events).hasSize(1);
        assertThat(events.get(0).getActorSubject())
            .isEqualTo("alice");
        assertThat(events.get(0).getAggregateId())
            .isEqualTo(aliceOrderId);
    })
    .expectComplete()
    .verify(Duration.ofSeconds(2));
```

If a read model updates **asynchronously with delay**, a single immediate subscription after the response may miss the state. In that case, poll with a fresh publisher per attempt or wait on a specific event; do not force an immediate query to stand in for eventual consistency.

### 16.2. Real WebFlux JWT

To test real signature/issuer/audience checks, send a Bearer header to `@SpringBootTest(RANDOM_PORT)` via:

```java
http.post()
    .uri("/api/reactive/orders/{id}/approve",
         aliceOrderId)
    .headers(h -> h.setBearerAuth(signedJwt))
    .header("X-Correlation-ID", cid)
    .exchange()
    .expectStatus().isOk();
```

Production `ReactiveJwtDecoder`/validators/converters must run for real; the JWKS server or introspection endpoint can be stubbed on loopback. Invalid-token cases must assert **zero events and zero DB changes**, not merely `401`.

## 17. OAuth2/OIDC Login: Sessions and Accounts Are Also Server State

For a Servlet OAuth2/OIDC Client, a test like:

```java
mvc.perform(get("/api/profile")
        .with(oidcLogin().idToken(t ->
            t.claim("sub", "alice"))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.subject")
        .value("alice"));
```

tests logic given an **already-mocked `OidcUser`**. It does not execute authorization-code redirects, `state`/PKCE checks, the token endpoint, ID token signature checks, or OIDC `nonce` validation.

When the goal is **real E2E login**, run the flow against a test/sandbox authorization server, preserve sessions/cookies, exchange the code, validate tokens, and then correlate:

- Client receives the right redirect/callback and establishes an authenticated session.
- `SecurityContext`/`OAuth2AuthorizedClient` binds the right principal.
- Local account records link by `(issuer, subject)` rather than matching erroneously on email.
- `ACCOUNT_LINKED` events emit only on valid flows; failed logins create no unauthorized local accounts.
- Logout/session expiration behaves per contract on subsequent requests.

Mock OIDC tests belong in the fast suite; real-flow tests belong in a separate suite—neither replaces the other.

## 18. Rejected GETs: Security Also Means Zero Data Leakage

Not only write requests require correlation. Suppose Alice attempts to read Bob's order:

```java
mvc.perform(get("/api/orders/{id}", bobOrderId)
        .with(jwt()
            .jwt(j -> j.subject("alice"))
            .authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_orders.read"))))
    .andExpect(status().isForbidden())
    .andExpect(content().string(
        not(containsString("BOB_PRIVATE_MARKER"))));
```

This snippet assumes a GET endpoint exists and policy denies with `403`. An application may return `404` to conceal resource existence. Either way, verify bodies/headers leak none of Bob's data, the database preserves ownership, and caches/read-models do not return another tenant's data.

You can run Bob's request against the same URL with valid scope to prove the resource exists and the endpoint works when authorized. This control catches "every GET is rejected" bugs that give false-green negative tests.

## 19. Common Pitfalls and Additional Proof Needed

| Test passes, yet... | Real risk | Additional proof needed |
|---|---|---|
| `200 APPROVED` | DB rolled back | Query state in an independent transaction |
| `200 APPROVED` | Event belongs to wrong order | Match `aggregateId`/`correlationId` |
| `202 QUEUED` | Job never persisted | Query job by `jobId` |
| `403` | Enqueued before auth | Spy/fake business gateway |
| `401` | Custom filter still invoked controller | Assert service was never called |
| `404` | Body still leaks Bob's name/metadata | Check body/headers/sanitization |
| `409` | Success event still emitted | Assert zero new business events |
| Retry `200` | Two jobs/payments | Check idempotency and final state |
| Outbox has event | Consumer never received it | Test broker/consumer separately |
| WebFlux `200` | Detached `.subscribe()` failed post-response | Compose publishers, measure effects |
| Missing-scope token returns `403` | CSRF is blocking every POST | Test valid scope with proper CSRF |
| `MockMvc.with(jwt())` returns `200` | Production decoder misconfigured | Test genuinely signed Bearer JWT |
| DB record exists | Belongs to another test | Dedicated correlation IDs and tenants |
| Event count `>=1` | Event belongs to another user | Match actor/aggregate/correlation |

For negative conditions, prioritize **proving no command was dispatched at the source**. An instantaneous DB snapshot only provides proof up to the moment of the read; it does not prove an async worker won't write unauthorized data a few hundred milliseconds later.

## 20. Complete Test Matrix

| ID | Request / actor | Client | Server state | Event |
|---|---|---|---|---|
| E01 | Alice, approve scope, Alice's order | `200` | APPROVED | `ORDER_APPROVED` matching ID |
| E02 | Alice missing scope | `403` | PENDING | No success event |
| E03 | Request without credentials | `401` | PENDING | No success event |
| E04 | Alice with scope, Bob's order | `403/404` | Bob's order unchanged | No success event |
| E05 | Bob, right owner and scope | `200` | APPROVED | Actor Bob |
| E06 | Already-approved order | `409`/idempotent per contract | No re-transition | No unexpected new event |
| E07 | JWT invalid signature | `401` | Unchanged | No success event |
| E08 | JWT wrong audience | `401` if validator requires | Unchanged | No success event |
| E09 | DB error before commit | Error per contract | Rolled back | Outbox rolled back |
| E10 | Outbox insert error | Must not report success | Rolled back | No event |
| E11 | Transient broker error post-commit | May already be `200` | APPROVED | Outbox pending/retry |
| E12 | Consumer retries same event | No new HTTP call | Projection accurate | No duplicate business effect |
| E13 | Authorized export | `202` + jobId | QUEUED | Job command exists |
| E14 | Worker finishes | GET status COMPLETED | Owner-accurate result | Completion event |
| E15 | Rejected export | `401/403` | No job | Not enqueued |
| E16 | Client timeout then retry | Per idempotency contract | Single logical command | No duplicate side effects |
| E17 | Two tenants with colliding resource-like IDs | No cross-tenant leak | Independent data | Event scoped to right tenant |
| E18 | OIDC mock user | Profile handled properly | Local record matches fixture | Does not prove login flow |
| E19 | Real OIDC login fails | Login rejected | No unauthorized session/account | Optional security audit |
| E20 | Alice/Bob in parallel | Per-user responses | No owner mixing | Isolated correlation IDs |

Each test should have dedicated fixtures with explicit actor/tenant/ID. For rejected requests, verify both the response and postconditions; for terminal events, inspect state after consumer processing rather than accepting any arbitrary message.

## 21. Suite Organization and Data Isolation

Suggested structure (not a requirement to create files in this step):

```text
src/test/java/.../orders/
  OrderPolicyTest.java
  OrderApprovalMockMvcIT.java
  OrderApprovalRealHttpIT.java
  OrderOutboxDeliveryIT.java
  OrderProjectionConsumerIT.java
  OrderApprovalBrowserE2E.java
```

Define clear scope per layer:

- `OrderPolicyTest`: owner/scope/transition rules.
- `OrderApprovalMockMvcIT`: Spring filters + controller/service + database/outbox.
- `OrderApprovalRealHttpIT`: real JWT over network + security chain + persistence.
- `OrderOutboxDeliveryIT`: publisher, test broker, and consumer contract.
- `OrderProjectionConsumerIT`: accurate event handling or deduplication.
- `OrderApprovalBrowserE2E`: browser/IdP sandbox when real login flow testing is needed.

Isolate test data by container/schema/namespace rather than running `deleteAll()` on a database shared by parallel suites. Subscribe collectors before triggering events; clean up executors, queues, listeners, and pending tasks after tests. Never place production credentials into fixtures or logs. Polling must use **read** operations, never repeatedly calling business-command creation endpoints.

## 22. Diagnosing Mismatches Between Response and State

**HTTP `200` yet DB/outbox is wrong:**

1. Are the test and server looking at the same datasource/schema?
2. Does the test hold an uncommitted transaction that rolled back after the request?
3. Was `@Transactional` invoked through a Spring proxy?
4. Do the outbox and order share the same transaction manager?
5. Was an event published before commit?
6. Was the actor read from the verified `Authentication`?
7. Does the correlation ID belong to the current request?
8. Was the projection/eventual read model queried too early?
9. Is the consumer/publisher retrying or dead-lettered?
10. Did a parallel test mutate the same ID?

**HTTP `401/403` yet DB mutated:**

1. Do security matchers/filter chains protect the right route?
2. Did side effects run before authorization?
3. Did a custom filter set `401` and still call `doFilter`?
4. Did a service detach `subscribe()`/`@Async` to run after the response?
5. Was an event listener triggered before transaction rollback?
6. Did the test grab the wrong row/event via `findLatest()`?
7. Did a business rule check ownership **after** saving?

When debugging, log correlation IDs, aggregate IDs, state transitions, and exception types; never log access tokens, refresh tokens, passwords, private keys, session cookies, or sensitive user data.

## 23. Comprehensive Hands-on Practice

**Context:** `POST /api/exports` requires `SCOPE_exports.create`; valid requests return `202 Accepted` + jobId, while a worker generates the file and transitions to `COMPLETED`. Unauthorized requests must never enqueue a job.

### Part A — Authorized

1. Set up Alice with valid scope and a unique correlation ID.
2. Send the request via `MockMvc` or `WebTestClient`.
3. Assert `202`, body `jobId` and `QUEUED`, plus correlation header if supported by contract.
4. Query the repository by jobId, asserting owner/tenant/correlation.
5. Await job `COMPLETED` with a bounded deadline.
6. Assert the `EXPORT_COMPLETED` event matches jobId, actor, and correlation ID.

### Part B — Rejected

1. Test a request without a token; assert `401`.
2. Test a valid token missing scope; assert `403`.
3. Test another tenant; assert the appropriate status and zero data leakage.
4. For each case, assert zero jobs/commands/business events tagged with that correlation ID.
5. If enqueuing could be delayed, use a fake gate/spy on the command gateway or observe over a justified window.
6. Include a positive case on the same route to prove not all requests are blindly blocked.

### Part C — Real HTTP and retries

1. Run the app on a random port and send genuinely signed JWTs with production decoder/validators intact.
2. Tokens with invalid signature/issuer/audience return `401` and create no job.
3. Simulate a lost response and retry with the old idempotency key.
4. Assert only one logical job is created; duplicate events cause no double side effects.
5. Write a brief report noting which boundaries are real, which are stubbed, and what claims remain unproven.

### Self-check questions

**1.** Does `202 Accepted` prove the worker already created the file? **No**; it confirms job acceptance per contract. You must wait for the terminal state/effect.

**2.** Why is `403` + DB count equal to 0 immediately after the response weak evidence? Because an async task could write afterward. Verify zero enqueues or use a controlled pipeline.

**3.** Why is asserting only event type insufficient? Because the event could belong to a different request/actor/resource; match event ID, aggregate ID, and correlation ID.

**4.** Does `MockMvc.with(jwt())` verify real JWT signatures? **No.** It constructs mocked authentication; real signed HTTP Bearer tokens and the production decoder are required.

**5.** Does an existing outbox row prove the consumer processed it? **No.** Observe the broker/consumer/projection separately.

**6.** Is an `ACCESS_DENIED` audit an unauthorized side effect? **Not by default**; security audits are distinct from business-success events.

**7.** Does a client timeout guarantee the server rolled back? **No.** The server may have committed before the response was lost. State tracking/idempotency is needed to handle retries safely.

## 24. Pre-CI Checklist

- [ ] Assert status, body, and headers per contract, not merely `isOk()`.
- [ ] Include positive controls for each `401/403/404` group.
- [ ] Re-read state from the appropriate persistence store post-response/post-commit.
- [ ] Outbox/events match aggregate ID, actor, and correlation ID.
- [ ] Distinguish security audits from business events.
- [ ] Verify owner/tenant authorization beyond coarse-grained roles/scopes.
- [ ] Never describe mock JWT/OIDC tests as real decoder/login-flow verification.
- [ ] Real tokens pass through HTTP Bearer auth and production decoder/validators.
- [ ] `202` acceptance is separated from worker `COMPLETED` verification.
- [ ] All async waits have finite deadlines and conditions tied to exact IDs.
- [ ] Negative tests prove zero enqueues and zero state mutations.
- [ ] State/outbox transactions are atomic where required by architecture.
- [ ] Retries/idempotency/duplicate events are tested when part of the contract.
- [ ] Test data and event collectors are isolated per test.
- [ ] Never misuse `@Transactional` on tests to mask real commit behavior.
- [ ] Never place production secrets or tokens into fixtures or logs.
- [ ] Clean up workers/listeners/queues after tests, even on timeout failures.
- [ ] Reports clearly document real scopes and stubbed boundaries.

## 25. References

- [Spring Security — Testing with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — Testing OAuth2 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — Testing WebFlux](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Security — Reactive OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html)
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html)
- [Spring Framework — Transactional Test Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Security — OAuth2 Resource Server JWT (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Security — OAuth2 Resource Server JWT (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html)
- [Awaitility — Usage](https://github.com/awaitility/awaitility/wiki/Usage)
- [Project Reactor — StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)
- [Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox.html)

**Conclusion:** An HTTP response is only half the evidence in an integration test. To prove correctness and security, correlate status/body/headers with committed state, outbox records, consumed events, and the acting identity **across the exact same resource and correlation ID**. For `401/403`, prove zero unauthorized business side effects occurred; for `202`, separate acceptance from completion; for JWT/OIDC, state conclusions strictly within the scope of mock versus real authentication executed. Only when all layers are consistently correlated can test results be trusted to catch authorization bugs and data inconsistencies across the system.
