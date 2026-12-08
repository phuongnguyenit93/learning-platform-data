# Approval reviewer selection: selecting reviewers by business policy

## 1. Lesson objectives

In the **Approval Workflows** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), **approval reviewer selection** is the process of determining who is assigned to review and decide on a specific request.

Selecting a reviewer is not just finding an account with the APPROVER role. The system must verify that the person has permission for that exact object, sufficient approval limit, belongs to the right organizational scope, has no prohibited conflict of interest, and meets independence requirements relative to others in the workflow.

If selection is wrong, the state machine may still cleanly transition through SUBMITTED → UNDER_REVIEW → APPROVED, yet the approval holds no business validity.

After this lesson, you will be able to:

- Distinguish candidates, eligible reviewers, assignees, and actual decision makers.
- Design selection rules grounded in authoritative server-side data.
- Protect separation of duties, multi-role approvals, and independent reviewer counts.
- Handle absence, delegation, and reviewer replacement without weakening controls.
- Bind assignments to revision, approval round, and policy version.
- Test reviewer-selection abuse cases, including under concurrent requests.

## 2. What vulnerabilities does poor reviewer selection create?

Consider a payout request created by An. Policy requires both a budget manager and a finance member to approve when the amount exceeds a threshold.

Each of the following mistakes can allow a request to be "successfully approved" in violation of policy:

| Implementation flaw | How it is abused |
|---|---|
| Client sends approverId and server saves it directly | Requester designates someone lacking authority or an account they control |
| Checking only the APPROVER role | Reviewer lacks authority over the request's unit, budget, or tenant |
| Selecting manager via client-supplied departmentId | Requester alters attribute to route into an easier approval branch |
| Counting number of approving accounts | One person uses multiple accounts or roles to meet the count |
| Self-approving when no reviewer exists | User manufactures a missing-reviewer state to bypass controls |
| Allowing unlimited reviewer changes | Requester retries until landing on a compliant reviewer |
| Keeping old assignment after amount increases | Reviewer assigned under a lower limit decides on out-of-authority content |
| Delegating to the request creator | Delegation cycle defeats the no-self-approval rule |
| Two people concurrently replacing an assignment | Both old and new reviewers end up able to vote on the same slot |

System administrator privileges also do not automatically confer business approval authority. Someone who configures accounts may not be authorized to approve expenditures.

## 3. Distinguishing key concepts

| Concept | Meaning |
|---|---|
| Candidate | Someone who may be considered, e.g., a member of the budget management group |
| Eligible reviewer | A candidate meeting all conditions of the request and approval slot at evaluation time |
| Assignee | Person assigned to a specific approval slot |
| Reviewer | Subject performing review; the API must specify whether they can decide or only comment |
| Decision maker | Identity recorded as approving/rejecting and counted toward completion criteria |
| Approval slot | A position that must be satisfied, e.g., BUSINESS_OWNER or FINANCE |
| Quorum | Number and composition of valid decisions required to complete |
| Approval round | A review cycle bound to specific content and conditions |
| Principal/person identity | Canonical identity used to determine independence under the organizational model |

Someone may be eligible without being assigned. Conversely, someone assigned yesterday may no longer be eligible when clicking approve today.

Assignment is part of the routing evidence. It does not replace permission checks at decision time.

### 3.1. Defining the unit of independence before counting

If the business requirement is "two independent people", never assume:

~~~text
two distinct userIds = two independent people
~~~

Use authoritative identity relationships, such as personId in an HR system, to identify accounts belonging to the same person. Do not infer identity from display names or arbitrary email string matching.

In some organizations, independence also requires different departments, different reporting lines, or non-involvement in the transaction. Those conditions must be specified separately; two distinct personIds only satisfy "different individuals".

A service account must not be counted as a human approver merely because it carries a similar role. If automated evaluation exists, model it as a separate control type with semantics recognized by policy.

## 4. Illustrative policy

This lesson uses internal payout requests in VND with the following hypothetical policy. Thresholds are for illustration only:

| Request value | Required approval slots | Conditions |
|---|---|---|
| Greater than 0 and up to 20 million | BUSINESS_OWNER | One budget owner in the right unit with sufficient limit |
| Over 20 million up to 100 million | BUSINESS_OWNER and FINANCE | Two different people, right scope and sufficient limits |
| Over 100 million | BUSINESS_OWNER, FINANCE, and RISK | Three different people, each meeting respective authority |

Rules applying across all tiers:

- The creator and beneficiary are prohibited from participating in the decision under the example policy.
- Each reviewer belongs to the right tenant, is active, and has permission on the object.
- Assignments bind to a request revision and an approval round.
- One person cannot count toward two slots in the same round.
- The requester cannot modify amount, unit, or beneficiary in content under review while keeping old approvals valid.
- Lacking eligible reviewers transitions to controlled pending routing or exception handling; never silently reduce slot counts.

"Sufficient limit" here means sufficient for the entire request value per policy, not dividing the value across reviewers. If the business uses another co-approval limit model, specify that mechanism explicitly.

For multi-currency requests, specify exchange rates, conversion timestamp, and authoritative data source. Never compare raw numbers across two different currencies directly.

### 4.1. Which data is authoritative?

| Attribute | Authoritative source |
|---|---|
| Creator | Authenticated identity and request record |
| Tenant | Verified context, enforced in queries |
| Amount, currency, beneficiary | Server-validated and persisted request revision |
| Budget-bearing unit | Authoritative budget/object relationship, not a self-declared client code |
| Managers and org hierarchy | Trusted organizational directory source |
| Roles, scopes, limits | Managed entitlement and policy store |
| Delegation relationships | Valid delegation record with scope and time bounds |
| Conflicts of interest | Verified relationship data declared under policy |

User-supplied data can be a proposal requiring validation. It does not itself become an authoritative basis for choosing who will approve.

For example, if selecting a costCenter is allowed, the server must verify the request is actually permitted to use that cost center; otherwise, a user could pick a unit with an easier approval route.

### 4.2. Eligibility conditions

This can be expressed as:

~~~text
eligible(person, requestRevision, slot, context) =
    activeIdentity(person)
    ∧ tenantAllowed(person, requestRevision)
    ∧ qualifiedForSlot(person, slot)
    ∧ objectScopeAllows(person, requestRevision)
    ∧ approvalLimitAllows(person, requestRevision.amount)
    ∧ noForbiddenConflict(person, requestRevision)
    ∧ validDelegationIfUsed(person, slot, context)
    ∧ policyConditionsSatisfied(context)
~~~

Next, the selector must satisfy **cross-reviewer** conditions:

~~~text
every required slot is assigned
every assignment is valid
each person occupies at most the policy-permitted number of slots
independence constraints across people/units/reporting lines all hold
~~~

Checking individual eligibility does not prove the overall review plan is valid.

## 5. Selection is a constraint-satisfaction problem

Suppose two required slots have eligible sets:

~~~text
BUSINESS_OWNER: {Lan, Minh}
FINANCE:        {Lan}
~~~

If an algorithm always picks the first person for each slot:

~~~text
BUSINESS_OWNER = Lan
FINANCE = nobody left
~~~

It may falsely conclude there are not enough reviewers, even though a valid assignment exists:

~~~text
BUSINESS_OWNER = Minh
FINANCE = Lan
~~~

For "distinct people", this can be modeled as matching slots to persons where each person has capacity one. When additional conditions like different departments or interpersonal conflicts apply, use a constraint solver or bounded search appropriate to the scale.

What must never be done is letting Lan fill both slots simply to avoid an algorithm failure.

### 5.1. Priority rules run only after mandatory conditions

Among multiple valid plans, the system can prioritize by workload, region, shift, or deterministic order. Random selection may only happen within the set meeting the same control level.

An "available" reviewer must not replace a higher-authority reviewer if they lack the limit or scope. Priority order is an operational preference within the valid set, not a reason to relax eligibility conditions.

Also restrict repeated plan recalculation triggered by the requester. If each resubmission picks a different set of people without changing content, randomness can become a path to search for a favorable reviewer.

### 5.2. Having no valid plan is a business outcome

Distinguish these cases:

- No candidates exist for a slot.
- Candidates exist, but none are eligible.
- Each slot has eligible candidates, but no combination satisfies independence requirements.
- Entitlement/org sources are untrusted or currently unreachable.
- A valid plan exists, but all reviewers are currently unavailable.

Typically, the system places the request in a pending-routing or assistance-required state. Insufficient data to pick a reviewer is never permission to skip the reviewer.

## 6. Server-side selection and assignment persistence flow

A routing flow may look like:

~~~text
Authenticate routing caller
    → load target object within tenant
    → lock/verify revision and version
    → determine applicable policy
    → fetch authoritative org and entitlement data
    → compute eligible set per slot
    → solve constraints for the complete plan
    → persist round, assignments, audit, and outbox
    → commit
~~~

### 6.1. Protecting data used for routing

Amount, beneficiary, budget unit, or transaction type can alter the approval route. When starting a round, bind the routing decision to a specific revision of these fields.

If content changes from 15 million to 150 million:

- Do not keep the BUSINESS_OWNER-only route.
- Do not apply decisions signed on the old revision to the new revision.
- Create a new revision and round or execute the policy-defined re-approval workflow.
- Retain old assignments and decisions for traceability.

If certain fields do not affect approval, such as a purely descriptive note, policy may allow editing without invalidating the round. Define that field set explicitly; never let the client flag a change as "minor".

A content hash helps verify matching revisions, but does not itself validate business correctness or approval authority level.

### 6.2. Persisting policy version and organizational data

A round record should explain why these reviewers were chosen:

~~~text
roundId, requestId, requestRevision
policyId, policyVersion
organizationSnapshotVersion, entitlementSnapshotVersion
requiredSlots, independenceRules
selectedAssignments
routingReason, createdAt, routingActor
~~~

Snapshots support consistency and auditing. They do not keep stale permissions valid forever.

Distinguish between:

- **At routing:** the plan is valid per data and policy applicable at selection time.
- **At decision:** the actor still meets necessary conditions for the decision to count.
- **At business execution:** the decision set still satisfies policy on content, validity, and disbursement/execution conditions.

When policy changes, the system must define clear rules for open rounds: apply the new version, require re-routing, or permit continuing the locked plan within a defined scope. Users must not supply an old policyVersion to pick a more lenient mode.

If entitlement/org data lives in an external service, local database transactions cannot lock that service. Specify data freshness, version verification, and behavior when authority cannot be confirmed. Where immediate revocation is required, implement verification/coordination mechanisms meeting that guarantee; storing a stale snapshot alone is insufficient.

### 6.3. Java illustration of the routing layer

This is a sketch using hypothetical interfaces, not a standalone program. Content snapshots and entitlement sources in the example are server-provided; protocols for reading authoritative data must match real consistency requirements.

~~~java
RoutingResult routeReview(Actor actor, RouteCommand cmd) {
    return transactions.required(() -> {
        var request = requests.lockForUpdate(
                actor.tenantId(), cmd.requestId());
        access.requireCanStartRouting(actor, request);

        requireVersion(request, cmd.expectedVersion());
        requireState(request, SUBMITTED);
        requireNoActiveRound(request.id(), request.revision());

        var snapshot = request.approvalSnapshot();
        var policy = policies.requireApplicablePolicy(snapshot);
        var facts = authorities.requireRoutingFacts(snapshot, policy);

        var requirements = policy.requiredSlots(snapshot);
        var candidates = directory.findCandidates(
                request.tenantId(), requirements, facts);

        var eligibleBySlot = eligibility.evaluate(
                candidates, snapshot, requirements, policy, facts);

        var plan = selector.requireFeasiblePlan(
                eligibleBySlot, requirements,
                policy.independenceRules());

        // Validate the entire plan before saving, not just individuals.
        planValidator.requireValid(
                plan, snapshot, requirements, policy, facts);

        var round = ApprovalRound.create(
                roundIds.next(), request.id(), request.revision(),
                policy.version(), facts.versions(), plan);

        rounds.insert(round);
        assignments.insertAll(round.assignments());
        request.markUnderReview(round.id());
        requests.save(request);

        audit.insertRoutingDecision(actor, request, round);
        outbox.insertAssignmentNotifications(round);
        return RoutingResult.from(round);
    });
}
~~~

Key points:

- No free-form reviewerId parameter is written directly into an assignment.
- selector must not drop requirements when no solution is found.
- If requireFeasiblePlan fails, no half-baked approval round exists; the request remains unapproved.
- requireState and requireNoActiveRound prevent re-invoking routing to swap an active reviewer set.
- All flows mutating the same request must use a consistent locking/versioning protocol.
- Unique constraints should prevent multiple active rounds violating policy and multiple active assignments for the same slot; if each person may occupy only one slot, add a corresponding constraint on personId.
- Notifications are emitted post-commit via outbox; receiving an email is not a permission grant.

If the routing API supports idempotency, receipts must bind the key to command content and return the already created round. If returning a conflict for repeated routing requests, the client queries the existing round; never re-run selection to create a new round just because a response was lost.

When no reviewer can be selected, a separate transaction by design can record a pending-routing status and reason code. Reason codes must never be interpreted as automatic approval authority.

## 7. Selecting from user suggestions

Some products let requesters pick reviewers because they know domain expertise or relevant units. That can be safe if suggestions do not become self-granted authority.

Three common patterns:

| Pattern | Security rule |
|---|---|
| Server auto-selects | Client does not decide assignments; may view plan within allowed scope |
| Client picks from server-provided list | Server re-validates chosen person on save; stale list does not guarantee current validity |
| Client suggests someone outside list | Suggestion goes through controlled verification; does not immediately become an authoritative assignment |

Regardless of pattern, the server must verify tenant, object scope, limits, conflicts, and group-wide validity.

Do not just check whether reviewerId appeared in an earlier response. Between display and submission, permissions, organization, request, or other assignments may have changed.

When picking from a valid set is allowed, weigh the risk of requesters intentionally choosing acquaintances to push transactions through. Policy may reserve certain slots for independent server assignment even if users suggest other slots.

## 8. Absence, fallback, and delegation

### 8.1. Unavailability differs from insufficient authority

An eligible reviewer may be on leave. The system can wait, remind, escalate, or substitute per policy. Long wait times do not automatically grant authority to someone else.

Fallbacks must be pre-defined, for example:

~~~text
Designated budget manager
    → upper-tier manager with corresponding authority
    → approved backup pool
    → exception-handling state
~~~

Every step still enforces tenant, scope, limit, separation of duties, and independence rules. A higher title on an org chart does not automatically prove business approval authority.

Never use "pick any admin", "reduce to one person", or "auto-approve on timeout" as default branches to resolve missing reviewers.

### 8.2. Delegation must be scoped authority

A delegation record may require:

~~~text
delegationId
delegatorPersonId, delegatePersonId
tenantId, allowedScopes, allowedSlots
amountLimit, currencyOrConversionPolicy
validFrom, validUntil
allowSubdelegation
createdBy, approvalEvidence, revokedAt
~~~

A valid delegation is not just "A picks B". The system must verify A holds authority within that scope, the creator of the delegation was authorized, and B is permitted to act under the chosen delegation model.

Some systems require B to already hold equivalent authority; others grant B limited delegated capacity. Both must ensure effective authority never exceeds policy bounds or the delegating source.

Typical required checks:

- Delegation is active and unrevoked.
- Slot, object, and limit fall within permitted scope.
- Delegate is not a prohibited creator/beneficiary.
- No delegation loops or chains exceeding allowed depth.
- Does not allow one person to count as multiple independent people.
- Persists both the actual acting person and the authority source used.

### 8.3. Re-checking the entire group after substituting a delegate

Example:

~~~text
BUSINESS_OWNER = Minh
FINANCE = Lan

Minh delegates BUSINESS_OWNER to Lan.
~~~

If policy requires two distinct individuals, the following outcome is invalid:

~~~text
BUSINESS_OWNER = Lan, acting for Minh
FINANCE = Lan
~~~

Another person must be found for one slot, or the request stays pending.

Two different reviewers delegating to the same person likewise do not yield two independent decisions. Conversely, one authority source split across multiple people may still fail independent-source rules if policy requires separate sources.

Therefore the model must retain the **actual decision maker**, **authority source**, and **satisfied slot**, rather than only storing a substituted approverId.

## 9. Replacing a reviewer without creating bypass paths

### 9.1. Reassignment is a business command

Replacing a reviewer requires:

- An actor authorized to change assignments within that scope.
- A policy-valid, audited reason.
- Request/round/assignment versions to detect stale data.
- Re-checking eligibility of the replacement and group-wide constraints.
- Atomically deactivating the old assignment and creating the new assignment.
- Post-commit notifications to relevant parties.

An old link or open tab belonging to a replaced reviewer must not continue to produce valid decisions. The decision endpoint must verify an active assignment, not merely whether the person was ever assigned.

### 9.2. Never erase history to alter an outcome

If a reviewer has already rejected, replacing them must not by default erase that decision and keep searching for someone to approve.

An appeal or reconsideration workflow, if supported, must define:

- Who may reopen and for what reason.
- Whether a new revision or higher approval tier is required.
- Which prior decisions remain valid.
- Quorum and independence rules for the reconsideration round.
- Limits and detection against repeated attempts to find a favorable outcome.

Preserve old decisions as evidence not subject to arbitrary edits or deletion. If validity changes, record a separate event or validity status to explain why; never rewrite history as if the decision never existed.

### 9.3. Preventing approve-vs-reassign races

Suppose an old reviewer clicks approve at the exact moment an operator reassigns. Both commands must contend via the same consistency mechanism on the round/assignment:

~~~text
If approve wins:
    decision is recorded under the active assignment
    reassignment must re-evaluate against new state and policy

If reassign wins:
    old assignment becomes inactive
    approve against stale assignment/version is rejected
~~~

If all flows do not share the same locking/versioning protocol, both may believe they are operating on the current assignment.

## 10. From assignment to valid decision

### 10.1. What must the approve endpoint re-verify?

Upon receiving an approve command, the server determines the actor from authenticated identity and checks at minimum:

~~~text
request belongs to correct tenant and actor scope
assignment belongs to correct request and active round
assignment is active and bound to correct revision
actor is permitted to fulfill this assignment
delegation, if any, remains valid for this action
actor remains eligible under applicable policy
version/state permits recording a decision
decision has not already been applied
~~~

Never trust a reviewerId field in the body to determine who just approved. Nor accept an old decisionId as proof that the actor currently holds rights on another request.

If an employee transferred departments or had permissions revoked before deciding, the old assignment is insufficient grounds to permit approving.

For a decision already valid when recorded, whether losing authority later invalidates the prior decision is a policy question. Handle it via explicit validity rules, preserving history and re-evaluating execution conditions when needed; never silently delete approvals.

### 10.2. Quorum must check composition, not just count

The following expression is usually insufficient:

~~~sql
SELECT COUNT(*)
FROM approval_decision
WHERE request_id = :request_id
  AND decision = 'APPROVE';
~~~

It may count:

- Decisions from stale revisions or rounds.
- Multiple records by the same person.
- Decisions via deactivated assignments.
- Two accounts belonging to the same person.
- Enough count while missing FINANCE or RISK.
- Decisions made under a delegation no longer valid.
- Approve votes despite the request already having a vetoing reject per policy.

A more appropriate evaluation model is:

~~~text
Valid decisions for exact round and revision
    → map to actual actor and authority source
    → verify all required slots are satisfied
    → verify independence and per-person limits
    → apply specified reject/veto/majority rules
    → confirm round completion condition
~~~

Whether policy uses majority, unanimity, or veto must be explicitly specified. Never infer a generic rule solely from the label "approval workflow".

### 10.3. Post-approval execution must remain bound to content

Before disbursing funds, granting access, or performing an approved operation:

- The revision currently being executed must be the exact revision accepted by valid decisions.
- Policy rules on round validity and decision expiration must still hold.
- No blocking conditions exist, such as request cancellation or incomplete mandatory controls.
- Triggering execution occurs at most once per state/version and business identifier.
- Execution intent, state, and related audit records are persisted consistently.

A properly selected reviewer group will not protect a disbursement if the payout endpoint can skip round verification. All execution paths, including batch jobs and operational tools, must enforce the same business conditions.

## 11. Testing reviewer selection with abuse cases

The scenarios below guide writing tests against a real system. When testing transactions and constraints, read back committed state; checking only returned Java lists is insufficient.

### 11.1. Test matrix

| Scenario | Outcome to verify |
|---|---|
| Client sends out-of-set approverId | No valid assignment created |
| Reviewer has right role but belongs to another tenant | Excluded; gains no access to request |
| Reviewer in right tenant but wrong unit/budget | Excluded by object scope |
| Creator also holds APPROVER role | Barred from self-approval in example policy |
| Beneficiary is in candidate pool | Excluded by conflict-of-interest rule |
| One person owns two userIds | Not counted as two independent individuals |
| One person holds both BUSINESS_OWNER and FINANCE | Eligible per slot individually, but barred from both if policy forbids |
| Each slot has candidates but no independent combination exists | Does not lower quorum; requires pending routing |
| Greedy selector misses valid combination | Selector still finds a constraint-satisfying plan or reports clear bound |
| No reviewers or entitlement source unreachable | Does not auto-approve or create unverified plan |
| Amount increase changes limit/route | Old assignments and decisions are not applied unchanged to new revision |
| Editing unit to alter route | Server verifies authority and business links, rejects self-declared attributes |
| Delegation to forbidden creator or beneficiary | No valid assignment/decision produced |
| Two reviewers delegate to the same person | Does not satisfy two-independent-reviewers requirement |
| Delegation expires or revoked before approve | Decision through that delegation is rejected |
| Reviewer loses permission after selection | Cannot approve solely via stale assignment |
| Old reviewer uses link after reassignment | Cannot record a valid decision |
| Two routing or reassignment commands run concurrently | No two conflicting active rounds/assignments exist |
| Re-sending routing command after lost response | Returns/queries existing round or reports conflict; never picks an arbitrary new set |
| Calling reassign API after rejection | Does not erase outcome to keep looking for an approval |
| Failure writing required assignment/audit/outbox | Does not leave an active round missing mandatory components |
| Calling execution directly before quorum met | Produces no business effect |

### 11.2. Testing the algorithm with small candidate sets

A minimal useful dataset:

~~~text
Slot B: {person-1, person-2}
Slot F: {person-1}
Rule: max one slot per person

Valid result:
  B = person-2
  F = person-1
~~~

And an unsolvable dataset:

~~~text
Slot B: {person-1}
Slot F: {person-1}
Rule: max one slot per person

Result:
  No valid plan.
  Must not assign person-1 to both slots.
~~~

Add a case with two accounts sharing the same personId to verify the algorithm operates on business person identity, not just userId.

These cases test meaningful behavior: finding a valid plan when one exists and refusing to emit violating plans when people are lacking. Do not couple tests to internal ordering of a specific algorithm if policy allows multiple solutions.

### 11.3. Testing decision-vs-reassignment races

Use two independent transactions or connections:

1. Create active assignment A for Lan at a specific version.
2. Have transaction one process Lan's approval.
3. Have transaction two replace A with assignment B for Hoa.
4. Coordinate so both commands genuinely contend at check/write time.
5. Read back request, round, assignment, and decision after both finish.

The outcome must match a serialized order:

- Approve is accepted while A is active, and reassignment handles the updated state per policy; or
- A is replaced first, and approve on stale A/version is rejected.

Never allow two decisions to both count for one slot merely because both transactions read the initial state.

### 11.4. Testing changing data sources

Pause flow between candidate selection and decision acceptance, then mutate one source:

- Reviewer is deactivated.
- Limit is reduced.
- Reporting line changes.
- Delegation is revoked.
- Request revision or applicable policy changes.

Verify the designed validity mechanism actually blocks decisions no longer meeting requirements. If the system has an entitlement sync window, test against that exact guarantee and do not claim instant revocation that the architecture does not uphold.

## 12. Audit and detecting reviewer shopping

### 12.1. Recording selection rationale, not just outcomes

Audit logs should help answer:

- Which policy and revision produced the slots?
- Was the reviewer chosen via direct authority or which delegation?
- Which independence rules were applied?
- Who opened the round, replaced a reviewer, or authorized reconsideration?
- When was a replacement verified eligible and against which data source?
- Why could no plan be selected, or why was fallback used?

Full HR profiles or entire candidate pools need not be stored on every record. Store the data, versions, and evidence required to explain the decision per retention policy.

Locked accounts or departing employees must not erase traceability of who made past decisions.

### 12.2. Behavioral patterns worth monitoring

- A requester repeatedly recreates requests immediately upon seeing the assigned reviewer.
- Frequent tweaks to cost center, amount, or transaction type right below routing thresholds.
- Reassignments unusually concentrated on one individual.
- Multiple delegations pointing to the same reviewer across related transactions.
- High reassignment rate immediately after rejections.
- Frequent fallback or exception-path triggers.
- An operational account reopening multiple review rounds without proper justification.

These indicators guide investigation; they do not prove fraud on their own.

Splitting a transaction to evade approval thresholds also requires rules detecting related transactions or cumulative business commitments. Selecting the right reviewer per individual request does not by itself solve deliberate request splitting.

### 12.3. Limiting disclosed information

Reviewer lists may contain sensitive organizational information. APIs must restrict visibility per viewer permission and operational purpose, preventing enumeration of the full directory or individual limits.

Requesters may see "no suitable approval route yet"; only authorized operators see details of which slot or condition failed.

Emails or notifications merely link to an object requiring authentication. Possessing a link never grants approval permission.

## 13. Practical scenario

Mai creates an 80 million VND spend request. Policy requires BUSINESS_OWNER and FINANCE to be two different individuals.

Authoritative data indicates:

~~~text
BUSINESS_OWNER candidates:
  Mai   → person-M, also creator
  Lan   → person-L, sufficient scope and limit
  Hùng  → person-H, sufficient scope and limit

FINANCE candidates:
  Lan         → person-L
  Lan-admin   → person-L
  Hoa         → person-O, sufficient scope and limit
~~~

Conclusions to draw:

1. Mai is excluded by the no-self-approval rule.
2. Lan and Lan-admin count as one person during independence checks.
3. BUSINESS_OWNER = Hùng, FINANCE = Lan is a valid plan.
4. BUSINESS_OWNER = Lan, FINANCE = Hoa can also be valid.
5. BUSINESS_OWNER = Lan, FINANCE = Lan-admin is invalid.

Suppose Hùng and Lan are selected, and Hùng then delegates to Lan. The system must not simply substitute Hùng's name with Lan and keep the plan. It must re-evaluate independence; Hoa can be selected for FINANCE if policy permits and Hoa remains eligible.

If Mai increases the request to 150 million, the old plan no longer suffices: RISK must be added, limits re-checked, and decisions bound to the new revision. Never take two votes from the 80 million request to execute the 150 million request.

If no eligible person exists, the outcome is insufficient eligibility to approve, never "two people already exist so let it through".

## 14. Self-check questions

1. Why is the APPROVER role insufficient to select a reviewer for an object?
2. When do two different accounts still count as a single approver?
3. Why does checking each reviewer individually fail to prove the whole plan is valid?
4. How does a policy snapshot aid auditing, and why does it not replace permission checks at decision time?
5. In what ways can delegation defeat independence requirements?
6. What should the system do if every slot has candidates, yet no assignment of distinct people is possible?
7. After a reviewer rejects, why does reassignment require a separate workflow?
8. Which checks must appear at the execution endpoint so the entire approval workflow cannot be bypassed?

When designing, explicitly specify all four elements: **who holds authority**, **over what content**, **through which authority source**, and **how it counts toward completion conditions**. Reviewer selection only carries security value when all of those elements hold true until the decision is used.
