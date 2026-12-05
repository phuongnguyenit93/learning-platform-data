# Contracts for Allow, Deny, and Observable Side Effects

## Learning Objectives

An authorization test is incomplete if it only asserts that a request returns `200 OK` or `403 Forbidden`. For a sensitive operation like approving an order, we must also prove that authorized users perform the intended action, unauthorized users are rejected, data is not unintentionally modified, and external systems do not receive unauthorized commands.

After this lesson, you will be able to:

- Express policies as a **who – action – resource – condition – outcome** contract.
- Design allow/deny test pairs by role, authority, scope, resource state, and ownership.
- Verify HTTP status codes, response bodies, headers, and non-disclosure of sensitive data.
- Observe side effects in the database, events/outbox, message brokers, and external services.
- Distinguish business side effects that must be prevented from security audit events that may legitimately be recorded.
- Use `MockMvc`, `WebTestClient`, `@WithMockUser`, and mock JWT/OAuth2/OIDC to verify contracts in Servlet and Reactive apps.

This lesson belongs to the **SPRING_SECURITY_TESTING** module, where learners verify real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications.

## 1. A Security Contract Must Describe Both Outcomes and Side Effects

Suppose an order-management application exposes `POST /api/orders/{id}/approve`. Only employees with the `orders:approve` authority may approve an order in the `PENDING_REVIEW` state.

If you only write a test checking that an administrator receives `200`, you do not yet know whether a regular user can call the endpoint. If a test confirms a regular user receives `403`, yet the order still changes state or a confirmation email is sent, the system still has a serious bug.

A complete security contract answers:

1. **Who?** Unauthenticated caller, regular user, approver, administrator, or service account?
2. **What action?** Read, create, update, approve, cancel, or export data?
3. **On which resource?** Own order, someone else's order, admin report, or locked resource?
4. **Under what conditions?** Role/scope, resource state, tenant, owner, CSRF token, or account status?
5. **What is the observable outcome?** HTTP status, response body, headers, data changes, and external calls?

| Component | Example |
| --- | --- |
| Subject | `linh` with `ROLE_USER` or `mai` with `orders:approve`. |
| Action | `approve`. |
| Resource | Order `ORD-42` belonging to tenant `store-a`. |
| Condition | Order is `PENDING_REVIEW` and the approver belongs to the right tenant. |
| Decision | Allow or deny. |
| HTTP outcome | `200`, `401`, `403`, or another status defined by the API contract. |
| Business impact | Order state, history record, outbox event, payment/email calls. |

### 1.1. Three Layers of Observable Outcomes

| Layer | Question | Example |
| --- | --- | --- |
| Security decision | Is the request allowed to proceed? | User lacking authority is blocked. |
| Protocol response | What does the client observe? | Status, JSON error, `WWW-Authenticate`, correlation ID. |
| System impact | What changed or was triggered? | Database update, message, email, payment request. |

A rejected request can return the right response while causing wrong system side effects. Therefore, tests must observe all layers relevant to the risk.

### 1.2. Processing Flow and Observation Points

~~~mermaid
flowchart TD
    R["HTTP request"] --> A["Authentication"]
    A -->|Invalid| X["401 / entry point"]
    A -->|Valid| Z["Authorization"]
    Z -->|Lacks permission| Y["403 / access denied"]
    Z -->|Allowed| V["Business validation"]
    V -->|Invalid| B["4xx per contract"]
    V -->|Valid| T["Transaction / service"]
    T --> D["Database state"]
    T --> O["Outbox / domain event"]
    O --> E["Consumer / email / downstream"]
    X --> OBS["Assert response + side effects"]
    Y --> OBS
    B --> OBS
    D --> OBS
    E --> OBS
~~~

The diagram is a conceptual model. In real applications, filters, method interceptors, transaction boundaries, and event publishers can reside in different components. Tests must identify which side effects might occur before or after the rejection point.

## 2. Allow and Deny Matrix

For order approval, translate the policy into testable cases:

| Subject and Conditions | Expected | Why |
| --- | --- | --- |
| Unauthenticated | `401` or redirect per entry point | No authenticated identity yet. |
| Logged-in user with only `orders:read` | `403` | Has identity but lacks approval authority. |
| Has `orders:approve`, right tenant, order pending review | Success | Meets authority and resource conditions. |
| Has authority, but order belongs to another tenant | `403` or `404` per policy | Cannot act outside tenant scope. |
| Has authority, but order is already approved | `409 Conflict` or defined business error | Permission does not override state rules. |
| POST request missing CSRF token while CSRF enabled | `403` | Blocked at the HTTP protection layer. |
| Invalid or expired JWT | Typically `401` | Token cannot produce a valid authentication. |

Do not assume every application must use these exact status codes. For example, an API may intentionally return `404` to hide whether a resource exists; form login may redirect; an exception handler may normalize errors to a custom contract. Tests must match the chosen policy.

### 2.1. Denial Tests Must Prove Denial Happened for the Right Reason

A POST test without a CSRF token may receive `403` before authority is ever checked. If the goal is to prove a user lacking `orders:approve` is blocked, supply a valid CSRF token in that test.

Similarly, if an endpoint requires a JWT scope, a test using `jwt().authorities(...)` may bypass the converter. To test the converter, write a separate claim-mapping test and add integration tests when needed.

Practical rule:

- Authentication tests: vary credentials/tokens, keep permission policy fixed.
- Authorization tests: keep valid authentication and other conditions valid, vary only authority/role.
- CSRF tests: keep identity and permissions fixed, vary only the CSRF token.
- Tenant/ownership tests: keep identity and authority fixed, vary the resource or owner.
- Business state tests: keep permissions fixed, vary the resource state.

When each test changes only one critical condition, outcomes have a clear cause.

## 3. Success Contract: Go Beyond Checking Status 200

When a request is allowed, verify the outputs tied to the action:

- Correct HTTP status and content type, such as `200 OK` or `204 No Content` per contract.
- Response exposes only fields the caller is permitted to see.
- Resource state transitions exactly once.
- Business history/audit records the right actor and timestamp.
- Events or outbox records are created as designed.
- Downstream calls occur only when the action commits or meets defined conditions.
- No unexpected duplicate side effects occur.

For example, the order-approval API returns JSON:

~~~json
{
  "orderId": "ORD-42",
  "status": "APPROVED",
  "approvedBy": "mai"
}
~~~

A success test should not stop at `status().isOk()`. Verify the body, database state, and key events.

### 3.1. Example Checking Response and Persisted State

Assuming a controller and service with proper security configuration and a repository able to reload the order after the request, the example below focuses on contract assertions:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@AutoConfigureMockMvc
class ApproveOrderContractTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository orders;

    @Test
    @WithMockUser(username = "mai", authorities = "orders:approve")
    void approverChangesPendingOrderToApproved() throws Exception {
        orders.save(Order.pending("ORD-42", "store-a"));

        mvc.perform(post("/api/orders/ORD-42/approve")
                .with(csrf()))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.orderId").value("ORD-42"))
            .andExpect(jsonPath("$.status").value("APPROVED"))
            .andExpect(jsonPath("$.approvedBy").value("mai"));

        assertThat(orders.findById("ORD-42").orElseThrow().getStatus())
            .isEqualTo(OrderStatus.APPROVED);
    }
}
~~~

This example assumes types `Order`, `OrderRepository`, `OrderStatus`, factory `Order.pending(...)`, and an endpoint returning the response above. In a real project, substitute your actual fixtures, transactions, and repository.

If tests run in a transaction rolled back after each test, reading the repository inside the same transaction can still observe uncommitted changes. If the system publishes events after commit, verify at the right transaction boundary or use tests suited to the outbox mechanism.

## 4. Denial Contract: Verifying Zero Business Side Effects

When a user lacks permissions, it is important not only to return `403`, but also that:

- Order state does not change.
- No approval record or bogus business history is created.
- No `OrderApproved` domain event is published.
- No payment, email, or downstream API call is made.
- Processing counters or quotas meant only for successful operations are not incremented.
- No sensitive data is returned in the response.

Example denial test for a user with only read permission:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@AutoConfigureMockMvc
class DeniedApprovalContractTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository orders;

    @Test
    @WithMockUser(username = "linh", authorities = "orders:read")
    void readerCannotApproveAndOrderRemainsPending() throws Exception {
        orders.save(Order.pending("ORD-42", "store-a"));

        mvc.perform(post("/api/orders/ORD-42/approve")
                .with(csrf()))
            .andExpect(status().isForbidden());

        assertThat(orders.findById("ORD-42").orElseThrow().getStatus())
            .isEqualTo(OrderStatus.PENDING_REVIEW);
    }
}
~~~

The CSRF token is provided so the test actually reaches the authorization rule. Without `.with(csrf())`, the test could still get `403` without proving that the authority was checked.

### 4.1. Absence of Side Effects Must Also Be Measured with Evidence

To verify no events or external calls occurred, replace collaborators with mocks/spies in the test context and assert they were never called:

~~~java
verify(orderEventPublisher, never())
    .publish(any(OrderApproved.class));

verify(notificationClient, never())
    .sendApproval(any());
~~~

The calls above are Mockito examples. In supported Spring Boot versions, use `@MockitoBean` to replace beans in the context; older projects may use `@MockBean`. Choose the API matching your project version.

For databases, re-read the state and related record counts. For message brokers or outboxes, verify no business event was created. Do not rely solely on verifying mocks if the application could write side effects through another channel.

### 4.2. Distinguishing Business Side Effects from Security Audits

A rejected request may be recorded in a security audit log or emit a security event such as `AccessDeniedRecorded`. That may be intended behavior.

| Impact When Rejected | Typical Expectation |
| --- | --- |
| Update order status | Must not happen. |
| Create business approval history | Must not happen. |
| Send order-approved confirmation email | Must not happen. |
| Call payment gateway | Must not happen. |
| Record security audit of denied access | May happen per policy. |
| Increment denied-request metrics/counters | May happen. |
| Write diagnostic logs without secrets | May happen. |

Do not assert "zero events of any kind" if the system is designed to emit security audit events. Distinguish event types and their purpose.

## 5. Verifying Error Responses Do Not Leak Data

Denial responses are also part of the security contract. A `403` error could accidentally return the resource owner's name, address, payment details, or internal exception contents.

Example normalized error response:

~~~json
{
  "code": "ACCESS_DENIED",
  "message": "You do not have permission to perform this action",
  "traceId": "req-7f21"
}
~~~

Appropriate assertions:

- Status matches contract.
- Content type is JSON if the API standardizes JSON errors.
- Error code is stable for clients to handle.
- Message contains no stack traces, SQL, secrets, tokens, or private resource data.
- Response omits fields only authorized callers may see.
- Includes trace/correlation ID if required by the system.

Example:

~~~java
mvc.perform(post("/api/orders/ORD-42/approve")
        .with(csrf())
        .with(user("linh").authorities("orders:read")))
    .andExpect(status().isForbidden())
    .andExpect(jsonPath("$.code").value("ACCESS_DENIED"))
    .andExpect(jsonPath("$.debug").doesNotExist())
    .andExpect(jsonPath("$.paymentDetails").doesNotExist());
~~~

If the API intentionally returns `404` to hide the existence of cross-tenant resources, assert that exact status and ensure the body does not distinguish whether the resource exists beyond what policy permits.

## 6. Distinguishing Security Errors from Business Errors

An authorized user can still fail to perform an action if the resource state is unsuitable. That is not necessarily an authorization error.

| Scenario | Classification | Suggested Outcome |
| --- | --- | --- |
| No authentication | Authentication error | `401` or redirect. |
| Authenticated but missing `orders:approve` | Authorization error | `403`. |
| Has permission, but order is already canceled | Business state conflict | `409`. |
| Has permission, but payload is malformed | Validation error | `400` or `422` per contract. |
| Order does not exist | Resource not found | `404`. |
| Order belongs to another tenant | Data isolation policy | `403` or `404` depending on design. |

Tests should keep these conditions separate. If an unauthorized user sends a malformed payload, the framework may return a validation error before or after authorization depending on architecture. When testing permissions, use a valid payload and valid resource state; when testing validation, use an authorized user so access denial does not mask the validation error under observation.

## 7. HTTP-Layer Testing with MockMvc and WebTestClient

### 7.1. Servlet: Testing Allow/Deny and Responses

With Servlet apps, `MockMvc` sends requests through Spring MVC and the filter chain integrated into the test context. Allow/deny test pairs should use the same endpoint, payload, and fixtures, varying only the identity or authority.

~~~java
@Test
@WithMockUser(username = "mai", authorities = "orders:approve")
void approverIsAllowed() throws Exception {
    mvc.perform(post("/api/orders/ORD-42/approve")
            .with(csrf()))
        .andExpect(status().isOk());
}

@Test
@WithMockUser(username = "linh", authorities = "orders:read")
void readerIsDenied() throws Exception {
    mvc.perform(post("/api/orders/ORD-42/approve")
            .with(csrf()))
        .andExpect(status().isForbidden());
}
~~~

These two tests assume the order is in an approvable state and the endpoint uses default CSRF settings. Without CSRF in the denial test, the result might not come from the authority check.

You can use `.with(jwt())` for mock scopes or `.with(opaqueToken())` for mock opaque principals. These helpers establish authentication to test downstream authorization; to verify JWT signatures or real introspection, send a bearer token in the header and let the decoder/introspector execute.

### 7.2. Reactive: Verifying Responses and Post-Request Data

For WebFlux applications, use `WebTestClient` bound to the application context with the Spring Security configurer applied. Example:

~~~java
client.mutateWith(mockUser("mai").authorities(
        new SimpleGrantedAuthority("orders:approve")))
    .mutateWith(csrf())
    .post().uri("/api/orders/ORD-42/approve")
    .exchange()
    .expectStatus().isOk();

client.mutateWith(mockUser("linh").authorities(
        new SimpleGrantedAuthority("orders:read")))
    .mutateWith(csrf())
    .post().uri("/api/orders/ORD-42/approve")
    .exchange()
    .expectStatus().isForbidden();
~~~

This example uses the WebFlux mock-server client. To verify side effects, re-read the repository/reactive store after the request completes or inspect the corresponding publisher/event sink.

### 7.3. Calling the Service Directly Does Not Replace HTTP Tests

If you call a service directly with `@WithMockUser`, you can verify method security. However, that test does not prove:

- URL matchers protect the right routes.
- CSRF is enforced properly.
- Exception handlers build the right responses.
- Controllers do not accidentally serialize extra sensitive fields.
- The filter chain is wired into `MockMvc`/`WebTestClient`.

Therefore, service tests and HTTP tests complement each other. Use service tests to isolate method rules; use HTTP tests to verify the contract observed by external clients.

## 8. Side Effects Across Transactions, Events, and Distributed Systems

Verifying side effects must account for transaction boundaries and how the application emits events.

### 8.1. Database Transactions

If authorization checks occur before the service updates data, a rejected request must preserve the original state. But if the application writes data first and only hits an error afterward, a test checking only HTTP status will miss the bug.

For sensitive operations, verify:

- Whether the primary record changed.
- Whether history tables gained rows.
- Whether the outbox gained a business event.
- Whether balances, quotas, or counters changed.
- Whether transaction rollback actually reverts every write within the same transaction.

If tests run in a test-framework transaction rolled back after each test, distinguish **test transaction** rollback from the request's transaction. With async processing or requests running on another thread/transaction, assertions must observe the right transaction boundary.

### 8.2. Domain Events and Outbox

Many applications use events to announce an approved order. A success contract may require:

- Order state becomes `APPROVED`.
- An `OrderApproved` event is written to the outbox.
- The event is published only after transaction commit or relayed from the outbox.
- The event contains the actor and order ID, without secrets or unnecessary data.

A denial contract may require zero `OrderApproved` events. If the system emits a security audit event, that is a distinct event type and may be permitted.

### 8.3. Downstream Calls

For instance, order approval triggers an email or payment service. In tests, replace external clients with mocks to verify calls:

~~~java
verify(notificationClient, times(1))
    .sendApproval(eq("ORD-42"), eq("mai"));

verify(notificationClient, never())
    .sendApproval(eq("ORD-42"), eq("linh"));
~~~

These are illustrative assertions. If the system uses a message broker/outbox instead of direct calls, inspect the corresponding event/outbox; verifying a mock client cannot prove a real broker received or processed a message.

### 8.4. Retries and Idempotency

An allowed request may be resent due to client retries or unstable networks. The contract should clarify whether repeating it causes two approvals, two emails, or two payment requests.

Tests should cover:

- Two consecutive requests with the same idempotency key.
- Two concurrent requests if the operation risks race conditions.
- Order state updated after the first call.
- Only one business event or downstream action created per design.

For rejected requests, retries must not produce future business side effects while permissions remain absent.

## 9. Tenant and Ownership Permissions: Testing Isolated Data

Holding the same role does not mean users can view the same data. For example, two users both hold `ROLE_USER`, yet may only access orders belonging to their own tenant or themselves.

| Caller | Resource | Outcome |
| --- | --- | --- |
| `linh`, tenant A | Tenant A order owned by `linh` | Allowed if policy permits. |
| `linh`, tenant A | Tenant A order owned by `mai` | Denied if ownership is enforced. |
| `linh`, tenant A | Tenant B order | Denied or hidden via `404` per policy. |
| `mai`, tenant B | Tenant B order | Allowed if conditions are met. |

In denial tests, verify:

- Response returns no out-of-scope order data.
- State does not change and no history is created.
- Downstream services are not called for that order.
- Resource existence is not leaked if policy requires hiding it.

A common bug is enforcing roles on URLs while repository queries omit tenant constraints. A test pair across two tenants catches bugs that simple role tests miss.

## 10. Test Datasets Must Be Isolated and Meaningful

A contract test is trustworthy when its fixtures clearly specify:

- Users, authorities, tenants, and account states.
- Resources and owners.
- Pre-request state.
- Valid payloads.
- Observable events/outbox records or mock collaborators.
- Expected post-request outcomes.

Avoid unnecessary random data that is hard to reproduce. If IDs are generated dynamically, store them in the test and use them consistently across requests and assertions.

Use isolated data per test or clean up between tests so tests stay independent. With shared databases or parallel execution, avoid assuming a table is empty; assert on specific fixture IDs or create separate namespaces.

## 11. Bugs That Make Security Tests "False Green"

### 11.1. Asserting Only 403

A `403` can come from CSRF, method security, URL matchers, or an exception handler. Pinpoint the rejection point by keeping other conditions valid and verifying side effects.

### 11.2. Not Checking Data After a Rejected Request

The status code may look right even if the database mutated before the exception was thrown. Re-read state, business audit records, outbox entries, and mock collaborators.

### 11.3. Verifying Only Downstream Mocks

The application might have another code path bypassing that mock. Combine collaborator verification with database/event/outbox checks when those are actual side-effect channels.

### 11.4. Confusing Security Audits with Business Events

Rejected requests may be written to a security log. Do not assert the system logs nothing at all; assert that no unauthorized business side effects occurred and audit events match policy.

### 11.5. Using Mock Users to Conclude Real Tokens Are Valid

`@WithMockUser`, `jwt()`, and `mockJwt()` establish mock identities. They do not verify passwords, JWT signatures, introspection, or OAuth2/OIDC protocols.

### 11.6. Not Checking Response Bodies

A `403` error could still leak sensitive data. Assert allowed fields are present and sensitive fields are absent; verify no stack traces or secrets appear.

### 11.7. Testing Bad Data When Intending to Test Permissions

Validation may stop a request before or after authorization depending on design. Use a valid payload when testing permissions; use an authorized user when testing validation.

## 12. Checklist for Designing a Security Contract Test

Before writing tests for a sensitive endpoint, answer these questions:

- Who is the subject, are they authenticated, and what roles/authorities/scopes do they hold?
- What are the exact action and resource?
- What are the tenant, owner, and resource state conditions?
- Are HTTP preconditions such as CSRF or content type valid?
- Which status/body/headers must the allowed case return?
- Which status/body/headers must the denied case return?
- On success, which database records/events/downstream calls must change?
- On denial, which business side effects must strictly not occur?
- Which security audits/metrics are still allowed to be recorded?
- Is the test using a mock principal or real credentials/tokens?
- Are additional method-layer or component-layer tests needed to isolate causes?

## 13. Comprehensive Hands-On Exercise

Build `POST /api/orders/{id}/approve` and complete these tasks:

1. Create a matrix covering `anonymous`, `ROLE_USER`, `orders:approve` authority, and a user from another tenant.
2. Write an allow test: an approver approves a `PENDING_REVIEW` order, receives a success response, the state becomes `APPROVED`, and exactly one business event is created.
3. Write a denial test: a user with only `orders:read` receives the contract error; order state, approval history, outbox, and downstream calls remain unchanged.
4. Add missing-CSRF and valid-CSRF tests to separate CSRF errors from authorization errors.
5. Add a cross-tenant resource test; verify the response leaks no data and creates no side effects.
6. Test an already-canceled order when the caller has approval authority; distinguish business-state errors from authorization errors.
7. If using events or email, mock/spy the collaborator or inspect the outbox to verify emission counts.
8. Write an equivalent test group using `WebTestClient` for a Reactive application.
9. Document which tests use `@WithMockUser`/mock JWT and which send credentials/tokens through real authentication.

**Completion criteria:** there is at least one allowed case and one denied case; both check responses and system state; the denial case proves zero unauthorized business side effects.

## 14. Key Takeaways

A good security contract test fully specifies subject, action, resource, and conditions. When allowed, the system must return the right response and produce the right business side effects. When denied, the system must return the contracted error, disclose no sensitive data, and perform zero unauthorized business side effects.

Use `MockMvc` or `WebTestClient` to observe HTTP behavior; use `@WithMockUser` and mock JWT/OAuth2/OIDC to set up identities when testing authorization; combine database, outbox, event, and downstream call checks to prove actual impact. Distinguish permitted security audit events from business events that must not fire on rejected requests.

The results must answer two questions: **was the request allowed, and what did or did not happen in the system because of that request?**
