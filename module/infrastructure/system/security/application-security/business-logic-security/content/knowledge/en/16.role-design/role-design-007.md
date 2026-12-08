# Role conflict detection

## 1. Role conflict is a conflict of responsibilities within a scope

A person holding multiple roles is not automatically a problem. An employee can read reports and prepare records, or operate unit A while inspecting unit B if policy allows it.

Risk arises when a permission combination lets the same subject control steps that must remain independent: creating and self-approving a disbursement, editing data and self-certifying the result, or self-granting permissions and using them to erase audit traces.

**Role conflict detection** is the process of identifying combinations of roles or effective capabilities that violate a separation-of-duties rule within a defined scope and time window.

A good detector does not merely ask “does this person hold two forbidden role names?” It must examine:

- Which direct assignments, groups, delegations, or hierarchies do permissions come from?
- Do those permissions apply to the same business domain?
- Are they effective concurrently?
- Are two accounts truly two independent subjects?
- Does the rule forbid holding permissions concurrently or only using them on the same record?
- Does a single composite role already contain the entire dangerous combination?

In the business logic security module, conflict detection blocks approval bypasses, self-dealing transactions, audit tampering, and abuse of permission-granting steps.

## 2. Distinguishing conflict, redundancy, and allow/deny rules

| Phenomenon | Meaning | Example |
|---|---|---|
| Conflict of duties | A capability combination forbidden by policy or requiring extra control | Same subject holds preparation and approval permissions in the same forbidden scope |
| Redundant permissions | Multiple sources grant one capability, or permission is no longer needed | Receiving read permission directly and via a group |
| Policy rule conflict | Applicable rules produce different outcomes or obligations | Both `ALLOW` and `DENY` exist for the same action and object |
| Missing permission | No valid source exists for an action | Lacking disbursement approval permission |
| Inappropriate assignment | Person has permission yet lacks independence for the specific task | Auditor assigned to inspect a transaction they themselves processed |

Redundant permissions warrant review but are not necessarily a separation-of-duties violation. A temporary `DENY` rule also does not automatically make a dangerous permission combination valid from a governance standpoint.

For example, a static policy may forbid concurrently granting maker and checker capabilities even if a short-term deny currently blocks checker. Once the deny expires, the conflicting combination remains. Do not rely on a temporary condition to ignore an explicitly defined permission-holding ban.

## 3. Identifying the types of conflicts to detect

### 3.1. Static conflicts at grant time

Static rules forbid a subject from holding a capability combination concurrently within the specified scope.

```text
Do not concurrently grant:
  PAYMENT_MAKER
  PAYMENT_CHECKER
to the same subject in intersecting scopes.
```

This is a preventive control at the permission-management layer. It must evaluate new grants, hierarchy edits, and membership changes that could introduce indirect capabilities.

### 3.2. Dynamic conflicts at usage time

Another policy may allow one person to hold both capabilities yet forbid self-approving records they created or materially edited.

```text
has_approval_permission(payment)
AND auditor_or_approver_subject not in conflicting_subjects(payment)
```

In this case, checking assignments alone is insufficient. The action execution path must inspect the specific object's history and exact content version per policy.

### 3.3. Activation-session conflicts

A system can restrict which roles may be activated in the same session. That reduces active capability combinations, but does not turn one person into two independent people when they switch sessions.

If a rule forbids per-record self-approval, the record creator must not log out and log into another session to approve it.

### 3.4. History-based conflicts

Current permissions do not erase past responsibilities. Someone who operated on a transaction and later had their role removed may still lack independence to audit that transaction.

Therefore, distinguish:

- Who currently holds permissions?
- Who previously participated in steps the policy deems conflicting?

Participation history must be authoritative data, not a list sent by the client for convenient self-exclusion.

## 4. Defining rules in terms of actions and responsibilities

Role names are only an organizational layer. Policy must define which capabilities or duties actually conflict.

| Duty group | Illustrative actions |
|---|---|
| Maker | Create, edit material content, submit record |
| Checker | Approve or reject within authority |
| Releaser | Authorize claiming execution of an approved transaction |
| Operator | Intervene, reprocess, or make business adjustments |
| Auditor | Inspect evidence, record findings, conclude reviews |
| Access administrator | Assign roles, edit hierarchy, grant exceptions or delegations |

These groups are examples. Each organization must define duty groups and forbidden combinations based on actual workflows rather than treating the table above as a universal mandate.

Do not classify roles by prefixes like `ADMIN_` or words like “manager” in the name. An innocuously named role can still inherit approval permissions across multiple hierarchy levels.

If duty labels are used, govern the mapping between labels and normalized actions. Never let a new role evade checks merely because its creator forgot to attach a label.

### 4.1. Conflicts inside a single role

```text
PAYMENT_MANAGER
  → PAYMENT_PREPARER
  → PAYMENT_APPROVER
```

A user assigned only one direct role can still receive both maker and checker. A detector that only counts direct roles will miss this case.

### 4.2. Conflicts across different sources

```text
Source 1: direct assignment granting maker.
Source 2: child group → parent group → composite role granting checker.
```

The fact that two capabilities originate from different administrative systems does not make them independent. Compute effective permissions and retain provenance for every source.

## 5. Scope: different IDs do not guarantee separation, same names do not guarantee conflict

A rule may apply within the same tenant, unit, account, payment, or a broader risk domain.

For example:

| First assignment | Second assignment | Assessment under same-scope rule |
|---|---|---|
| Maker in A | Checker in B, two separate units | May not conflict if policy allows |
| Maker across all of A | Checker in subgroup A1 | Scopes intersect |
| Tenant-wide maker | Checker on one payment in tenant | Can intersect |
| Maker in tenant A | Checker in tenant B | Depends on whether rule is per-tenant or cross-tenant |

Do not merely compare `scope_id` for equality. Understand containment relationships, object sets, and resource types.

A scope checker might return:

```text
EMPTY                  : proved no intersection to evaluate
NON_EMPTY(witness)     : domain or object exists demonstrating intersection
UNKNOWN                : cannot determine sufficiently under current model
```

For a mandatory separation condition, `UNKNOWN` should not be interpreted as non-conflicting to proceed with granting permissions.

### 5.1. Conflicts can span different object types

Permission to edit a supplier's payout account and permission to approve payments to that supplier can form a dangerous combination. Because the two permissions target different resource types, naive scope comparison can miss it.

Model the business relationship between supplier and payment, or place the rule on a shared responsibility domain. Some relationships are known only when a concrete object exists, so dynamic guards at the action are also needed.

### 5.2. Potential scope vs existing data

A grant covering all future records of a unit does not become harmless merely because the unit currently has no records. Static detection generally needs to evaluate potential applicability by scope rather than joining only against existing data rows.

## 6. Time: when must two permissions be active together?

For rules forbidding holding capabilities concurrently, find the temporal intersection of the relevant permission sources.

Suppose we use half-open intervals `[not_before, not_after)`:

```text
overlap_start = max(all not_before)
overlap_end   = min(all not_after)

time_overlaps when overlap_start < overlap_end
```

For example:

```text
Maker:   [09:00, 12:00)
Checker: [12:00, 15:00)
```

These two intervals do not overlap under this convention. If checker starts at 11:59, a conflict window exists.

However, two non-overlapping assignments can still violate dynamic or historical rules: someone creating a record in the morning cannot self-approve that same record in the afternoon if policy forbids it.

### 6.1. Check future assignments as well

A new permission taking effect next week can conflict with a permission already scheduled. Checking only `now` allows a forbidden combination to appear later with no further granting action.

The validity of a grant path also depends on memberships, delegations, and prerequisite conditions along the path. A root grant lasting until month-end does not keep permissions alive if a mandatory membership expires earlier.

### 6.2. Do not use client time as the decision source

The server validates timestamps and evaluates validity against the chosen time source. Do not let users backdate `grantedAt`, alter `now`, or declare a fake window to pass checks while executing under another window.

If external sources have future-dated data or indeterminate sync delays, reflect that limitation in the evaluation result instead of assuming data is always complete.

## 7. Rules beyond simple role pairs

### 7.1. Pairwise exclusion

For example:

```text
Cannot simultaneously hold MAKER and CHECKER in the same domain.
```

This can be expressed as a set of incompatible pairs. Yet not every policy reduces to pairs.

### 7.2. Duty-count caps

For example, a policy allows a person to hold at most two of three capabilities:

```text
{MAKER, CHECKER, RELEASER}
```

Every pair may be permitted, yet holding all three is forbidden. A detector holding only a pair list will miss this violation.

The rule must specify the duty set, maximum allowed count, scope, and time conditions. Receiving the same duty via two paths must not count as two distinct duties.

### 7.3. Multiple scopes require a common intersection

If a rule bounds a combination on the same resource, pairwise scope intersection is insufficient.

```text
S1 = {A, B}
S2 = {B, C}
S3 = {A, C}
```

Every pair intersects, yet no resource belongs to all three. Under a rule forbidding all three duties on the same resource, this example does not create a three-way violation.

Conversely, a policy forbidding holding three duties at the unit-wide level may yield a different outcome. Check the exact domain defined by the rule rather than substituting a non-equivalent pairwise deduction.

### 7.4. Approver independence is a distinct constraint

One person holding two roles does not create two approvers. If a record needs finance and risk review along with two independent subjects, assign people to roles so both roles and distinct-subject counts are satisfied.

For example, person A qualifies for both roles while person B qualifies only for finance. You can assign A to risk and B to finance. Greedily picking A for finance and concluding risk is missing can falsely reject a valid assignment.

Role conflict detection and quorum checking are related but are not the same problem. One checks forbidden capability combinations; the other checks whether the set of actual participants satisfies independence requirements.

## 8. Identity normalization and accountability history

A structure must preserve:

```text
direct account
canonical subject
initiator if a service acts on behalf
executing service principal
delegation evidence and scope
```

Accounts belonging to the same person must be handled via trusted identity-linking sources when policy requires independent individuals. Never accept `canonicalSubjectId` from the request body as evidence.

For delegations, policy must define which responsibilities of the grantor and grantee trigger conflicts. Never assume routing through an intermediary human or bot erases the initiator's accountability.

If a new identity link reveals that two previously distinct actors are actually the same subject, the system must evaluate impact and record remediation outcomes. Never rewrite history to pretend past actions were performed by someone else.

Shared accounts undermine individual independence verification. For actions requiring human accountability, a sufficiently distinct identity mechanism is required before claiming separation is enforced.

## 9. Conflict detection pipeline

```mermaid
flowchart LR
    INPUT[Assignments, groups, hierarchy, delegations] --> SNAP[Versioned permission snapshot]
    SNAP --> EXPAND[Effective capabilities with scope and time]
    EXPAND --> ID[Normalize subjects and permission provenance]
    ID --> RULES[Evaluate separation rules]
    RULES --> RESULT[CLEAR, CONFLICT, or INDETERMINATE]
    RESULT --> ENFORCE[Block grant or record remediation per policy]
```

A typical workflow:

1. Identify applicable rules and revisions for the domain under check.
2. Capture a complete snapshot of required permission sources.
3. Expand groups and hierarchy, preserving provenance, scope, validity, and conditions.
4. Normalize subjects so one person is not split into multiple independent accounts.
5. Construct the hypothetical state after the proposed change.
6. Evaluate pairwise, duty-set, and supported conditional rules.
7. Return findings with source evidence and conflict domain.
8. Commit the change only if the outcome satisfies policy and the snapshot remains authoritative.

`CLEAR` means no violation was found for the evaluated rule set and snapshot. It does not prove all future actions are valid; dynamic guards and transaction invariants must still exist.

### 9.1. Effective capability model

An expanded element may look like:

```text
EffectiveDuty = {
    canonical_subject_id,
    duty,
    action_set,
    resource_scope,
    validity_interval,
    source_paths,
    policy_revision
}
```

Do not merge elements by taking the widest scope and highest limit across different sources. Preserve each source's conditions so checks neither fabricate nor hide a combination that never existed.

### 9.2. Three-state outcome

| Outcome | Meaning | Behavior for mandatory rules |
|---|---|---|
| `CLEAR` | Fully evaluated with no rule violation found | May proceed to remaining checks |
| `CONFLICT` | Concrete violation evidence exists | Block or require permitted exception workflow |
| `INDETERMINATE` | Missing source, graph error, or required condition unknown | Not treated as safe to grant permissions |

A group-source error or out-of-bounds graph is not a conflict-free outcome.

## 10. When should detection run?

### 10.1. Before effective permissions change

Trigger points include:

- Assigning a role directly or widening assignment scope.
- Adding group membership or changing group nesting.
- Adding permissions to a base role or changing hierarchy edges.
- Granting or extending a delegation.
- Changing validity windows or identity links.
- Changing composition policies that could widen actual permissions.
- Changing resource relationships so permission scopes begin overlapping.

A role assignment requires evaluating the recipient subject. Editing a base role may require evaluating all affected subjects, including indirect holders.

### 10.2. At action execution time

Rules based on author, editor, prior approver, supplier relationships, or processing history must be checked at the action against authoritative object data.

Do not merely hide the approve button when the user is the maker. APIs and consumers executing the same action must also enforce corresponding guards.

### 10.3. Periodic scans and after external-source changes

Scans help uncover legacy configurations, drift, bad imports, or changes from external systems. They are a supplementary layer, not a substitute for pre-commit blocking when policy requires immediate prevention.

If groups from external IAM sync periodically, define detection and revocation lag. Never claim conflicts can never occur if uncontrolled external grant paths exist asynchronously.

## 11. Java example: blocking conflicting role grants

### 11.1. Assumptions of the example

The example manages conflict rules within a single tenant, sharing one database for permission catalog, local membership, assignments, audit, and outbox.

To keep correctness easy to explain, every change to local permission data that rules depend on locks a tenant authorization-state head record. This serializes administrative actions and carries throughput cost; larger systems may use other schemes provided they uphold the same invariants.

Cross-tenant rules or external IAM data require separate coordination mechanisms. A single-tenant lock does not protect data outside that boundary.

### 11.2. Illustrative service

Repositories, policies, resolvers, and data types must be implemented for the system. Constructor injection is omitted; this is not a standalone runnable application.

```java
@Service
public class ConflictCheckedRoleAssignmentService {
    private final AuthorizationStateRepository states;
    private final SubjectDirectory subjects;
    private final RoleAssignmentRepository assignments;
    private final AuthorizationSnapshotLoader snapshotLoader;
    private final EffectiveDutyResolver dutyResolver;
    private final RoleConflictDetector conflictDetector;
    private final RoleGrantAdministration administration;
    private final DatabaseTimeSource databaseTime;
    private final IdempotencyRepository idempotency;
    private final SecurityAuditRepository audits;
    private final OutboxRepository outbox;
    private final CommandFingerprint fingerprints;

    @Transactional(rollbackFor = Exception.class)
    public RoleGrantReceipt grantRole(
            VerifiedActor actor,
            GrantRoleCommand command) {

        actor.requireAuthenticated();
        command.validateSyntaxAndLimits();

        AuthorizationStateHead head = states.lockForUpdate(
                actor.tenantId());

        administration.requireGrantManagement(actor, head);

        CanonicalSubject target = subjects.requireInTenant(
                actor.tenantId(), command.targetAccountId());

        CommandScope keyScope = new CommandScope(
                actor.tenantId(), target.id(),
                actor.canonicalSubjectId(),
                "GRANT_ROLE", command.idempotencyKey());
        String fingerprint = fingerprints.forRoleGrant(command);

        var previous = idempotency.find(keyScope);
        if (previous.isPresent()) {
            if (!previous.get().fingerprint().equals(fingerprint)) {
                throw new IdempotencyConflictException();
            }
            return previous.get().receipt();
        }

        if (head.revision() != command.expectedAuthorizationRevision()) {
            throw new StaleAuthorizationStateException();
        }

        AuthorizationSnapshot before = snapshotLoader.loadComplete(
                actor.tenantId(), head.revision());
        before.requireValidAndComplete();

        Instant checkedAt = databaseTime.currentInstant();

        RoleAssignment proposed = administration.buildValidatedAssignment(
                actor, target, command, before, checkedAt);
        // Server decides grantor; scope and duration must lie within
        // delegated administrative authority, never trusting raw body.

        AuthorizationSnapshot after = before.withAssignment(proposed);

        EffectiveDutySnapshot duties = dutyResolver.resolveForSubject(
                target.id(), after);
        // Includes relevant future windows, not just permissions at now.

        ConflictReport report = conflictDetector.evaluate(
                target.id(), duties, after.conflictRules());

        if (report.outcome() == ConflictOutcome.INDETERMINATE) {
            throw new ConflictEvaluationUnavailableException();
        }
        if (report.outcome() == ConflictOutcome.CONFLICT) {
            throw new RoleConflictException(report.safeSummary());
        }

        assignments.insert(proposed);

        long newRevision = Math.addExact(head.revision(), 1);
        int changed = states.advanceRevision(
                actor.tenantId(), head.revision(), newRevision);
        if (changed != 1) {
            throw new ConcurrentAuthorizationChangeException();
        }

        audits.appendRoleGranted(
                actor, proposed, report, head.revision(), newRevision);
        outbox.appendAuthorizationChanged(
                UUID.randomUUID(), actor.tenantId(),
                target.id(), newRevision);

        RoleGrantReceipt receipt = new RoleGrantReceipt(
                proposed.id(), target.id(), newRevision);
        idempotency.insert(keyScope, fingerprint, receipt);
        return receipt;
    }
}
```

The `final` dependencies must be initialized via constructor. With standard Spring proxy transactions, calls must pass through a managed bean for the annotation to take effect, and repositories must participate in the same transaction manager as the example.

`buildValidatedAssignment()` must verify the target role belongs to the permitted catalog, scope is explicitly typed, duration is valid, self-grant permissions if applicable, and limits the administrator may grant. A conflict-free assignment can still be unauthorized if the actor lacks authority to grant it.

`resolveForSubject()` must expand all relevant sources, not just the proposed role. If data is incomplete or configuration is invalid, never return an empty snapshot and pretend there is no conflict.

The example stores idempotency only for committed successful changes. The API contract must specify how failed attempts are handled; never return a success receipt for a rolled-back grant.

### 11.3. Why is a lock or equivalent mechanism needed?

Without concurrency protection, this can occur:

```text
Initially person U has neither maker nor checker.
T1 reads U's permissions, sees granting maker does not conflict.
T2 reads U's permissions, sees granting checker does not conflict.
T1 and T2 both commit.
U holds both forbidden capabilities.
```

Locking the shared authorization state in the example forces the trailing transaction to evaluate against the post-commit state of the leading transaction. Unique constraints per assignment do not prevent two different assignments from forming a forbidden combination.

If replacing the shared lock with a per-subject lock or another mechanism, group changes and base-role edits affecting multiple subjects must also be protected. Never lock only the recipient in the role-assignment API while letting hierarchy-edit paths run outside the protocol.

## 12. Dynamic guards on records must still exist

Example check before approving a payment:

```java
// Illustrative check inside the approval action transaction.
Payment payment = payments.lockForUpdate(tenantId, paymentId)
    .orElseThrow(PaymentNotFoundException::new);

authorization.requirePermission(actor, "PAYMENT_APPROVE", payment);

Set<SubjectId> conflictingSubjects = history.accountableMakersFor(
        payment.id(), payment.contentVersion(), approvalPolicy);

if (conflictingSubjects.contains(actor.canonicalSubjectId())) {
    throw new SelfApprovalNotAllowedException();
}

payment.requirePendingApproval(expectedVersion, approvalRound);
approvals.recordDecisionForCanonicalSubject(actor, payment);
```

Helpers and repositories here illustrate only the contract. Reading relevant history, verifying, and recording the decision must all obey the system's transaction protocol.

`accountableMakersFor()` must apply an explicit policy: whether to include the original initiator, editors of the content under review, or other subjects. Never delete history or swap creator to a worker to bypass the guard.

When resubmitting an approval round, preserve responsibility bound to content and history per policy. Do not reset `createdBy` to a system account and let the previous maker self-approve.

Approval decisions must also be deduplicated per canonical subject within the same round, not merely by account ID. Switching accounts must not create an extra independent vote.

## 13. Conflict reports must carry evidence and access limits

A useful report might contain:

```text
ConflictFinding = {
    rule_id,
    rule_revision,
    canonical_subject_id,
    conflicting_duties,
    source_assignments_or_paths,
    overlap_scope,
    overlap_time,
    proposed_change_reference,
    evaluation_revision
}
```

Explanation example:

```text
Rule SOD-PAYMENT-01 violated.
Subject U receives maker via group G and checker from proposed assignment.
Scope intersection: unit A1, contained in unit A.
Time intersection: from 09:00 on day D until before 18:00 on day D.
Authorization state used for evaluation: revision 73.
```

Reports help administrators fix the exact source rather than guessing and removing an arbitrary role. They also require read authorization because they can expose memberships, sensitive permissions, or organizational structure.

Do not return the entire permission graph to someone authorized to manage only a small slice. The API can return safe reason codes while reserving full details for authorized investigators.

### 13.1. Do not confuse preview results with enforced results

A preview feature may show that a proposed change currently has no conflict. By commit time, underlying data may have changed.

Change receipts or approvals must bind to the evaluated revision and content. If the revision is no longer valid, re-check; a screenshot saying “no conflict” is not a permit to skip write-time checks.

## 14. Remediation and controlled exceptions

Common remediations include:

- Remove the exact source creating the conflicting capability while checking alternative paths.
- Narrow scope so no forbidden intersection remains.
- Adjust validity windows if policy allows and no historical violation remains.
- Assign sensitive steps to a genuinely independent subject.
- Split a composite role into more manageable responsibilities.
- Revise the rule through policy governance if it does not reflect real business operations.

Never resolve conflicts by renaming roles, creating a second account, or erasing participation history.

### 14.1. Exceptions are not a flag to bypass all checks

If the organization grants an exception, it must be narrowly bounded: which rule, which subject, which scope, what time window, who approved, and what compensating controls are required.

The person requesting or creating an exception should not satisfy an independent approval requirement themselves. Permission to grant exceptions is itself a capability requiring conflict checks.

An exception for a separation rule does not bypass tenant boundaries, record state, financial limits, or idempotency. Those invariants must still be protected.

### 14.2. Be careful when revoking to remediate

Removing a role can disrupt work, yet it should not automatically cancel or re-execute commands with ambiguous outcomes. Distinguish revoking permissions for new requests from workflows handling already-accepted work.

If one path is revoked while permissions remain via another group, clearly report that the conflict still exists. Never mark it resolved merely because one assignment row was deleted.

## 15. Performance, caching, and completeness

### 15.1. Narrowing analysis scope by dependencies

An assignment change may impact only one subject. Editing a base role or large group can impact many people. Tracking dependency relationships helps identify the set needing re-evaluation without scanning the entire system every time.

However, optimizations must never miss indirect permission paths. If the full impacted set cannot be proven, broaden the analysis or return an indeterminate outcome per policy.

### 15.2. Caches need revisions and deadlines

Caches of effective permissions or conflict reports can become stale when:

- Assignments, hierarchy, memberships, or delegations change.
- Conflict rules change revision.
- A future permission window starts or a source expires.
- Scope changes due to organizational structure or resource relationships.
- Identities are merged or re-linked.

A simple TTL does not guarantee results remain accurate. Permission-change commit paths must verify revisions and dependencies per the system's consistency contract.

### 15.3. Time analysis is more than setting a timer

If two overlapping forbidden future assignments already exist, static detection should catch them right at proposal time. Do not wait for a timer on the effective date to discover permissions were granted by an earlier configuration.

Timers or periodic scans remain useful for updating states, raising alerts, and checking external sources. They do not replace evaluating time intervals at grant time.

## 16. Testing attack scenarios and detection failures

### 16.1. Permission-source and identity tests

| Scenario | Outcome to prove |
|---|---|
| Two direct roles forbidden in same scope | Detects exact rule and source |
| Single composite role containing both duties | Not missed due to having only one assignment |
| One direct permission, one via multi-level group | Detects indirect combination |
| Same duty arriving via multiple paths | Not counted as multiple independent duties |
| Two accounts sharing canonical subject | Not treated as two independent people |
| Worker acts on behalf of creator | History still attributes accountability per policy |
| Renaming role or using harmless prefix | Does not change evaluation of real capabilities |
| Incomplete membership or graph source | `INDETERMINATE`, never defaults to no conflict |

### 16.2. Scope and time tests

| Scenario | Outcome to prove |
|---|---|
| Maker A, checker B, truly disjoint scopes | Reports no conflict if rule permits |
| Maker A, checker A1 inside A | Intersection detected |
| Roles on different resource types with forbidden business link | Related rule or guard is not skipped |
| Two permissions with future overlapping windows | Detected before effective date arrives |
| One window ends right when the other starts | Not treated as concurrent under half-open convention |
| Non-concurrent windows where same person creates then approves | Historical guard still blocks if policy requires |
| Scopes intersect pairwise while three-way intersection is empty | Does not falsely trigger three-duty same-resource rule |
| Unresolvable scope | Not treated as empty set to allow grant |

For time, use a controllable clock or abstraction for pure logic. In integration tests, match the actual precision of storage types and drivers rather than assuming every nanosecond timestamp survives intact.

### 16.3. Multi-duty and quorum rule tests

1. Every pair in a three-duty set is permitted, yet all three are forbidden.
2. Receiving the same duty twice does not falsely trip the distinct-duty cap.
3. One person holding two roles does not satisfy a two-approver requirement.
4. When multiple ways exist to assign people to approval slots, a valid assignment is found regardless of arbitrary ordering.
5. A record creator cannot become an independent approver by dropping the maker role before approval.
6. Exceptions apply strictly to the approved rule, subject, scope, and duration.

### 16.4. Concurrency tests

Use independent transactions with barriers or latches to control read, wait, and commit points. Never use `sleep` as proof that a race was tested.

```text
A. Two concurrent requests grant maker and checker to the same subject.
   Outcome: cannot commit a combination forbidden under static policy.

B. One request assigns role X, another edits hierarchy so X inherits checker.
   Outcome: both paths follow synchronization protocol and evaluate
   on sufficiently fresh state so no forbidden combination is missed.

C. Membership changes while a grant preview remains open.
   Outcome: commit re-checks or rejects due to stale revision.

D. A transaction changes organizational scope causing two assignments to overlap.
   Outcome: scope change is also checked against relevant invariants.
```

If the system detects one class of changes only after periodic sync, tests must reflect that exact limit. Never describe a post-hoc alert as a pre-commit preventive guarantee.

### 16.5. Failure and retry tests

- Mandatory audit or outbox fails: assignment and revision do not commit alone.
- Response lost after commit: retry with same key returns old receipt without creating a new grant.
- Same key with changed role, scope, or duration: conflict per idempotency contract.
- Scan aborted midway: does not report the entire tenant conflict-free.
- Removing one source while another remains: report still reflects effective capability.
- Policy changes revision during draft analysis: stale result cannot authorize new commit.
- Role revoked after an operation: dynamic guard still reads subject history accurately.

Verify assignment data, effective permissions, revisions, audit logs, and business effects—not just HTTP status codes. Mocking repositories does not prove real database locks and commit boundaries.

## 17. Design mistakes to avoid

| Practice | Why it is wrong | Alternative |
|---|---|---|
| Comparing only direct role names | Misses hierarchy, groups, and composite roles | Traceable effective-capability evaluation |
| Banning everyone from holding multiple roles | Produces false positives and blocks valid assignments | Rules by duty, scope, and time |
| Assuming different scope IDs are disjoint | Misses parent–child or wildcard relations | Semantic scope-intersection model |
| Checking permissions only at current time | Misses scheduled future conflicts | Evaluate relevant validity windows |
| Modeling every rule as pairs | Cannot express multi-duty caps | Set-based rules with thresholds and common domain |
| Same person switching accounts suffices for independence | Can self-create and self-approve | Canonical subjects and accountability history |
| Deleting role erases past conflict | Loses constraint against self-reviewing prior work | History-based dynamic guards |
| Treating missing data as no role | Source errors turn into granted permissions | Indeterminate outcome blocks unauthorized commits |
| Preview showed no conflict so write skips re-check | Permissions may change between steps | Revisions and appropriate concurrency protocol |
| Unique per assignment suffices | Two different grants still form forbidden combinations | Protect combination invariant inside transaction |
| Exception as `skipAllChecks` | Bypasses unrelated conditions outside exception | Scoped and controlled exceptions |
| Periodic scans only while promising no conflicts can be granted | Violations exist between scan runs | Distinguish prevention, detection, and revocation lag |

## 18. Design exercise

Design a conflict detector for a payment-order system with maker, checker, releaser, and auditor. Permissions may come from direct assignments or nested groups; roles have a hierarchy; some assignments take effect only in the future.

Describe:

1. Which combinations are statically forbidden, and which are forbidden only when acting on the same record?
2. Is the rule scope tenant, unit, payment, or another business-relationship domain?
3. How are permission sources expanded and identities normalized?
4. How is a rule allowing at most two of three duties checked without relying solely on pairs?
5. When assigning roles or editing hierarchy concurrently, what prevents both changes together from creating a forbidden combination?
6. Which revision do previews and change approvals bind to, and what happens when underlying data changes?
7. After removing the maker role, what still prevents that person from self-approving a record they created?
8. What evidence must reports preserve so administrators fix the exact source without exposing the entire permission graph?

A satisfactory design must identify the subject, capability, permission source, intersecting scope, and overlapping time causing a violation, while ensuring block or allow decisions evaluate against authoritative state at the point of permission change or business execution.
