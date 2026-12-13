# Specification Pattern — Specifying Conditions to Protect Business Logic

This lesson belongs to the **Implementation Patterns** chapter of the business logic security module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). The topic is how to express business conditions as named, composable, testable specifications, and then enforce them on the right data and the right update paths.

A system may check roles at the API layer yet still allow users to self-approve their own requests, approve objects outside their tenant, or approve modified amounts. When conditions are scattered across controllers, batches, and consumers, each entry point easily implements a slightly different version of the same rule.

The **Specification pattern** separates the condition "does an object/context satisfy a requirement" from the object being evaluated and the operation acting on that result. The original paper by Eric Evans and Martin Fowler describes specifications via candidate evaluation, along with implementations in code, parameters, and composition. [Evans & Fowler: Specifications](https://www.martinfowler.com/apsupp/spec.pdf).

In this lesson, the candidate is **the context of a refund approval attempt**, consisting of a verified actor, a server-loaded request, an evaluation timestamp, and the versions viewed by the approver. Specifications express the decision; they do not by themselves provide authentication, transactions, locking, or idempotency.

Java examples use Java 21 syntax. Persistence references cite Spring Data JPA 4.0 and PostgreSQL 18 as illustrative anchors, without inferring project configuration or versions from the module name.

After this lesson, you should be able to:

- Break an approval rule into conditions meaningful within the business domain.
- Combine `AND`, `OR`, and `NOT` while preserving mandatory constraints such as tenant isolation and separation of duties.
- Evaluate against facts from trustworthy sources without trusting permission flags or prices from the client.
- Place specifications in the use case and protect consistency between checks and updates.
- Distinguish domain specifications from Spring Data JPA query specifications.
- Design denial reasons, audits, and tests for logic abuse scenarios.

## 1. Why Do We Need Named Specifications?

Suppose a checker is allowed to approve a refund request when all of the following conditions hold simultaneously:

~~~text
The actor has an active membership in the request's tenant.
The actor holds the refund.approve permission for the scope under consideration.
The approver is different from the creator according to a trustworthy person identity.
The amount and currency fall within the checker's authority limit.
The request is pending approval and its approval deadline has not expired.
The row version and content version match the data viewed by the approver.
~~~

If the same conditions are rewritten across three controllers, a batch job, and an admin script, updating policy in one place can miss another. Naming them such as `SameTenant`, `IndependentChecker`, or `WithinApprovalLimit` clarifies which conditions require review and which data requires testing.

A specification should answer a single question. For example, `WithinApprovalLimit` compares the request amount against the granted limit; it does not simultaneously send emails, update balances, or mark the request approved.

### 1.1. Separating Related Responsibilities

| Responsibility | Question | Example |
|---|---|---|
| Input validation | Is the command well-formed? | Valid ID type, non-negative expected version |
| Authentication | Who is the caller? | Verified token mapped to an internal identity |
| Authorization policy | What may the actor do on this object? | Matching tenant, approval permission, scope, and limit |
| Transition precondition | Can the object transition state right now? | Pending approval, within deadline, matching version |
| Domain invariant | What must always hold when changing state? | Approval bound to exact revision, no self-approval, valid amount |
| Concurrency control | Is the decision still valid when writing data? | Locking, conditional update, versioning, or appropriate serialization |

A specification can represent part of the conditions in authorization or transition checks. The system still needs a place that mandates using the result before mutation. A class named `CanApproveSpecification` cannot protect an endpoint that calls the repository directly.

### 1.2. When Is an `if` Statement Enough?

A local, rarely changing condition used in only one place can stay an `if` statement or a clearly named method. Specifications are helpful when conditions need reuse, policy-driven composition, independent evaluation, or testing across many variants.

There is no need to create dozens of classes just to wrap individual comparisons. What matters is the condition's contract and its enforcement point, not the number of abstractions.

## 2. Logical Combinators Are Part of the Security Policy

| Combinator | Meaning on Complete Data | Example |
|---|---|---|
| `A AND B` | Both conditions are mandatory | Matching tenant and approval permission |
| `A OR B` | Either branch suffices for the combined condition | Belongs to processing group A or processing group B within the same tenant |
| `NOT A` | Negates a proposition with well-defined meaning | Not the same person identity as the maker |

### 2.1. A Misplaced OR Can Open Cross-Tenant Access

Suppose `T` is matching tenant, `O` is assigned to the object, and `S` is supervisor. If supervisors may handle every request **within their own tenant**, the correct expression is:

~~~text
T AND (O OR S)
~~~

The following expression opens a supervisor path that bypasses the tenant check:

~~~text
(T AND O) OR S
~~~

| T | O | S | `(T AND O) OR S` | `T AND (O OR S)` |
|---|---|---|---|---|
| false | false | true | true — cross-tenant bypass | false |
| true | false | true | true | true |
| true | false | false | false | false |
| true | true | false | true | true |

In Java, method chaining `sameTenant.and(assigned).or(supervisor)` produces the wrong expression above. No operator precedence rule automatically converts that call chain into the intended grouping.

A structure that is easier to review is:

~~~java
BusinessSpec<ApprovalContext> mandatoryScope = sameTenant.and(activeMember);
BusinessSpec<ApprovalContext> eligibleAssignee = assigned.or(supervisor);
BusinessSpec<ApprovalContext> allowed = mandatoryScope.and(eligibleAssignee);
~~~

An assignee exception does not implicitly waive tenant, state, independent checker, or limit checks. Each exception must specify which condition it replaces. For emergency procedures, use a dedicated use case and separate evidence instead of appending `or(isAdmin)` to the entire policy.

### 2.2. Never Turn "Unknown" Into "Allowed"

A blacklist lookup call may fail. At that moment, the system does not know whether the caller is on the blacklist. If an exception is caught and `isBlacklisted` returns `false`, then calling `isBlacklisted.not()` turns the result into `true`.

With the boolean API in this lesson, mandatory facts must be complete and valid **before** evaluation. Fact-loading failures or evaluation errors must halt the use case before mutation; never turn an error into a result that negation can convert into permission. Infrastructure errors and business denials can be distinguished in response contracts and logs, yet neither permits an unapproved effect.

If a domain genuinely needs three states `ALLOW`, `DENY`, and `INDETERMINATE`, define a dedicated combining table and produce effects only when the final outcome is `ALLOW`. Never apply a boolean `not()` to an indeterminate state. Avoid negating a composite authorization policy to build a policy for another action; "not allowed to approve" does not mean "allowed to cancel".

## 3. Implementing a Minimal Domain Specification in Java

The interface below is application-defined code. It has no dependency on Spring or persistence:

~~~java
import java.util.Objects;

@FunctionalInterface
public interface BusinessSpec<T> {
    boolean isSatisfiedBy(T candidate);

    default BusinessSpec<T> and(BusinessSpec<? super T> other) {
        Objects.requireNonNull(other, "other");
        return candidate -> isSatisfiedBy(candidate)
                && other.isSatisfiedBy(candidate);
    }

    default BusinessSpec<T> or(BusinessSpec<? super T> other) {
        Objects.requireNonNull(other, "other");
        return candidate -> isSatisfiedBy(candidate)
                || other.isSatisfiedBy(candidate);
    }

    default BusinessSpec<T> not() {
        return candidate -> !isSatisfiedBy(candidate);
    }
}
~~~

Java already provides `Predicate<T>` with `test`, `and`, `or`, and `negate`; it can be used if the naming and contract fit. `Predicate`'s `and`/`or` methods short-circuit and propagate exceptions to the caller. [Java SE 21: Predicate](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/function/Predicate.html).

`BusinessSpec` uses the name `isSatisfiedBy` to clarify domain intent. The combinators in this sample also short-circuit: the right-hand branch might not execute. Therefore:

- Do not place mandatory audit writes, counter increments, or provider calls inside a leaf specification.
- Do not rely on every leaf running to load facts needed by a subsequent leaf.
- Do not place arbitrary database queries or HTTP calls inside individual predicates and expect constant cost.
- Do not catch exceptions inside a leaf to return an arbitrary boolean.

Each evaluation should use the same snapshot, the same timestamp, and the same policy parameter set. If one leaf reads its own `Instant.now()` and another reads a newly mutated entity, the combined result no longer describes a consistent context.

A specification can be a lambda, class, or record holding immutable parameters. For example, `WithinApprovalLimit(limit, currency)` fits when the same rule uses multiple configurations. Never mutate shared parameters inside a singleton to serve individual requests; caller data must belong to the invocation's own context.

## 4. The Candidate Consists of Server-Resolved Facts

The context should not just be the `RefundRequest` entity, because approval authority also depends on the actor, tenant, authority limits, and timestamp. Nor should it be a client DTO self-declaring an actor or `canApprove = true`.

The illustrative types below go into corresponding Java files when implemented. Their constructors only check basic completeness/shape; verifying data sources belongs to adapters and application services.

~~~java
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public record ActorFacts(
        UUID personId,
        UUID tenantId,
        boolean membershipActive,
        Set<String> permissions,
        long approvalLimitMinor,
        String limitCurrency) {
    public ActorFacts {
        Objects.requireNonNull(personId, "personId");
        Objects.requireNonNull(tenantId, "tenantId");
        permissions = Set.copyOf(permissions);
        Objects.requireNonNull(limitCurrency, "limitCurrency");
        if (approvalLimitMinor < 0) {
            throw new IllegalArgumentException("Negative approval limit");
        }
    }
}
~~~

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record RefundFacts(
        UUID requestId,
        UUID tenantId,
        UUID makerPersonId,
        String state,
        long rowVersion,
        long contentVersion,
        long amountMinor,
        String currency,
        Instant approvalDeadline) {
    public RefundFacts {
        Objects.requireNonNull(requestId, "requestId");
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(makerPersonId, "makerPersonId");
        Objects.requireNonNull(state, "state");
        Objects.requireNonNull(currency, "currency");
        Objects.requireNonNull(approvalDeadline, "approvalDeadline");
        if (rowVersion < 0 || contentVersion < 0 || amountMinor <= 0) {
            throw new IllegalArgumentException("Invalid refund facts");
        }
    }
}
~~~

~~~java
import java.time.Instant;
import java.util.Objects;

public record ApprovalContext(
        ActorFacts actor,
        RefundFacts refund,
        long expectedRowVersion,
        long reviewedContentVersion,
        Instant evaluatedAt) {
    public ApprovalContext {
        Objects.requireNonNull(actor, "actor");
        Objects.requireNonNull(refund, "refund");
        Objects.requireNonNull(evaluatedAt, "evaluatedAt");
        if (expectedRowVersion < 0 || reviewedContentVersion < 0) {
            throw new IllegalArgumentException("Invalid reviewed version");
        }
    }
}
~~~

### 4.1. Sources for Each Group of Facts

| Facts | Authoritative Source Required | What to Avoid |
|---|---|---|
| Person identity, tenant membership | Verified principal combined with server-side mapping/membership | Comparing client-supplied account IDs and treating that as human separation |
| Permissions and granted limit | Policy/grant store or claims accepted under contract and allowed staleness | Accepting `approvalLimit` or role from the body |
| Amount, currency, maker, state, version | Server-loaded request within verified scope | Checking price from the request and updating a different amount in the database |
| Expected row/content version | Client command, used to compare against server data | Treating a matching version as proof of authorization |
| Evaluation timestamp | Server clock captured once under the time contract | Using client date/time to extend the approval window |

`Set.copyOf` prevents the snapshot from being mutated through the original permissions collection. Records do not make fake data trustworthy: arbitrary code can still construct any `ActorFacts`. Do not bind HTTP requests directly into these fact types.

The sample represents money as integer minor units according to the application's currency contract; comparisons only happen when currencies match. Do not assume every currency has two decimal places. If currency conversion is involved, the exchange-rate source, rounding rules, and rate version must be explicit parts of the decision.

A String `state` keeps the example concise; unrecognized states will not satisfy the pending-approval rule. In a full domain model implementation, enums/state types and corresponding migration policies can be used.

## 5. Composing the Approval Policy from Small Specifications

The specifications below use the three records from Section 4. The sample assumes the `refund.approve` grant applies across the verified tenant along with the checker's limit. If the system also scopes permissions by branch, assigned group, or refund type, corresponding facts and rules must be added; a coarse action permission does not express those scopes on its own.

~~~java
public final class ApprovalSpecs {
    private ApprovalSpecs() {}

    private static final BusinessSpec<ApprovalContext> SAME_TENANT = c ->
            c.actor().tenantId().equals(c.refund().tenantId());

    private static final BusinessSpec<ApprovalContext> ACTIVE_MEMBER = c ->
            c.actor().membershipActive();

    private static final BusinessSpec<ApprovalContext> HAS_APPROVE_GRANT = c ->
            c.actor().permissions().contains("refund.approve");

    private static final BusinessSpec<ApprovalContext> INDEPENDENT_CHECKER = c ->
            !c.actor().personId().equals(c.refund().makerPersonId());

    private static final BusinessSpec<ApprovalContext> WITHIN_LIMIT = c ->
            c.actor().limitCurrency().equals(c.refund().currency())
            && c.refund().amountMinor() <= c.actor().approvalLimitMinor();

    private static final BusinessSpec<ApprovalContext> PENDING = c ->
            "PENDING_APPROVAL".equals(c.refund().state());

    private static final BusinessSpec<ApprovalContext> SAME_ROW_VERSION = c ->
            c.refund().rowVersion() == c.expectedRowVersion();

    private static final BusinessSpec<ApprovalContext> REVIEWED_CONTENT = c ->
            c.refund().contentVersion() == c.reviewedContentVersion();

    private static final BusinessSpec<ApprovalContext> BEFORE_DEADLINE = c ->
            c.evaluatedAt().isBefore(c.refund().approvalDeadline());

    public static BusinessSpec<ApprovalContext> actorMayApprove() {
        return SAME_TENANT
                .and(ACTIVE_MEMBER)
                .and(HAS_APPROVE_GRANT)
                .and(INDEPENDENT_CHECKER)
                .and(WITHIN_LIMIT);
    }

    public static BusinessSpec<ApprovalContext> transitionIsValid() {
        return PENDING
                .and(SAME_ROW_VERSION)
                .and(REVIEWED_CONTENT)
                .and(BEFORE_DEADLINE);
    }

    public static BusinessSpec<ApprovalContext> mayApprove() {
        return actorMayApprove().and(transitionIsValid());
    }
}
~~~

Separating `actorMayApprove` from `transitionIsValid` helps the application service distinguish actor permissions from mutable state conditions. When a caller is not even authorized to know a request exists, do not return transition details to that caller.

### 5.1. Key Contracts of the Sample

- `membershipActive` is the resolved membership specifically for `actor.tenantId`, not a system-wide active flag.
- `personId` represents the human being under a trustworthy mapping; one person creating two accounts does not become two independent approvers.
- `WITHIN_LIMIT` checks matching currency before comparing. The sample does not grant approval by converting currencies or allowing negative limits.
- The deadline is an exclusive boundary: at exactly `approvalDeadline`, the rule returns `false`. This time boundary should be documented in business specifications.
- `reviewedContentVersion` sent by the client is only meaningful when compared against the server version. It does not prove the actor actually read every field in the UI.

Any material content change—such as amount, currency, or recipient—must increment the content version under the server contract. Approvals must record the approved revision/snapshot. If a path modifies the recipient without incrementing the version, `REVIEWED_CONTENT` cannot detect that modification.

`mayApprove` is the combined answer for current facts. A `true` result must never be retained indefinitely for another request, another actor, or another update.

## 6. Placing Evaluation at the Use-Case Boundary and Protecting Until Write

### 6.1. Desired Execution Flow

~~~text
Command from HTTP / batch / consumer
  → Authenticate caller and resolve permitted tenant
  → Begin transaction per infrastructure contract
  → Load actor/policy facts and request within proper scope
  → Check object-level permissions with specification
  → Check state, version, content, and deadline
  → Aggregate executes valid transition
  → Persist request + approval + evidence consistently
  → Commit
~~~

The Java pseudocode below illustrates orchestration; `transactions`, resolver, repository, aggregate, receipt, and exceptions are application-defined ports/types. `transactions.required` denotes running the body inside a transaction that rolls back on failure, not a default Spring API name.

~~~java
public ApprovalReceipt approve(ApproveCommand command) {
    return transactions.required(() -> {
        ActorFacts actor = actorResolver.requireCurrentFacts();

        RefundRequest request = refunds
                .lockByTenantAndId(actor.tenantId(), command.requestId())
                .orElseThrow(RequestNotVisibleException::new);

        ApprovalContext context = new ApprovalContext(
                actor,
                request.toFacts(),
                command.expectedRowVersion(),
                command.reviewedContentVersion(),
                clock.instant());

        if (!ApprovalSpecs.actorMayApprove().isSatisfiedBy(context)) {
            throw new ForbiddenOperationException();
        }
        if (!ApprovalSpecs.transitionIsValid().isSatisfiedBy(context)) {
            throw new InvalidTransitionException();
        }

        ApprovalReceipt receipt = request.approve(
                actor.personId(),
                context.refund().contentVersion(),
                context.evaluatedAt());

        refunds.save(request);
        evidence.append(receipt, actor, "refund-approval-v1");
        return receipt;
    });
}
~~~

`ApproveCommand` only needs the request ID and required expected versions, never taking actor, permissions, or amount as sources of truth. `request.toFacts()` must reflect the exact aggregate being updated. `approve` creates an approval bound to the right request, tenant, revision, checker, and timestamp; it does not directly trigger a payout.

The aggregate still enforces the invariants and transitions it owns, such as approving only from the pending state and binding the approval to the exact content version. Pure specifications can be reused there where appropriate. The aggregate does not need to access `SecurityContext` to discover the caller; the application service passes the resolved identity and required facts to domain behavior.

The sample's contract requires request, approval, and success evidence to be saved in the same transactional resource. If evidence or events go to an external service, a separate consistency design—such as an outbox—is required. Do not treat method names like `save` or `lockByTenantAndId` as proof that the infrastructure actually implemented transactions or locking properly.

### 6.2. The Time-of-Check to Time-of-Use Problem on Mutated Data

~~~text
T1: reads request with amount 100, checker limit is 200 → specification permits.
T2: modifies request to 1,000 and commits.
T1: writes approval for the current request without checking version → invalid approval.
~~~

T1's specification may have been completely accurate for the old snapshot. The bug lies in applying that result to different data. Two common approaches exist:

| Approach | What Must Be Guaranteed |
|---|---|
| Lock request then evaluate | Read fresh data after acquiring the lock; hold the lock until transaction end; all write paths must obey the database concurrency mechanism |
| Optimistic/conditional write | The write verifies the evaluated version/state; if no longer matching, do not commit approval and reload for a fresh decision |

PostgreSQL's row lock `FOR UPDATE` blocks conflicting updates/locks on the same row until the transaction finishes. Isolation levels and concurrency errors still need handling according to the real configuration. [PostgreSQL 18: Row-Level Locks](https://www.postgresql.org/docs/18/explicit-locking.html#LOCKING-ROWS).

An illustrative conditional update for the state/version portion:

~~~sql
UPDATE refund_request
SET state = 'APPROVED',
    approved_content_version = content_version,
    row_version = row_version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :request_id
  AND state = 'PENDING_APPROVAL'
  AND row_version = :evaluated_row_version
  AND content_version = :evaluated_content_version;
~~~

You must verify that the updated row count equals one. If it is zero, do not record success; if an approval was inserted earlier in the same transaction, the transaction must roll back when this update fails. This SQL example only protects the explicitly listed conditions; it does not implement the full policy, deadline, membership, aggregate limit, or approval evidence.

If expected versions from the context are used in conditional writes, those versions must represent every relevant change to the request. Time guards also require a well-defined effective timestamp: the sample checks at decision time, which does not automatically guarantee the deadline still holds at commit or when a worker executes much later.

### 6.3. Invariants Spanning More Than One Request

Two individual requests may each satisfy `amount <= checkerLimit`, yet their sum exceeds the remaining budget. A specification checking sums via ordinary snapshot reads does not prevent two transactions from consuming the same budget concurrently.

You need a consistent update mechanism on the limit resource, reservation/conditional decrement, or an isolation and retry strategy matching the invariant. Locking a single request does not automatically lock memberships, policy tables, or aggregate balances.

Grant revocation also requires an explicit effective-time contract. If permission must remain valid up to the moment of update, reading/checking permission versions must be coordinated with both the write path and the revocation path. Recording the policy version in an audit aids traceability; it does not eliminate races by itself.

## 7. Domain Specifications and Spring Data JPA Specifications

Spring Data JPA provides `Specification<T>` to build Criteria API predicates and `JpaSpecificationExecutor` to execute queries. This is a persistence-layer query condition tool; the reference below cites the `Specification` API in the 4.0 documentation branch. [Spring Data JPA 4.0: Specifications](https://docs.spring.io/spring-data/jpa/reference/4.0/jpa/specifications.html).

| Aspect | `BusinessSpec<ApprovalContext>` in This Lesson | `org.springframework.data.jpa.domain.Specification<RefundEntity>` |
|---|---|---|
| Input data | Actor + request facts + timestamp + versions | Root/query/CriteriaBuilder to construct a query predicate |
| Direct result | Boolean on a provided context | Predicate used by the provider when generating a query |
| Primary responsibility | Express domain conditions to evaluate | Filter/select rows in the database |
| Concurrency and commit | Not provided automatically | Not provided automatically just by being named Specification |
| Persistence dependency | Not required | Yes |

Do not confuse the two interfaces or pull JPA Criteria into pure policies just to share a name. Distinct names such as `RefundApprovalSpecs` and `RefundQuerySpecs` can be used.

### 7.1. Queries With Mandatory Tenant Scope

The example below assumes the entity has a `UUID` `tenantId` property and a `String` `state` property. `RefundEntity` is an application-defined entity.

~~~java
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.jpa.domain.Specification;

public final class RefundQuerySpecs {
    private RefundQuerySpecs() {}

    public static Specification<RefundEntity> inTenant(UUID verifiedTenant) {
        Objects.requireNonNull(verifiedTenant, "verifiedTenant");
        return (root, query, cb) ->
                cb.equal(root.get("tenantId"), verifiedTenant);
    }

    public static Specification<RefundEntity> pendingApproval() {
        return (root, query, cb) ->
                cb.equal(root.get("state"), "PENDING_APPROVAL");
    }
}
~~~

~~~java
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;

public interface RefundRepository
        extends JpaRepository<RefundEntity, UUID>,
                JpaSpecificationExecutor<RefundEntity> {
}
~~~

With that repository, an illustrative query is:

~~~java
var scoped = RefundQuerySpecs.inTenant(verifiedTenant)
        .and(RefundQuerySpecs.pendingApproval());
var page = repository.findAll(scoped, pageable);
~~~

The tenant passed in must be verified against the principal. User-selected filters may only narrow results inside the mandatory scope. Never attach `.or(userFilter)` outside the tenant condition, omit the tenant filter when tenant is absent, or use a null return value to stand in for a mandatory tenant condition.

A scoped query reduces the risk of loading cross-tenant data, yet a request "pending approval in the tenant" could still have been created by the checker themselves or exceed their authority limit. It is not enough on its own to authorize an approval command.

### 7.2. Do Not Assume Java and SQL Predicates Are Equivalent

A domain model may enforce non-null fields while legacy database rows still contain nulls. SQL uses three-valued logic: `NOT NULL` comparisons can still evaluate to unknown rather than true. Evaluation order of SQL operands is also not guaranteed to match Java's short-circuit chaining. [PostgreSQL 18: Logical Operators](https://www.postgresql.org/docs/18/functions-logical.html).

When translating a rule into a query, verify corresponding handling of nulls, joins, timezones, currencies, precision, and collation. Never put a side-effecting SQL function in a query expecting the tenant predicate to always run before it.

If a query only suggests a list of potentially approvable items, treat the results as a read-time hint and re-check inside the command. If a query serves as a read-authorization boundary, projections, counts, aggregations, and pagination must all enforce the same scope.

When two implementations are claimed to be equivalent, verify them against the same suite of business cases. Do not assume that because both are named `Specification`, a Java lambda translates cleanly to SQL or carries identical semantics.

## 8. Denial Reasons and Audits Must Not Alter Policy Outcomes

A boolean answers "is it satisfied", yet operations often need to know which rule blocked the request. You can enrich the decision result with action, decision ID, rule code, and policy version, or use a named rule tree rather than metadata-free lambdas.

| Internal Rule Code | Meaning | Safe Public Message Option |
|---|---|---|
| `TENANT_SCOPE_MISMATCH` | Request is outside verified scope | Not found or not permitted per API contract |
| `APPROVE_GRANT_MISSING` | Lacks permission for the action | Operation not permitted |
| `SAME_PERSON_AS_MAKER` | Fails independent checker requirement | Not permitted to approve this request |
| `APPROVAL_LIMIT_EXCEEDED` | Exceeds authority by value/currency | Requires appropriate authority, if caller is allowed to see data |
| `CONTENT_VERSION_STALE` | Content does not match viewed revision | Reload data required, after access permission is confirmed |
| `APPROVAL_WINDOW_CLOSED` | Approval window expired | Cannot approve at this time, if disclosure is permitted |

Do not return all failing conditions to every caller. That list can leak tenant, amount, maker, or state of an object the caller is not permitted to know about.

### 8.1. Semantics When Collecting Reasons

With `A AND B`, one false condition may suffice to deny. With `A OR B`, branch A failing is not an overall denial reason if B succeeds. If returning detailed reasons, preserve the tree structure and combining semantics rather than collecting every failing leaf and concluding deny.

Short-circuiting may skip evaluating some rules. Audits must not claim "all rules passed/ran" when some did not execute. If deep diagnostics are needed for authorized operators, pure rules can be evaluated further on the same facts after access permission has been verified; weigh cost and sensitive data exposure.

Emit decision events in the orchestration layer after obtaining the result, rather than creating side effects inside individual leaves. Success evidence commits in the same business transaction when the design allows. Denial events require a mechanism that survives rollback if attack attempts must be traced; do not expect a row written inside a rolled-back transaction to persist.

The label `refund-approval-v1` in the pseudocode is an illustrative version of policy logic. Real implementations need version management tracking rule changes and should record relevant grant or configuration versions/sources when decision reconstruction is required. Never log bearer tokens, secrets, or complete financial payloads just to explain a boolean.

## 9. Limitations of the Pattern in Real Workflows

### 9.1. Idempotency Is an Update Protocol, Not Just a Predicate

A `NotProcessedYet` rule reading that a command has not yet been processed can return true for two concurrent requests. A specification does not claim keys or guarantee an effect executes only once.

To support retries, the ledger needs an appropriate key scope, such as tenant + actor/delegation scope + action + idempotency key. The key must bind the command fingerprint and minimal result; claiming the key alongside mutation requires consistent coordination and an appropriate unique constraint. The same key with a changed request ID or command payload must be handled as a conflict under the contract.

The branch returning a stored result must still authenticate the caller and check read permissions on the receipt under current scope. Do not blindly apply the `PENDING_APPROVAL` rule to a replay of an already completed command, because the initial success changed state. Separate access checks for reading results from preconditions for creating new transitions; both must have explicit controls.

When dispatching commands to an external provider, deduplication and separate reconciliation are needed for duplicate deliveries or ambiguous timeouts. `mayApprove == true` does not mean the provider receives only one call, and a database transaction cannot roll back an external transfer.

### 9.2. Intentional Reuse Across Actions

`SameTenant` can be reused across read, edit, cancel, or approve flows. Overall policies for each action still differ. Someone permitted to cancel a draft is not implicitly allowed to approve; someone permitted to approve is not implicitly allowed to alter the amount or recipient.

A state machine may declare transitions `DRAFT → PENDING_APPROVAL → APPROVED`. Each transition defines its actor, valid inputs, and guards. Specifications express transition conditions; they do not replace the aggregate blocking nonexistent transitions such as jumping directly from DRAFT to APPROVED.

Every entry point—HTTP, batch, and consumer—must go through the use case or an equivalent enforcement boundary. Consumers require a verified machine/delegation principal; never synthesize a privileged actor from JSON or skip checks just because a command is labeled "internal".

### 9.3. Dynamically Configured Policies Must Preserve Mandatory Boundaries

If rules are assembled from JSON or an admin screen, the system must control who may alter rules, what may be changed, versioning, approval of changes, and configuration rollback. Allowing limit thresholds to be adjusted does not mean allowing the tenant guard to be deleted.

Accept only defined rule types, operators, and fields; enforce bounds on depth, node count, and evaluation cost. Unrecognized rules or missing configuration must never be silently ignored. Never execute arbitrary client-supplied expression strings as privileged code.

Mandatory system-owned rules can be separated from configurable eligibility rules:

~~~text
policy = mandatoryTenantAndIdentityRules
         AND configuredEligibility
         AND mandatoryTransitionRules
~~~

Configuring eligibility also requires an explicit action policy. An OR branch chosen by a tenant administrator must never wrap the entire root and disable mandatory checks.

### 9.4. Caching and Performance Must Preserve Exact Facts

Caching a boolean by `requestId` can reuse another checker's or another revision's result. If decisions must be cached, keys and lifetimes must reflect actor/tenant, action, request/version, grant/policy version, and relevant deadlines, paired with invalidation or bounded staleness.

It is usually easier to control by caching versioned reference data while still re-evaluating sensitive guards at mutation time. For large lists, batch-load required facts instead of letting individual specifications trigger N+1 database queries. Query-level filtering reduces retrieved rows, yet it does not replace evaluating commands on data with appropriate consistency.

## 10. Testing From Rules to Durable Effects

### 10.1. Scenario Coverage Matrix

| Scenario | Expectation |
|---|---|
| Checker distinct from maker, matching tenant, valid permission, matching version, within deadline | Satisfies the sample policy |
| Holds permission but request belongs to another tenant | Denied even when all other conditions pass |
| Same tenant but membership was revoked | Enforces permission validity contract; client flags cannot re-enable it |
| Maker uses a second account sharing the same person identity | Fails independent checker check |
| Amount equal to limit / one minor unit above limit | First passes, second blocked when other rules pass |
| Amount currency differs from limit currency | Not compared as equal units and not permitted by the sample |
| Client modifies `approvalLimit`, `makerId`, or price in body | Does not alter authoritative facts |
| Content version is stale even though caller has permission | Cannot approve new revision using old decision |
| Request is not in pending-approval state | Cannot produce approval transition |
| Timestamp before deadline / at deadline / after deadline | Only before-deadline satisfies the sample's time rule |
| Out-of-tenant supervisor in a policy containing OR | Mandatory tenant guard still denies |
| Membership/policy load failure or missing required facts | No approval created and error never turned into allow via NOT |
| Two transactions evaluate the same version | Cannot commit two invariant-violating transitions |
| Two requests consume the final remaining aggregate budget | Concurrency control protects the total, not just individual requests |
| Key replay from a different actor or different fingerprint | Does not disclose private results and produces no unauthorized effect |
| Invoked via batch/consumer instead of HTTP API | Cannot bypass the corresponding policy and guards |

### 10.2. Unit Test Examples for Pure Policies

The tests below use JUnit Jupiter and the types from Sections 3–5. Fixed UUIDs serve merely as fixture data. This small suite tests several business-meaningful boundaries; it does not replace the full matrix or transaction testing.

~~~java
import java.time.Instant;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ApprovalSpecsTest {
    private static final UUID TENANT_A = new UUID(0, 1);
    private static final UUID TENANT_B = new UUID(0, 2);
    private static final UUID MAKER = new UUID(0, 3);
    private static final UUID CHECKER = new UUID(0, 4);
    private static final UUID REQUEST = new UUID(0, 5);
    private static final Instant NOW = Instant.parse("2026-11-23T03:00:00Z");
    private static final Instant DEADLINE = NOW.plusSeconds(60);

    private ActorFacts actor(UUID tenant, UUID person, long limit) {
        return new ActorFacts(person, tenant, true,
                Set.of("refund.approve"), limit, "VND");
    }

    private RefundFacts refund(long amount) {
        return new RefundFacts(REQUEST, TENANT_A, MAKER,
                "PENDING_APPROVAL", 4, 7, amount, "VND", DEADLINE);
    }

    private boolean allowed(ActorFacts actor, RefundFacts refund,
            long expectedRow, long reviewedContent, Instant at) {
        return ApprovalSpecs.mayApprove().isSatisfiedBy(
                new ApprovalContext(actor, refund,
                        expectedRow, reviewedContent, at));
    }

    @Test
    void amountAtLimitIsAllowedButOneUnitOverIsDenied() {
        var checker = actor(TENANT_A, CHECKER, 5_000);
        assertTrue(allowed(checker, refund(5_000), 4, 7, NOW));
        assertFalse(allowed(checker, refund(5_001), 4, 7, NOW));
    }

    @Test
    void permissionDoesNotAllowCrossTenantApproval() {
        var foreignChecker = actor(TENANT_B, CHECKER, 5_000);
        assertFalse(allowed(foreignChecker, refund(5_000), 4, 7, NOW));
    }

    @Test
    void makerCannotApproveEvenWithGrantAndLimit() {
        var makerWithGrant = actor(TENANT_A, MAKER, 5_000);
        assertFalse(allowed(makerWithGrant, refund(5_000), 4, 7, NOW));
    }

    @Test
    void staleRowOrContentVersionIsDenied() {
        var checker = actor(TENANT_A, CHECKER, 5_000);
        assertFalse(allowed(checker, refund(5_000), 3, 7, NOW));
        assertFalse(allowed(checker, refund(5_000), 4, 6, NOW));
    }

    @Test
    void deadlineIsExclusive() {
        var checker = actor(TENANT_A, CHECKER, 5_000);
        assertTrue(allowed(checker, refund(5_000), 4, 7, NOW));
        assertFalse(allowed(checker, refund(5_000), 4, 7, DEADLINE));
        assertFalse(allowed(checker, refund(5_000), 4, 7,
                DEADLINE.plusSeconds(1)));
    }
}
~~~

If a policy adds a supervisor/assignment branch, add enough combinations to prove an exception branch cannot bypass tenant or independent-checker conditions. Do not add only happy-path tests for the new role.

### 10.3. Testing Integration Boundaries

Boolean unit tests do not prove the application service invokes the rule, the repository locks rows, or rollbacks take effect. You must test real call paths against real data suited to the test environment:

1. Submit an unauthorized command and verify state/version, approval, outbox, and external effects do not change against contract.
2. Coordinate data modification between two steps to test conditional writes/locks; two sequential calls do not represent a race.
3. Force save or evidence persistence to fail and re-read via a fresh transaction/connection to observe post-rollback state.
4. Test HTTP, batch, and consumer entry points to catch policy bypasses.
5. For scoped read queries, check both items and counts/aggregations/pagination, especially when adding joins or OR filters.

A denied request may produce a pre-designed security event, yet it must never produce a successful approval or unintended payout command. Checking HTTP status codes or exception classes alone is insufficient to prove that.

The code snippets are lesson examples; they have not been compiled or executed inside a specific application project during authoring.

## 11. Practice Exercise: Completing a Branch-Scoped Approval Policy

Extend the scenario: a checker may only approve requests in their assigned branch; a supervisor may approve any branch **within their own tenant**. Both must still differ from the maker, stay within limits, and approve the exact pending revision.

1. Identify the additional facts needed, their authoritative sources, and how to bind branch assignments to a tenant. Never take allowed branch lists directly from the request body.
2. Write the logical expression on paper. Clearly separate mandatory conditions from the alternative between an assigned checker and a supervisor.
3. Name the leaves and compose the overall policy. Keep state/version, snapshot, and deadline checks mandatory across every permissive branch.
4. Describe the transaction/version/lock protecting the decision until write time; explicitly state how concurrent assignment revocation is handled.
5. Write test cases for an out-of-tenant supervisor, a same-tenant checker on the wrong branch, a maker with a supervisor role, modifying the recipient after opening the screen, and two concurrent approvals.
6. Design the public denial result alongside internal evidence, and show how the replay path checks receipt read permissions.

Deliverables should include the policy expression, clearly sourced facts, use-case enforcement points, and observable effect assertions. When reviewing a Specification design, verify all three points: **right conditions, trustworthy evaluation data, and timely enforcement before effect**.
