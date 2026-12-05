# Avoiding Status-Only Assertions That Miss the Actual Business Branch

## 1. Why the Right Status Alone Is Not Enough

An HTTP test can receive the expected status code and still fail to prove the endpoint ran the intended business logic. For instance, an invoice-approval request returns `200 OK`, yet the controller never called the approval service; or a rejected request returns `403 Forbidden` due to a missing CSRF token while the test's goal was to confirm a user lacking a role is blocked. The status reports the protocol outcome; it does not on its own describe which code branch executed.

In the **SPRING_SECURITY_TESTING** module, learners verify real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson in the **Result Assertions** chapter focuses on combining HTTP assertions with evidence of server-side behavior: which service was called, which branch was taken, which arguments were passed, and which repository/event was or was not affected.

A solid test asserts what fits its goal:

- Permitted request: right status and response, and the right service method is called with the right data.
- Request blocked at the filter chain: right status and `Authentication`, and controller/service are not invoked.
- Request blocked at method security: identity is authenticated, the protected method proxy was invoked, yet operations behind authorization did not run.
- Invalid request: right validation response, and business logic did not execute.
- Business branch returning a conflict or denial: service is invoked, the error is mapped properly, and inappropriate write branches do not run.

You do not need to verify every internal call. Pick a few interactions meaningful to the endpoint's contract, and avoid turning tests into mirrors of implementation details.

## 2. Distinguishing Three Result Layers

In a request protected by Spring Security, outcomes can originate at different layers:

```mermaid
flowchart TD
    A[HTTP request] --> B[Spring Security filter chain]
    B -->|Anonymous / missing credentials| C[AuthenticationEntryPoint]
    B -->|Insufficient URL authority| D[AccessDeniedHandler]
    B -->|Permitted| E[Controller]
    E -->|Validation fails| F[HTTP 400]
    E -->|Calls business logic| G[Service]
    G -->|Success| H[Repository / Event]
    G -->|Conflict or rule fails| I[Exception handler / HTTP error]
    H --> J[HTTP response]
    I --> J
    F --> J
    C --> K[HTTP response]
    D --> K
```

| Layer | Example | Evidence to Verify |
| --- | --- | --- |
| Security filter chain | Anonymous, missing role, invalid CSRF | Status, authentication state, challenge/redirect; service is not called if the filter blocks before the controller |
| Controller and validation | Missing field, bad format, invalid request | Validation status/body; service is not called |
| Business service | Already approved invoice, limit exceeded, resource conflict | Business-error status/body; service called the expected number of times with expected arguments |
| Repository/event | Persisting state, publishing event, creating audit record | Data state or interactions with repository/event publisher |

The key point is never to infer the executed branch solely from status. Two different branches can both return 403 or 409; two branches can both return 200 where one means "processed" and the other means "already existed". Add assertions on body, headers, invocations, or data state to tell them apart.

## 3. MockMvc: Checking That an Allowed Branch Calls the Service

### 3.1. Invoice Approval Endpoint Example

Suppose an endpoint allows only users with the `APPROVER` role to approve invoices:

```java
@RestController
@RequestMapping("/api/invoices")
class InvoiceController {

    private final InvoiceService invoiceService;

    InvoiceController(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @PostMapping("/{id}/approve")
    ApprovalResult approve(
            @PathVariable String id,
            Authentication authentication) {
        return invoiceService.approve(id, authentication.getName());
    }
}
```

Service contract:

```java
public interface InvoiceService {
    ApprovalResult approve(String invoiceId, String approver);
}

public record ApprovalResult(
        String invoiceId,
        String status,
        String approvedBy) {
}
```

Security policy:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/invoices/**").hasRole("APPROVER")
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
}
```

In integration tests, you can replace `InvoiceService` with a mock to observe controller orchestration:

```java
@SpringBootTest
@AutoConfigureMockMvc
class InvoiceApprovalHttpTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    InvoiceService invoiceService;
}
```

`@MockitoBean` is available in Spring Framework 6.2+/Spring Boot 3.4+. On older versions, use the mock-bean mechanism supported by that version, such as `@MockBean`.

### 3.2. Asserting Both the HTTP Response and Service Invocation

```java
@Test
void approverCanApproveInvoiceAndControllerCallsService() throws Exception {
    given(invoiceService.approve("INV-42", "mai"))
            .willReturn(new ApprovalResult("INV-42", "APPROVED", "mai"));

    mockMvc.perform(post("/api/invoices/INV-42/approve")
                .with(user("mai").roles("APPROVER"))
                .with(csrf()))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$.invoiceId").value("INV-42"))
           .andExpect(jsonPath("$.status").value("APPROVED"))
           .andExpect(jsonPath("$.approvedBy").value("mai"));

    then(invoiceService).should(times(1))
            .approve("INV-42", "mai");
}
```

This test verifies two parts:

1. HTTP contract: the request succeeds and the response has status `APPROVED`.
2. Controller behavior: the service is called exactly once with the invoice ID and the username taken from `Authentication`.

If you only check `status().isOk()`, the test can stay green even if the controller returns a hardcoded response without calling the service. The invocation assertion catches that bug.

Use `with(csrf())` in the `POST` test so the request passes the CSRF filter. That way, the test is verifying the `APPROVER` role and business branch rather than accidentally testing a missing CSRF token.

### 3.3. Using `ArgumentCaptor` When Arguments Are Built in the Controller

When arguments depend on the request or `Authentication`, `ArgumentCaptor` helps inspect the actual values:

```java
@Test
void controllerPassesAuthenticatedUsernameToService() throws Exception {
    given(invoiceService.approve(anyString(), anyString()))
            .willReturn(new ApprovalResult("INV-42", "APPROVED", "mai"));

    mockMvc.perform(post("/api/invoices/INV-42/approve")
                .with(user("mai").roles("APPROVER"))
                .with(csrf()))
           .andExpect(status().isOk());

    ArgumentCaptor<String> invoiceIdCaptor =
            ArgumentCaptor.forClass(String.class);
    ArgumentCaptor<String> approverCaptor =
            ArgumentCaptor.forClass(String.class);

    then(invoiceService).should()
            .approve(invoiceIdCaptor.capture(), approverCaptor.capture());

    assertThat(invoiceIdCaptor.getValue()).isEqualTo("INV-42");
    assertThat(approverCaptor.getValue()).isEqualTo("mai");
}
```

Use a captor when checking arguments that are computed, normalized, or extracted from the principal. For fixed values, `verify(service).method(expected)` is usually shorter and easier to read.

## 4. Requests Blocked at the Filter Chain: Confirming the Service Does Not Run

Suppose user `mai` only has role `USER`, whereas the endpoint requires `APPROVER`:

```java
@Test
void userWithoutApproverRoleIsRejectedBeforeServiceInvocation() throws Exception {
    mockMvc.perform(post("/api/invoices/INV-42/approve")
                .with(user("mai").roles("USER"))
                .with(csrf()))
           .andExpect(status().isForbidden())
           .andExpect(authenticated()
                   .withUsername("mai")
                   .withRoles("USER"));

    then(invoiceService).shouldHaveNoInteractions();
}
```

`shouldHaveNoInteractions()` proves the controller did not call the service during this request. Combining it with `authenticated()` confirms this is an authenticated user lacking the role.

If you omit `with(csrf())`, the `POST` request may be blocked by `CsrfFilter` before authorization evaluates roles. The test might still return 403 and leave the service uncalled, yet it would no longer prove that `hasRole("APPROVER")` rejected the request. Supply a CSRF token when testing role rules; write a separate test for CSRF when that is the goal.

### 4.1. When to Use `verifyNoInteractions` vs. `never`?

| Mockito Assertion | Meaning | When to Use |
| --- | --- | --- |
| `verifyNoInteractions(mock)` | No method on the mock was called | Filter chain or validation must block before reaching the dependency |
| `verify(mock, never()).save(any())` | A specific method was not called | Branch may read but must not write |
| `verify(mock, times(1)).approve(...)` | Method was called exactly once | Verify a command executed once |
| `verify(mock, atLeastOnce()).publishEvent(...)` | Event published at least once | Only when the exact invocation count is not a fixed contract |
| `InOrder` | Verifies interaction ordering | Ordering across collaborators is a business requirement |

Avoid overusing `verifyNoMoreInteractions()`. It couples tests to every internal call, including implementation refactorings that do not affect the contract. Use it only when the absence of further interactions is a genuine requirement.

## 5. Validation Failure: Confirming the Business Branch Did Not Run

A malformed request might return 400 without proving the service was not called. If validation sits at the controller, assert that the dependency received no request.

DTO:

```java
public record CreateInvoiceRequest(
        @NotBlank String customerId,
        @Positive BigDecimal amount) {
}
```

Controller:

```java
@PostMapping
ResponseEntity<?> create(@Valid @RequestBody CreateInvoiceRequest request) {
    return ResponseEntity.status(HttpStatus.CREATED)
            .body(invoiceService.create(request));
}
```

Test:

```java
@Test
void invalidInvoiceRequestDoesNotCallService() throws Exception {
    mockMvc.perform(post("/api/invoices")
                .with(user("mai").roles("USER"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"customerId":"", "amount":-10}
                    """))
           .andExpect(status().isBadRequest());

    then(invoiceService).shouldHaveNoInteractions();
}
```

This test only holds if Bean Validation is active and the request body is rejected before the controller calls the service. If the application performs manual validation inside the service, expectations differ: the service may be called and then return a validation error. Place assertions according to where validation actually lives.

## 6. Business Branch: Same Endpoint, Different Outcome

Some branches only emerge after the service runs. For example, an invoice can be approved successfully or already be in a state that disallows approval. Both cases pass authorization and reach the controller.

```java
@Test
void alreadyApprovedInvoiceMapsBusinessConflictAndServiceWasCalled() throws Exception {
    given(invoiceService.approve("INV-42", "mai"))
            .willThrow(new InvoiceAlreadyApprovedException("INV-42"));

    mockMvc.perform(post("/api/invoices/INV-42/approve")
                .with(user("mai").roles("APPROVER"))
                .with(csrf()))
           .andExpect(status().isConflict())
           .andExpect(jsonPath("$.code").value("INVOICE_ALREADY_APPROVED"));

    then(invoiceService).should(times(1))
            .approve("INV-42", "mai");
}
```

Unlike filter-chain denial, here the service **must be called** to detect the business state. If the test only asserts 409, it cannot distinguish whether the service detected the conflict or another filter/controller returned 409 on its own.

The HTTP example above assumes the application has an exception handler mapping `InvoiceAlreadyApprovedException` to 409 and JSON code `INVOICE_ALREADY_APPROVED`.

To test the real service's logic, write a separate service test with a mocked repository. Suppose the invoice is already `APPROVED`: the service must throw the business exception and must not save the state again:

```java
@Test
void alreadyApprovedInvoiceIsNotPersistedAgain() {
    Invoice invoice = Invoice.approved("INV-42");
    given(invoiceRepository.findById("INV-42"))
            .willReturn(Optional.of(invoice));

    assertThatThrownBy(() -> invoiceService.approve("INV-42", "mai"))
            .isInstanceOf(InvoiceAlreadyApprovedException.class);

    then(invoiceRepository).should().findById("INV-42");
    then(invoiceRepository).should(never())
            .save(any(Invoice.class));
}
```

The HTTP test above verifies that the exception is mapped to 409 and the service is called; this service test verifies that the real implementation does not write data on conflict. The two tests provide two distinct kinds of evidence.

## 7. Choosing the Right Mock Boundary: Controller Test or Service Test?

No single test proves every layer. Each test type has an appropriate boundary:

| Test Type | Dependencies | What It Proves |
| --- | --- | --- |
| Controller/HTTP orchestration | Mocked service | Controller invokes the right use case and produces the right response |
| Service/business logic | Real service, mocked repository/gateway | Business branches, rules, and persistence calls are right |
| Security integration | Real filter chain, mocked identity or test credentials | Security policy and HTTP outcome are right |
| Persistence integration | Real repository/backend | Data is actually written/read per transactions and mappings |
| End-to-end | Near-production system | Components collaborate over real protocols |

Example service test with the real service and mocked repository:

```java
@ExtendWith(MockitoExtension.class)
class InvoiceServiceTest {

    @Mock
    InvoiceRepository invoiceRepository;

    @Mock
    ApplicationEventPublisher eventPublisher;

    @InjectMocks
    InvoiceServiceImpl invoiceService;

    @Test
    void approvalChangesStatusAndPersistsInvoice() {
        Invoice invoice = Invoice.pending("INV-42");
        given(invoiceRepository.findById("INV-42"))
                .willReturn(Optional.of(invoice));

        ApprovalResult result = invoiceService.approve("INV-42", "mai");

        assertThat(result.status()).isEqualTo("APPROVED");
        assertThat(invoice.getStatus()).isEqualTo(InvoiceStatus.APPROVED);
        then(invoiceRepository).should().save(invoice);
    }
}
```

## 8. Verifying Event and Audit Side Effects

A business branch may update the database and publish a domain event. Checking only a 200 response does not prove the event was published.

Suppose the service publishes an event after approval:

```java
public record InvoiceApprovedEvent(
        String invoiceId,
        String approvedBy) {
}
```

If the event is published inside the service, verify it in a service test with a mocked `ApplicationEventPublisher`:

```java
@ExtendWith(MockitoExtension.class)
class InvoiceApprovalEventTest {

    @Mock
    InvoiceRepository invoiceRepository;

    @Mock
    ApplicationEventPublisher eventPublisher;

    @InjectMocks
    InvoiceServiceImpl invoiceService;

    @Test
    void successfulApprovalPublishesInvoiceApprovedEvent() {
        Invoice invoice = Invoice.pending("INV-42");
        given(invoiceRepository.findById("INV-42"))
                .willReturn(Optional.of(invoice));

        invoiceService.approve("INV-42", "mai");

        ArgumentCaptor<InvoiceApprovedEvent> eventCaptor =
                ArgumentCaptor.forClass(InvoiceApprovedEvent.class);

        then(eventPublisher).should()
                .publishEvent(eventCaptor.capture());

        assertThat(eventCaptor.getValue().invoiceId()).isEqualTo("INV-42");
        assertThat(eventCaptor.getValue().approvedBy()).isEqualTo("mai");
    }
}
```

This test confirms the event is published with the expected data when the success branch runs. You should have a matching test for the rejected branch to ensure `InvoiceApprovedEvent` is not emitted when the invoice cannot be approved.

In the rejected-branch service test, assert the publisher receives no success event:

```java
assertThatThrownBy(() -> invoiceService.approve("INV-42", "mai"))
        .isInstanceOf(InvoiceAlreadyApprovedException.class);
then(eventPublisher).shouldHaveNoInteractions();
```

If the system uses a transactional event listener or outbox, distinguish "publisher was called" from "event was committed/delivered to the broker". Mockito only confirms interaction at the mock boundary. Proving delivery through a broker requires an integration test for the outbox/messaging infrastructure.

## 9. Method Security: Distinguishing Calling the Method from Blocking Downstream Operations

When using `@PreAuthorize`, the method security proxy intercepts the call before the method body runs. The controller may have invoked the service proxy, yet the repository inside the method body is never called.

```java
@Service
class SensitiveReportService {

    private final ReportRepository reportRepository;

    SensitiveReportService(ReportRepository reportRepository) {
        this.reportRepository = reportRepository;
    }

    @PreAuthorize("hasRole('ADMIN')")
    public Report loadSensitiveReport(String id) {
        return reportRepository.findById(id).orElseThrow();
    }
}
```

Method security must be enabled, for example with `@EnableMethodSecurity`. In the test filter chain, require only `authenticated()` on the report URL so the call reaches the service proxy:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}

// In SecurityFilterChain:
.requestMatchers("/api/reports/**").authenticated()
```

To isolate method security, the URL rule must allow authenticated requests to reach the controller; if the URL matcher also requires `ADMIN`, the filter chain blocks the request before the method proxy. In the test context, replace `ReportRepository` with a mock bean:

```java
@SpringBootTest
@AutoConfigureMockMvc
class SensitiveReportMethodSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    ReportRepository reportRepository;

    @Test
    @WithMockUser(username = "mai", roles = "USER")
    void methodSecurityBlocksRepositoryAccess() throws Exception {
        mockMvc.perform(get("/api/reports/secret-42"))
               .andExpect(status().isForbidden())
               .andExpect(authenticated().withUsername("mai"));

        then(reportRepository).shouldHaveNoInteractions();
    }
}
```

Here you should not assert that the service proxy "was never called": the controller did invoke the protected method, and the proxy is where the authorization check occurred. The right evidence is that the repository was untouched because the method body never executed.

If URL authorization also requires `ADMIN` before the controller runs, the request is blocked at the filter chain and the service proxy is not called. Configure your test so it isolates the exact layer you intend to verify.

## 10. Verifying Business Branches via Data State

When you need to prove data persistence results, mock-interaction assertions may not suffice. An integration test can read back the state after the request:

```java
@Test
@WithMockUser(username = "mai", roles = "APPROVER")
void approvalRequestPersistsApprovedState() throws Exception {
    invoiceRepository.saveAndFlush(Invoice.pending("INV-42"));

    mockMvc.perform(post("/api/invoices/INV-42/approve")
                .with(csrf()))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$.status").value("APPROVED"));

    Invoice persisted = invoiceRepository.findById("INV-42").orElseThrow();
    assertThat(persisted.getStatus()).isEqualTo(InvoiceStatus.APPROVED);
}
```

This test assumes the real controller/service/repository are loaded in the Spring context and the request runs within an appropriate transaction. If the test method has `@Transactional`, a MockMvc request typically runs against the same application context while the server request's transaction may be separate; understand transaction boundaries before reading data back. Do not assume test transaction rollback encompasses the HTTP request's transaction.

If you only need to verify that the service is called, a controller test with a mock service is simpler and faster. If you need to verify SQL, transactions, or mappings, use a repository integration test against a suitable database.

## 11. Reactive: `WebTestClient` and Publisher Side Effects

In WebFlux, controllers/services usually return `Mono` or `Flux`. Publishers can be lazy; side effects only execute upon subscription. `WebTestClient.exchange()` and consuming the response body trigger the reactive pipeline, so complete exchange/body assertions before verifying interactions.

Controller example:

```java
@RestController
@RequestMapping("/api/invoices")
class ReactiveInvoiceController {

    private final ReactiveInvoiceService invoiceService;

    ReactiveInvoiceController(ReactiveInvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @PostMapping("/{id}/approve")
    Mono<ApprovalResult> approve(
            @PathVariable String id,
            Authentication authentication) {
        return invoiceService.approve(id, authentication.getName());
    }
}
```

Authorized user test:

```java
@Test
void reactiveApproverCallsServiceAndGetsApproval() {
    given(invoiceService.approve("INV-42", "mai"))
            .willReturn(Mono.just(
                    new ApprovalResult("INV-42", "APPROVED", "mai")));

    webTestClient.mutateWith(mockUser("mai").roles("APPROVER"))
            .mutateWith(csrf())
            .post()
            .uri("/api/invoices/INV-42/approve")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.status").isEqualTo("APPROVED");

    then(invoiceService).should(times(1))
            .approve("INV-42", "mai");
}
```

Unauthorized user test:

```java
@Test
void reactiveUserWithoutRoleDoesNotReachService() {
    webTestClient.mutateWith(mockUser("mai").roles("USER"))
            .mutateWith(csrf())
            .post()
            .uri("/api/invoices/INV-42/approve")
            .exchange()
            .expectStatus().isForbidden();

    then(invoiceService).shouldHaveNoInteractions();
}
```

These examples assume `WebTestClient` is configured with the Reactive Security filter chain, the mocked service is the bean used by the controller, and CSRF is enabled. If CSRF is disabled for the API, adjust the tests to match the actual configuration.

For real Reactive services, you can use `StepVerifier` to verify publisher outputs and a mock repository to verify side effects. Never call `block()` in production code just for test convenience; tests can use `StepVerifier` or `WebTestClient` to stay reactive.

HTTP tests use a mock service to verify controller wiring; service tests use the real implementation to verify business logic. If you mock the service in an HTTP test and then conclude data was persisted, that conclusion goes beyond what the test proved.

When persistence is the focus, use a real repository or inspect database state in an integration test. If tests run inside an auto-rolling-back transaction, read data within the same transaction or configure the test clearly so you do not confuse rollback with a failure to persist.

## 12. Checking Interaction Order When Ordering Is a Business Requirement

Some use cases require a strict sequence: check state first, persist data next, and only then publish an event. Mockito's `InOrder` can assert ordering:

```java
@Test
void approvalChecksAndPersistsBeforePublishingEvent() {
    Invoice invoice = Invoice.pending("INV-42");
    given(invoiceRepository.findById("INV-42"))
            .willReturn(Optional.of(invoice));

    invoiceService.approve("INV-42", "mai");

    InOrder order = inOrder(invoiceRepository, eventPublisher);
    order.verify(invoiceRepository).findById("INV-42");
    order.verify(invoiceRepository).save(invoice);
    order.verify(eventPublisher).publishEvent(any(InvoiceApprovedEvent.class));
}
```

Only assert ordering when the order is meaningful—for example, when an event may only be emitted after state is saved or an outbox record is written in the same transaction. If events are published after commit via a transactional listener, verify the corresponding commit/outbox boundary rather than assuming `publishEvent` must occur after `repository.save` in the same call stack. If call ordering is merely an implementation detail, do not lock it down in tests.

## 13. Evidence Selection Matrix per Branch

| Goal | HTTP Assertion | Behavior to Verify |
| --- | --- | --- |
| Anonymous blocked | 401 or redirect per entry point | Service not called if filter chain blocks |
| Authenticated missing role | 403 + `authenticated` matcher | Service/controller not called if URL rule blocks; repository not called if method security blocks |
| Authorized user | 200/201 | Service called with right method, arguments, and invocation count |
| Request validation fails | 400 | Service not called if validation is at controller |
| Business conflict | 409 | Service called; repository write / success event does not run |
| Business success | 200/201 | State updated; event/audit emitted if required by contract |
| Reactive request succeeds | Status and body via `WebTestClient` | Publisher subscribed, collaborator called after exchange |
| Stateless token request | Status per token/policy | No session reliance; each request needs its own token |

Not every assertion is needed in every test. Pick the evidence that directly answers the test's question.

## 14. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Status 200 yet business logic did not run | Controller returns a fixed response or mock was not verified | Verify service method and arguments |
| Status 403 but unclear whether role or CSRF caused it | `POST` missing CSRF token | Add `with(csrf())` when testing authorization; write a separate CSRF test |
| `verifyNoInteractions` fails on a denied request | Request was blocked at method security after the controller called the service proxy | Verify the repository or collaborator behind the method guard |
| Test mocks service yet concludes database was written | Mock does not execute business implementation | Use real service / mocked repository or a database integration test |
| Verifying too many internal methods | Test is tightly coupled to implementation | Verify only interactions belonging to the use-case contract |
| Reactive verify runs before publisher is consumed | Lazy stream has not been subscribed yet | Complete `WebTestClient` exchange/body or use `StepVerifier` before verifying |
| `times(1)` fails due to retry/re-subscription | Reactive retry or client subscription invokes the method multiple times | Check whether retry is by design; assert the count matching the contract |
| Event publisher called yet message never reached broker | Mock only proves the call at the boundary | Write an integration test for the outbox/broker if delivery must be proven |

## 15. Hands-On Exercise

Using the invoice approval endpoint and report API from this lesson, complete the following:

1. Write a `MockMvc` test for `APPROVER`: assert HTTP success, `APPROVED` body, and that the service is called exactly once with the invoice ID and username.
2. Write a test where a `USER` is blocked: include a CSRF token, assert 403, confirm `Authentication` is still that user, and verify the service is never called.
3. Write a test for a request missing a required field: assert 400 and that the service is not called if validation resides at the controller.
4. Simulate the service throwing `InvoiceAlreadyApprovedException`: assert 409, that the service was called, and that the save/success-event branch does not run.
5. Write a service unit test with a mocked repository: assert the invoice state changes, the repository saves the right data, and the event is published exactly once.
6. With `@PreAuthorize`, confirm that an unauthorized user never touches the repository even though the controller called the service proxy.
7. With WebFlux, use `WebTestClient` to test both a successful request and a request missing a role; verify the reactive service after the exchange/body has been consumed.
8. Try removing an invocation assertion from a test and observe how a controller bug returning a hardcoded response could slip past a status-only test.

**Completion criteria:** The learner recognizes that status is only part of the result; selects appropriate mock boundaries; verifies success, denied, validation, and business-conflict branches; and checks service/repository/event side effects at the right layer.

## Official References

- [Spring Security — MockMvc Result Matchers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/result-matchers.html)
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html)
- [Mockito — Verification](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html)
- [Reactor — Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)

Examples omit routine imports. Depending on the snippet, you will need `@SpringBootTest`, `@AutoConfigureMockMvc`, `@MockitoBean`, `@WithMockUser`, `@EnableMethodSecurity`, Bean Validation annotations, Mockito static imports (`given`, `then`, `verify`, `times`, `never`, `any`, `argThat`, `inOrder`), AssertJ, MockMvc request/result matchers, SecurityMockMvc request post-processors, `MockMvc`, `HttpStatus`, `MediaType`, `Authentication`, `ArgumentCaptor`, `InOrder`, `ApplicationEventPublisher`, `Mono`, `StepVerifier`, and the illustrative domain types.
