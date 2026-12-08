# Testing Both Horizontal and Vertical Escalation

Function authorization determines whether a principal is allowed to invoke a function or perform an API action. For example, a regular user can view orders, a support agent can reassign tickets, and a finance manager can approve disbursements. Simply being logged in does not mean the caller is allowed to invoke every endpoint.

When testing function authorization, look for both directions of privilege escalation:

- **Horizontal privilege escalation:** a principal uses a function or operational scope intended for users at the same privilege level to perform actions on resources, data, or scopes belonging to someone else for which they are not authorized.
- **Vertical privilege escalation:** a lower-privileged principal invokes a function meant for a higher role or privilege level—for example, a regular user calling an administrative endpoint, approving transactions, or modifying access permissions.

Both types of flaws can occur in the same endpoint. For example, a refund endpoint might only be callable by finance staff, yet that employee must still not be allowed to refund every merchant or every payment. Function authorization must verify permission to call the action; object authorization must verify permission on the specific object and business conditions.

## 1. Distinguishing function authorization and object authorization

These two control layers answer different questions:

| Control layer | Question | Example |
|---|---|---|
| Function authorization | May the principal call this function? | Only someone with `ORDER_CANCEL` permission can invoke order cancellation |
| Object authorization | May the principal perform that function on this object? | Staff may cancel only orders belonging to their assigned merchant or group |
| Field authorization | May the principal view or modify this field? | Support staff cannot modify `refundAmount` |
| Workflow/state authorization | Is the object in a state that permits the action? | Refunds are allowed only when the payment is captured and not yet refunded |

Checking only a role at the gateway or controller is not sufficient to protect data per object. Conversely, filtering objects by owner alone is also insufficient if anyone can call administrative endpoints or sensitive actions.

### 1.1. Examples of both escalation directions

Suppose an order management system has three groups:

- Customer: views and cancels their own orders while the order is in a cancellable state.
- Support: views assigned orders, updates support details, and reassigns tickets.
- Finance: views transactions within their assigned scope and issues refunds within limits.

**Horizontal escalation:** Customer A logs in validly and calls GET /orders/{orderId} or POST /orders/{orderId}/cancel using Customer B's ID. Both hold the same role, yet A has no rights over B's object. Another case is Support agent A using a ticket-transfer function to alter Support team B's ticket without an assignment or shared permission.

**Vertical escalation:** A Customer calls POST /payments/{paymentId}/refund, GET /admin/users, or PATCH /users/{id}/roles even though these functions are restricted to Finance or Administrator. The caller might inject a role into the request, tamper with client-side claims, or try a different HTTP method to bypass checks.

Horizontal escalation is usually tied directly to object scope and relationships between principals. Vertical escalation is usually tied to function permissions, roles, or privileges. When testing an API, inspect both routes/actions and objects rather than classifying flaws under just one layer.

## 2. Identifying the full functional surface

Before writing tests, list the functions the API actually exposes. Do not rely solely on UI menus or user guides, because endpoints may exist without being surfaced in the UI.

Collect all entry points:

- HTTP methods and paths of every endpoint, including GET, POST, PUT, PATCH, and DELETE.
- Administrative, internal, debug, export, import, bulk operation, and support endpoints.
- Maintained API versions, such as /v1 and /v2.
- GraphQL queries, mutations, resolvers, and batch operations if GraphQL is used.
- WebSocket messages, callbacks, or webhooks that can trigger actions.
- Jobs, message consumers, and asynchronous tasks that can apply changes on a user's behalf.

A single function may be reachable through multiple routes or methods. For example, DELETE /users/{id} might be protected while an older POST /users/{id}/delete route lacks checks. Hiding an endpoint from OpenAPI or the UI does not remove it from the attack surface.

### 2.1. Building a role-function matrix

The matrix must clearly show which principal can invoke which action. Example:

| Function | Anonymous | Customer | Support | Finance | Administrator |
|---|---:|---:|---:|---:|---:|
| Read order | Denied | Yes, per object | Yes, per assignment | Within scope | Per policy |
| Cancel order | Denied | Yes, conditionally | Per granted permission | Denied by default | Per policy |
| Transfer ticket | Denied | Denied | Yes, within scope | Denied | Per policy |
| Refund payment | Denied | Denied | Denied by default | Yes, within limit and payment | Per separate policy |
| Change user role | Denied | Denied | Denied | Denied | Yes, per admin workflow |
| View audit logs | Denied | Denied | Permitted portion only | Within scope | Yes, per policy |

Cells marked “per policy” must be made concrete with testable conditions, such as tenant, assignment, limit, state, or organizational scope. Do not leave the matrix as just a generic role list.

### 2.2. Deny by default

Every endpoint/action needs an explicit allow policy. If no rule exists or permissions cannot be determined, the system should deny. This prevents newly added endpoints from automatically opening up to all logged-in users.

When adding a function, reviewers should confirm:

- Which permission protects the function?
- Which principals receive that permission and through what workflow?
- Which object scopes and business conditions still need checking?
- Does the endpoint have aliases, other methods, or other versions?
- Which negative tests prove insufficient principals are denied?

## 3. Testing horizontal privilege escalation

Horizontal escalation occurs when a principal uses privileges at the same tier to access functions or data belonging to another principal's scope. The caller may hold a valid role and be allowed to call the same endpoint, yet lack a relationship or scope over the target object.

### 3.1. Testing with two principals of the same role

Create at least two independent accounts holding the same role and owning distinct data:

- User A owns object A.
- User B owns object B.
- Both hold the same functional permission, such as ORDER_READ or ORDER_CANCEL.

Tests must verify:

1. A calls the function on object A: allowed if state is valid.
2. A calls the same function on object B: denied unless an explicit relationship is granted.
3. B calls the function on object B: allowed under the same policy.
4. A cannot change ownerId, tenantId, or nested IDs to move the object into their scope.

This test is crucial because testing only that a Customer cannot call a Finance endpoint can miss Customer A reading Customer B's data.

### 3.2. Testing tenant and organizational scope

For multi-tenant systems, create two independent tenants. A user in Tenant A must not access Tenant B's data simply by swapping IDs or sending a different tenant ID in the request.

Check all of the following:

- Primary objects and nested objects.
- Parent-child relationships, such as project and member, or order and payment.
- Lists of IDs in batch requests.
- Query filters, search, count, exports, and reports.
- Files, signed URLs, caches, and derived data.

Do not treat belonging to the same tenant as default permission for every object. A ticket may belong only to an assigned group; a document may be shared only with specific members.

### 3.3. Testing same-tier functions with different assignments

In many systems, two employees share the same role but may only process assigned records. Test:

- Employee A views or updates a ticket assigned to A.
- Employee A accesses a ticket assigned to B.
- Assignment is revoked while A still uses an old session or token.
- The ticket is transferred to another group while A is operating on it.
- Batch actions containing both assigned tickets and out-of-scope tickets.

Policies should rely on current assignment relationships or time-bounded snapshots per design. When permissions are revoked, the system must enforce validity windows and consistent permission-refresh mechanisms.

### 3.4. Testing returned data and side channels

Horizontal escalation is not limited to reading an object's body. Endpoints can leak information via:

- Record totals or total counts in search results.
- Response differences between existing and non-existing objects.
- Filenames, thumbnails, download URLs, or metadata.
- Error messages disclosing the owner, tenant, or object state.
- Caches shared across principals.

Apply the same authorization scope to responses, metadata, and derived data. If returning 404 to conceal out-of-scope objects, keep behavior consistent and watch for timing or response-size differences.

## 4. Testing vertical privilege escalation

Vertical escalation happens when a lower-privileged principal invokes a function meant for higher privileges. Common targets include admin endpoints, role changes, audit log viewing, bulk data exports, system configuration, transaction approvals, and financial operations.

### 4.1. Testing endpoints meant for higher roles

For each sensitive endpoint, create principals at lower privilege levels and call the endpoint directly. Example:

| Endpoint/action | Principals to test | Expectation |
|---|---|---|
| GET /admin/users | Customer, Support | Denied |
| PATCH /users/{id}/roles | Customer, Support, Finance | Denied without role-admin permission |
| POST /payments/{id}/refund | Customer, Support | Denied |
| POST /expenses/{id}/approve | Expense creator or staff lacking approval rights | Denied |
| GET /audit-logs | Principal lacking audit permission | Denied |

Tests must call the API directly with an HTTP client or API testing tool. An admin button not appearing in the UI does not prove the server blocked the function.

### 4.2. Testing alternative methods and routes

An endpoint may be protected for one method while lacking checks on another. Test all methods supported by the server and verify unpublished methods are rejected:

- GET, POST, PUT, PATCH, and DELETE.
- HEAD or OPTIONS if frameworks and gateways handle them separately.
- Route aliases, trailing slashes, path encoding, and legacy routes.
- Still-active legacy API versions.
- Internal endpoints reachable via ingress or another network path.

Not all methods need to return the same status code. What matters is that only designed methods can perform the action, and every impactful method passes through the required policy.

### 4.3. Testing client-supplied permissions

Do not trust roles or permissions in request bodies, query parameters, or arbitrary headers. Fields like role, isAdmin, permissions, approvedBy, or tenantId must never alter the security context.

With JWTs, the server must verify the signature, issuer, audience, expiration, and configured claims. Clients must not be able to edit claims and expect the server to trust new values. When roles or permissions change, apply a revocation or expiration strategy aligned with security requirements; still-valid tokens may carry stale claims until revalidated.

Additionally verify:

- Regular users cannot assign themselves the Administrator role.
- Support staff cannot add Finance permissions to their own profile.
- Requests cannot swap the principal using another userId.
- Claims or groups from unknown origins are not used to grant permissions.
- Old sessions, refresh tokens, and access tokens obey revocation or lifetime policies.

### 4.4. Testing role hierarchy and permission inheritance

Role hierarchies enable permission inheritance but can unintentionally widen scope. For example, an ADMIN role inheriting every permission from SUPPORT, FINANCE, and AUDITOR may accumulate privileges beyond its actual duties.

Verify:

- Which permissions does a parent role genuinely need to inherit?
- Should a user-management role automatically read financial data?
- Can service account or support tool permissions be misused by end users?
- Can a role be assigned through multiple groups or organizations?
- Do temporary privileges expire and get audited?

Apply least privilege: each role receives only the permissions needed for its duties. System administration, business operations, auditing, and customer support permissions should be separated by responsibility where risk and workflow demand it.

## 5. Testing workflows and sensitive actions

Someone may be allowed to call an endpoint yet not perform the action in every state. For example, Finance staff hold refund permission, but may refund only when a payment is captured, unrefunded, and within approved limits.

Actions requiring dedicated testing:

- Approve and reject.
- Cancel, refund, and reverse.
- Publish, unpublish, and archive.
- Assign, reassign, and transfer ownership.
- Grant, revoke, and modify roles/permissions.
- Export, bulk update, and broad data operations.

Do not let clients update a sensitive status field directly to skip workflow steps. Design explicit actions and verify principal, function permission, object permission, state transitions, limits, and separation of duties.

Example:

~~~java
@PreAuthorize("hasAuthority('PAYMENT_REFUND')")
@Transactional
public void refund(String paymentId, Caller caller) {
    Payment payment = paymentRepository
        .findByIdAndTenantIdForUpdate(paymentId, caller.tenantId())
        .orElseThrow(NotFoundException::new);

    authorization.requireCanRefund(caller, payment);
    payment.requireCapturedAndNotRefunded();
    refundPolicy.requireWithinLimit(caller, payment.amount());

    payment.refund(clock.instant(), caller.userId());
    audit.recordRefund(payment, caller);
}
~~~

@PreAuthorize illustrates checking the function permission. requireCanRefund checks permission on the specific payment; state and limit checks enforce business rules. Method security must be configured in the application, and Caller must come from the authenticated security context.

## 6. Testing non-REST controller surfaces

Function authorization can be missed when the same business logic is invoked through another interface:

- **GraphQL:** queries, mutations, nested resolvers, and batch loaders must verify permissions; protecting mutations does not imply read resolvers are protected.
- **WebSocket:** check permissions at connection time and on each message/action; do not treat handshake authentication as permanent authorization for every message.
- **Webhook/callback:** verify caller origin, signatures, or appropriate authentication; restrict which actions callbacks can trigger.
- **Message consumer:** verify service principal, message source, and business permissions; do not trust requestedBy or role fields supplied by untrusted producers.
- **Scheduled job:** use a service identity with minimal permissions and constrained data scope.
- **Internal API:** internal networks do not replace authentication and authorization. A compromised service should not have permission to call every function in the system.

If an action is executed by both HTTP requests and message consumers, business policies should reside in a shared service/domain layer or be enforced equivalently on both paths.

## 7. Implementing function authorization with explicit permissions

Name permissions after actions and business scope rather than relying solely on role names. For example:

- ORDER_READ
- ORDER_CANCEL
- TICKET_ASSIGN
- PAYMENT_REFUND
- EXPENSE_APPROVE
- USER_ROLE_MANAGE
- AUDIT_LOG_READ

Permissions should bind to specific endpoints/actions. An overly broad ORDER_WRITE permission can allow users to perform disparate operations such as editing an address, changing ownership, canceling orders, or refunding payments.

Example mapping in Spring Security:

~~~java
@PreAuthorize("hasAuthority('TICKET_ASSIGN')")
@PostMapping("/tickets/{ticketId}/assign")
public TicketResponse assign(
        @PathVariable String ticketId,
        @Valid @RequestBody AssignTicketRequest request,
        Caller caller) {
    return ticketService.assign(ticketId, request, caller);
}
~~~

This example illustrates only the annotation and method mapping; passing Caller must be implemented using the application's security principal or an appropriate argument resolver. The service must still verify object scope, tenant, assignment, and state.

### 7.1. Avoiding scattered and inconsistent permission checks

If each controller writes different role conditions inline, new endpoints can easily miss them. Use a centralized policy or permission mapping mechanism while keeping object-specific rules in the service/domain layer.

An easily reviewable structure:

- Declare the required permission for each function/action.
- Establish trusted principals and claims in the authentication layer.
- Use a policy service for object- or context-specific conditions.
- Apply default deny for undeclared endpoints/actions.
- Write tests verifying endpoint-permission mappings and negative tests for under-privileged principals.

Avoid creating an annotation or helper named isAdmin() and using it for every sensitive function. Privileges such as viewing audit logs, managing roles, issuing refunds, and configuring the system may require distinct permissions.

## 8. Testing horizontal and vertical escalation

A strong test suite combines a matrix of principals, functions, objects, and states. Tests must prove both allowed and denied paths.

### 8.1. Preparing principals and data

Create at minimum:

- Anonymous: no credentials.
- Customer A and Customer B: same role, different owners.
- Customer in a different tenant.
- Support A and Support B: same role, different assignments.
- Finance: financial permissions within a defined scope.
- Administrator: granted administrative permissions.
- Service account: only permissions needed for automated tasks.

Test data should include objects owned by each principal, objects in the same tenant that are not shared, objects in other tenants, and objects across multiple business states.

### 8.2. Test matrix

| Test | Principal | Function | Object/context | Expectation |
|---|---|---|---|---|
| F01 | Anonymous | Read order | Any | Denied |
| F02 | Customer A | Read order | A's order | Allowed per policy |
| F03 | Customer A | Read order | B's order | Denied (horizontal) |
| F04 | Customer A | Cancel order | A's cancellable order | Allowed |
| F05 | Customer A | Cancel order | B's order | Denied (horizontal) |
| F06 | Customer A | Refund payment | Valid payment | Denied (vertical) |
| F07 | Support A | Transfer ticket | Ticket assigned to A | Allowed per policy |
| F08 | Support A | Transfer ticket | Ticket assigned to B | Denied (horizontal) |
| F09 | Support A | Manage roles | Any user | Denied (vertical) |
| F10 | Finance | Refund payment | Out-of-tenant payment | Denied (object scope) |
| F11 | Finance | Refund payment | Uncaptured payment | Denied (state) |
| F12 | Administrator | Manage roles | Per admin workflow | Allowed and audited |

Expand the matrix based on the product's actual permissions and states. Do not assume Administrator is always allowed to bypass every policy or audit requirement.

### 8.3. Testing alternative endpoints and methods

For every sensitive function, test:

1. Primary endpoint with the published method.
2. Other methods or route aliases if the server accepts them.
3. Legacy API versions.
4. Batch endpoints or nested routes performing the same action.
5. Equivalent GraphQL mutations or message paths if present.
6. Requests containing client-sent roles, permissions, owners, or tenants.

Results must demonstrate that no alternative entry point bypasses the same permission or policy.

### 8.4. Vertical escalation test example

~~~java
@Test
@WithMockUser(authorities = "CUSTOMER")
void customerCannotCallRefundFunction() throws Exception {
    mockMvc.perform(post("/payments/payment-123/refund"))
        .andExpect(status().isForbidden());
}
~~~

This test illustrates a Customer principal being denied at the function permission check. Additional integration tests with payments across multiple tenants and states are needed to test object authorization and workflows. Test configurations must mirror the real security filter chain; mocking a standalone principal alone does not prove JWT validation works.

### 8.5. Horizontal escalation test example

~~~java
@Test
void customerCannotCancelAnotherCustomersOrder() {
    Caller callerA = caller("customer-a", "tenant-1");
    Order orderB = orderOwnedBy("customer-b", "tenant-1");

    when(orderRepository.findByIdAndTenantId(orderB.id(), "tenant-1"))
        .thenReturn(Optional.of(orderB));

    assertThrows(
        AccessDeniedException.class,
        () -> orderService.cancel(orderB.id(), callerA)
    );

    verify(orderRepository, never()).save(any());
}
~~~

This test proves that two principals in the same tenant and role do not automatically share permissions on objects. If the policy uses a repository query that already filters by owner, the test can verify the query returns empty instead of calling a policy service; what matters is that no unauthorized change occurs.

### 8.6. Regression tests when permissions change

When adding new roles or permissions, rerun the endpoint-function matrix to catch unintentionally inherited permissions. When removing or revoking permissions, test old tokens/sessions and asynchronous paths per the effectiveness policy. These tests catch regressions caused by role hierarchy edits, security configuration changes, or new routes.

## 9. Error responses, auditing, and monitoring

Denial responses should be consistent and avoid revealing internal function details:

| Scenario | Common HTTP status | Notes |
|---|---|---|
| Unauthenticated or invalid credentials | 401 Unauthorized | Client must authenticate validly |
| Authenticated but lacking function permission | 403 Forbidden | Do not leak internal roles or permissions |
| No object permission and system hides existence | 404 Not Found | Maintain consistent behavior per policy |
| Malformed request or contract violation | 400 Bad Request or 422 per contract | Does not replace authorization |

For sensitive actions, audits should record:

- Executing principal or service identity.
- Requested permission/action.
- Object type and ID per data policy.
- Tenant or business scope.
- Allow/deny outcome, timestamp, and correlation ID.
- Denial reason as an internal code if needed for investigation.

Do not log access tokens, secrets, or entire payloads. Restrict access and retention periods for audit logs according to data protection requirements.

Useful metrics include denial counts by endpoint, action, and principal group; cross-tenant access attempts; requests probing admin endpoints with low roles; role change frequency; and failure rates of sensitive actions by state. Avoid using arbitrary user IDs or object IDs as high-cardinality metric labels.

A sudden spike in rejected requests on admin, refund, or role-change endpoints may signal function probing. Alerts should include endpoint and principal context without containing secrets. Operations teams need a process to distinguish authorized testing, client bugs, and attack behavior.

## 10. Common mistakes

- **Checking login only:** valid principals can still call ungranted functions.
- **Hiding functions only in the UI:** endpoints can still be called directly.
- **Testing only vertical escalation:** misses users of the same role accessing each other's data.
- **Testing horizontal escalation only on detail endpoints:** misses list, search, export, batch, and nested routes.
- **Using an overly broad permission:** write permission can inadvertently include approve, refund, or role changes.
- **Trusting client-sent roles:** request bodies or arbitrary headers are not permission authorities.
- **Protecting only one HTTP method:** other routes or methods can perform the same action.
- **Ignoring legacy API versions:** legacy endpoints may still lack new policies.
- **Forgetting GraphQL and message consumers:** the same function may be invoked through another path.
- **Giving Administrator absolute privileges:** eliminates separation of duties and control.
- **Skipping object and state checks:** valid function permission still acts on out-of-scope objects or invalid states.
- **Lacking negative tests:** tests confirm authorized users succeed without proving unauthorized users are blocked.
- **No auditing:** hard to investigate who invoked sensitive functions and with what outcome.

## 11. Pre-release checklist

- [ ] Inventory endpoints, methods, API versions, and equivalent action surfaces.
- [ ] Maintain a role/permission/function matrix reviewed by business owners.
- [ ] Endpoints/actions without explicit permissions are denied by default.
- [ ] Horizontal tests use two principals with the same role but different owners, tenants, or assignments.
- [ ] Vertical tests use low-privilege principals calling high-privilege endpoints.
- [ ] Check paths, queries, bodies, nested IDs, and batch requests.
- [ ] Check route aliases, HTTP methods, and legacy API versions.
- [ ] Roles and permissions come solely from verified security contexts or trusted sources.
- [ ] JWTs/sessions check issuer, audience, expiry, and an appropriate permission-revocation strategy.
- [ ] Role hierarchy and permission inheritance are reviewed under least privilege.
- [ ] Function permissions are paired with object authorization and state/workflow policies.
- [ ] GraphQL, WebSockets, webhooks, jobs, and message consumers have corresponding controls if used.
- [ ] Negative tests and regression tests run when adding, editing, or revoking permissions.
- [ ] Error responses do not leak internal functions or object information.
- [ ] Audits and metrics record sensitive actions without storing tokens or sensitive payloads.

Testing both horizontal and vertical escalation verifies that the API allows only the right principal to call the right function within the proper data scope and state. When permission matrices map to real endpoints, combined with multi-principal negative tests and separate object checks, teams can catch privilege escalation paths early before release.
