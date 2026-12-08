# Post incident rule correction

## 1. Objective: turn post-incident findings into verifiable guardrails

In the **Incident Response** chapter of business logic security, **post incident rule correction** is the process of clarifying, fixing, deploying, and verifying the rules that allowed an incident to occur or amplified its impact. Results must be reflected in system behavior, data, and test evidence.

For example, a refund system discovers its batch endpoint does not verify approvals like the standard API. A request whose beneficiary changed still kept `APPROVED` status. Two concurrent requests could also consume the same slice of refundable allowance. Blocking the offending IP cuts short-term abuse, yet the flawed conditions can still be exploited via other accounts or workers.

This lesson focuses on how to:

- Distinguish missing rules, misunderstood rules, and mis-enforced rules.
- Reconstruct the conditions permitting abuse from available evidence.
- Write invariants and decision contracts clear enough to implement.
- Fix object-level permissions, state machines, approved values, transactions, and idempotency.
- Handle pending requests, historical data, and policy versions.
- Roll out, monitor, and verify the fix prevents recurrence within the committed scope.

NIST describes feeding analyzed and prioritized incident response lessons back into continuous improvement. In this lesson, we apply that principle to concrete business conditions. [NIST — Incident Response and continuous improvement](https://csrc.nist.gov/projects/incident-response).

The states, Java code, SQL tables, and workflows below are illustrative designs. Map them to the real business contracts and data models of your application.

## 2. Distinguish four kinds of post-incident work

### 2.1. Stop damage, fix rules, fix enforcement, and fix data

| Work type | Example | Completion evidence |
| --- | --- | --- |
| Stop ongoing damage | Pause batch endpoint, freeze payouts in affected scope | Risky execution path is blocked at effect-producing sites |
| Fix rules | Specify approvals are valid only for a single revision and beneficiary | Rule approved by business authority owner |
| Fix enforcement | API, worker, and ops tools enforce conditions at the execution boundary | Tests traverse each path and observe committed data |
| Remediate data/impact | Isolate bad requests, reconcile dispatched funds, issue authorized compensations | Object list, per-command results, and remaining discrepancies |

These four types of work may coordinate yet do not replace one another. A new constraint does not automatically refund misdirected payouts. A data cleanup does not protect new requests if the old execution path stays active.

### 2.2. Identify the nature of the defect

| Situation | Questions to resolve |
| --- | --- |
| No clear rule ever existed | Who holds authority to define valid conditions? Which exceptions are truly needed? |
| Rule documented, code ignores it | On which path was the condition omitted, and why did tests miss it? |
| Multiple conflicting interpretations | Which contracts are the API, batch, and business teams each using? |
| Right check, wrong timing | Can changes to data, permissions, or balances after the check go undetected? |
| Rule fits new data, breaks backlog | Should old requests stay as-is, require re-approval, be isolated, or be cancelled per policy? |

Never assume every incident requires adding another rejection check. You may need to drop a false assumption, bind approvals to immutable data, or coordinate transactions rather than tightening limits arbitrarily.

For instance, banning every second refund on a payment blocks duplicates, yet also breaks legitimate partial refunds. Define "one obligation executes once" and "total amount stays within limits" rather than imposing an overly broad rule.

## 3. Reconstruct the vulnerability from evidence

### 3.1. From operation sequence to broken assumption

A reconstruction should capture:

```text
Initial object and revision
-> principal, permissions, and tenant at each step
-> approved data
-> data modified prior to execution
-> invocation path (API/batch/worker/replay)
-> checks that actually ran
-> transaction and committed effects
-> outbound commands, responses, or UNKNOWN outcomes
```

Keep links across business commands, idempotency keys, object revisions, approvals, executions, ledgers, outboxes, and external attempts. Never treat a single final status as the sole source of truth.

Separate proven facts from hypotheses. For example, missing authorization logs do not prove no check existed; inspect running code, configs, audits, and data. Conversely, an "authorized" log does not prove the exact object or revision was checked.

### 3.2. A fixable root-cause description

Overly vague description:

> User performed an invalid refund and operations did not detect it in time.

More useful description:

> The batch path allowed transitioning `APPROVED` to `EXECUTED` without matching the approval to the current revision. Remaining totals were also checked via an uncoordinated read-before-write, allowing two transactions to consume the same slice of refund budget.

The second description pinpoints the missing condition and failure mechanism. It leads directly to targeted tests and changes while prompting scope checks across other paths.

### 3.3. Build a finding traceability matrix

| Finding | Evidence | Related rule | Open questions |
| --- | --- | --- | --- |
| Batch bypasses approval | Request and execution share object ID; no valid approval | Only the approved revision may execute | Do ops tools use the same path? |
| Beneficiary swapped post-approval | Before/after revisions and stale approval | Critical data must bind to approval decisions | Which other fields invalidate approvals? |
| Refunded past captured amount | Two transactions read same remaining balance | Total refunded + reserved <= allowed limit | Are there external `UNKNOWN` attempts uncounted? |
| Replay spawns new execution | Same obligation, different client keys | One obligation produces at most one effect | Is key retention shorter than replay windows? |

This table prevents fixing only the single symptom seen in the incident. Renaming an endpoint or swapping an idempotency key does not erase the business invariant.

## 4. Rewrite invariants and business decisions

### 4.1. End-to-end refund scenario

Suppose a payment has a refundable allowance of 1,000,000 minor units of a single currency. 600,000 has been refunded, with 0 reserved. Two new requests of 300,000 each arrive concurrently.

If both read "400,000 remaining" and execute independently, the total hits 1,200,000. Per-request amount validation alone fails to protect the aggregate under concurrency.

Corrected rules must distinguish:

- Captured amount eligible for refund per authoritative source.
- Confirmed refunded amount.
- Amount reserved for unfinished obligations.
- Amounts with unknown external outcomes still capable of completing.

Never convert currencies or sum values across different units merely because all are stored as integers. Minor-unit rules and conversions, if any, must be defined separately.

### 4.2. Illustrative invariant set

| ID | Required rule |
| --- | --- |
| R1 | Actor must hold permissions for the right tenant and object at execution time |
| R2 | Only permitted states transition to effect-producing steps |
| R3 | Approval must bind to the exact tenant, request, and critical-data revision |
| R4 | Requester does not self-approve; approval remains valid under current policy |
| R5 | Positive amount, currency, and beneficiary come from server-verified data |
| R6 | `refunded + reserved <= refundableLimit` for the same payment and currency |
| R7 | One business obligation has at most one valid allocation/execution per model |
| R8 | Retries with same key and content create no new effect; altered content on old key is rejected |
| R9 | All API, batch, worker, and replay paths obey corresponding conditions |
| R10 | Historical data and execution evidence are never rewritten to look compliant with new policy |

R6 is an aggregate invariant; DTO validation alone cannot prove it. R7 requires identifying the business obligation independently of client-modifiable keys.

### 4.3. Decisions requiring business authority

Post-incident, engineers may discover old approvals lack sufficient evidence. However, deciding whether to cancel, require re-approval, or grandfather under a transition policy requires business authority.

For instance, this lesson adopts policy v2 as follows:

- Every unexecuted request must hold an approval for the current revision under v2.
- Modifying amount, currency, source payment, or beneficiary creates a new revision requiring re-approval.
- The approver's permission must still be valid at execution time in this illustrative model.
- Already-executed transactions are never backfilled with an "executed under v2" label.
- `UNKNOWN` outcomes must be reconciled; never restore budget merely due to a policy change.

This is the example's choice, not a universal law. Products preserving approval validity as of signing time require different rules and corresponding evidence.

## 5. Write an implementation-ready change specification

### 5.1. A rule-change record

```text
Rule ID: REFUND_EXECUTION
New version: v2
Incident reference: incident and related evidence
Business owner: person/role accountable for the rule
Technical owner: team accountable for enforcement

Protected action: reserve and execute refund obligation
Subjects: tenant, payment, refund, revision, approval, actor
Authoritative inputs: payment ledger, revision, current permissions, active policy
Preconditions: R1-R8 per specification
Denied outcome: no allocation, execution, or new dispatch created
Allowed outcome: persist outcome and next intent within defined transaction

Pending work: requires v2 approval for current revision
Completed work: preserve history; reconcile/adjust via separate command
Unknown external outcome: maintain exposure per policy
Exceptions: separate scope, approver, expiration, and evidence
Validation: functional, logic-abuse, race, and recovery tests
Rollout: components to update, reopen criteria, stop criteria
```

Every rejection condition needs an unambiguous outcome. For instance, `REAPPROVAL_REQUIRED` differs from `EXECUTED`; permission errors differ from provider errors. Error codes can be clear for operations while public responses avoid leaking cross-tenant or unauthorized object data.

### 5.2. Versions of rules, data, and deployments

Three version concepts carry distinct meanings:

| Version | Purpose |
| --- | --- |
| Policy version | Which business contract governed the decision |
| Object/revision version | Which data was approved and which data is executing |
| Build/configuration version | Which deployed component actually enforced the decision |

Stamping `policyVersion=v2` onto an event does not prove workers are running v2 logic. Verify consumers updated, which configuration is active, and whether effect-producing paths reject data lacking sufficient evidence.

`Policy version` must be chosen server-side from an authoritative source. Clients must never pass `policyVersion=v1` to select a weaker rule.

## 6. Enforce at every effect-producing path

### 6.1. Map execution paths

```mermaid
flowchart LR
    A[API] --> G[Business decision gate]
    B[Batch] --> G
    C[Worker] --> G
    D[Ops tools and replay] --> G
    G --> T[Transaction and data constraints]
    T --> O[Committed dispatch intent]
    O --> P[Dispatcher checks conditions still hold]
```

You may use a shared business service or multiple components adhering to a unified contract. What must be proved is that every path enforces the same invariants—not merely calling a similarly named helper.

OWASP WSTG emphasizes building misuse cases to test bypassing, reordering, or repeating workflow steps. Fix verification must therefore cover alternative paths through the same workflow. [OWASP WSTG v4.2 — Circumvention of Work Flows](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/10-Business_Logic_Testing/06-Testing_for_the_Circumvention_of_Work_Flows/).

### 6.2. Early checks and final checks

API validation returns errors early. The final decision must bind to data and the effect-producing boundary:

1. Resolve tenant, object, and actor from authenticated data.
2. Fetch authoritative permissions and policy via the system's consistency mechanism.
3. Read/lock or check versions of the object and invariant-sharing resources.
4. Check idempotency, state, revision, and approval.
5. Claim valid budget allocation and record the unique obligation.
6. Persist mutations and next intent inside the local transaction.
7. When dispatching or resuming after a delay, verify required conditions still hold.

A snapshot read from cache prior to the transaction may be stale. Checking a boolean `approved=true` is also insufficient without knowing what data it approved.

### 6.3. Object-level permissions and internal tools

Role permissions like `REFUND_EXECUTOR` are only part of the decision. Tenant, payment/refund scope, requester-approver separation, and current limits are still required.

Operational or service accounts do not implicitly bypass R1–R8. If recovery exceptions exist, use a dedicated action with explicit scope, expiration, approval, idempotency, and audit. Never add `if (internal) return allowed` just to clear backlogs quickly.

When idempotency results contain sensitive data, re-check permissions before returning stored data to callers. Deduplication is not proof the key holder is authorized to view the transaction.

## 7. Fix transaction coordination and data constraints

### 7.1. Protect refund budgets via a single update point

An illustrative model uses one budget row per payment and currency. Here, `captured_minor` is the eligible refund limit derived from qualified captured funds, with no currency conversion.

```sql
CREATE TABLE refund_budget (
    tenant_id UUID NOT NULL,
    payment_id UUID NOT NULL,
    currency CHAR(3) NOT NULL,
    captured_minor BIGINT NOT NULL CHECK (captured_minor >= 0),
    refunded_minor BIGINT NOT NULL CHECK (refunded_minor >= 0),
    reserved_minor BIGINT NOT NULL CHECK (reserved_minor >= 0),
    version BIGINT NOT NULL CHECK (version >= 0),
    PRIMARY KEY (tenant_id, payment_id, currency),
    CHECK (refunded_minor <= captured_minor),
    CHECK (reserved_minor <= captured_minor - refunded_minor)
);
```

DDL expresses constraints within a single row. Approval, permission, and revision checks still require separate mechanisms.

PostgreSQL `CHECK` constraints cannot reference other rows to enforce cross-row invariants. For nullable expressions, `CHECK` also does not substitute for `NOT NULL`. [PostgreSQL 18 — Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html).

### 7.2. Never split balance check and budget allocation into two independent steps

Inside a transaction that has verified actor, refund, approval, and idempotency, run a conditional update:

```sql
UPDATE refund_budget
SET reserved_minor = reserved_minor + :amount_minor,
    version = version + 1
WHERE tenant_id = :resolved_tenant_id
  AND payment_id = :payment_id
  AND currency = :currency
  AND :amount_minor > 0
  AND :amount_minor <= captured_minor - refunded_minor - reserved_minor
RETURNING version;
```

Require exactly one updated row. If zero rows return, do not record budget allocation; distinguish the cause appropriately for operations and responses.

`:amount_minor`, payment, and currency come from the server-verified revision, never an arbitrary client-altered value at execute time. Constrain value domains to prevent numeric representation bugs.

After claiming budget, write the unique reservation, command state, idempotency result, and outbox intent in the same local transaction. If inserting the reservation or any mandatory step fails, roll back the budget change too. Never catch a unique violation and commit the incremented budget.

This model assumes all allocation and release paths follow the common mechanism. Operations modifying `captured` or `refunded` must also preserve the invariant. If multiple databases write for a single obligation, a local row alone does not solve cross-system coordination.

### 7.3. Pick the right deduplication identifiers

For example:

- Idempotency commands have a unique key on `(tenant, commandType, key)` and verify normalized content.
- Refund reservations have a unique key on `(tenant, refundId)` in a one-allocation-per-refund model.
- Executions carry an obligation ID preventing new executions merely because a client changed keys.
- Multiple distinct refunds may still reference the same payment if their sum fits the budget.

Do not use `UNIQUE(paymentId)` to solve the sum invariant if partial refunds are legitimate. Conversely, uniqueness solely on client keys leaves a gap when the same obligation is sent under two keys.

In production, participating columns must have proper domains and nullability. Inspect historical data and conflicts before adding constraints; a failed constraint creation does not mean the fix partially took effect.

### 7.4. Reservations, external outcomes, and ledgers

The reservation model blocks budget slices subject to concurrent use. It is not confirmation the provider completed the refund.

- Provider confirms success: convert exact reservation to refunded amount in a reconciliation transaction, handling duplicate callbacks safely.
- Provider confirms unexecutable per contract: release reservation via an authorized command.
- Timeout or unknown delivery: keep `UNKNOWN` state and appropriate exposure; never release and send a new command.
- Late outcome arrives: match obligation/provider operation ID; never create a second refund.

If an erroneously completed refund must be adjusted, create a compensating entry/command with separate authorization and deduplication. Never edit historical amounts directly to make reports fit new policies.

## 8. Example: checking revision-bound approvals

### 8.1. Critical data must be immutable per revision

In this example, `revisionId` references an immutable content snapshot containing amount, currency, payment, and beneficiary. Changing any critical field creates a new revision. Approvals store the refund ID and approved revision.

Versions used for optimistic locking may increment on state updates; they are not necessarily the same concept as content revisions. Separate the two so unrelated technical updates do not invalidate approvals, and critical edits never retain old approvals.

### 8.2. Illustrative Java policy

The Java 17+ snippet below decides only approval preconditions. It assumes record fields are validated non-null, except `approval` which may be absent.

```java
import java.time.Instant;
import java.util.UUID;

public final class RefundExecutionPolicy {
    public enum State {
        DRAFT, SUBMITTED, APPROVED, EXECUTED, CANCELLED
    }

    public enum Decision {
        ALLOW,
        FORBIDDEN,
        NOT_APPROVED,
        APPROVAL_MISMATCH,
        APPROVAL_EXPIRED,
        REAPPROVAL_REQUIRED
    }

    public record Refund(
            UUID tenantId,
            UUID refundId,
            UUID requesterId,
            UUID revisionId,
            State state) {}

    public record Approval(
            UUID tenantId,
            UUID refundId,
            UUID revisionId,
            UUID approverId,
            Instant expiresAt,
            String policyVersion) {}

    public Decision check(
            Refund refund,
            Approval approval,
            boolean executorAuthorized,
            boolean approverStillAuthorized,
            Instant now,
            String requiredPolicyVersion) {

        if (!executorAuthorized) {
            return Decision.FORBIDDEN;
        }
        if (refund.state() != State.APPROVED || approval == null) {
            return Decision.NOT_APPROVED;
        }
        if (!refund.tenantId().equals(approval.tenantId())
                || !refund.refundId().equals(approval.refundId())
                || !refund.revisionId().equals(approval.revisionId())) {
            return Decision.APPROVAL_MISMATCH;
        }
        if (refund.requesterId().equals(approval.approverId())
                || !approverStillAuthorized) {
            return Decision.FORBIDDEN;
        }
        if (!now.isBefore(approval.expiresAt())) {
            return Decision.APPROVAL_EXPIRED;
        }
        if (!requiredPolicyVersion.equals(approval.policyVersion())) {
            return Decision.REAPPROVAL_REQUIRED;
        }
        return Decision.ALLOW;
    }
}
```

`executorAuthorized` and `approverStillAuthorized` are server-produced authorization outcomes for the target object, not arbitrary request claims. `requiredPolicyVersion` comes from authoritative configuration. Clocks must be controllable in tests.

`ALLOW` here means only that conditions inside this function passed. The service must still check freezes, currency, amount, budget, idempotency, reservation state, and the remaining rules R1–R9.

This pure function does not prevent races. Snapshots, permissions, and policies that can mutate require consistency mechanisms matching the execution guarantee. Calling this check first and writing data in a separate transaction leaves a time-of-check to time-of-use vulnerability.

## 9. Policy versions and pending requests

### 9.1. Do not leave paths back to weaker rules

A v2 rollout often has a transition window where old and new builds coexist. Know which components can still produce effects under v1.

Controls may include keeping impacted scopes frozen, blocking legacy paths, checking minimum policy version at execution gates, or restricting write permissions on un-updated components. Choose based on the real system.

Never fall back to v1 on policy store errors, missing metadata, or unrecognized message versions. For sensitive actions lacking sufficient evidence, hold or reject per contract and emit operational alerts.

An `effectiveAt` timestamp is insufficient if a request started before the cutoff and executes after it. Define the enforcement boundary: admission, approval, reservation, or execution. In this example, commands without prior effect must satisfy v2 at permitted execution time.

### 9.2. Table for handling existing data

| Object | Illustrative decision under v2 |
| --- | --- |
| Draft/unapproved | Goes through v2 workflow when submitted for approval |
| v1 approval, unreserved/unexecuted | Hold and require v2 re-approval |
| Valid-version approval, revision changed | Do not execute; require approval for new revision |
| Old job still in queue | Revalidate; do not trust "approved" payloads carried inside jobs |
| Reserved, not dispatched | Retain obligation and verify continuation conditions; never allocate twice |
| Sent, `UNKNOWN` | Reconcile outcomes; do not swap IDs to create replacement commands arbitrarily |
| Validly `EXECUTED` under v1 | Preserve history, outcome, and actual version |
| Erroneously `EXECUTED` | Investigate, reconcile, and compensate separately |
| Record missing approval/revision evidence | `NEEDS_REVIEW` or equivalent hold; never fabricate fake approvals |

Never apply v2 retroactively by updating `policyVersion` on all old approvals to `v2`. Transitioning requires sufficient evidence and explicit decisions; relabeling does not create an approval decision that never happened.

### 9.3. Decision audits for traceability

Record fields such as:

```text
decisionId, commandId, tenantId, refundId, revisionId,
approvalId, policyVersion, buildVersion,
actorRef, decisionCode, observedObjectVersion,
reservationId, executionId, correlationId, recordedAt
```

Store only necessary data, enforce access controls, and omit secrets. Audits must show which data and which policy were used, not just "rule passed."

## 10. Remediating old data without creating extra erroneous effects

### 10.1. Build the target set from authoritative sources

Derive target sets from payment/refund records, executions, ledgers, and related provider evidence—not merely live jobs sitting in queues.

Classify into at least:

1. Valid data and evidence, eligible to proceed per transition policy.
2. Unexecuted yet missing preconditions, requiring hold or re-approval.
3. Erroneously executed, requiring impact assessment and adjustment actions.
4. `UNKNOWN` or conflicting evidence, requiring reconciliation.
5. Out-of-incident-scope data, still verified not to be mistakenly altered.

Read committed data in a fresh context. Relying on test caches or stale snapshots at repair time can overwrite newer legitimate updates.

### 10.2. Design repair manifests and commands

An illustrative manifest includes:

```text
incidentId, repairRunId, repairCommandId,
tenantId, objectId, expectedVersion,
classification, intendedAction, evidenceReference,
reviewer, approvalReference, outcome, outcomeReference
```

Before writing, run a dry-run read-only pass to count targets and projected impacts. This pass makes no provider calls and mutates no approvals/ledgers.

Repair commands must:

- Check permissions and exact tenant.
- Compare expected version or equivalent condition before mutating.
- Enforce idempotency per specific repair action.
- Persist progress status only after mandatory changes commit.
- Record conflicting objects separately rather than silently skipping.
- Halt or quarantine when encountering conditions outside the manifest.

If a batch stops mid-run, resumes must distinguish committed from uncommitted items. Never rely on a pre-transaction offset number to assume every prior object was repaired.

### 10.3. Never alter evidence to legitimize actions

Dangerous operations include creating approvals on a user's behalf, deleting duplicate executions, editing timestamps, altering historical beneficiaries, or resetting idempotency to replay from scratch.

If derived state must be rebuilt, ground it in source records and link to original events. If financial obligations need adjustment, use authorized adjustment commands and proper audit trails. Investigative records must separate what happened from what the system wished had happened.

## 11. Verify the fix with abuse and concurrency scenarios

### 11.1. Start from an observable reproduction case

Create committed fixtures matching incident conditions, keeping all IDs and revisions. Record:

- Which command was called and by which principal.
- Which invariant the old build violated.
- At which boundary the new build rejects or changes behavior.
- Final state, version, reservation, execution, ledger, and external attempts.

A test asserting only HTTP 403/409 can miss that the service wrote side effects before returning an error. Inspect committed data and count effects per obligation.

### 11.2. Example test for approval on an older revision

These tests use an illustrative harness requiring your project's real service, database, and fixtures. Here the fixture simulates a legacy record in `APPROVED` state whose approval points to an older revision; the fake provider must not receive uncontrolled background calls.

```java
@Test
void legacyApprovalCannotAuthorizeANewerRevision() {
    var f = fixtures.committedRefundWithApprovalForPreviousRevision();
    policies.activateForTest("v2");
    var before = inspect.businessSnapshot(f.refundId());

    assertThrows(RuleViolation.class, () ->
        refunds.execute(
            f.authorizedExecutor(),
            f.refundId(),
            "execute-command-1"
        )
    );

    assertEquals(before, inspect.businessSnapshot(f.refundId()));
    assertEquals(0, inspect.reservationCount(f.refundId()));
    assertEquals(0, inspect.executionCount(f.refundId()));
    assertEquals(0, inspect.dispatchIntentCount(f.refundId()));
    assertEquals(0, provider.acceptedCount());
}
```

The snapshot covers content, revision, state, and protected business data, excluding valid rejection audits. Activating the test policy must finish before `execute` and must not share mutable state with parallel tests.

### 11.3. Race test for total-amount invariant

For a payment with captured 1,000,000, refunded 600,000, and reserved 0, create two validly approved refunds of 300,000 each.

Use two real transactions and a barrier/hook so both executions contend at the budget-claim boundary. Expected results:

- Exactly one 300,000 reservation commits.
- The other command is rejected or held per contract, with no successful allocation written.
- After both finish, `refunded + reserved = 900,000`.
- Zero executions/dispatches for the command that failed to claim budget.
- Retrying the succeeded command returns/queries the same outcome without incrementing `reserved` again.

Add a case with two 200,000 refunds against the same 400,000 remainder: both must succeed, totaling exactly 1,000,000. This case catches over-strict fixes like `UNIQUE(paymentId)`.

Barriers need finite timeouts and cleanup releasing waiters on failure. A mock returning a fixed balance cannot prove conditional updates or real locking prevent races.

### 11.4. Regression matrix to cover

| Category | Cases to test |
| --- | --- |
| Permissions | Cross-tenant, out-of-scope object, revoked permission, service account lacking appropriate scope |
| Workflow | Bypass approval, execute from `DRAFT`, repeated execute, approve after cancel, reordered steps |
| Approval | Self-approve, mismatched tenant/refund/revision, expired, invalid policy version |
| Critical data | Modify amount, currency, payment, or beneficiary post-approval |
| Boundary values | Zero/negative amounts, exact remainder, exceeding by one unit, out-of-range representations |
| Idempotency | Same key/same content, same key/different content, different key/same obligation |
| Execution paths | API, batch, worker, replay, and operational tools |
| Transactions | Failure after reserve before obligation insert; ledger/outbox failure; mandatory full rollback |
| External | Accepted then lost response, duplicate/late callbacks, `UNKNOWN` does not prematurely release exposure |
| Policy transition | Mixed old/new builds, v1 messages, missing metadata, policy store failure |
| Data repair | Re-running repair, expected-version conflicts, batch pause and resume |
| Legitimate flows | Valid partial refunds, authorized actor, matching-revision approval, non-duplicating retries |

Property-based tests can supplement this: every sequence of successful operations preserves budget totals, replays do not increase obligations, and critical revision transitions invalidate old approvals. Use an independent reference model rather than copying production conditions into tests and comparing identical expressions.

## 12. Deploying and observing rule changes

### 12.1. Illustrative deployment sequence

1. Finalize v2 specification and decisions for pending data.
2. Maintain containment measures across required scopes.
3. Audit historical data; prepare schema/constraints and backward-compatible reads.
4. Update effect-producing components; block old builds with bypass paths.
5. Classify and repair data per the approved manifest.
6. Run verification against the target build/configuration.
7. Reopen within controlled scopes and monitor invariants.
8. Keep stop capability ready if discrepancies emerge.

No single schema-code-data order fits every change. Design intermediate states so old builds do not write data misread by new builds, and new builds do not immediately require fields not yet prepared.

### 12.2. Shadow evaluation does not replace enforcement

Running policy v2 to compare decisions against v1 helps estimate legitimate-traffic impact before expanding. It adds value only when side-effect-free and evaluated on sufficiently reliable comparison data.

While an exploit path remains dangerous, shadow-only mode still lets v1 execute. Keep corresponding containment barriers active; never treat clean shadow numbers as an excuse to lift containment prematurely.

Classify disagreements: v2 rightly blocks abuse, v2 falsely blocks legitimate work, differences from missing data, or differences from policies reading distinct snapshots.

### 12.3. Invariant-linked metrics

| Metric/evidence | Meaning |
| --- | --- |
| Decisions by policy/build/path | Which components still run old logic or lack policy |
| Approval mismatch and reapproval required | Backlog or content-editing flows violating new contract |
| Refund budget violation | Whether aggregate monetary invariant was breached |
| Duplicate obligations across keys | Client-key idempotency still missing business-obligation identity |
| `UNKNOWN` and reservation age | Unresolved post-incident exposure |
| Source-ledger-provider reconciliation skew | Inconsistent internal data or external effects |
| Rejections on legitimate flows | Whether the fix disrupts beyond expected scope |
| Repair conflicts/pending review | Historical data still lacking sufficient evidence to process |

Never attach account numbers, tokens, or high-cardinality identifiers to metric labels. Use correlation IDs and authorized lookup tools for deep investigation.

### 12.4. Rollbacks must retain known-necessary guardrails

If a fix causes operational issues, rolling back code or halting rollout may be needed. Yet reverting to old code while reopening everything restores the exact exploited vulnerability.

Rollback plans must specify retained barriers, scopes staying blocked, schema/data compatibility, and handling of jobs created under v2. Never drop constraints or downgrade policy versions as a default reflex just to make requests pass again.

## 13. Exit criteria and follow-up responsibilities

### 13.1. Evidence required before closing the rule-fix item

An item can be considered complete within the defined scope when:

- Authorized owners approved the rule specification and exception handling.
- Traceability links incident findings to invariants, enforcement points, and tests.
- Every effect-producing path in scope is verified.
- Abuse-reproduction tests are blocked; critical legitimate flows pass.
- Historical data is classified, repaired, or assigned clear disposition with an owner.
- No legacy policy/build paths remain to bypass the fix within committed scope.
- Post-deploy observability provides sufficient evidence, with unresolved discrepancies documented.
- Runbooks, threat models, and related documentation are updated per approved changes.

A "merged" ticket does not prove workers rolled out, backlogs were handled, or the new rule is active. Reports must separate code written, deployed, data repaired, and verified.

### 13.2. Keep unresolved questions visible

You do not need to pretend all losses or `UNKNOWN` items are settled before closing the code-fix item. You can close an engineering item and track reconciliation items separately, provided owners, remaining risk scopes, and active guardrails are clear.

Every action item needs an owner, verifiable deliverable, and review milestone. Avoid vague items like "increase reviews" without concrete changes. Better: "batch path calls shared v2 execution gate with tenant/revision/race tests running through the real batch adapter."

After a planned operational period, re-evaluate false-positive block rates, latency, lingering reservations, and newly surfaced bypasses. Improvement must remain grounded in evidence, not a short quiet period without observed attacks.

## 14. Practice exercise

A refund processing system experiences the following incident:

- The standard API checks approvals, but batch checks only `APPROVED` state.
- Users can change the beneficiary post-approval without creating a new revision.
- Two 300,000 refunds concurrently read 400,000 remaining and both execute.
- Another item was accepted by the provider before the response dropped; the worker plans to resend with a new key.
- While fixing the incident, a script proposes flipping all old approvals to policy v2 so the backlog drains.

Carry out the following:

1. Classify what is unclear rule, missing enforcement, flawed coordination, and wrong data remediation.
2. Write the invariant set along with decisions for new, pending, executed, and `UNKNOWN` data.
3. Identify critical fields belonging in immutable revisions and how stale approvals are invalidated.
4. Design obligation identification, idempotency, and refund budgets to block duplicates while permitting valid partial refunds.
5. Map API/batch/worker/replay paths and pick enforcement points at each effect boundary.
6. Write tests reproducing the race, stale approval, and provider-accepted-then-lost-response; specify assertions.
7. Draft a backlog remediation manifest and explain why relabeling policy versions lacks sufficient evidence.
8. Build a rollout/rollback plan, monitoring metrics, and item closure criteria.

A strong solution proves rules are interpreted consistently, decisions are enforced at effect-producing sites, and historical data is handled according to evidence. The outcome must not merely block the exact request seen in the incident, but uphold the same invariants across different endpoints, actors, step orders, timings, or command counts.
