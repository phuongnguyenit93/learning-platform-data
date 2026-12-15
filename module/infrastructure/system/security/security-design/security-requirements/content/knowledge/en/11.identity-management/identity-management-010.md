# Separation of duties

## 1. What risk does separation of duties solve?

**Separation of duties (SoD)** is the principle of dividing sensitive actions among independent subjects so that no single subject can unilaterally complete an entire high-risk chain of actions.

In identity management, the question is not only "who has which permission?", but also:

- Does one person simultaneously hold conflicting permissions?
- Can a request initiator self-approve via another account?
- Can a permission administrator grant privileges to themselves and immediately use them?
- Can the actor performing an action edit or delete the audit evidence?

For example, a system allows employees to request production admin privileges. If that same employee can approve the request, self-grant privileges, use those privileges, and delete grant history, controls exist only on paper.

A good security requirement must clearly state **conflicting duties, applicable scope, independence criteria, enforcement points, and verification evidence**. Saying "the system must support SoD" is insufficient for design or acceptance.

This lesson focuses on turning identity and access risks into concrete SoD requirements. Timing thresholds and figures below illustrate a hypothetical system and must be selected per actual risk.

## 2. Distinguishing SoD from related principles

| Principle | Primary question | Example |
|---|---|---|
| Least privilege | What minimum permissions does a subject need to work? | Support staff view only needed info, receiving no admin rights |
| Separation of duties | Which permissions or actions must not concentrate in one subject? | Someone requesting prod privileges cannot approve that same request |
| Dual control | Which actions require independent participation of multiple subjects? | Special privilege grants require requester plus a different approver |
| Need to know | Which data does a subject need for a specific duty? | Approver sees request rationale and scope, not authentication secrets |

Principles complement rather than replace one another. Someone with few permissions may still hold the exact two conflicting permissions. Conversely, two separate accounts do not create two independent subjects if the same person controls both.

SoD also does not guarantee protection against every case of collusion. When two people could collude, evaluate supplementary detection, independent monitoring, transaction limits, and post-event audits.

## 3. Forms of separation of duties

### 3.1. Static separation of duties: prohibiting permission combinations

**Static separation of duties** enforces constraints when assigning roles or permissions. One subject must not simultaneously hold a conflicting permission combination within a defined scope.

Example:

> Within the same tenant, a human identity must not simultaneously hold production grant-policy admin rights and authority to approve changes to that policy.

Checks must examine effective permissions, including direct permissions, group-derived permissions, inherited roles, and active delegations. Checking only direct role names can miss conflicts.

Define what scope means. Maker and approver roles across two different tenants may coexist if the risk model allows; the same two roles within one tenant may be prohibited.

### 3.2. Dynamic separation of duties: restricting used permissions

**Dynamic separation of duties** lets an eligible subject hold multiple roles while restricting their activation or use within a context.

Two cases must be distinguished:

- **Session-based:** conflicting roles cannot be active together in one session.
- **Business-object-based:** one person may act as maker on request A and approver on request B, but never both on the same request.

Forbidding simultaneous activation of two roles in one session **does not automatically** prevent self-approval. A user can still open another session. If the goal is preventing self-approval of a request, policy must inspect that request's history and state across all sessions.

### 3.3. Action-history separation of duties

Some constraints depend on actions already taken, not merely current permissions.

Example:

> Whoever initiated request R must not approve R, even after switching roles, re-logging in, or switching to another account linked to the same human identity.

Therefore, when an initiator transfers departments, revoking old roles must not erase historical records needed for SoD decisions.

### 3.4. Preventive controls vs. detective controls

Preventive controls block an action before it takes effect. Detective controls uncover violating permission combinations or action chains for remediation.

If the risk requires preventing self-granted privileges, a violation report the next day is not equivalent to blocking the grant. Reporting remains useful for spotting config drift or out-of-band paths.

A specification must clarify which controls must block directly and which provide supplemental monitoring only.

## 4. Identifying independent subjects in the identity model

### 4.1. Accounts differ from person identities

One human may hold an employee account, an admin account, and a temporary support account. SoD must choose the right identification level.

| Identifier | Role in decision |
|---|---|
| Account ID | Account authenticating or performing the action |
| Person identity ID | Stable human identifier correlating linked accounts |
| Service identity ID | Workload or service account identifier |
| Delegator identity | Principal granting or delegating authority |
| Effective actor | Actual principal to whom the action is attributed per defined model |

For instance, if `employee-17` and `admin-42` belong to the same person identity, the user must not use `admin-42` to approve a request created by `employee-17`.

Never rely solely on comparing display names or email addresses: they can change and do not necessarily represent one unique person. Account-to-person identity mappings require trusted sources, change history, and controlled edit privileges.

If the system cannot resolve person identity in a privileged flow mandating SoD, reject or route to an approved handling workflow. Never treat "unknown whether same person" as proof of independence.

### 4.2. Service accounts are not independent approvers by default

An automated provisioning service may execute an approval outcome without constituting a second human approver. Distinguish:

- The person accountable for initiating the request.
- The person with authority to approve.
- The workload executing the grant based on a valid decision.

A bot auto-approving every request from the bot's owner does not satisfy independent approval merely because the bot has its own account ID.

If a workflow permits policy-based auto-approval, specify it as a distinct decision type: automation conditions, policy administrator, applicability bounds, and evaluation evidence. Never record that decision as two-person involvement.

### 4.3. Delegation must not obscure the subject

Someone must not bypass self-approval constraints by delegating to another account they still control.

Requirements must define how delegates, delegators, and relevant control relationships are evaluated. Do not assume everyone in the same team lacks independence; managerial or organizational independence levels must derive from business risk.

## 5. Building a conflicting-duties matrix

Start from high-impact assets and actions, then identify combinations that could enable abuse.

Example for a privilege management system:

| Duty A | Duty B | Conflict scope | Constraint |
|---|---|---|---|
| Initiate privileged request | Approve request | Same request and same person identity | Must not be performed by same person |
| Author grant policy | Approve policy version | Same version | Author must not self-approve |
| Administer production grants | Administer policy-change approval mechanisms | Same production tenant | Prohibited combination if chosen by design |
| Execute privilege grant | Edit or delete grant audit logs | Same evidence domain | Separate execution privilege from audit storage admin |
| Request temporary access | Extend that exact request | Same grant | Extensions require independent policy-compliant approval |

The matrix needs a business owner and a policy owner. Do not mechanically put every role pair onto the conflict list; that complicates operations without necessarily reducing real risk.

For each row, answer:

1. Is the conflict evaluated on held permissions or executed actions?
2. Does the constraint apply per tenant, project, environment, or transaction?
3. How are group-derived, inherited, and delegated permissions calculated?
4. Which action is blocked, and at what moment?
5. How are missing data or unreachable check services handled?
6. Who may grant exceptions, with what evidence and expiration?

## 6. Turning principles into measurable security requirements

An SoD requirement should follow this structure:

> Within scope S, before action A takes effect, the system must evaluate constraint C over subjects and data D. If violated or lacking sufficient data to decide, the system must handle per F and record evidence E.

### 6.1. Preventing self-approval

**SOD-01 — Independent approval**

> Before transitioning a privileged request to `APPROVED`, the system must verify that the approver's person identity differs from the initiator's person identity. This constraint applies across accounts and sessions. When either person identity cannot be resolved, the request must not transition to `APPROVED`.

Acceptance criteria:

- Same account: reject.
- Two accounts belonging to same person: reject.
- Two different people, approver lacks authority in tenant: reject.
- Two different people, sufficient authority, request still valid: permit evaluating remaining conditions.

Two people being different is a necessary condition, not the entirety of grant conditions.

### 6.2. Preventing conflicts when changing entitlements

**SOD-02 — Effective-permission checks**

> Before an entitlement assignment change takes effect, the system must check prohibited combinations across the post-change effective permission set, covering direct grants, group memberships, inheritance, and active delegations within the same scope.

This condition must apply to both membership changes and role definition edits. Checking only when assigning a role to a user still lets an admin add conflicting permissions to an already-assigned role.

### 6.3. Binding approvals to exact content

**SOD-03 — Version-bound approvals**

> Approval decisions must bind to the request version, receiving identity, resource scope, permission set, and approved duration. Modifying any field that expands or alters grant scope must invalidate prior approvals and require re-evaluation.

For example, approving one hour of read access cannot be used to grant one day of admin access.

### 6.4. Blocking grants from invalid decisions

**SOD-04 — State-checked execution**

> Provisioning services may execute only decisions bound to the exact valid, unrevoked, and unconsumed request and version per workflow rules. Execution marking must be idempotent and preserve invariants under concurrent requests.

Policy must also define the impact if the approver loses authority before grant execution. In this example: the system re-evaluates approver authority before executing; if no longer valid, return the request to a re-approval-required state.

### 6.5. Covering every entry path

**SOD-05 — Server-side enforcement**

> SoD constraints must be enforced at authoritative decision points before mutating state or effective permissions, covering web UIs, APIs, background jobs, bulk operations, and supported admin tools.

Hiding an "Approve" button in the UI fails this requirement. An admin endpoint skipping checks likewise creates a policy bypass.

## 7. Privileged request flow model

An illustrative flow:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Requester submits version
    SUBMITTED --> APPROVED: Independent and authorized approver
    SUBMITTED --> REJECTED: Disapproved
    APPROVED --> SUBMITTED: Content change requires re-approval
    APPROVED --> GRANTED: Rechecked and provisioned
    APPROVED --> EXPIRED: Expired before provisioning
    GRANTED --> REVOKED: Revoked or duration ended
```

States are design examples, not a mandatory schema. Invariants to preserve are:

- No valid `APPROVED` decision created by the initiating person identity.
- Granted permissions never exceed the approved version's contents.
- Replaying the same message never creates unintended extra grants.
- Two concurrent operations never drop a validation check.
- Every sensitive transition carries matching evidence.

### 7.1. Checks and updates must preserve consistency

The following pseudocode illustrates a decision point; it is not a complete implementation:

```text
approve(requestId, expectedVersion, authenticatedActor):
    begin consistent transaction
    request = load request with concurrency protection
    require request.state == SUBMITTED
    require request.version == expectedVersion

    approverPerson = resolveTrustedPerson(authenticatedActor)
    requesterPerson = request.originalRequesterPerson

    require approverPerson is known
    require requesterPerson is known
    require approverPerson != requesterPerson
    require currentApprovalAuthority(approverPerson, request.scope)
    require delegationPolicyAllows(authenticatedActor, request)

    bind approval to request.version and approved attributes
    update state to APPROVED with version check
    record durable audit event
    commit
```

`authenticatedActor` must be server-authenticated; never take arbitrary person identities from the request body.

When decisions span multiple services, a single local database transaction does not solve all race conditions. Designs need suitable mechanisms like policy versions, time-bound decision tokens, rechecks at grant gates, or an explicitly defined coordination protocol.

If caching permissions, specify acceptable staleness bounds and how sensitive decisions behave when data cannot be verified. Never describe a cache as always reflecting the latest state.

## 8. Governing SoD policies also requires controls

A system may enforce policies properly yet still fail if someone can easily edit the policy to exempt themselves from constraints.

Operations to include in the threat model:

- Adding or deleting a conflicting permission pair.
- Changing the tenant or environment scope where policy applies.
- Editing account-to-person-identity links.
- Creating groups, inherited roles, or delegations to route permissions around checks.
- Altering audit recording and storage mechanisms.
- Using platform privileges to edit data outside business APIs.

Governance requirements may include:

> Changes to production SoD policies must have versioning, author, independent approver, effective timestamp, and change history protected from routine business operators.

Platform, database, or identity provider admin rights can create bypasses above application-layer controls. Clearly define trust boundaries and which admin privileges sit inside or outside preventive controls. For admin paths that cannot be completely blocked, apply commensurate special privilege controls, monitoring, and post-hoc audits; never claim application SoD stops every infrastructure admin.

## 9. Exceptions and break-glass

Some incidents require emergency access when regular approvers are unavailable. Exceptions must be specified as a separate workflow.

An exception record should capture:

| Component | Content to define |
|---|---|
| Activation conditions | Incident type and reason normal workflow is unusable |
| Eligible subjects | Identities permitted to propose or activate |
| Scope | Minimal resources and permissions opened |
| Duration | Expiration timestamp and revocation mechanism |
| Evidence | Event, activator, rationale, related grants |
| Notification | Independent group receiving alerts |
| Post-event review | Who reviews and within what timeframe |

Example requirement for a hypothetical system:

> Emergency grants must expire after at most 30 minutes, alert an independent monitoring group within 60 seconds, and be reviewed by someone uninvolved in activation within one business day.

Compare these numbers against operational capability. An expiration row in a database is insufficient if issued credentials or sessions stay accepted; designs must define how related access mechanisms are bounded or revoked.

If an exception permits self-activation, clearly tag the event as break-glass. Never log it as a routine two-person approval. Post-event review does not transform prior unilateral action into preventive dual control.

Avoid permanent individual exceptions lacking review mechanisms. Exception policies also need owners, expiration dates, and termination conditions.

## 10. Logging and verification evidence

To explain an SoD decision, evidence must correlate request, version, subjects, policy, and outcome.

Illustrative fields:

```yaml
eventType: PRIVILEGED_REQUEST_APPROVAL_DENIED
requestId: req-731
requestVersion: 3
tenantId: tenant-a
actorAccountId: admin-42
actorPersonId: person-17
requesterPersonId: person-17
policyId: SOD-SELF-APPROVAL
policyVersion: 5
decision: DENY
reasonCode: SAME_PERSON
correlationId: flow-915
```

Real events also need reliable timestamps and appropriate origin details. Never log passwords, access tokens, secret keys, or unnecessary sensitive business data.

Logs must have access controls and retention per policy. Business actors must not hold arbitrary rights to edit or delete evidence of their own actions.

When emitting events to external log systems, define how durable evidence is guaranteed. If a workflow mandates evidence yet durable logging fails, the action must fail or enter a specified handling state rather than silently dropping logs.

Human identifiers inside logs are also data requiring protection. Restrict viewers, usage purpose, and retention rather than hoarding everything "just in case."

## 11. Test criteria and acceptance evidence

Scenarios below are inputs to verify requirements during implementation; they do not substitute for risk analysis.

| Scenario | Expected outcome | Evidence to observe |
|---|---|---|
| Initiator self-approves via same account | Reject | State unchanged, reason `SAME_PERSON` |
| Initiator uses their other admin account | Reject | Cross-checked same person identity |
| Different approver in wrong tenant | Reject | Scoped authority verification |
| Conflicting permission from group membership | Block violating change | Effective permissions include groups |
| Role edited to add conflicting permission | Block per policy or disallow effective change | Impact assessment on current role holders |
| Open second session to approve created request | Reject | Request-bound constraint across sessions |
| Change scope after approval | Old approval unusable | Version and attributes bound |
| Two concurrent approve requests | State transitions intact | Version control and concurrency outcomes |
| Replay provisioning message | No extra out-of-policy grants | Idempotency execution trail |
| Person identity unresolvable | Disallow privileged approval | Clear reason, missing data never treated as independence |
| Provisioning service receives revoked decision | Do not grant permissions | Validity check at execution time |
| Break-glass reaches expiration | Permissions and access means processed per spec | Revocation or expiration evidence |
| Grant executor tries deleting grant logs | Blocked per designed privilege boundary | Independent evidence storage privileges |

A test passing solely through the UI does not prove APIs and background jobs are covered. Verify across all entry paths capable of producing the same security effect.

For permission or policy changes, require both pre-effect checks and subsequent drift detection. If existing conflicting permissions are uncovered, specs must define isolation, revocation, or remediation handling rather than creating reports and leaving them unaddressed.

## 12. Traceability from risks to requirements

A concise traceability chain prevents purely formal requirements:

| Risk | Requirement | Enforcement point | Evidence |
|---|---|---|---|
| Employee self-escalates via two accounts | SOD-01 | Approval state transition | Same-person-identity test, decision logs |
| Edits memberships to accumulate conflicts | SOD-02 | Effective entitlement change | Group and inheritance tests |
| Reuses old approval for broader grant | SOD-03 | Approval and grant execution | Version mismatch, actual granted content |
| Re-runs consumed or revoked decision | SOD-04 | Provisioning service | Idempotency outcome, validity checks |
| Bypasses UI to call API directly | SOD-05 | Server-side decision points | API, bulk, and background job tests |

When evaluating an SoD requirement, verify whether it clearly identifies **who cannot do what with whom, on which object, when, via which path, and how the system proves it**.

SoD adds value when independence is accurately modeled in the identity layer, constraints execute where effects take hold, and evidence suffices for verification. Splitting role names or adding an "Approve" step to a workflow is merely the starting point.
