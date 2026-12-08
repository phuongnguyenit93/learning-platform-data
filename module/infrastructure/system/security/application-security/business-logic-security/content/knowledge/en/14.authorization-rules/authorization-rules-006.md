# Delegated authorization: scoped and verifiable delegation

In the **Authorization Rules** chapter, delegated authorization is allowing a subject to perform certain actions using authority delegated by another subject, within a defined scope and conditions. The delegate does not automatically become the delegator, nor receive all of the delegator's permissions.

In the business logic security module, this mechanism must prevent using delegation for self-approval, exceeding limits, accessing wrong objects, or continuing to act after revocation. Decisions must combine real identity, object-level permissions, business state, transactions, and idempotency.

This lesson uses the example of a department head delegating expense-request approval to another staff member. The numbers merely illustrate system policy; the key part is how limits are bound and enforced.

After this lesson, you will be able to:

- Distinguish the acting user, authority granter, target resource, and calling application.
- Design a delegation record with explicit scope, actions, limits, and validity window.
- Verify delegated permission in use without bypassing object-level permissions or separation of duties.
- Handle revocation, sub-delegation, multiple services, and asynchronous tasks.
- Test expanded permissions, wrong objects, duplicate requests, and limit contention.

## 1. Why simply adding an onBehalfOf field is dangerous

Suppose Minh logs into his own account and sends:

```http
POST /expense-requests/er-123/approve
Content-Type: application/json

{
  "onBehalfOf": "lan",
  "approvedBy": "lan"
}
```

If the server switches the actor's identity to Lan and runs Lan's normal permission checks, Minh can pick anyone with higher privileges to act through. Having a genuine delegation record while the server ignores that record's scope is equally dangerous.

For example, Lan delegated approval only up to 20 million VND in department A, yet the API lets Minh exercise all of Lan's permissions across the entire organization. A mechanism meant for task handover becomes a privilege-escalation path.

Never accept `onBehalfOf`, `X-Act-As-User`, or a user ID from the client as proof of authority. A client may select a delegation record it wishes to invoke, but the server must verify the record, relationships, and applicable conditions.

Sharing Lan's password also fails to create a verifiable delegation design. It destroys attribution of who actually acted, makes individual revocation difficult, and cannot constrain Minh's actions.

## 2. Four roles to keep separate

| Role | Meaning | Example |
| --- | --- | --- |
| Actual acting user | Authenticated subject requesting the action | Minh |
| Authority granter | Subject holding rights who permitted scoped reuse per policy | Lan |
| Target subject or resource | Person, org, or object affected by the action | Expense request ER-123 of department A |
| Calling app or service | Technical component forwarding or making the call | Expense web app, approval service |

The four roles need not be four separate accounts. What matters is that the system never drops these relationships as calls cross APIs, queues, or other services.

In this lesson, internal names are used:

```text
actorPersonId      = person actually making the decision
delegatorPersonId  = person granting authority
delegationId       = delegation record being used
clientId           = application or service sending the request
resourceId         = business object being acted upon
```

This is an application model, not a claim that every token protocol uses identical field names. The meaning of `subject` or `sub` must be interpreted by token type and issuer contract; never assume it is always the actor or always the represented person.

Individual identity must be determined from trusted sources. One person holding both a regular account and an admin account may still be the same individual when checking self-approval or separation of duties.

## 3. Example policy: bounded expense-approval delegation

Suppose Lan holds expense approval permission in department A with a current limit of 100 million VND. The system allows Lan to create delegation D7 for Minh:

- Only action `APPROVE_EXPENSE`.
- Only tenant T1 and department A.
- At most 20 million VND per approval decision.
- Total value approved via D7 cannot exceed 50 million VND.
- Explicit start and end timestamps.
- No further sub-delegation permitted.
- Minh must be an employee eligible to use delegations in the organization.
- D7 cannot be used to approve requests created by Minh or Lan, or where either is the payout beneficiary per the example policy.

The example policy also requires Lan to still hold corresponding authority when a new decision is accepted. If Lan's current limit drops to 15 million, D7 does not let Minh continue approving an 18 million request merely because the record still reads 20 million.

Not every delegation model chooses this validity rule. Some systems have independent delegation contracts or different persistence rules. What is mandatory is explicitly defining how source permission changes affect issued delegations, and enforcing it consistently.

Minh does not need to already possess full approval rights like Lan, because delegation exists to grant bounded capability. Still, Minh must meet baseline conditions like an active account, eligibility to receive delegation, and compliance with mandatory policies.

## 4. Usable permission is the intersection of constraints

Under the policy above, an action is accepted only when:

```text
actor identity and calling app are verified
AND actor is eligible to use delegation
AND delegation matches actor, tenant, is active, and is unrevoked
AND action is within delegated set
AND object is within delegated scope
AND delegator still currently holds permission for that action and object
AND no separation-of-duties violation
AND business state and content are valid
AND per-decision and cumulative limits remain sufficient
AND checking and recording are protected against concurrent updates
```

You can picture D7's usable rights as the intersection of active source rights, D7's scope, and mandatory system policies. Never combine all of Minh's rights with all of Lan's rights and let requests pick the most favorable combination.

Examples:

| Request | Outcome under D7 |
| --- | --- |
| Approve 12M VND, dept A, created by someone else, enough cumulative limit | Can be permitted after remaining checks |
| Approve 25M VND, dept A | Exceeds per-decision limit |
| Approve 10M VND, dept B | Outside object scope |
| Edit payout account on ER-123 | Not in delegated actions |
| Reject request when D7 only allows `APPROVE_EXPENSE` | Not implicitly permitted merely by belonging to approval flow |
| Approve request created by Minh | Violates separation of duties |
| Approve after Lan loses source permission | Blocked per chosen validity policy |

If Minh holds separate independent rights, the system may offer a path using his own rights per policy. Never silently fall back from a rejected D7 command to another right, causing audits to misstate the decision basis.

## 5. Designing the delegation record

A model may include:

| Data | Purpose |
| --- | --- |
| `delegationId`, `tenantId` | Identification and organizational scope boundary |
| `delegatorPersonId`, `delegatePersonId` | Identifies authority granter and recipient |
| `allowedActions` | Explicit action set, never defaulting to all rights |
| Resource scope | E.g., allowed departments, projects, or object groups |
| Limits and currency | Per-action cap and cumulative total if applicable |
| `startsAt`, `endsAt` | Active validity window |
| `state`, `revokedAt` | Validity and revocation |
| `canRedelegate`, `parentDelegationId` | Sub-delegation rules and parent link if supported |
| `version`, policy version | Prevents stale updates and explains decisions |
| Creator, reason, and audit | Provenance tracing of changes |

Scopes should use canonical identifiers or server-managed predicates. Never store an arbitrary condition string that clients might turn into broader queries, nor rely on `departmentId` in an approval body to prove the object belongs to department A.

Any edit widening permissions must be treated as an authoritative policy change: raising limits, extending end times, adding departments, or enabling sub-delegation. Never treat it like editing an ordinary note.

For cumulative limits, store usage records or a ledger sufficient to explain every consumed amount. A single total field unlinked to decisions makes retries, reconciliation, and corrections difficult.

## 6. Issuing a delegation is also an action requiring authorization

Holding approval rights does not automatically grant delegation rights. The system needs a dedicated policy deciding who may delegate which rights to whom.

For instance, when Lan creates D7, the server checks:

1. Lan is permitted to delegate expense approval within this scope.
2. Proposed scope and limits do not exceed the transferable portion of her authority.
3. Minh is a valid recipient and is not locked or excluded from the organizational scope.
4. Time window is valid and does not exceed policy maximum duration.
5. Sub-delegation is not enabled if Lan or the grant type prohibits it.
6. No prohibited relationships per separation-of-duties policy.
7. Changes requiring additional approval have completed that workflow.

```http
POST /delegations
Content-Type: application/json

{
  "delegatePersonId": "minh",
  "allowedActions": ["APPROVE_EXPENSE"],
  "departmentIds": ["department-a"],
  "perApprovalLimitVnd": 20000000,
  "totalLimitVnd": 50000000,
  "startsAt": "2026-11-22T03:00:00Z",
  "endsAt": "2026-11-25T03:00:00Z",
  "canRedelegate": false
}
```

These fields are proposals. The server takes the granter from authenticated context, verifies every bound, and persists an authoritative record. If an administrator creates on Lan's behalf, verify act-on-behalf creation rights and record both the actual actor and granter per policy; never let the body pick a higher-privileged person.

## 7. Using a delegation on a specific object

Minh might send:

```http
POST /expense-requests/er-123/approve
Idempotency-Key: approve-er123-d7-round2-01
Content-Type: application/json

{
  "delegationId": "d7",
  "expectedRequestVersion": 11,
  "expectedContentRevision": 2
}
```

The server does not turn Minh into Lan. It builds a context containing actor Minh, grant D7, delegator Lan, and the verified calling application.

Data-loading checks must verify:

- D7 belongs to the active tenant and was issued to Minh.
- ER-123 is loaded within appropriate scope, never trusting client-declared organization.
- Department, creator, beneficiary, amount, and state come from persisted data.
- Content under review matches the revision the user intends to approve.
- Lan has current authority over ER-123 and D7 does not widen that authority.
- Anti-self-approval guards apply to both the actual actor and represented person per policy.

Checking only `createdBy != delegatorPersonId` allows Minh to approve his own request under Lan's name. Checking only `createdBy != actorPersonId` allows Lan to have Minh approve a request Lan created. This example intentionally blocks both.

The persisted decision must reflect “Minh acted using D7 issued by Lan”, rather than recording only `approvedBy = Lan` and erasing the actual decision-maker.

## 8. Java illustration: checking an expense-approval delegation

The code below models only VND approval actions. Records are constructed from server-verified data, never client-supplied claims. The example uses Java 16+ records.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

enum ExpenseState {
    DRAFT, PENDING_APPROVAL, APPROVED, REJECTED
}

record DelegatedActor(
        UUID tenantId,
        UUID personId,
        boolean eligibleToUseDelegation) {
}

record ApprovalDelegation(
        UUID tenantId,
        UUID delegatorPersonId,
        UUID delegatePersonId,
        UUID departmentId,
        long perApprovalLimitVnd,
        Instant startsAt,
        Instant endsAt,
        boolean active) {
}

record ExpenseView(
        UUID tenantId,
        UUID departmentId,
        UUID requestedByPersonId,
        UUID beneficiaryPersonId,
        long amountVnd,
        ExpenseState state) {
}

final class DelegatedApprovalPolicy {
    private DelegatedApprovalPolicy() {
    }

    static void requireAllowed(
            DelegatedActor actor,
            ApprovalDelegation grant,
            ExpenseView expense,
            Instant now,
            boolean delegatorMayApproveThisExpense) {
        Objects.requireNonNull(actor);
        Objects.requireNonNull(grant);
        Objects.requireNonNull(expense);
        Objects.requireNonNull(now);

        UUID actual = Objects.requireNonNull(actor.personId());
        UUID owner = Objects.requireNonNull(grant.delegatorPersonId());

        require(actor.eligibleToUseDelegation(), "ACTOR_NOT_ELIGIBLE");
        require(Objects.requireNonNull(actor.tenantId())
                .equals(grant.tenantId()), "ACTOR_TENANT_MISMATCH");
        require(Objects.requireNonNull(grant.tenantId())
                .equals(expense.tenantId()), "RESOURCE_TENANT_MISMATCH");
        require(actual.equals(grant.delegatePersonId()),
                "WRONG_DELEGATE");
        require(!actual.equals(owner), "SELF_DELEGATION_NOT_SUPPORTED");
        require(grant.active(), "DELEGATION_INACTIVE");
        require(!now.isBefore(grant.startsAt()), "NOT_STARTED");
        require(now.isBefore(grant.endsAt()), "DELEGATION_EXPIRED");
        require(Objects.requireNonNull(grant.departmentId())
                .equals(expense.departmentId()), "OUT_OF_SCOPE");
        require(expense.state() == ExpenseState.PENDING_APPROVAL,
                "WRONG_STATE");
        require(expense.amountVnd() > 0
                && expense.amountVnd() <= grant.perApprovalLimitVnd(),
                "AMOUNT_NOT_ALLOWED");
        require(delegatorMayApproveThisExpense,
                "DELEGATOR_AUTHORITY_MISSING");

        require(!actual.equals(expense.requestedByPersonId())
                && !owner.equals(expense.requestedByPersonId()),
                "REQUESTER_CONFLICT");
        require(!actual.equals(expense.beneficiaryPersonId())
                && !owner.equals(expense.beneficiaryPersonId()),
                "BENEFICIARY_CONFLICT");
    }

    private static void require(boolean condition, String code) {
        if (!condition) {
            throw new SecurityException(code);
        }
    }
}
```

`ApprovalDelegation` is a type scoped by the data-loading layer exclusively for `APPROVE_EXPENSE`. If using a generic grant, check the allowed action set before constructing or applying the model. Never interpret every delegation as approval authority.

`delegatorMayApproveThisExpense` is the result of an authoritative server permission check on this exact object, not a body flag. That check must evaluate current limits and required source permission conditions.

The snippet does not yet check cumulative limits, versions, concurrent revocation, or identity provenance. Required fields and VND figures must be validated when constructing the model; never pass an amount in another currency into `amountVnd`. Services must also guard checks and writes with appropriate transactions.

## 9. Transactions protecting limits and decisions

Suppose D7 has 15 million cumulative limit remaining, and two requests simultaneously approve two 10 million requests. If both read the limit first and update later, total approved amount can exceed the limit even though each request is below 20 million.

Processing flow can be:

```text
BEGIN TRANSACTION
  claim idempotency key processing
  if same already-committed command: check view permission and return old result

  protect grant and limit data via lock or version protocol
  load and protect request, approval round, and related snapshot
  check identity, source rights, validity, and grant scope
  check object permissions and separation of duties
  check version, revision, state, and per-decision limit
  consume cumulative limit if sufficient
  record decision with actor, delegator, grant, and snapshot
  update approval round and request state per policy
  write audit, outbox, and idempotency result
COMMIT
```

Paths revoking or modifying grants must participate in the same consistency mechanism. If locking, define a consistent lock order for grant, limit, and object to reduce deadlocks. With permission sources in other services, define validity evidence and decision boundaries rather than assuming a local transaction locks the entire system.

Conditional limit update example:

```sql
UPDATE delegation_budget
SET used_vnd = used_vnd + :amount_vnd,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND delegation_id = :delegation_id
  AND version = :expected_budget_version
  AND :amount_vnd > 0
  AND :amount_vnd <= total_limit_vnd - used_vnd;
```

Domain constraints must ensure monetary amounts and limits stay in valid ranges. Proceed only when exactly one row updates; zero updated rows does not constitute a successful approval.

Limit consumption, usage ledger entries, and decision persistence share the same transaction when in the same database. If the decision fails to persist, never let the limit stay deducted alone. Each consumption needs an identifier so retries do not double-count.

Under the example policy, cumulative limits count the value of committed approval decisions. Re-processing a request or failing a later step does not automatically refund the limit. If business rules allow limit restoration, that must be a grounded rule and ledger entry, never erasing old usage records.

## 10. Tokens, scopes, and inter-service calls

A valid token may carry or reference delegation information, yet a valid signature does not replace the full business decision.

Receiving endpoints must verify per platform mechanisms:

- Issuer and credential authenticity.
- Intended audience or API for which the credential is used.
- Expiration, token type, and required validity conditions.
- Actor identity, calling app, and trusted delegation context.
- Required technical scopes or permissions, combined with business records and policy.

A scope like `expense:approve` does not indicate whether ER-123 in tenant T1 may be approved, for what amount, or whether conflicts of interest exist. Those conditions must still be evaluated.

Applications and services also have their own permissions. Being registered or allowed to call an API does not mean a client may exercise every permission of every user. Cases where a service acts under its own authority versus user delegation must be distinguished in policy and audit.

Multi-hop example:

```mermaid
sequenceDiagram
    participant M as Minh
    participant W as Expense App
    participant A as Approval Service
    participant P as Policy and Grant Source
    M->>W: Request approval of ER-123 via D7
    W->>A: Call with API-scoped credential and verified context
    A->>P: Check D7, actor, source authority, and scope
    P-->>A: Decision and validity data
    A->>A: Business checks, transaction, limit consumption
    A-->>W: Committed outcome
    W-->>M: Display decision and delegation basis
```

Never blindly forward a token intended for service A to service B. If the platform provides token exchange or cross-service authority propagation, it must be authorized, audience-restricted, and preserve actor provenance and required scope.

Receiving services must never trust arbitrary identity headers from a caller lacking authority to assert that identity. Authentication boundaries across proxies, applications, and APIs must be explicit.

## 11. Sub-delegation must narrow permissions

In the example, D7 forbids sub-delegation, so Minh cannot create D8 based on authority received from Lan. Being able to approve via D7 does not implicitly grant permission to issue another grant.

If the product supports delegation chains, each child grant must be constrained by its parent grant:

```text
child actions no broader than parent actions
child object scope no broader than parent scope
child duration does not exceed parent duration
child limits create no authority beyond parent allocation
sub-delegation depth and relationships comply with policy
```

The system must detect cycles, enforce depth limits, and verify authoritative links. Never accept a client-sent ID list and treat it as a valid authority chain.

Cumulative limits are particularly prone to multiplication. A parent grant with a 50 million cumulative limit cannot spawn two child grants each independently consuming 50 million if the parent invariant remains 50 million. Consumption must be tracked or allocated across relevant levels via a consistent mechanism.

Revoking a parent grant or losing authority along a link must have defined rules affecting child grants. If chain-wide revocation must take effect on new decisions, checking only the leaf grant is insufficient.

Never aggregate rights from incompatible branches to perform an action no single grant actually allows. If a policy combines multiple authority bases, define combination rules explicitly and test them separately.

## 12. Revocation and distinct expiration semantics

Distinguish clearly:

| Expiring entity | What ceases to be valid? |
| --- | --- |
| Credential or access token | Ability to use that credential to call APIs per protocol |
| Delegation grant | Ability to initiate new actions based on the grant per policy |
| Approval decision | Validity of a recorded decision under the business workflow |
| In-flight operation | Authority and obligation to finish an already-accepted operation |

In the example, D7 expiring blocks accepting new approval decisions. It does not erase valid decisions already committed earlier. Whether prior decisions remain eligible for payout or get revoked must be determined separately by approval policy and the execution gate.

Likewise, Lan losing permissions after a committed decision does not rewrite history into never-approved. Revoking active decisions requires dedicated rules and actions.

When D7 is revoked concurrently with a new decision, an authoritative boundary must decide which is accepted first. Checking a grant and writing a decision at an unprotected point can allow a new decision after revocation took effect per contract.

Tokens or caches holding D7 details may persist after revocation. If an API validates tokens offline without corresponding status checks or invalidation, instant revocation cannot be assumed. Systems must choose and publish accurate validity semantics, designing caches, versions, or authoritative source checks accordingly.

When required authority data cannot be fetched, block new actions or return retryable errors per contract. Never treat a temporary policy-service outage as reason to default-permit previously seen grants.

## 13. Background tasks must preserve the original actor

Suppose Minh sends an approval command while D7 is valid, yet the app only enqueues a message for a worker to process later. Two designs exist:

1. The intake transaction already established and committed the approval decision. The worker only executes follow-up effects like notifications.
2. The transaction only saved an approval intent. The worker later evaluates and creates the decision.

In the second design, creating the message before expiration does not prove the worker may approve after expiration. Checks are needed at the decision-acceptance boundary per policy, or an explicit, bounded prior execution authorization mechanism must exist.

Messages should reference actor, grant, object, snapshot or revision, and corresponding operation via durable data. Never store only `executeAs = Lan` and let the worker decide using full service credentials.

Workers must separate their own technical privileges from business authority required for the command. A service account may be allowed to update tables yet still lack authority to bypass grants or separation of duties.

If an operation causes effects outside the database, record the intent and a stable operation ID, then resolve unknown outcomes via reconciliation. Revoking a grant does not automatically undo funds or changes already applied by an external system.

## 14. Preventing confused deputy and privilege-escalation paths

Confused deputy occurs when a highly privileged component performs an action for a caller that the caller is unauthorized to request in that context.

For instance, an approval service holds admin credentials, accepts `expenseId` and `onBehalfOf` from a client, and calls the backend as Lan. If it omits checking D7 on ER-123, the service's privileges mask Minh's lack of authority.

Points to protect:

- Direct APIs, bulk APIs, and admin tools all check the same delegation scope.
- Callers cannot self-select source identity or forge valid grant evidence.
- Amount, department, creator, and beneficiary fields come from the authoritative object.
- Grant-editing APIs prevent recipients from raising limits, extending dates, or enabling sub-delegation.
- Permissions to create/edit policies, identity mappings, or approval groups are proportionally controlled.
- A read grant cannot be used to write; an approval grant cannot be used to edit approved content.

Delegation also does not grant permission to read all of the delegator's fields. Minh may need to inspect data to review ER-123, but not salaries, investigation notes, or other data Lan can access. Readable fields and documents need policies matching the assigned task.

Filtering resource lists or showing “requests actionable under D7” helps the UI, yet action APIs must still re-check every object. Lists can go stale and callers can submit IDs absent from the list.

## 15. Idempotency and auditing of delegated decisions

Retrying the same command must never deduct limits or record votes multiple times. Command fingerprints should bind meaningful data:

```text
tenant and actor
delegationId
action
object, approval round, and snapshot or revision
decision content and command version preconditions
```

Same key with a changed grant or object is a different intent and must be rejected per idempotency contract. Different keys must also not bypass the “one decision per current task” invariant or double-consume limits.

When returning committed outcomes, re-authenticate and check current permission to view the result. Re-executing approval just because the grant expired after success is unnecessary; yet an idempotency record is also not a public read permit.

Audits should answer:

| Information | Meaning |
| --- | --- |
| Actual actor and account used | Who truly submitted the decision |
| Delegator and delegation ID/version | Under whose authority |
| Calling app or service chain | Through which components |
| Object, snapshot, action, and outcome | What was decided on which content |
| Applied limits and consumed amount | Why the decision stayed in bounds |
| Policy version and authoritative timestamp | Which rules were evaluated |
| Operation, idempotency, and correlation IDs | Links retries, events, and related effects |

Distinguish denied attempts to use D7 from accepted decisions. Never log `approvedBy = Lan` as if Lan clicked approve directly. Never dump tokens or credential secrets into logs to compensate for missing actor context.

## 16. Testing scope, separation of duties, and time

| Test case | Expected result |
| --- | --- |
| Minh uses D7 with valid action, department, and limit | Accepted only after all remaining guards pass |
| Another user knows D7's ID | Cannot use Minh's grant |
| Uses D7 on another tenant or department | No decision recorded and no limit deducted |
| Injects `onBehalfOf`, `approvedBy`, or department in body | Does not alter authority source or object data |
| Lan holds permission but lacks delegation rights | Cannot create a valid grant |
| Minh lacks standalone approval rights but qualifies for D7 | Evaluated under grant, not required to hold all of Lan's rights |
| Minh or Lan is requester or beneficiary | Blocked per example's separation-of-duties policy |
| Same person uses another account to bypass self-approval | Still caught when identity linkage falls under policy scope |
| Edits content or rejects using an approve-only grant | Cannot expand action set |
| Before `startsAt`, exactly at `endsAt`, or revoked | Behavior matches defined time and validity rules |
| Lan's limit drops below amount to approve | Blocks new decision per current source-authority policy |
| Minh enables `canRedelegate` or creates unauthorized child grant | No sub-delegation rights formed |

Chain and token cases must test wrong audience, untrusted issuer, cyclic chains, revoked parent grant, and child scope broader than parent. Syntactically valid tokens must never bypass these business errors.

## 17. Testing concurrency, background tasks, and failures

| Scenario | Invariant or behavior to preserve |
| --- | --- |
| Two decisions compete for remaining cumulative limit | Total consumed never exceeds cap |
| Revocation races with decision acceptance | Outcome obeys designed validity boundary |
| Limit reduction races with grant usage | Never updates based on stale cap outside contract |
| Crash after consuming limit but before writing decision | Transaction leaves no orphaned deduction |
| Response lost after commit, retried with same key | No extra deduction or extra vote |
| Different key for same already-decided task | No duplicate business effect |
| Snapshot modified concurrently with approval | Decision never attaches to unreviewed new content |
| Worker processes intent after grant expires | Checked at decision-creation boundary, not just enqueue time |
| Cache retains stale grant after revocation | Behavior matches published revocation guarantee |
| Policy service unavailable | Never falls back to full delegator or service authority |
| Two child grants consume parent limit concurrently | Total usable rights never multiply |
| Stale event arrives after grant modification | Never misapplied to new version or decision |

Inspect request data, decisions, usage ledgers, limits, audits, and outbox entries. An error response does not prove safety if the amount was already charged to the limit or an execution command was already created beforehand.

Transaction and contention tests must use real storage, locking, or versioning mechanisms. Mocking an “allowed” result and invoking two functions sequentially does not prove the system preserves limits concurrently.

Operations should monitor out-of-scope grant attempts, expired grant calls, abnormal limit changes, conflicting retries, and discrepancies between usage ledgers and total consumed values. Signals aid investigation; authorization decisions must still be enforced inline during processing.

## 18. Applying delegated authorization to your system

1. Identify actual actor, authority granter, calling application, and target resource from trusted data.
2. Define who may delegate which rights, to whom, and whether sub-delegation is permitted.
3. Store grants with explicit actions, scopes, limits, currencies, time bounds, and versions.
4. Choose semantics for source-right changes, revocation, and committed decisions; avoid merging them into one generic active flag.
5. Check each object, state, content, and conflict of duties for both actor and represented subject per policy.
6. Protect limits and decision persistence with transactions, conditional updates, and deduplication data.
7. Propagate delegation context across services and background jobs without using broad technical privileges to bypass business rules.
8. Design tokens, caches, retries, delegation chains, and audits matching chosen validity guarantees.
9. Test wrong person, wrong scope, expiration, revocation, concurrent requests, and mid-write failures.

Safe delegation lets someone act with a bounded portion of assigned authority while preserving real attribution and business constraints. Every decision must prove who acted, under which grant, on which object, and why grant conditions still held at the system's acceptance boundary.
