# Two Conditions Are Not Enough Alone

## Learning objectives

After this lesson, you can:

- Explain why two individual security requirements, even though both are necessary, **do not automatically constitute separation of duties** unless the system checks them simultaneously on the same action.
- Distinguish **an authorized executor/requester**, **an authorized approver**, and **independence between the two people** in a high-risk workflow.
- Express authorization rules using **AND** logic, identifying conditions for identity, role, scope, request version, expiration, and state.
- Analyze control-bypass paths via shared accounts, self-approval, post-approval content modification, over-privileged service accounts, timeouts, or background jobs.
- Propose approval-flow designs, negative tests, and operational evidence before deployment.

## 1. Nature of the problem: both are needed; each condition alone is incomplete

**Separation of duties (SoD)** is a design principle aimed at preventing a single principal from completing every critical step of a potentially high-damage workflow alone. Steps such as **propose – review – approve – execute – reconcile** may need to be divided by role or individual to reduce risks of mistakes, privilege abuse, and fraud.

In a workflow granting access to sensitive data, consider two initial conditions:

- **Condition A – Valid authority:** the participant in the approval step holds the role and scope permitted to approve the corresponding request.
- **Condition B – Independence of duties:** the approver differs from the proposer or beneficiary and does not fall under a policy-defined conflict of duties.

**Condition A alone is insufficient:** an administrator holding approval rights can still self-approve a request they created, unless a duty-separation rule blocks it.

**Condition B alone is also insufficient:** someone other than the proposer who lacks authority, or belongs to a different organization, cannot count as a valid approver merely because "a second person" is involved.

Only when **A AND B** are combined does the system satisfy the two core requirements for authority and independence in this case. However, real designs must also verify **valid request, matching target and tenant, unmodified version, unexpired window, valid workflow state, and execution privileges**. Conditions A and B are the baseline to combine; they are **not the sole proof** that the entire workflow is secure.

> **Rule to remember:** Having two accounts or two buttons does not prove separation of duties. There must be two valid, policy-independent decisions bound to **the same specific request**, verified by the system before any side effects occur.

### Four scenarios to clarify the logic

| A: Approver has authority? | B: Independent of requester? | Approval step conclusion | Reason |
| --- | --- | --- | --- |
| No | No | **Reject** | Fails both authority and duty separation |
| No | Yes | **Reject** | A second person does not automatically hold approval authority |
| Yes | No | **Reject** | Authorized person is self-approving or conflicts per policy |
| Yes | Yes | **May continue checking** | A and B satisfied; still need to check request, state, validity, and other constraints |

Using a logic model, the approval step can be preliminarily described as:

```text
eligible_approval = approver_is_authorized AND approver_is_independent

approval_accepted = eligible_approval
                    AND request_is_valid
                    AND request_is_unchanged
                    AND request_is_pending
                    AND request_is_within_scope
```

Missing any mandatory condition or **failing to verify** that condition must result in **rejecting the approval**. This applies *least privilege*, *default deny*, and *fail secure* simultaneously to the SoD workflow.

## 2. Distinguishing SoD from commonly confused mechanisms

| Mechanism | Control question | Limitation if used alone |
| --- | --- | --- |
| **Authentication** | Who is acting? | A validly authenticated person can still act outside their proper duties |
| **Authorization** | Does this person have permission to perform this action on this resource? | Someone with broad permissions can still both propose and self-approve |
| **Least privilege** | Are granted permissions scoped tightly enough for the job? | Properly scoped roles can still combine conflicting steps |
| **Separation of duties** | Does any single individual/identity control steps that must remain independent? | Separating role names fails if one person holds multiple roles or a bypass path exists |
| **Four-eyes / maker-checker** | Is a change reviewed by another party before taking effect? | Two actions still fail if the approver lacks authority or approves different content than executed |
| **Dual control** | Must two independent principals participate to perform an action? | Must specify eligibility, independence, approved data, and enforcement point |
| **Multi-factor authentication (MFA)** | Is one identity verified via multiple factors? | Two factors from **one person** are not equivalent to two independent people |
| **Audit** | Is there a trail to verify who did what? | Audits detect after the fact; they do not replace blocking invalid actions upfront |

SoD has two key forms:

- **Static SoD:** role design preventing an individual from simultaneously holding conflicting roles—for instance, never simultaneously holding disbursement creator and disbursement approver. Suitable when the organization has sufficient staff and stable roles.
- **Dynamic SoD:** one person may hold multiple roles in the organization yet **cannot perform two conflicting steps on the same transaction**. For example, a chief accountant can create requests for transaction A and approve transaction B, but cannot self-approve transaction A.

Both forms can be combined. Static SoD reduces conflict risks at role assignment time; dynamic SoD governs **who actually acts per request**. Checking role names only at login is usually insufficient for dynamic SoD.

## 3. Example: approving customer data access grants

Suppose an internal system has an API to request read access to a dataset containing customer data. Staff can submit requests, data owners review them, and the IAM service provisions access. Data, principals, and actions are all scoped by organization (*tenant* or owning unit).

**Assets:** customer data, accuracy of the access allowlist, approval logs, and permission revocation capability. **Actors:** requester, approver, workflow service, IAM worker, operations administrators, and anyone exploiting stolen credentials.

**Trust boundaries:** browser → API; API → authn/authz services; API → request database; queue → IAM worker; worker → IAM system. Permissions and integrity must be checked when crossing boundaries, never assuming internal messages are inherently trustworthy.

### Workflow diagram

```mermaid
flowchart TD
    A["Proposer creates request"] --> B["API authenticates and checks creation rights"]
    B --> C["Persist pending request with fixed version"]
    C --> D["Approver opens exact request version"]
    D --> E{"Authorized to approve exact scope?"}
    E -->|"No / error"| X["Reject, grant no access"]
    E -->|"Yes"| F{"Independent of proposer and beneficiary per policy?"}
    F -->|"No / error"| X
    F -->|"Yes"| G{"Request pending, unchanged, still valid?"}
    G -->|"No"| X
    G -->|"Yes"| H["Record decision bound to request ID and version"]
    H --> I["Worker verifies decision and executes exact scope"]
    I --> J["Record result, audit, and revocation capability"]
```

A usable state pattern: `DRAFT → PENDING_APPROVAL → APPROVED → APPLYING → APPLIED`, along with `REJECTED`, `EXPIRED`, and `FAILED` branches. State transitions must be **conditional**: for example, never transition straight from `DRAFT` to `APPLIED` when independent approval is required. Persisting an approval decision does not necessarily prove access was granted; the worker can fail and require reconciliation.

### Why are A and B insufficient if not bound to the same request?

Suppose an employee creates a request to read data only for project X. A valid approver reviews and accepts it. Afterward, the proposer edits the payload to export all data for project Y. If the worker fetches the **latest data version** instead of the exact approved content, both approver conditions may appear satisfied while the executed action **differs** from what was approved.

Therefore, decisions must bind to an immutable set of attributes or a specific version: `request_id`, `request_version` or digest of canonical content, `beneficiary principal`, `action`, `resource`, `tenant`, and conditions/expiration. Any material change must **invalidate old approvals** and return the request to pending approval.

## 4. Responsibility matrix and independence conditions

Sample role split for a data-access provisioning flow:

| Role / principal | Create request | Approve request | Execute IAM | Post-hoc review | Key restrictions |
| --- | --- | --- | --- | --- | --- |
| **Business staff** | Yes, within permitted scope | No | No | View status of own requests | Cannot self-grant or expand privileges |
| **Data owner** | Can create requests for other business lines | Yes, exact data/unit, **no conflict** | No | Can view related logs | Cannot self-approve own created requests when policy forbids |
| **IAM worker** | No | No | Yes, per bound valid decision | Record execution status | Cannot self-create/self-approve; IAM rights scoped tightly |
| **Auditor** | Not in audit capacity | No | No | Yes, appropriate log read rights | Cannot edit approval outcomes or permissions |
| **Infrastructure admin** | Per separated operational need | Never bypasses workflow | Controlled infra administration | View operational evidence | Break-glass has separate process, limits, and monitoring |

The matrix must be supplemented by rules on **real individuals** and delegation relationships. For example, if A creates a request using an employee account and uses another admin account belonging to A to approve it, comparing two distinct `accountId` strings **will not** ensure independence. Maintain reliable human or organizational identity identifiers alongside rules for linked accounts, delegated roles, beneficiaries, and business conflicts.

Same or different IP addresses cannot prove whether two accounts belong to one person or two independent people; multiple people can share one IP, and one person can use multiple IPs. Independence must rely on **verified identities and authority relationships**.

## 5. Common SoD bypass paths

| Weakness | How it leads to violation | Control to design |
| --- | --- | --- |
| **Two accounts owned by one person** | Proposer signs into an account holding approval rights | Bind accounts to principal identity, check real human and delegation ties |
| **Out-of-scope approver** | Tenant A manager approves granting access on tenant B data | Enforce authorization by organization, data, and specific action on server |
| **Post-approval content edit** | Reuse old approval for expanded payload | Bind approval to version/content; edits require re-approval |
| **Direct IAM manipulation** | Privileged account bypasses workflow API | Restrict direct IAM, separate duties, audit, and change management |
| **Forged job or event** | Worker trusts `approved=true` message without verification | Control publishers, decision sources, job data, signatures/trust checks where needed |
| **Policy service timeout** | API defaults to allow or skips approval step | Fail secure, accept only valid decisions; errors grant no new access |
| **Expired approval** | Worker processes stale approval even after target or role changed | Re-verify state, version, validity, and revocation policy at execution |
| **Race condition** | Concurrent state updates; duplicate or out-of-order grants | Conditional transitions, concurrency control, idempotency |
| **Shared accounts** | Unclear who requested/approved; one person controls both steps | Individual identities, authentication, avoid shared accounts, principal-level audit |
| **Uncontrolled emergency exceptions** | Admins take shortcuts to create rights and leave them active | Time-bound break-glass, monitoring, post-hoc review, and revocation |

Do not inspect only the happy path. The workflow **attack surface** includes APIs to create, edit, approve, cancel, and revoke; decision storage tables; queues; workers; direct IAM rights; ops consoles; and failure paths. Threat modeling must trace all these paths to spot where one party can control multiple steps or alter content mid-flow.

## 6. Designing a verifiable SoD enforcement point

For a privilege-granting action, conditions can be expressed as:

```text
can_approve(request, approver) =
    request.state == PENDING_APPROVAL
    AND approver.authenticated == true
    AND approver.has_permission('approve', request.resource, request.tenant)
    AND approver.human_identity != request.creator.human_identity
    AND no_defined_conflict(approver, request.beneficiary, request.context)
    AND request.version == version_displayed_and_confirmed
    AND request.not_expired

can_apply(request, approval) =
    approval.accepted == true
    AND approval.request_id == request.id
    AND approval.request_version == request.version
    AND approval.scope == request.scope
    AND request.state == APPROVED
    AND policy_still_allows_execution_under_defined_rules
```

This is a **condition model**, not a universal SoD rule set for every organization. Some workflows require proposer ≠ approver; others require executor ≠ approver; others require two signatures from independent departments. Mandatory conditions must derive from the **threat model, assets, and business policy**.

### Pseudocode: accepting a decision on a specific version

The following pseudocode illustrates only the guard enforcement point. Helpers like `conditional_update` represent conditional transactional operations provided by storage and must be implemented and tested on the actual stack.

```python
def approve_request(actor, request_id, expected_version, repository, policy):
    if actor is None or not actor.verified:
        raise Unauthorized()

    req = repository.get(request_id)
    if req is None:
        raise NotFound()

    # Do not trust client-supplied role/tenant as a basis for authorization.
    decision = policy.can_approve(
        principal=actor.id,
        action='access-request:approve',
        resource=req.resource_id,
        tenant=req.tenant_id,
    )
    if decision != 'ALLOW':
        # Includes DENY, error, timeout, or indeterminate state.
        raise ApprovalNotAccepted()

    if actor.human_identity_id == req.creator_human_identity_id:
        raise ConflictOfDuties()
    if policy.has_conflict(actor, req.beneficiary_id, req.context):
        raise ConflictOfDuties()
    if req.state != 'PENDING_APPROVAL' or req.is_expired:
        raise InvalidRequestState()
    if req.version != expected_version:
        raise StaleRequest()

    # Persist approval bound strictly to request + version + scope.
    # Operation must be atomic, succeeding only if version/state remain unchanged.
    updated = repository.conditional_update(
        request_id=req.id,
        expected_state='PENDING_APPROVAL',
        expected_version=expected_version,
        new_state='APPROVED',
        approved_by=actor.id,
        approved_scope=req.scope,
    )
    if not updated:
        raise ConcurrentModification()

    return {'request_id': req.id, 'status': 'APPROVED'}
```

In production systems, the policy engine may throw exceptions; handle all relevant errors by **rejecting** the approval while returning an appropriate operational error. Ensure the approval binds to **the exact content the approver viewed**, not just a version integer if versions could be mutated improperly. When approval state lives in a DB and jobs go on a queue, use reliable event emission such as transactional outbox or equivalent to prevent lost or duplicated events.

### Workers must never trust solely an `approved` flag

The IAM worker should receive a request identifier and **re-read the decision from the authoritative store**, verifying state, scope, validity, anti-replay, and idempotent execution. A message like `{'approved': true, 'role': 'admin'}` produced by a client or untrusted producer is not sufficient proof to grant privileges. The worker's service account should likewise hold only IAM privileges required on exact resources, avoiding a business-data approval worker able to rewrite organization-wide policies.

## 7. When two conditions appear satisfied yet lack real independence

### Two approvals from the same person

One person holds two accounts or can delegate to another account they control. When policy requires two distinct people, checking `approver1.account_id != approver2.account_id` **is not enough**. Evaluate human identity, reporting lines, delegation, and whether one principal controls both steps.

### Two distinct people sharing a conflict of interest

Someone approves for a close subordinate or for their own recipient account via another channel. Depending on policy, beneficiaries must also be excluded from the approver pool. SoD does not eliminate every collusion risk; high-risk actions may need cross-department approval, execution limits, auditing, and independent reconciliation.

### Right person, wrong action or target

An approver authorized to approve **reading** project A data has their decision applied to **deleting** project B data. Authorization must bind to `action`, `resource`, `tenant`, `scope`, and reviewed content. A matching role name does not prove a specific operation is allowed.

### Right decision, wrong timing

An approval was once valid, yet expired, the approver's role was revoked, or the request was cancelled. When a job processes late, rules for stale approvals must be explicit. Sensitive actions may require re-verifying state and active validity immediately prior to execution.

### Right workflow, yet a bypass path exists

The approval API is protected, yet operators can call IAM directly or set status to `APPROVED` in the DB; the workflow is bypassed. Enforce SoD on the **final execution path**, separate machine identities, and govern direct administrative privileges. Auditing helps detect violations, while preventive controls are still needed at key boundaries.

## 8. Combining SoD with secure defaults, least privilege, and defense in depth

Effective SoD relies on surrounding secure design principles:

| Principle | How it supports SoD | What can go wrong if missing |
| --- | --- | --- |
| **Least privilege** | Requesters, approvers, executors, and auditors hold only needed rights | Approver can also directly execute/provision privileges |
| **Secure defaults / default deny** | New requests start `PENDING`, granting nothing; no valid decision means deny | Unconfigured/unapproved requests treated as permitted |
| **Fail secure** | Policy timeout or indeterminate decision grants no privileges | Dependency failure bypasses approval step |
| **Defense in depth** | Guards across API, worker, IAM, admin, and audit reinforce each other | One bypass defeats the entire workflow |
| **Attack surface reduction** | Limit direct-action APIs, status-update rights, and out-of-band IAM rights | Attacker finds a shorter path to provision privileges |
| **Threat modeling** | Assess roles, assets, trust boundaries, failure modes, and collusion | Only happy-path diagram tested; background jobs and machine rights missed |

Crucially, **SoD governs the decision process**, while least privilege bounds **each principal's capabilities**. A workflow with two people where the worker can still edit any IAM policy fails to contain blast radius. Conversely, a system with tightly scoped roles that lets one person create and approve the same transaction still suffers a conflict of duties.

## 9. Assessing SoD via threat modeling

Architecture teams can run a concise seven-step review:

1. **Identify high-risk assets and actions.** E.g., payment approvals, customer data access grants, bulk deletions, key changes, or production deployments.
2. **List real roles and principals.** Proposers, approvers, beneficiaries, execution services, auditors, emergency accounts; map identity links and delegations.
3. **Map flows and boundaries.** Include create/edit/approve APIs, DBs, queues, workers, target IAM/systems, and direct administrative paths.
4. **Write combination rules.** Which conditions are required together, which combinations are forbidden per transaction, which roles conflict statically, and when cross-team approval is needed.
5. **Check edits and failures.** Can payloads change post-approval? How are timeouts, stale caches, worker retries, forged messages, and revoked rights handled?
6. **Inspect machine permissions and bypass paths.** Who can edit approvals directly, assign roles, alter configs, or run high-privilege workers?
7. **Document evidence, residual risks, and owners.** Maintain negative tests, audits, failure drills, revocation plans, and policy review dates.

### Threat – control – evidence table

| Scenario | Consequence | Design control | Required evidence |
| --- | --- | --- | --- |
| Authorized approver approves own request | Uncontrolled privilege grant | Dynamic SoD using human identity and request | Second account of same person is still blocked |
| Different person lacking tenant approval scope | Out-of-scope approval | Enforce role, action, resource, and tenant | Tenant B user cannot approve tenant A data request |
| Payload changed after approval | Grants broader access than reviewed | Version/digest-bound approval; edits require re-approval | Post-approval scope edit cannot execute old approval |
| Worker receives forged or replayed message | Unapproved or duplicate privilege grant | Verify decision source, idempotency, and durable state | `approved=true` message without valid decision is rejected |
| Policy engine times out or fails to load rules | Control step accidentally skipped | Default deny, fail secure | No IAM change on policy timeout |
| Operator edits IAM directly | Workflow bypassed and trail lost | Separate admin rights, limit direct actions, risk-based audit/approval | Business identities cannot edit IAM out of scope; exceptions controlled |

## 10. Negative tests proving both conditions hold together

To avoid testing only the happy path, deliberately exercise **A true, B false** and **A false, B true**, along with additional binding constraints:

| Case | Expected outcome |
| --- | --- |
| Authorized approver who is also the request creator | Rejected; stays pending; no new privileges granted |
| Different person from creator who lacks approver role | Rejected; no valid approval recorded |
| Approver authorized in tenant A for a request in tenant B | Rejected due to scope mismatch |
| Proposer uses a secondary account they control to self-approve | Rejected when policy requires two distinct people |
| Approver with right role and independence, valid/unchanged request | Can transition to approved and execute exact scope |
| Creator alters scope or beneficiary after approval | Old approval does not apply; new version requires re-approval |
| Policy service disconnects during approval | Approval rejected, no provisioning job enqueued |
| Two competing approval requests with stale version | Valid state transition happens once; no duplicate provisioning |
| Worker receives forged message, expired approval, or revoked approval | Does not grant access based on untrusted flags |
| Regular staff calls API or IAM directly to bypass approval | Rejected; zero actual privilege change |

### Behavioral test scenarios

```text
Given: A creates request R asking to read customer data.
And: A also holds a valid approver role.
When: A attempts to approve R.
Then: API rejects due to conflict of duties.
And: R does not transition to APPROVED and IAM remains unchanged.

Given: B differs from A but lacks approval rights on R's resource.
When: B attempts to approve R.
Then: API rejects, recording no valid decision.

Given: C holds scoped approval rights and is independent of A.
And: C approved version 3 of R.
When: R's permission content changes to version 4 before the worker runs.
Then: Worker does not grant privileges using version 3's approval.

Given: Authorization checking service is unresponsive.
When: An approval request arrives at the API.
Then: No new privileges are created, even after retries or background jobs.
```

**Verifying actual side effects** is mandatory. An API might return an error while having already written `APPROVED`, pushed a job onto the queue, or updated IAM before failing. Tests must inspect workflow state, permission lists, audit logs, and queues to confirm ineligible requests produce **zero privilege-granting effects**.

## 11. Handling exceptions and operating when approvers are scarce

In small teams or incidents, two fully eligible people may not be immediately available. The answer is not automatically disabling SoD or granting approval rights to the proposer. Design **scoped delegation** to another authorized person, escalation paths, cross-team approvals, or pre-approved emergency mechanisms commensurate with risk.

For emergency operations (*break-glass*), policy must define who can activate it, justification, scope, duration, monitoring, notifications, independent post-hoc review, and subsequent privilege revocation. If a case bypasses standard approval, that exception must be a **deliberate, accountable workflow**, not a `catch` block triggered when a timeout occurs.

### Meaningful operational metrics

- Count of requests rejected for conflict of duties, wrong role, or wrong tenant.
- Count of expired approvals, re-approvals caused by version changes, and failed provisioning runs.
- Frequency of emergency access usage and how long emergency rights remain active.
- Approval/rejection decisions tied to real humans, request versions, scopes, and timestamps.
- Actual IAM privileges lacking a valid decision source, requiring reconciliation and remediation.

Metrics help detect drift and support investigations. Protect logs from unauthorized edits and avoid recording unnecessary secrets, tokens, or customer data. Auditing **does not replace** preventive controls blocking privilege grants before execution.

## 12. Lab exercise: production release approval

**Context:** A team builds an application deployment system with two checks: (A) the approver has the `release-approver` role, and (B) the approver differs from the request creator. The deployment pipeline has permission to update production. Once approved, the workflow dispatches a job to a runner. The creator can modify the commit SHA or environment name in the request.

Complete five tasks:

1. Explain why checking only A or only B is insufficient.
2. Add conditions so approval is valid only for the **exact commit, environment, request version, and expiration**.
3. Identify trust boundaries among client, API, workflow store, queue, and runner, plus least privileges for the runner identity.
4. List at least four ways someone could bypass SoD, including secondary accounts, post-approval payload edits, direct pipeline calls, and forged messages.
5. Write three negative tests, including one verifying deployment state **remains unchanged** after an ineligible approval request.

**Solution hints:** A and B must be verified together, plus checking approver authority on the specific project/environment; request must be pending, commit SHA and environment must match approved content; approval must be unexpired; no uncontrolled direct deploy access for the proposer. Any change to SHA or environment must return the request to pending re-approval. The runner uses an identity permitted only to deploy the exact application/environment, verifies decisions from a trusted source, and prevents duplicate job runs. Negative tests: user with approver role self-approving own request is rejected; another user lacking project rights cannot approve; changing SHA post-approval blocks deployment. Actual state verification must confirm zero new releases were deployed on blocked branches.

## 13. Separation of duties review checklist

- [ ] Identified assets and high-risk operations requiring separation of proposer, approver, executor, or reconciler.
- [ ] Policy explicitly states authority **AND** independence conditions plus scope, tenant, beneficiary, state, and expiration constraints.
- [ ] Independence rules rely on real identities and trusted delegation links; not merely comparing two account names.
- [ ] Static SoD and dynamic SoD applied appropriately; one person never completes conflicting steps on the same transaction.
- [ ] Decisions bind to exact version/content; editing permissions, targets, environments, or payloads invalidates linked approvals.
- [ ] No direct path via admin APIs, DB, queues, runners, or IAM allows bypassing the workflow.
- [ ] Workers execute only valid, scope-bound decisions; machine privileges are least-privilege and duplicate messages handled safely.
- [ ] Timeouts, missing policies, indeterminate states, and dependency failures never produce approvals or new privileges.
- [ ] Tests cover A true/B false, A false/B true, post-approval edits, wrong tenant, worker errors, and bypass paths.
- [ ] Audits capture real person, action, version, content, outcome, and timestamp; actual privileges are reconciled.
- [ ] Emergency exceptions have approved mechanisms, time limits, monitoring, and independent post-hoc review.

## Conclusion

In **separation of duties**, "the approver has authority" and "the approver is independent of the proposer" are both necessary, yet **neither condition standing alone suffices to protect a sensitive transaction**. They must be checked simultaneously against the exact principal, operation, resource, and request version; meanwhile, the system must block post-approval edits, bypass execution paths, authorization failures, and machine privilege abuse. Combining least privilege, secure defaults, fail-secure behavior, defense in depth, and negative testing ensures that an approval that merely looks valid in the UI only becomes real action when **every mandatory condition** is proven.
