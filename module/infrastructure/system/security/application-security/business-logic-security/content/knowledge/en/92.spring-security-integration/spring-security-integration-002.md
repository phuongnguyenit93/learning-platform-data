# Method security for commands

In the **Spring Security Integration** chapter, method security places an authorization gate directly on the method executing business logic. For a command such as approving an order, refunding a payment, or changing a price, the protection goal is: **only an authorized subject can produce a valid state transition on the right object**.

This lesson belongs to business logic security: preventing approval bypass, unauthorized data modification, and duplicate command execution. The running example is a purchase order approval command in a multi-tenant system. Each tenant is an organization with its own data and users.

After this lesson, you should be able to explain:

- Why URL and role checks are insufficient to protect commands.
- How to combine `@PreAuthorize` with object-level authorization and business invariants.
- Why state checks must be bound to transactions and concurrency control.
- How to test denied cases, proxy-bypassing calls, and repeated requests.

## 1. Commands must be protected by business intent

A **Command** is a request to perform an action that can change state: `ApproveOrder`, `CancelOrder`, `RefundPayment`. Commands differ from read-only queries.

An API like the following expresses intent clearly:

```http
POST /orders/7e386da1-1264-436b-aedf-c6e9d63f24a2/approve
Content-Type: application/json

{
  "expectedVersion": 7
}
```

The server takes the order ID from the path, the expected version from the body, and the identity from the authentication context. The client must not decide `approvedBy`, `tenantId`, `newStatus`, or the final price in an approval command.

If you use a generic DTO containing every entity field and copy it straight to the database, a caller could try sending:

```json
{
  "status": "APPROVED",
  "approvedBy": "another-user",
  "tenantId": "another-tenant",
  "totalAmount": 1
}
```

This is a mass assignment risk: permission to update one field inadvertently becomes permission to update the entire object. The proper defense is narrow commands containing only the data genuinely needed for the action, paired with server-enforced rules. Rejecting unknown JSON fields at the API layer is an extra layer of defense; safety must still come from not binding sensitive fields into write behavior.

Hiding the "Approve" button in the UI only improves user experience. A user can still craft an HTTP request or invoke another entry point in the system.

## 2. Write invariants before choosing annotations

Suppose the workflow has the following states:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: submit
    PENDING_APPROVAL --> APPROVED: approve
    PENDING_APPROVAL --> REJECTED: reject
    PENDING_APPROVAL --> CANCELLED: cancel
```

Each arrow is a distinct behavior requiring an appropriate command and policy. A generic "update any status" endpoint erases the boundaries between these behaviors.

For `ApproveOrder`, define the invariants:

| Condition | Reason | Where enforced in the example |
|---|---|---|
| Holds `order:approve` authority | Distinguish order creators from approvers | Method security |
| Order belongs to authenticated tenant | Prevent cross-organization actions via ID tampering | Tenant-scoped query |
| Approver differs from creator | Enforce the two-person rule | Domain behavior |
| Order is in `PENDING_APPROVAL` | Prevent skipping submit or approving cancelled orders | Domain behavior |
| Version matches the version the user reviewed | Prevent approving based on stale data | Version comparison inside transaction |
| Two concurrent commands cannot both complete an approval | Prevent race conditions and duplicate effects | Locking, versioning, and deduplication protocol |

All of these conditions cannot be inferred from a role such as `MANAGER`. Someone with a manager role can still access the wrong tenant, self-approve their own order, or approve a cancelled order.

If the business adds amount limits, compliance status, or department ownership rules, make them explicit rules. The example in this lesson does not implement those additional conditions.

## 3. Place the permission gate at the application service

A processing flow should follow this structure:

```mermaid
flowchart TD
    A["HTTP / internal adapter"] --> B["Spring proxy: check command permission"]
    B --> C["Transaction: load object by tenant and lock"]
    C --> D["Check object permission, version, and state"]
    D --> E["Transition state"]
    E --> F["Commit"]
    B -->|Denied| X["Do not run command body"]
    D -->|Denied| Y["Throw exception and rollback"]
```

The controller validates request format and calls the application service. The service orchestrates a complete business action; the domain holds the object invariants.

Protecting the service applies the same rules across multiple adapters, provided calls go through the Spring proxy and carry an appropriate authentication context. Avoid adding an unprotected `internalApprove` public method and letting controllers, batches, and consumers call it freely.

Request security is still required for endpoints, login mechanisms, and protections such as CSRF where appropriate for the authentication model. Method security adds a boundary at the business layer. Spring Boot Security starter does not automatically enable method security. [Source: Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html).

### Enabling method security

The examples use Java 17+, a synchronous Servlet application, Spring Security with `@EnableMethodSecurity`, and JPA using the `jakarta.persistence` package. Select compatible Spring versions from the application's dependency BOM; do not mix arbitrary latest versions.

```java
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableMethodSecurity
@EnableTransactionManagement
public class CommandSecurityConfig {

    @Bean
    Clock commandClock() {
        return Clock.systemUTC();
    }
}
```

This configuration assumes the application already has a datasource, JPA, and a transaction manager. `@EnableTransactionManagement` enables annotation-driven transaction handling; it does not create database connections. [Source: Spring Framework — Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

`@EnableMethodSecurity` enables pre/post annotations by default. `@Secured` and JSR-250 annotations such as `@RolesAllowed` have separate enablement options; never see an annotation in code and assume it is active. [Source: EnableMethodSecurity API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/method/configuration/EnableMethodSecurity.html).

### Expressing actions with authorities

```java
@PreAuthorize("hasAuthority('order:approve')")
```

This authority expresses order approval permission. `hasRole('MANAGER')` checks for a `ROLE_` prefix by default, whereas `hasAuthority` checks the granted authority name as-is. If the application customizes prefixes or authority mapping, verify the actual configuration. [Source: SecurityExpressionRoot API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/access/expression/SecurityExpressionRoot.html).

A useful convention is splitting permissions into `order:create`, `order:submit`, `order:approve`, and `order:cancel`. Which permissions are granted to a role belongs to the provisioning policy; each command simply checks its own action.

If a permission is revoked while a session or token still holds the old authority, annotations will not automatically detect that change. For immediate revocation requirements, design an additional live-permission check or session/token invalidation mechanism appropriate to the authentication model.

## 4. Separate command data from actor identity

The Java types below are presented in pieces; when implementing, place each public type in its own file. The example focuses on the approval flow, not an entire CRUD application.

### Commands carry only allowed inputs

```java
import java.util.Objects;
import java.util.UUID;

public record ApproveOrderCommand(UUID orderId, long expectedVersion) {
    public ApproveOrderCommand {
        Objects.requireNonNull(orderId, "orderId");
        if (expectedVersion < 0) {
            throw new IllegalArgumentException("expectedVersion must be non-negative");
        }
    }
}
```

`expectedVersion` is a precondition from the client, not unconditionally trusted data. The server always compares it against the stored version. Someone guessing the right version must still pass authority, tenant, creator, and state checks.

If using Bean Validation on HTTP DTOs, remember that service calls from other adapters also require valid inputs. The command constructor here enforces basic structural invariants at every entry point.

### Principal must come from trusted authentication

```java
import java.security.Principal;
import java.util.Objects;
import java.util.UUID;

public record AppPrincipal(UUID userId, UUID tenantId) implements Principal {
    public AppPrincipal {
        Objects.requireNonNull(userId, "userId");
        Objects.requireNonNull(tenantId, "tenantId");
    }

    @Override
    public String getName() {
        return userId.toString();
    }
}
```

In this design, the authentication layer constructs `AppPrincipal` only after verifying the user and tenant membership. When allowing tenant selection via a header, the server must verify the user actually belongs to that tenant before building the principal. Merely copying a header or body field into the principal breaks the security assumptions of the example.

```java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;

@Component
public class CurrentActor {

    public AppPrincipal require() {
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null
                || !authentication.isAuthenticated()
                || !(authentication.getPrincipal() instanceof AppPrincipal actor)) {
            throw new AccessDeniedException("Trusted actor is required");
        }

        return actor;
    }
}
```

Spring Security stores `Authentication` in `SecurityContext`; the principal type depends on the authentication mechanism. `AppPrincipal` here is an application convention, not the default type across all configurations. If using a JWT Resource Server or `UserDetails`, provide an adapter mapping the verified identity into the appropriate actor model. [Source: Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html).

Do not accept an `actorId` parameter from the request and use it to decide the approver. Do not use mutable display usernames or emails as business keys when stable IDs exist.

## 5. Keep state transitions inside domain behavior

To distinguish permission denials from business conflicts, the example uses an exception with an explicit reason:

```java
public class ApprovalRuleViolation extends RuntimeException {

    public enum Reason {
        SELF_APPROVAL_FORBIDDEN,
        STALE_VERSION,
        INVALID_STATE
    }

    private final Reason reason;

    public ApprovalRuleViolation(Reason reason) {
        super(reason.name());
        this.reason = reason;
    }

    public Reason reason() {
        return reason;
    }
}
```

The entity exposes only the fields and behaviors needed for approval. Creation, content edits, and submission must have their own rules; do not expose arbitrary status setters in their place.

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    public enum Status {
        DRAFT, PENDING_APPROVAL, APPROVED, REJECTED, CANCELLED
    }

    @Id
    private UUID id;

    @Column(nullable = false, updatable = false)
    private UUID tenantId;

    @Column(nullable = false, updatable = false)
    private UUID createdBy;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private Status status;

    @Version
    private long version;

    private UUID approvedBy;
    private Instant approvedAt;

    protected PurchaseOrder() {
    }

    public void approve(UUID actorId, long expectedVersion, Instant now) {
        if (createdBy.equals(actorId)) {
            throw new ApprovalRuleViolation(
                    ApprovalRuleViolation.Reason.SELF_APPROVAL_FORBIDDEN);
        }
        if (version != expectedVersion) {
            throw new ApprovalRuleViolation(
                    ApprovalRuleViolation.Reason.STALE_VERSION);
        }
        if (status != Status.PENDING_APPROVAL) {
            throw new ApprovalRuleViolation(
                    ApprovalRuleViolation.Reason.INVALID_STATE);
        }

        status = Status.APPROVED;
        approvedBy = actorId;
        approvedAt = now;
    }

    public UUID getId() {
        return id;
    }

    public Status getStatus() {
        return status;
    }
}
```

The `approve` behavior receives the actor resolved by the application service. It does not check `order:approve` itself; that responsibility sits at the command boundary. Conversely, checking only the authority cannot replace the checks inside `approve`.

In a real system, if changing the amount after approval would invalidate the approval, edit behavior must forbid it or move the order back through re-approval. Protecting `approve` while leaving an `updateOrder` that overwrites status or amount still breaks the invariant.

## 6. Load the right object and execute within one transaction

### Repository must enforce the tenant condition

```java
import jakarta.persistence.LockModeType;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository extends JpaRepository<PurchaseOrder, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("""
        select o
        from PurchaseOrder o
        where o.id = :orderId
          and o.tenantId = :tenantId
        """)
    Optional<PurchaseOrder> findForApproval(
            @Param("orderId") UUID orderId,
            @Param("tenantId") UUID tenantId);
}
```

Spring Data JPA supports setting a lock mode on query methods with `@Lock`. The example chooses `PESSIMISTIC_WRITE` and calls the query inside an active transaction. [Source: Spring Data JPA — Locking](https://docs.spring.io/spring-data/jpa/reference/jpa/locking.html).

The tenant condition is inside the query, so a valid ID belonging to another tenant returns no object. This is one defense against unauthorized cross-object access, commonly referred to as IDOR or BOLA.

Unpredictable UUIDs only reduce random guessing. They are not proof that the caller has permission on the object.

### Application service as the command boundary

```java
import java.util.UUID;

public record ApprovalResult(UUID orderId, PurchaseOrder.Status status) {
}
```

```java
public class OrderNotAccessibleException extends RuntimeException {
    public OrderNotAccessibleException() {
        super("Order is not accessible");
    }
}
```

```java
import java.time.Clock;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ApproveOrderHandler {

    private final OrderRepository orders;
    private final CurrentActor currentActor;
    private final Clock clock;

    public ApproveOrderHandler(
            OrderRepository orders,
            CurrentActor currentActor,
            Clock clock) {
        this.orders = orders;
        this.currentActor = currentActor;
        this.clock = clock;
    }

    @PreAuthorize("hasAuthority('order:approve')")
    @Transactional
    public ApprovalResult handle(ApproveOrderCommand command) {
        AppPrincipal actor = currentActor.require();

        PurchaseOrder order = orders.findForApproval(
                        command.orderId(), actor.tenantId())
                .orElseThrow(OrderNotAccessibleException::new);

        order.approve(
                actor.userId(), command.expectedVersion(), clock.instant());

        return new ApprovalResult(order.getId(), order.getStatus());
    }
}
```

Loading the object, checking invariants, and changing state occur inside the same transaction. Because the entity is loaded into the persistence context, changes are written by JPA at flush/commit; an explicit `save` is not needed just to mark a managed entity.

Here the result returns only ID and status. If returning the new version, account for when JPA updates `@Version`; do not read the pre-flush version and advertise it as the post-write version.

This handler does not yet include an idempotency store, audit store, or outbox. Those are covered in Section 10; if you promise deduplication or reliable event emission, you must implement them rather than just adding annotations.

### Which race conditions does locking solve?

Consider two transactions trying to approve the same order concurrently:

| Step | Transaction A | Transaction B |
|---|---|---|
| 1 | Locks and reads pending order | Waits to acquire lock on the same order |
| 2 | Checks and transitions to `APPROVED` | Cannot modify the order yet |
| 3 | Commits | Proceeds after lock release |
| 4 | Done | Sees updated data or receives conflict error per DB/isolation; cannot approve a second time |

This is the design reasoning for a locked write path, not a guarantee that every database throws the exact same exception. Timeouts, deadlocks, and isolation levels must be tested against the target database.

`@Version` helps detect stale-version writes across JPA update paths that respect versioning. If choosing optimistic locking instead of pessimistic locking, handle conflicts at flush/commit; do not assume reading and comparing versions in Java is atomic.

Locking one order does not automatically protect a quota shared across multiple orders. For a rule such as "total approved amount today must not exceed budget", also protect the budget record, use conditional updates, or apply an appropriate concurrency mechanism for that entire invariant. Other SQL/bulk update paths must follow the same rules.

## 7. Object permissions in SpEL: use within their limits

You can reference a policy bean in an expression to check object-level permission:

```java
@PreAuthorize("""
    hasAuthority('order:approve')
    and @approvalScope.mayAccess(authentication, #cmd.orderId())
    """)
```

This is a design variant. `approvalScope` must be a real application bean; `mayAccess` returns a decision based on the verified identity and object access rules. It should only read data, without mutating state or emitting events.

When referencing `#cmd`, the method needs parameter names discoverable by Spring. You can enable Java parameter name metadata via `-parameters` or use Spring Security's `@P("cmd")` on the parameter. Do not let expressions depend on parameter names that the build does not preserve. [Source: P API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/parameters/P.html).

Example parameter name declaration:

```java
public interface ScopedApprovalCommands {

    @org.springframework.security.access.prepost.PreAuthorize("""
        hasAuthority('order:approve')
        and @approvalScope.mayAccess(authentication, #cmd.orderId())
        """)
    ApprovalResult handle(
            @org.springframework.security.core.parameters.P("cmd")
            ApproveOrderCommand command);
}
```

This interface illustrates the signature for the policy-bean variant, not a required component of `ApproveOrderHandler` in Section 6.

**A pre-invocation check result does not lock business state.** If the policy reads a pending order, and another transaction cancels the order before the handler writes, the fact that the policy once returned `true` is no longer sufficient. The handler must still load and check invariants on data protected by the transaction and concurrency mechanism.

In the main example, the tenant check is in the query and the non-self-approval rule is in the domain. There is no need to add an identical SpEL query just to pile on annotations. Policy beans are more useful for ACLs, assignment scopes, or reusable custom authorization rules.

If object permissions can also change concurrently and require immediate effect, design consistency between permission data and write transactions. Moving a query into the transaction without proper locking, versioning, or conditional updates can still leave a race window.

## 8. Call paths where annotations fail to protect commands

In standard proxy mode, calls must pass through the proxy. Calling another method on `this` does not trigger a new method security check. Instantiating a service with `new` does not create a Spring proxy either. With subclass-based proxies, `final` and `private` methods are not advised like an overridable public method. [Source: Spring Framework — Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html).

An easily overlooked mistake:

```java
@Service
public class UnsafeApprovalFacade {

    public void approveFromImport(ApproveOrderCommand command) {
        this.approve(command);
    }

    @PreAuthorize("hasAuthority('order:approve')")
    public void approve(ApproveOrderCommand command) {
        writeApproval(command);
    }

    private void writeApproval(ApproveOrderCommand command) {
        // Illustrates where data can be written after bypassing the permission gate.
    }
}
```

`approveFromImport` is unprotected and calls `approve` internally; the annotation on `approve` cannot intercept this call path in proxy mode.

A cleaner structure is having the import adapter invoke an injected `ApproveOrderHandler` bean. When coordinating multiple commands, put the orchestration in a separate bean and allow it to call only protected command boundaries.

Additional points to watch:

- A new public method on a service is not automatically protected just because older methods have annotations.
- When placing the same annotation type at both class and method levels, method-level configuration can override class-level configuration. Do not assume conditions are always combined. [Source: Method Security — declaring annotations at class/interface level](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html#_declaring_annotations_at_the_class_or_interface_level).
- Domain invariants catch some violations even when called from other paths, but they do not compensate for skipping authority checks at the application boundary.
- If intentionally using AspectJ weaving instead of proxies, interception semantics differ; test against the deployed mode.

## 9. Do not use post-execution checks to protect writes

`@PostAuthorize` evaluates its expression after the method has already run. [Source: PostAuthorize API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/access/prepost/PostAuthorize.html).

For commands, a "write first, check permissions on the result afterward" design easily leads to situations where the caller receives an error yet data or external effects have already occurred. Database commit also depends on the ordering of transaction and authorization advice; annotation order in source code does not determine advice order.

Transaction advice has its own order attribute, defaulting to `Ordered.LOWEST_PRECEDENCE`. Do not infer that a post-check executes inside the transaction merely because both annotations appear on the same method. [Source: Using @Transactional — configuring advice](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

The right approach for approval flows is checking permissions before running the command and checking state before transitioning state inside the transaction. Sending emails, calling payment APIs, or publishing messages directly is not automatically undone just because a database transaction rolls back.

Under default transaction configuration, `RuntimeException` and `Error` trigger rollback; checked exceptions require explicit rollback rules to roll back. Do not catch business errors inside the handler and return a "failure" result after mutating entities while allowing the transaction to commit. [Source: Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html).

For the exceptions in the example:

| Situation | Suggested HTTP mapping at the adapter |
|---|---|
| Missing permission to invoke command | `403 Forbidden` for an authenticated user |
| `OrderNotAccessibleException` | Generic `404 Not Found` for non-existent/cross-tenant |
| `SELF_APPROVAL_FORBIDDEN` | `403 Forbidden` |
| `STALE_VERSION` or `INVALID_STATE` | `409 Conflict` |

This is a suggested API contract; Spring does not automatically map these custom exceptions. Adapters must implement consistent error handling. Unauthenticated cases also depend on the application's entry point; do not collapse every error into the same status code.

## 10. Authorization, idempotency, and side effects are three separate responsibilities

An authorized user may double-click, retry after a connection drop, or intentionally submit duplicate commands in bulk. `@PreAuthorize` may allow all of those calls because the identity and authority are valid.

The flow in Section 6 prevents transitioning twice from `PENDING_APPROVAL` to `APPROVED`: the second call encounters an invalid version or state. However, it does not yet provide the idempotency experience of returning the first success result when the initial response was lost.

An idempotency design for commands can use:

- A client-supplied key scoped to tenant, actor, and command type.
- A canonical payload hash covering the object ID and all business-meaningful parameters.
- A database unique constraint guarding key acquisition.
- Command result, business changes, and outbox record completed in the same transaction when residing in the same database.

Example key scope:

```text
UNIQUE (tenant_id, actor_id, command_type, idempotency_key)
```

This is a design choice for the example. If business rules require sharing keys across multiple actors for one task, define a different scope and result-viewing policy rather than simply dropping `actor_id`.

Conceptual processing flow:

```text
1. Authenticate and check permission to invoke the command.
2. Resolve actor/tenant; validate inputs and idempotency key scope.
3. Inside the transaction, claim the key atomically using a unique constraint.
4. If the key is already completed:
   - Verify the payload hash.
   - Re-check current read access to the result/object.
   - Return the stored result if permitted.
5. If this is a new execution:
   - Load and protect the object by tenant.
   - Check object permission, version, and state.
   - Transition state; write success audit/outbox/idempotency result.
6. Commit before publishing success.
```

Do not re-run the "must be pending approval" check as a condition for replaying an already-completed command: an approved order is the normal result of the first run. Replay must check that the caller is still permitted to read/receive the result; state-transition invariants apply to new executions.

Same key with a different payload must be rejected per the API contract, such as `409`. Different keys on the same order must also fail the state invariant.

Do not use "check if key exists then insert" without an atomic constraint. If an insert hits a unique constraint and fails the transaction, handle it at an appropriate transaction boundary; do not assume you can catch the exception and continue using a transaction already marked rollback-only.

In a single-transaction model, an uncommitted key row can cause competing requests to block or fail depending on the database. If you choose to commit an `IN_PROGRESS` status separately, you must also design leases, timeouts, and recovery. That is a different protocol, not automatically provided by a key table.

An outbox records event-publishing intent alongside data changes in one commit. The outbox relay worker can still deliver messages more than once; receivers must deduplicate by event ID or business key. Do not claim this guarantees "exactly once" across all external systems.

## 11. Batches and background jobs must preserve permission boundaries

### Batch commands

For `ApproveOrders`, the coarse-grained `order:approve` authority is not enough. Each ID must be checked for tenant, creator, and state. Do not silently filter out unauthorized IDs and perform partial updates while the client believes everything succeeded.

Choose one of two explicit contracts:

| Contract | Interpretation |
|---|---|
| All-or-nothing | Commit the whole batch only if every object is valid |
| Per-item results | Each object has an explicit result and defined transaction/idempotency boundary |

With multiple locks, use a consistent locking order to reduce deadlocks. Deduplicating IDs and bounding batch sizes also avoid repeated effects or long lock holds. Do not return details about cross-tenant objects in error responses.

### Async, schedulers, and consumers

Security contexts are thread-bound by default; switching threads requires explicit context propagation. Spring Security provides wrappers/executors such as `DelegatingSecurityContextRunnable` and `DelegatingSecurityContextAsyncTaskExecutor`. [Source: Spring Security — Concurrency Support](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html).

Propagating context to a thread does not by itself answer "should permissions be evaluated at submission time or at later execution time?" For delayed commands, define that policy explicitly.

A consumer receiving a message with `actorId` does not mean that actor is authenticated. You must verify message origin and authorization context, or use an explicitly authorized service identity. When using a service identity, still enforce tenant, state, and business conditions; do not grant an all-powerful identity just to bypass missing-context errors.

## 12. Tests must prove both rejection and zero side effects

A unit test instantiating the service via `new ApproveOrderHandler(...)` can verify body logic, but does not test the method security interceptor.

Use tests with a Spring context and call injected beans to verify the permission gate. `spring-security-test` supports `@WithMockUser`; `authorities` lets you declare specific authorities. This annotation's default principal is not the example's custom `AppPrincipal`. [Source: Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html).

### Minimal test example for blocking before entering the handler

The snippet below uses JUnit Jupiter, Mockito, Spring Test, and Spring Security Test. The domain types are those shown above; their imports depend on the actual package.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.reset;
import static org.mockito.Mockito.verifyNoInteractions;

import java.time.Clock;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(MethodCommandSecurityTest.Config.class)
class MethodCommandSecurityTest {

    @Configuration
    @EnableMethodSecurity
    static class Config {
        @Bean
        OrderRepository orders() {
            return mock(OrderRepository.class);
        }

        @Bean
        CurrentActor currentActor() {
            return mock(CurrentActor.class);
        }

        @Bean
        ApproveOrderHandler handler(
                OrderRepository orders, CurrentActor currentActor) {
            return new ApproveOrderHandler(
                    orders, currentActor, Clock.systemUTC());
        }
    }

    @Autowired
    ApproveOrderHandler handler;

    @Autowired
    OrderRepository orders;

    @Autowired
    CurrentActor currentActor;

    @BeforeEach
    void resetCollaborators() {
        reset(orders, currentActor);
    }

    @Test
    @WithMockUser(authorities = "order:view")
    void missingApproveAuthorityStopsBeforeHandlerBody() {
        ApproveOrderCommand command =
                new ApproveOrderCommand(UUID.randomUUID(), 0);

        assertThrows(AccessDeniedException.class,
                () -> handler.handle(command));

        verifyNoInteractions(orders, currentActor);
    }
}
```

This test intentionally enables only method security and mocks repositories. It proves an unauthorized caller never reaches actor resolution or order querying; it does not prove transactions, database locking, or principal mapping work.

### Scenario matrix required for implementation

| Scenario | Expected behavior to verify |
|---|---|
| Authorized, matching tenant, approver differs from creator, valid state/version | Approval succeeds, persists correct actor and timestamp |
| Only `order:view` | Blocked before handler body, no data written |
| No authentication context | Denied per configuration, creates no effects |
| Authorized but ID belongs to another tenant | Cross-tenant object is not loaded, no data modified |
| Authorized but self-approving | Fails with `SELF_APPROVAL_FORBIDDEN`, data remains unchanged |
| Order is `DRAFT`, cancelled, or already approved | State/version error, no additional approval recorded |
| Client sends stale version | Conflict, does not approve content the user did not review |
| Extra price, tenant, or approver sent in payload | Those fields do not influence command effects |
| Two concurrent approval transactions | At most one valid transition commits |
| Same idempotency key and payload | Returns stored result subject to current permissions, does not re-execute |
| Same key with different payload | Denied, stored result not misused |
| Import adapter or scheduler invokes command | Still passes through protected boundary |
| Success event emission | Event/outbox and business changes respect the designed commit boundary |

The idempotency and outbox rows apply only after implementing the corresponding extensions. Do not assume the minimal handler example satisfies them.

Concurrency tests require two independent transactions and a database reflecting the deployment environment. Do not share one `EntityManager` across threads. After both calls finish, inspect committed data from a fresh transaction, along with audit/outbox row counts if applicable. Seeing one request return `409` is not enough to prove that request caused no side effects.

Beyond service tests, test HTTP adapters and real authentication configuration to confirm requests cannot pick actor/tenant, JSON fields are handled properly, and errors map according to the API contract.

## 13. Audit and investigability

A success record should be enough to answer: who executed, on which tenant, which command, which object, transitioning from which state to which state, when, and under which request/correlation ID.

For denials, record structured reasons such as `MISSING_AUTHORITY`, `SELF_APPROVAL_FORBIDDEN`, `STALE_VERSION`, or `INVALID_STATE`. Do not return all those details to the client if doing so discloses out-of-scope data.

Success audits must be consistent with business commits, e.g., written in the same transaction or via outbox. Denial audits require an appropriate mechanism so traces are not lost just because the business transaction rolls back. At the same time, never let logging failures turn a denial into an allowance.

Do not log access tokens, cookies, credentials, or full sensitive payloads. Investigation IDs and reasons must follow the system's retention and log-access policies.

## 14. Checklist before shipping a new command

Before putting a command into production, verify:

- Business intent and client-submitted fields are strictly constrained.
- Explicit action authority exists and method security is enabled.
- Actual call paths pass through the protected Spring bean/proxy.
- Actor and tenant come from a verified authentication source.
- Objects are loaded strictly within the authorized tenant/access scope.
- Object permissions and state transitions are verified before write effects.
- Transactions and concurrency mechanisms protect all data participating in the invariants.
- Duplicate requests, side effects, and batches have explicit handling contracts.
- Denial tests verify unchanged data alongside success tests.
- Audits and error handling enable investigation without leaking information.

A well-protected command combines **action permission, object permission, valid state, and write consistency**. Annotations are the control gate of that flow; business invariants decide whether the action is valid at execution time.
