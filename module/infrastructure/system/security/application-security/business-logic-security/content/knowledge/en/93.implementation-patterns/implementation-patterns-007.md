# Explicit Rule Composition — Composing Business Rules Explicitly

This lesson belongs to the **Implementation Patterns** chapter of the business logic security module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). It focuses on how to compose rules into a clearly structured decision to prevent approval bypasses, unauthorized actions, tampering with critical data, and duplicate commands.

Individual rules can each be valid on their own while the overall policy remains insecure. For example, a system already enforces tenant and state checks, then adds a supervisor exception via an outer `OR` branch. That exception can accidentally waive tenant isolation, state checks, and the rule forbidding creators from approving their own requests.

**Explicit rule composition** is the practice of explicitly defining participating rules, combining operators, exception boundaries, handling of indeterminate outcomes, and decision enforcement points. It does not require a specific library or rule engine. You can start with named Java functions and a composition structure small enough to review clearly.

The goal of this lesson is designing the **overall policy**, not merely abstracting a single condition into a predicate. Examples use Java 21; transactions and repositories in the use-case section are illustrative contracts to implement in the application.

After this lesson, you should be able to:

- Express a policy as a tree with explicit mandatory groups and alternative groups.
- Distinguish passing, failing, and indeterminate conditions lacking sufficient facts.
- Confine exceptions strictly to the exact rule they replace.
- Keep evaluation pure, separated from mutations and external side effects.
- Protect decisions against data races, retries, and internal call paths.
- Test both rule composition structure and durable use-case outcomes.

## 1. Individual Rules Alone Do Not Make a Safe Policy

Suppose a refund approval system allows regular checkers to handle requests in their assigned branch. Supervisors may handle any branch within their own tenant. Both still require approval permission, must not be the maker, must stay within limits, and may only approve pending content.

An easy-to-write but flawed expression:

~~~text
(same tenant AND assigned AND pending approval) OR is supervisor
~~~

This expression lets a supervisor jump straight to an allow outcome. Merely seeing a `same tenant` rule somewhere in the codebase does not prove that rule is mandatory on every permissive path.

A sounder structure:

~~~text
same tenant
AND active membership
AND has refund.approve permission
AND checker differs from maker
AND risk check does not block
AND (assigned to branch OR supervisor within scope)
AND amount within authority limit
AND request is pending approval
AND version and content match reviewed snapshot
AND within approval deadline
~~~

The supervisor exception replaces only the branch-assignment condition. It does not replace any of the remaining conditions.

OWASP recommends denying by default whenever explicit permission is absent and checking authorization on every request. Policy composition must preserve both properties even as new entry points or exception branches are added. [OWASP: Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#deny-by-default).

### 1.1. Contract of an Evaluation

Before writing a composer, specify:

| Component | Question to Answer |
|---|---|
| Subject | Which verified actor is acting, and in which tenant? |
| Action | Are we approving, editing, cancelling, or executing a refund? |
| Resource | Which request, which revision, and which critical fields? |
| Context | Which timestamp, membership, scope, and policy version? |
| Combination | Which rules are mandatory, which branches are alternatives, what vetoes? |
| Enforcement | Where is the outcome enforced before mutation, and under what concurrency mechanism? |
| Failure | What happens on missing rules, fact errors, unknown outcomes, or empty configs? |

Never share one vague policy named `canProcess` across all actions. Someone allowed to read or cancel a request is not implicitly allowed to approve it or mark a payout succeeded.

## 2. Write the Decision Tree and Invariants Before Writing Loops

### 2.1. Separating Meaningful Groups

An illustrative tree for action `refund.approve`:

~~~text
refund.approve.v1 : ALL
├── scope : ALL
│   ├── tenantMatches
│   ├── activeMembership
│   └── approvePermission
├── separation : checkerDifferentFromMaker
├── risk : clearForApproval
├── assignment : ANY
│   ├── assignedToBranch
│   └── supervisorInTenant
├── money : withinApprovalLimit
└── transition : ALL
    ├── pendingApproval
    ├── rowVersionMatches
    ├── reviewedContentMatches
    └── beforeApprovalDeadline
~~~

`ALL` means every child condition must pass. `ANY` means at least one child branch suffices for that group. Vetoing rules such as "request is risk-blocked" must sit inside a mandatory group rather than acting as an alternative that another allow branch can override.

This tree also clarifies which facts each rule requires. The limit rule needs server-side amount/currency and actor grants; the independent-checker rule needs trustworthy person identity; version rules need server data and client-viewed versions.

### 2.2. Statements That Should Become Testable Invariants

~~~text
If tenant does not match, no path permits approval.
If checker is the maker, even a supervisor cannot self-approve.
If mandatory risk status is unknown, no approval is created.
If content version changed, an older decision cannot apply to the new content.
If policy is missing or config is invalid, no effect is created.
Only a decision passing the entire policy proceeds to the protected transition.
~~~

An invariant is not just a sentence in documentation. It must be upheld by the policy tree, the use-case call path, and the persistence write mechanism.

### 2.3. Avoid Accidental Dependence on Ordering

A loop returning `true` upon seeing the first allow rule can skip a deny rule placed later. Another loop returning `false` only on deny carries different semantics. Bean registration order, `HashMap` iteration order, or filters dropping rules must never silently determine authorization.

If using a "first-matching rule decides" strategy, define priorities, matching criteria, fallbacks, and shadowed-rule detection. In this lesson's example, groups use explicit ALL/ANY combinators; never use first-match to decide between mandatory scope and a supervisor exception.

## 3. Defining Semantics for PASS, FAIL, and UNKNOWN

A condition rule returns:

- `PASS`: valid facts prove the condition holds.
- `FAIL`: valid facts prove the condition does not hold.
- `UNKNOWN`: inconclusive per contract, e.g., a required risk assessment result is not yet ready.

This is the verdict of a **condition**, not yet authorization to mutate state. Only `PASS` at the root of a valid action policy allows the use case to proceed. Both `FAIL` and `UNKNOWN` stop before mutation, even if mapped to distinct operational errors.

### 3.1. Combining Table for Two Rules

| A | B | ALL(A, B) | ANY(A, B) |
|---|---|---|---|
| PASS | PASS | PASS | PASS |
| PASS | FAIL | FAIL | PASS |
| PASS | UNKNOWN | UNKNOWN | PASS |
| FAIL | PASS | FAIL | PASS |
| FAIL | FAIL | FAIL | FAIL |
| FAIL | UNKNOWN | FAIL | UNKNOWN |
| UNKNOWN | PASS | UNKNOWN | PASS |
| UNKNOWN | FAIL | FAIL | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

| A | NOT(A) |
|---|---|
| PASS | FAIL |
| FAIL | PASS |
| UNKNOWN | UNKNOWN |

Inside an ANY group of **sufficient and interchangeable alternatives**, one PASS branch makes the group PASS even if another branch is UNKNOWN. Consequently, putting a mandatory risk check inside ANY alongside supervisor is a modeling flaw: supervisor PASS would mask risk UNKNOWN. Move that check into ALL outside the alternative group.

Fail-closed does not mean an UNKNOWN in an unrelated alternative branch must break every decision. It requires producing no effect until every condition truly required by the policy is proven. The tree structure itself defines what is mandatory.

### 3.2. Empty Lists and Non-Applicable Rules

In boolean algebra, AND over an empty set is often defined as true. In this lesson's security composer, **empty ALL and empty ANY are configuration errors**. A rule-loading failure must never turn a policy into an empty group returning PASS.

Missing a policy for an action also denies before any effect. Never default `null`, unrecognized rules, or skipped rules to PASS. If a "not applicable" state is needed, define its scope and combining semantics separately rather than conflating it with FAIL or UNKNOWN.

In small designs, it is usually easier to review when you select the policy by action first and evaluate a non-empty tree, rather than letting individual rules vanish dynamically at runtime.

### 3.3. Programming Errors Differ From Indeterminate Facts

An adapter can map the business state "risk check pending" to UNKNOWN. Unexpected nulls, bugs, or invalid configurations must never be caught wholesale and converted into PASS. They must fail the use case safely before mutation and be recorded as the right error type.

In particular, never catch errors in `isBlocked()` into `false` and then negate it into "not blocked". NOT must preserve UNKNOWN as UNKNOWN; unmodeled errors must propagate to the error-handling boundary instead of granting permission.

## 4. A Small Java Composer With an Explicit Result Tree

The code below is an application-defined utility, not a standard rule-engine API. It implements the table above, preserves the tree structure in results, and evaluates all child branches against in-memory facts.

~~~java
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

public final class Rules {
    private Rules() {}

    public enum Verdict { PASS, FAIL, UNKNOWN }

    public record Evaluation(
            String ruleId,
            Verdict verdict,
            List<Evaluation> children) {
        public Evaluation {
            requireId(ruleId);
            Objects.requireNonNull(verdict, "verdict");
            children = List.copyOf(children);
        }
    }

    @FunctionalInterface
    public interface Rule<C> {
        Evaluation evaluate(C context);
    }

    public static <C> Rule<C> leaf(
            String id, Function<C, Verdict> evaluator) {
        requireId(id);
        Objects.requireNonNull(evaluator, "evaluator");
        return context -> new Evaluation(id,
                Objects.requireNonNull(evaluator.apply(
                        Objects.requireNonNull(context, "context")), "result"),
                List.of());
    }

    public static <C> Rule<C> allOf(String id, List<Rule<C>> children) {
        List<Rule<C>> snapshot = checkedChildren(id, children);
        return context -> {
            Objects.requireNonNull(context, "context");
            List<Evaluation> results = snapshot.stream()
                    .map(child -> child.evaluate(context)).toList();
            Verdict combined = results.stream()
                    .anyMatch(e -> e.verdict() == Verdict.FAIL)
                    ? Verdict.FAIL
                    : results.stream()
                            .anyMatch(e -> e.verdict() == Verdict.UNKNOWN)
                            ? Verdict.UNKNOWN : Verdict.PASS;
            return new Evaluation(id, combined, results);
        };
    }

    public static <C> Rule<C> anyOf(String id, List<Rule<C>> children) {
        List<Rule<C>> snapshot = checkedChildren(id, children);
        return context -> {
            Objects.requireNonNull(context, "context");
            List<Evaluation> results = snapshot.stream()
                    .map(child -> child.evaluate(context)).toList();
            Verdict combined = results.stream()
                    .anyMatch(e -> e.verdict() == Verdict.PASS)
                    ? Verdict.PASS
                    : results.stream()
                            .anyMatch(e -> e.verdict() == Verdict.UNKNOWN)
                            ? Verdict.UNKNOWN : Verdict.FAIL;
            return new Evaluation(id, combined, results);
        };
    }

    public static <C> Rule<C> not(String id, Rule<C> child) {
        requireId(id);
        Objects.requireNonNull(child, "child");
        return context -> {
            Evaluation result = child.evaluate(
                    Objects.requireNonNull(context, "context"));
            Verdict combined = switch (result.verdict()) {
                case PASS -> Verdict.FAIL;
                case FAIL -> Verdict.PASS;
                case UNKNOWN -> Verdict.UNKNOWN;
            };
            return new Evaluation(id, combined, List.of(result));
        };
    }

    private static <C> List<Rule<C>> checkedChildren(
            String id, List<Rule<C>> children) {
        requireId(id);
        List<Rule<C>> snapshot = List.copyOf(children);
        if (snapshot.isEmpty()) {
            throw new IllegalArgumentException("Rule group must not be empty");
        }
        return snapshot;
    }

    private static void requireId(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Rule ID is required");
        }
    }
}
~~~

`List.copyOf` produces an unmodifiable list that rejects null elements. It does not make mutable objects stored inside immutable; leaves must uphold the contract not to mutate context or capture request data in shared state. [Java SE 21: List](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html#unmodifiable).

Java's `Predicate.and/or` short-circuits. The composer here intentionally evaluates fully to preserve the internal result tree, so it cannot be swapped directly for boolean predicates assuming identical traces. [Java SE 21: Predicate](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/function/Predicate.html).

Every leaf must be pure: no HTTP calls, no database queries, no mandatory audit writes, and no business mutations. When rules need external data, a resolver loads facts upfront under designed authorization and consistency contracts. If a leaf throws an exception, the composer never returns a permit; the caller must stop safely before mutation.

This is a skeleton illustrating semantics. It lacks configuration loading, duplicate-ID detection, depth bounds, resolver timeouts, and policy governance. Add those capabilities when real requirements demand them.

## 5. Building Facts for the Right Actor, Object, and Decision

Even an explicit tree returns wrong results if fed client-forged facts. Context must be constructed by a server-side resolver from verified identity, scoped request, grants, and authoritative related data.

| Fact Group | Source and Constraints |
|---|---|
| Actor/person/tenant | Verified principal combined with identity mapping and membership; selected tenant must be permitted |
| Grants, supervisor, and limit | Grant/policy store or claims accepted per validity contract; never read roles/limits from body |
| Branch assignment | Actor's relationship to the specific request's branch within the corresponding tenant |
| Amount, currency, maker, state, version | Server-loaded request; never use client-supplied amount as approval truth |
| Expected version | Untrusted command input, used solely to compare against server data |
| Risk | Result from authoritative source, bound to request/revision and suitable validity window |
| Evaluation timestamp | Server clock, captured consistently for one decision |

A minimal facts model, placed in the same package as the sample classes:

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record ApprovalFacts(
        ActorScope actor,
        RefundView refund,
        long expectedRowVersion,
        long reviewedContentVersion,
        Instant evaluatedAt,
        RiskState riskState) {
    public enum RiskState { CLEAR, BLOCKED, UNKNOWN }

    public ApprovalFacts {
        Objects.requireNonNull(actor, "actor");
        Objects.requireNonNull(refund, "refund");
        Objects.requireNonNull(evaluatedAt, "evaluatedAt");
        Objects.requireNonNull(riskState, "riskState");
        if (expectedRowVersion < 0 || reviewedContentVersion < 0) {
            throw new IllegalArgumentException("Invalid expected version");
        }
    }

    public record ActorScope(
            UUID tenantId,
            UUID personId,
            boolean activeMember,
            boolean approveGranted,
            boolean assignedToBranch,
            boolean supervisorInTenant,
            long limitMinor,
            String limitCurrency) {
        public ActorScope {
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(personId, "personId");
            Objects.requireNonNull(limitCurrency, "limitCurrency");
            if (limitMinor < 0) {
                throw new IllegalArgumentException("Invalid approval limit");
            }
        }
    }

    public record RefundView(
            UUID requestId,
            UUID tenantId,
            UUID makerPersonId,
            String state,
            long rowVersion,
            long contentVersion,
            long amountMinor,
            String currency,
            Instant approvalDeadline) {
        public RefundView {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(makerPersonId, "makerPersonId");
            Objects.requireNonNull(state, "state");
            Objects.requireNonNull(currency, "currency");
            Objects.requireNonNull(approvalDeadline, "approvalDeadline");
            if (rowVersion < 0 || contentVersion < 0 || amountMinor <= 0) {
                throw new IllegalArgumentException("Invalid refund snapshot");
            }
        }
    }
}
~~~

`ActorScope` is a snapshot for **the request under evaluation**. `assignedToBranch` is not a reusable flag across all of an actor's requests. The resolver must bind it to the exact request/branch/tenant while also verifying `supervisorInTenant` within that scope.

Booleans in this sample represent resolved results. If loading memberships or grants fails, the resolver must stop or return an explicit error rather than filling arbitrary defaults. Risk uncertainty is modeled explicitly with an enum to illustrate UNKNOWN. Records do not verify data on their own and must never be bound directly from HTTP bodies.

Amounts are integer minor units per the application's currency contract. Comparisons are valid only when currencies match. The sample performs no conversion and does not assume every currency has two decimal places.

## 6. Writing the Composite Policy Matching the Designed Tree

The class below uses `Rules` and `ApprovalFacts` from above. Short IDs are internal codes for the decision tree, not content to send verbatim to clients.

~~~java
import java.util.List;
import java.util.function.Predicate;

public final class RefundApprovalPolicy {
    private RefundApprovalPolicy() {}

    public static final String ID = "refund.approve.v1";

    private static Rules.Rule<ApprovalFacts> check(
            String id, Predicate<ApprovalFacts> predicate) {
        return Rules.leaf(id, facts -> predicate.test(facts)
                ? Rules.Verdict.PASS : Rules.Verdict.FAIL);
    }

    private static final Rules.Rule<ApprovalFacts> ROOT = Rules.allOf(ID,
            List.of(
                Rules.allOf("scope", List.of(
                    check("tenantMatches", f -> f.actor().tenantId()
                            .equals(f.refund().tenantId())),
                    check("activeMembership", f -> f.actor().activeMember()),
                    check("approvePermission", f -> f.actor().approveGranted())
                )),
                check("checkerDifferentFromMaker", f -> !f.actor().personId()
                        .equals(f.refund().makerPersonId())),
                Rules.<ApprovalFacts>leaf("clearForApproval", f ->
                        switch (f.riskState()) {
                            case CLEAR -> Rules.Verdict.PASS;
                            case BLOCKED -> Rules.Verdict.FAIL;
                            case UNKNOWN -> Rules.Verdict.UNKNOWN;
                        }),
                Rules.anyOf("assignment", List.of(
                    check("assignedToBranch", f -> f.actor().assignedToBranch()),
                    check("supervisorInTenant", f -> f.actor().supervisorInTenant())
                )),
                check("withinApprovalLimit", f -> f.actor().limitCurrency()
                        .equals(f.refund().currency())
                        && f.refund().amountMinor() <= f.actor().limitMinor()),
                Rules.allOf("transition", List.of(
                    check("pendingApproval", f ->
                            "PENDING_APPROVAL".equals(f.refund().state())),
                    check("rowVersionMatches", f ->
                            f.refund().rowVersion() == f.expectedRowVersion()),
                    check("reviewedContentMatches", f ->
                            f.refund().contentVersion() == f.reviewedContentVersion()),
                    check("beforeApprovalDeadline", f ->
                            f.evaluatedAt().isBefore(f.refund().approvalDeadline()))
                ))
            ));

    public static Rules.Evaluation evaluate(ApprovalFacts facts) {
        return ROOT.evaluate(facts);
    }
}
~~~

### 6.1. What This Structure Makes Clear

Supervisor sits strictly inside the `assignment` group. Root still enforces tenant, membership, grant, independent checker, risk, limit, and transition. If a supervisor is the maker, `checkerDifferentFromMaker` FAIL causes root to FAIL even though assignment PASSes.

If risk is UNKNOWN and all other groups PASS, root is UNKNOWN. Callers must not interpret UNKNOWN as "no problem found". If another mandatory condition already FAILed, root is FAIL per the combining table, while the result tree retains the risk branch's UNKNOWN status for internal diagnostics.

Deadline is an exclusive boundary: at exactly `approvalDeadline`, the rule fails. Unrecognized states do not satisfy `PENDING_APPROVAL`. Matching versions only verify data alignment; they do not grant caller permissions.

### 6.2. Where May Policy Be Modified?

In the sample, the root tree is assembled in one place and accepts no branches from payloads. Adding an exception requires changing that exact tree, preserving mandatory conditions, and updating versions/tests appropriately.

If a genuine emergency workflow needs to override a rule, model it as a dedicated action/transition with its own permissions, expiration, reason, and evidence. Appending `or(isAdmin)` at the end of a regular policy does not adequately express exception boundaries.

Adding a branch under OR tends to expand the permitted set; adding a mandatory condition under ALL tends to narrow it. When reviewing changes, identify exactly which cases become newly allowed or newly denied rather than merely checking whether the new rule runs.

## 7. Enforcing Decisions Before Mutation and Maintaining Consistency

### 7.1. Use-Case Call Path

The pseudocode below illustrates a new approval attempt. `transactions.required`, resolver, aggregate, repository, and exceptions are application-implemented contracts, not a complete Spring application:

~~~java
public ApprovalReceipt approve(ApproveCommand command) {
    return transactions.required(() -> {
        VerifiedCaller caller = identity.requireCurrentCaller();
        RefundRequest request = refunds
                .lockByTenantAndId(caller.tenantId(), command.requestId())
                .orElseThrow(RequestNotVisibleException::new);

        ApprovalFacts facts = factsResolver.resolve(
                caller, request.toSnapshot(), command, clock.instant());
        Rules.Evaluation result = RefundApprovalPolicy.evaluate(facts);

        if (result.verdict() == Rules.Verdict.UNKNOWN) {
            throw new ApprovalDecisionUnavailableException();
        }
        if (result.verdict() != Rules.Verdict.PASS) {
            throw new ApprovalRejectedException();
        }

        ApprovalReceipt receipt = request.approve(
                caller.personId(),
                facts.refund().contentVersion(),
                facts.evaluatedAt());

        refunds.save(request);
        evidence.append(receipt, result);
        return receipt;
    });
}
~~~

The resolver's contract must guarantee the actor in facts matches the caller, the resource matches the aggregate being updated, expected versions match the command, and permission data is verified. Never accept an `ApprovalFacts` submitted by the client and use it directly. `request.approve` continues protecting transitions and domain invariants owned by the aggregate; never expose public state setters letting other paths bypass conditions.

`transactions.required` must execute its body inside a transaction that rolls back on error as designed. Request, approval, and success evidence in this sample share the same transactional resource. If evidence is an HTTP call elsewhere, a local database transaction cannot make both commit atomically.

Controllers, batches, and consumers must go through this use case or an equivalent boundary enforcing the same guards. Disabling UI buttons only helps UX; callers can craft commands directly. Coarse route permissions also do not replace permissions on the exact request.

OWASP emphasizes protecting step ordering, transaction data, and execution-time checks to prevent step skipping or post-approval data tampering. In this example, approval must bind to the approved revision, and all subsequent execution steps must verify appropriate evidence. [OWASP: Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html#25-application-should-control-which-transaction-state-transitions-are-allowed).

### 7.2. Decisions Valid for Stale Snapshots Can Still Cause Wrong Updates

~~~text
T1 reads request 100 and gets PASS.
T2 modifies amount to 1,000 or changes beneficiary, then commits.
T1 uses old PASS to approve current request without version binding.
~~~

The rule tree cannot close this gap alone. Appropriate locking, versioning, or conditional writes are required to bind the decision to the exact written data.

In PostgreSQL, a `FOR UPDATE` row lock blocks conflicting writes/locks on that row until transaction end. Handle concurrency errors per actual isolation configuration; locking one row does not automatically lock all referenced data. [PostgreSQL 18: Row-Level Locks](https://www.postgresql.org/docs/18/explicit-locking.html#LOCKING-ROWS).

When using optimistic locking or conditional writes, check version/state at write time and verify the update count. If the write no longer matches, do not commit approval; roll back related writes and re-decide on fresh facts per retry contract.

All material edits—amount, currency, beneficiary—must increment the content version or create a new revision. Approvals persist the exact request/tenant/content version and matching snapshot. Incrementing version on only some edit paths leaves a bypass even when `reviewedContentMatches` looks right.

### 7.3. Other Facts Can Change Too

| Fact | What Must Be Protected Beyond the Rule Tree |
|---|---|
| Membership / grants / assignments | Define effective timing of permissions and coordinate revocations with decisions/updates when needed |
| Shared aggregate budget | Reservation, conditional updates, or concurrency control on the aggregate resource; not just locking each request |
| Risk outcome | Bind to request/revision, source, and validity window; stale results must not be reused arbitrarily |
| Deadline | Decide whether expiration is checked at evaluation, commit, or execution; one `evaluatedAt` does not guarantee all later points remain valid |
| Policy/config version | Select a consistent policy snapshot for the decision and record evidence of the version used |

When facts come from external services, avoid having leaves make remote calls while holding locks. You can pre-load revision-bound results and re-check binding/version/expiry inside the transaction, or choose another design with explicit consistency guarantees. Placing a stale result into a record does not make it current data.

Approving and executing a refund are distinct actions. A `RefundApproved` event does not authorize a consumer to skip execution guards or change the beneficiary. If using an outbox, write the intent in the same transaction; provider actions still need dedicated execution, deduplication, and reconciliation protocols.

## 8. Separating Policy Outcomes, Execution Obligations, and Explanations

### 8.1. Traces Are Not Public Responses

A result tree lets operators see that root FAILed due to `checkerDifferentFromMaker`, while assignment PASSed via supervisor. It also distinguishes root UNKNOWN due to unavailable risk scores from a denial due to missing permissions.

Never return this tree verbatim to callers. Even if the trace contains only IDs and verdicts, it can still leak policy structure or state of an out-of-scope request. Select public messages based on what the caller is allowed to know, while keeping detailed diagnostics in an access-controlled internal channel.

Do not flatten all FAIL leaves into a list of "denial reasons" while discarding structure. In `ANY(assignedToBranch, supervisorInTenant)`, a failing branch assignment is not an overall error if supervisor PASSed. Conversely, a mandatory UNKNOWN leaf must retain its significance even when other leaves PASSed.

With full evaluation in this composer, every leaf runs against the provided facts unless an exception aborts evaluation. If optimizing with short-circuiting, traces must distinguish unevaluated nodes from FAIL/UNKNOWN nodes. Never falsely log that a check ran when it did not.

### 8.2. Mandatory Obligations Must Be Enforced

A policy may require secondary approval, recent re-authentication, or persisted evidence before completion. Never treat returning PASS alongside a string `"needs additional approval"` as protecting the effect if the caller still proceeds to write a succeeded state.

Model those as mandatory conditions over verified evidence or separate guarded workflow steps. If the obligation is writing success evidence in the same transaction, failing to write that evidence must trigger the flow's rollback contract.

A pure condition must not create reservations, send notifications, or write approvals. When rule B depends on data mutated by rule A, that is side-effecting orchestration requiring a workflow or transaction. Never hide effect ordering inside ALL or ANY.

### 8.3. Audits Must Match the Final Outcome

Success evidence should bind action, real actor, tenant, request/revision, timestamp, policy version, and key source versions needed for traceability. Traces supplement how the policy evaluated; they do not replace snapshots or binding approvals to material content.

Denial events need a mechanism surviving rollbacks if investigations require them. Never expect rows written inside a rolled-back transaction to persist. Never log tokens, secrets, or entire sensitive payloads just to explain a decision.

Error contracts should distinguish missing permissions, state/version conflicts, unavailable facts, and infrastructure failures appropriately. Never collapse everything into HTTP 200, nor mask every failure behind a single 403 code. A rejected call may emit a security event as designed, yet it must never produce a committed approval or unintended provider effect.

## 9. Retries, Dynamic Policies, and Version Changes

### 9.1. Never Reuse PASS as Permanent Permission

Never cache decisions solely by request ID. Different callers, different tenants, new revisions, new grants, or elapsed deadlines can change the verdict. If caching is needed, specify full bindings and bounded staleness; sensitive guards must still be enforced at mutation time.

For an already-completed command, retries may want to return the prior receipt. The policy for **creating a new approval** requires pending status, so it should not be applied unchanged to **re-reading a completed command's receipt**. The replay path has its own authentication, tenant, action/key scope, fingerprint, and result-access checks.

A `notProcessedYet` rule does not claim an idempotency key. Two concurrent requests can both read it as unprocessed. The ledger requires unique constraints or claiming mechanisms and transactions binding key, fingerprint, mutation, and outcome. Same key with altered command must trigger conflict handling; another actor's key must never open receipt access.

If retrying after a conflict re-evaluates the decision, reload required facts/versions and apply the chosen policy contract. If a system permits continuing under a previously accepted decision, its evidence and validity limits must be explicit. Never let retries silently pick a different policy from the initial run without explicit design.

### 9.2. Dynamic Configuration Must Not Erase Mandatory Boundaries

Allowing a configuration screen to adjust monetary thresholds or branch assignments does not grant permission to edit the entire root. You can separate them:

~~~text
root = ALL(
  mandatoryScopeAndIdentity,
  configuredEligibility,
  mandatoryWorkflowAndVersion
)
~~~

The loader must reject unrecognized rules/operators, empty groups, circular references, ambiguous duplicate IDs, and configurations missing mandatory parts. Enforce limits on depth, node count, and fact-resolution cost. Clients must never submit arbitrary expressions to execute as privileged code.

The `Rules` skeleton in this lesson does not validate all those configuration invariants on its own. When loading external configs, build a dedicated parser/compiler with validation before activating a tree.

An active policy should be selected as a consistent version snapshot. Never mix half a tree from an old version with half from a new version within one decision. Control who can publish policies and audit permission-expanding changes; policy rollbacks are also permission changes requiring review.

### 9.3. Review Changes by the Permitted Set

When adding a branch or changing an operator, state the concrete impact:

| Change | What to Examine |
|---|---|
| Add a branch to ANY | Group gains a new way to pass; should the new branch replace all existing branches? |
| Remove a condition from ALL | Does it drop a mandatory invariant across every permissive path? |
| Move a rule from root into a supervisor branch | Can checkers or supervisors bypass that check? |
| Change UNKNOWN to FAIL at a leaf | Could NOT turn it into PASS or distort diagnostics? |
| Optimize evaluation order | Preserves verdicts only when facts and rules are pure; does trace or cost change? |
| Change policy version while reusing old receipts/caches | Is the old decision's binding still acceptable under the workflow? |

With pure conditions and identical facts, reordering children inside ALL/ANY does not change the verdict under the defined table. That does not hold automatically for first-match loops or side-effecting rules.

## 10. Testing Both Composition and Business Boundaries

### 10.1. Testing Composer Semantics

The JUnit Jupiter example below requires both standard test and parameterized test support. Place classes in the same package as `Rules`. It tests the combining table, UNKNOWN through NOT, and empty configurations without needing a database.

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class RulesCompositionTest {
    private Rules.Rule<String> constant(String id, Rules.Verdict value) {
        return Rules.leaf(id, context -> value);
    }

    @ParameterizedTest
    @CsvSource({
        "PASS, PASS, PASS, PASS",
        "PASS, FAIL, FAIL, PASS",
        "PASS, UNKNOWN, UNKNOWN, PASS",
        "FAIL, PASS, FAIL, PASS",
        "FAIL, FAIL, FAIL, FAIL",
        "FAIL, UNKNOWN, FAIL, UNKNOWN",
        "UNKNOWN, PASS, UNKNOWN, PASS",
        "UNKNOWN, FAIL, FAIL, UNKNOWN",
        "UNKNOWN, UNKNOWN, UNKNOWN, UNKNOWN"
    })
    void combinesAccordingToContract(
            Rules.Verdict a, Rules.Verdict b,
            Rules.Verdict expectedAll, Rules.Verdict expectedAny) {
        var children = List.of(constant("a", a), constant("b", b));
        assertEquals(expectedAll,
                Rules.allOf("all", children).evaluate("facts").verdict());
        assertEquals(expectedAny,
                Rules.anyOf("any", children).evaluate("facts").verdict());
    }

    @Test
    void negatingUnknownDoesNotGrantPermission() {
        var rule = Rules.not("notBlocked",
                constant("blocked", Rules.Verdict.UNKNOWN));
        assertEquals(Rules.Verdict.UNKNOWN,
                rule.evaluate("facts").verdict());
    }

    @Test
    void emptyGroupsAreConfigurationErrors() {
        assertThrows(IllegalArgumentException.class,
                () -> Rules.<String>allOf("emptyAll", List.of()));
        assertThrows(IllegalArgumentException.class,
                () -> Rules.<String>anyOf("emptyAny", List.of()));
    }
}
~~~

### 10.2. Testing Policy Structure With Business Cases

A sound composer can still receive a flawed tree. The suite below uses types from Sections 5–6 to verify the supervisor exception inside the composite policy itself. Fixed UUIDs serve as fixture data.

~~~java
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class RefundApprovalPolicyTest {
    private static final UUID TENANT_A = new UUID(0, 1);
    private static final UUID TENANT_B = new UUID(0, 2);
    private static final UUID MAKER = new UUID(0, 3);
    private static final UUID CHECKER = new UUID(0, 4);
    private static final UUID REQUEST = new UUID(0, 5);
    private static final Instant NOW = Instant.parse("2026-11-23T03:00:00Z");

    private Rules.Verdict decide(UUID actorTenant, UUID person,
            boolean assigned, boolean supervisor, ApprovalFacts.RiskState risk) {
        var actor = new ApprovalFacts.ActorScope(
                actorTenant, person, true, true,
                assigned, supervisor, 10_000, "VND");
        var refund = new ApprovalFacts.RefundView(
                REQUEST, TENANT_A, MAKER, "PENDING_APPROVAL",
                4, 7, 5_000, "VND", NOW.plusSeconds(60));
        var facts = new ApprovalFacts(actor, refund, 4, 7, NOW, risk);
        return RefundApprovalPolicy.evaluate(facts).verdict();
    }

    @Test
    void assignmentAndSupervisorAreAlternativesWithinMandatoryScope() {
        assertEquals(Rules.Verdict.PASS, decide(TENANT_A, CHECKER,
                true, false, ApprovalFacts.RiskState.CLEAR));
        assertEquals(Rules.Verdict.PASS, decide(TENANT_A, CHECKER,
                false, true, ApprovalFacts.RiskState.CLEAR));
        assertEquals(Rules.Verdict.FAIL, decide(TENANT_A, CHECKER,
                false, false, ApprovalFacts.RiskState.CLEAR));
    }

    @Test
    void supervisorCannotBypassTenantOrMakerSeparation() {
        assertEquals(Rules.Verdict.FAIL, decide(TENANT_B, CHECKER,
                false, true, ApprovalFacts.RiskState.CLEAR));
        assertEquals(Rules.Verdict.FAIL, decide(TENANT_A, MAKER,
                false, true, ApprovalFacts.RiskState.CLEAR));
    }

    @Test
    void supervisorCannotBypassRiskResult() {
        assertEquals(Rules.Verdict.UNKNOWN, decide(TENANT_A, CHECKER,
                false, true, ApprovalFacts.RiskState.UNKNOWN));
        assertEquals(Rules.Verdict.FAIL, decide(TENANT_A, CHECKER,
                false, true, ApprovalFacts.RiskState.BLOCKED));
    }
}
~~~

### 10.3. Additional Matrix Before Production Use

| Scenario | What Must Be Proven |
|---|---|
| Caller holds role but membership/grant is inactive | Cannot bypass via supervisor or client-supplied data |
| Two accounts share the same person identity | Cannot bypass independent checker rule |
| Amount equals limit and one minor unit over | Comparison boundary is exact; mismatched currency never treated as same unit |
| At deadline or past deadline | Fails the sample's time rule |
| Stale state or content version | Cannot approve newer data with an older decision |
| Amount/beneficiary edited via another endpoint | Content version/binding changes per contract; old approval does not stay valid |
| Missing policy, empty config, throwing or null-returning leaf | No approval or external effect is created |
| Reordering pure leaves | Verdict stays unchanged; trace reflects actual order |
| Two transactions approve the same revision | Approval and transition counts never exceed designed invariants |
| Two requests consume final remaining aggregate budget | Aggregate limit is never breached due to races |
| Retry with same key but changed fingerprint | Creates no unauthorized new effect |
| Replay receipt from another actor/tenant | Never leaks private results |
| Invoked via batch/consumer or admin API | Passes through corresponding enforcement boundaries |
| Save/evidence fails | Never commits partial approval or success state in the same-DB pattern |

When testing concurrency, coordinate two transactions with interleaved schedules. Two sequential calls do not prove races are blocked. When testing rollback/commit, re-read using an appropriate fresh transaction or connection rather than inferring from entities remaining in the test's persistence context.

Each rejection test should inspect state/version, approval, outbox, and relevant provider calls. Receiving the expected exception type does not by itself prove the system produced no prior side effect.

The Java snippets in this lesson are educational examples; they have not been compiled or executed inside a concrete application project during authoring.

## 11. Practice Exercise: Adding a Second Approval Without Opening Bypass Paths

New requirement: requests above a business threshold require two independent checkers. Supervisors still replace only the branch-assignment condition and may never waive tenant, risk, authority, or the two-person requirement.

1. Draw the policy tree for adding an approval and the policy for executing the refund. Specify at which step both approvals are required so the system does not demand two approvals before creating the first one.
2. Identify authoritative facts: revision, each checker's identity, assignment, limits, and the dual-approval threshold. Specify how evidence is invalidated when material fields change.
3. Write mandatory and exception branches. Explain why adding `ANY(supervisor, secondApprovalExists)` at root violates the requirement.
4. Choose a concurrency mechanism so two duplicate requests cannot record two approvals from the same person or execute the payout twice.
5. Add test cases for a maker with a supervisor role, two accounts sharing one person identity, altering the beneficiary between the two approvals, UNKNOWN risk, and retrying after recording an approval.
6. Design internal traces/evidence, public responses, and receipt read permissions on replay. Indicate which data must never be logged.

A complete design must articulate the rule tree, fact sources, failure semantics, decision validity timing, and where invariants are enforced at write time. When every permissive branch satisfies all mandatory conditions, adding exceptions or evolving workflows has a solid foundation for review and testing.
