# Transaction authorization checks in Spring Security

Someone holding the `order:confirm` authority is not necessarily permitted to confirm every order. An order may belong to another tenant, not yet be approved, have had its price modified after approval, or already have an ongoing payment operation. If the system only checks roles at the controller and then writes data in a different transaction, it can still execute an operation with improper authorization or violate business rules.

In the **Spring Security Integration** chapter of the Business Logic Security module, transaction authorization checks are checks that allow a **specific business intent** to be accepted for execution, based on the actor, target object, data revision, approval, state, and existing obligations. Spring Security provides authentication and invocation control points; the application must bind them to consistent data boundaries and business invariants.

The examples in this lesson use the **Servlet stack, Spring AOP in proxy mode, and Jakarta Persistence/JPA**. The Java snippets are skeleton code illustrating structural organization; constructors, entity mappings, auxiliary repositories, exception mappings, and domain helpers are omitted or described by contract. They are not standalone copy-and-run applications, and they do not describe WebFlux reactive transactions.

## 1. Distinguishing functional permissions from intent execution permissions

### 1.1. Three checking layers with distinct responsibilities

| Layer | Question | Example |
|---|---|---|
| Request/endpoint authorization | Is the caller allowed to invoke this kind of function? | The order confirmation API requires appropriate authentication |
| Method authorization | Does the service invocation satisfy the declared authorization condition? | `@PreAuthorize("hasAuthority('order:confirm')")` |
| Checks within the business transaction | Given the current authoritative data, is this intent allowed to execute? | Correct owner/tenant, approval matches the revision, order is still APPROVED, no competing operation exists |

No single layer replaces all the others. Filter-level checks do not cover every call coming from jobs or other services; authority checks do not inherently know whether the price has been approved or whether a reservation already exists.

### 1.2. Two meanings of “transaction” that must be separated

- **Business transaction:** confirming an order, issuing a refund, or disbursing funds; this may span multiple steps and systems.
- **Database transaction:** the commit/rollback unit of the data changes that actually participate in that transaction.

`@Transactional` manages the transaction boundary according to the configured Spring infrastructure. It does not determine who is authorized, does not turn a payment call into a rollbackable change, and does not guarantee invariants when multiple requests run concurrently.

### 1.3. Decisions must be bound to the data that will be written

```text
Insufficient:
    read order -> check owner/approval -> data changes -> write based on stale snapshot

Must prove:
    read authoritative data under a consistent mechanism
    check permissions + approval + state + existing obligations
    accept the valid state/intent transition with an appropriate concurrency mechanism
    commit local changes that must move together
```

Wrapping code in a transaction solves only part of the problem. Isolation, locking, conditional updates, and how other threads update data determine whether the checks remain valid at the acceptance boundary.

## 2. Running fixture: confirming an approved order

The fixture uses string identifiers such as ORD-A and T1:

- Order ORD-A belongs to tenant T1, with owner A.
- A holds the `order:confirm` authority in an authentication established and trusted by the system.
- The order has `contentRevision=7`, status APPROVED, and a valid approval for revision 7.
- The approver is distinct from the maker/owner per the fixture's policy; the approval has a server-checked expiration time.
- The accepted authoritative total is 195,000 VND; the client cannot pass a price to override it.
- Each order in the sample flow has at most one confirmation operation; payment and retries are tied to that operation.
- The system reserves inventory and emits PaymentRequested via an outbox after accepting the intent.

Key invariants:

```text
TA-01: Only an actor with both functional permission and permission on the exact order/tenant is accepted.
TA-02: A new intent must use approved content, at the exact revision, and while still valid.
TA-03: The state machine cannot be bypassed by modifying requests or taking an alternate call path.
TA-04: Operation, reservation, order state, idempotency, and outbox are locally consistent.
TA-05: Replay must not create a second operation or a second payment effect.
TA-06: Timeout must not be interpreted as a guaranteed absence of external effect.
```

If the system allows multiple confirmations across cancel/recreate cycles, an additional business cycle/obligation ID and corresponding constraints must be defined. Do not apply the fixture's uniqueness directly to business flows with a different lifecycle.

## 3. Enabling method security and keeping a trusted actor source

### 3.1. Minimal example configuration

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableMethodSecurity
@EnableTransactionManagement
class ApplicationMethodConfiguration {
}
```

The application also needs appropriate authentication/request security, JPA/DataSource, and transaction manager configuration. In a Spring Boot application, part of the transaction infrastructure may already be provided by auto-configuration; verify the actual configuration rather than creating multiple transaction managers where it is unclear which bean is used.

[Spring Security Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html) describes enabling `@EnableMethodSecurity` and notes that Spring Boot's security starter does not enable method authorization automatically. Having annotations in source code does not prove the advice ran.

### 3.2. Resolving the actor from authentication, not from the request body

```java
record AppPrincipal(String subjectId, String activeTenantId) {}
record Actor(String subjectId, String tenantId) {}

@Component
class ActorResolver {
    Actor requireCurrentActor() {
        var authentication = SecurityContextHolder.getContext()
            .getAuthentication();

        if (authentication == null
                || !authentication.isAuthenticated()
                || !(authentication.getPrincipal() instanceof AppPrincipal p)) {
            throw new AccessDeniedException("Unsupported authentication");
        }

        return new Actor(p.subjectId(), p.activeTenantId());
    }
}
```

`Component`, `SecurityContextHolder`, and `AccessDeniedException` are the corresponding Spring API types; imports in subsequent examples are omitted where clear from context. `AppPrincipal` is an application-specific principal created by an authentication flow that has verified identity and tenant context; the record constructor does not perform that verification itself.

Do not read `actorId`, `role=ADMIN`, or `tenantId` from JSON and treat them as caller permissions. A tenant-selection header must also be verified for membership/scope before becoming a trusted active tenant.

Authorities in a JWT/session may be a snapshot from issuance time. If the business requires permissions to still be valid right at the execution gate, a permission source/version or revocation protocol meeting that requirement is needed; checking that a token has not expired does not prove a role has not been revoked.

## 4. Reading the right object inside the transaction and controlling concurrency

### 4.1. Tenant-scoped repository and record locking

Example repository using pessimistic locking for the order:

```java
interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, String> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("""
        select o from PurchaseOrder o
        where o.tenantId = :tenantId and o.id = :orderId
        """)
    Optional<PurchaseOrder> lockByTenantAndId(
        @Param("tenantId") String tenantId,
        @Param("orderId") String orderId
    );
}
```

`LockModeType` belongs to `jakarta.persistence`; `@Lock`, `@Query`, `@Param`, and `JpaRepository` belong to the appropriate Spring Data packages. `PurchaseOrder` here is the example's JPA entity name. [Spring Data JPA Locking](https://docs.spring.io/spring-data/jpa/reference/jpa/locking.html) describes attaching a lock mode to a query method using `@Lock`.

This method must be invoked within an appropriate transaction. Actual locking and timeout behavior also depend on the provider/database. Do not accept an entity deserialized by a controller and immediately use it to decide owner, tenant, or approval.

The tenant filter prevents cross-tenant reads; owner/object authorization must still be checked after reading. A non-existent or out-of-scope object can be mapped to a response that does not disclose existence according to API policy.

### 4.2. Locking an order has limited scope

If every path that modifies an order's owner/content/state follows this locking protocol, concurrent requests cannot arbitrarily change those fields while the transaction is deciding. A non-compliant bulk update path or script can still break that assumption.

Locking the order does not automatically lock separate approval/ACL rows or shared SKU inventory. All participating rows, a policy revision, or an equivalent mechanism are needed. Inventory reservation must have its own protection so two different orders cannot both claim the last unit of stock.

### 4.3. Optimistic concurrency can be used, but checks must be sufficient

Another option is `@Version` or a conditional update keyed on tenant, state, and revision; the updated row count must be verified and conflicts handled. Simply adding `@Version` does not protect multi-row totals, external ACLs, or invariants not written to the versioned row.

If a transaction aborts due to an identified conflict/deadlock, a retry must re-read data and re-evaluate permissions/invariants. If the commit outcome is unknown, resolve it using the operation/idempotency identifier rather than initiating a new intent.

## 5. Service example: in-transaction guards, replay before new-state checks

### 5.1. Command represents only the intent the client is allowed to send

```java
record ConfirmOrderCommand(
    long expectedContentRevision,
    String idempotencyKey
) {}

record ConfirmOrderResult(UUID operationId, String status) {}
```

The API validates format, key length limits, and revision according to contract. Amount, currency, owner, approval status, and role are not taken from the command. Those values are read from authoritative sources bound to the approved content.

### 5.2. Service invoked through the Spring proxy

```java
@Service
public class OrderConfirmationService {
    // Constructor injection omitted.
    // Domain dependencies/helpers are defined by contract in Section 5.3.

    @PreAuthorize("hasAuthority('order:confirm')")
    @Transactional
    public ConfirmOrderResult confirm(
            String orderId, ConfirmOrderCommand command) {

        var actor = actors.requireCurrentActor();
        var order = orders.lockByTenantAndId(actor.tenantId(), orderId)
            .orElseThrow(OrderNotVisibleException::new);

        policy.assertMayAccessConfirmation(actor, order);

        var scope = IdempotencyScope.of(
            actor.tenantId(), actor.subjectId(),
            "ORDER_CONFIRM", command.idempotencyKey()
        );
        var intent = ConfirmIntent.from(orderId, command);
        var previous = idempotency.find(scope);

        if (previous.isPresent()) {
            previous.get().assertSameIntent(intent);
            return results.forExistingOperation(previous.get().operationId());
        }

        policy.assertMayStartConfirmation(
            actor, order, command.expectedContentRevision(), clock.instant()
        );

        var operation = operations.createPendingPayment(order, actor, intent);
        reservations.reserveFromServerOrder(order, operation.id());
        order.markPaymentPending(operation.id());
        idempotency.bind(scope, intent.fingerprint(), operation.id());
        outbox.appendPaymentRequested(operation);
        audit.recordConfirmationAccepted(actor, order, operation);

        return new ConfirmOrderResult(operation.id(), "PENDING_PAYMENT");
    }
}
```

This is skeleton code: dependency fields are supplied via constructor in a real implementation; there are no provider calls inside the method. The method must be invoked through an injected Spring bean, with the proper transaction manager/JPA context for the shared repositories.

`@PreAuthorize` blocks functional permission before the call. Object-level and invariant guards run in the method body once the transaction advice has opened/joined a transaction. The design does not rely on expressions inside `@PreAuthorize` running inside the same database transaction.

### 5.3. Helper contracts must not be ambiguous

| Helper | Required contract in the fixture |
|---|---|
| `assertMayAccessConfirmation` | Checks tenant/owner and relevant view/action permissions before returning any replay result; does not require state APPROVED |
| `ConfirmIntent.from` | Canonicalizes action, order ID, and expected content revision; produces a stable fingerprint that does not include the key as part of the intent content |
| `assertSameIntent` | Throws a conflict on fingerprint mismatch; does not mutate the operation or overwrite it with retry data |
| `assertMayStartConfirmation` | Checks state APPROVED, expected revision, valid approval for that content, valid approver, and other business guards |
| `createPendingPayment` | Persists one operation with server amount/currency/snapshot; enforces constraints preventing competing operations for the same obligation |
| `reserveFromServerOrder` | Reserves quantities from the authoritative order in the same transaction, protecting inventory invariants on the appropriate shared rows |
| `bind` | Persists the scope/key/fingerprint → operation mapping with database uniqueness in the same transaction as the operation |
| `appendPaymentRequested` | Persists the outbox record from the operation and snapshot in the current transaction; relays only committed data |
| `recordConfirmationAccepted` | Records the acceptance audit in the same data boundary; does not announce success for an uncommitted transaction |
| `forExistingOperation` | Returns only the result belonging to the operation bound to the matching intent/scope, without triggering a new payment |

If approval lives in a separate table, the guard must read/verify it under an appropriate concurrency mechanism. A helper opening a `REQUIRES_NEW` transaction to commit an operation and then returning to the outer transaction alters the atomicity guarantees of the example.

### 5.4. Why replay is evaluated before the guard for a new intent

After a confirmation commits, the order is typically in PAYMENT_PENDING or PAID. If every retry were checked for “must be APPROVED” before looking up the existing operation, a valid retry with the same key could be rejected even though the first attempt succeeded.

The order in the example is:

```text
authentication/functional permission
    -> current tenant/object access
    -> lookup and verify replay with the same intent
    -> state/approval guard for a new intent
    -> atomic write
```

Replay does not bypass permission to read the result. With a different key, the request passes into the new-intent guard and is blocked by the state machine/obligation constraint if the order already has a confirmation; a new key does not grant a second collection right.

## 6. AOP ordering and integration patterns that cause confusion

### 6.1. Do not infer execution order from annotation order in source code

Placing `@Transactional` above `@PreAuthorize` does not make the transaction run outside the security advice. Advisor order determines how advices nest. Under common default proxy-mode configurations, pre-authorization may run before the method transaction is opened; after the method returns, the transaction may commit before an outer post-authorization step.

[Spring Framework Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html) describes transaction advice configuration and ordering. If advisor order is customized, verify the actual advice chain and rollback behavior; changing order does not create locking or fix TOCTOU.

### 6.2. Expressions that read objects can still suffer from TOCTOU

```java
@PreAuthorize("@orderAccess.canConfirm(authentication, #orderId)")
@Transactional
public void confirm(String orderId) {
    // If you only trust the snapshot read by the expression, the data may already have changed.
}
```

`orderAccess` is an illustrative bean, not a built-in API. When referencing parameter names like `#orderId`, ensure Spring discovers parameter names according to the build/annotation setup of the version in use. Tests must prove the expression receives the expected value.

Object checks in annotations can be useful for early rejection, but if they read before the write transaction or cannot hold required constraints, the service must still re-verify against consistent data. Do not allow `PermissionEvaluator` or custom authorization beans to silently produce side effects during permission evaluation.

### 6.3. Do not use post-authorization as the primary barrier for write operations

A method that has already written to the database or called a provider before being rejected by `@PostAuthorize` may already have produced effects. Whether local rollback happens depends on whether the transaction encloses that rejection check or committed beforehand; effects outside the database are a separate matter.

Therefore, guards for write operations must be evaluated before accepting changes or effects. `@PostAuthorize` can be useful for checking returned data in an appropriate design, but a blocked response does not prove that prior work did not happen.

## 7. Transaction boundaries must exist on the actual call path

### 7.1. Self-invocation can bypass advice

In proxy mode, an internal call `this.confirm(...)` does not go through the proxy for that method. Annotations on the called method therefore do not add extra authorization checks or transaction boundaries. If the outer method already has a transaction, the inner code may still run within that transaction, but that does not prove `confirm`'s security advice ran. Transaction proxy limitations are described in [Spring Framework: Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

```java
@Service
class OrderBatchService {
    private final OrderConfirmationService confirmations;

    OrderBatchService(OrderConfirmationService confirmations) {
        this.confirmations = confirmations;
    }

    public ConfirmOrderResult confirmOne(
            String orderId, ConfirmOrderCommand command) {
        return confirmations.confirm(orderId, command);
    }
}
```

Separating into another bean routes the call through the injected service. Proper authentication must still be established; extracting a bean does not grant permissions to a batch job. Do not instantiate services with `new OrderConfirmationService(...)` in application code and expect annotations to take effect.

Any new entry point such as an admin API, consumer, or scheduled task must be treated as a call path requiring authorization design. Avoid shortcuts that call repositories directly to move an order to PAYMENT_PENDING without passing through equivalent guards.

### 7.2. Denials must fail the transaction properly

Under typical default configuration, exceptions of type `RuntimeException` and `Error` trigger rollback; checked exceptions require explicit rules. `AccessDeniedException` is an unchecked exception. If it is thrown within a transaction boundary and propagates out, default rollback rules apply; if pre-authorization denies before a transaction starts, there is no transaction from that call to roll back. See [Spring Framework: Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html).

Here is a pattern prone to business-logic bugs:

```java
@Transactional
public ConfirmOrderResult unsafeConfirm(...) {
    order.markPaymentPending(operationId);
    try {
        policy.assertMayStartConfirmation(...);
    } catch (AccessDeniedException denied) {
        return new ConfirmOrderResult(operationId, "DENIED");
    }
    // ...
}
```

The snippet above only illustrates an anti-pattern, not complete Java. The entity was mutated before the guard; swallowing the exception and returning a normal result can allow that change to commit. JPA dirty checking means the absence of a `save()` call is not proof that nothing was written.

The design in Section 5 places guards before mutation, lets errors propagate out of the transaction, and maps errors to responses in an outer layer. If the domain uses checked exceptions for failures that must abort the transaction, configure them explicitly, such as `@Transactional(rollbackFor = ApprovalInvalidException.class)`, and verify the application's actual rollback configuration. Do not let `noRollbackFor` or generic error handlers accidentally commit a rejected intent.

### 7.3. A service returning a result does not always mean the final transaction committed

When a service joins a transaction opened by its caller, the result from `confirm` may be returned to the caller while the outer transaction is still open. The caller may subsequently fail and roll back everything. Therefore, do not emit definitive acceptance notifications or call providers merely because an internal method returned `PENDING_PAYMENT`.

In the fixture, operation state and outbox records are valid only after the transaction containing them commits successfully. A failure during flush/commit must also be handled as a transaction acceptance failure, even when the method body threw no exception. All repositories storing orders, operations, reservations, idempotency, and outbox must genuinely participate in the same data boundary; using multiple independent DataSources does not automatically provide this guarantee.

## 8. Combining guards with database constraints and decision timing

### 8.1. Constraints protect obligations, not just request keys

In the one-confirmation-per-order fixture, design-level constraints can be expressed as follows:

| Data | Required constraint | Prevented abuse |
|---|---|---|
| Confirmation operation | Unique `(tenant_id, order_id)` | Changing keys to create a second confirmation operation |
| Idempotency binding | Unique `(tenant_id, subject_id, action, key)` | Two requests with the same scope/key both binding |
| Operation reservation | One logical reservation per operation and line item | Repeated stock reservations on retry |
| Fixture PaymentRequested | Unique `(operation_id, event_type)` | Creating two logical payment-request events for one operation |
| Provider payment reference | Unique association scoped by provider/account and operation | Attaching the same payment effect to multiple obligations |

This is a schema contract, not universal DDL for every database. Components of unique keys need explicit `NOT NULL`, normalization, and collation/comparison policies. For example, a key value must not be treated as two distinct values by the application while comparing equal under database collation, or vice versa. Outbox uniqueness here does not prevent a relay from redelivering the same event multiple times.

State protects invariants only when every write path respects it. Database constraints are the last line of defense for conditions expressible in the schema; they do not verify actors or approvals themselves.

### 8.2. Same key across different orders can still race

Locking ORD-A does not serialize a request locking ORD-B. Two requests from A using the same scope/key but targeting two different orders may both initially find no existing binding. The unique constraint on the binding must ensure at most one transaction commits the binding for that key; the losing transaction must roll back its operation, reservation, and outbox.

Do not catch uniqueness errors inside a broken transaction and continue writing or return a guessed result. A layer outside the transaction can classify the error, then read the committed binding in a new transaction, re-check object permissions, and compare fingerprints:

- Same intent and still authorized to read the result: return the existing operation.
- Different intent: return conflict per API contract, without returning the winning request's order contents.
- Binding unreadable or commit state unclear: handle under a bounded retry protocol, without assuming a valid new operation exists.

These re-read steps must still use properly scoped services/repositories. Do not turn constraint-error handling into an API for looking up results belonging to another actor or tenant.

### 8.3. When is an expired or revoked approval evaluated?

The point in time at which policy takes effect must be defined. In the fixture, the server evaluates approval at the execution gate after acquiring the necessary data/locks and before accepting the operation. `clock.instant()` is server time at the check step, not when the client sent the request or when the request entered a queue.

If a request waits for a lock long enough for the approval to expire, it must be evaluated using the post-wait timestamp. Do not reuse an `approvalValid=true` result read before the transaction. Approval must be bound to the content actually being executed: order, revision, and sensitive values covered by the revision such as total amount, currency, payee, or limit scope.

If an approval-revocation transaction runs concurrently, the protocol must determine which side is accepted first via locks/versions or an equivalent mechanism. Merely reading a `revoked=false` column under default isolation is insufficient to prove the invariant when the approval row can change independently.

A policy requiring approval to still be valid at the exact moment the provider collects payment is stricter than a policy checked at order acceptance. In that case, there must be a separate gate in the worker or an execution authorization explicitly bound to the operation, expiration, and cancellation conditions. Checking once in the service does not guarantee timing and authorization in another system later on.

## 9. Local transactions and external payment effects

### 9.1. The outbox stores the accepted intent

The fixture flow is:

```text
Request from A
  -> service: check permissions and consistent data
  -> single database transaction:
       operation + reservation + PAYMENT_PENDING
       + idempotency binding + outbox + acceptance audit
  -> COMMIT
  -> relay/worker reads committed PaymentRequested
  -> calls provider using the operation's stable identifier
  -> records outcome via controlled state transitions
```

The outbox message uses the operation's server snapshot. Do not re-read prices from client payloads when the relay runs; nor should payment amounts be silently updated to the latest product price if the operation was approved for different content.

The relay may crash after the provider processes the request but before marking the event sent. Therefore, design for redelivery. If the provider supports idempotency, use a stable key derived from the operation within the scope and retention window guaranteed by the provider. External deduplication depends on the provider's contract; an outbox alone does not provide “exactly once” for charge effects.

### 9.2. Do not treat a timeout as a guaranteed payment failure

| Observation | Permitted conclusion | Handling |
|---|---|---|
| Local transaction definitely rolled back before accepting the operation | Intent was not accepted in this database | Retries must pass through guards and the idempotency protocol again |
| Transaction committed, but response to client was lost | Operation may already have been accepted | Client retries with the same key and retrieves the existing operation |
| Provider timeout after sending request | Unknown whether provider collected payment | Reconcile by operation/provider reference; controlled retry with the same identifier |
| Callback reports success for a known operation | Verifiable evidence from provider exists | Authenticate source, reconcile content, and perform idempotent state transition |
| Duplicate or out-of-order callback | Not a new payment obligation | Deduplicate and check the state machine before writing |

Do not create a new operation or definitively release inventory merely because a payment request timed out. If inventory is released and the provider later reports payment success, the system can both oversell stock and owe a refund. The design needs an indeterminate state, a reconciliation process, and an appropriate compensation policy.

### 9.3. Callbacks and workers have their own policies

Callbacks do not carry user A's identity the way the initial request did. This entry point must authenticate the provider/service identity and reconcile operation, merchant/account, amount, currency, and state before recording PAID. A callback with a valid signature whose amount or account does not match still does not prove the order's obligation was properly paid.

Workers are granted permission to process accepted operations; that technical permission does not allow creating new orders, changing payees, or bypassing approvals. If the system requires revoking A's permissions to also halt pending operations, a cancellation/re-verification policy synchronized with worker execution pickup is required. If policy permits completing already-accepted obligations, document that decision explicitly and retain sufficient evidence for reconciliation.

Do not serialize a request's entire `SecurityContext` into a message and implicitly reuse it indefinitely. Store the originating actor for traceability and restrict worker permissions to the action/operation to be processed. A technical worker retry is not a new business approval.

## 10. Errors, audit, and admin privileges must preserve business semantics

### 10.1. Responses do not replace data-level proof

Applications may map errors according to API contracts, such as 403 for permission denial, 404 when avoiding disclosure of out-of-scope objects, and 409 for revision/state/intent conflicts. These are design choices; not every exception automatically yields these exact HTTP codes.

Do not return stack traces, actual owners, other tenants, or internal fingerprints to unauthorized callers. Replay should also return only the minimal data the current actor is permitted to see. Bounding key length, data scope, and request rate helps prevent turning the idempotency mechanism into unbounded client-controlled storage.

What must be proven after an error is that no prohibited changes committed. A 403 response accompanied by a newly created operation or deducted inventory is still a violation of TA-01/TA-04.

### 10.2. Separating acceptance audits from denial audits

Acceptance audits should capture `actor`, tenant, action, order ID, operation ID, content revision, approval reference/version, policy version, and correlation ID. Store required evidence under appropriate data policies; do not log tokens, credentials, or unnecessary sensitive data. Recording the acceptance audit in the same transaction ensures rollback leaves no record claiming acceptance succeeded.

Denial audits serve a different purpose. If they must be retained after rollback, use a write path/sink designed for denial events that does not depend on the aborted business transaction. That record must not update the order, create an operation, or accidentally commit partial work. It must distinguish “denied”, “accepted”, and “provider outcome unknown”.

Do not treat logs written prior to commit as the operation ledger. Even a “confirmation accepted” log line can appear before a commit failure; log the phase explicitly or reconcile against authoritative records.

### 10.3. ADMIN is not implicitly exempt from invariants

If an administrative feature exists to confirm on a user's behalf, design a distinct action with scoped objects and recorded justification. Support permissions may allow viewing an order without implicitly allowing use of an expired approval, changing amounts, or self-approving a transaction the admin created.

Any business-authorized emergency mechanism needs its own policy and audit. Avoid a blanket `if (isAdmin) return true` applied across object access, separation of duties, state transitions, and duplicate-charge protection.

## 11. Testing transaction authorization by observable effects

### 11.1. Choosing the right test layer

Policy unit tests verify actor/order/approval decision tables, but do not prove AOP ran or a real transaction rolled back. Integration tests must call the injected Spring bean and use a database with semantics close to deployment to verify locks, constraints, and commits.

With this lesson's `ActorResolver`, the principal must be `AppPrincipal`. `@WithMockUser` creates a Spring Security `User` principal by default and therefore does not simulate a valid fixture actor; merely adding `authorities = "order:confirm"` is not enough. You can define an annotation with `@WithSecurityContext` or set up a custom context in the test. See [Spring Security: Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html).

When testing HTTP against a live server, authentication must accompany the actual request; a context set on the test thread does not automatically propagate to server threads. Direct service tests and HTTP tests answer two different questions.

### 11.2. Example test distinguishing object authorization from missing authority

This is an integration test excerpt using JUnit 5 and AssertJ. `service` is an injected Spring bean; `fixtures` and `probe` are domain helpers provided by the test suite, not Spring APIs. Fixtures create committed data; `probe.businessSnapshot` reads in a new transaction and captures relevant order, operation, reservation, idempotency, and outbox state, excluding timestamps/denial logs.

```java
@Test
void sameAuthorityDoesNotPermitAnotherOwnerOrder() {
    fixtures.approvedOrder("ORD-A", "T1", "A", 7L);
    var before = probe.businessSnapshot("T1", "ORD-A");

    var context = SecurityContextHolder.createEmptyContext();
    context.setAuthentication(
        new UsernamePasswordAuthenticationToken(
            new AppPrincipal("B", "T1"),
            null,
            List.of(new SimpleGrantedAuthority("order:confirm"))
        )
    );
    SecurityContextHolder.setContext(context);

    try {
        assertThatThrownBy(() -> service.confirm(
            "ORD-A", new ConfirmOrderCommand(7L, "attempt-by-B")
        )).isInstanceOf(AccessDeniedException.class);
    } finally {
        SecurityContextHolder.clearContext();
    }

    assertThat(probe.businessSnapshot("T1", "ORD-A"))
        .isEqualTo(before);
}
```

This test assumes the owner guard throws `AccessDeniedException`; if the application hides existence with another exception, assertions must match the real contract. The point is that B holds the right functional permission yet still lacks permission on ORD-A. Setting mock authentication is only how the test constructs the fixture, not how production requests authenticate.

Do not wrap an entire commit/rollback test in a test transaction that the service accidentally joins and only rolls back at the end of the test. Let the service's transaction boundary execute and read committed data from an independent boundary; if actively using a test transaction, end it at the right time so you can observe what must be proven.

### 11.3. Minimum scenario matrix for the fixture

| Scenario | Observable outcome |
|---|---|
| A in right tenant/owner, has authority, valid approval at revision 7 | One operation, one logical reservation, order PAYMENT_PENDING, and one PaymentRequested commit together |
| A lacks `order:confirm` | Denied via method security; no business changes |
| B has same authority, same tenant, different owner | Denied by object policy; business snapshot unchanged |
| Actor from T2 calls ORD-A in T1 | No cross-tenant read/write or data disclosure |
| Client sends forged actor/tenant/amount over HTTP | Does not alter actor source or authoritative amount; may be rejected at validation per contract |
| Order not APPROVED, approval expired, or revision mismatch | No operation, reservation, or outbox created |
| Content modified after approval granted | New content is not executed under the old approval |
| Approver violates separation of duties | Guard rejects the new intent |
| Retry with same key and same intent after commit | Same operation ID even after state transitions to PAYMENT_PENDING/PAID; no extra reservation or charge |
| Same key but changed order/revision in intent | Conflict; does not disclose the other intent's result and creates no new effect |
| Two different keys confirming the same order | At most one operation per the fixture's invariant |
| Replay after actor loses permission on the order | Replay cannot be used to read results outside current permissions |
| Error after reservation but before saving outbox | Entire transaction changes roll back |
| Relay receives duplicate event, provider timeout, duplicate callback | Sticks to the same operation; does not infer a new payment obligation |
| Batch/job or admin API calls the same function | Carries appropriate identity/policy and preserves invariants, without bypassing through repositories |

For happy paths, verify that amount/currency and revision in the operation/outbox match server sources, not just that an operation exists. For error paths, inspect committed rows rather than only asserting exceptions or HTTP status codes.

### 11.4. Testing races with controllable schedules

A concurrency test requires two independent connections/transactions, each worker having its own authentication/context. Use latches/barriers at appropriate points to control execution schedules; do not rely on `sleep` and do not place a barrier that forces two requests to simultaneously hold an exclusive lock that cannot be shared.

Three attack schedules can be constructed:

1. **Two confirmations on the same order:** the first request holds the order lock; the second waits. After the first commits, the second must re-read the updated state. Same key returns the existing operation; a different key must not create a second operation.
2. **Concurrent content edit or approval revocation:** the edit/revocation path and the confirm path use the chosen lock/version protocol. Verify the operation is accepted only according to the defined policy order, without using an old approval for new content.
3. **Two orders competing for the last unit of inventory:** each request holds a separate order lock, so order locks do not resolve inventory contention. Prove at most one reservation succeeds and stock does not go negative.

Add a race with the same scope/key across two orders to verify the unique binding and the losing transaction's rollback. Upon completion, read data from a fresh transaction and reconcile the count of operations, obligations, reservations, bindings, and outbox entries. If a test merely mocks `lockByTenantAndId`, it has not verified database locking or isolation behavior.

## 12. Applied exercises and design questions to answer

### 12.1. Exercise: approval expires while waiting for a lock

Suppose ORD-A's approval expires at 10:00:05 on the server clock. A request enters the system at 10:00:04 but waits for a lock until 10:00:07. One implementation reads the approval from cache before waiting, and after acquiring the lock uses the cached `valid=true` result to transition to PAYMENT_PENDING.

Identify the incorrect decision boundary, fix the read/check ordering, and describe a test using a controllable clock. Under the fixture's policy, this request must not create a new operation because the approval has expired when evaluated at the execution gate. If it is a retry of a previously accepted operation, distinguish the replay branch from the new-intent branch per Section 5.4.

### 12.2. Exercise: returning 403 while still reserving inventory

A service calls `reserveFromServerOrder` and only then checks the owner; the exception is caught by a generic handler in the service and turned into a DENIED result. The client receives a denial response, yet the reservation still appears after commit.

Fix the guard/mutation order, exception propagation boundary, and how rollback is observed. A passing test must prove that B has valid authority, does not own the order, and leaves committed reservations, operations, orders, bindings, and outbox unchanged. An assertion checking only 403 does not adequately detect this bug.

### 12.3. Checklist before applying to another business flow

- Who is the actor, where is tenant context verified, and under what semantics can permissions be revoked?
- Which sensitive fields form the intent, which values are server-determined, and which revision is approval bound to?
- What are the valid state transitions, and do all other entry points enforce the same invariants?
- In which transaction are permissions/objects/states read, which rows are protected by locks/versions, and which shared rows remain unprotected?
- How is an obligation identified; how do scope/key, fingerprint, and database constraints prevent duplicates?
- Do all errors that must abort a transaction actually roll back; could a caller open an outer transaction or swallow exceptions?
- Which effects lie outside the database; which operation are timeouts, redeliveries, and callbacks reconciled against?
- Do tests prove the real actor, proxy execution, real transactions, and committed data, including under denial and concurrency?

The goal of transaction authorization checks is to ensure an intent is accepted only when actor, data, and state simultaneously satisfy policy at the defined boundary. In Spring Security, invocation-control annotations are one part of the design; transaction correctness also depends on in-transaction guards, concurrency, the state machine, obligation constraints, and how external effects are handled.
