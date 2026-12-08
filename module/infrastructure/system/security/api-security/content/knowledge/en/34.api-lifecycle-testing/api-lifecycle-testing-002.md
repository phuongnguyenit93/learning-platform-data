# Authorization tests by role, object, and tenant

## 1. Why test authorization across multiple dimensions?

Authentication answers who the caller is. Authorization decides which actions that caller is allowed to perform, on which resources, within which tenant, and on which data properties. A request with a valid access token can still access the wrong invoice, modify another partner's shipment, or escalate privileges by sending an extra `role` field.

Therefore, authorization testing cannot merely confirm that an unauthenticated user receives `401` and an authenticated user receives `200`. It is necessary to prove the policy is right across every dimension:

- **Role/principal:** which permission group does the user, partner, service, or administrator have?
- **Function/action:** which functions, HTTP methods, or operations can the principal call?
- **Object/resource:** does the principal have a valid relationship with the specific object?
- **Tenant boundary:** which tenant does the object belong to and is the caller allowed to access that tenant?
- **Property/field:** which attributes can the caller read or modify?
- **Context/state:** do business state, approvals, time, ownership, or other conditions permit the action?

These dimensions correspond to common vulnerabilities such as Broken Function Level Authorization (BFLA), Broken Object Level Authorization (BOLA/IDOR), and Broken Object Property Level Authorization (BOPLA/mass assignment or excessive data exposure). An endpoint can pass role tests yet still have BOLA; test object ownership yet miss the tenant boundary; or protect `GET` while letting `PATCH` modify sensitive fields.

## 2. Define the policy before writing tests

Tests must derive from verifiable business rules, not from guessing permissions based on role names or URL structure. For each operation, describe the principal, action, resource, scope, and conditions.

Example policy for an ordering system:

| Principal | Action | Resource/condition | Outcome |
|---|---|---|---|
| Customer | `order.read` | Order belongs to the customer and current tenant. | Allow. |
| Customer | `order.cancel` | Order belongs to the customer, state still allows cancellation. | Allow if state is valid. |
| Customer | `order.read` | Another customer's order. | Deny. |
| Support agent | `order.read` | Tenant is within assigned scope and has a valid purpose. | Allow per support policy. |
| Support agent | `order.refund` | Lacks refund permission or approval. | Deny. |
| Tenant admin | `member.invite` | Member belongs to the admin's tenant. | Allow. |
| Tenant admin | `tenant.billing.update` | Different tenant. | Deny. |
| Fulfillment service | `shipment.update` | Shipment assigned to that service/partner; delivery status fields only. | Allow per contract. |
| Fulfillment service | `order.refund` | Not part of the service's function. | Deny. |
| Anonymous | `order.read` | Any private order. | Deny. |

A policy record should explicitly state:

```text
principal type + principal id + role/scope
action + HTTP method/operation
resource type + resource id
tenant id + ownership/relationship
allowed properties + forbidden properties
business state + approval/context
expected decision + expected side effects
```

If the policy does not yet clarify who can do what on which object, reliable tests cannot be written. Clarify with the business/security owner before using test results to conclude an endpoint is safe.

## 3. Role and function matrix

Role/function tests verify the caller can invoke the right set of operations. Build the matrix by endpoint and method, not only by controller or URL prefix.

| Operation | Anonymous | Customer | Support | Tenant admin | Internal service |
|---|---:|---:|---:|---:|---:|
| `GET /orders/{id}` | Deny | Own object | Assigned scope | Policy-defined | Contract-defined |
| `POST /orders` | Deny | Allow | Deny | Policy-defined | Allow if assigned |
| `PATCH /orders/{id}/address` | Deny | Own object, valid state | Per policy | Per policy | Deny if unnecessary |
| `POST /orders/{id}/refund` | Deny | Deny | Has permission + approval | Has permission + approval | Refund service only |
| `POST /tenants/{id}/members` | Deny | Deny | Deny | Own tenant | Identity service |
| `DELETE /admin/users/{id}` | Deny | Deny | Per dedicated permission | Not by default | Admin service |

Values marked "Policy-defined" must be replaced with concrete decisions before finalizing tests. Do not let blank cells be implicitly understood as allow. The default should be deny when principal, route, or policy is undefined.

Test both horizontal and vertical dimensions:

- **Vertical privilege escalation:** regular user tries to call admin, support, or operator functions.
- **Horizontal privilege escalation:** user with the same role tries to access another user's object.
- **Cross-tenant access:** valid principal in tenant A tries to read/write tenant B's object.
- **Service identity misuse:** valid service calls operations beyond its scope or impersonates another user/tenant.

## 4. Design test data capable of catching bugs

Test fixtures must contain enough entities to distinguish allow from deny. A fixture with only one user and one object usually cannot detect IDOR or tenant isolation failures.

Minimal fixture example:

| Principal | Role | Tenant | Object |
|---|---|---|---|
| `alice` | Customer | `tenant-A` | Own order `order-A1` |
| `bob` | Customer | `tenant-A` | Own order `order-A2` |
| `carol` | Customer | `tenant-B` | Own order `order-B1` |
| `support-1` | Support | Scope `tenant-A` | Assigned case `case-A1` |
| `admin-A` | Tenant admin | `tenant-A` | Members of tenant A |
| `fulfillment-A` | Service identity | `tenant-A` | Assigned shipment `ship-A1` |
| `anonymous` | None | None | None |

With this fixture you can test:

- Alice reads `order-A1`: allow.
- Alice reads `order-A2`: deny even though same tenant and same resource type.
- Alice reads `order-B1`: deny because different tenant.
- Carol reads `order-B1`: allow.
- Support reads assigned case: allow; reads out-of-scope case: deny.
- Fulfillment service updates assigned shipment status: allow; updates payment/refund: deny.
- Anonymous reads any private order: deny.

Keep fixtures simple and name them to show tenant/owner. Do not use a random ID where test authors cannot tell who owns the object. Tests must check both the outcome and that the database was not modified when a request is rejected.

## 5. Object-level authorization and IDOR/BOLA tests

BOLA often appears when an API retrieves an object by a client-supplied ID without checking whether the caller has a valid relationship to that object.

Example endpoint:

```http
GET /api/orders/order-A2
Authorization: Bearer <alice-token>
```

Alice has a valid token and the `CUSTOMER` role, but `order-A2` belongs to Bob. The test must prove the request is rejected or hidden per the contract, whether the ID is a hard-to-guess UUID or a sequential number.

Cases to check:

- Replace the object ID with another user's ID in the same tenant.
- Replace the object ID with an ID from another tenant.
- Change the ID in the path, query, body, nested resource, or bulk list.
- Call auxiliary endpoints such as download, export, attachment, history, comments, or sub-resources.
- Use the ID in GraphQL arguments, RPC messages, or job payloads if the same domain spans multiple protocols.
- Try objects that are deleted, archived, transferred, or in a state where access is no longer permitted.

Do not only test `GET`. BOLA can exist in `PATCH`, `DELETE`, `POST /{id}/approve`, `POST /{id}/download`, and other side-effecting operations.

## 6. Tenant isolation tests across all data paths

Tenant isolation must be verified throughout queries and processing flows, not only on detail read endpoints.

| Access path | Cross-tenant test case |
|---|---|
| Detail/read | Tenant A requests an object ID belonging to B. |
| List/search | Tenant A alters filters, sorts, or search terms to find B's records. |
| Create | Tenant A sends `tenantId=B` in the body or header. |
| Update | Tenant A updates object B or changes object A's `tenantId` to B. |
| Delete/archive | Tenant A deletes or archives object B. |
| Bulk operation | A batch contains both object A and object B. |
| Export/report | Tenant A requests an export with B's filter or report scope. |
| Attachment/download | Tenant A uses B's file ID or signed URL reference. |
| Background job | Job created by tenant A but payload contains B's resource. |
| Cache | A's cached response is served to B or vice versa. |
| Event/message | Consumer processes an event whose tenant context mismatches resource ownership. |

Tenant context must come from the verified principal/identity or server-managed mapping. Do not trust `tenantId` in the request body, query string, or caller-settable headers. If the API allows cross-tenant admin/service access, it must have dedicated permissions, clear scope, and audit events.

For a bulk request containing one unauthorized object, the contract must decide whether to reject the entire batch or only skip forbidden items. Tests must verify no unintended partial side effects occur. If failing atomically, verify all records remain unchanged when one item is rejected.

## 7. Property-level authorization and mass assignment tests

A caller may be permitted to update an object, but only specific fields. For example, a customer can update the shipping address but must not modify `ownerId`, `tenantId`, `paymentStatus`, `totalAmount`, `role`, or `approvedBy`.

Tests must verify both returned data and persisted fields:

- Responses do not leak sensitive fields that the role is not allowed to read.
- Requests containing fields outside the allowlist are rejected or ignored per an explicit contract.
- Server-owned fields are not altered via mass assignment.
- Nested objects/lists also enforce property authorization.
- Read-only fields cannot be changed when sent in `PATCH`/`PUT`.
- Sensitive fields can only be modified by the appropriate role/approval.

Example malicious request:

```json
{
  "shippingAddress": "12 Example Street",
  "ownerId": "attacker-user",
  "tenantId": "tenant-B",
  "paymentStatus": "PAID",
  "totalAmount": 1,
  "approved": true
}
```

After processing the request, the test must re-read the record from the database and verify only `shippingAddress` changed. Do not just check HTTP `200` or `400`; an error response can still appear after some fields were already written.

## 8. Test business conditions and ABAC

Role is not the only factor in an authorization decision. Policy can depend on state, time, relationships, approvals, or risk context.

For example, order cancellation permission could be:

```text
ALLOW order.cancel IF
    principal.role == CUSTOMER
    AND order.owner_id == principal.user_id
    AND order.tenant_id == principal.tenant_id
    AND order.status IN [CREATED, CONFIRMED]
    AND current_time < order.cancel_deadline
```

Test each condition individually and in combinations:

- Right owner, right tenant, allowed state: allow.
- Wrong owner but right tenant: deny.
- Right owner but wrong tenant context: deny.
- Right owner/tenant but state is already `SHIPPED`: deny.
- Right owner/tenant but past deadline: deny.
- Missing attributes or undefined policy input: deny or route to the defined handling workflow.

For operations requiring approval, test that the requester cannot self-approve if separation of duties requires two different principals. Test expired approvals, revoked approvals, approvals applied to a different object, or approvals already consumed by another operation.

## 9. Test policy at the API boundary and service layer

Authorization may be implemented at the gateway, Spring Security filters, method security, service, or repository queries. Tests must verify actual enforcement at the boundaries the system relies on.

A typical strategy includes:

1. **Policy/unit tests:** check the permission decision function with specific principal, action, resource, and context.
2. **Service tests:** call service methods with multiple principals/roles/tenants and verify object-level/property-level rules.
3. **API integration tests:** send HTTP requests through the security filter chain, routing, controller, service, and test database.
4. **End-to-end tests:** verify real caller flows through the gateway and services when policy is distributed across tiers.
5. **Regression/security tests:** keep previously discovered BOLA/BFLA/cross-tenant cases running in CI.

Do not only test the `@PreAuthorize` annotation or mock `AuthorizationService`. Integration tests are needed to prove real routes do not bypass filters, method mappings, object lookups, or transaction boundaries.

## 10. Spring example: service checking object and tenant

A service can receive a verified principal, query the object by tenant, and then check ownership/relationship:

```java
@Service
public class OrderQueryService {
    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    public OrderDto getOrder(CurrentPrincipal principal, UUID orderId) {
        Order order = orders
            .findByIdAndTenantId(orderId, principal.tenantId())
            .orElseThrow(OrderNotFoundException::new);

        boolean isOwner = order.getOwnerId().equals(principal.userId());
        boolean isAssignedSupport = principal.hasAuthority("order:support:read")
            && principal.assignedTenantIds().contains(order.getTenantId());

        if (!isOwner && !isAssignedSupport) {
            throw new AccessDeniedException("Order access denied");
        }

        return OrderDto.from(order);
    }
}
```

This illustrative example must be adapted to actual policy. `CurrentPrincipal` must be constructed from a trusted authentication context, not mapped directly from caller-sent body/headers. Querying by tenant narrows down the data; checking owner/assigned scope decides object-level permission. Using `404` instead of `403` to hide object existence is an API policy choice that needs to be consistent.

A repository method like `findByIdAndTenantId` does not replace all authorization: within the same tenant there can still be multiple owners and different roles. Conversely, checking ownership in Java while querying objects without tenant scope can leak data through exceptions, caches, or side paths. Use both query scoping and policy checks where appropriate.

## 11. Example service tests with JUnit

The following tests illustrate checking owner, same-tenant user, and cross-tenant user:

```java
@ExtendWith(MockitoExtension.class)
class OrderQueryServiceTest {
    @Mock OrderRepository orders;
    private OrderQueryService service;

    @BeforeEach
    void setUp() {
        service = new OrderQueryService(orders);
    }

    @Test
    void ownerCanReadOwnOrder() {
        UUID tenantA = UUID.randomUUID();
        UUID alice = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        Order order = order(orderId, tenantA, alice);
        when(orders.findByIdAndTenantId(orderId, tenantA))
            .thenReturn(Optional.of(order));

        CurrentPrincipal principal = customer(alice, tenantA);

        assertThat(service.getOrder(principal, orderId)).isNotNull();
    }

    @Test
    void anotherCustomerInSameTenantCannotReadOrder() {
        UUID tenantA = UUID.randomUUID();
        UUID alice = UUID.randomUUID();
        UUID bob = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        when(orders.findByIdAndTenantId(orderId, tenantA))
            .thenReturn(Optional.of(order(orderId, tenantA, bob)));

        assertThatThrownBy(() -> service.getOrder(
            customer(alice, tenantA), orderId))
            .isInstanceOf(AccessDeniedException.class);
    }

    @Test
    void otherTenantCannotResolveOrder() {
        UUID tenantA = UUID.randomUUID();
        UUID tenantB = UUID.randomUUID();
        UUID alice = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        when(orders.findByIdAndTenantId(orderId, tenantA))
            .thenReturn(Optional.empty());

        assertThatThrownBy(() -> service.getOrder(
            customer(alice, tenantA), orderId))
            .isInstanceOf(OrderNotFoundException.class);
    }
}
```

`order(...)` and `customer(...)` are fixture helpers to be defined in the test. In the cross-tenant test, the mocked repository returns empty for the current tenant to simulate a tenant-scoped query. Supplement with integration tests using a real database/test container to verify SQL/query filters and tenant mapping work, since mocks cannot prove database predicates are right.

## 12. API integration tests must check responses and side effects

For example with Spring MockMvc, tests should send requests like a real client and verify the database does not change when denied. The test configuration must use the same security filter chain and method security as production.

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderAuthorizationIT {
    @Autowired MockMvc mvc;
    @Autowired OrderRepository orders;

    @Test
    void customerCannotReadAnotherUsersOrder() throws Exception {
        TestData data = createAliceAndBobsOrder();

        mvc.perform(get("/api/orders/{id}", data.bobOrderId())
                .with(jwt().jwt(jwt -> jwt
                    .subject(data.aliceId().toString())
                    .claim("tenant_id", data.tenantA().toString())
                    .claim("roles", List.of("CUSTOMER")))))
            .andExpect(status().isForbidden());
    }
}
```

This example uses Spring Security test support; the custom `JwtAuthenticationConverter` and test fixtures must match the application configuration. If the API intentionally returns `404` to hide objects, assertions must follow that contract. Add assertions that records are unchanged and no event/email/payment side effects were created.

Do not mechanically use `@WithMockUser` if production authorization depends on JWT claims, tenant context, client identity, or a custom principal. Mock users can bypass bugs in actual role/scope mapping. At least one group of integration tests should traverse the production-equivalent authentication mechanism with test tokens signed by a test issuer.

## 13. Test bulk, pagination, search, and cache

Object authorization is easily missed on endpoints returning multiple records. A detail endpoint might check ownership properly, while list/export uses a repository query missing the tenant predicate.

Tests needed:

- Lists only return objects within the permitted tenant and ownership scope.
- Search/filters cannot infer another tenant's objects via counts, facets, autocomplete, or error details.
- Pagination does not leak records when changing cursors/page tokens.
- Sort fields or filter expressions cannot access forbidden fields.
- Bulk operations do not execute on out-of-scope objects.
- Exports/reports enforce the same policy as detail endpoints.
- Cache keys include sufficient principal/tenant/security context; private responses are not shared across callers.
- Downloads/signed URLs are only generated after authorization and bound to the right object, method, and expiry.

Check side channels when needed: response times, record counts, error differences, or identifier existence can disclose out-of-scope objects. Choose `403` or `404` consistently per policy and do not let auxiliary responses leak hidden data.

## 14. Test deny-by-default and route coverage

When adding new endpoints, bugs often occur because a route has not been added to policy or is permitted by an overly broad rule. Check all routes/methods instead of only testing known endpoints.

- Requests with no identity: deny on all private routes.
- Valid token but missing scope: deny the operation requiring that scope.
- Unknown role or malformed claim: deny, do not map to default permissions.
- Policy engine has no rule or encounters an error: failure mode must be clear; for sensitive data, typically fail closed.
- New HTTP methods or route aliases do not accidentally inherit broad permissions.
- `OPTIONS` preflight is handled properly without granting permission to the actual request.
- Management/actuator/debug endpoints have dedicated policies and are not left open just because they sit outside `/api/**`.
- Routes exposed through a new version or gateway alias retain the same authorization contract.

Route lists can be generated from the framework/OpenAPI in CI to compare against the policy inventory. If a route has no test/policy owner, require review before merging. Do not treat line code coverage as authorization coverage.

## 15. Property-based and parameterized authorization tests

Parameterized tests help run the same policy across many principal/resource combinations. Property-based testing can generate tenants, owners, roles, and IDs to find overlooked cases.

Useful invariants:

- A user who is neither owner nor holds special permission cannot read or modify the object.
- A principal in tenant A cannot modify a tenant B object even with a valid ID.
- Adding server-owned fields to a request does not alter those fields.
- Denied callers do not create domain events or downstream side effects.
- Lower-privileged roles/scopes cannot perform operations requiring higher roles/scopes.
- When tenant/resource context is missing or invalid, policy does not turn into allow.
- A bulk request cannot cross tenant boundaries by mixing IDs.

Do not generate completely random data without an oracle. Tests must know the expected decision from the policy model. You can build a decision table and run each row through both the policy engine and the API integration suite.

## 16. Comprehensive test matrix

A minimal matrix for each resource/action should include:

| Dimension | Positive case | Negative case |
|---|---|---|
| Authentication | Valid principal, right issuer/audience/scope. | Anonymous, invalid/expired token, wrong issuer/audience. |
| Role/function | Permitted role calls the operation. | Lower role or wrong-function service. |
| Object | Owner/assignee is allowed. | Another user's object or no relationship. |
| Tenant | Tenant context matches resource. | Tampered tenant ID, object belongs to another tenant. |
| Property | Allowed read/write fields. | Sensitive or server-owned fields requested for modification. |
| Context/state | Valid approval, time window, and state. | Missing/expired approval, invalid state transition. |
| Bulk/list/export | Only in-scope objects returned/processed. | Mixed out-of-scope objects or cross-tenant filters/cursors. |
| Side effect | Valid operation creates exactly one effect. | Denied request does not mutate DB, emit events, or call downstream. |
| Failure mode | Policy service works with clear decision. | Missing policy input, dependency error, or non-existent rule. |

Not every operation needs the same number of tests. Operations involving sensitive data, financials, admin rights, or major side effects require more negative cases and integration coverage than public read endpoints.

## 17. Anti-patterns in authorization testing

| Anti-pattern | Why the test is insufficient | How to improve |
|---|---|---|
| Only testing anonymous gets 401 | Does not test valid users with wrong permissions. | Test role, object, tenant, and property. |
| Only testing roles at the controller | Misses object ownership and tenant isolation. | Test service/repository and API with another principal's objects. |
| Using only a single-tenant/one-user fixture | Cannot detect cross-user/cross-tenant bugs. | Create at least two users in the same tenant and two tenants. |
| Only testing GET | Update/delete/export/bulk may lack policy. | Matrix by method and side effect. |
| Only asserting status codes | Data may have been written before returning the error. | Assert DB, outbox, messages, and downstream calls. |
| Mocking the entire repository | Skips tenant predicates and real query behavior. | Add integration tests with a real database/test container. |
| Mocking principals unlike production | Misses JWT claim/role mapping errors. | Test with the security filter chain and real test tokens. |
| Testing policy without testing routes | Endpoints may fail to invoke the policy service. | API integration and route coverage. |
| Using hard-to-guess UUIDs as proof of security | IDs can still leak via logs, URLs, or relationships. | Mandatory authorization despite random IDs. |
| Not checking updated fields | Mass assignment can escalate privileges or switch tenants. | Test field allowlists and re-read the database. |
| Not testing cache/bulk/jobs | Policy bypassed on secondary paths. | Expand tests across all data paths. |

## 18. Integrating authorization tests into CI/CD

A pipeline can split tests by speed and scope:

1. **Unit/policy tests:** run fast for decision tables, role mapping, and condition rules.
2. **Service tests:** verify object, tenant, property, and business state.
3. **API integration tests:** run security filters, routing, persistence, and side effects.
4. **Contract/route coverage:** confirm every endpoint/method has an appropriate policy and test.
5. **Security regression suite:** keep discovered BOLA/BFLA/BOPLA, cross-tenant, and privilege escalation cases.
6. **Staging verification:** check gateway, token issuer, service identity, cache, and background workers in a production-like environment.

Pull requests changing endpoints, DTOs, roles, scopes, repository queries, tenant mappings, or gateway routes must run the relevant test suites. Do not only run tests when editing security config files; a change to a DTO or list query can also introduce an authorization vulnerability.

Set release gates for critical bugs: unauthorized read/write, cross-tenant access, privilege escalation, field tampering, and side effects after deny. Flaky tests must be addressed properly; do not skip security tests just to make the pipeline green.

## 19. Measure coverage and maintain tests over the API lifecycle

Authorization coverage should be measured by policy and operation, not just line coverage. You can track:

- Percentage of routes/methods with an owner, policy, and expected deny/allow cases.
- Percentage of resources/actions with owner, same-tenant other-user, and cross-tenant tests.
- Percentage of sensitive/server-owned fields with property-level tests.
- Percentage of bulk/list/export/background paths checked for tenant scope.
- Percentage of negative tests verifying zero side effects.
- Number of regression cases from incidents/security reviews still running in CI.
- Policy decision coverage: has every important rule/branch been tested for both allow and deny?

As the API evolves across its lifecycle, update tests alongside contracts/policies. Adding a new role requires evaluating default permissions; adding a tenant relationship requires checking data migrations; adding a new endpoint version requires intentional policy inheritance; removing a role requires verifying old tokens and permission caches are handled properly.

## 20. Authorization testing checklist by role, object, and tenant

- [ ] Does every endpoint/method have a policy describing principal, action, resource, and conditions?
- [ ] Is there a role/function matrix for anonymous, user, partner, admin, and service identities?
- [ ] Do fixtures include at least two users in the same tenant and two different tenants?
- [ ] Are there positive and negative tests for owner, non-owner, assignee, and support scope?
- [ ] Are there BOLA/IDOR tests changing IDs in path, body, query, nested resources, and bulk lists?
- [ ] Are there cross-tenant tests for read, list, create, update, delete, export, files, and background jobs?
- [ ] Are there property-level tests for response fields, mass assignment, and server-owned fields?
- [ ] Are there tests for vertical/horizontal privilege escalation and service scope misuse?
- [ ] Are there ABAC tests by state, time, approval, and missing context?
- [ ] Are there deny-by-default tests for new routes, new methods, and missing/error policies?
- [ ] Are there integration tests with the real security filter chain, database, and tenant queries?
- [ ] Are denied requests verified to produce no DB updates, messages, or downstream side effects?
- [ ] Do bulk, pagination, search, cache, export, and download share the same authorization boundary?
- [ ] Does CI track route/policy coverage and keep security regression cases?
- [ ] Is there an owner reviewing tests when roles, tenant models, DTOs, or API versions change?

Authorization tests are valuable when they prove both who is permitted and who is not. Build test matrices from role/function, object relationship, tenant boundary, property, and business context; use multi-user/multi-tenant fixtures; check all read/write paths; and verify side effects. Combine policy unit tests with service and API integration tests to catch bugs in both rules and enforcement points. When endpoints, DTOs, or tenant models change, tests must change alongside them to prevent BOLA, BFLA, BOPLA, and privilege escalation from returning.
