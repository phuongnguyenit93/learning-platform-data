# Application service enforcement — Enforcing business protections at the application service

## 1. Purpose and scope

In the **Spring Security Integration** chapter, the application service orchestrates a use case such as approving a purchase request, confirming a refund, or updating a selling price. **Enforcement** means protective conditions are genuinely checked along the execution path before an action produces business effects.

A system may authenticate users properly and protect URLs properly yet still allow skipping approval, altering amounts, or executing duplicate commands. The root cause often lies in placing rules only in the UI, controller, or a helper that not all call paths traverse.

This lesson enables learners to:

- Establish an enforcement boundary for state-changing business commands.
- Combine Spring method security with object-level permissions and domain invariants.
- Obtain the actor from a trusted authentication source rather than accepting the performer from DTOs.
- Bind state, revision, and deduplication checks to appropriate transactions.
- Identify proxy-bypass paths, background tasks, and post-write checking bugs.
- Test rejections by inspecting actual persisted state and side effects.

The examples use Java 17+, Spring MVC/Servlet, Spring Security referencing the 7.0 line APIs, and synchronous transactions over a relational database. This is an illustrative design, not a ready-to-run project: persistence, authentication, policy ports, and test fixtures must be implemented per the contracts described in the lesson. For reactive applications, design contexts and transactions according to the reactive model.

## 2. Vulnerabilities when protecting only the controller

Suppose an application has the rules: the creator of a purchase request cannot self-approve; the approver must have permission in the exact tenant and organizational unit; only revisions in `SUBMITTED` state can be approved.

An error-prone structure:

```java
// Unsafe example: only this controller performs the check.
@PostMapping("/purchase-requests/{id}/approve")
public void approve(@PathVariable UUID id) {
    controllerPermissionCheck.requireApprover(id);
    purchaseService.markApproved(id);
}
```

If `markApproved` simply updates status, another consumer or admin endpoint can call it without passing through `controllerPermissionCheck`. URL permissions on the original endpoint do not protect that Java method call.

| Call path | Conditions easily overlooked |
| --- | --- |
| Standard REST controller | Object-level permission checks, not just URL access permissions |
| Admin endpoint | Do not exempt the non-self-approval rule merely due to an admin role |
| Consumer or batch | Service identity, tenant, and execution preconditions of the accepted command |
| Data import | Never let statuses or prices from files flow straight into entities |
| Another service in the JVM | Never call repositories to substitute for a protected use case |
| Retry or replay | Never generate a second decision or business event |

The goal is for every path altering the same business behavior to pass through the protected use case, or a distinct use case with explicit policy. Never create an `approveWithoutValidation` method for internal caller convenience.

## 3. Dividing responsibilities across layers

```text
HTTP / message / scheduler adapter
    -> verify caller source, convert input into command
    -> application service via managed Spring bean
        -> method security: operation access precondition
        -> trusted actor + object within tenant
        -> current permission on the object
        -> idempotency + revision + state transition rules
        -> persist changes, command result, audit, and outbox
    -> commit
    -> return result / process outbox per contract
```

| Component | Primary responsibility | Insufficient to replace |
| --- | --- | --- |
| HTTP security/filter | Authentication, request-path protection per configuration | Object-level and workflow permissions |
| Controller/inbound adapter | Input format, DTO mapping, responses, and errors | Business conditions shared across all callers |
| Method security | Operation access permission at the bean/method | Consistency of concurrently changing data |
| Application service | Orchestrating identity, policy, domain, and transactions | Local invariants inside the domain |
| Domain model | Valid state transitions, no self-approval, content binding | Verifying credentials or deciding tenant from request |
| Persistence/database | Conditional writes, locks, constraints, and atomicity | Entire actor business policy |

The application service is an architectural boundary within trusted code; it is not a sandbox against arbitrary code running in the same JVM. If another module can still use a repository to directly modify the status column, address that module's dependencies and data-write permissions as well.

## 4. Command and identity contracts

### 4.1. Client sends intent; server determines actor and authoritative data

An approval request only needs to specify the target object, the revision the user reviewed, and a deduplication key:

```json
{
  "expectedRevisionId": "9b697edf-45b8-4e66-a968-60f215b60a86",
  "idempotencyKey": "approve-2026-001"
}
```

`requestId` may appear in the path. Never use `approverId`, `tenantId`, `approved=true`, roles, or prices in the body as authoritative sources to execute approval. An API may reject or ignore unknown fields; what is mandatory is that they cannot alter the actor, permitted tenant, or stored business values.

Spring Security stores `Authentication` in `SecurityContext`; in the default Servlet model, the context is thread-bound. An application adapter maps the verified principal to an internal actor per the application's authentication contract. [Spring Security — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/7.0/servlet/authentication/architecture.html).

The public types below reside in separate Java files in an implementation; the lesson does not require placing all of them into one file:

```java
import java.util.Objects;
import java.util.UUID;

public record Actor(UUID accountId, UUID tenantId) {
    public Actor {
        Objects.requireNonNull(accountId);
        Objects.requireNonNull(tenantId);
    }
}
```

```java
public interface CurrentActor {
    Actor require();
}
```

`CurrentActor.require()` must reject missing, anonymous, or unsupported principal contexts. Actor uses a stable internal ID; tenant is the selected and verified scope, not a header trusted directly. Whether the account and membership remain active is checked further in the use case's policy.

### 4.2. Input data and deduplication data

```java
import java.util.Objects;
import java.util.UUID;

public record ApprovePurchaseCommand(
        UUID requestId,
        UUID expectedRevisionId,
        String idempotencyKey) {

    public ApprovePurchaseCommand {
        Objects.requireNonNull(requestId);
        Objects.requireNonNull(expectedRevisionId);
        if (idempotencyKey == null
                || idempotencyKey.isBlank()
                || idempotencyKey.length() > 128) {
            throw new IllegalArgumentException("Invalid idempotency key");
        }
    }
}
```

Shape validation does not prove permissions or state. Key strings in the example are compared exact-match per the storage contract; do not normalize casing or trim whitespace in one layer while keeping them verbatim in another.

Supporting records take the form:

```java
// Each public record belongs in its own file; imports omitted in illustrative block.
public record ApprovalIntent(UUID expectedRevisionId) {}

public record CommandScope(
        UUID tenantId,
        UUID actorId,
        String action,
        UUID objectId,
        String idempotencyKey) {}

public record ApprovalResult(
        UUID requestId,
        UUID revisionId,
        UUID approvedBy,
        Instant approvedAt) {}

public record StoredApproval(
        ApprovalIntent intent,
        ApprovalResult result) {}
```

In the example, the key's scope consists of tenant, actor, action, and target object. Two different objects are permitted to use the same key string under this contract. `ApprovalIntent` contains all input data affecting the approval intent in the current API; if a decision, business-relevant reason, or other parameter is added, the deduplication comparison data must be expanded accordingly.

## 5. Actually enabling method security and transactions

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableMethodSecurity
@EnableTransactionManagement
public class ApplicationEnforcementConfiguration {
}
```

`@EnableMethodSecurity` activates method protections such as `@PreAuthorize` on Spring-managed beans. Merely adding the Spring Boot Security Starter does not enable method security. [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/7.0/servlet/authorization/method-security.html).

Transactions require a transaction manager matching the persistence technology in use. The configuration above does not itself create a datasource or transaction manager; with Spring Boot, verify that actual configuration provides them. [Spring Framework — Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

The HTTP filter chain and authentication mechanism must still be configured for the chosen session, bearer token, or other scheme. Method security does not eliminate the need for request protection, CSRF where applicable, or token verification.

## 6. Application service orchestrating the approval command

### 6.1. Execution flow

The example chooses pessimistic locking on the purchase request itself to serialize commands mutating the same object. Every path that edits, cancels, or approves the object must follow the same locking protocol, or use an equivalent conditional-write mechanism.

```java
import java.time.Clock;
import java.util.UUID;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PurchaseApprovalService {
    private final CurrentActor currentActor;
    private final PurchaseRequests requests;
    private final ApprovalAccess approvalAccess;
    private final ApprovalCommandLog commandLog;
    private final ApprovalAudit audit;
    private final ApprovalOutbox outbox;
    private final Clock clock;

    public PurchaseApprovalService(
            CurrentActor currentActor,
            PurchaseRequests requests,
            ApprovalAccess approvalAccess,
            ApprovalCommandLog commandLog,
            ApprovalAudit audit,
            ApprovalOutbox outbox,
            Clock clock) {
        this.currentActor = currentActor;
        this.requests = requests;
        this.approvalAccess = approvalAccess;
        this.commandLog = commandLog;
        this.audit = audit;
        this.outbox = outbox;
        this.clock = clock;
    }

    @PreAuthorize("isAuthenticated() and hasAuthority('PURCHASE_APPROVE')")
    @Transactional
    public ApprovalResult approve(ApprovePurchaseCommand command) {
        Actor actor = currentActor.require();

        PurchaseRequest request = requests
            .findForUpdate(actor.tenantId(), command.requestId())
            .orElseThrow(() -> new AccessDeniedException(
                "Purchase request is not accessible"
            ));

        approvalAccess.requireCurrentPermission(actor, request);

        CommandScope scope = new CommandScope(
            actor.tenantId(),
            actor.accountId(),
            "APPROVE_PURCHASE",
            request.id(),
            command.idempotencyKey()
        );
        ApprovalIntent intent =
            new ApprovalIntent(command.expectedRevisionId());

        StoredApproval completed = commandLog.findCompleted(scope)
            .orElse(null);
        if (completed != null) {
            if (!completed.intent().equals(intent)) {
                throw new IdempotencyConflict();
            }
            return completed.result();
        }

        request.approve(
            actor.accountId(),
            command.expectedRevisionId(),
            clock.instant()
        );
        requests.save(request);

        ApprovalResult result = new ApprovalResult(
            request.id(),
            request.revisionId(),
            request.approvedBy(),
            request.approvedAt()
        );

        commandLog.saveCompleted(scope, intent, result);
        audit.appendSuccess(actor, result);
        outbox.appendPurchaseApproved(
            UUID.randomUUID(), actor.tenantId(), result
        );
        return result;
    }
}
```

### 6.2. Required contracts of the ports

| Port / type | Contract in the example |
| --- | --- |
| `PurchaseRequests.findForUpdate(tenantId, id)` | Returns `Optional<PurchaseRequest>`; reads within the exact tenant and holds a write lock on the object until the transaction ends |
| `PurchaseRequests.save(request)` | Persists within the same transaction; no separate commit before remaining steps |
| `ApprovalAccess.requireCurrentPermission(actor, request)` | Denies if account/membership is inactive or lacks approval permission for the corresponding object, unit, and monetary threshold |
| `ApprovalCommandLog.findCompleted(scope)` | Returns `Optional<StoredApproval>` from stored data consistent with the transaction |
| `ApprovalCommandLog.saveCompleted(scope, intent, result)` | Persists the command result with a unique constraint across the entire scope |
| `ApprovalAudit.appendSuccess(actor, result)` | Records success audit within the example's same database/transaction |
| `ApprovalOutbox.appendPurchaseApproved(eventId, tenantId, result)` | Persists only to the durable outbox inside the transaction, without calling external services |
| `IdempotencyConflict` | Business exception extending `RuntimeException`, indicating same key with different intent |
| `Clock` | Server-managed time bean, enabling deterministic testing of approval timestamps |

`ApprovalAccess` checks entitlements and object-level permissions without requiring the object to still be `SUBMITTED`. State and revision are checked by the domain for a new command. This separation allows replays of committed commands to return prior results after checking current permissions, even when the object is already `APPROVED`.

The authority in the annotation serves as the outer operation access check. The policy in the body still verifies current permissions against authoritative data; an authority cached in an old session/token cannot substitute for changed membership or monetary limits.

## 7. Domain holds invariants of the approval decision

### 7.1. Do not turn the application service into a bundle of setters

The application service invokes a meaningful behavior rather than arbitrarily calling `setStatus(APPROVED)` and `setApprovedBy(...)`. The domain can hold rules without depending on Spring:

```java
// Method inside PurchaseRequest.
// id, tenantId, requesterId are persisted fields;
// state, revisionId, approvedBy, approvedAt represent aggregate state.
public void approve(
        UUID actorId,
        UUID expectedRevisionId,
        Instant now) {
    if (requesterId.equals(actorId)) {
        throw new ApprovalRuleViolation("SELF_APPROVAL_FORBIDDEN");
    }
    if (!revisionId.equals(expectedRevisionId)) {
        throw new ApprovalRuleViolation("STALE_REVISION");
    }
    if (state != PurchaseState.SUBMITTED) {
        throw new ApprovalRuleViolation("INVALID_APPROVAL_STATE");
    }

    state = PurchaseState.APPROVED;
    approvedBy = actorId;
    approvedAt = now;
}
```

`PurchaseState` is the domain state enum; `ApprovalRuleViolation` is a business exception extending `RuntimeException`, carrying the corresponding reason code. Getters used by the service return data from the loaded aggregate. The snippet illustrates the approval behavior, not the full entity or ORM mapping.

Minimal exception for the example and reason-code assertions in tests:

```java
public final class ApprovalRuleViolation extends RuntimeException {
    public ApprovalRuleViolation(String reasonCode) {
        super(reasonCode);
    }
}
```

This model assumes one approval decision per revision. Multi-tier workflows must model each stage, eligible approvers at that stage, and completion criteria; do not use a single `approved` boolean to replace the entire state machine.

### 7.2. Revisions bind decisions to exact content

A business revision must represent the content requiring approval: line items, prices, quantities, currency, beneficiary unit, and related attributes. Any edit altering that content must create a new revision and reset/handle status and approvals per policy.

For example, Carol reviewed a 5-million-VND request at revision R1. Alice modifies it to 50 million VND before Carol clicks approve. The command carrying `expectedRevisionId=R1` must fail if the current object is at R2; Carol holding an approval role does not allow the system to assume Carol approved R2.

Do not confuse a business revision with a technical ORM version column. Some technical updates may leave approved content unchanged; conversely, a content-editing command must genuinely bump the revision per contract rather than relying solely on the UI.

### 7.3. Prices and limits come from authoritative sources

`ApprovalAccess` evaluates limits using the amount and currency stored on the protected object. Do not validate a low `amount` sent by the client and then update a request carrying a higher total.

If the amount depends on current product pricing, clarify whether approval covers a locked price snapshot or a versioned quote. Never display price A to the approver while fetching price B at write time without changing revision or requiring re-confirmation.

These rules remain mandatory when the caller is an admin, batch job, or consumer. Any override workflow must be an explicit behavior with its own permissions, justification, and audit, rather than an `if admin then skipAllRules` branch.

## 8. Object permissions must align with consistency

### 8.1. Tenant and object ID are not independent

The query `findForUpdate(actor.tenantId(), requestId)` forces tenant scoping into object retrieval. Permissions must also verify whether the actor is permitted to approve that specific unit, group, or request. Two users in the same tenant do not automatically share permissions on all objects.

Never fetch an object globally by ID, overwrite the entity's tenant with the actor's tenant, and save it. That can turn ID tampering into cross-tenant data transfer.

Unauthorized objects and non-existent objects may be mapped to the same response under a non-disclosure policy. In the example, the application denies before reading the command log or producing business effects for that object.

### 8.2. Re-reading permissions alone does not eliminate races with revocation

One transaction may read an active membership while another transaction is revoking that membership. Adding `@Transactional` alone does not guarantee that every membership-based decision is ordered relative to revocation operations.

Define the policy's effective point:

| Business commitment | Design considerations |
| --- | --- |
| Accept a permission snapshot at a defined point | Document evaluation point, snapshot lifetime, and post-revocation behavior |
| Revocation and approval must be consistently ordered | Execution paths coordinate via locks, policy versions, or appropriate serialization |
| Permissions reside in an external service | Define decision freshness, scoped decision tokens, or coordination protocol; local transactions do not cover that service |
| Shared budget across multiple objects | Protect the shared budget resource itself, not only individual request locks |

The lesson's example assumes the policy port is implemented according to the chosen consistency commitment. Locking the purchase request resolves contention only on that request; it does not prove permission revocation or shared budgets are atomic with approval.

When acquiring multiple locks, all use cases must follow a consistent lock order with bounded timeouts. Designing locks independently for each method without considering other methods can introduce deadlocks or unprotected update paths.

## 9. Transactions, concurrency, and idempotency

### 9.1. What must commit together?

In the example, a new approval produces four durable outcomes:

1. The object transitions to `APPROVED` with server-determined actor and timestamp.
2. The command result is persisted so retries can retrieve the prior result.
3. The success audit record is persisted.
4. The outbox receives the approval event for downstream processing.

These writes live in the same local transaction and same data resource under the example's assumptions. If the command log or outbox writes to a different store, a separate coordination design is required; annotations on the service do not create atomicity across arbitrary databases or brokers.

Never return success after writing only the status without ensuring the remaining required records committed. Flush/constraint/commit failures are also command execution failures and must not be turned into success responses by a catch-all handler.

### 9.2. Why deduplication checks precede new-command state checks

After the first approval, the object is already `APPROVED`. If retries always called `request.approve(...)` before looking up old results, a valid retry would be treated as an invalid state transition.

The service therefore proceeds in order:

```text
trusted actor
-> lock exact object within tenant
-> check current permissions
-> lookup scope/key result
   -> found, same intent: return stored result
   -> found, different intent: reject with conflict
   -> not found: check revision and workflow, execute once
```

Replay returns the command's historical decision without applying it to a new revision and without emitting extra success audits or business outbox events. If the system needs to log access for a replay attempt, that is a separate observability event type.

A different actor cannot reuse an old key to retrieve results outside their permissions: the actor is part of the scope and policy is checked before returning results. If permissions have since been revoked, the example endpoint may deny replay; clarify this contract with clients.

### 9.3. Preventing two requests from both passing “not found”

Persistence design requires a unique constraint equivalent to:

```sql
UNIQUE (tenant_id, actor_id, action, object_id, idempotency_key)
```

Scoped columns must be non-null and follow consistent key-comparison rules. Constraints act as a data guardrail and do not replace authorization checks or intent comparison.

In the lesson's locking design, commands for the same object wait on the same lock before querying the command log. Combined with the unique constraint and appropriate database visibility of committed results, retries can return the prior result. Exact isolation semantics and deadlock/serialization failure behavior must be tested on the deployment database.

| Two competing commands | Desired outcome |
| --- | --- |
| Same actor, object, key, and intent | One state transition; the other returns the old result or retries per transient-error contract |
| Same scope/key but different intent | One intent accepted; the other rejected |
| Different keys, same object/revision | One new decision recorded; the other must not approve a second time |
| One edit command and one approval command | Decision binds to the valid revision or is rejected; never approve unintended content |
| Two objects sharing one budget | Budget not exceeded; shared budget resource must be protected |

Object locks do not create “exactly once” delivery across external systems. Outbox consumers must still deduplicate deliveries or use target-service idempotency per contract.

### 9.4. When choosing optimistic locking

Pessimistic locking can be replaced with conditional writes based on version/state plus affected-row verification, or suitable optimistic locking. On conflict, roll back the entire command and re-evaluate from fresh data.

Do not retry only the `save` call on a stale entity after authorization and revision were checked against an older snapshot. When retrying the whole use case, bound the retry count, preserve command/intent, and ensure failed attempts produced no effects outside the transaction.

## 10. Closing proxy bypasses and alternate entry points

### 10.1. Annotations do not automatically protect every Java call

Spring AOP relies on proxies; self-invocation via `this` bypasses advice. With class-based proxies, `final` or `private` methods are not advised like overridable public methods. [Spring Framework — Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html).

```java
// Pattern to avoid in standard proxy designs.
public void approveFromBatch(ApprovePurchaseCommand command) {
    this.approve(command);
}

@PreAuthorize("hasAuthority('PURCHASE_APPROVE')")
@Transactional
public ApprovalResult approve(ApprovePurchaseCommand command) {
    // Actual approval flow.
    return executeApproval(command);
}
```

`approveFromBatch` can lose both the security and transaction interceptors declared on `approve`. Even if the outer method already has a transaction, do not infer that the inner method's authorization interceptor ran.

A clean structure separates the protected entry point into its own bean and has adapters call that bean. Tests must invoke the injected bean; `new PurchaseApprovalService(...)` tests plain code only and does not verify annotations.

### 10.2. Do not leave another method achieving the same effect with fewer checks

Methods such as `updateStatus`, `saveEntity`, `approveAsAdmin`, or `importApprovedRequest` can nullify the boundary even if `approve` is well protected. Inventory all paths writing the same status, amount, and approval records.

Architectural controls include restricting repository visibility, avoiding arbitrary status setters, splitting interfaces by use case, and enforcing module dependency checks where appropriate. This keeps callers flowing through the defined enforcement policy.

Operational override or data-repair paths must have explicit commands: who may run them, on which objects, which invariants remain mandatory, and what justification and evidence must be recorded. “Internal” permission is not a sufficiently specific policy.

## 11. Checking before effects and understanding rollbacks

### 11.1. Do not use PostAuthorize as the sole barrier for write commands

`@PostAuthorize` evaluates its expression after the method executes. [Spring Security — PostAuthorize API](https://docs.spring.io/spring-security/reference/7.0/api/java/org/springframework/security/access/prepost/PostAuthorize.html).

Thus, for a write command, ultimately returning an error does not prove the action did not happen. The body may have sent an email, invoked a payment provider, or committed data before rejection. Advisor ordering and rollbacks can protect some local writes, but cannot retract effects already dispatched externally.

Place permission checks before producing effects. Post-authorization can protect read outputs in suitable designs; it does not replace pre-execution checks for state-changing use cases.

### 11.2. Do not infer transaction nesting from annotation placement

The source order of `@PreAuthorize` and `@Transactional` does not dictate interceptor execution order. Account for advisor order when combining method security with transactions. [Spring Security — Coordinating with @Transactional](https://docs.spring.io/spring-security/reference/7.0/servlet/authorization/method-security.html).

A security expression querying the database does not automatically run inside the body's transaction and locks. The lesson's example uses the annotation for the operation precondition, then performs object-level and domain checks at the data boundary inside the body.

### 11.3. Do not swallow errors and commit partially

Under default rollback rules, Spring rolls back on unhandled `RuntimeException` or `Error`; checked exceptions need explicit rollback rules. Application configuration may alter defaults. [Spring Framework — Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html).

The lesson's example uses runtime business exceptions and lets errors propagate out of the service. Never catch policy errors and continue writing, or catch audit/outbox errors and treat approval as successful when the contract requires them to coexist with the decision.

If a persistence failure has marked the transaction rollback-only, do not catch a unique-constraint error and run further queries to return a result as if the transaction were still healthy. Roll back and perform a fresh guarded read/retry depending on the persistence strategy.

## 12. Reusing use cases across different caller types

### 12.1. Controllers serve as protocol adapters

The controller constructs `ApprovePurchaseCommand` from path/body and calls the `PurchaseApprovalService` bean; it does not set `approvedBy` itself or save entities after the service returns. Response and error mapping live in the adapter.

Never deserialize JSON directly into an entity containing status, price, tenant, and approval fields. Commands expose only parameters the use case permits callers to control.

### 12.2. Consumers and jobs need their own identity models

Durable jobs must not read `requesterId` from a payload and treat it as the logged-in user. Identify which model the worker executes under:

| Model | Basis for permitting execution |
| --- | --- |
| Service-owned state changes | Service identity with restricted permissions, tenant scope, and target object |
| Continuing an already-accepted user decision | Durable command/approval, revision, continuation preconditions, and defined policy |
| Acting on a user's behalf | Bounded delegation evidence with expiration, scope, and revocation rules |
| Operator replay | Dedicated replay permission plus command/workflow/idempotency checks |

The illustrative service uses `CurrentActor` from context, suitable for authenticated callers. If workers use another identity path, design corresponding inbound adapters and application entry points that reuse necessary policies/domain logic. Never delete annotations or add a `skipSecurity=true` flag so a job can run.

Missing context must be rejected per contract, never falling back to admin/system. In-process background tasks need controlled context propagation and cleanup; queued jobs must authenticate producers/consumers and delegation data rather than serializing raw credentials or `SecurityContext` for indefinite privilege retention.

## 13. Audits and outbox reflect committed decisions

### 13.1. Server-determined actor at the point of action

Approval audits should contain enough data to answer who did what to which content:

```text
tenantId, requestId, revisionId
actorAccountId, actorKind
action, decision, reasonCode
commandReference, policyVersion
recordedAt, correlationId
initiatedBy / executedBy / onBehalfOf when delegated
```

Never log actor from `approverId` in a DTO. With workers, the initiator and executing service may differ; preserve both roles rather than logging as if the user had just logged in and approved again.

Never log raw bearer tokens, sessions, or credentials. Idempotency keys are command-correlation keys per contract, not authentication proof or secrets that substitute for access rights.

In the example, success audits commit alongside the decision. When retaining evidence of rejections, do not rely solely on audit rows inside the very transaction that rolls back. Use an appropriate telemetry/audit path for denials with minimal data and without producing a false success approval.

### 13.2. Outbox avoids dispatching effects before write outcomes are known

`appendPurchaseApproved` writes only an event with a stable ID. Post-commit, a publisher reads that event to call downstream systems. If the approval transaction rolls back, no approval-success outbox event may remain.

The publisher may redeliver the same event ID after network errors or restarts; consumers must detect duplicate deliveries when target effects require deduplication. Do not generate a new event ID for each retry of the same event.

Calling external services directly inside a transaction does not roll those effects back with the database. If funds were already deducted before local commit failed, the application needs a reconciliation/compensation process or appropriate protocol; turning the exception into a 500 does not fix it.

Post-commit hooks can be useful for best-effort notifications per chosen guarantees, but are not themselves durable queues. Effects that must never be lost on process crash require durable persistence and corresponding retries.

## 14. Rejection contracts and bulk operations

### 14.1. Rejections must halt the use case

| Scenario | Required behavior |
| --- | --- |
| Missing identity or anonymous | Do not execute command; adapter demands authentication per protocol |
| Missing authority at method security | Do not execute the protected operation's body |
| Account/membership/object permission no longer valid | Do not create approval or leak out-of-scope data |
| Unprocessable principal or policy | Fail closed, log integration error; never permit by default |
| Self-approval | No state transition; reason code for testing/audit per policy |
| Invalid revision or state | Do not alter approved content or skip workflow steps |
| Reused key with different intent | Conflict rejection; do not overwrite committed command result |
| Persistence/commit error | Do not report partial success; retry per error classification |

Controllers/error handlers map exceptions to API responses per contract: authentication error, unauthorized, not found, or business conflict. Responses must not disclose owner, amount, or status of an out-of-scope object.

Never return a “default success” result when authorization fails. Similarly, do not catch all exceptions in the application service and return `approved=false` if callers could interpret the command as validly handled and stop retrying even though the transaction never reached a committed state.

### 14.2. Bulk operations must not create shortcuts

An API approving a list must verify permissions, tenant, revision, and workflow for each object. Having permission to call a bulk endpoint does not imply every ID in the list is approved for that caller.

Choose an explicit contract:

- **All-or-nothing atomic:** commit only if every object satisfies all conditions; consistent lock ordering to minimize deadlocks.
- **Per-item results:** each item has clear transaction boundaries, result status, and deduplication; error details still honor non-disclosure policies.

Do not silently filter out unauthorized items and report “all approved successfully”. When partial results are allowed, responses must accurately reflect committed actions and only the information the caller is permitted to know.

## 15. Testing enforcement at the right boundaries

### 15.1. Distinguishing three categories of evidence

| Test layer | What it proves |
| --- | --- |
| Domain/policy unit tests | Non-self-approval, revision, state, and permission rules given proper inputs |
| Integration tests invoking Spring beans | Method security/proxy, transactions, and persistence actually take effect |
| HTTP/message integration tests | Authentication, input mapping, context, and execution path to the use case work properly |

A unit test calling a service constructed with `new` does not prove annotations are active. Conversely, an HTTP test receiving 403 due to missing CSRF does not prove the non-self-approval rule ran.

### 15.2. Testing missing authority on direct bean calls

The following is a method inside a Spring integration test. The harness must enable method security, provide an appropriate transaction manager, inject the real `PurchaseApprovalService` through its proxy, and use mock ports to observe calls. `service` is not a mock; the port fields are dependencies injected into that bean.

```java
@Test
@WithMockUser(authorities = "PURCHASE_READ")
void directServiceCallWithoutApproveAuthorityIsRejected() {
    var command = new ApprovePurchaseCommand(
        UUID.randomUUID(),
        UUID.randomUUID(),
        "deny-before-body"
    );

    assertThrows(
        AccessDeniedException.class,
        () -> service.approve(command)
    );

    verifyNoInteractions(
        currentActor,
        requests,
        approvalAccess,
        commandLog,
        audit,
        outbox
    );
}
```

`@WithMockUser` creates test authentication; the default principal is Spring Security `User`, not the application's custom principal. [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/7.0/servlet/test/method.html).

The test above is intentionally blocked before calling `CurrentActor`, so no custom principal mapping is needed. For tests that enter the body, create a principal matching the contract and an actor with valid account/membership; otherwise, the test may fail early at identity resolution without testing the intended check.

### 15.3. Testing non-self-approval and verifying post-rollback data

The next harness uses a test database, real beans, and committed fixtures. `securityFixtures.runAs` sets up test authentication with a principal supported by `CurrentActor`, then clears/restores the context in `finally`. `inspect` reads committed data in an independent transaction rather than checking entities lingering in the prior call's persistence context.

```java
@Test
void requesterCannotApproveOwnRequestThroughApplicationService() {
    var f = fixtures.committedSubmittedRequestCreatedByAlice();
    var before = inspect.committedBusinessSnapshot(f.requestId());
    var command = new ApprovePurchaseCommand(
        f.requestId(),
        f.revisionId(),
        "alice-self-approval"
    );

    securityFixtures.runAs(
        f.alicePrincipal(),
        "PURCHASE_APPROVE",
        () -> {
            var failure = assertThrows(
                ApprovalRuleViolation.class,
                () -> service.approve(command)
            );
            assertEquals("SELF_APPROVAL_FORBIDDEN", failure.getMessage());
        }
    );

    assertEquals(before, inspect.committedBusinessSnapshot(f.requestId()));
    assertEquals(0, inspect.approvalSuccessAuditCount(f.requestId()));
    assertEquals(0, inspect.approvalOutboxCount(f.requestId()));
    assertEquals(0, inspect.completedApprovalCommandCount(f.requestId()));
}
```

The fixture must grant Alice valid authority and object permissions under `ApprovalAccess` so the domain genuinely evaluates the non-self-approval rule. Rejection audit records, if any, are not the success audits counted here.

This is a test pattern to wire into a project harness; fixture factories and inspectors represent clear responsibilities, not built-in Spring APIs. Do not wrap the test in an outer transaction that accidentally hides code committing separately; observe the use case's own commit/rollback as well as any external service fakes if present.

### 15.4. Abuse scenario matrix

| Scenario | Evidence to verify |
| --- | --- |
| Spoofed `approverId` or tenant in body/header | Actor and tenant still come from server sources; never approved under forged identity |
| Has authority, but object outside tenant/unit | Data unchanged; command results outside permissions not disclosed |
| Account or membership disabled | Policy rejects even if token still carries old authority |
| Creator attempts self-approval | Exact reason code; no new approval, completed command, or outbox |
| Price edited after approver reviewed | Stale revision rejected; new content not accidentally approved |
| Object cancelled or not yet submitted | Does not jump straight to `APPROVED` |
| Resent with same scope/key and intent | Old result returned; one business effect, one outbox event |
| Same scope/key but different revision | Idempotency conflict; stored result unchanged |
| Different actor uses the same key string | Does not receive the prior actor's result; separate permission check |
| Two different keys approve the same revision | No second decision committed |
| Mandatory outbox/audit write fails | State transition and completed command roll back together |
| Invoked from controller, consumer, batch | Traverses policy-enforced entry point; no shortcut update method |
| Self-invocation or service created via `new` | Architecture/tests detect paths bypassing required interceptors |
| Consumer redelivers same event | Target effect honors deduplication contract |

### 15.5. Concurrency tests require multiple real transactions

For two commands sharing a key, commit the fixture first; each test worker holds its own authentication and invokes the bean in its own transaction. Use a barrier before calling the service to induce contention and use bounded timeouts, rather than sleeping and assuming a race occurred.

Once transactions finish and transient errors are retried per contract, verify one durable approval result, one completed command for the scope, one success audit, and one business outbox record. With two different keys, still only one valid state transition occurs.

Do not place a barrier after each worker has acquired the same exclusive lock: the first worker may wait for the second while the second cannot acquire the lock. Design test synchronization points to match the concurrency mechanism under test.

Testing permission-revocation races or shared budgets requires the two corresponding transaction types and verifies the commitments in Section 8. A concurrent approval test on the same request does not prove those other two invariants.

## 16. Applied exercise

A purchasing system has the following characteristics:

- Controller checks role `APPROVER`, then calls `updateStatus(id, "APPROVED")`.
- Request body accepts `approverId`, `tenantId`, and `approvedAmount` from the client.
- CSV import calls the repository directly to mark requests approved.
- Service uses `@PostAuthorize` to check ownership after updating.
- Audit is sent over HTTP before the local transaction commits.
- On client retry, the system creates a new command and emits a new event.

Perform the following steps in order:

1. Identify all entry points capable of altering approval state and all fields requiring protection.
2. Design a command containing only necessary intent; choose authoritative sources for actor, tenant, price, and revision.
3. Write an application service separating method security conditions, object permissions, and domain invariants.
4. Choose transaction boundaries and a concurrency strategy; identify which data remains unprotected if only a single request is locked.
5. Define key scope, intent, replay results, and policy when permissions have been revoked.
6. Move external effects to a design with appropriate delivery guarantees; separate success audits from denial audits.
7. Fix the import/batch path using a policy-enforced entry point rather than adding a flag to skip checks.
8. Write tests covering direct bean invocation, forged actor, cross-tenant, stale revision, duplicate requests, and failed transactions.

Completion criteria are that every execution path permitted to produce the same effect enforces the defined policy, decisions bind to the exact actor and content, and rejections leave no unauthorized business side effects behind. Evidence must include committed data and external effects, not merely status codes or the presence of annotations.
