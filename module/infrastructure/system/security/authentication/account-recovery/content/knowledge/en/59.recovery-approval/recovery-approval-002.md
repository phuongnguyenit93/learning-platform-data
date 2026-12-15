# Approval reviewer selection

## 1. Selecting a reviewer is a security decision

In account recovery, reviewers can authorize someone to regain access after losing a password, MFA, passkey, or authentication device. If the system routes the record to the wrong person, even a strong evidence-collection workflow can still end with granting access to an attacker.

**Approval reviewer selection** is the process of determining who is eligible to view and make a decision on a specific recovery proposal. This process must evaluate current permissions, organizational scope, competence, independence, and conflicts of interest. It is not merely finding an online account or an account whose role name contains `approver`.

A valid selection must answer three questions:

1. Does this person have authority to approve the type of recovery being proposed?
2. Is this person independent of the parties and steps that policy requires to be separated?
3. Can this person perform the review securely and within the proper data scope?

The goal of reviewer selection is not to guarantee there is always someone to click approve. The goal is to find an eligible set of people to make an accountable decision; if none can be found, the record must be held or routed along an authorized fallback path.

## 2. Separate reviewer selection from other steps

A workflow may include evidence collection, risk assessment, proposal creation, reviewer selection, decision recording, and change execution. These steps are related, not synonymous.

| Step | Core question | Must not be inferred |
|---|---|---|
| Requester identity verification | Does the requester have sufficient evidence for recovery? | The evidence provider gets to choose the approver |
| Proposal creation | Which change will be applied to the target account? | The proposal creator automatically has approval authority |
| Reviewer selection | Who is eligible to view and decide on this proposal? | Being assigned the record means it is already approved |
| Decision | What does the reviewer approve, reject, or request more of? | One decision applies to all subsequent changes |
| Execution | Is the approved change permitted right now? | An old approval bypasses fresh permission and state checks |

For example, a support agent reviews evidence and proposes letting a user re-enroll MFA. That agent may be authorized to create the proposal while being excluded from the reviewer set to ensure independent verification. Once reviewers are selected, the server grants record access only to the extent needed; selection does not generate any recovery token yet.

Internal approvals also do not replace identity evidence. Two staff members agreeing that a customer sounds trustworthy is still insufficient if policy requires specific evidence that the record lacks.

## 3. Required inputs before selecting reviewers

Reviewer selection must be based on a sufficiently specific proposal. Without knowing what will be changed, the system cannot determine the required authority.

A selection context may include:

```text
caseId
tenantId
targetAccountId
targetAccountSensitivity
requesterIdentityReference
initiatorPersonId
evidenceCollectorPersonIds
proposedAction
proposalDigest
proposalVersion
riskClassification
policyVersion
```

`proposedAction` must express the concrete operation—for example, allowing factor re-enrollment, changing a notification channel, or applying an exception to a proofing flow. These actions may require different reviewer sets even within the same case.

`proposalDigest` references the canonicalized proposal content. It binds selection, assignment, and decision to the exact content. A digest does not prove the content is valid; the system must still validate the data and present readable content to the reviewer.

Risk classification must be determined from authoritative server-side rules and data. Do not allow the requester or initiator to self-tag `lowRisk` to land in a reviewer group with looser controls. If a required field is missing or contradictory, the record must be clarified before assigning review.

## 4. Sourcing candidate reviewers from authoritative systems

The candidate reviewer list must come from an authorization system, corporate directory, or organization-managed reviewer registry. These sources must reflect who is active, which tenant or unit they belong to, which action types they are qualified to approve, and whether their authority has an expiration.

Do not take an email address provided by a customer and treat its owner as a reviewer simply because the customer says "this is my manager." Such information may serve as a lead to verify through an independent channel, not proof of authority.

Likewise, a request parameter such as `reviewerId=...` is merely proposed input. The server must independently verify that the named person is eligible. A UI letting staff pick from a list does not permit the backend to skip checks.

Important candidate attributes can include:

- Staff identifier and human-person identifier for independence checks.
- Account status, employment status, and delegation expiration.
- Tenants, account groups, and action types permitted for approval.
- Required qualifications or training per internal policy.
- Organizational unit or function for separation rules.
- Declared conflicts and roles already played in the case.
- Security status, such as suspended privileges or pending post-incident review.
- On-call schedule, availability, and current workload.

The last attributes help with dispatching but cannot compensate for missing authority in the earlier attributes. The least busy person does not become eligible simply because the queue is long.

## 5. Apply mandatory constraints first, operational preferences second

A controllable design separates **hard constraints** from **soft preferences**.

Hard constraints are rules that must never be violated—such as matching tenant, holding authority for the action, no self-approval, or having enough independent humans. Soft preferences are optimizations within the already-valid set—such as load balancing, time-zone alignment, shared working language, or familiarity with the account type.

| Constraint type | Example | When unsatisfied |
|---|---|---|
| Authority | Authorized to approve MFA replacement for target account tier | Exclude from candidates |
| Scope | Matching tenant or explicit cross-tenant authorization | Exclude from candidates |
| Status | Active account, non-expired authority | Exclude or pause participation |
| Independence | Not the proposal creator when policy requires separation | Exclude from corresponding reviewer role |
| Reviewer-set composition | Representatives from two independent functions | Do not select an incomplete composition |
| Dispatching | Fewer active cases, currently on shift | Used to rank valid sets |

Do not collapse all conditions into a single score. If someone has authority in the wrong tenant but a very high experience score, they remain ineligible. Adding many positive points cannot offset a violated mandatory constraint.

Rules must also distinguish "failed" from "unknown." When a mandatory condition cannot be verified, do not assume it passed. For example, an authorization service outage is not a reason to fall back to stale cached roles and continue sensitive approvals.

## 6. Checking independence by human person and by role

### 6.1. One person can hold multiple accounts

If policy requires two independent approvers, counting two `userId` values is insufficient. The same person may hold a support account and an admin account. The system needs a human-person identifier or an organization-managed correlation mechanism to avoid double-counting.

Do not infer the same person solely from matching display names; nor infer different people solely from different emails. Independence checks must rely on appropriate identity data and include a procedure for handling ambiguous cases.

Shared accounts destroy accountability and are unsuitable for proving two independent decisions. A service account performing automated checks also does not count as a second human approver when policy requires decisions from two humans.

### 6.2. Relationships to examine

Depending on risk level, policy may exclude or restrict:

- The target account owner requesting recovery.
- The proposal creator or the actor who will execute the change.
- The evidence collector, if collection and evaluation must be separated.
- Anyone who participated in a step where policy requires independent review.
- Anyone with a known conflict of interest with the case or target account.
- Anyone under investigation or subject to relevant authority restrictions.

Not every organization needs to separate all of these roles in every case. What matters is that rules are explicit per risk tier, enforced by the server, and cannot be arbitrarily altered by someone trying to push a record through faster.

### 6.3. Functional independence

For privileged accounts, two different individuals may still fail to meet the control objective. Policy may require one person from operations and one from security, or require the second person to come from an independent control line.

This is a requirement on **the entire reviewer set**, not just on each individual. Two individually eligible candidates belonging to the same function can still form an invalid set.

Functional separation increases the likelihood of catching errors or abuse, though it does not prove the absence of collusion. It must be paired with evidence, auditing, and monitoring for anomalous decision patterns.

## 7. Building risk-based policies

An illustrative policy can be represented as follows:

| Context | Illustrative reviewer set | Additional constraints |
|---|---|---|
| Routine administrative recovery within normal scope | One reviewer with appropriate authority | Cannot self-approve own proposal |
| Multiple factors lost requiring an exception | Two independent individuals | At least one has exception authority |
| Account with critical administrative privileges | Two individuals from two designated functions | Neither is the target account owner |
| Case with signs of account takeover | Hold and route to risk handling team | Do not use approval to bypass unresolved alerts |

These are examples showing how to model policy, not default quorum numbers for every system. Specific reviewer counts and conditions must align with recovery policy, operational capacity, and the impact of an incorrect decision.

A policy must also define what happens when too few people are available. Simply stating "two people required" while providing an unrestricted "emergency approve" button renders the requirement meaningless.

Policy versions help explain why a case was assigned under a given set of conditions at a point in time. However, storing an old version does not justify keeping revoked permissions valid. Separate rules are needed to determine which changes invalidate assignments or force re-evaluation of approvals.

## 8. An explainable selection workflow

A sound selection flow typically follows these steps:

```mermaid
flowchart TD
    A[Versioned recovery proposal] --> B[Determine policy and reviewer composition]
    B --> C[Fetch candidates from authoritative sources]
    C --> D[Filter out candidates violating hard constraints]
    D --> E[Find sets satisfying joint constraints]
    E --> F{Valid set exists?}
    F -->|Yes| G[Rank by operational preferences]
    G --> H[Record assignment and minimal notification]
    F -->|No| I[Hold record or route to permitted path]
    H --> J[Re-verify at acceptance and at decision]
```

When fetching candidates, narrow the query scope by tenant and required authority. This reduces irrelevant data and prevents a missed filter from exposing the record to all staff.

When filtering out candidates, the system should log structured reason codes for internal auditing—such as wrong scope, expired permission, or role conflict. The recovery requester does not need to know who was excluded or why.

When selecting a set, verify all joint constraints thoroughly. A greedy algorithm that always picks the least-loaded person first might pick someone who fills a role in a way that makes completing the required composition impossible, even though another valid set exists. For small sets, valid combinations can be enumerated; for larger sets, use an appropriate constraint-solving approach.

If randomization is used to distribute assignments, randomize only among already-valid sets. Randomness does not replace authority, resolve conflicts of interest, or guarantee non-collusion. If the goal is to limit reviewer predictability, the randomization mechanism and disclosed metadata must be designed accordingly.

## 9. Example: enough accounts, not enough independent people

Suppose an MFA replacement case for a privileged account requires two reviewers: one from operations and one from security. Both reviewers must be distinct individuals, must not be the proposal creator, and must hold authority in the current tenant.

| Candidate | Person | Function | Authority & scope | Relation to case | Result |
|---|---|---|---|---|---|
| R1 | P1 | Operations | Valid | Proposal creator | Excluded: self-approval |
| R2 | P2 | Operations | Valid | No known conflict | Eligible |
| R3 | P3 | Security | Authorized in another tenant only | No known conflict | Excluded: scope |
| R4 | P4 | Security | Valid | No known conflict | Eligible |
| R5 | P2 | Security | Valid | Second account of P2 | Individually eligible; cannot pair with R2 |
| R6 | P6 | Security | Authority expired | No known conflict | Excluded: expired authority |

The set `{R2, R4}` satisfies both the functional composition and the two-person requirement. The set `{R2, R5}` has two accounts and two functional labels but only one human person, so it must be rejected.

If R4 is unavailable and only R2 and R5 can take work, the system still has no valid set. Never relax the independence requirement merely due to staffing shortages. The record must wait, seek another candidate from authoritative sources, or route through a separately authorized exception workflow.

## 10. Pseudocode for selection and assignment recording

The following pseudocode illustrates control boundaries; repositories, data types, and transactions are illustrative rather than specific to any library:

```java
SelectionResult assignReviewers(CaseId caseId, AuthenticatedActor actor) {
    return transaction.run(() -> {
        RecoveryProposal proposal = proposals.lockCurrent(caseId);
        permissions.requireCanRequestReview(actor, proposal);
        require(proposal.isReadyForReview());

        ReviewPolicy policy = policies.resolveFor(proposal);
        DirectorySnapshot directory = reviewers.loadAuthoritativeCandidates(
            proposal.tenantId(), policy.requiredCapabilities());
        require(directory.isUsableForSecurityDecision());

        List<Candidate> eligible = directory.candidates().stream()
            .filter(c -> c.isActive())
            .filter(c -> c.hasRequiredScope(proposal, policy))
            .filter(c -> c.hasRequiredCapabilities(policy))
            .filter(c -> !conflicts.hasDisqualifyingConflict(c, proposal, policy))
            .toList();

        // Find sets satisfying all joint constraints, not merely the first N people.
        List<ReviewerSet> feasible = constraints.findValidSets(
            eligible, proposal, policy);

        if (feasible.isEmpty()) {
            selectionEvents.recordNoEligibleSet(proposal, policy);
            return SelectionResult.waitingForEligibleReviewers();
        }

        ReviewerSet chosen = ranking.choose(feasible, workload.currentView());
        AssignmentSet assignments = assignmentFactory.bind(
            chosen,
            proposal.id(),
            proposal.version(),
            proposal.digest(),
            policy.version());

        // Unique constraint prevents creating two active assignment sets
        // for the same proposal and review round on repeated requests.
        assignmentsRepository.insertForCurrentRound(assignments);
        outbox.recordAssignmentsAndNotifications(assignments);
        return SelectionResult.assigned(assignments.publicReference());
    });
}
```

The transaction above illustrates coordinating record state and assignments; it does not imply that every directory source or authorization service lives inside the same database transaction. When sources reside in external services, define data freshness limits, versioning, and concurrent change handling.

A check performed at selection time is not enough to grant authority for the entire lifecycle. The reviewer must be re-verified at acceptance and when recording a decision. If authority is revoked between read and write, conditional updates, permission versions, or equivalent authorization boundaries must prevent an invalid decision from being accepted.

Locking the case also does not automatically prevent two accounts belonging to the same person from submitting two decisions. The decision store must enforce uniqueness by human person, proposal, and review round at the point where decisions are actually recorded.

## 11. Assignment, acceptance, and decision are separate states

An assignment may start in pending-acceptance, then move to accepted, completed, declined, expired, or revoked. A reviewer must not arbitrarily alter the proposal or transfer review authority to someone else by forwarding an email.

When a reviewer opens a case from a notification, the server must verify:

1. The current session belongs to the right person and meets security requirements.
2. The assignment is still valid and matches the tenant, case, and review round.
3. The person still holds authority and has no newly discovered disqualifying conflict.
4. The proposal content still matches the assigned version.
5. Evidence viewing permissions are scoped to what this role needs.

An email link should only navigate into the application. If the system uses a token to access a specific step, that token must have appropriate scope and expiration; possessing the link does not turn someone into an authorized reviewer. Never design an approval button that mutates state via a simple GET request.

If a reviewer discovers a conflict not yet reflected in organizational data, they need a way to decline the assignment or declare the conflict. That state is not "reject recovery because the customer lacked evidence"; the two reasons have different meanings and must be recorded separately.

## 12. Quorum must bind to the exact proposal and constraints

Quorum is the aggregate condition of decisions required before a proposal is considered sufficiently approved. It should not be reduced to `approvalCount >= 2`.

A quorum evaluation may need to verify simultaneously that:

- All counted decisions belong to the current proposal, digest, and review round.
- Counted individuals are distinct human persons under independence rules.
- All required functions or qualifications are represented.
- Decisions remain valid under expiration and change policies.
- No vetoing decision or hold state requiring resolution is present.
- Approvers held authority at the decision point per the system's rules.

Policy must specify the effect when a reviewer loses authority after already deciding. Some cases require invalidating unexecuted decisions; in others, past decisions remain recorded as valid historical events but are insufficient to proceed under new conditions. Never apply one implicit assumption across all scenarios.

A reviewer rejecting a proposal must not automatically trigger a search for another reviewer to collect enough yes votes. If a rejection is to be reconsidered, that must be an explicit flow with reason, authority, and clear history. Replacing a reviewer due to unavailability differs from replacing a reviewer to bypass an unfavorable decision.

## 13. Reassigning reviewers and preventing approval shopping

**Approval shopping** occurs when a party repeatedly changes reviewers until reaching someone likely to approve. It can happen even when every individual reviewer has valid permissions.

A reassignment workflow should:

1. Allow only authorized roles to request or perform reassignment.
2. Record a structured reason, such as shift end, unaccepted assignment, conflict, or revoked authority.
3. Properly close the old assignment to prevent two people from unexpectedly deciding concurrently.
4. Re-run both individual and full-set constraints.
5. Retain assignment history, including declined or revoked assignments.
6. Monitor anomalous reassignment patterns and reassignments occurring right after rejections.

Once a reviewer has recorded a decision, do not delete that decision simply because assignments changed. If the proposal changes substantially, the system can open a new review round, but must link it to the prior round and apply rules for handling rejections or holds.

An initiator may be allowed to specify skill or language requirements. That does not mean they are allowed to hand-pick a lenient individual. If a manual assignment workflow exists, the backend must still validate all constraints and record who made the assignment.

## 14. Handling staffing shortages and emergencies

A lack of eligible reviewers is an operational state to plan for in advance. Responses can include waiting for the next shift, routing to a delegated team, requesting support from an appropriately scoped path, or pausing the requested recovery type.

Never resolve staffing shortages automatically by:

- Letting the proposal creator self-approve.
- Counting a service account as an independent approver.
- Borrowing reviewers from another tenant without authorization.
- Downgrading risk classification to enter an easier policy.
- Treating a response timeout as implicit approval.

If an organization maintains an emergency path, it must be defined separately: who can trigger it, when it may be used, change limits, authority duration, and monitoring. Post-event auditing adds accountability, but does not make a prior privilege-bypassing action safe.

Emergency powers can also be targeted by attackers. Never let someone requesting an exception grant themselves authority, choose their own reviewers, and execute without organizationally approved control boundaries.

## 15. Notifications and data protection during assignment

Selecting reviewers is simultaneously a decision to grant access to sensitive data. Therefore, do not send full identity documents, recovery codes, one-time links, or complete contact details inside assignment emails.

A minimal notification can include a non-secret case reference, task type, priority, and a link to the administrative portal. Only after authentication does the application display data according to the reviewer's permissions. A forwarded notification must not grant any access.

If an assignment is no longer valid, the old link must lead to an appropriate state rather than continuing to display evidence. However, revoking permissions in the application cannot claw back data a viewer has already downloaded or copied; restrict downloads and display only necessary fields from the outset.

Notifying the recovery requester that the case is "under review" does not require disclosing reviewer names or shift schedules. Minimizing disclosed information helps reduce social engineering targeting specific staff while maintaining accountability inside internal systems.

## 16. Auditing and observing selection quality

Selection auditing should answer who was selected, under which policy, for which content, and why changes occurred. There is no need to log all personal data of every candidate into general logs.

An event can record:

```text
eventType: REVIEWER_SET_ASSIGNED
caseReference: <internal-reference>
proposalVersion: <version>
proposalDigest: <digest>
policyVersion: <version>
selectedPersonReferences: <restricted-references>
requiredFunctions: <policy-functions>
selectionMode: <automatic-or-manual>
requestedBy: <actor-reference>
selectionCorrelationId: <reference>
```

Additional events can include no eligible set found, reviewer conflict declared, authority revoked, assignment expired, and reviewer reassignment. Access to audit logs must also be restricted because this history can reveal staff relationships and sensitive cases.

Patterns worth monitoring include an initiator repeatedly paired with the same reviewer, multiple reassignments before an approval vote, markedly divergent approval rates, or decisions occurring too quickly for the volume of evidence to be reviewed. These signals only suggest inspection is warranted; they do not by themselves prove misconduct.

Turnaround-time metrics are useful for operations, but must not become an incentive to skip checks. A slow queue may reflect insufficient reviewer capacity, overly strict independence requirements, or incomplete case data; these three causes require different remedies.

## 17. Composite scenario: changing people without changing constraints

An enterprise user loses both their MFA phone and backup passkey. A support agent creates a proposal allowing factor re-enrollment after required proofing steps complete. Because the target account holds administrative privileges, policy requires two independent reviewers from operations and security.

The system fetches candidates from the authoritative directory, excluding the proposal creator and anyone lacking tenant scope. One operations reviewer and one security reviewer are assigned to the specific proposal version.

Before the security reviewer accepts the task, their privileges are suspended due to a device incident. The assignment still sitting in their email does not keep their authority valid. When accessed, the server rejects acceptance, logs an event, and returns the case to needing reviewer replacement.

The system selects another security reviewer under the same constraints, preserves the old assignment history, and does not increment the approval count. If no one else qualifies, the record waits or routes through a permitted path; the operations reviewer cannot use a second account to fill the gap.

Later, the proposal is modified from a verified contact channel to a new address. This change affects access authority. The system re-opens evaluation per policy instead of preserving prior approvals just because `caseId` stayed the same. Reviewers must examine the new content, and final execution only accepts decisions tied to that exact content.

## 18. Design flaws to recognize

| Flaw | Risk | How to express the control |
|---|---|---|
| Picking anyone with an `approver` role | Wrong tenant or wrong recovery type | Validate scope and qualifications against the proposal |
| Letting customers specify reviewer email | Impersonating an authorized person | Use authoritative organizational sources and independent checks |
| Counting accounts instead of human persons | Satisfying quorum with multiple accounts | Resolve human-person identities and enforce uniqueness |
| Picking the N least-loaded people | Right headcount, wrong functional composition | Find sets satisfying all mandatory constraints first |
| Leaving assignments active after authority revocation | Unauthorized persons can still view or approve | Re-verify at acceptance, viewing, and decision time |
| Rotating reviewers after every rejection | Approval shopping | Retain history and require explicit reconsideration flows |
| Modifying content while keeping existing votes | Approval for action A used for action B | Bind to proposal version and digest |
| Lowering quorum during staffing shortages | Understaffed periods become prime attack windows | Hold the record or use predefined exception paths |
| Sending full evidence inside notifications | Data leakage outside the admin portal | Minimal notifications; access only after auth and authz |

Selecting reviewers properly means choosing an authorized and independent set of people for a well-defined decision, and maintaining those conditions until the decision is recorded and consumed. In account recovery, correctness of selection matters more than ensuring every record always finds a path to approval.
