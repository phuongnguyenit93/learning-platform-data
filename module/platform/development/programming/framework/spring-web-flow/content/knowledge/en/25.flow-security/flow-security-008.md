# Verifying Object Ownership from Flow Inputs

Spring Web Flow commonly accepts input data to identify which object a user intends to work with. For example, a URL might launch an order editing flow by **orderId**, or a flow might receive **documentId** from a parent flow when invoking a subflow. These values tell the flow which object to load, but they do not prove the requester has permission to access that object.

If the application simply loads the record by ID and displays or updates it, a user can change the ID in the URL, form, or request to access someone else's data. This is an object-level access control flaw commonly known as IDOR (Insecure Direct Object Reference). The proper defense is establishing identity from the server-side authentication context and then verifying permissions for that specific requested object at the business layer.

This lesson belongs to the **Flow Security** chapter of the **Spring Web Flow** module. The module teaches modeling multi-step web journeys using states, events, transitions, and subflows; practicing form binding, validation, scope and session management, Spring MVC integration, testing, and error recovery.

## 1. Flow Inputs Are Untrusted Data

Flow inputs are data passed in when launching a flow or mapped from a parent flow to a subflow. A flow may accept an order ID, record ID, project code, or another parameter identifying the target resource.

Example:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      id="editOrder">

    <input name="orderId" type="java.lang.Long" />

    <on-start>
        <evaluate expression="orderAccessService.loadOwnedOrder(flowScope.orderId)"
                  result="flowScope.order" />
    </on-start>

    <view-state id="review" view="order/review">
        <transition on="confirm" to="complete" />
        <transition on="cancel" to="cancelled" />
    </view-state>
</flow>
~~~

This example declares a flow input named `orderId`, converts it to `Long`, and uses a service to load an accessible order. Syntax and input mapping should match your application's Spring Web Flow version; the security point does not depend on the input source: the ID remains data supplied by a request or another flow.

Flow inputs can come from:

- Query parameters on the launch URL or launch request.
- Data passed when a parent flow invokes a subflow.
- A form or event during the journey.
- A link rendered in the UI.
- An integrated system calling the flow launch endpoint.

Regardless of origin, that value can be tampered with. A user can swap `orderId=1001` for `orderId=1002`, craft requests manually, or modify hidden form fields. Having been converted to `Long`, passed format validation, or placed in `flowScope` does not make it trustworthy.

Distinguish between:

| Concept | Question Answered |
|---|---|
| Authentication | Who is sending the request? |
| Flow input | Which data or object is the flow asked to work on? |
| Authorization | Does the current identity have permission to act on that object? |
| Validation | Does the data satisfy formatting and business rules? |

A valid ID only indicates the identifier could be parsed. It says nothing about whether the user may read, edit, approve, or delete the object.

## 2. IDOR Risk When Loading Objects by ID Alone

Suppose an application has two users, An and Binh. An owns order 1001, and Binh owns order 1002. The order editing flow receives `orderId` and calls the repository:

~~~java
Order order = orderRepository.findById(orderId)
        .orElseThrow(() -> new OrderNotFoundException(orderId));
~~~

If the flow only checks whether the record exists, Binh can submit the URL for order 1001 and view or edit An's data. The UI may not show a link to that order, yet the user can still craft the request directly.

This is an IDOR vulnerability because the application uses a client-controlled object reference without verifying permission on the target object.

Commonly overlooked ID sources:

- IDs in flow launch URLs.
- IDs inside hidden inputs.
- IDs sent in JSON or POST form payloads.
- IDs passed in event parameters.
- IDs forwarded from parent flows to subflows.
- IDs stored in `flowScope` from a prior request.
- IDs derived from client-supplied paths or filenames.

Do not rely on IDs being hard to guess. Sequential IDs, UUIDs, or complex codes never replace authorization checks. A user might obtain an ID from emails, logs, shared links, or another information leak.

## 3. Check Permissions Right at the Business Service

A safe pattern combines the object identifier with the authenticated identity in the query itself. Rather than loading every record first and deciding later whether access is allowed, prefer querying with ownership conditions.

Repository example:

~~~java
public interface OrderRepository extends JpaRepository<Order, Long> {

    Optional<Order> findByIdAndOwnerId(Long id, String ownerId);
}
~~~

The service obtains identity from the server-side security context:

~~~java
@Service
public class OrderAccessService {

    private final OrderRepository orderRepository;

    public OrderAccessService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    public Order loadOwnedOrder(Long orderId) {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null || !authentication.isAuthenticated()
                || authentication instanceof AnonymousAuthenticationToken) {
            throw new AccessDeniedException("Authentication is required");
        }

        String currentUserId = authentication.getName();

        return orderRepository.findByIdAndOwnerId(orderId, currentUserId)
                .orElseThrow(() -> new OrderNotFoundException());
    }
}
~~~

In this example, `currentUserId` comes from `SecurityContextHolder`, not from a client-supplied `ownerId` parameter. The query only returns an order matching both the ID and the current user. When no record satisfies both conditions, the service throws a not-found error.

In real systems, `authentication.getName()` may be a username or subject. Map it to an internal user ID via a component such as `CurrentUserProvider`. Never assume username always equals the user table's primary key.

If access depends on a tenant or organization, include tenant criteria in the query:

~~~java
Optional<Order> findByIdAndTenantIdAndOwnerId(
        Long id,
        Long tenantId,
        String ownerId
);
~~~

For ACLs or project memberships, the service must verify the corresponding permission relationship. Ownership is just one form of authorization; users may also be granted access via roles, groups, organizations, or explicit sharing.

Prefer checking permissions in the service because the same business logic may be called from multiple flows, controllers, APIs, or background tasks. Checking only in a `view-state` leaves other call paths unprotected.

## 4. Safely Loading Objects Inside a Flow

Flows should invoke permission-checking services as soon as inputs arrive and before placing object data into scope or rendering views.

Example:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      id="editOrder">

    <input name="orderId" type="java.lang.Long" />

    <on-start>
        <evaluate expression="orderAccessService.loadOwnedOrder(flowScope.orderId)"
                  result="flowScope.order" />
    </on-start>

    <view-state id="review" view="order/review">
        <transition on="confirm" to="confirmOrder" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <action-state id="confirmOrder">
        <evaluate expression="orderCommandService.confirmOwnedOrder(flowScope.orderId)" />
        <transition to="complete" />
    </action-state>

    <end-state id="complete" view="order/complete" />
    <end-state id="cancelled" view="order/cancelled" />
</flow>
~~~

Here, `on-start` loads the object only after the service verifies permission. If the user does not own the order or lacks access, the service denies access before any view receives data.

However, launch-time checks do not cover the entire flow lifecycle. Permissions can change while the user progresses through steps: the order may be transferred to another owner, a member may be removed from a project, roles may be revoked, or the account may be locked. Thus, sensitive reads and every data modification must be protected inside their respective services.

## 5. Re-Checking Permissions Before Write Operations

A multi-step flow can retain an object in `flowScope` across many requests. If the service only checks permissions during initial loading, a user could resume an old execution after permissions were revoked.

Do not use the object stored in scope directly as proof that the user is still permitted to update it. Upon confirmation, reload the object against the current identity and verify permissions again:

~~~java
@Service
public class OrderCommandService {

    private final OrderRepository orderRepository;
    private final CurrentUserProvider currentUserProvider;

    public OrderCommandService(
            OrderRepository orderRepository,
            CurrentUserProvider currentUserProvider) {
        this.orderRepository = orderRepository;
        this.currentUserProvider = currentUserProvider;
    }

    @Transactional
    public void confirmOwnedOrder(Long orderId) {
        String currentUserId = currentUserProvider.requireUserId();

        Order order = orderRepository.findByIdAndOwnerId(orderId, currentUserId)
                .orElseThrow(() -> new OrderNotFoundException());

        if (order.getStatus() != OrderStatus.PENDING) {
            throw new InvalidOrderStateException();
        }

        order.confirm();
    }
}
~~~

The service re-verifies ownership inside the same business update workflow. It also checks current status to prevent confirming an already completed or canceled order.

In systems with concurrent permission changes, consider transaction isolation, optimistic locking, or suitable locking mechanisms. Checking permissions and updating at two separate points in time can create race conditions if permission grants change in between. Including ownership conditions in update queries or using transactions and version checks narrows that window.

Do not treat `flowScope.order` as the freshest database record. It is execution-retained data that may be stale relative to current business state.

## 6. Never Accept Client-Supplied `ownerId` or `tenantId` as Authority

A common mistake is accepting both the object ID and the owner ID from the client:

~~~text
orderId=1001
ownerId=user-42
~~~

And then querying:

~~~java
orderRepository.findByIdAndOwnerId(orderId, ownerId);
~~~

This is unsafe if `ownerId` comes from the request. A user can alter both values to match another record.

Identity and permission scope must come from the verified server context:

- User ID from the principal or an identity-mapping service.
- Tenant ID from the security context or a verified tenant context.
- Roles and permissions from server-managed authorities/ACLs.
- Object ID can come from flow input, solely to designate which resource to check.

If the application provides an admin feature to access other users' objects, model it explicitly as a separate controlled permission. Never use a client-supplied `ownerId` to implicitly widen access.

## 7. Controlling Form Data and Mass Assignment

Checking object ownership does not eliminate form-binding risks. A form submission can include extra properties the UI never displayed, such as `ownerId`, `tenantId`, `approved`, `role`, or `status`.

If the binder updates the entity directly, a user can tamper with sensitive fields via crafted requests. Use a command object/DTO containing only editable fields and configure binder allowlists where appropriate.

Command example:

~~~java
public class UpdateOrderCommand {

    private String deliveryNote;
    private String contactPhone;

    // getters and setters
}
~~~

The service loads the order with ownership verification and applies only permitted fields:

~~~java
@Transactional
public void updateOwnedOrder(Long orderId, UpdateOrderCommand command) {
    String userId = currentUserProvider.requireUserId();

    Order order = orderRepository.findByIdAndOwnerId(orderId, userId)
            .orElseThrow(() -> new OrderNotFoundException());

    order.updateDeliveryDetails(
            command.getDeliveryNote(),
            command.getContactPhone()
    );
}
~~~

Properties such as `ownerId`, `tenantId`, `createdBy`, `approved`, or payment status should never be bound directly from ordinary forms. Privileged changes must pass through dedicated use cases with role and business-rule checks.

## 8. Ownership When Calling Subflows

A subflow may receive an object ID from a parent flow. The fact that the parent flow loaded or checked an object does not exempt the subflow from permission checks.

Example parent flow passing an order ID:

~~~xml
<subflow-state id="editDelivery"
               subflow="delivery/edit">
    <input name="orderId" value="flowScope.orderId" />
    <transition on="updated" to="review" />
    <transition on="cancelled" to="review" />
</subflow-state>
~~~

The subflow declares its input and loads the object itself via the service:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      id="delivery/edit">

    <input name="orderId" type="java.lang.Long" />

    <on-start>
        <evaluate expression="orderAccessService.loadOwnedOrder(flowScope.orderId)"
                  result="flowScope.order" />
    </on-start>

    <view-state id="deliveryDetails" view="delivery/edit">
        <transition on="save" to="saveDelivery" />
    </view-state>
</flow>
~~~

This example illustrates passing inputs and verifying at the subflow boundary. Flow names, input/output mappings, and scope expressions must match your application's flow definitions.

Subflows should treat inputs as untrusted data, even when arriving from a parent flow. This protects the subflow if it is later invoked from another flow or reused in a journey with a different permission policy.

If a subflow performs only part of a business process, the subflow's service must still verify permissions on the specific object and action. Avoid passing an entire loaded entity from the parent flow when only an ID and minimal input values are needed.

## 9. Responding When the User Lacks Permission

When an ID does not exist, does not belong to the user, or the user lacks permission, the application must respond safely and consistently.

Key principles:

- Never render object data before verifying permissions.
- Never reveal owner names, tenants, or hints confirming a record exists under another owner.
- A uniform 404 response can be used for both non-existent and unauthorized records, depending on product policy.
- For unauthenticated users, require login or return 401 per application mechanics.
- For authenticated users lacking permission, respond with 403 or 404 per resource-enumeration policy.
- Never include stack traces, SQL, internal IDs, or principal details in error messages.
- Log security events server-side with sufficient detail for investigation without recording sensitive payloads.

You can define an error path in the flow or handle exceptions centrally at the web layer. Either way, prevent the flow from continuing to review or confirmation states after the service denies access.

Never return a dummy empty object to avoid errors. Doing so can cause downstream views or actions to operate on invalid state and obscure bugs.

## 10. Testing Ownership from Flow Inputs

Tests must cover both valid access paths and scenarios where users attempt to tamper with IDs.

| Scenario | Expected Result |
|---|---|
| Owner opens flow with their own ID | Object loads and proceeds to permitted view |
| Another user submits that ID | Denied; receives no object data |
| ID does not exist | Returns not-found response per policy |
| Unauthenticated | Object is not loaded |
| Client sends forged `ownerId` | Value does not affect the identity used for permission checks |
| Client alters ID in URL or form | Service checks permission on new ID and denies if outside scope |
| Permission revoked while flow is open | Next action re-checks and denies |
| Subflow receives ID from parent flow | Subflow runs its own permission check |
| Form submits extra `ownerId` or `approved` fields | Fields outside allowlist cannot modify data |
| Two concurrent update requests | Versioning/transactions and business rules prevent bad or duplicate updates |

A service unit test can verify the query only returns objects belonging to the current user:

~~~java
@Test
void rejectsOrderOwnedByAnotherUser() {
    when(currentUserProvider.requireUserId()).thenReturn("user-10");
    when(orderRepository.findByIdAndOwnerId(1001L, "user-10"))
            .thenReturn(Optional.empty());

    assertThrows(
        OrderNotFoundException.class,
        () -> orderAccessService.loadOwnedOrder(1001L)
    );
}
~~~

Beyond unit tests, write flow integration tests sending real requests to the flow launch URL, altering input IDs, and confirming the flow does not render unauthorized data. Testing subflows independently is also crucial because a parent flow might be secured while the subflow remains reachable via another path.

Do not test merely by checking hidden links in the UI. Send direct requests with another user's ID, tamper with hidden fields, invoke events at deep states, and resume old executions after permissions have been revoked.

## 11. Checklist for Protecting Objects from Flow Inputs

Before releasing a flow into use, review:

- [ ] Identify every flow input that can reference a business object or resource.
- [ ] Treat IDs from URLs, forms, events, and subflows as untrusted data.
- [ ] Obtain user identity from the server-side security context.
- [ ] Never use client-supplied `ownerId` or `tenantId` as authorization basis.
- [ ] Query objects with owner, tenant, or ACL conditions.
- [ ] Verify permissions before rendering sensitive data.
- [ ] Re-verify permissions in every service performing write operations.
- [ ] Use DTOs/commands and allowlists for form binding.
- [ ] Protect each subflow at its own business boundary.
- [ ] Handle 401/403/404 and exceptions without leaking information.
- [ ] Test IDOR, revoked permissions, multiple tabs, and concurrent requests.
- [ ] Record appropriate audit logs for sensitive operations.

Verifying object ownership from flow inputs is part of resource-level authorization. Flow inputs identify which object to process, while secured services must verify that the current user is permitted to perform the specific action on that object. By checking permissions at load time, re-checking before writes, and guarding subflow boundaries, Spring Web Flow can prevent cross-user data access even when clients alter IDs or bypass the UI.
