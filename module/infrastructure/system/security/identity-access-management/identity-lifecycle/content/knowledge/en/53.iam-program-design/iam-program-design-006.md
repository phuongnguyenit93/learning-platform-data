# Defining Approvals in IAM Program Design

In an **Identity and Access Management (IAM)** program, verifying that someone is an employee and holds a valid account is not enough to grant them access to customer data, financial systems, or production environments. The organization must answer: **is this access genuinely needed for the job, who is authorized to approve it, what conditions apply, how long does it remain valid, and how do we verify that access was granted or revoked according to the decision?**

An **approval** is an accountable decision by an authorized subject regarding a request or change within governance scope. In IAM, approvals typically appear for access requests, privilege elevation, access extensions, policy exceptions, or ownership changes. Approvals must be bound to a **specific subject, scope, business justification, effective window, and audit evidence**.

This lesson belongs to the **IAM Program Design** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`, focusing on the **Joiner–Mover–Leaver (JML)** lifecycle and components including IdP, SSO, SCIM, RBAC/ABAC, service accounts, access reviews, auditing, and reducing residual access.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **approval** from identity verification, authentication, runtime authorization, provisioning, and access review.
2. Design an **approval matrix** for baseline permissions, role-based permissions, sensitive data, administrative privileges, temporary access, and non-human accounts.
3. Determine **who holds approval authority**, approval sequencing, delegation rules, expiration, and handling when no valid approver exists.
4. Apply **least privilege**, **Separation of Duties (SoD)**, eligibility checks, and access durations within an approval workflow.
5. Connect approval outcomes to provisioning via IdP/SCIM/API/PAM and **verify actual state in target systems**.
6. Handle approvals in Joiner, Mover, Leaver, emergencies, service access, contractor agreements, and requests modified while pending approval.
7. Build workflow states, data contracts, test suites, and effectiveness metrics.

## 2. What Is Approval and How Does It Differ from Other IAM Decisions?

**Approval** answers the question: *has an authorized subject consented to this specific access request or exception?* It is one part of access governance, yet **does not replace** policy checks or enforcement in target systems.

| Concept | Core Question | Example |
|---|---|---|
| **Identity proofing / verification** | Has the identity or relationship been reliably verified? | HR verifies employee records; partner management verifies contractor identity. |
| **Authentication** | Who is signing in and do they satisfy authentication requirements? | IdP verifies MFA and issues an SSO session. |
| **Eligibility check** | Is the subject eligible to be considered for this access? | Only employees in permitted units may request finance manager roles. |
| **Approval** | Which authorized party agreed to the specific request? | Application owner approves financial data read access for 30 days. |
| **Authorization** | Is this specific action currently allowed on this resource? | API checks role, tenant, and ABAC conditions before returning data. |
| **Provisioning** | Were account creation or entitlement grant/removal operations sent to and executed at the target? | SCIM assigns a group in SaaS; PAM grants a session-based admin role. |
| **Access review / certification** | Is existing access still needed and valid? | Owner recertifies access this quarter. |
| **Audit / reconciliation** | Can the decision and actual permission state be proven? | Record request, approver, reason, and entitlement state read back from SaaS. |

For example, a manager approving the `PROD_DB_ADMIN` role does not mean the employee immediately enters the database. IAM must still check policies, duration, SoD conflicts, strong authentication, and provision via the appropriate platform; the database or PAM must confirm the permission actually took effect.

Conversely, if a request was rejected yet the application owner manually adds the user to a local group, that is **out-of-band access** that must be caught during reconciliation. A sound IAM program controls both the **decision path** and the **execution path**.

## 3. Not Every Permission Needs Manual Approval

Approval design must balance **automating legitimate access** against **independent review for risky access**. Requiring someone to click approve for every permission creates bottlenecks and encourages rubber-stamping. Yet auto-approving special privileges solely because the requester holds an eligible title is equally dangerous.

A practical classification:

| Permission or Change Type | Typical Approval Pattern | Key Conditions |
|---|---|---|
| **Birthright / baseline** | Auto-grant under pre-approved policy | Valid identity, matching identity group, right effective time, minimal scope. |
| **Standard business role** | Auto or manager approval depending on risk | Job need exists, role is in catalog, assignment conditions match. |
| **Sensitive data access** | Data owner / app owner approval, optionally plus manager | Verify data scope, usage purpose, duration, and SoD. |
| **Production administrative access** | Privileged approval or PAM/JIT flow per policy | MFA, reason, ticket/incident, resource limits, short expiry, and session audit. |
| **Requests beyond standard roles** | Exception approval with risk owner | Compensating controls, accountable owner, and expiration date. |
| **Temporary access extension** | Re-approval based on current need | Do not auto-extend simply because prior approval existed. |
| **Permission change due to Mover** | Re-evaluate; new permissions may require approval | Revoke obsolete old permissions; check SoD on role transition. |
| **Leaver / contract expiration** | Mandatory revocation per lifecycle source | Do not wait for manager approval to disable expired access. |
| **Service / workload role** | Service owner and resource/security owner by risk | Based on `serviceId`, purpose, environment; do not borrow an engineer's personal identity. |

**Manual approval is not proof that an access grant is safe.** Auto-granting baseline access also does not mean lacking control: baseline policies must be approved at the **policy design level**, with versions, owners, and periodic checks.

### Policy Approval vs. Individual Request Approval

Distinguish two types of accountability:

1. **Policy-level approval:** process owners and security approve a rule, e.g., "active employees receive internal portal access."
2. **Request-level approval:** an authorized person evaluates a specific request, e.g., "employee B may export VN tenant data until 30/11."

Under an approved auto-grant policy, individual Joiners may not need someone clicking approve again. For sensitive privileges, each assignment may require an individual decision or an approved request within explicit boundaries.

## 4. Identifying Who Holds Approval Authority

Never assume **the direct manager is authorized to approve every resource**. Managers generally know whether an employee needs access for their job; application owners or data owners understand technical privileges and resource sensitivity.

| Accountability Role | What They Approve or Confirm | Limitations |
|---|---|---|
| **Requester** | Submits request, states reason, scope, and duration | Cannot self-approve their own request. |
| **Subject / beneficiary** | Person or workload that will receive access | May differ from requester; must be accurately identified to avoid mis-approval. |
| **Line manager / sponsor** | Business need, organizational relationship, project, or contract | Cannot substitute for data owner on sensitive data scopes. |
| **Application owner** | Roles and entitlements inside the application | Cannot override HR or security lifecycle states. |
| **Data owner** | Purpose, data classification, tenant, and access limits | Must hold authority over the requested data. |
| **Privileged access / security owner** | Privileges, SoD, security risk, and exceptions | Cannot arbitrarily bypass audit workflows or expirations. |
| **Service owner** | Ongoing need and access lifecycle of a workload | Must tie to an existing service/workload with a valid owner. |
| **IAM automation / IGA** | Enforces policy, orchestrates, and validates conditions | Cannot substitute for an authorized subject's decision when policy requires approval. |
| **Target application / PAM** | Executes permission changes and confirms outcomes | Technical response is not equivalent to business approval. |

### Resolving from Owner Role to Specific Approver

An approval policy should not merely say "manager approves"; it must define:

- **Authority source:** which system supplies manager, sponsor, data owner, or application owner?
- **Resolution rule:** for this identity and resource, who is the current authorized approver?
- **Conflict rule:** if the primary approver is the requester, beneficiary, or has a conflict of interest, whom does it route to?
- **Delegation rule:** is a delegate permitted to approve this access tier, and within what timeframe?
- **Fallback / escalation:** if the owner is absent, data is missing, or SLA is breached, to whom does it escalate?
- **Decision evidence:** which identity recorded the decision, with appropriate MFA/step-up, and when?

For example, a user requests read access to a dataset in tenant VN. The approver must be the **authorized owner of the dataset in tenant VN**, not just someone with a similar name in the directory or a random member of an admin group.

### Approval Authority Matrix

| Request | Automated Checks | First Approver | Additional Approver |
|---|---|---|---|
| Internal portal access | Employment active, valid scope | None if baseline policy is approved | None |
| Order-processing role | Role eligibility, account scope, SoD | Line manager | App owner if permissions exceed baseline |
| Read sensitive financial data | Data classification, tenant, expiry | Manager/sponsor confirms need | Data owner approves data scope |
| Production privilege elevation | Strong auth, change/ticket, expiry, SoD | Privileged owner or authorized on-call | Security/production owner per risk tier |
| Create production service principal | Service record, environment, owner | Service owner | Resource owner / security owner |
| Extend SoD exception | Conflicts, compensating controls, risk tier | Business process owner | Authority authorized to accept risk |

This is a reference pattern. Actual configuration must reflect the organization's accountability structure and resource classification; never assume a multi-approver flow is safe if all approvers share the same conflict of interest.

## 5. Conditions to Check Before and After Approval

Approvals must be anchored in the policy model; one person clicking yes **cannot legitimize a request that violates mandatory conditions**.

### Checks Before Submitting a Request

1. **Identity:** are `identityId`, identity type, source key, status, and validity window trustworthy?
2. **Purpose:** which task/incident/ticket requires access, and is the justification specific enough?
3. **Resource:** which system, tenant, environment, resource, and entitlement?
4. **Eligibility:** do RBAC/ABAC conditions and baseline rights allow this request?
5. **Risk:** does it involve privileges, sensitive data, cross-tenant impact, or SoD exceptions?
6. **Timeframe:** `startAt`, `endAt`, duration cap, renewal, and review schedule?
7. **Non-duplication:** is access already granted via another valid assignment or pending request?

If mandatory facts are missing, the system must request completion or route appropriately—never auto-approve using default values.

### Re-checking at Provisioning Time

Time between creating a request, an approver clicking approve, and SCIM/API execution can be long. During that interval, an employee might leave, transfer departments, or a resource might change owners. Therefore, **before provisioning**, re-verify:

- The relationship and identity status remain eligible;
- `securityHold` or blocking conditions have not appeared;
- Scope/tenant/entitlements still match the approved request;
- The approver and decision remain valid, unexpired, and unrevoked;
- Current policy version and SoD rules are not violated;
- The target account belongs to the exact approved subject.

**Approval applies only to the specified request.** If the requester edits a role from read-only to admin or changes tenant after approval, the prior decision must not apply to the modified content.

## 6. Designing Request Units and Data Contracts

An approval record must contain enough facts so an audit can answer: **who requested what, for whom, why, approved by whom, under which policy, valid for how long, and did the target execute it?**

| Field | Meaning |
|---|---|
| `requestId` and `requestVersion` | Stable identifier supporting deduplication and tracking post-approval edits. |
| `requesterIdentityId` | Person submitting the request; may differ from the beneficiary. |
| `subjectIdentityId` or `serviceId` | Identity/workload receiving permissions. |
| `sourceRef` | Authoritative source confirming lifecycle state or owner. |
| `systemId`, `tenantId`, `resourceScope` | Target system and specific resource boundary. |
| `requestedEntitlements` | Requested roles, permissions, or groups. |
| `reason`, `businessTicket` | Business justification and work reference. |
| `effectiveFrom`, `effectiveUntil` | Access usage window, distinct from the approval response deadline. |
| `policyId`, `policyVersion` | Policy determining approvers and validation rules. |
| `riskTier`, `sodResult` | Risk classification and conflict check status. |
| `approvalSteps` | Steps, approvers, delegated authority, decisions, and timestamps. |
| `decisionState` | Approval decision status, separate from provisioning status. |
| `provisioningState` | Execution outcome and readback state at the target system. |
| `correlationId`, `auditRefs` | Links request to JML events, actions, and evidence. |

Example structured request record:

~~~json
{
  "requestId": "ar-2048",
  "requestVersion": 3,
  "requesterIdentityId": "idn-1050",
  "subjectIdentityId": "idn-1050",
  "scope": {
    "systemId": "reporting",
    "tenantId": "VN",
    "environment": "production",
    "resourceScope": "finance-approved-reports"
  },
  "requestedEntitlements": ["FINANCE_REPORT_EXPORT"],
  "reason": "Export approved reports for reconciliation period",
  "businessTicket": "FIN-2048",
  "effectiveFrom": "2026-11-25T08:00:00+07:00",
  "effectiveUntil": "2026-12-01T18:00:00+07:00",
  "policyRef": {
    "id": "finance-report-elevated-access",
    "version": 5
  },
  "riskTier": "HIGH",
  "decisionState": "PENDING_APPROVAL",
  "provisioningState": "NOT_STARTED",
  "correlationId": "corr-10298"
}
~~~

This is an **illustrative schema**, not the interface of a specific IAM product. Separating `decisionState` and `provisioningState` prevents the misconception that "approved" means "access successfully provisioned."

### Approvals Must Lock the Approved Content

One control pattern is binding each decision to `requestId + requestVersion` and the **critical field set** (beneficiary, entitlements, system, tenant, scope, time window). If any field alters risk or request meaning, the system must increment the version and re-evaluate approvals per policy.

When permissions are added post-approval, do not simply overwrite a database row and reuse the old decision. Retain the original version or immutable logs for subsequent investigation.

## 7. Approval Workflow from Request to Access Confirmation

A workflow is more than two buttons, "Approve" and "Reject." It must capture business states, transition conditions, timeout handling, and post-approval fulfillment paths.

~~~mermaid
flowchart TD
    A["Submit request<br/>subject + scope + reason + expiry"] --> B["Validate identity, policy, SoD"]
    B --> C{"Eligible?"}
    C -- "No" --> D["Reject / request correction<br/>log reason"]
    C -- "Yes" --> E{"Preapproved birthright policy?"}
    E -- "Yes" --> H["Authorize assignment<br/>policy evidence"]
    E -- "No" --> F["Resolve approvers<br/>authority + independence"]
    F --> G{"All required decisions approved?"}
    G -- "Rejected / expired" --> D
    G -- "Pending" --> W["Remind / escalate<br/>no automatic grant"]
    W --> G
    G -- "Yes" --> H
    H --> I["Revalidate identity, scope, SoD<br/>and approval freshness"]
    I --> J{"Still valid?"}
    J -- "No" --> D
    J -- "Yes" --> K["Provision via IdP / SCIM / API / PAM"]
    K --> L["Read target state + reconcile"]
    L --> M{"Confirmed?"}
    M -- "No" --> N["Retry / incident / owner<br/>keep fulfillment open"]
    N --> L
    M -- "Yes" --> O["Record grant + expiry<br/>audit and review"]
~~~

In practice, a request stopped when **approval was granted yet provisioning conditions became invalid** should carry a status like `CANCELLED_STALE` or `BLOCKED_BY_POLICY`, rather than saying "the approver rejected it." What matters is distinguishing root causes and retaining evidence.

### Two Parallel State Machines

**Decision states:**

~~~text
DRAFT -> SUBMITTED -> PENDING_APPROVAL
                      |-> APPROVED
                      |-> REJECTED
                      |-> EXPIRED
                      |-> CANCELLED

APPROVED -> INVALIDATED (if facts or scope changed)
~~~

**Fulfillment states:**

~~~text
NOT_STARTED -> PLANNED -> DISPATCHED -> IN_PROGRESS
                                        |-> CONFIRMED
                                        |-> FAILED -> RETRYING
                                        |-> EXCEPTION

CONFIRMED -> EXPIRED / REVOKED (with target-system readback)
~~~

For instance, `APPROVED + FAILED` means an approval decision exists, yet provisioning encountered an error. `APPROVED + CONFIRMED` indicates access was granted with verification evidence. `EXPIRED` here must have distinct semantics for **approval response deadline** vs. **access grant expiration**, avoiding conflation into one ambiguous field.

## 8. Defining Approval Policies by Permission Type and Risk

An **approval policy** must decide:

- which requests are auto-granted under pre-approved roles/policies;
- which requests require approval;
- who holds authority for specific entitlement and resource types;
- how many steps, in what order, and reviewer independence rules;
- when requests expire or require re-approval;
- whether step-up authentication, tickets, training, device checks, or SoD checks apply;
- when permissions must automatically revoke, undergo review, or route to exceptions.

Illustrative YAML example:

~~~yaml
# Illustrative structure, not an executable schema for a specific IAM tool.
approvalPolicy:
  id: prod-privileged-access
  version: 5
  ownerTeam: InfrastructureSecurity
  appliesTo:
    identityTypes: [EMPLOYEE, CONTRACTOR]
    entitlementRiskTier: CRITICAL
    environments: [production]
  eligibility:
    requireActiveRelationship: true
    requireNoSecurityHold: true
    requireNamedIdentity: true
    requireBusinessTicket: true
    requireSodCheck: true
  approvalSteps:
    - id: business-need
      authority: LINE_MANAGER_OR_CONTRACT_SPONSOR
      allowSelfApproval: false
    - id: resource-risk
      authority: PRIVILEGED_RESOURCE_OWNER
      allowSelfApproval: false
      distinctFromPreviousApprover: true
  assignment:
    maxDuration: PT2H
    requireStepUpMfa: true
    useJustInTimeGrant: true
  decision:
    expiresIfNotCompletedWithin: PT24H
    invalidateOnSubjectOrScopeChange: true
    defaultOnMissingApprover: ESCALATE_WITHOUT_GRANT
  fulfillment:
    requireTargetReadback: true
    revokeOnExpiry: true
    alertOnFailure: true
  review:
    owner: InfrastructureSecurity
    cadence: P90D
~~~

Durations `PT2H`, `PT24H`, and `P90D` are examples illustrating duration syntax; real values must follow risk assessments. `distinctFromPreviousApprover` is an explicit policy constraint: if two independent approvers cannot be resolved, escalate rather than silently skipping a step.

### Consistency Between Policy and Execution Flows

The system must distinguish:

1. **Approval authorizes creating an assignment** within the approved timeframe and scope.
2. **Provisioning creates actual entitlements** via the appropriate connector.
3. **Runtime authorization** continues checking current conditions when the user acts.

An approved assignment does not override `securityHold=true`, a `TERMINATED` relationship, or ABAC blocking cross-tenant access. If the identity source changes post-approval, the decision must be re-evaluated.

## 9. Managing Separation of Duties (SoD) During Approvals

**Separation of Duties** prevents a subject from independently executing a full chain of conflicting actions or expanding their own privileges.

### Workflow SoD

Necessary checks:

- **Requestor–approver:** requesters cannot approve their own requests.
- **Beneficiary–approver:** access recipients cannot approve their own access, even when submitted by someone else.
- **Approver–fulfillment:** where workflows require independence, approvers cannot bypass the flow by granting permissions directly out-of-band.
- **Manager–resource owner:** two independent steps must not silently collapse into one person if policy requires two distinct approvers.
- **Delegation:** delegates must hold sufficient authority and not share conflicts with the original approver.

### SoD on Requested Entitlements

Even when two independent approvers agree, IAM must still check for **conflicting permissions**:

| SoD Type | Example | Check Point |
|---|---|---|
| **Static SoD** | Prohibit the same person from holding `EXPENSE_APPROVER` and `PAYMENT_EXECUTOR` if banned by policy. | When creating assignments and during Mover. |
| **Dynamic SoD** | Expense claim creator cannot approve that exact claim. | Application/API when processing transactions. |
| **Workflow SoD** | Requesters cannot review and self-grant their own access. | Approval workflow and provisioning system. |
| **Privileged SoD** | Prohibit IAM admins from granting themselves production privileges without independent control. | IAM, PAM, cloud authorization, and auditing. |

**A valid approval must never override mandatory SoD.** SoD exceptions, if permitted by the organization, require a risk owner, evidence of compensating controls, an expiration date, and dedicated approval. Not every SoD violation can be approved.

## 10. Approvals in Joiner–Mover–Leaver

### 10.1. Joiner — Separating Baseline Access from Sensitive Privileges

An `EMPLOYMENT_STARTED` event from HRIS may cause IAM to:

1. Verify identity, relationship state, and effective timestamp.
2. Prepare IdP accounts and applications in account scope.
3. Grant **birthright** access per approved policy.
4. Generate approval requests for special roles if the new hire genuinely needs them.
5. Provision after approval and re-check conditions at execution time.
6. Reconcile groups/entitlements at targets and report actual status.

For example, a new Finance employee is permitted internal portal access under a baseline role, whereas `PAYMENT_EXECUTOR` requires independent approval from the manager and payment system owner. An HRIS record with `department=Finance` does not automatically prove the person needs payment execution rights.

### 10.2. Mover — Old Access Must Be Reviewed and Revoked

When a user switches job roles, IAM recalculates expected roles from authoritative sources and active approvals:

~~~text
desiredRoles = evaluateCurrentIdentityAttributesAndValidApprovals()
actualRoles  = observeAssignedRolesAtTargets()

rolesToRevoke = actualRoles - desiredRoles
rolesToGrant  = desiredRoles - actualRoles

revokeObsoleteAndConflictingRoles()
verifyHighRiskRevocations()
requestApprovalForNewSensitiveRoles()
revalidateEligibilityAndSoD()
provisionApprovedRoles()
reconcileActualAccess()
~~~

This pseudocode illustrates principles; in practice, account for **scope, assignment provenance, and entitlements granted by multiple roles**. Never remove a permission that still has another valid grant basis; nor retain ungrounded direct grants simply because the role catalog does not manage them.

**Revoking invalid permissions does not wait for a new approver's consent.** Approval applies to granting or extending valid access. If policy dictates old access must end after Mover, revocation must execute per effective timing and SoD, with target-system evidence.

For example, moving from `EXPENSE_APPROVER` to `PAYMENT_EXECUTOR`: ensure old approval rights are removed or blocked by designed safeguards before new payment execution rights become active. Avoid an overlap window holding both conflicting rights due to slow approver responses.

### 10.3. Leaver — Never Use Approval as a Gate to Block Access

When HRIS/VMS confirms a relationship has ended, IAM must enforce termination policy at the effective time:

- lock or disable sign-in in the IdP and related systems;
- remove roles, groups, and entitlements in applications via SCIM/API or evidenced workflows;
- handle sessions, tokens, API keys, and local accounts per technical capabilities;
- reconcile actual state at each target and remediate drift.

**Leaver does not wait for a manager to click "Approve revoke"** when the relationship has expired per authoritative sources and policies. Waiting for approval to revoke is a direct cause of **residual access**.

If record-retention obligations apply, separate **access revocation** from **data or account deletion**. Retention/deletion decisions may require separate regulatory approvals, but must never delay mandatory access blocking.

### 10.4. Rehires and Account Restoration

When a former employee is rehired, prior approvals may have expired or become inappropriate. Verify the new relationship, current policies, and current owners. **Never auto-reactivate all old sensitive roles** merely because historical accounts or internal identities still exist.

## 11. Approvals for Service Accounts and Workloads

Non-human accounts require a different decision model than personal access. The operator creating a service principal **is not automatically the long-term business owner** of those permissions.

When approving permissions for a service account/workload, require at least:

| Fact | Reason |
|---|---|
| `serviceId` / `workloadId` | Identify the actual workload using the permissions. |
| `businessOwner` / `technicalOwner` | Assign owners accountable for need and operations. |
| `environment`, `resourceScope` | Prevent using dev roles in production or accessing unnecessary systems. |
| `purpose` and deployment reference | Prove technical justification; avoid "catch-all" roles. |
| `credentialType` | Evaluate workload federation, certificates, keys, and rotation policies. |
| `duration` / `reviewAt` | Expiration or review cadence, especially for long-lived privileges. |
| `riskTier` and `approvers` | Determine resource owner, service owner, and security owner as needed. |

For example, a nightly reporting robot needs read access to one approved dataset. The **service owner** confirms the job still exists, the **data owner** confirms the data scope, and policy provisions only minimal read access for the production workload identity.

If the engineer listed as owner leaves, HRIS emits Leaver for their personal rights. Create an **owner transfer and credential review** task rather than auto-deleting the workload while the service still runs. Once the service catalog confirms the workload is retired, associated permissions must be revoked per the service lifecycle.

## 12. Contractors, Partners, and Time-Bound Access

A sponsor can confirm a contractor needs project access, yet lacks authority to approve all data inside an application. Therefore, distinguish:

- **Sponsor approval:** project need, organizational accountability, contract end date.
- **Resource approval:** permissions on specific datasets/applications and tenant scope.
- **Security approval:** policies for external access or high-risk permissions.

Contractor approvals should set `effectiveUntil` no later than the verified relationship end timestamp (barring separately governed exception policies). When a contract ends early or changes scope, permissions are re-evaluated and revoked per lifecycle events without waiting for the original request's end date.

**Contract extension does not auto-extend all sensitive privileges.** Policy may require the sponsor and resource owners to recertify, especially if work scope changed.

## 13. Emergency Access Workflows and Break-Glass

Some production incidents require rapid access. Approval design must include a **pre-governed emergency path** rather than letting staff pick "emergency" to bypass all controls.

A sample workflow:

1. Incident or emergency task has a reference ID and accountable person.
2. Requester is strongly authenticated, belongs to an eligible group, and declares target resources.
3. On-call approver or approved break-glass policy governs activation.
4. PAM/JIT grants minimal privileges for a short window, with session recording and immediate alerts.
5. When expired or the incident ends, privileges are revoked and verified.
6. An independent party performs post-incident review of justification, actions taken, and exceptions.

Break-glass accounts may need to operate when the primary IdP is down; therefore, separate, tested credential protection, custody, and monitoring mechanisms are required. **Emergency paths must never become permanent standing privileges**, nor require an unreachable approver to unlock critical systems during disasters if recovery policies define safe alternatives.

## 14. Managing Absent, Conflicted, or Overdue Approvers

In practice, managers go on leave, application owners leave the company, approver accounts get disabled, or delegates lack sufficient authority.

A reliable workflow must have **resolution and escalation rules**, rather than picking any arbitrary person who can click a button.

| Scenario | Appropriate Behavior |
|---|---|
| Manager missing in HRIS | Block corresponding automation step, require source correction, and route to authorized owner. |
| Approver is also the beneficiary | Route to an independent approver per policy; prohibit self-approval. |
| App owner inactive | Look up official owner source; route to authorized backup or exception queue. |
| Permission already exists in valid assignment | Detect duplicate; request extension/scope change only if genuinely needed. |
| Approver misses SLA | Remind, escalate, or close request; never default to `APPROVED`. |
| One step rejects | Close or return for edits per policy; retain reason and decision record. |
| Prior step approved, then scope edited | Invalidate old version; re-evaluate changed portion per policy. |
| User terminates before approval finishes | Cancel grant request, revoke existing access, and record Leaver event. |
| Anomalous approval patterns detected | Pause sensitive grants, alert, and verify independently. |

Delegations must specify **delegator, delegate, delegable permission types, risk limits, timeframe, reason, and audit trail**. Delegating routine access approvals does not necessarily authorize approving production admin privileges.

## 15. Process Security: Preventing Request Tampering, Replay, and Wrong Grants

Approvals are a security-sensitive flow. Beyond business logic, systems must control technical risks:

### Authentication, Authorization, and Decision Protection

- The `approve(requestId)` endpoint must authenticate the decision maker and verify **approver authorization for that exact request version**.
- Clients must never self-declare themselves as resource owners or tamper with `approverId` to legitimize access.
- Approval records must bind to a specific request; never accept a generic approval token for a request whose subject, tenant, or entitlements changed.
- Record actor, timestamp, active policy, scope, decision rationale, and outcome.
- For sensitive access, require step-up MFA or appropriate authentication before approval.

### Idempotency and Concurrency Handling

Two approvers might click simultaneously, a request might be submitted twice, or a user might change departments mid-workflow. Actions need **valid state transitions** and version checks.

~~~text
approve(requestId, expectedVersion, approverId, decision):
    beginTransaction()
        request = loadRequestForUpdate(requestId)

        if request.version != expectedVersion:
            reject("stale-request-version")

        require(request.status == PENDING_APPROVAL)
        require(isAuthorizedApprover(approverId, request))
        require(independentFromRequesterAndBeneficiary(approverId, request))
        require(notAlreadyDecidedThisStep(request, approverId))

        recordImmutableDecision(request, approverId, decision)
        if allRequiredApprovalsSatisfied(request):
            transition(request, APPROVED)
            outbox.append(revalidationAndFulfillmentCommand(request))
    commit()

    # Fulfillment worker revalidates conditions before provisioning.
~~~

This is pseudocode, not directly runnable code. **Transactional outbox** avoids recording an approval while losing the provisioning command; connectors still need idempotency keys and readback to prevent duplicate grants/removals on retries.

### Controlling State Changes Between Approval and Fulfillment

Once approved, yet before provisioning:

1. Verify request/version and approval have not been withdrawn.
2. Re-read identity/sponsor state, existing permissions, and `securityHold`.
3. Evaluate the active policy and SoD version per change-management rules.
4. Identify target account using **native account ID + system/tenant**, not email alone.
5. Grant only the exact entitlements, scope, and expiry in the decision.
6. Read back target state; on failure, route to `FAILED`/`RETRYING` or an owned exception queue.

Access granted without audit logs or mandatory evidence must not be declared complete under governance procedures.

## 16. Connecting Approvals to IdP, SSO, SCIM, and Policy Engines

~~~mermaid
flowchart LR
    SRC["HRIS / VMS / Service Catalog<br/>Identity and relationship sources"] --> IGA["IAM / IGA<br/>Eligibility + request + approval"]
    ROLE["Role catalog / policy<br/>RBAC + ABAC + SoD"] --> IGA
    OWNER["Manager / App owner / Data owner<br/>Decisions"] --> IGA
    IGA --> CMD["Approved assignment<br/>scope + expiry + action"]
    CMD --> IDP["IdP / SSO<br/>accounts, groups, sessions"]
    CMD --> SCIM["SCIM / API / PAM<br/>provisioning"]
    SCIM --> APP["SaaS / Cloud / Database"]
    IDP --> AUDIT["Readback / reconciliation<br/>audit + exception"]
    APP --> AUDIT
    AUDIT --> IGA
~~~

The **IdP** authenticates identities, controls sign-in, and may store groups; **SSO** transmits authentication or claims; **SCIM/API/PAM** executes account and entitlement changes. None of these components independently ensures the user has a business need or an authorized approver.

Approval creates the **basis permitting assignment creation**; RBAC/ABAC and the policy engine continue evaluating permission conditions, while applications enforce authorization at APIs. An approved role with `securityHold=true` or a tenant mismatch must still be denied at access time.

### Evidence to Reconcile After Approval

| Entity | What Must Be Confirmed |
|---|---|
| **Approval record** | Who approved, were they authorized, which request version, what expiry and scope? |
| **Identity / account** | Does the target account belong to the right subject or workload in the right tenant? |
| **Entitlement** | Were roles/permissions created/removed matching the approved content? |
| **Runtime access** | Does the API enforce tenant, SoD, source status, and session conditions properly? |
| **Expiry / revocation** | Upon expiration, were permissions removed and related sessions/credentials ended if required by policy? |
| **Audit** | Is there a correlation ID linking request, decision, command, and actual state? |

If a SaaS app returns HTTP success yet actual permissions have not changed, fulfillment status must still not be `CONFIRMED`. Read back native entitlements or use a confirmation mechanism accepted by the target owner.

## 17. Approval Design Scenarios

### Scenario A — Financial Report Export Access

A Finance employee has a report-reading role but requests additional access to export customer data in tenant VN for 14 days.

**Design:** the manager confirms business need, the data owner confirms data classification and tenant, and policy checks role, SoD, and duration. Approval binds specifically to `FINANCE_REPORT_EXPORT`, tenant VN, and `effectiveUntil`. Once approved, the system grants only that entitlement and reads back permissions in SaaS. At expiry, the entitlement is automatically removed; extension requests must be re-evaluated per policy.

### Scenario B — Mover from Approver to Payment Executor

An employee holding `EXPENSE_APPROVER` moves to a position requiring `PAYMENT_EXECUTOR`. The new manager agrees to grant the payment role while the app account still retains old approval rights.

**Design:** the Mover workflow first identifies the SoD conflict. Obsolete approval rights must be revoked and verified before the new payment role takes effect, or an equally safe isolation mechanism applied. Never use a new approval to hold two conflicting rights simultaneously while waiting for sync.

### Scenario C — Contractor Expires While Request Is Pending

Contractor C requests read access to project documents. The sponsor approves step 1, but the contract ends before the data owner decides.

**Design:** VMS is the authoritative source for contract state. IAM cancels or marks the request stale once the relationship expires; even if the data owner approves later, fulfillment must not grant permissions. If the contract is validly renewed, re-evaluate the request, scope, and approvals under current policy.

### Scenario D — Ownerless Service Account

A CI/CD robot requests write access to a production bucket, yet the service catalog has no technical owner because the responsible employee left.

**Design:** policy must not pick the departed person or grant access to the robot. Re-identify the service owner, verify the workload remains valid, and route the request to authorized resource/security owners. Existing access is reviewed and associated credentials handled by risk; new privileges are not granted while mandatory prerequisites are missing.

### Scenario E — Break-Glass When the IdP Is Down

The primary authentication system suffers an outage, and operations needs emergency access to restore service.

**Design:** use a pre-governed break-glass channel with protected independent credentials, anomaly monitoring, restricted scope, and post-incident review. Never design a permanent admin self-approval button simply because the online workflow temporarily lacks approvers.

## 18. Testing Approval Workflows

Workflows must be tested at **both decision and execution steps**, especially negative cases.

| Test Case | Input | Expected Outcome |
|---|---|---|
| 1. Valid birthright | Active employee receives baseline portal role | Auto-granted per versioned policy; no request-level approval needed. |
| 2. Valid sensitive access | Independent manager and data owner agree on exact scope | Valid assignment, exact entitlement granted, confirmed at target. |
| 3. Self-approval | Requester is also the proposed approver | Rejected by workflow or routed to independent approver. |
| 4. Approver lacks authority | Direct manager tries to approve another tenant's data | Decision rejected as exceeding authority. |
| 5. Scope edited post-approval | Read-only changed to admin | Old request invalidated or requires approval of new version. |
| 6. SoD conflict | Expense approver requests prohibited payment role | Blocked even if individual approvals exist. |
| 7. Leaver while pending | HRIS emits `TERMINATED` | Cancel grant request and revoke existing access per policy. |
| 8. Mover conflict | New role needed while old role not yet removed | Do not activate conflicting new privilege; execute revocation first. |
| 9. Absent approver | Owner fails to reply before SLA | Escalate/expire; never auto-approve. |
| 10. Expired delegation | Delegate clicks approve after expiry | Reject decision; record audit. |
| 11. Provisioning failure | SCIM returns error after `APPROVED` | Keep incomplete status, retry/alert; never claim provisioned. |
| 12. Role expired | `effectiveUntil` passed | Remove permissions and confirm at target; check direct grants too. |
| 13. Duplicate requests | Same subject/scope/entitlement submitted twice | Dedupe per policy, avoid duplicate grants, preserve evidence. |
| 14. Stale approval | Policy or source status changed before grant | Revalidate and block grant based on invalidated facts. |
| 15. Service owner leaves | Robot still running, yet ownerless | Require owner transfer/review; never auto-grant new access. |
| 16. Direct API call | Client sends `approve` command posing as authorized user | Backend enforces authorization; ignores self-declared authority in payload. |

Tests must verify **target data** via API or accepted evidence; seeing a workflow transition to `APPROVED` does not prove entitlements were applied.

## 19. Operational Metrics and Tuning the Approval Model

| Metric | Meaning |
|---|---|
| **Approval latency** | Time from eligible request until all decisions are complete; segmented by risk tier. |
| **Fulfillment latency** | Time from final approval until permissions are confirmed at the target. |
| **Auto-grant coverage** | Percentage of safe permissions granted under pre-approved baseline policies. |
| **Rejection / correction rate** | Percentage of requests rejected or returned for missing scope, owner, or justification. |
| **Approver resolution failure** | Rate of inability to resolve valid approvers, invalid delegations, or missing authority. |
| **Overdue approvals** | Requests past SLA waiting on owners; segmented by system and risk tier. |
| **Self-approval / SoD blocks** | Count of conflicts blocked in workflow or entitlements. |
| **Expiry revocation success** | Percentage of temporary privileges removed and verified on schedule. |
| **Leaver closure latency** | Time from effective Leaver timestamp until required target permissions are confirmed revoked. |
| **Provisioning drift** | Actual permissions diverging from active decisions or role policies. |
| **Exception aging** | Overdue exceptions, missing owners, or insufficient compensating control evidence. |
| **Approval quality signals** | Anomalous decisions: rubber-stamping many requests in seconds, repeated exception approvals, or same subject playing multiple roles. |

Short approval times do not inherently prove high quality. For example, near-instant approvals for all production admin privileges could indicate well-designed policies **or** approvers not checking requests. Combine latency, violation rates, decision scopes, evidence quality, and review outcomes.

### What Questions Must Auditing Answer?

For any sensitive assignment, logs must trace:

1. Who submitted the request, who received access, and was the identity relationship valid?
2. Which role/entitlement was requested on which system, tenant, and resource?
3. Which policy determined the approval steps and eligibility/SoD outcomes?
4. Which approver actually decided, when, under what valid delegation, and with what justification?
5. Were the request, policy, or identity modified after approval?
6. Where were provisioning actions sent and were actual permissions confirmed?
7. When was access revoked, and were there any drift, overdue items, or exception tickets?

Audit logs should retain only facts needed to prove accountability; never log passwords, tokens, secret keys, or unnecessary personal data. Protect log integrity and access per retention policies.

## 20. Process for Defining Approvals in an IAM Program

An implementation team can apply these steps:

1. **List entitlements and risk tiers:** from the role catalog, account scope, and actual permission data in IdP, SaaS, cloud, databases, and PAM.
2. **Identify sources and owners:** HRIS/VMS for relationship conditions; managers, sponsors, application owners, and data owners from authoritative governance systems.
3. **Classify auto-grantable permissions:** select only low-risk, clearly bounded baseline/roles with automated checks and revocation paths.
4. **Build the approval matrix:** for each permission category, specify reviewers, step count, independence rules, reason/ticket, duration limits, and escalation.
5. **Define workflow and data:** request/version, decision states, fulfillment states, expiry, audit, and revalidation.
6. **Design controls:** SoD, MFA/step-up, authority, delegation, missing data, request edits, connector failures, and break-glass.
7. **Connect to JML:** Joiner creates baseline/requests; Mover recalculates permissions and approvals; Leaver revokes without waiting for approval.
8. **Pilot and test:** test new hires, conflicting Movers, expired contractors, service accounts, overdue approvals, SCIM errors, and entitlement drift.
9. **Operate and review:** track SLAs, approver quality, residual access, expired temporary rights, and owner structure changes.

**Minimum deliverables** should include: request type catalog, approved approval matrix, versioned policies, state diagrams, approver data sources, request/decision/action contracts, revalidation rules, test suite, and audit/reconciliation plan.

## 21. Common Mistakes

- **Letting managers approve every entitlement:** managers know job needs yet may lack authority over sensitive data or apps.
- **Using approval to override policy:** a signature must not bypass `securityHold`, expired contracts, or mandatory SoD.
- **Self-approval or uncontrolled delegation:** conflicted approvers, out-of-scope delegations, or expired delegations.
- **Failing to lock approved scope:** post-approval edits change tenant, entitlements, or duration without re-review.
- **Not revalidating before provisioning:** request approved while active, yet provisioned after the employee resigned.
- **Waiting for approval to revoke Leaver:** retains residual access even after authoritative sources confirmed termination.
- **Granting new permissions while Mover retains conflicting old ones:** causes SoD violations during transitions.
- **Treating approved requests as successfully provisioned:** SCIM/API fails or the app still misses/retains entitlements.
- **Not auto-revoking temporary privileges:** expiry is mere metadata with no target action.
- **Ignoring non-human identities:** service accounts receive permissions per engineer preference without service owners or scopes.
- **Auto-approving overdue requests:** reminder/escalation deadlines mistaken as auto-grant deadlines.
- **Failing to audit approvals and exceptions:** unable to tell who decided, under what policy, or based on what facts.

## 22. Practical Exercise: Designing an Approval Matrix and JML Flow

An enterprise has these user groups: employees, contractors, administrators, and data-sync robots. Systems include an SSO-enabled IdP, a SCIM-enabled expense SaaS, a multi-tenant financial reporting portal, and production cloud.

Scenarios to solve:

1. New employees get the internal portal automatically, yet need a separate request to view sensitive financial data.
2. A Finance employee moves to a payment role while currently holding expense approval rights.
3. A contractor requests read access to VN tenant data until contract end.
4. A production on-call engineer needs cloud admin rights for two hours to fix an incident.
5. A reporting robot needs read access to a production dataset; its current technical owner is about to resign.
6. A request was approved by the manager, yet SCIM returned an error; afterward, the employee leaves the company.

**Requirements:**

1. Build an approval matrix for the six scenarios: auto/manual, owner, independent approvers, reason, scope, duration, and SoD.
2. Distinguish policy-level approval from request-level approval; identify which rights are granted under pre-approved policies.
3. Define an `accessRequest` object with `requestVersion`, beneficiary, entitlements, system/tenant, expiry, approval steps, and fulfillment status.
4. Draw a workflow from request to `APPROVED` then `CONFIRMED`, with paths for `REJECTED`, `EXPIRED`, `FAILED`, and `INVALIDATED`.
5. Explain mechanisms preventing self-approval and handling cases where the manager is simultaneously requester, sponsor, or account owner.
6. Describe how IAM handles an SoD-conflicting Mover and a Leaver arriving while a request is pending or a connector is retrying.
7. Design how to confirm actual permissions in SaaS, cloud, and local accounts; define when fulfillment can close.
8. Propose at least eight test cases, including missing approvers, stale approvals, expired privileges, and post-termination removal.

### Acceptance Criteria

An approval design ready for deployment must demonstrate:

- **Authority** of each approver is verified by permission type, resource, and tenant.
- **Eligibility and SoD** are checked before decisions and before execution.
- **Approved scope** is immutably bound to request/version, timeframe, and justification.
- **Baseline permissions** are auto-granted only via approved policies; sensitive rights have appropriate decision steps.
- **Absence, timeouts, delegations, and emergencies** have explicit control procedures.
- **Joiner–Mover–Leaver** updates permissions per authoritative status; revoking expired access never waits for arbitrary approval.
- **Provisioning and readback** prove target entitlement state; failures/exceptions are never hidden.
- **Auditing, SLAs, expiry, and reviews** explain why permissions exist and when they end.

**Approvals are the mechanism for recording accountable access decisions in IAM.** A sound approval model asks humans to judge only where judgment and risk acceptance are needed, automates areas governed by clear policies, and ensures every permission is granted within the right scope and revoked as soon as its valid basis ends in the identity lifecycle.
