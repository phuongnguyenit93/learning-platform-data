# Reviewing Requirements: Inspecting Security Requirements in the Development Lifecycle

## 1. What Does Requirement Review Aim to Decide?

A security requirement can sound reasonable yet still be insufficient to implement or verify:

> The system must enforce strict authorization, log comprehensively, and revoke permissions quickly.

This sentence fails to state who can do what, which objects permissions govern, which fields logs require, how fast "quickly" is, and what happens when a component fails. Two teams could implement two completely different behaviors and both claim compliance.

Requirement review is a structured inspection to evaluate whether requirements reflect true protection needs, are phrased clearly enough, align with other requirements, and can be implemented and verified.

For security requirements, reviewers must answer simultaneously:

- Which risk or obligation does the requirement address?
- Is mandatory behavior clear across valid, prohibited, and failure cases?
- Are assumptions about identity, data, architecture, and trust boundaries reasonable?
- Do criteria and methods suffice to conclude pass or fail?
- Do unresolved parts have owners and suitable decisions?

The output is a decision on a specific requirement version, alongside findings and required actions. Never conclude "reviewed" merely because a meeting occurred.

After this lesson, learners can prepare a review package, spot vague or conflicting requirements, write actionable findings, and lock a version grounded enough to design, implement, and verify.

## 2. Where Does Requirement Review Sit in the Lifecycle?

An illustrative workflow:

**Need source → draft specification → review → revise and resolve findings → lock version → implement and verify → re-review on change.**

Reviews can occur multiple times:

- When translating security objectives or threat scenarios into requirements.
- When architecture clarifies and new assumptions emerge.
- Before admitting critical requirements into a release scope.
- When permissions, data flows, integration partners, or operations change.
- When incidents or tests reveal old requirements are missing pieces or wrong.

Distinguish related activities:

| Activity | Primary Question |
| --- | --- |
| Requirement review | Is this requirement accurate to need, clear enough, consistent, and verifiable? |
| Design review | Can the design meet the requirement under defined conditions? |
| Code and config review | Does implementation follow the design and requirements? |
| Behavioral verification | Does the actual system meet criteria on tested version and environment? |
| Risk decision | Who holds authority to permit residual risk, under what conditions? |

An approved requirement does not mean the system already fulfills it. Likewise, code correctly running a vague requirement does not prove protection needs were fully met.

## 3. Preparing a Review Input Package

A lengthy document set is unnecessary for every change. However, reviewers need enough context to understand what is being decided.

A useful input package includes:

| Input | Minimum Content |
| --- | --- |
| Requirement identifier | Stable ID, version, author, and owner |
| Purpose | Assets, protection goals, and impacts to avoid |
| Sources | Related risks, threat scenarios, obligations, or business needs |
| Scope | Components, roles, data, tenants, access paths, and environments |
| Mandatory content | Conditions, behavior, outcomes, and thresholds if any |
| Architectural context | Data flows, trust boundaries, identities, and key dependencies |
| Assumptions and exceptions | What is treated as true; cases permitted to differ from normal behavior |
| Acceptance criteria | Observable conditions to conclude pass or fail |
| Verification method | Suitable tests, config checks, reviews, drills, or observations |
| Changes from prior version | What changed and expected impact |
| Open questions | Unmade decisions, owners, and deadlines |

If a requirement relies on a term like "valid administrator," reviewers must know where that term is defined and in which version. Do not base multiple requirements on an unagreed concept.

At the requirements stage, implementation evidence may not exist yet. A feasible verification plan suffices; do not force authors to fabricate nonexistent test reports to prove a requirement was written well.

## 4. Quality Dimensions to Review

### 4.1. Necessary and Sourced

Every requirement needs a reason to exist. Saying "for security" fails to identify impact when unmet.

Example:

- Risk: a user in workspace B can alter member permissions in workspace A.
- Objective: protect authorization boundaries across workspaces.
- Requirement: verify identity, workspace permission, and member target server-side.

Sources may be mandatory obligations or specific risks. Do not wait for a compliance checklist line before creating risk-driven requirements. Conversely, internal risk assessments do not automatically permit dropping a confirmed mandatory obligation.

### 4.2. Unambiguous and Consistent Terminology

Words like "secure," "comprehensive," "reasonable," "promptly," "immediately," and "as needed" generally need concrete specification.

Instead of merely requiring "revoke permissions immediately," clarify:

- Which permissions are revoked?
- What starts the clock?
- What latency threshold is permitted?
- Does it cover APIs, UI, background jobs, or which access paths?
- Are operations started before revocation handled?
- How is it measured and how is measurement error handled?

Not every requirement needs numbers. "Return no document content to unauthorized users" has a clear binary criterion. Do not bolt an arbitrary percentage onto a requirement merely to make it look measurable.

### 4.3. One Clear Verifiable Statement

One paragraph can cram too many behaviors:

> Users must log in securely, view only permitted data, all access is logged, and data recovers within an appropriate time.

When only one part fails, it is unclear how to mark the whole paragraph or who owns remediation.

Split into requirements with clear verification conclusions and owners while keeping links between them. "Splitting requirements" does not mean turning every data field into its own requirement; the right unit is one independently assessable behavioral obligation.

### 4.4. Sufficient Conditions and Boundary Cases

An authorization requirement typically needs consideration of:

- Unauthenticated users.
- Users with the right role in the wrong tenant or wrong object.
- Permissions just revoked.
- Two concurrent operations.
- Resources whose state changed.
- Permission-checking component unavailable.
- Access paths outside the main UI.
- Service identities acting on behalf of users.

Not every case must sit in a single sentence. Decision tables, state models, or accompanying acceptance criteria work well, provided scope and relationships stay clear.

### 4.5. Consistent with Other Requirements

Requirements that sound fine individually can still conflict:

| Requirement Pair | Issue to Clarify |
| --- | --- |
| Log full requests for investigation vs. never log secrets | Which fields are allowed, must be omitted, or masked? |
| Block privileged ops if audit fails vs. always allow ops when audit store fails | Which failure behavior is chosen for specific operations? |
| Revoke permissions in 60 sec vs. trust cached permission copies unrefreshed for minutes | Which design or requirement must change? |
| Restore data from backup vs. never restore revoked permissions | What is the authoritative permission reconciliation source post-restore? |
| Retain records long-term vs. delete data per lifecycle | What are data classification, scope, and retention conditions? |

Reviewers must record conflicts and resolution decisions. Never leave implementation teams to invent different interpretations per component.

### 4.6. Architecturally and Operationally Feasible

A requirement can have the right goal yet be infeasible under current dependencies.

For instance, the system wants 60-second permission revocation across all access paths, while one access path uses long-lived standalone tokens without re-checking.

In that case, evaluate changing design, grant mechanisms, feature scope, or other permitted approaches. Never silently weaken requirements to fit existing implementation.

Review does not need to decide every technical detail. Still, there must be basis that mandatory behavior can be built and operated, or unresolved issues must be logged clearly.

### 4.7. Verifiable and Traceable

A verifiable requirement needs observable outcomes and a way to match against criteria.

For "unauthorized users cannot modify roles," checking HTTP status codes alone is insufficient. Confirm permission states did not change and no unauthorized side effects occurred.

For logging requirements, "logs exist" is insufficient without knowing sources, mandatory fields, appearance latency, and access rights.

Each criterion should link to requirements, methods, and expected evidence. When requirements change, the team must know which tests, configs, designs, and documents might be affected.

## 5. Who Should Participate and to What Extent?

Requirement review is collaborative. Never hand all decisions to the author or assume security alone understands every need.

| Responsibility | Contribution in Review |
| --- | --- |
| Author and requirement owner | Explains intent, proposes edits, maintains versions |
| Business representative | Confirms allowed/prohibited behavior and failure impacts |
| Architecture and development | Spots dependencies, enforcement points, limits, and implementation conflicts |
| Security | Analyzes trust boundaries, abuse scenarios, and residual risks |
| Testing | Evaluates observability, criteria, and boundary cases |
| Operations | Evaluates real configs, logging, dependency failures, and recovery |
| Data or obligation owner | Confirms classification, lifecycle, processing rights, and applicable rules |
| Authorized decision-maker | Locks choices, exceptions, or risks within delegated bounds |

For small changes, one person can cover multiple responsibilities. For high-impact changes, ensure appropriate independence and participation.

Review depth should scale with impact, scope, and change type. Typo fixes not altering meaning can move lightly. Changes to admin permissions, data export paths, or recovery require deeper scrutiny.

## 6. Review Process from Draft to Decision

### Step 1: Lock Review Session Scope

Record requirement ID and version, changed parts, decision target, and required participants. Confirm the input package suffices to assess.

If missing definitions directly affect behavior, log a missing-input finding. Do not assume everyone shares the same understanding.

### Step 2: Independent Review Before Discussion

Participants read and log findings against quality dimensions. This catches issues before discussion anchors on one existing approach.

Findings should specify location, problem, scenario showing the issue, and impact. Suggested fixes help, yet do not replace explaining why a fix is needed.

### Step 3: Categorize and Consolidate Findings

Merge duplicate findings and distinguish:

- Phrasing issues not altering behavior.
- Omissions or ambiguities that can lead to divergent implementations.
- Contradictions across requirements.
- Missing rationale on risk, obligations, or feasibility.
- Missing verification criteria.
- Decisions requiring an authorized person.

Severity depends on the impact of misinterpreting or missing the requirement, not merely how many lines need editing.

### Step 4: Resolve Issues and Decision Questions

Use concrete scenarios to discuss: who calls, calls what, data state, what must happen, and what must not happen.

If multiple valid options exist, record the chosen option with rationale and consequences. If unable to lock yet, assign an owner and deadline; do not turn open questions into silent assumptions.

### Step 5: Revise Requirements and Link Criteria

Authors update text, decision tables, scope, and related criteria. If edits alter meaning, check impacts on other requirements and consumers.

Reviewers must inspect revised portions in full context. Clarifying one sentence can still create a conflict with another.

### Step 6: Close Findings on Clear Grounds

A finding closes when proper resolution evidence exists, such as updated text, a scope decision, or an approach accepted by an authorized person.

"Discussed" or "will handle in code" is not grounds to close an issue deciding mandatory behavior.

### Step 7: Lock Version and Communicate

Record decision, decision-maker, version, date, and limits. Notify design, implementation, testing, and operations of content affecting them per project workflow.

Locking a version creates a milestone for change management. It does not make requirements immutable; subsequent changes require history and impact assessment.

## 7. Running Example: Reviewing Workspace Permission Administration Requirements

### 7.1. Context and Draft

A document management app has multiple workspaces. In this example:

- `owner` manages workspace members.
- `editor` edits documents but cannot manage members.
- `viewer` reads documents but cannot edit or manage members.
- An active workspace must retain at least one active owner.
- The admin UI calls server-side APIs; hiding UI buttons is not an authorization mechanism.
- Document editing paths may use temporary permission copies; member administration paths must check current permissions at the change-decision point.

Draft:

> Administrators can change user permissions safely. Revoked permissions must expire quickly, all changes must be logged comprehensively, and recovery must work when errors occur.

This paragraph packs multiple obligations with different criteria. Reviewers should not simply swap "quickly" for a number and call the job done.

### 7.2. Findings During the Review Session

| Finding ID | Problem | Demonstrating Scenario | Required Action |
| --- | --- | --- | --- |
| RV-01 | "Administrators" lacks scope | Owner of workspace A submits member ID from workspace B | Specify permissions over workspace and member |
| RV-02 | Missing rule to keep an owner | Two owners simultaneously demote themselves | Specify post-transition condition and concurrency test |
| RV-03 | "Quickly" revoked is unverifiable | Editor uses old session to continue editing documents | Lock scope, start mark, threshold, and in-flight behavior |
| RV-04 | "Comprehensive logs" lacks data and durability | Permission changed yet process crashed before writing audit | Specify relation between committed change and audit event |
| RV-05 | Audit policy might leak secrets | Middleware logs tokens and full requests | Specify allowed fields, banned fields, and verification |
| RV-06 | Recovery overlooks revoked permissions | Old backup holds owner role that was demoted | Pick reconciliation source and conditions to reopen sensitive ops |

Each finding highlights missing behavior or decisions. None is resolved by saying "dev team will handle properly."

### 7.3. SEC-WS-01: Role Change Permissions Checked Server-Side

**Illustrative requirement:**

> For an active workspace, the member role-change API must accept requests only from authenticated users holding an active `owner` role in that exact workspace at the state-transition decision point. The target member must belong to the same workspace. Users failing conditions must be denied without changing permissions.

In the example, the entry point is:

```text
PATCH /workspaces/{workspaceId}/members/{memberId}/role
```

List additional entry points if the product has imports, bulk APIs, background jobs, or other admin channels performing the same behavior. Do not infer that testing this endpoint covers undocumented entry points.

**Acceptance criteria:**

- Owner in the right workspace changes roles when other business rules hold.
- Editors and viewers are denied when calling the API directly.
- Workspace A's owner cannot change permissions of workspace B's members.
- Tampering with `workspaceId` or `memberId` fails object checks.
- Someone who just lost owner rights cannot use old rights on the member administration path.
- When denied, permission data and business effects undergo no unauthorized changes.

Here, "active permission" must rely on the system's authoritative permission source. An old session claim alone does not prove the user remains an owner at decision time.

### 7.4. SEC-WS-02: Never Lose the Last Owner

**Illustrative requirement:**

> After every committed member role change on an active workspace, the workspace must retain at least one active owner. This condition must hold when multiple changes execute concurrently.

**Acceptance criteria:**

1. Workspace with one owner: demoting that owner must be denied.
2. Workspace with two owners: one owner can be demoted if caller permissions are valid.
3. Two concurrent requests demoting both owners must never leave zero owners.
4. After errors or retries, data and audit reflect exact changes actually committed.

This requirement sets the invariant to preserve without mandating a specific locking mechanism or database type upfront.

Reviewers must also distinguish active workspaces from a workspace-closure workflow. This example does not specify closure; never use undefined exceptions to bypass the rule on active workspaces.

### 7.5. SEC-WS-03: Latency Limit for Revoking Document Edit Permissions

Suppose the team agreed on a 60-second threshold for document-editing paths using temporary permission copies. This is an illustrative product value, not a universal threshold for every system.

**Illustrative requirement:**

> When a member's role shifts from editor to viewer, all new document-edit requests reaching the permission check point from t0 + 60 seconds onward must be denied per the viewer role. t0 is when the role change commits at the authoritative permission source.

This requirement scopes to listed document-edit paths for the product. It does not permit continuing to use old owner rights on the member administration API of SEC-WS-01.

In the example, the team also locked: edit requests that passed the permission check before the deadline may complete per granted decision. If the business needs to cancel in-flight operations too, add a requirement for re-check points and cancellation behavior.

**Acceptance criteria:**

- Test document edits using a session existing prior to demotion.
- Run across each edit path in scope, including service nodes holding permission copies if any.
- Reconcile t0 and decision time with error-controlled measurement.
- From the agreed deadline, new requests are denied and leave document content unaltered.
- Viewer's read permissions continue working properly; do not confuse revoking edit rights with revoking all rights.
- Test also when the permission refresh source fails per specified failure behavior.

If measurement must align clocks across systems, know skew and how error is handled. A borderline result with uncontrolled measurement error is insufficient to conclude pass.

Permission refresh failure cannot stay open-ended. Teams must decide whether stale copies remain allowed, for how long before denying, and availability impact.

### 7.6. SEC-WS-04: Audit Bound to Committed Permission Changes

**Illustrative requirement:**

> Every committed role change must have a corresponding durable audit event containing actor, workspace, target member, before and after roles, timestamp, outcome, and correlation ID. The system must not commit permission changes if this constraint cannot be guaranteed.

In the example, minimum durability must survive application process crashes: after the process restarts, both committed changes and corresponding events remain reconcilable. Other infrastructure failure levels must be defined in related operational requirements.

Records must not contain passwords, session tokens, integration secrets, or document contents. Audit store read and modify permissions must be specified separately.

**Acceptance criteria:**

- For each successful change, reconcile all fields and exact before/after roles.
- Inject faults before and after commit, then re-inspect after process restart.
- Confirm no committed change lacks a corresponding event.
- Use synthetic markers to detect banned data fields across in-scope log sources.
- Confirm centralized audit ingestion can lag or drop offline without losing durably saved events.

This constraint does not force synchronous HTTP calls to a central log store during every request. Design may choose suitable store-and-forward approaches, provided agreed behavior and durability are met.

Audit requirements for denied attempts, forwarding latency, viewing permissions, and retention periods need separate criteria in the full specification. These four illustrative requirements are not the entire feature spec.

### 7.7. Recovery Finding Lacks Basis to Close

After revising permission and audit requirements, the team still has not identified a trusted source to reconcile roles after restoring an old backup.

Do not close RV-06 with "will re-check permissions after restore." Lock down:

- Which history or state source exists independently of the data being restored.
- Who owns reconciliation and how effective permissions are determined.
- Which entry points must stay closed until permission data is confirmed trustworthy.
- Behavior when insufficient info exists to reconstruct permissions.
- Drill scenario proving revoked permissions do not automatically return.

Reviews may confirm some requirements are clear while concluding the full package still needs revision if recovery issues directly affect protection goals.

This is a decision on specification quality and completeness. It is not a conclusion that the system has been tested or successfully recovered.

## 8. Writing Findings So Others Can Act on Them

A good finding describes the issue without needing readers to remember meeting chatter.

Illustrative template:

```yaml
reviewFindingId: RV-03
requirementId: SEC-WS-03
reviewedVersion: "0.2"
category: "Missing criteria and failure behavior"
problem: "Behavior undefined when cached permission copy fails to refresh"
scenario: "Editor is demoted yet one service node cannot reach the permission source"
impact: "That node may allow document edits beyond the revocation deadline"
requiredDecision:
  - "Limit on using cached permission copy"
  - "Behavior when past limit without refresh"
owner: "Permission requirement owner"
status: OPEN
resolution: null
closureBasis: null
```

Statuses here are illustrative conventions for requirement review records.

When closing a finding, add resolution and basis:

```text
Resolution:
  Added cache usage time limit and deny behavior when expired.
  Acceptance criteria include scenario of lost connection to permission source.

Closure basis:
  SEC-WS-03 v0.3 and criterion AC-WS-03-FAILURE
  confirmed by accountable parties.
```

If objections or unaddressed limits remain, records must reflect them. Never write "consensus" when only the author replied without required confirmations.

## 9. Review Decisions and Version Management

Projects can pick their own statuses. A simple model:

| Status | Meaning |
| --- | --- |
| DRAFT | Drafting, not yet ready to lock |
| IN_REVIEW | Specific version currently under review |
| CHANGES_REQUESTED | Findings must be resolved before locking |
| ACCEPTED | Content accepted within recorded scope |
| BASELINED | Version placed under change-management milestone |
| SUPERSEDED | Replacement version exists, keep history |

ACCEPTED or BASELINED are specification statuses in this example. Whether the system meets the requirement must be managed via separate verification results.

Avoid using "conditional approval" to paper over an issue deciding core security behavior. If a project uses that decision type, record exact conditions, work allowed to proceed, owners, deadlines, and re-check gates.

In the workspace example, if the post-recovery reconciliation source remains unchosen while protection goals still require handling that case, do not declare the full package complete. One design slice may proceed within decided bounds while keeping the finding open.

A decision record should include:

- List of reviewed requirements and versions.
- Participants, decision-makers, and corresponding authorities.
- Outcome, rationale, and limits.
- Closed findings, open findings, or findings handled via separate decisions.
- Action items, owners, and deadlines.
- Links to superseding versions or re-review conditions.

## 10. Re-Reviewing on Change

A small wording edit can shift protection scope. Examine semantic impact, not just changed line counts.

Examples:

| Change | Question Requiring Re-Review |
| --- | --- |
| "All edit requests" to "requests from web UI" | Are direct APIs, other clients, or background jobs left uncovered? |
| "Current permissions" to "session permissions" | How long can revoked roles still be used? |
| Increasing permission-copy TTL | Does it conflict with revocation thresholds? |
| Adding bulk change operations | Do last-owner and audit rules apply per item or overall? |
| Adding service identities | Who grants permissions, limits by target, and owns accountability? |
| Switching audit to async | Are events durably stored before reporting success? |
| Changing recovery flow | Can old permissions or old secrets reactivate? |

After assessing impact, update links to risks, designs, criteria, tests, evidence plans, and operational docs.

Old verification results do not automatically carry over to new behavior. Identify what remains valid and what must be re-tested.

## 11. Mistakes That Turn Reviews into Mere Formality

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Checking only spelling and formatting | Misses vague or missing behaviors | Walk through valid, denied, fault, and concurrent cases |
| Locking technology before clarifying goals | Proves having a tool instead of protection | Clarify behavior and criteria first, then evaluate options |
| Asking only "can we build it?" | Requirement may be feasible yet fail to address risk | Check sources, impacts, and threat scenarios |
| Using one threshold across all systems | Mismatches risk levels and architecture | Lock grounded values and measurement scope |
| Letting testing infer criteria on its own | Implementation and testing use divergent interpretations | Write criteria during the review process |
| Closing findings because a ticket exists | No decision or actual fix yet | Require closure basis tied to a version |
| Equating requirement approval with system acceptance | Concludes beyond evidence | Manage spec status and verification results separately |
| Offloading recovery to "ops will handle" | No authoritative source or safe reconstruction rules | Lock conditions and accountability right inside relevant requirements |
| Dropping obligations because hard to build | Creates unauthorized gaps | Escalate to right authority for permitted options |
| Not logging decision rationale | Later teams re-argue or break safeguards | Store rationale, limits, and versions |

Comment count does not directly reflect review quality. One sharp finding on a permission boundary can outweigh dozens of stylistic edits. Also never use low comment counts to conclude a strong process if reviewers lacked adequate inputs.

## 12. Checklist Before Locking a Requirement Version

- [ ] Has clear ID, version, owner, and need source.
- [ ] Protection goals and impacts to avoid are explained.
- [ ] Key terms, roles, data, and states are defined.
- [ ] Scope includes actually relevant access paths and components.
- [ ] Each requirement has a behavioral clause clear enough to evaluate.
- [ ] Allowed and prohibited cases both have suitable criteria.
- [ ] Fault, concurrency, retry, and state-transition cases are examined per architecture.
- [ ] Thresholds carry units, measurement marks, scope, and error-handling as needed.
- [ ] No unresolved conflicts with logging, data, availability, or recovery.
- [ ] Major assumptions have grounds and accountable owners.
- [ ] Has feasible verification methods alongside expected evidence.
- [ ] Findings have closure bases or remain open under explicit decisions.
- [ ] Decisions match authority and do not substitute for system verification.
- [ ] History, change impact, and re-review conditions are preserved.
