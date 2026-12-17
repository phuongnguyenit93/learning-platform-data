# Separating Creator and Approver in Separation of Duties

## 1. Why shouldn't the creator self-approve?

In sensitive business operations, a person can make a mistake or intentionally abuse privileges if they both **propose a change**, **confirm that the change is valid**, and allow the system to execute it. The **Separation of Duties (SoD)** principle reduces this risk by dividing potentially conflicting responsibilities and authorities.

A common form of SoD is **maker–checker**:

- **Maker:** creates the request, describes the impact, and provides the necessary data.
- **Checker/approver:** has the authority to review the request and issue an approval or rejection decision, within their assigned scope.
- **Executor:** only executes the exact approved content once execution conditions are met; this can be an automated service, not necessarily a third person.

For example, an engineer proposes granting production admin privileges to an account. If the same engineer can self-approve, a mistake or a compromised account can lead to privilege escalation without independent review. Secure design requires **another authorized principal** to review the exact change before it is applied.

In the **Secure Design Principles** module, separating creator and approver aligns with:

- **Least privilege:** the maker only has permission to create requests, the approver only has permission to approve within scope, and the executor only has permission to execute the exact approved operation.
- **Secure by default:** a sensitive change starts in a **pending approval** state, never automatically treated as approved.
- **Defense in depth:** role-based authorization, identity authentication, duty-separation constraints, change integrity controls, and auditing reinforce one another.
- **Fail securely:** failures in verifying the approver, approval state, or policy connectivity must result in rejecting the sensitive operation.
- **Reduce attack surface:** do not expose direct execution paths that bypass the approval workflow.

The goal is not adding an "Approve" button to the UI. The goal is **ensuring no valid execution path allows one person to create and self-approve a change that requires independent control**.

## 2. When is a creator–approver mechanism needed?

Not every operation requires two people. SoD incurs costs in latency, operational effort, and potential disruption when approvers are unavailable. Therefore, apply it according to risk level, potential damage, and business requirements.

| Business operation | Maker | Appropriate approver | Key conditions |
|---|---|---|---|
| Grant production admin role | Access requester | System owner or authorized security lead | No self-approval; granted access is scoped and time-bound |
| Modify sensitive IAM or network policies | Engineer proposing change | Owner of affected system/scope | Approval bound to exact policy and version |
| Transfer funds or update beneficiary | Staff creating transaction | Transaction approver per authority threshold | Verify amount, recipient, and limits |
| Release high-risk production change | Author of change | Authorized independent reviewer per organizational rules | Prohibit altering approved content before deployment |
| Delete critical data or backups | Deletion requester | Data owner and/or authorized delegate | Data scope and impact must be clear; may require extra confirmation |
| Change key configurations or special secrets | Key rotation/migration proposer | Authority controlling key security | Avoid one person holding full capability for sensitive actions |

For example, viewing routine internal documentation can usually be controlled through access permissions. Deleting all production backups or granting global privileges carries much higher impact, so it may require confirmation from **two or more authorized identities**.

### Are SoD, two-person rule, and dual control the same?

These concepts are related but not identical:

- **Separation of duties:** overall design ensuring conflicting duties are not concentrated in one principal.
- **Maker–checker / four-eyes review:** one person proposes, another person evaluates and approves.
- **Dual control / two-person rule:** in certain critical operations, an action is only executed with the participation or consent of two independent principals under specific rules.

A maker–checker workflow only genuinely enforces SoD when **identity, authority, policy-defined independence, and approved content are verified**. Clicking twice, two accounts owned by one person, or two signatures unbound to the change content do not provide the desired assurance.

## 3. Identifying actors, assets, and trust boundaries

Suppose an enterprise has an admin portal used to grant access to reporting data. Components include the UI, authentication service, change request API, policy decision engine, workflow database, queue, and permission execution service.

Assets to protect are **access privileges**, **identities**, **request contents**, **approval decisions**, **change history**, and **final execution privileges**.

```mermaid
flowchart LR
    M["Maker: creates request"] -->|"Propose change"| A["Workflow API"]
    C["Approver: approves"] -->|"Approve / reject"| A
    A --> P["Policy: roles, scope, SoD"]
    A --> S[("Store request, version, decision")]
    A --> Q["Outbox / execution queue"]
    Q --> E["Scoped Executor"]
    E --> T["Target resources: IAM / data"]
    A --> L["Independent Audit"]
    E --> L
```

What must be identified is not just maker and approver identities, but also the **trusted source** linking them to a real human and their approval authority.

| Boundary | Inputs that can be spoofed or misused | Controls required |
|---|---|---|
| Browser → API | `makerId`, `approverId`, `role`, tenant, status, `approved=true` flag | Authenticate caller; derive identity from verified session; distrust self-declared fields |
| API → policy/HR source | Revoked user roles, stale delegation info | Evaluate permissions at decision time under consistent policy |
| API → workflow store | Request modified post-approval, illegal state transitions | Versioning, state constraints, transactions, and authorization checks |
| Workflow store → executor | Forged or replayed events; content differs from approved version | Verify version, state, content; idempotency and least execution privilege |
| Executor → target resources | Over-privileged executor service account | Dedicated service identity, target checks, action and resource scoping |
| Application → audit | Maker/approver deletes or alters history | Structured audit, restricted edit/delete rights, anomaly monitoring |

**The design must protect both the primary API and all secondary execution paths**: background jobs, internal scripts, webhooks, retry buttons, operational support tools, and admin UIs. If a direct API grants permissions without checking approvals, a maker–checker workflow in the UI will not prevent bypass.

## 4. Building the request and approval lifecycle

The system should use explicit states rather than a single `isApproved` boolean representing all outcomes.

```mermaid
flowchart TD
    A["DRAFT: Maker drafts"] --> B["PENDING: Submitted for review"]
    B -->|"Authorized checker agrees"| C{"Enough approvers?"}
    C -->|"Not yet"| B
    C -->|"Yes"| D["APPROVED: Lock approved version"]
    B -->|"Rejected"| R["REJECTED"]
    B -->|"Maker cancels"| X["CANCELLED"]
    B -->|"Expired"| H["EXPIRED"]
    B -->|"Content changed"| A
    D -->|"Verify execution conditions"| E["EXECUTING"]
    E -->|"Success"| F["EXECUTED"]
    E -->|"Error"| G["EXECUTION_FAILED / needs handling"]
```

### 4.1. Creating a request

The maker may create requests only for the **action types** and **resource scopes** they are permitted to propose. For instance, someone in tenant A cannot create a permission-grant request on tenant B's assets unless policy allows it.

A request should store:

- `request_id`: stable identifier.
- `maker_person_id`: verified creator identity, never taken from request body.
- `tenant_id` or affected organizational/resource scope.
- `action`, `target_resource`, and `payload` describing the exact intended change.
- `revision` and a content integrity checksum if needed.
- `created_at`, `expires_at`, change justification, and linked business ticket ID.
- `status` and required approval count/authority level.

The maker may edit drafts; once submitted for approval, any security-relevant edit must **create a new revision and invalidate approvals bound to previous revisions**.

### 4.2. Approving

The approver must sign in with an identity attributable to a real principal under the organizational model and meet these conditions:

1. **Not the maker of the request** when policy requires two different people.
2. Holds `approve` permission for the **specific request type, tenant, and resource**.
3. Satisfies any additional independence rules, such as no conflict of interest or not approving a request they delegated themselves.
4. Decides on a **specific version and content**, not merely a request ID.
5. Approves only active requests in `PENDING` state, not cancelled/rejected/expired.
6. Does not reuse the same identity to satisfy multiple required approvals.

If the creator is also an administrator, merely checking whether they hold the `approve` permission is still **insufficient**. An SoD constraint must be enforced at decision time: `approver.person_id != request.maker_person_id` plus any additional independence conditions.

### 4.3. Executing strictly the accepted content

The executor may execute only after the system verifies that the request is in an allowed state and **the payload to be executed matches the version the checker approved**. The maker must not be allowed to alter `target_user`, `role`, `tenant`, `amount`, or `resource` between approval and execution.

For asynchronous tasks, queue events should contain ID, version, and a reference to the approved snapshot; the executor must re-verify state and details per design requirements. **A queue message is not by itself valid proof of approval.**

## 5. Security invariants to maintain

A **security invariant** is a condition that must remain true across all API call paths, states, versions, and system failures. It can be documented as a requirements table before implementation:

| Code | Invariant | Verification method |
|---|---|---|
| SOD-01 | Maker cannot approve their own request | Calling approve API with same identity must be rejected |
| SOD-02 | Checker must have approval authority **on the relevant resource/scope** | Tenant B checker cannot approve tenant A changes without valid delegation |
| SOD-03 | Each approval counts for one independent person per policy | Do not count two accounts of the same person or one resubmitted decision |
| SOD-04 | Approval binds strictly to `request_id`, `revision`, and content | Modifying payload post-approval invalidates old approval |
| SOD-05 | No execution before sufficient valid approvals | All endpoints, queue consumers, and executor scripts check state |
| SOD-06 | Cancelled, rejected, expired, or already executed requests cannot be newly approved/executed | Test illegal state transitions and replay |
| SOD-07 | Policy errors, missing identity, or missing permission info never become approval | Fault injection on auth/policy, observe zero side effects |
| SOD-08 | Service execution privileges suffice only for the approved action/resource | Inspect IAM and attempt out-of-scope operations |
| SOD-09 | Decisions and executions have audit trails not easily altered/deleted by involved principals | Cross-check audit logs and storage access permissions |
| SOD-10 | Concurrent requests cannot produce unintended double execution | Concurrency, retry, and idempotency tests |

These invariants mean **more** than seeing two names in an approvals table. If both names are client-supplied or a request modified post-approval still executes, SoD has not achieved its goal.

## 6. Role-based and resource-based permissions must be checked together

A system may use **RBAC** to define creators/approvers, **ABAC** to evaluate tenant scope, transaction thresholds, and state, or **ReBAC** to check relationships to projects, resources, or owners.

Example for a production access provisioning system:

| Role | `access-change:create` | `access-change:approve` | `access-change:execute` |
|---|---|---|---|
| Access requester | Yes, within allowed business scope | No, or subject to SoD on requests created by others | No |
| Authorized reviewer | Possible depending on policy | Yes, within assigned scope; no self-approval | No |
| Executor service | No | No | Yes, only on operations with valid approval |
| Audit administrator | Only with separate operational role | Not by default | Not by default |

A reviewer with a global `security-approver` role may not necessarily be authorized to approve **all resources**; tenant, project, application, sensitivity tier, and privilege thresholds must be specified.

### When one person holds multiple roles

In a small team, one staff member may hold both maker and checker roles. This is not necessarily a bug if each request verifies that **maker and approver are two different people** and other independence constraints hold. For high-risk operations, an organization may enforce stronger duty separation: one person **cannot simultaneously hold two conflicting roles** in the same scope, even across different requests.

Distinguish between:

- **Static SoD:** prevents assigning conflicting roles simultaneously to the same principal.
- **Dynamic SoD:** allows one person to hold multiple roles but prevents performing both conflicting steps on the same request.

Which level is chosen must be documented in policy. Comparing only `user_id` across two accounts still fails requirements if policy governs **the human** or conflicting interests behind those accounts.

### Delegation and substitute approvers

If a reviewer is absent, delegation to another person may be permitted by policy, provided the delegate is verified as authorized, independent of the maker, and given explicit scope and expiration. Delegated authority must be checked at approval time; never "approve on someone's behalf" using shared accounts or by entering the absent person's password.

## 7. Practical example: production admin privilege request

### 7.1. Context and threats

An enterprise uses an internal permission management portal. Engineer Lan wants to grant `production-admin` to a service identity for project P for 30 minutes to resolve an incident. Lan must submit a request with target, reason, duration, and related ticket. Minh is the designated approver within project P's scope.

Key risks:

- **Self-approval:** Lan gets reviewer permission and approves her own change.
- **Scope creep:** A reviewer from project Q approves granting admin rights in project P.
- **Post-approval modification:** Initially `read-only` is approved, then changed to `production-admin`.
- **Replay:** An old approval or execution event is replayed to extend privileges or re-grant after expiration.
- **Shortcut:** An admin endpoint or script grants roles directly without checking workflow state.
- **Shared or dual accounts:** Lan acts through two accounts owned by herself to appear as two participants.
- **Over-privileged executor:** The execution service can grant roles across all projects regardless of approved scope.

### 7.2. Creating a clearly scoped change record

```json
{
  "request_id": "chg-731",
  "maker_person_id": "person-lan",
  "tenant_id": "tenant-internal",
  "project_id": "project-p",
  "action": "iam:grant-temporary-role",
  "target_principal": "service-worker-p",
  "role": "production-admin",
  "duration_minutes": 30,
  "reason": "Khắc phục sự cố đã được ghi nhận",
  "revision": 1,
  "status": "PENDING",
  "required_distinct_approvers": 1
}
```

This is an **illustrative** record, not a real request. `maker_person_id` is obtained from the server-verified creator identity. Permission-change fields are stored in a versioned record; the reviewer must see **all security-impacting content**, not just the title or explanation.

### 7.3. Expressing the approval policy as rules

```text
ALLOW approve(request) when simultaneously:
  - approver is authenticated with a valid individual identity;
  - request.state == PENDING and not expired;
  - approver differs from creator per human-identification rules;
  - approver has approve permission on project-p;
  - approver authority suffices for production-admin level;
  - no prohibited conflict of interest / delegation exists;
  - approver accepts the exact current revision and snapshot.
All other cases: DENY.
```

If a change has particularly high impact, the policy may require **two distinct reviewers**, such as one system owner and one security representative. Then `required_distinct_approvers` must accompany requirements for **distinct roles/scopes per group**, rather than merely counting any two approvals.

### 7.4. Pseudocode for API approval enforcement

The code below shows key conditions and a transaction preventing two concurrent requests from writing conflicting states. It is **design pseudocode**, not a complete production solution.

```python
def approve_change(request_context, change_id, expected_revision):
    actor = authenticate(request_context)
    if actor is None:
        raise Unauthorized()

    with database.transaction() as tx:
        change = tx.load_change_for_update(change_id)
        if change is None or change.state != "PENDING":
            raise Conflict("Change is not awaiting approval")
        if change.revision != expected_revision:
            raise Conflict("Requested revision is no longer current")
        if clock.now() >= change.expires_at:
            raise Conflict("Approval window has expired")

        # Compare verified human identity, not form input.
        if actor.person_id == change.maker_person_id:
            raise Forbidden("Maker cannot approve own change")

        # Includes resource scope, privilege level, and conflict of interest.
        if not policy.can_approve(actor, change):
            raise Forbidden("Approver lacks authority")

        if tx.has_valid_approval(change.id, actor.person_id, change.revision):
            raise Conflict("This person already approved this revision")

        # Decision bound to exact reviewed snapshot.
        tx.insert_approval(
            change_id=change.id,
            revision=change.revision,
            content_digest=change.content_digest,
            approver_person_id=actor.person_id,
            outcome="APPROVED",
        )
        tx.append_audit("approval_recorded", actor.person_id, change.id)

        if policy.quorum_met(tx.approvals(change.id), change):
            tx.set_state(change.id, "APPROVED")
            # Outbox written in same transaction, avoiding lost outbound events.
            tx.enqueue_outbox(
                "approved_change",
                change.id,
                change.revision,
                change.content_digest,
            )
```

`policy.can_approve` must apply **deny by default** if permission data is missing, the lookup service fails, or authority cannot be determined. `policy.quorum_met` must verify **unique approvers**, required roles, decision validity, and applicable policy. In systems where approver permissions can change between approval and execution, define re-verification conditions explicitly.

Once approved, the executor must confirm `change_id`, `revision`, `content_digest`, and corresponding state before executing. Calling external IAM systems cannot always be wrapped in the same database transaction, so **outbox, idempotency keys, state re-checks, and retry handling** are needed. Never mark a change "executed" merely because an event was placed on a queue.

### 7.5. Preventing post-approval content modification

An approval should bind to an **immutable** content version or a canonical representation with an integrity digest and version. If the maker modifies `target_principal`, `role`, `project_id`, duration, or any significant field, the system must create a new `revision` and return it to `PENDING`.

Verify with a test:

1. Submit a request to grant `read-only`, have Minh approve revision 1.
2. Modify `role` to `production-admin` under the same request ID.
3. Verify that revision 1's approval **does not apply** to revision 2.
4. Resend the old queue message for revision 1; the executor must reject it if that revision is no longer eligible for execution.

Hashing only the notes field while omitting `role` or `target_principal` is a design flaw. Content canonicalization must cover **every field that affects security impact**.

## 8. Integrity, concurrency, and common workarounds

### 8.1. Two concurrent approval requests

Two API calls may run concurrently, or an approver may click multiple times due to slow networking. If the system counts approval rows without constraining the approver, the same person can create multiple records and trick the system into thinking quorum is met.

Use an appropriate **unique constraint**, such as `(request_id, revision, approver_person_id)`; update state via transactions or compare-and-set; and run concurrency tests. With multi-reviewer policies, verify independence even when two requests arrive nearly simultaneously.

### 8.2. Permission changes while a request is pending

An approver may lose permissions, switch projects, have their account disabled, or have delegation relationships change between receiving a notification and clicking approve. Permissions must be checked **at decision time**. For high-risk changes, the organization may require permissions to remain valid at execution time or enforce short approval windows.

A rejected or expired request must never be "revived" by an old approval. Extending or reopening requires explicit workflows and security conditions.

### 8.3. Execution before approval or after cancellation

Hiding an "Execute" button in the UI is not enough. Final action endpoints, workers, IAM systems, and operational scripts must verify state and scope. When a maker cancels a request while the executor is preparing to run, the design must clearly define the **execution commit point** and conflict resolution so a change is never simultaneously cancelled and unexpectedly applied.

### 8.4. Shared accounts or second accounts

Two usernames do not inherently prove two people. Use reliable individual identities linked to human/HR identifiers when required, prohibit shared accounts for approvals, and detect when one person controls multiple identities if that is a system constraint.

SoD **does not eliminate all collusion** between two people. It increases review independence and accountability, so auditing, anomaly monitoring, and periodic reviews remain necessary.

### 8.5. Over-privileged execution service

An executor with organization-wide IAM modification rights can be abused outside the workflow. Restrict roles by scope and action type, verify the exact target against the approval record, restrict trail modification/deletion permissions, and use dedicated identities for high-risk execution flows.

## 9. Emergency exceptions and maintaining operability

A production incident may need resolution before a regular reviewer responds. If the business needs an **emergency access / break-glass** mechanism, treat it as **a pre-designed separate security flow** with explicit conditions, rather than an arbitrary `skip_approval=true` flag.

Recommended characteristics based on risk level:

- Dedicated, controlled emergency identities with strict durations/access conditions.
- Mandatory incident reason or ticket, with permissions scoped to remediation.
- Immediate notification to accountable parties; audit records not easily altered or deleted by the user.
- Permission revocation upon expiration or incident resolution; independent **post-action review** within a defined timeframe.
- Drills and testing to ensure emergency access does not become a routine channel bypassing SoD.

Allowing post-hoc review instead of pre-approval is a **risk-acceptance decision** that must be approved by an authorized party. For operations such as financial asset transfers or specific legal actions, policy may disallow this exception entirely.

When no checker is available, normal solutions are **scoped delegation** workflows or waiting queues; never auto-approve simply because the system timed out waiting.

## 10. Evidence and testing for maker–checker workflows

Testing must prove that **creators cannot self-approve, reviewers are authorized, payloads cannot change post-approval, and executors have no bypass path**.

| Test ID | Scenario | Expected outcome | Invariant |
|---|---|---|---|
| T01 | Lan creates request and calls `approve` API herself | Rejected, no approval created | SOD-01 |
| T02 | Minh with proper permissions approves Lan's request in project P | Approval recorded for exact revision, quorum pending or met per policy | SOD-02, SOD-04 |
| T03 | Person with approver role only in Q attempts to approve P request | Rejected, state unchanged | SOD-02 |
| T04 | One person uses two accounts belonging to them to meet quorum | Not counted as two people if policy requires two independent people | SOD-03 |
| T05 | Submit same approval decision multiple times, including concurrently | Does not increment approver count or duplicate execution | SOD-03, SOD-10 |
| T06 | Maker edits target/role/amount after an approval exists | Prior approval invalidated; new revision must be reviewed | SOD-04 |
| T07 | Call execution API directly while request is `PENDING` | Rejected, no impact on target resource | SOD-05 |
| T08 | Replay queue event of a `CANCELLED` or `EXPIRED` request | Does not execute | SOD-06 |
| T09 | Policy service times out when approver submits decision | Does not default to allow | SOD-07 |
| T10 | Executor tries modifying a different project or role than approved | Rejected by scope/IAM checks | SOD-08 |
| T11 | Maker or approver tries editing/deleting sensitive audit records | Disallowed without separate audit admin privileges | SOD-09 |
| T12 | Two distinct reviewers approve concurrently | Meets quorum only if proper roles/people/scope; state consistent | SOD-03, SOD-10 |
| T13 | Reviewer has permissions revoked before clicking approve | Decision rejected per effective policy | SOD-02 |
| T14 | Same `approved_change` event replayed after execution | Does not grant additional privileges or extend duration unintentionally | SOD-05, SOD-10 |
| T15 | User invokes action via secondary endpoint or internal script | Must still pass approval checks or equivalent policy | SOD-05 |

### 10.1. Testing beyond HTTP status codes

An API might return `403` after already writing an approval, emitting an outbox event, or applying permissions before returning the response. Therefore, rejection tests must inspect **workflow state, approvals, outbox/queue, target resources, and audit logs**—not just the response.

### 10.2. Scenario-based behavioral tests

```gherkin
Feature: Creator cannot self-approve sensitive requests

Scenario: Maker self-approval is rejected
  Given Lan created request chg-731 and submitted it to PENDING state
  When Lan calls the approve API for chg-731 using her session
  Then the system rejects and records no approval decision
  And creates no event instructing the executor to apply privileges

Scenario: Checker authorized within exact scope
  Given Lan creates a permission change request for project P
  And Minh has approve permission for project P
  When Minh approves the exact current revision
  Then the system records the decision bound to Minh and that revision
  And opens the execution path only if all approval conditions are met

Scenario: Modifying approved content
  Given Minh approved revision 1 of request chg-731
  When the Maker edits the target role in the request
  Then the request advances to a new revision requiring re-approval
  And the executor cannot use revision 1's decision for the new revision
```

### 10.3. Evidence to retain

A design evidence package should include:

- **Threat model**: self-approval paths, reviewer spoofing, post-approval edits, replay, permission conflicts, executor bypasses.
- **Permission matrix**: who can create/approve/execute, which scopes, independence rules, and exceptions.
- **State diagram** and transaction/version constraints.
- **Test cases**: covering valid operations, rejected operations, policy failures, concurrency, revision edits, and secondary access paths.
- **Observed results**: build/version, environment, DB state, secret-redacted logs, audit entries, and final permission state.
- **Residual risks**: collusion, compromised accounts, delayed permission revocation, insufficient reviewer independence, or shared dependencies.

An `APPROVED` record is merely **state data**; it does not prove that SoD policy is enforced across all execution paths. Conclusions must rest on end-to-end behavioral evidence.

## 11. Reviewing the design before deployment

During architecture review, you can use a concise matrix:

| Threat | Protection decision | Control | Acceptance evidence |
|---|---|---|---|
| Maker self-approves | Approver identity must differ from maker | Check `person_id` at API/policy | T01 and identity-source review |
| Out-of-scope reviewer approves | Authorization bound to tenant/project/action | RBAC/ABAC + permission-source check | T02–T03, T13 |
| One person fills quorum | Count independent approvers, bind identities | Unique approval constraint and quorum policy | T04–T05, T12 |
| Payload changed post-approval | Approval bound to exact snapshot and revision | Lock approved version, revision/digest, invalidation | T06, test editing each sensitive field |
| Illegal-state execution or replay | Executor accepts only validly approved records | Transaction, outbox, idempotency, state checks | T07–T08, T14–T15 |
| Over-privileged executor | Scope permissions by resource/action type | Workload IAM, target scope checks | T10, effective-privilege evaluation |
| Policy/audit unavailable | Define explicit fail-secure state | Default deny, audit controls per required tier | T09, disconnect tests and logs |

Pay special attention to **trust boundaries**: the UI may display approvers and outcomes, but **the backend** must decide based on trusted sessions, policies, and state. A "two-person review" system on paper does not enforce SoD if a single account can write `APPROVED` directly to the DB or send commands directly to the executor.

### Balancing security and operability

Measure approval wait times, returned request counts, emergency exception rates, expired privilege counts, and version-mismatch execution rates. Excessive `break-glass` frequency or bulk unreviewed approvals may indicate an impractical workflow; improve the process while preserving security invariants.

## 12. Common pitfalls

| Pitfall | Why it is dangerous | Remediation |
|---|---|---|
| Maker clicks approve using dual roles | Valid role does not mean independence on that request | Enforce maker ≠ checker constraint by human identity |
| Two accounts sharing one password or same owner | Two accounts are not truly two people | Use individual identities, ban shared accounts, control mapping |
| Only hiding Approve button in UI | API can still be called directly | Authenticate, enforce SoD and scope in the backend |
| Storing approval without revision | Content can change after approval | Immutable snapshot or version/digest, reset approvals on edit |
| Counting records instead of independent reviewers | One person resubmitting satisfies quorum | Unique constraint, count distinct reviewers, transactions |
| Once approved, executor accepts any command | Forged or replayed queue messages grant unintended access | Cross-check state/version/content at executor, idempotency |
| Temporarily allow when policy engine fails | Loses protection during incidents | Default deny, fail-secure timeout handling and alerts |
| Forgetting approver permissions on specific resources | Project X reviewer mistakenly approves project Y | Scoped RBAC, ABAC, and tenant/resource constraints |
| Ignoring delegation or expired permissions | Uses stale approval authority against policy | Check effective permissions and expiration at approval time |
| Logs exist without accountability | Users can edit/delete logs or share accounts | Tamper-resistant audit appropriate to risk, limit access, monitor |

## 13. Exercise: fund-transfer approval workflow

An enterprise system allows employees to create fund transfer orders. Ngân is the maker; Bình is the approver. For transfers of 100 million VND or more, policy requires **two independent approvers**, one from finance and one from risk control. Currently the API checks `role=approver` without checking creator identity; transfer orders are queued as soon as **one** approval row exists. The maker can modify the beneficiary account before the worker runs.

**Questions:**

1. Identify at least four SoD flaws and the assets at risk.
2. Write separate approval policies for transactions below and above the threshold.
3. Propose DB/API constraints to prevent duplicate approval, post-approval modification, and premature execution.
4. Design four negative test cases and one concurrency test case.

### Solution hints

**Flaws:** maker can self-approve if holding the approver role; approver without right department/scope can approve; one approval row triggers execution despite needing two; beneficiary account can be changed post-approval; missing replay or duplicate-approval constraints.

**Illustrative policy:**

```text
All transactions:
  - request is PENDING and not expired;
  - approver differs from maker and has authority on the source account;
  - decision binds to amount, currency, beneficiary, and revision.
If amount >= 100,000,000 VND:
  - requires at least two distinct approvers;
  - one valid approval from finance and one from risk control;
  - one person holding both roles must not be counted as two people.
If amount < 100,000,000 VND:
  - apply approval count/level per approved policy.
Execute only when quorum is met on the current snapshot.
```

**Tests:** Ngân self-approving is rejected; two approvals by the same person do not count as two; only one finance approval on a large amount creates no order; changing beneficiary account requires re-approval; user outside source-account scope cannot approve; two parallel API calls do not create two orders; replaying a queue event does not transfer funds again. In real financial operations, threshold rules, approver counts, amount limits, transaction controls, and reconciliation must follow system and organizational regulations.

## 14. Implementation and testing checklist

- [ ] Identify which high-risk operations must separate creator and approver.
- [ ] Clearly define maker, checker, executor, and trusted identity sources.
- [ ] Establish role/action/resource matrix and independence, authority, and delegation rules.
- [ ] System rejects self-approval in backend; never trust client-sent IDs/roles/`approved`.
- [ ] Requests have states, versions, and content snapshots bound to decisions.
- [ ] Modifying sensitive content invalidates prior approvals and requires re-approval.
- [ ] Quorum counts distinct people and distinct roles/scopes per policy.
- [ ] Executor verifies state, revision, payload, and effective permissions before executing.
- [ ] Transactions, outbox, and idempotency handle concurrency, network failures, and replays.
- [ ] No endpoint, script, or job bypasses approval checks.
- [ ] Policy and workflow failures fail securely, never auto-allowing.
- [ ] Audit records who, when, request/revision, decision, and execution result without leaking secrets.
- [ ] Emergency or substitute-approver mechanisms (if any) are scoped and independently reviewed.
- [ ] Tests cover valid paths, self-approval, out-of-scope, post-approval tampering, timeouts, concurrency, and replay.
- [ ] Design decisions, test evidence, and residual risks are documented before deployment.

**Key takeaway:** Separating creator and approver is how you **divide decision-making authority over a sensitive operation** among independent principals per policy. A compliant workflow must verify identity and scope, preserve approved content, block execution until conditions are met, and maintain verifiable trails. Combined with **least privilege**, **secure by default**, **defense in depth**, and **fail securely**, the maker–checker mechanism turns separation of duties into an enforceable, testable architectural decision before going to production.
