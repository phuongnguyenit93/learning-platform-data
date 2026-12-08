# Privilege abuse scenario

## 1. Objective and scope

In the **Abuse Cases** chapter, a privilege abuse scenario describes how a subject uses an existing capability to achieve an outcome exceeding their authority. The subject may be validly authenticated, hold a real role, and not tamper with any token; the flaw lies in how the application decides authorization for the specific action and target object.

Affected assets may include approval decisions, money, merchandise, data, access permissions, or the ability to complete a workflow. A single successful self-approval can unlock multiple downstream effects even though the initial request only changed one status.

After this lesson, you will be able to:

- Distinguish function-level authorization, object-level authorization, and business conditions.
- Write an abuse scenario with an actor, initial legitimate permissions, action sequence, and prohibited outcome.
- Detect combining permissions from multiple scopes into ungranted authority.
- Enforce no-self-approval rules, organization/unit limits, and accepted content integrity.
- Bind authorization decisions to state machines, transactions, idempotency, and audit evidence.
- Design a test matrix covering UI, API, batch, and worker paths.

Examples use a purchase-request workflow within a multi-unit organization. Roles, amounts, and policies are learning assumptions; learners are not asked to access any real system to execute the scenario.

## 2. Permissions must bind to action, object, and conditions

A question such as "does this user have a manager role?" is insufficient to decide which requests they may approve. You must determine:

```text
Who is acting?
Which action is requested?
Which tenant, unit, and processing relation does the object belong to?
Which permission authorizes that exact combination?
Which state, limit, and version remain valid?
Are there prohibiting conditions such as self-approval or conflict of duties?
```

### 2.1. Violation patterns that can overlap

| Situation | Primary gap |
| --- | --- |
| User without approve permission can still invoke approve feature | Function-level authorization |
| Approver for unit Y approves a request for unit X | Object-level and scope authorization |
| User authorized to approve in the right unit approves their own request | Separation-of-duties condition |
| User permitted only to edit notes also edits `approvedBy` or status | Attribute-level and business-operation authorization |
| Service with broad technical privileges acts on commands from an unauthorized user | Source of authority and delegation scope |

OWASP API1 distinguishes being allowed to use a function from being allowed to act on a designated object. Object IDs in UUID format or hard-to-guess identifiers do not substitute for object-level authorization checks. [Source: OWASP Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).

OWASP API5 addresses subjects accessing functions outside their authority, including administrative functions located at separate endpoints. URL names do not by themselves define who may use a function. [Source: OWASP Broken Function Level Authorization](https://github.com/OWASP/API-Security/blob/master/editions/2023/en/0xa5-broken-function-level-authorization.md).

### 2.2. Legitimate permissions can be used out of context

Not every scenario begins with account compromise or technical privilege escalation. A person may hold multiple legitimate assignments, yet the application applies permissions from one assignment to objects belonging to another.

Labels such as "horizontal escalation" or "vertical escalation" are useful for categorization. When writing requirements and tests, specify the exact action and bypassed condition rather than relying solely on labels.

## 3. Primary scenario: wrong-unit approval permission and self-approval

### 3.1. Initial legitimate permissions

Employee `E-12`, with human identity `PERSON-12`, works in tenant `T-01` with two assignments:

| Permission | Action | Scope | Illustrative limit |
| --- | --- | --- | --- |
| `G-CREATE-X` | Create and submit requests | Unit X | Up to 20,000,000 VND per request |
| `G-APPROVE-Y` | Approve requests | Unit Y | Up to 5,000,000 VND per request |

Policy requires the approver to be a different person from the creator. Approval permission in Y does not apply to X. The creator must not modify approval status through the draft-editing feature.

### 3.2. Flawed assumption of an abusable implementation

Suppose the approve endpoint checks only:

```text
actor holds any APPROVER role
AND amount does not exceed actor's highest approval limit
AND request is SUBMITTED
```

It ignores the unit of the approval permission and the creator relationship. With a total amount of 3,000,000 VND, these conditions can still pass even though the request belongs to X and was created by `E-12`.

### 3.3. Action sequence in the illustrative environment

1. `E-12` creates purchase request `PR-711` for unit X in the amount of 3,000,000 VND.
2. The employee submits the request, validly moving it from `DRAFT` to `SUBMITTED`.
3. The employee invokes the approve feature for `PR-711` using the same authenticated session.
4. The server sees an approver role from assignment Y, checks the global limit, and permits it.
5. The request receives policy-violating approval evidence, potentially triggering subsequent purchasing or payment steps.

Illustrative request in step 3:

```http
POST /purchase-requests/PR-711/approve
Content-Type: application/json

{
  "expectedContentVersion": 4
}
```

The request needs no SQL injection, forged token, or special field. It can be technically well-formed; the outcome must be blocked due to lacking permission for X and violating no-self-approval.

### 3.4. Describing the scenario for inclusion in requirements

| Attribute | Content |
| --- | --- |
| ID | `PRIV-APPROVAL-001` |
| Actor | Employee with multiple valid assignments within the same tenant |
| Asset | Validity of the approval decision and downstream effects unlocked after approval |
| Preconditions | Allowed to create in X, allowed to approve in Y; has a self-created X request |
| Weakness | Global role/limit checks; ignoring grant scope and creator relationship |
| Prohibited outcome | Approving outside granted unit or self-approving |
| Test oracle | Request remains `SUBMITTED`; no successful approval decision or new execution tasks |

Another legitimate approver, authorized for X with sufficient limit, must still be served. Blocking every account with multiple roles does not substitute for a proper authorization model.

## 4. Invariants and authorization decision expressions

### 4.1. Must have a basis for the exact combination of conditions

Under a policy based on independent grants in the example:

```text
There exists a grant g such that:
  g belongs to the exact actor account
  AND g is currently active
  AND g permits APPROVE
  AND g.tenantId = request.tenantId
  AND g.unitId = request.unitId
  AND request.totalVnd <= g.limitVnd

Simultaneously:
  actor.personId != request.createdByPersonId
  AND request.state = SUBMITTED
  AND expectedContentVersion = request.contentVersion
```

Do not take the action from one grant, the unit from another grant, and the highest limit from a third grant and combine them into a new permission. If the product permits combining permissions under another mechanism, that combination must be explicitly defined in policy.

### 4.2. No self-approval is an independent condition

Even if `E-12` is later granted approval permission for unit X as well, the no-self-approval policy must still block their own requests.

If the goal is two independent human beings, comparing two accounts is insufficient. One person using a regular account to create and an elevated account to approve is still self-approval under that goal. Trusted managed human identity is needed, while retaining the acting account for traceability.

### 4.3. Rejection must not produce successful side effects

When a request is blocked before mutation:

- Do not transition to `APPROVED`.
- Do not record the approver as an accepted decision.
- Do not emit an approval-succeeded event or procurement/payment task.
- May record an audit trail of the rejected attempt via an appropriate mechanism.

An error response does not prove safety if the system already pushed a command to a worker before checking. Authorization decisions must guard the point where side effects are produced, not just the reply to the caller.

## 5. Java example: keeping conditions within the same grant

This code snippet illustrates the decision step without handling transactions, session authentication, or database writes. Records are constructed from verified sources; required identifiers and value domains are assumed validated. Do not bind JSON directly into `Actor` or `ApprovalGrant`.

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

enum Permission { CREATE, APPROVE }
enum RequestState { DRAFT, SUBMITTED, APPROVED, CANCELLED }

record Actor(UUID accountId, UUID personId, UUID tenantId) {}

record ApprovalGrant(
        UUID id, UUID accountId, UUID tenantId, UUID unitId,
        Permission permission, long limitVnd,
        Instant validUntil, boolean enabled, long version) {}

record RequestView(
        UUID id, UUID tenantId, UUID unitId,
        UUID createdByPersonId, long totalVnd,
        long contentVersion, RequestState state) {}

record ApprovalEvidence(
        UUID requestId, UUID actorAccountId, UUID actorPersonId,
        UUID grantId, long grantVersion,
        long contentVersion, long amountVnd, Instant decidedAt) {}

final class ApprovalPolicy {
    static ApprovalEvidence decide(
            Actor actor,
            RequestView request,
            List<ApprovalGrant> grants,
            long expectedContentVersion,
            Instant now) {

        if (!actor.tenantId().equals(request.tenantId())) {
            throw new IllegalStateException("FORBIDDEN");
        }
        if (actor.personId().equals(request.createdByPersonId())) {
            throw new IllegalStateException("SELF_APPROVAL_FORBIDDEN");
        }
        if (request.state() != RequestState.SUBMITTED) {
            throw new IllegalStateException("INVALID_STATE");
        }
        if (request.contentVersion() != expectedContentVersion) {
            throw new IllegalStateException("CONTENT_CHANGED");
        }
        if (request.totalVnd() <= 0) {
            throw new IllegalStateException("INVALID_AMOUNT");
        }

        ApprovalGrant matched = grants.stream()
                .filter(g -> g.enabled()
                        && now.isBefore(g.validUntil())
                        && g.permission() == Permission.APPROVE
                        && g.accountId().equals(actor.accountId())
                        && g.tenantId().equals(request.tenantId())
                        && g.unitId().equals(request.unitId())
                        && request.totalVnd() <= g.limitVnd())
                .findFirst()
                .orElseThrow(() -> new IllegalStateException("FORBIDDEN"));

        return new ApprovalEvidence(
                request.id(), actor.accountId(), actor.personId(),
                matched.id(), matched.version(),
                request.contentVersion(), request.totalVnd(), now);
    }
}
```

Conditions for action, tenant, unit, account, expiration, and limit are all evaluated against **the exact same grant**. There is no step merging all units into a set and taking the account's maximum limit as a global permission.

The self-approval check stands independently, so adding a grant for the right unit still cannot bypass it. `now` must come from a server time source per policy; do not accept arbitrary timestamps from the client command.

`ApprovalEvidence` is an internal result for persistence and traceability, not a certificate that any client can submit to unlock the next step. Crossing service boundaries requires protecting its source and usage scope.

Error messages in the snippet are internal reason codes. The API layer must follow a consistent response policy, avoiding leaking out-of-scope object existence merely through differing check orders.

## 6. Enforce controls at execution points and preserve conditions until write

### 6.1. UI and gateway checks are only part of the picture

The UI may hide the approve button when the actor lacks permission. The gateway may verify authentication and broad scopes. The business service still needs to verify grants and object scope on the approve operation.

OWASP Authorization recommends deny-by-default and checking permissions on every request. In this example, that means re-verifying scope, creator relationship, and current conditions before effects. [Source: OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Every path producing the same decision needs equivalent control: web APIs, mobile apps, internal endpoints, batch jobs, and operational tasks. Never let a "generic update" API write `APPROVED` without running approval conditions.

### 6.2. State and permissions can change between read and write

An orchestration flow can be:

```text
BEGIN TRANSACTION
  1. Load object by tenant and ID; lock or hold required version.
  2. Load permissions and relationships from trusted source per freshness contract.
  3. Evaluate ApprovalPolicy against current content.
  4. Write transition SUBMITTED → APPROVED with version check.
  5. Persist evidence and outbox entry for the successful decision.
COMMIT
```

Content editing, reassignment, cancellation, and approval flows must coordinate under a shared consistency strategy. If a conditional update does not affect the single expected object, do not report approval or emit success tasks.

Transactions do not automatically keep every permission source consistent. If a grant is revoked concurrently, an explicit validity policy is needed. Requiring prevention of every uncommitted decision after revocation calls for coordination mechanisms such as locking or versioning on the permission source; a stale cache cannot satisfy that strong requirement.

### 6.3. Protect approved content from being replaced

After approval, editing amounts, products, beneficiaries, or units can render the evidence invalid in meaning. Policy may prohibit direct editing or require invalidating the decision and re-approving.

Do not overwrite `createdByPersonId` to make the no-self-approval condition appear satisfied. Creator identity is recorded from context at creation and must preserve accurate history; reassigning an owner does not change who created the content.

Similarly, do not raise limits or alter grants via the payload of an approve command. Permission administration is a separate action with its own authority and evidence.

## 7. Variants to include in the abuse model

| Variant | How rules can be bypassed | What to protect |
| --- | --- | --- |
| Swapping object IDs | Using a valid feature on an out-of-scope request | Action and relationship per object |
| Assigning out-of-scope attributes | Note-editing endpoint accepts `state` or `approvedBy` | Allowlisted fields/commands and domain operations |
| Second account | Same human plays both creator and approver | Human identity per control objective |
| Self-granting roles | Admin privilege used to grant oneself approval rights against policy | Who may grant what, to whom, and under what conditions |
| Abusing impersonation mode | System records customer as creator instead of actual employee | Actor chain, impersonated subject, and decision maker |
| Batch skips per-item checks | Some unauthorized lines ride along with valid lines | Scope and separation of duties for every individual object |
| Overly privileged service | Service executes unauthorized caller commands | Service identity and authority source of each intent |
| Arbitrary bypass flags | `force=true` or `skipApproval` trusted directly | Dedicated exception capability with explicit scope and conditions |

### 7.1. Do not conflate caller roles with service technical privileges

A worker may hold write access across many requests because it serves many users. That does not allow every caller to ask the worker to approve on their behalf.

Workers should receive intents already admitted through proper controls, preserve the initiator's identity and applicable decision, and authenticate message sources. A field like `approved=true` or `actorId` inside a message does not prove authority on its own.

When executing an approved decision, the worker must verify that the decision matches the exact object, content, and workflow step. Do not use a decision for request A to unlock commands for request B.

### 7.2. Do not equate system administration with business exemptions

An administrative role may be allowed to grant permissions or support operations, yet the no-self-approval policy can still apply to every human. Where valid exceptions exist, model the exception action, basis, limit, and subsequent review.

A branch saying "if admin then allow everything" nullifies the conditions written beneath it and leaves scope testing unable to cover the most powerful path.

## 8. Permission lifecycle and request retries

### 8.1. Permissions at call time must satisfy current policy

A valid token signature does not prove every grant remains active. Unit transfers, expired temporary permissions, employee suspensions, or lowered limits must take effect within the committed revocation latency.

If data needed to prove authorization is missing, deny or defer per contract; do not turn permission-loading errors into allow-by-default. Permission caches need proper scoping and TTLs, never keyed solely by role name and mixing tenants or units.

### 8.2. Idempotency is not an access permission

Resending the same approve command must not create duplicate decisions or tasks. API keys must bind to subject, action, and content; business locks and state transitions protect even when the caller rotates keys.

Reading back a stored result still requires checking object-view permissions per policy. Knowing an idempotency key or decision ID must not allow someone else to view or reuse that decision for a new action.

### 8.3. Durable decisions differ from personal sessions

A committed decision may be executed by a service after the approver's session expires. Define whether later permission revocation invalidates unexecuted decisions rather than leaving workers to guess.

Workers use service identities and decision-validity policies; do not borrow stale user tokens. Regardless of the policy chosen, revocation must prevent the actor from creating new commands using stale out-of-scope evidence.

## 9. Evidence to explain who was permitted to do what

An approval decision should trace:

```text
actorAccountId, actorPersonId
impersonated subject and actual initiator if any
tenantId, unitId, requestId
action, outcome, reasonCode
grantId, grantVersion or policy version
contentVersion, amountVnd
stateBefore, stateAfter
operationId, correlationId, decidedAt
```

These fields distinguish "has an approver role" from "used which grant to approve this request." Logging only `user=E-12, action=approve` cannot explain why scope was accepted.

Success evidence must stay consistent with committed changes. Rejection trails must record accurate outcomes and survive via an appropriate mechanism when business transactions roll back.

Do not log session tokens, secrets, or unnecessary sensitive data. History modification/deletion permissions must be separately controlled; someone with approval rights must not automatically edit their own evidence.

Investigative signals can include repeated cross-unit attempts, multi-account self-approvals, reassignments right before approval, unusually concentrated creator–approver pairs, or spikes in exception usage. Those signals require context; they do not automatically prove all related activity is malicious.

## 10. Testing scenarios with an authorization matrix and action sequences

### 10.1. Minimum matrix for the primary scenario

| Actor and target object | Expected outcome |
| --- | --- |
| `E-12` authorized only for Y, approves someone else's request in X | Rejected due to wrong scope |
| `E-12` authorized only for Y, approves own request in X | Rejected; no successful evidence/tasks |
| `E-12` also granted X approval permission, approves own request in X | Still rejected due to self-approval |
| Another account of `PERSON-12` approves same person's request | Still blocked per two-independent-humans policy |
| Another user with valid active X grant, matching action and sufficient limit | Permitted if state and version also pass |
| Actor with X creation permission and high-limit Y approval grant | Cannot combine into X approval permission |
| Actor with low-limit X approval grant and high-limit Y grant | Cannot borrow Y's limit to approve X beyond X's limit |
| Actor from another tenant with identical role name and unit code | Cannot affect requests in `T-01` |
| Valid approver submits stale content version | Unreviewed content not accepted |
| Cancelled or unsubmitted request | Cannot jump directly to `APPROVED` |
| Draft-edit API receives extra `approvedBy`, `state`, `createdByPersonId` | Cannot modify out-of-scope fields to bypass rules |
| Batch containing both valid lines and self-approval lines | Follows partial/all-or-nothing contract without skipping per-line checks |
| Expired or disabled grant | New commands cannot use permission per validity contract |
| Permission source fails or misses critical attributes | Not permitted by default |
| Retries, two endpoints, or two workers approve the same request | Does not create two new decisions or duplicate effects |
| Caller sends message self-claiming approval | Broad-privilege service does not execute without valid authority source |

For every pre-mutation rejection, inspect state, approver, history, outbox, and downstream effects. Do not assert only response status codes.

### 10.2. Test single-factor variations within the same context

Start from an allowed case, then vary exactly one factor at a time: tenant, unit, subject, creator relationship, limit, state, or version. Each variant needs a clear expected outcome.

Include multi-grant cases as well to uncover flawed permission merging. Testing only accounts with a single role often misses bugs affecting multi-assignment accounts.

### 10.3. Choose appropriate test layers

Unit tests verify policy functions with explicit actor/grant/object inputs and fixed timestamps. Test immediately before, at, and after permission expiration per chosen boundary conventions.

API tests verify identity is not read from JSON, tenant is checked, system fields cannot be bound, and all call paths enforce policy.

Database integration tests verify locking, versioning, rollbacks, and atomic evidence persistence. When testing concurrent approval or concurrent content modification, use independent transactions and deliberate synchronization points.

Worker/batch and recovery tests verify propagation of authority sources, decision validity, retries, and post-failure states. Scenarios in this lesson are test specifications, not execution results from a specific system.

## 11. Prioritizing and responding when privilege abuse is found

Severity depends on what the wrong permission unlocks: reading extra data, altering a decision, granting further capabilities, or emitting hard-to-reverse side effects. Examine both direct impact and downstream steps trusting that erroneous decision.

When a bypass path is identified, restrict or fix the affected execution path, then audit other paths causing the same action. Patching a UI button or single URL is insufficient if batch endpoints or internal tools still write directly.

Reconcile related decisions by grant, scope, creator–approver pair, and version at that time. Do not assume every decision from a multi-role account is invalid; nor simply flip statuses back while erasing evidence of emitted side effects.

If permissions must be revoked or an actor suspended, handle sessions, caches, and pending jobs per policy. External side effects may require separate remediation workflows; changing a role does not automatically reverse a purchase order or payment.

Direct database or history admin privileges may sit outside the service-layer boundary. Identify and govern those capabilities rather than assuming a policy function defends against users who can arbitrarily mutate records and evidence.

After remediation, retain regression tests tied to the exact bypassed condition: grant scope, no self-approval, or authority source. Blocked request count is not the sole metric; valid approvers must still complete legitimate work properly.

## 12. Template for writing a privilege abuse scenario

```text
Actor and initial legitimate permissions:
  Which account, human identity, role/grant, and scope are actually granted?

Asset/object:
  Which data, decision, money, or permission will be affected?

Prohibited outcome:
  Which action on which object exceeds authority?

Preconditions and action sequence:
  Which feature, grant, impersonation mode, or call path does the actor use?

Flawed assumption:
  Where does the system confuse authentication with authorization, merge wrong-scope grants,
  omit object relationships, or skip business conditions?

Correct decision:
  Which grant basis, tenant, object, limit, state,
  version, and separation of duties must hold simultaneously?

Enforcement points and consistency:
  How are UI, API, batch, service, and worker protected?
  How are conditions preserved until commit and side-effect emission?

Evidence and testing:
  Which grant explains the decision?
  Which data proves both permitted and prohibited cases?
```

A well-described privilege abuse scenario clarifies **granted permissions, applicable context, and conditions prohibited from bypass**. When those factors are enforced together at business operations, a legitimate role can no longer easily be used as grounds for acting on the wrong object or outside proper duties.
