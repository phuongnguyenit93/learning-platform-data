# Verifying No Side Effects Occur When Access Is Denied

> **Chapter:** Testing Strategies  
> **Module:** `SPRING_SECURITY_TESTING` — verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson uses `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mock JWT/OAuth2/OIDC identities to verify that a denied request does not mutate business state.

## 1. Why Checking 403 Alone Is Not Enough

Suppose `binh` tries to delete order `42` owned by `an`. The API returns `403 Forbidden`. Looking at the status, one might assume the system protected the resource. Yet dangerous bugs can still hide behind it:

- The controller called the service, and the service deleted the order before a permission check noticed the user was not the owner.
- The repository updated the status, and only afterward did the controller return an error.
- The payment gateway received a refund command even though the final response was `403`.
- A domain event or message was published to a queue before permission was denied.
- An export file was generated or saved to object storage even though the client could not download it.
- An asynchronous task was scheduled and kept running after the request returned an error.

**A denied HTTP response does not by itself prove the system avoided side effects.** Tests must verify both the access decision and the state of the system after that decision.

A complete security contract for a denied request may include:

1. The client receives the right response per contract (`403` or `404`, sometimes `401`).
2. The response discloses no sensitive data.
3. No business write, delete, transfer, refund, export, or similar action occurs.
4. No command/event/message that mutates other systems is sent.
5. Relevant data state remains identical to what it was before the request.
6. Permitted security/audit logging recording the denial still operates per policy.

That last point is crucial: “no side effects” here means **no unauthorized business effects**. The application may still need to record a security audit event for a denied access attempt.

## 2. Classifying Side Effects to Verify

Not every dependency interaction is a data mutation. Distinguish reading to decide from writing that changes state:

| Category | Example | When Request Is Denied |
|---|---|---|
| Read for authorization | Look up owner, tenant, order status | May be allowed and necessary |
| Read sensitive business data | Load full report or document content | Read only after permission is granted, if policy requires |
| Database write | `save`, `delete`, update balance/status | Must not occur if the operation is denied |
| External system call | Payment/refund, shipping, email, storage | Do not send unauthorized business commands |
| Event/message emission | Domain event, Kafka/RabbitMQ, outbox | Do not emit events describing an unauthorized action |
| Async scheduling | Job, scheduler, task executor | Do not launch the denied work |
| Resource creation | Export file, report, upload, token | Do not create unauthorized resources |
| Security audit | Log access denied, principal, resource | Often still required by policy |
| Metrics/telemetry | Access denied counter, trace | May be recorded; not a business mutation |

For instance, ownership control may need to query `orderRepository.findById(id)` to learn who owns the order. When a non-owner accesses it, **this read query is not a bug**. What must be proved is that there is no `save`, `delete`, gateway call, or order-deletion event.

Therefore, do not mechanically apply `verifyNoInteractions(orderRepository)` to every denied case. That assertion is only valid when policy allows blocking the request before the repository is accessed, such as a missing authority in the filter chain.

## 3. Choosing the Control Boundary and Placing Matching Assertions

A Servlet request may pass through:

```mermaid
flowchart TD
    A["HTTP request"] --> B["SecurityFilterChain"]
    B -->|Blocked at URL rule| X["401 / 403"]
    B --> C["Controller"]
    C --> D["Service / Method Security"]
    D -->|Blocked by @PreAuthorize| Y["AccessDeniedException"]
    D --> E["Owner / tenant check"]
    E -->|Invalid| Z["Business denial"]
    E -->|Allowed| F["Repository write"]
    F --> G["Gateway / Event / Outbox"]
```

You need to know at which layer the request is denied:

| Denial Point | Components That May Have Run | Matching Assertion |
|---|---|---|
| URL authorization in filter chain | Security filters; controller/service did not run | `verifyNoInteractions(service)` |
| Method-security interceptor before method body | Proxy/interceptor and policy expression; method body did not run | No interactions from method body; policy reads may occur if expression calls a bean |
| Owner/tenant check inside service | Service and necessary read queries | No writes, gateway calls, events, or outbox records |
| Business status check | Service already read the object | Data unchanged, no commands emitted |
| CSRF filter | Security filters before controller | Controller/service not called |
| Decoder rejecting JWT | Bearer authentication filter/decoder | Authorization and business layers did not run |

In Reactive applications, the structure is similar, using `SecurityWebFilterChain` and `Mono`/`Flux` pipelines. Verifying side effects requires observing subscriptions as well: a publisher may not execute until subscribed.

## 4. Testing Requests Blocked at HTTP Authorization: Service Is Not Called

If the policy sits in `SecurityFilterChain`, an authenticated user lacking the authority must be blocked before the controller. This is the right fit for `verifyNoInteractions`.

Example controller and service:

```java
interface ReportService {
    String readReport();
}

@RestController
class ReportController {

    private final ReportService reports;

    ReportController(ReportService reports) {
        this.reports = reports;
    }

    @GetMapping("/api/reports")
    String read() {
        return reports.readReport();
    }
}

@Configuration
@EnableWebSecurity
class ReportSecurityConfig {

    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("REPORT_READ")
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Web slice keeping the real security chain and mocking the service behind the controller:

```java
@WebMvcTest(ReportController.class)
@Import(ReportSecurityConfig.class)
class ReportDeniedNoServiceCallTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    ReportService reports;

    @Test
    void authenticatedUserWithoutReportAuthorityIsDenied()
            throws Exception {

        mvc.perform(get("/api/reports")
                .with(user("binh").authorities(
                    new SimpleGrantedAuthority("ORDER_READ"))))
            .andExpect(status().isForbidden());

        verifyNoInteractions(reports);
    }

    @Test
    void anonymousUserIsChallenged() throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(reports);
    }

    @Test
    void authorizedUserReachesService() throws Exception {
        when(reports.readReport()).thenReturn("report-acme");

        mvc.perform(get("/api/reports")
                .with(user("an").authorities(
                    new SimpleGrantedAuthority("REPORT_READ"))))
            .andExpect(status().isOk())
            .andExpect(content().string("report-acme"));

        verify(reports).readReport();
    }
}
```

This example assumes the project uses a Spring Framework version supporting `@MockitoBean`; older versions can use the corresponding Spring Boot mock bean annotation. Imports are omitted.

This test proves:

- `binh` is mocked as authenticated yet missing `REPORT_READ`.
- The real filter chain rejects the request with `403`.
- The controller does not call `ReportService`.
- The control case for an authorized user reaches the service.

Do not disable filters with `@AutoConfigureMockMvc(addFilters = false)` or spin up a standalone controller without security filters and conclude the HTTP policy was tested.

## 5. Testing Method Security: Method Body Does Not Run When Blocked by @PreAuthorize

`@PreAuthorize` is enforced by a method-security interceptor on a Spring-managed bean. When the condition is not satisfied, the interceptor denies **before the method body is invoked**.

Example service:

```java
@Service
class ReportExportService {

    private final ExportRepository repository;
    private final ExportGateway gateway;

    ReportExportService(
            ExportRepository repository,
            ExportGateway gateway) {
        this.repository = repository;
        this.gateway = gateway;
    }

    @PreAuthorize("hasAuthority('REPORT_EXPORT')")
    public String export() {
        ExportFile file = repository.createExport();
        return gateway.upload(file);
    }
}
```

Test through the real bean while mocking the method's dependencies:

```java
@SpringBootTest
class ReportExportMethodSecurityTest {

    @Autowired
    ReportExportService exports;

    @MockitoBean
    ExportRepository repository;

    @MockitoBean
    ExportGateway gateway;

    @Test
    @WithMockUser(username = "binh", authorities = "REPORT_READ")
    void userWithoutExportAuthorityCannotCreateOrUploadFile() {
        assertThatThrownBy(() -> exports.export())
            .isInstanceOf(AccessDeniedException.class);

        verifyNoInteractions(repository, gateway);
    }

    @Test
    @WithMockUser(username = "an", authorities = "REPORT_EXPORT")
    void exporterCanCreateAndUploadFile() {
        ExportFile file = new ExportFile("export-1");
        when(repository.createExport()).thenReturn(file);
        when(gateway.upload(file)).thenReturn("https://files.example.test/export-1");

        assertThat(exports.export())
            .isEqualTo("https://files.example.test/export-1");

        verify(repository).createExport();
        verify(gateway).upload(file);
    }
}
```

This is a method-security integration test:

- `@EnableMethodSecurity` must be enabled in the application context.
- `ReportExportService` must be a real bean proxied by Spring.
- The test invokes the injected bean, never `new ReportExportService(...)`.
- Repository and gateway are mocked because they sit behind the method-security layer under test.

If `ReportExportService` itself were mocked, the interceptor would never get a chance to block the method body; the test would fail to prove `@PreAuthorize`.

### Note on Self-Invocation

If a method on a service calls another secured method on the same object via `this.securedMethod()`, proxy-based method security may not intercept the internal call. Tests must follow the real application call path, or the boundary must be restructured so secured calls pass through the Spring proxy.

## 6. Owner/Tenant Authorization: Read to Check, Never Write

Some policies require loading the object to determine its owner or tenant. In that case, the service may be called and the repository may run a read query; what must be guaranteed is no mutation.

Suppose order `42` belongs to `an` and is in `DRAFT` status. `binh` holds the general `ORDER_CANCEL` permission yet is not the order owner. The business rule allows only the owner or an admin to cancel orders.

An illustrative service:

```java
@Service
class OrderService {

    private final OrderRepository orders;
    private final PaymentGateway payments;
    private final ApplicationEventPublisher events;

    OrderService(
            OrderRepository orders,
            PaymentGateway payments,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.payments = payments;
        this.events = events;
    }

    @Transactional
    @PreAuthorize("hasAuthority('ORDER_CANCEL')")
    public void cancel(Long id, String actor) {
        Order order = orders.findById(id).orElseThrow();

        if (!order.getOwner().equals(actor)) {
            throw new AccessDeniedException("Not the order owner");
        }

        if (!order.isDraft()) {
            throw new IllegalStateException("Order is not cancellable");
        }

        order.cancel();
        orders.save(order);
        payments.cancelAuthorization(order.getPaymentReference());
        events.publishEvent(new OrderCancelled(order.getId()));
    }
}
```

This is a simplified example to illustrate the boundary; in a real application, do not accept `actor` directly from the request body or query parameter. Obtain the principal from the authenticated `Authentication`/security context, or pass an actor resolved by the security layer.

For the owner-mismatch test, `@PreAuthorize` lets `binh` enter the method because they have `ORDER_CANCEL`. The service reads the order to verify the owner and then denies access. Therefore, the right assertion **allows the read query while forbidding mutations**:

```java
@Test
@WithMockUser(username = "binh", authorities = "ORDER_CANCEL")
void anotherOwnerCannotCancelOrder() {
    Order order = draftOrder(42L, "an");
    when(orders.findById(42L)).thenReturn(Optional.of(order));

    assertThatThrownBy(() -> service.cancel(42L, "binh"))
        .isInstanceOf(AccessDeniedException.class);

    verify(orders).findById(42L);
    verify(orders, never()).save(any());
    verify(payments, never()).cancelAuthorization(anyString());
    verify(events, never()).publishEvent(any(OrderCancelled.class));
}
```

This example requires fixtures and mocks properly injected into the test bean; to test real transactions, persistence, or method security, invoke the Spring-managed service inside the application context rather than instantiating it directly via constructor.

**Do not** use `verifyNoInteractions(orders)` for this case: the service needs to read the order to know its owner. Using `never()` on write, gateway, and event-publishing methods accurately expresses the requirement.

## 7. Checking Database State Before and After the Request

Mockito verification proves a collaborator was not invoked under the test's wiring. For critical operations, supplement with an integration test inspecting real data in a test DB.

Workflow:

1. Seed the record in its initial state, e.g., order `42` owned by `an`, status `DRAFT`.
2. Send a request as `binh`, holding the general authority but not the owner.
3. Verify the response is denied per contract.
4. Re-read the record via an independent query or refreshed persistence context.
5. Compare key fields: owner, status, amount, version, updatedAt, and associations.
6. Verify no auxiliary records exist such as refund, cancellation, outbox, or export job rows.

Servlet example with MockMvc:

```java
@Test
@WithMockUser(username = "binh", authorities = "ORDER_CANCEL")
void deniedCancellationLeavesOrderUnchanged() throws Exception {
    Order before = orderRepository.saveAndFlush(
        draftOrder(42L, "an"));

    mvc.perform(post("/api/orders/42/cancel")
            .with(csrf()))
        .andExpect(status().isForbidden());

    entityManager.clear();

    Order after = orderRepository.findById(before.getId())
        .orElseThrow();

    assertThat(after.getOwner()).isEqualTo("an");
    assertThat(after.getStatus()).isEqualTo(OrderStatus.DRAFT);
    assertThat(after.getVersion()).isEqualTo(before.getVersion());

    assertThat(outboxRepository
        .findByAggregateId(before.getId()))
        .isEmpty();
}
```

This example assumes the endpoint has CSRF protection and the request carries a valid token to focus on ownership; fixtures/repositories/outbox are configured in the integration test. If the outbox contains records from earlier actions, filter by ID or start from a clean state.

### Watch Out for Test Transactions

Many Spring tests run inside a transaction that rolls back after completion. That isolates data, yet can hide bugs if assertions read only an already-cached persistence context holding stale entities.

- Use `flush()` and `clear()` where appropriate to force writes and re-reads.
- If you need to prove post-commit state or post-commit events, use an appropriate transaction boundary instead of relying solely on the test's rollback transaction.
- Check outbox/event records after the service transaction completes.
- For async workers, verify no task was created or no worker processed a forbidden message.

Never execute `REQUIRES_NEW` or call external systems in a test expecting the outer transaction's rollback to undo them. A DB transaction cannot roll back an email, HTTP call, file upload, or message already sent to a broker.

## 8. External Gateways, Events, and Messages: Prevent Commands Before Denial

Side effects outside the DB are usually harder to undo. For example, a refund:

- Permission and tenant checks must complete before calling the payment gateway.
- Send the refund only when the payment belongs to the allowed tenant, matches the subject/permission, and is in `SETTLED` status.
- If denied, the gateway must never receive a refund command.

A unit/integration test can mock the gateway to verify interactions:

```java
@Test
@WithMockUser(username = "binh", authorities = "PAYMENT_REFUND")
void wrongTenantDoesNotCallRefundGateway() {
    Payment payment = settledPayment(100L, "acme");
    when(paymentRepository.findById(100L))
        .thenReturn(Optional.of(payment));

    assertThatThrownBy(() -> refundService.refund(100L, "beta"))
        .isInstanceOf(AccessDeniedException.class);

    verify(paymentRepository).findById(100L);
    verify(paymentRepository, never()).save(any());
    verify(refundGateway, never()).refund(any());
    verify(outboxRepository, never()).save(any());
}
```

This example assumes policy rejects tenant `beta` when the payment belongs to `acme`. In production, tenant should come from the authenticated principal or security context; the tenant parameter here merely illustrates test data and must never be trusted directly from a client.

### Synchronous Events and Post-Commit Events

If a service calls `ApplicationEventPublisher.publishEvent` before verifying permissions, synchronous listeners may execute immediately and cause side effects. For events handled after commit (`@TransactionalEventListener(phase = AFTER_COMMIT)`), tests must verify the denied transaction did not commit and the listener did not run.

If the application uses a transactional outbox, assertions should check that no outbox row is created for denied operations. An outbox ensures events are published only after commit; it does not fix an authorization bug if the application writes the outbox row before checking permissions.

### Message Brokers and Async Tasks

When using Kafka/RabbitMQ/task executors:

- Mock the producer or task scheduler to verify no command is dispatched in policy tests.
- Run integration tests with a broker/container when you need to prove no message genuinely appears.
- For task executors, verify no task is submitted and no job record is created.
- Do not check only that the controller returned an error while a worker could still pick up a previously sent message.

For sensitive operations, place permission checks and command recording inside the same transaction or consistent boundary before dispatching commands externally.

## 9. Checking CSRF and Rejection Ordering

A POST request can be blocked at the CSRF filter before reaching authorization or the controller. If you want to test “an unauthorized user causes no side effects”, supply a valid CSRF token so CSRF errors are not confused with authorization errors.

| Test Case | Principal | Authority | CSRF | Target | Assertions |
|---|---|---|---|---|---|
| C01 | Anonymous | — | Valid or omitted per flow | Authentication | `401`/redirect; service not called |
| C02 | Authenticated user | Missing `ORDER_CANCEL` | Valid | Authorization | `403`; business service does not run if rule is in filter |
| C03 | Authenticated user | Has `ORDER_CANCEL`, wrong owner | Valid | Object authorization | `403`; read may occur, no writes/gateway |
| C04 | Authenticated user | Sufficient permission, right owner | Missing | CSRF | `403`; controller/service not called |
| C05 | Authenticated user | Sufficient permission, right owner | Valid | Allowed | Succeeds and side effect occurs once |

Servlet helpers:

```java
mvc.perform(post("/api/orders/42/cancel")
        .with(user("binh").authorities(
            new SimpleGrantedAuthority("ORDER_CANCEL")))
        .with(csrf()))
    .andExpect(status().isForbidden());

mvc.perform(post("/api/orders/42/cancel")
        .with(user("an").authorities(
            new SimpleGrantedAuthority("ORDER_CANCEL")))
        .with(csrf()))
    .andExpect(status().isNoContent());
```

Reactive helpers:

```java
client.mutateWith(mockUser("binh")
        .authorities(new SimpleGrantedAuthority("ORDER_CANCEL")))
    .mutateWith(csrf())
    .post().uri("/api/orders/42/cancel")
    .exchange()
    .expectStatus().isForbidden();
```

Examples must match the real endpoint, CSRF configuration, and policy. If C02 is blocked at the request matcher, the service is not called. If C03 is blocked by an ownership check in the service, the service is called to read the owner yet must not mutate state. Those two assertions must differ.

## 10. Reactive: Verifying Publishers Do Not Trigger Side Effects

In WebFlux, side effects may be expressed as calls inside a `Mono`/`Flux` pipeline. A publisher executes only when subscribed; tests must trigger `exchange()` or subscribe to the publisher to observe behavior.

Example controller calling a Reactive service:

```java
interface ReactiveOrderService {
    Mono<Void> cancel(Long id);
}

@RestController
class ReactiveOrderController {

    private final ReactiveOrderService orders;

    ReactiveOrderController(ReactiveOrderService orders) {
        this.orders = orders;
    }

    @PostMapping("/api/orders/{id}/cancel")
    Mono<Void> cancel(@PathVariable Long id) {
        return orders.cancel(id);
    }
}
```

Security chain protecting the route:

```java
@Bean
SecurityWebFilterChain orderChain(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("ORDER_CANCEL")
            .anyExchange().denyAll()
        )
        .build();
}
```

Test with `WebTestClient`, keeping the security filter chain and mocking the service:

```java
@WebFluxTest(ReactiveOrderController.class)
@Import(OrderReactiveSecurityConfig.class)
class ReactiveDeniedRequestTest {

    @Autowired
    ApplicationContext context;

    @MockitoBean
    ReactiveOrderService orders;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void userWithoutCancelAuthorityDoesNotSubscribeToBusinessService() {
        client.mutateWith(mockUser("binh")
                .authorities(new SimpleGrantedAuthority("ORDER_READ")))
            .mutateWith(csrf())
            .post().uri("/api/orders/42/cancel")
            .exchange()
            .expectStatus().isForbidden();

        verifyNoInteractions(orders);
    }
}
```

Here, the request carries the CSRF helper to test the authority matcher; the mocked service is never invoked, so the business publisher is never created or subscribed. If owner/tenant policy lives inside the Reactive service, write a separate test with the real service and verify repository write / gateway publishers are never subscribed when policy denies.

### Avoiding Side Effects Before Returning a Mono

A common mistake is invoking a blocking API or emitting an event eagerly while constructing the publisher:

```java
public Mono<Void> cancel(Long id) {
    gateway.cancel(id); // Invoked eagerly, outside the pipeline.
    return repository.deleteById(id);
}
```

Even if the downstream publisher is canceled or authorization fails at another layer, the gateway call may have already happened. In Reactive APIs, side-effecting operations should sit inside a subscription-controlled publisher ordered after authorization; however, wrapping in `Mono.defer` alone does not replace permission checks. Ensure authorization runs before the business publisher is subscribed.

Illustrative ordering example:

```java
public Mono<Void> cancel(Long id, Authentication auth) {
    return repository.findById(id)
        .switchIfEmpty(Mono.error(new NotFoundException()))
        .flatMap(order -> {
            if (!policy.canCancel(auth, order)) {
                return Mono.error(new AccessDeniedException("Denied"));
            }
            return repository.save(order.cancelled())
                .then(gateway.cancel(order.paymentReference()))
                .then(events.publish(new OrderCancelled(order.id())));
        });
}
```

This is Java-like pseudocode to illustrate the flow; return types of gateway/events must fit the real API. Tests must prove that when the policy returns false, the save/gateway/event branch is never subscribed. You can use Mockito verification or a Reactor test publisher to observe subscriptions.

## 11. @PostAuthorize Is Not a Safety Guard for Mutations

`@PostAuthorize` evaluates its condition **after the method has executed and returned a result**. It can be useful for certain read-result checks, yet it is unsuitable as the sole guard in front of a mutation.

Dangerous example:

```java
@PostAuthorize("returnObject.owner == authentication.name")
public Order cancelAndReturn(Long id) {
    Order order = repository.findById(id).orElseThrow();
    order.cancel();
    repository.save(order);
    return order;
}
```

If the post-check fails, the caller may receive access denied yet the method already updated the entity or performed external calls. Whether the transaction rolls back depends on transaction boundaries, exception type, propagation, and side effects; external gateways and messages do not automatically roll back with the DB.

For state-changing operations:

- Use `@PreAuthorize` for conditions decidable before the method body.
- Verify owner/tenant/status before writing or calling external systems.
- Keep mutations within an appropriate transaction.
- Emit events after commit or use a transactional outbox if required by architecture.
- Explicitly test that denied requests neither write data nor dispatch commands.

`@PostAuthorize` does not “undo” side effects that have already happened. Do not assert only the method's exception; assert repository/gateway/event state.

## 12. Transactions, Rollback, and Limits of Atomicity

A database transaction can roll back changes within the same transaction when an appropriate exception is thrown. However, never use rollback as an excuse for wrong permission-check ordering.

Several scenarios:

- Method writes DB then throws `AccessDeniedException` inside a transaction: DB may roll back if the exception marks the transaction rollback-only and the boundary encloses the operation.
- Method calls a payment gateway before throwing: the external transaction may already have occurred and cannot be rolled back by a DB transaction.
- Method publishes a synchronous event: listeners may already have run before rollback.
- Method sends a message to a broker: the message may already have been consumed despite DB rollback.
- Method triggers `@Async`: the async task may start before the parent transaction finishes.

Safe design **verifies permissions before mutating**, rather than relying on rollback to erase traces of a denied action. In distributed systems, use outbox/command patterns and deliberate transaction boundaries; tests verify commands are created only after an allow decision.

## 13. Designing Assertions That Are Not Overly Broad

Pick assertions matched to the boundary:

| Assertion | When Appropriate | When Prone to False Assumptions |
|---|---|---|
| `verifyNoInteractions(service)` | Filter chain blocks before controller | Service must be called to read owner/tenant |
| `verify(repo, never()).save(any())` | Reads may happen, writes must not | Repository uses bulk update via another unchecked method |
| `verify(gateway, never()).refund(any())` | Refund denied before external call | Gateway is wrapped by another unobserved adapter |
| Read DB before/after | Need proof data did not change | Reading only cached entities from persistence context |
| Check empty outbox | Events/commands stored via outbox | Fixture has old outbox rows not filtered out |
| Check no task submitted | Async work not scheduled | Task created via another unobserved scheduler |
| Check audit event | Policy requires logging denials | Confusing valid security audit with unauthorized business event |

Do not write `verifyNoMoreInteractions` on every dependency if it serves no purpose; overly broad assertions make tests brittle when implementations add a harmless read query or metric. Focus on **forbidden interactions** and business state that must remain untouched.

An `ACCESS_DENIED` audit log may legitimately be written. Therefore, asserting “zero interactions with every collaborator” can violate policy. Separate business gateways/outboxes from the audit sink and assert each group appropriately.

## 14. Exercise: Denying a Refund Without Side Effects

A payment app exposes `POST /api/payments/{id}/refund`. Policy:

- User must have `PAYMENT_REFUND`.
- Payment and principal must belong to the same tenant.
- Payment must be in `SETTLED` status.
- Web sessions require a CSRF token.
- When allowed, the system updates the payment, creates a refund record, dispatches a gateway command, and emits an event/outbox entry.
- When denied, no refund is created, the payment is unchanged, and no gateway command is sent; security audit denial logging is still permitted.

Design at least the following cases:

1. Anonymous request blocked before controller.
2. Authenticated user missing `PAYMENT_REFUND`, with valid CSRF.
3. User with sufficient authority, yet different tenant.
4. User in right tenant, yet payment is not in `SETTLED` status.
5. User with sufficient permission, same tenant, right status, and valid CSRF.
6. User with sufficient permission, yet missing CSRF.

For each case, specify:

- Is the request denied at the filter chain, method-security interceptor, or business policy?
- Is reading the payment allowed to check owner/tenant/status?
- Which repository methods must not be called (`save`, `delete`, creating a refund record)?
- Which gateway, event publisher, outbox, or task scheduler must not be triggered?
- Which DB state must remain unchanged?
- Which audit event is still allowed to appear?

**Completion criteria:** You can prove a `403` response is more than an HTTP number. For every boundary, you know what is permitted to run, what must stop, what data may be read to make the decision, and that no unauthorized mutation, gateway command, or event takes place. That is the evidence required to protect system integrity when Spring Security denies access.
