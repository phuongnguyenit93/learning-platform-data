# Authorization Decision Object — Modeling Authorization Decision Outcomes

## 1. Objective in Business Logic Security

Within the **Implementation Patterns** chapter, the authorization decision object pattern models an authorization outcome as structured data. Rather than returning only `true` or `false`, the policy returns an object expressing the verdict, reason, evaluated scope, and relevant execution conditions.

This pattern helps when an application must prevent self-approval, cross-tenant operations, over-limit approvals, or reusing stale check results. It tells the application service why an action was permitted, which exact data the decision applies to, and what obligations must be fulfilled before reporting success.

After this lesson, learners should be able to:

- Design an immutable authorization outcome with explicit states and deny-by-default semantics.
- Bind decisions to actor, tenant, action, resource, and data snapshots.
- Distinguish an authorization decision from business execution outcomes.
- Handle mandatory obligations, policy errors, expired decisions, and revoked permissions.
- Use decision objects inside application services alongside transactions, workflows, and idempotency.
- Test scenarios involving reusing decisions on wrong objects or skipping obligations.

Examples use Java 17+ and a purchase-request approval use case. The policy types are an internal lesson design, not a full XACML implementation or off-the-shelf authorization library. The illustrative service uses synchronous Spring transactions; authentication, persistence, and business ports must be implemented according to the described contracts.

## 2. From Boolean to a Contextual Decision

### 2.1. Information Lost When Returning Only Boolean

```java
if (policy.canApprove(actor, request)) {
    request.approve();
}
```

This snippet does not reveal whether `false` resulted from missing permission, no matching policy, or a membership-service failure. Nor does it show which revision `true` was evaluated for, whether mandatory auditing is required, or whether the result may be reused after the object changes.

A boolean still fits simple, local conditions requiring no extra context. When multiple layers must explain, enforce, and trace the same decision, an explicit data type prevents each caller from guessing missing conditions.

### 2.2. A Sample Decision

One way to read a business decision outcome:

```text
Outcome: PERMIT
Reason: POLICY_SATISFIED
Actor: Carol
Tenant: T1
Action: APPROVE_PURCHASE
Resource: request P100
Basis: revision R7, resourceVersion 12, authorizationVersion 31
Policy: purchase-approval/v1
Validity: within the defined time interval
Obligations: write success audit in the same transaction
```

This result only states that the policy accepts the action within the evaluated context. The service must still verify workflow state, persist data consistently, and fulfill obligations. `PERMIT` does not mean the transaction committed, the budget was reserved, or an external service succeeded.

## 3. Separating the Decision Point From the Enforcement Point

In authorization terminology, the PDP evaluates policies and the PEP enforces outcomes. Both roles can reside inside the same application; separating roles does not require introducing a network service. [OASIS — XACML 3.0, glossary](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html).

```text
Trusted authentication
    -> verified actor and tenant
    -> load authoritative facts for actor/resource
    -> policy evaluator produces decision object
    -> application service verifies scope, basis, validity, obligations
    -> domain checks state and invariants
    -> persist mutation + audit/outbox in transaction
    -> commit and return business outcome
```

| Component | Role in the Pattern |
| --- | --- |
| Authentication adapter | Identifies the real actor; never trusts actor IDs from request bodies |
| Fact loader | Loads memberships, permissions, limits, and resource data from authoritative sources |
| Policy evaluator | Evaluates facts and returns verdict plus decision metadata |
| Decision guard | Verifies the decision is usable for the current invocation |
| Application service | Calls the guard, fulfills obligations, and orchestrates domain/transactions |
| Domain model | Preserves invariants such as never approving stale revisions or cancelled states |

An object instantiated by arbitrary JVM code is not automatically trustworthy. The trust boundary lies in how it is produced and consumed: authoritative fact sources, authorized evaluators, and execution entry points. Naming a record `AuthorizationDecision` does not turn client data into a valid authorization decision.

## 4. Modeling Verdicts and Deny-by-Default

### 4.1. Four Verdicts in This Lesson's Contract

| Verdict | Meaning | May the Protected Command Execute? |
| --- | --- | --- |
| `PERMIT` | Policy determined all conditions hold for the evaluated scope | Only when the decision is valid and obligations are met |
| `DENY` | Deterministic grounds show the action is not permitted | No |
| `NOT_APPLICABLE` | This evaluator has no policy applicable to the action | No at this lesson's final boundary |
| `INDETERMINATE` | Unable to reach a complete decision, e.g., missing required facts | No |

XACML also defines Permit, Deny, NotApplicable, and Indeterminate. This lesson uses matching names to clarify states; the combining rules and enforcement logic below are an internal contract and do not claim full semantic equivalence with the standard. [OASIS — XACML 3.0, authorization decision](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html).

At the final enforcement boundary, only an explicit `PERMIT` opens the path for the action. Never check `outcome != DENY`, because that expression accidentally accepts missing policies and evaluation errors. OWASP likewise stresses deny-by-default and checking permissions on every request. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 4.2. Combining Multiple Policies Requires Its Own Contract

If an application uses multiple evaluators, distinguish local outcomes from the final decision. A `NOT_APPLICABLE` from policy A might pass to a combiner to evaluate policy B; on its own it never grants execution rights.

For purchase approval, one contract might require: all mandatory conditions covering tenant, membership, action permission, and separation of duties must pass; any single denial makes the final outcome deny; any indeterminate mandatory condition prevents granting permission.

Never use `anyMatch(PERMIT)` across conditions that must hold simultaneously. Define reason precedence, error handling, and obligation combination for the final result. A role-based permit policy must never silently erase a no-self-approval constraint.

## 5. Required Fields and Their Limitations

| Field | Purpose | Limitations to Understand |
| --- | --- | --- |
| `decisionId` | Links the decision to audits and a specific evaluation | Neither a credential nor a command deduplication key |
| `outcome` | Explicitly typed verdict | Does not prove the service enforced it properly |
| `reason` | Stable reason code for operations/testing | Internal reasons should not all be returned verbatim to clients |
| `scope` | Evaluated actor, tenant, action, and resource | Must be compared against the current invocation |
| `basis` | Content revision, object/permission/policy versions | Version labels help only when updated and checked properly |
| `evaluatedAt`, `expiresAt` | Time interval during which the decision may be accepted | Not yet expired does not guarantee permission was not revoked |
| `obligations` | Mandatory duties attached to a permit outcome | Caller must have handlers and actually execute them |

In this lesson, `scope` contains four stable identifiers. `basis` holds content revision, technical resource version, authorization data version, and policy version. If an action takes parameters affecting authorization—such as refund amount, beneficiary, or editable fields—bind them into the verified scope/intent or into a snapshot containing all such values.

This approval example uses the price and content of a persisted revision; the request body cannot alter approved values. Never compute a hash omitting beneficiary or currency and assume the full transaction intent is bound.

## 6. Designing Immutable Java Types

### 6.1. Enums and Scope

The public types below reside in separate Java files when implemented. Multi-type code blocks are for presentation only; standard imports include `java.util.UUID`, `java.util.Objects`, `java.util.Set`, `java.util.Optional`, `java.time.Instant`, and `java.math.BigDecimal`.

```java
public enum BusinessAction {
    APPROVE_PURCHASE,
    CANCEL_PURCHASE
}

public enum DecisionOutcome {
    PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE
}

public enum DecisionReason {
    POLICY_SATISFIED,
    NO_POLICY_FOR_ACTION,
    REQUIRED_FACTS_UNAVAILABLE,
    ACCOUNT_DISABLED,
    MEMBERSHIP_INACTIVE,
    TENANT_MISMATCH,
    AUTHORITY_MISSING,
    SELF_APPROVAL_FORBIDDEN,
    CURRENCY_NOT_ALLOWED,
    APPROVAL_LIMIT_EXCEEDED
}

public enum DecisionObligation {
    SUCCESS_AUDIT_IN_TRANSACTION,
    REDACT_SENSITIVE_FIELDS
}
```

`REDACT_SENSITIVE_FIELDS` illustrates an obligation suited to a separate read path. The approval command guard in this lesson only supports auditing; if it receives a redaction obligation, it rejects rather than ignoring it.

```java
public record DecisionScope(
        UUID actorId,
        UUID tenantId,
        BusinessAction action,
        UUID resourceId) {

    public DecisionScope {
        Objects.requireNonNull(actorId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(action);
        Objects.requireNonNull(resourceId);
    }
}

public record DecisionBasis(
        long resourceVersion,
        UUID contentRevisionId,
        long authorizationVersion,
        String policyVersion) {

    public DecisionBasis {
        Objects.requireNonNull(contentRevisionId);
        if (resourceVersion < 0 || authorizationVersion < 0
                || policyVersion == null || policyVersion.isBlank()) {
            throw new IllegalArgumentException("Invalid decision basis");
        }
    }
}
```

`authorizationVersion` here represents the snapshot of the actor's permissions within the tenant: membership, action grants, and limits. If a system splits multiple authorization sources, track corresponding revisions/epochs or evidence per source; a partially updated counter does not guarantee freshness.

### 6.2. Decision Record and Invariant Checks

```java
public record BusinessAuthorizationDecision(
        UUID decisionId,
        DecisionOutcome outcome,
        DecisionReason reason,
        DecisionScope scope,
        Optional<DecisionBasis> basis,
        Instant evaluatedAt,
        Instant expiresAt,
        Set<DecisionObligation> obligations) {

    public BusinessAuthorizationDecision {
        Objects.requireNonNull(decisionId);
        Objects.requireNonNull(outcome);
        Objects.requireNonNull(reason);
        Objects.requireNonNull(scope);
        Objects.requireNonNull(basis);
        Objects.requireNonNull(evaluatedAt);
        Objects.requireNonNull(expiresAt);
        obligations = Set.copyOf(obligations);

        if (!expiresAt.isAfter(evaluatedAt)) {
            throw new IllegalArgumentException("Invalid validity interval");
        }

        boolean compatibleReason = switch (outcome) {
            case PERMIT -> reason == DecisionReason.POLICY_SATISFIED;
            case NOT_APPLICABLE ->
                reason == DecisionReason.NO_POLICY_FOR_ACTION;
            case INDETERMINATE ->
                reason == DecisionReason.REQUIRED_FACTS_UNAVAILABLE;
            case DENY -> reason != DecisionReason.POLICY_SATISFIED
                && reason != DecisionReason.NO_POLICY_FOR_ACTION
                && reason != DecisionReason.REQUIRED_FACTS_UNAVAILABLE;
        };
        if (!compatibleReason) {
            throw new IllegalArgumentException("Incompatible decision reason");
        }
        if (outcome == DecisionOutcome.PERMIT && basis.isEmpty()) {
            throw new IllegalArgumentException("Permit requires a basis");
        }
        if (outcome != DecisionOutcome.PERMIT && !obligations.isEmpty()) {
            throw new IllegalArgumentException(
                "This model attaches obligations only to permit"
            );
        }
    }
}
```

`Set.copyOf` prevents callers from mutating the obligation set after the decision is constructed. Inner values must also be immutable; never embed ORM entities or shared mutable maps and assume the record is a safe snapshot.

`basis` is `Optional` to represent evaluation failures lacking sufficient evidence. A `PERMIT` cannot omit `basis`. This is a schema choice of the example; this model attaches obligations only to permits, while denial audits are recorded by the execution layer per its own policy.

Constructors validate data consistency, not origin trust. A client can still send JSON containing plausible-looking fields. Never deserialize this record from a request body and treat it as a server-evaluated decision.

## 7. Policy Evaluator Returns Data Without Business Side Effects

### 7.1. Facts Must Come From Authoritative Sources

An input snapshot for the approval policy can look like:

```java
public record ApprovalFacts(
        DecisionScope scope,
        UUID resourceTenantId,
        UUID requesterId,
        long resourceVersion,
        UUID contentRevisionId,
        long authorizationVersion,
        boolean accountActive,
        boolean membershipActive,
        Set<BusinessAction> permissions,
        BigDecimal amount,
        String currency,
        BigDecimal approvalLimit,
        String limitCurrency) {

    public ApprovalFacts {
        Objects.requireNonNull(scope);
        Objects.requireNonNull(resourceTenantId);
        Objects.requireNonNull(requesterId);
        Objects.requireNonNull(contentRevisionId);
        Objects.requireNonNull(amount);
        Objects.requireNonNull(approvalLimit);
        permissions = Set.copyOf(permissions);
        if (resourceVersion < 0 || authorizationVersion < 0
                || amount.signum() < 0 || approvalLimit.signum() < 0
                || currency == null || currency.isBlank()
                || limitCurrency == null || limitCurrency.isBlank()) {
            throw new IllegalArgumentException("Invalid approval facts");
        }
    }
}
```

The fact loader constructs the scope from the authenticated actor and loaded resource, never from a client-claimed `actorId`. It loads requester, amount, currency, membership, and limits from authoritative sources. `accountActive=false` means the account is known to be inactive; never use `false` as a fallback default to hide a failed lookup.

This snapshot supplies everything needed for evaluation. When mandatory facts cannot be retrieved, the adapter must signal an explicit error or produce `INDETERMINATE`; never supply unlimited budgets, admin rights, or fake versions to keep going.

### 7.2. Illustrative Evaluator

```java
public final class PurchaseApprovalPolicy {
    private static final String VERSION = "purchase-approval/v1";

    public String version() {
        return VERSION;
    }

    public BusinessAuthorizationDecision decide(ApprovalFacts f, Instant now) {
        if (f.scope().action() != BusinessAction.APPROVE_PURCHASE) {
            return result(f, DecisionOutcome.NOT_APPLICABLE,
                DecisionReason.NO_POLICY_FOR_ACTION, now);
        }
        if (!f.accountActive()) {
            return result(f, DecisionOutcome.DENY,
                DecisionReason.ACCOUNT_DISABLED, now);
        }
        if (!f.scope().tenantId().equals(f.resourceTenantId())) {
            return result(f, DecisionOutcome.DENY,
                DecisionReason.TENANT_MISMATCH, now);
        }
        if (!f.membershipActive()) {
            return result(f, DecisionOutcome.DENY,
                DecisionReason.MEMBERSHIP_INACTIVE, now);
        }
        if (!f.permissions().contains(BusinessAction.APPROVE_PURCHASE)) {
            return result(f, DecisionOutcome.DENY,
                DecisionReason.AUTHORITY_MISSING, now);
        }
        if (f.requesterId().equals(f.scope().actorId())) {
            return result(f, DecisionOutcome.DENY,
                DecisionReason.SELF_APPROVAL_FORBIDDEN, now);
        }
        if (!f.currency().equals(f.limitCurrency())) {
            return result(f, DecisionOutcome.DENY,
                DecisionReason.CURRENCY_NOT_ALLOWED, now);
        }
        if (f.amount().compareTo(f.approvalLimit()) > 0) {
            return result(f, DecisionOutcome.DENY,
                DecisionReason.APPROVAL_LIMIT_EXCEEDED, now);
        }
        return result(f, DecisionOutcome.PERMIT,
            DecisionReason.POLICY_SATISFIED, now);
    }

    private BusinessAuthorizationDecision result(
            ApprovalFacts f,
            DecisionOutcome outcome,
            DecisionReason reason,
            Instant now) {
        DecisionBasis basis = new DecisionBasis(
            f.resourceVersion(),
            f.contentRevisionId(),
            f.authorizationVersion(),
            VERSION
        );
        Set<DecisionObligation> obligations =
            outcome == DecisionOutcome.PERMIT
                ? Set.of(DecisionObligation.SUCCESS_AUDIT_IN_TRANSACTION)
                : Set.of();

        return new BusinessAuthorizationDecision(
            UUID.randomUUID(), outcome, reason, f.scope(),
            Optional.of(basis), now, now.plusSeconds(10), obligations
        );
    }

    public BusinessAuthorizationDecision unavailable(
            DecisionScope scope, Instant now) {
        return new BusinessAuthorizationDecision(
            UUID.randomUUID(),
            DecisionOutcome.INDETERMINATE,
            DecisionReason.REQUIRED_FACTS_UNAVAILABLE,
            scope,
            Optional.empty(),
            now,
            now.plusSeconds(10),
            Set.of()
        );
    }
}
```

The 10-second window is purely illustrative for demonstrating validity checks, not a universal safe threshold. Lifetimes must reflect risk, fact freshness, and permission revocation mechanisms of the application.

The evaluator does not update requests, deduct budgets, or send emails. Given identical facts and policy, outcome, reason, and obligations must be consistent; decision ID and evaluation timestamp may vary across calls.

This policy only compares limits in matching currencies using normalized codes. It does not convert currencies using arbitrary rates. If conversion is needed, add an exchange-rate snapshot and rounding rules to facts and basis appropriately.

`unavailable` is meant for adapters handling classified fact-loading errors such as dependency timeouts. Unexpected programming errors must also halt execution and be observed; never catch all exceptions and return `PERMIT`. Letting exceptions propagate rather than wrapping every failure into a decision is also valid.

## 8. Guarding Decisions Before Use

### 8.1. Distinguishing Policy Reasons From Decision-Usage Errors

`SELF_APPROVAL_FORBIDDEN` explains why the policy denied. `SCOPE_MISMATCH` means the caller attempted to apply a decision that does not match the current invocation. Both categories should be distinguished when investigating integration bugs or replay attacks.

```java
public enum EnforcementFailure {
    DECISION_MISSING,
    DECISION_UNAVAILABLE,
    NOT_PERMITTED,
    SCOPE_MISMATCH,
    BASIS_MISMATCH,
    OUTSIDE_VALIDITY,
    UNSUPPORTED_OBLIGATION,
    REQUIRED_OBLIGATION_MISSING
}

public final class DecisionEnforcementException extends RuntimeException {
    private final EnforcementFailure code;

    public DecisionEnforcementException(EnforcementFailure code) {
        super(Objects.requireNonNull(code).name());
        this.code = code;
    }

    public EnforcementFailure code() {
        return code;
    }
}
```

### 8.2. Supporting Only Obligations With Real Handlers

```java
public final class ApprovalDecisionGuard {
    private static final Set<DecisionObligation> SUPPORTED = Set.of(
        DecisionObligation.SUCCESS_AUDIT_IN_TRANSACTION
    );

    public void requirePermit(
            BusinessAuthorizationDecision decision,
            DecisionScope expectedScope,
            DecisionBasis expectedBasis,
            Instant now) {
        Objects.requireNonNull(expectedScope);
        Objects.requireNonNull(expectedBasis);
        Objects.requireNonNull(now);

        if (decision == null) {
            reject(EnforcementFailure.DECISION_MISSING);
        }
        if (!decision.scope().equals(expectedScope)) {
            reject(EnforcementFailure.SCOPE_MISMATCH);
        }
        if (decision.outcome() == DecisionOutcome.INDETERMINATE) {
            reject(EnforcementFailure.DECISION_UNAVAILABLE);
        }
        if (decision.outcome() != DecisionOutcome.PERMIT) {
            reject(EnforcementFailure.NOT_PERMITTED);
        }
        if (decision.basis().isEmpty()
                || !decision.basis().get().equals(expectedBasis)) {
            reject(EnforcementFailure.BASIS_MISMATCH);
        }
        if (now.isBefore(decision.evaluatedAt())
                || !now.isBefore(decision.expiresAt())) {
            reject(EnforcementFailure.OUTSIDE_VALIDITY);
        }
        if (!SUPPORTED.containsAll(decision.obligations())) {
            reject(EnforcementFailure.UNSUPPORTED_OBLIGATION);
        }
        if (!decision.obligations().contains(
                DecisionObligation.SUCCESS_AUDIT_IN_TRANSACTION)) {
            reject(EnforcementFailure.REQUIRED_OBLIGATION_MISSING);
        }
    }

    private void reject(EnforcementFailure code) {
        throw new DecisionEnforcementException(code);
    }
}
```

The guard's validity interval is `[evaluatedAt, expiresAt)`: at the exact expiration instant, the decision is rejected. When decisions cross network boundaries, account for clock skew and time sources; never extend validity indefinitely when checks fail.

`expectedScope` must be built independently from the current actor and resource. Taking `decision.scope()` itself as the expected value fails to stop Carol from using Alice's decision or swapping a read decision into an approval.

The guard verifies the handler supports the obligations; it has not executed them yet. The service must complete the mandatory duties. Never expand `SUPPORTED` solely to silence compatibility errors before implementing handlers for new obligations.

This specialized guard also requires auditing as a baseline obligation for every new approval. Consequently, a permit missing the audit obligation is rejected too. A general decision model may permit empty obligation sets for other actions; each enforcement point must still enforce the baseline requirements of the use case it protects.

## 9. Using Decisions in Application Services and Transactions

### 9.1. An Execution Path for a New Approval Command

The snippet below is a method on a Spring-managed application service; dependencies are constructor-injected. Transaction management, a transaction manager, and proxying must be enabled in the application. The example focuses on authorization decisions and auditing; command replay contracts are covered separately in Section 12.

```java
@Transactional
public ApprovalResult approve(ApprovePurchaseCommand command) {
    Actor actor = currentActor.require();
    PurchaseRequest request = requests
        .findForUpdate(actor.tenantId(), command.requestId())
        .orElseThrow(() -> new DecisionEnforcementException(
            EnforcementFailure.NOT_PERMITTED
        ));

    DecisionScope expectedScope = new DecisionScope(
        actor.accountId(),
        actor.tenantId(),
        BusinessAction.APPROVE_PURCHASE,
        request.id()
    );

    ApprovalFacts facts = factLoader.load(actor, request);
    DecisionBasis expectedBasis = new DecisionBasis(
        request.version(),
        request.contentRevisionId(),
        facts.authorizationVersion(),
        policy.version()
    );

    BusinessAuthorizationDecision decision =
        policy.decide(facts, clock.instant());
    guard.requirePermit(
        decision, expectedScope, expectedBasis, clock.instant()
    );

    ApprovalResult result = request.approve(
        actor.accountId(),
        command.expectedRevisionId(),
        clock.instant()
    );
    requests.save(request);

    if (decision.obligations().contains(
            DecisionObligation.SUCCESS_AUDIT_IN_TRANSACTION)) {
        audit.appendApproved(actor, result, decision);
    }

    return result;
}
```

The transaction annotation import here is `org.springframework.transaction.annotation.Transactional`. Business ports and types are assumed to satisfy the following contracts:

| Dependency / Type | Contract |
| --- | --- |
| `CurrentActor` / `Actor` | Returns authenticated actor with internal `accountId`, `tenantId`; rejects anonymous/invalid contexts |
| `ApprovePurchaseCommand` | Contains request ID and the revision viewed by the approver; cannot let client pick actor or supply stored amount |
| `PurchaseRequests` | Queries/locks by tenant and ID; persists within the same transaction |
| `PurchaseRequest` | Has ID, version, revision; `approve` enforces state, revision, and invariants and returns `ApprovalResult` |
| `ApprovalFactLoader` | Returns immutable facts for the exact actor/resource, with permissions and limits from authoritative sources |
| `PurchaseApprovalPolicy` | Evaluator from Section 7; produces no business side effects |
| `ApprovalDecisionGuard` | Guard from Section 8, invoked prior to action |
| `ApprovalAudit` | Writes success audit via the same database/transaction; failure forces the use case to fail |
| `Clock` | Server time source replaceable with a fixed clock in tests |

`expectedBasis` takes resource versions from the protected object and the authorization version from the trusted loader. This does not automatically validate every fact: the loader must still ensure amounts, requester, and membership come from the right snapshot rather than a cross-tenant cache or unverified input.

### 9.2. Valid Permission Does Not Replace Business Invariants

Carol may be authorized to approve P100, yet P100 was just cancelled, has not been submitted, or already reached a terminal decision. The domain must reject invalid state transitions.

Similarly, a decision for revision R7 does not permit approving R8. `command.expectedRevisionId()` binds the approver's intent to viewed content; `basis.contentRevisionId()` describes the snapshot evaluated by the policy. Both relationships must be checked rather than letting the client pass a newer revision and treat that as proof of having reviewed it.

State mutations and audit writes in this example must commit or roll back together. When calling external services, use an outbox or suitable coordination protocol; outbound calls do not automatically roll back with a local database.

When participating in an outer transaction, the method returning does not prove the outer transaction committed. Final response contracts must reflect the actual commit boundary of the use case.

## 10. Validity, Permission Revocation, and TOCTOU

### 10.1. Versions and Lifetimes Solve Different Problems

Suppose a decision is created at 10:00:00 and expires at 10:00:10. Carol's permission is revoked at 10:00:02. Being prior to 10:00:10 does not prove Carol is still allowed to approve.

If membership or limits change without changing `authorizationVersion`, version comparisons miss the change. If the resource price changes without incrementing its revision/version, old decisions can likewise be misapplied.

| Mechanism | What It Protects | What It Does Not Guarantee Alone |
| --- | --- | --- |
| Full scope | Prevents confusing actor/tenant/action/resource | That data did not change after evaluation |
| Resource version/revision | Identifies the object snapshot | That the version is checked atomically at write time |
| Authorization version | Identifies the permission snapshot when all updates honor the contract | That revocation did not occur right after reading the version |
| Policy version | Identifies which rule set ran | That input facts are fresh or old policies remain acceptable |
| Expiry | Bounds the reuse window | Immediate revocation or replay prevention |

### 10.2. Even Matching Comparisons Can Suffer From Data Changing After Check

This is the time-of-check to time-of-use problem: data can change between checking and using. Reading current versions and comparing against a decision does not close that gap on its own.

For resources, hold locks until commit or perform conditional writes checking version/state and verifying affected row counts. Every path modifying that object must obey the chosen mechanism.

For permissions, define the effective point of revocation. If approval and revocation must be strictly ordered, coordinate execution paths via locks, epochs, conditional writes, or appropriate serialization. If permissions live in another service, a local transaction does not automatically cover that remote store.

In the sample service, locking the resource does not automatically guarantee atomicity with membership revocation. Fact loaders and revocation flows must uphold the defined consistency contract. On conflict, re-evaluate all required conditions; never simply retry `save` with the old decision.

For slow or hours-delayed jobs, persist the command/approval and required audit evidence, then execute under the chosen policy/delegation rules. Never park a `PERMIT` object in a queue as an indefinite capability.

## 11. Mandatory Obligations Must Be Fully Executed

### 11.1. Distinguishing Obligations From Advisory Information

| Information Type | Example | Can It Be Ignored? |
| --- | --- | --- |
| Obligation | Write audit in transaction, redact sensitive fields before returning | No, if accepting that decision |
| Advisory metadata | Explanatory labels for telemetry or UI hints | Yes per contract; must not weaken mandatory checks |
| Evaluated evidence | Membership version, assurance level, content revision | Not a task the caller marks complete on its own |

A service returning unredacted fields cannot accept a permit requiring redaction merely because it called the policy. The handler must know how to handle the result type and target fields; a `redacted=true` log entry does not prove the response was sanitized.

In the approval example, auditing is a local obligation written in the same transaction. If auditing fails, the approval must fail under contract. The guard checks capability support prior to action; the service executes the obligation and lets mandatory failures trigger rollback.

### 11.2. Placing Obligations Before, With, or After Effects

| Timing | Design Example | What Must Be Guaranteed |
| --- | --- | --- |
| Before action | Verify assurance level or required transaction evidence | No business effect occurs until satisfied |
| Same transaction | Write success audit, record command, or mandatory reservation | Written inside the chosen atomicity boundary |
| Before returning data | Field redaction or projection limits | Unprocessed data never leaves to the caller |
| Post-commit via durable mechanism | Mandatory notifications or event sync | Durable record, retries, and duplicate delivery controls |

Never model an unsatisfied step-up authentication requirement as a permit the caller can immediately use. When additional user verification is needed, return a typed denial/challenge bound to the actor and transaction; re-evaluate to permit only after suitable evidence is verified.

The enum model in this lesson does not yet cover challenges or parameterized obligations. When extending it, define typed schemas per obligation: fields to redact, action scope, or required evidence types. Never use arbitrary maps holding class names, scripts, or URLs for callers to execute as policy-issued commands.

Unrecognized obligations or missing handlers must halt the execution path. Schema changes require compatibility tests covering both decision producers and enforcing consumers, not just evaluators.

## 12. Decision ID, Idempotency, and Approved Decisions

### 12.1. Each Identifier Solves a Distinct Problem

| Identifier / Data | Question Answered |
| --- | --- |
| `decisionId` | Which policy evaluation was used? |
| Business command ID / idempotency key | Is this the same intent already executed previously? |
| Resource revision | Which exact content was reviewed/approved? |
| Approval record | Which business decision was accepted and committed? |
| Event ID | Is this the exact same event being redelivered? |

Two evaluations of the same command may have two different `decisionId`s. Conversely, a decision remaining valid over a time interval does not make a command run only once.

Never use `decisionId` as a “paid” flag or substitute for a command unique constraint. Preventing duplicate effects requires scoped keys, intent comparison, and persisting outcomes within the appropriate transaction boundary.

### 12.2. Retries Must Not Use Stale Outcomes to Bypass Permission Checks

A deduplication scope may combine tenant, actor, action, resource, and key. Intent must include every parameter affecting business outcome. Same scope/key with different intent must be rejected; concurrent writes require constraints or appropriate coordination.

When returning a prior command result, verify the caller still has permission to read that result at lookup time under the chosen policy. Never let Alice use Carol's key to obtain amounts, beneficiaries, or statuses outside her permissions.

The service in Section 9 illustrates a new execution and does not yet implement a replay lookup API. Its domain must still reject duplicate transitions. When adding client-friendly replay, design the result-lookup flow, its authorization decision, and its obligations separately.

For example, the action enum can add a command-result read action with its own policy. Access/replay audits should be distinguished from the original business approval audit. Never emit a new approval or business outbox event merely because a client retried.

If a mandatory obligation attaches to the active decision, callers cannot skip it and return old results. Specify the replay action and its obligations explicitly rather than treating existence of a command record as proof that all current obligations are satisfied.

### 12.3. A Decision Object Does Not Replace a Durable Approval

A workflow may let Carol approve first and have a worker execute later. That requires a persisted approval record or accepted command carrying revision, scope, approver, and continuation conditions explicitly.

The worker executes under a service identity/delegation or an accepted business decision per contract. It does not impersonate Carol by deserializing an old decision object. Keep `initiatedBy`, `approvedBy`, and `executedBy` separate when they represent distinct principals.

## 13. Reason Codes, Public Responses, and Auditing

### 13.1. An Internal Reason Is Not Necessarily a Client Message

Reasons such as `TENANT_MISMATCH`, `MEMBERSHIP_INACTIVE`, or `APPROVAL_LIMIT_EXCEEDED` are useful in testing and operations. Returning them verbatim before confirming the caller may see the object can leak sensitive tenant, relationship, or limit details.

Separate the two contracts:

```text
Internal outcome:
    outcome + reason + scope + basis + obligations + decisionId

Public response:
    safe error code + appropriate message + lookup reference for support
```

Adapters map authentication failures, missing permissions, not-found, or unavailable dependencies per API contract. `INDETERMINATE` is not a temporary grant; distinguishing its response from `DENY` aids operations and retries without executing the action.

For callers already authorized to view the object, the application can supply appropriate business guidance such as step-up authentication required or stale revision. Decide disclosure by policy rather than serializing the entire decision object to every caller.

### 13.2. Audit Both Decisions and Execution Outcomes

A suitable audit trail entry can include:

```text
decisionId, correlationId, commandReference
actorId, tenantId, action, resourceId
outcome, reason, policyVersion
resourceVersion, contentRevisionId, authorizationVersion
evaluatedAt, expiresAt
enforcementResult, enforcementFailureCode
businessResult, committedAt if committed
```

`outcome=PERMIT` and `businessResult=FAILED` are not contradictory: an actor may be authorized while domain invariants or persistence reject the write. Never record “approved” solely because the policy returned permit.

Denied attempts need a suitable audit/telemetry path if the business transaction rolls back. Mandatory success audits in this example must reflect actual commit. Never log credentials, tokens, full entities, or sensitive facts just to explain a policy verdict.

Reason codes should be stable and documented; display messages can evolve or localize independently. When multiple conditions fail simultaneously, define a consistent primary-reason selection rule; avoid returning the entire list of facts merely to explain a single denial.

## 14. Caching, Network Boundaries, and Framework Integration

### 14.1. Never Cache Decisions Only by User and Role

A cache key missing tenant, action, resource, or intent data can apply one object's permit to another object. Even caching by all fields must still address freshness of permissions, resources, and policies.

When designing a cache, determine:

- Which attributes affect the policy and must be included in the key/basis.
- How changes to memberships, limits, relationships, and revisions are detected.
- Validity lifetimes, invalidation, and behavior when versions cannot be verified.
- Within which window stale snapshots are acceptable, and at which points re-evaluation is mandatory.
- How to prevent revoked permissions from staying effective merely because a cached permit remains.

Caching deny results can also delay newly granted permissions from taking effect; that is an availability/UX concern requiring an explicit contract. Whether caching permits or denies, never turn cache read errors into default allow.

### 14.2. Decisions Crossing the Network Need Additional Trust Contracts

If the PDP is a separate service, authenticate the responder, protect transport, and validate schema, outcome, and obligations. Parseable JSON does not prove a response came from a trusted evaluator or was intended for the right consumer.

Never use arbitrary Java deserialization to load objects from untrusted sources. For wire schemas, specify versions, field types, enum values, and behavior when fields are missing or obligations are unsupported. `Optional` in Java models is an internal representation; JSON formats need explicit mapping rather than relying accidentally on serialization library defaults.

If deliberately designing a signed decision token, specify issuer, audience, subject, action, resource/revision, intent, validity, and replay/revocation defenses as required. Signatures protect origin and integrity under the chosen mechanism; they do not keep data fresh, enforce single-use limits, or execute obligations on the service's behalf.

### 14.3. Do Not Equate With a Framework Type of the Same Name

Spring Security defines an `AuthorizationResult` contract with `isGranted()`. A metadata-rich business decision is an application model; it is not automatically enforced by the framework merely because of a similar structure or name. [Spring Security — AuthorizationResult API](https://docs.spring.io/spring-security/reference/7.0/api/java/org/springframework/security/authorization/AuthorizationResult.html).

An adapter translating to the framework type must map explicitly: only an appropriate permit result becomes granted; missing policy and indeterminate must never be treated as granted. The application service must still retain required metadata and enforce obligations at the data boundary.

If an adapter keeps only a boolean and discards scope, basis, or obligations, the corresponding guarantees are lost. Method security permitting entry into a method does not replace checking the decision on the exact object inside the use case's transaction and domain guards.

## 15. Testing Decision Objects and Execution Paths

### 15.1. Model and Policy Invariants

| Group | Test Cases Needed |
| --- | --- |
| Constructor | Permit missing basis, invalid interval, incompatible reason, or obligation attached to wrong outcome is rejected |
| Data immutability | Mutating input sets cannot alter stored obligations or permissions |
| Account/membership | Disabled accounts or inactive memberships are never permitted |
| Tenant/permissions | Valid role in wrong tenant, missing permission, or exceeded limit is still denied |
| Separation of duties | Requester cannot self-approve even with raw action permission |
| Monetary values | Mismatched currency or amount exceeding limit is handled per policy |
| Missing facts | Never issues a permit using fabricated permission or limit values |
| Policy composition | A role-based permit cannot erase a mandatory self-approval denial |

### 15.2. Testing the Guard for Scope, Lifetime, and Obligations

The JUnit Jupiter example below tests the model and guard classes presented above. Models reside in the same test package or are imported from the application's corresponding package.

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Instant;
import java.util.HashSet;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class ApprovalDecisionGuardTest {
    private final Instant at = Instant.parse("2026-11-23T03:00:00Z");
    private final DecisionScope scope = new DecisionScope(
        new UUID(0, 1), new UUID(0, 2),
        BusinessAction.APPROVE_PURCHASE, new UUID(0, 3)
    );
    private final DecisionBasis basis = new DecisionBasis(
        12, new UUID(0, 7), 31, "purchase-approval/v1"
    );
    private final ApprovalDecisionGuard guard = new ApprovalDecisionGuard();

    private BusinessAuthorizationDecision permit(
            Set<DecisionObligation> obligations) {
        return new BusinessAuthorizationDecision(
            new UUID(0, 100),
            DecisionOutcome.PERMIT,
            DecisionReason.POLICY_SATISFIED,
            scope,
            Optional.of(basis),
            at,
            at.plusSeconds(10),
            obligations
        );
    }

    @Test
    void cannotReusePermitForAnotherResource() {
        var decision = permit(Set.of(
            DecisionObligation.SUCCESS_AUDIT_IN_TRANSACTION
        ));
        var another = new DecisionScope(
            scope.actorId(), scope.tenantId(), scope.action(), new UUID(0, 4)
        );

        var failure = assertThrows(
            DecisionEnforcementException.class,
            () -> guard.requirePermit(decision, another, basis, at)
        );
        assertEquals(EnforcementFailure.SCOPE_MISMATCH, failure.code());
    }

    @Test
    void expiryIsAnExclusiveBoundary() {
        var decision = permit(Set.of(
            DecisionObligation.SUCCESS_AUDIT_IN_TRANSACTION
        ));
        assertDoesNotThrow(() -> guard.requirePermit(
            decision, scope, basis, at.plusSeconds(9)
        ));

        var failure = assertThrows(
            DecisionEnforcementException.class,
            () -> guard.requirePermit(
                decision, scope, basis, at.plusSeconds(10)
            )
        );
        assertEquals(EnforcementFailure.OUTSIDE_VALIDITY, failure.code());
    }

    @Test
    void unsupportedObligationCannotBeIgnored() {
        var decision = permit(Set.of(
            DecisionObligation.REDACT_SENSITIVE_FIELDS
        ));
        var failure = assertThrows(
            DecisionEnforcementException.class,
            () -> guard.requirePermit(decision, scope, basis, at)
        );
        assertEquals(
            EnforcementFailure.UNSUPPORTED_OBLIGATION, failure.code()
        );
    }

    @Test
    void requiredAuditCannotBeRemovedFromPermit() {
        var decision = permit(Set.of());
        var failure = assertThrows(
            DecisionEnforcementException.class,
            () -> guard.requirePermit(decision, scope, basis, at)
        );
        assertEquals(
            EnforcementFailure.REQUIRED_OBLIGATION_MISSING, failure.code()
        );
    }

    @Test
    void decisionOwnsAnImmutableCopyOfObligations() {
        var input = new HashSet<DecisionObligation>();
        input.add(DecisionObligation.SUCCESS_AUDIT_IN_TRANSACTION);
        var decision = permit(input);

        input.clear();

        assertEquals(
            Set.of(DecisionObligation.SUCCESS_AUDIT_IN_TRANSACTION),
            decision.obligations()
        );
        assertThrows(
            UnsupportedOperationException.class,
            () -> decision.obligations().clear()
        );
    }
}
```

Extend tests to vary each field—actor, tenant, action, resource version, revision, authorization version, and policy version—independently. When tests alter multiple fields at once, an earlier guard check can mask a missing check in a later guard.

### 15.3. Testing the Application Service and Concurrency

Unit tests of the model and guard do not prove the service calls the guard or writes audits. You need integration tests invoking the application service through real beans with proper transactions, persistence, and committed fixtures.

| Scenario | Observable Evidence After Call |
| --- | --- |
| Guard denies | Approval behavior not invoked / no committed business state changes |
| Mandatory audit write fails | Approval state rolls back together |
| Policy permits but user viewed stale revision | Domain rejects; new content is not approved |
| Resource modified after evaluation | Locking/conditional write handles per contract; never saves from stale snapshot |
| Permission revoked concurrently with approval | Outcome matches defined revocation effective point |
| Two concurrent commands or retries | No duplicate business effects; decision ID does not substitute for deduplication |
| Body spoofs decision or actor | Inbound path never uses spoofed data as server decisions |
| Replaying old result | Checks current permissions and dedicated obligations; creates no new approval |
| Non-HTTP caller | Passes through protected entry point or matching service/delegation model |

Rollback tests should query committed state in an independent transaction to avoid inspecting stale entities in the persistence context. For external effects, inspect fake services or outboxes per design. A rejection status code alone does not prove no unauthorized mutation occurred.

Concurrency tests require independent transactions, sensible synchronization points, and finite timeouts. Never place a barrier requiring two workers to hold an exclusive lock on the same row simultaneously. Nor should you run sequential calls and conclude there is no race.

## 16. Applied Exercise

A refund application returns policy outcomes like:

```json
{
  "allowed": true,
  "message": "manager",
  "userId": "carol"
}
```

The controller lets clients submit this JSON back to confirm the transaction. The service only checks `allowed`; caches by `userId`; turns policy connection errors into `allowed=true`; and attempts to write an audit after sending the refund command while ignoring write failures.

Complete the following:

1. Identify violated trust boundaries and the refund parameters that must be bound: object, amount, currency, beneficiary, revision, and actor.
2. Design explicitly typed outcomes and reasons, especially for missing policies and unavailable mandatory facts.
3. Design scope/basis and immutability rules; specify which changes must increment versions or create new revisions.
4. Implement a guard checking scope, validity window, versions, and obligations before effects occur.
5. Distinguish decision ID, command ID, approval record, and event ID.
6. Choose consistency mechanisms across refunds, shared limits, and permission revocation; state the limits of local transactions.
7. Define public responses, internal audits, and behavior when mandatory obligations fail.
8. Write tests for forged decisions, beneficiary tampering, cross-tenant caching, stale decisions, policy timeouts, and duplicate requests.

A complete solution must prove that a permit applies strictly to the right subject, action, and snapshot, all mandatory execution conditions are met, and indeterminate outcomes never open a path to business effects. Authorization decisions, execution results, and commit evidence must remain separate so responsibilities can be verified and retries handled properly.
