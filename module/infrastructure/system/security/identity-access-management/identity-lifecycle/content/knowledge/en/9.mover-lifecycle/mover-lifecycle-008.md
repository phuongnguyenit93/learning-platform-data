# Granting New Access in the IAM Mover Lifecycle

## 1. What Is Granting New Access When an Identity Changes Roles?

In *Identity Lifecycle Management*, **Mover** is the stage where a subject already holds a valid identity and accounts, yet **their working relationship, responsibilities, organization, project, or service usage scope changes**. Part of this workflow is **granting new access** (*provision new entitlements*): bringing into effect permissions identified as necessary and approved for the new role.

For example, an employee moves from Customer Support to Finance. That person needs access to read financial reports, whereas exporting customer lists from the prior position may no longer be valid. A complete mover workflow must compute **new permissions required**, **old permissions to drop**, **permissions allowed to remain**, and **when changes take effect**. Simply adding the user to `finance-users` without examining old rights causes *permission creep* and residual access.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, granting new access is one link in **Joiner–Mover–Leaver (JML)**: intaking verified information, re-evaluating access, provisioning to target systems, auditing outcomes, and reviewing permissions no longer suitable. Involved components may include **HRIS, IGA, IdP, SSO, SCIM, RBAC/ABAC, PAM, target applications, and service identity stores**.

This lesson focuses on **how to decide and execute new access provisioning safely in the Mover lifecycle**, while highlighting its inseparable connection to revoking and reconciling old permissions. After studying, readers can determine new permissions from authoritative data sources; design approval, effective timing, and provisioning flows; spot provisioning errors; and verify the final state with audit evidence.

## 2. Determining Access Needs from Mover Events

Not every profile change needs to generate new permissions. Only changes impacting **duties, roles, or access conditions** require IAM to recalculate the permission set.

| Mover Event | Example | What IAM Must Consider |
| --- | --- | --- |
| Department or unit change | Sales → Finance | New business role, required application set, and Sales rights to revoke |
| Promotion or duty shift | Specialist → Team Lead | Approval rights, spending limits, separation of duties, and authentication assurance |
| Project change | Project A → Project B | Repository groups, environments, project resources, handover deadlines |
| Location/legal entity change | Entity A → Entity B | Permitted data scopes, legal conditions, local policies |
| Contractor contract/sponsor change | Old contract → New contract | Sponsorship ties, expiration, partner-specific resources |
| Service account workload or owning team change | Service moves Team A → Team B | New owner, environment, API rights, credentials, and old rights |
| Relationship type change | Contractor becomes employee | Identity linking, account state, reviewing all prior permissions and exceptions |

**Triggers must be authoritative.** HRIS typically confirms department, title, manager, and effective date for employees; contract systems confirm contractor scope; service registries confirm workload owners. Emails, self-entered department names, or pre-existing app groups do not suffice to decide new permissions.

A Mover event may arrive before its effective date. The system can **prepare requests** yet must not default to activating new permissions upon receipt. Distinguish emission time, receipt time, and business effective time.

### Distinguishing New, Retained, and Temporary Permissions

Suppose the old role had `{crm-read, customer-export, office-login}`; the new role requires `{finance-report-read, invoice-review, office-login}`.

| Permission Set | Desired Result |
| --- | --- |
| **New permissions to grant** | `finance-report-read`, `invoice-review` |
| **Shared permissions to keep** | `office-login` |
| **Old permissions no longer needed** | `crm-read`, `customer-export` |
| **Separately approved transition access** | Only old rights with handover rationale, approver, and expiration |

Never interpret "granting new access" as keeping all existing rights and adding the new set on top. **Desired entitlements** must be recalculated from multiple sources and reconciled against **actual entitlements** per system.

## 3. Flow from Business Event to Access Decision

```mermaid
flowchart TD
    A["HRIS / Contract registry / Service registry"] -->|Trusted Mover event| B["IAM: canonical identity, attributes, and effective date"]
    B --> C["IGA / Policy engine"]
    D["RBAC: role catalog"] --> C
    E["ABAC: subject, resource, context attributes"] --> C
    F["Owner and entitlement owner"] -->|Policy-based approval| C
    C --> G["Compute desired access and delta"]
    G --> H{"Conflicts / missing approvals?"}
    H -->|Yes| I["Await review, handle exceptions"]
    H -->|No| J["Plan effective timing and change order"]
    J --> K["IdP groups / SCIM / API / PAM / manual workflow"]
    K --> L["Applications, APIs, resources"]
    L --> M["Reconcile actual access"]
    M -->|Drift| N["Remediate and alert"]
    M -->|Match| O["Store evidence, complete Mover"]
```

Steps can be structured across various services and queues. What decides success is that **new access is computed from trusted sources, policy-checked, executed under control, and verified at the target**. An HRIS update or IdP group assignment alone does not prove target applications received the right permissions.

### Role of Each System

- **HR/contract/service source:** confirms changes in business relationships and effective timestamps.
- **IAM/identity registry:** maintains stable `identityId`, correlates source/target accounts, records attribute provenance.
- **IGA:** manages entitlement catalogs, approval workflows, *Segregation of Duties (SoD)*, grant/revoke requests, and periodic reviews.
- **IdP:** manages authenticators, MFA, and login groups/policies; depending on integration, may participate in app provisioning.
- **SSO with OIDC/SAML:** supplies authentication results to apps. SSO **does not replace** the entire local authorization provisioning process.
- **SCIM/APIs/connectors:** transmit account or group changes to target systems; behavior and support vary by vendor.
- **Application/data owner:** confirms app or data access aligns with new duties and risk levels.
- **Reconciliation/audit:** detects actual access that is excessive, missing, or mis-timed.

## 4. Input Data Must Suffice to Compute New Access

A Mover event must tell processors **who changed, from which state to which state, when, and confirmed by which source**. Given only `newDepartment = Finance`, determining which old permissions to drop becomes unreliable.

**Illustrative** internal event example (not a SCIM standard or mandatory API contract):

```json
{
  "eventId": "hr-mover-8051",
  "eventType": "WORKFORCE_MOVED",
  "sourceSystem": "HRIS",
  "sourceSubjectId": "EMP-1042",
  "sourceVersion": 87,
  "effectiveAt": "2026-12-01T00:00:00+07:00",
  "old": {
    "department": "SALES",
    "jobCode": "SALES_SPECIALIST",
    "managerRef": "EMP-0170"
  },
  "new": {
    "department": "FINANCE",
    "jobCode": "FINANCE_ANALYST",
    "managerRef": "EMP-0251"
  },
  "reasonCode": "INTERNAL_TRANSFER",
  "emittedAt": "2026-11-23T08:40:00+07:00"
}
```

This is a **business event**. A `sourceSystem` field inside the payload does not prove origin: IAM must authenticate the sender via appropriate channels, credentials, or signing mechanisms, and confirm the source is permitted to update `department`, `jobCode`, and `managerRef`.

Key control fields:

| Data | Verification Purpose |
| --- | --- |
| `sourceSubjectId` + source system ID | Links the exact subject to `identityId`, preventing mis-provisioning |
| `eventId` | Prevents duplicate processing when sources retry |
| `sourceVersion` or trusted revision | Blocks stale events from overwriting newer role states |
| `effectiveAt` | Determines when new rights activate and old rights expire |
| Before–after attributes | Calculates added/kept/removed rights; aids decision auditing |
| Owner/manager and contract data | Routes approvals to the right accountable people |
| Approval or exception records | Identifies approved sensitive rights, validity periods, and decision basis |
| Cross-system correlation ID | Connects events, decisions, provisioning commands, and actual states |

**Do not treat user-declared access requests as final outcomes.** If a form lists `requestedRole = finance-admin`, that is only input for review against the catalog and policy, not an entitlement grant.

## 5. Computing New Access from RBAC, ABAC, and Governance Policies

### 5.1 RBAC: Assigning Business Roles and Deriving Technical Rights

Under **Role-Based Access Control (RBAC)**, organizations map business positions to a governed set of roles. A `FINANCE_ANALYST` might receive `finance-report-reader`, `invoice-reviewer`, and reporting portal access. Each role maps to groups, API scopes, or concrete in-app permissions.

An illustrative catalog:

| Business Role | Suggested Permissions | Conditions / Limits |
| --- | --- | --- |
| `SALES_SPECIALIST` | `crm-customer-read`, `sales-export` | Only customer data within approved sales team |
| `FINANCE_ANALYST` | `finance-report-read`, `invoice-review` | May not approve own disbursements |
| `FINANCE_APPROVER` | `payment-approve` | Requires separate approval, MFA, and liability limits |
| `PLATFORM_OPERATOR` | `monitoring-view`, ops support rights | Environment-scoped; production may require PAM/JIT |

A business role must not automatically pull in every top privilege in an application. Control **role explosion** (too many unmanageable roles), roles with exceptions, and accounts holding manual direct grants outside RBAC.

### 5.2 ABAC: Evaluating Attributes and Context at Access Time

Under **Attribute-Based Access Control (ABAC)**, access conditions can depend on `department`, `employmentType`, `region`, `projectId`, resource sensitivity, environment, and authentication session assurance. When a mover alters attributes, updating source values directly alters ABAC decisions even if group lists stay static.

For example, a report-reading policy might require:

```text
allowReadReport(subject, report, context):
    return subject.lifecycleStatus == ACTIVE
       and subject.department == FINANCE
       and subject.approvedRole includes finance-report-reader
       and report.allowedLegalEntities includes subject.legalEntity
       and context.authenticationAssurance >= report.requiredAssurance
```

This is pseudocode for **an access decision**, not an IdP provisioning call. If apps cache tokens or attributes long-term, changing `department` in IAM might not take effect in active sessions immediately; systems need rules for claim freshness, sessions, tokens, and re-evaluating policies.

### 5.3 Separation of Duties and Sensitive Privileges

A role change can accidentally create an **SoD** conflict—for instance, an employee holding `invoice-create` from the old role while receiving `invoice-approve` from the new role, enabling self-creation and self-approval of disbursements.

SoD evaluation must inspect **combined post-Mover access**, including direct grants, nested groups, local app rights, and unexpired exceptions. When conflicts occur, follow policy: revoke old access first, deny new access, or require controlled, time-bound exceptions. Never assume manager approval alone overrides all safety policies.

## 6. Request and Approval Flow for New Permissions

Not every permission needs a manual approver. Basic permissions can be auto-provisioned under organizationally approved role policies; special permissions require tighter scrutiny.

### Standard Decision Flow

1. **Receive verified change:** authoritative source confirms mover and effective date.
2. **Compute target permission set:** apply RBAC catalog, ABAC conditions, active roles, and resource scopes.
3. **Separate automatic vs. approval-needed rights:** valid birthright access can follow policy; special access routes to authorized approvers.
4. **Check SoD and existing rights:** account for old groups, direct grants, exceptions, and unsynced target-system permissions.
5. **Approve with full context:** show why access is needed, which app/resource, which actions, recipient, and duration.
6. **Generate provisioning and revocation plan:** define effective timing, sequence, business dependencies, and failure recovery paths.
7. **Execute, reconcile, record evidence:** mark complete only when target states satisfy policy criteria.

| Role | Typical Approval Responsibilities |
| --- | --- |
| Subject / employee | States business need; never self-approves sensitive access |
| New manager or sponsor | Confirms duties and post-transfer business relationship |
| Application/entitlement owner | Approves in-app access, scope, and privilege level |
| Data owner | Approves sensitive dataset access when policy mandates |
| IAM/IGA | Operates workflows, applies policies, logs, executes, and tracks |
| Security/SoD/PAM owner | Reviews privileged access, duties conflicts, or high-risk exceptions |

If the new manager is not yet recorded in HRIS, do not automatically route privileged requests to the old manager merely because the IdP profile is stale. Resolve the **approval data source** and effective timing before deciding.

### Policy-Driven Birthright Access and Time-Bound Exceptions

Birthright permissions can be derived from job codes, yet still need a policy trail: who approved the role catalog, which version, effective date, and next review date. Special out-of-role access needs **justification, owner, expiration, risk level, and approver**. "Temporarily granted" exceptions lacking auto-expiration easily become long-term residual access.

## 7. Selecting Timing and Grant/Revoke Order During Mover

This is the signature challenge of mover: **granting new access and revoking old access can span systems lacking atomic transactions**. Thus *cutover* points and staged consistency must be managed.

### 7.1 Three Distinct Timestamps

- **`eventTime`:** when the source emitted the change information.
- **`receivedAt`:** when IAM received the information.
- **`effectiveAt`:** when the new role/access begins taking effect.

For example, HR sends notice on 23/11 for a change effective 01/12. IAM can pre-compute rights and collect approvals starting 23/11, yet new sensitive rights must not become active before 01/12 unless an exception is approved. Accounts can be staged disabled or provisioning scheduled per system capabilities.

### 7.2 No Single Order Fits All Permissions

| Scenario | Approach to Consider | Rationale |
| --- | --- | --- |
| Moving between ordinary duties with approved handover | Schedule new rights and clear revocation deadlines for old rights | Reduces work disruption while bounding overlapping access |
| Old and new rights conflict under SoD | Revoke/invalidate conflicting access **before** new access takes effect | Prevents a window enabling self-execution and self-approval |
| Leaving a privileged role | Prioritize revoking high privileges, credentials, and sessions | Shrinks risk of keeping elevated rights past duty end |
| New access depends on target account existing | Create/link account first, assign rights at approved time | Avoids provisioning failures due to missing accounts |
| Systems with SCIM latency or claim evaluation lag | Track target state and when tokens/sessions reflect changes | Dispatched commands do not take effect immediately |
| Offline systems / no connectors | Ticket, assignee, deadline, and independent verification evidence | Sending a ticket is never completion of grant/revocation |

**Avoid the rule "always grant first, revoke later."** For conflict-prone rights, safe design may mandate revoking old access first and accepting brief controlled disruption. When business continuity is critical, require approved temporary scoping and expiration points instead of open-ended overlap.

### 7.3 If Change Steps Complete Only Partially

Suppose ERP provisioning succeeds while revoking old CRM rights fails. The system must record **partial success**, open remediation tasks, and apply risk-aligned controls; never mark `MOVER_COMPLETED` simply because some new rights work.

If new rights fail, do not blindly keep or restore all old rights: next steps depend on security and business policies. For conflicting rights or high-risk roles, automatic rollback can re-open vulnerabilities you sought to eliminate. Systems need accountable owners and auditable exception handling.

## 8. Provisioning Access to IdP, Applications, and Resources

### IdP and Groups

Some apps derive roles from IdP groups, such as `fin-report-readers`. When a user joins the group, the app may see it in fresh tokens, via directory lookup, or separate sync. **IdP group changes do not guarantee apps immediately change access**; verify how each app reads and caches group data.

### SCIM or API Provisioning

SCIM supports managing User and Group resources in compatible implementations. Provisioning systems can create or update memberships, attributes, or account status at target apps. Mapping rules across `identityId`, `externalId`, target accounts, and permissions must be clear. SCIM `id` is a service-provider-assigned resource ID; do not treat it as the canonical IAM-wide identifier.

**Illustrative** example of a SCIM PATCH request adding a member to a group at a service provider (hypothetical endpoint and IDs):

```http
PATCH /scim/v2/Groups/finance-report-readers HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <access-token>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [{ "value": "sp-user-5831" }]
    }
  ]
}
```

`sp-user-5831` here is the User ID **inside the service provider**, already correlated by IAM to the canonical identity. The example assumes the provider supports PATCH Group that way; actual endpoints, tokens, and mappings must follow integration docs. In production, never place real bearer tokens in source code or logs.

After PATCH, inspect results and **read back membership status** when critical. If the user holds an existing session, the app may still honor pre-change claims; define policies for re-evaluation, session/token lifecycles, and propagation windows.

### Applications Without SCIM

Some systems expose custom APIs or only allow permission changes via an admin console. IGA should create tickets naming exact resources and permissions, assign owners, confirm after changes, and reconcile results. **A ticket marked "resolved" is insufficient evidence** if actual access remains unconfirmed.

### Privileged Access and PAM

For production rights or admin accounts, consider **Privileged Access Management (PAM)**, time-bound or on-demand elevation (*just-in-time*, *just-enough access*), extra approvals, and session logging per policy. New privilege grants must verify MFA, device conditions, resource scope, and expiration; do not assign permanent admin roles simply due to promotion.

## 9. Delta Calculation Algorithms and Execution Orchestration

Consider three permission sets:

- `actual`: permissions currently present in applications, IdP, and related systems.
- `desired`: permissions valid post-mover, computed from roles, attributes, policies, and approvals.
- `approvedTemporary`: transition access with justification and expiration, tracked as separate exceptions.

Never compute `desired` by simply adding the old set and the new role set. A clean model:

```text
effectiveDesired = policyEntitlements(newAuthoritativeAttributes)
                 union explicitlyApprovedEntitlements
                 union unexpiredApprovedTemporaryAccess

toGrant  = effectiveDesired - actual
toRevoke = actual - effectiveDesired
toKeep   = actual intersection effectiveDesired
```

In real environments, comparisons must check **scope, resource, action, conditions, effective window, and grant source**, not just group names. For example, `orders-read` for Partner A differs from the same name for Partner B. Rights derived from nested groups, cloud policies, or direct assignments must be normalized so none slip through.

### Pseudocode for the Mover Process

```text
onMoverEvent(event, authenticatedSource):
    require authority.allows(authenticatedSource, event.changedAttributes)
    require validateSchema(event)
    identity = identityRegistry.correlate(event.sourceSubjectId, authenticatedSource)

    if identity is ambiguous:
        return PENDING_REVIEW("AMBIGUOUS_SUBJECT")
    if event is duplicate or older than accepted source version:
        return IGNORE_OR_RETURN_PREVIOUS_DECISION

    authoritativeState = verifyCurrentStateAndEffectiveTime(identity, event)
    policyVersion = policyCatalog.activeVersionFor(event.effectiveAt)

    desired = evaluateDesiredAccess(identity, authoritativeState, policyVersion)
    actual = discoverActualAccessAcrossTargets(identity)

    changes = calculateScopedDifference(actual, desired)
    conflicts = evaluateSoDAndHighRiskOverlap(actual, desired, changes)

    if conflicts need review or approvals missing:
        return PENDING_APPROVAL_WITH_EXACT_SCOPE

    plan = buildTransitionPlan(changes, event.effectiveAt, conflicts)
    persistDecisionAndPlanIdempotently(identity, event, plan)

    for change in plan.orderedSteps:
        dispatchToTargetWithCorrelationId(change)
        verifyObservedTargetState(change)
        recordResultOrEscalate(change)

    if all required target states are verified:
        markMoverCompleted(identity, plan)
    else:
        markMoverPartiallyAppliedAndRemediate(identity, plan)
```

This is **conceptual pseudocode**, not drop-in code. Many steps must operate asynchronously with durable state persistence. Verifying sources, fetching latest state, and recording decisions must handle race conditions; distributed architectures can use outbox patterns, idempotency keys, retry queues, and reconciliation to minimize lost commands.

### Safety Conditions During Retries

Use a request key like `(identityId, eventId, policyVersion, targetSystem, operation)` or equivalent to avoid double-granting when APIs time out and retry. Yet even with idempotent `add member` calls, **ordering between grants and revocations** must still be governed: never let an old event re-grant permissions revoked by a newer Mover or Leaver.

## 10. Special Cases in Mover

### 10.1 Role Transitions with Handover Time

A Sales employee is asked to coach their replacement for seven days. If temporary CRM access is needed, create a **separate exception**: exact permissions, data scope, end time, approver, and monitoring conditions. Upon expiry, auto-revoke or trigger a verified revocation request. Never retain access simply because nobody closed a ticket.

### 10.2 Mover into High-Privilege Roles

An employee joins production operations. Granting `prod-admin` may require background eligibility, strong MFA, separate approvals, PAM, session logging, and time limits. SoD must evaluate all rights they still hold from the prior team. If holding both change-approval and deployment rights, enforce segregation of duties per organizational policy.

### 10.3 Role Change with Late-Arriving Source Data

HRIS sends event `version=103` after IAM already processed `version=104`. Under per-subject monotonic versioning, IAM ignores the stale event and records evidence instead of downgrading or restoring prior-role permissions. Without reliable revisions, query the source to confirm final state.

### 10.4 Transitioning from Contractor to Employee

Someone previously held a guest identity in B2B apps and becomes a full-time employee. IAM must **verify linkage between both relationships**, decide whether to keep one identity or link per policy, and review old accounts/groups. Do not auto-merge by email alone, and never keep contractor permissions alongside new employee permissions without justification. Contract status, sponsor, and workforce identity are distinct sources requiring reconciliation.

### 10.5 Service Account Ownership Transfers

Workload `svc-billing-batch` moves from Team A to Team B. Mover must update the owner in the service registry, verify environments/apps, evaluate new access, cloud accounts, keys, and tokens, then revoke unneeded rights or secrets. **An owner change does not automatically require stopping the workload**, yet permissions must not remain frozen simply because service accounts do not appear in HRIS.

### 10.6 Permissions Granted Across Multiple Places

Users can hold the same business permission via IdP groups, direct SaaS assignment, and cloud roles. If IAM only removes one group while a direct grant remains, reconciliation must catch it. When granting new access, prefer designated governance paths and restrict hard-to-track out-of-band grants.

## 11. Recording Provisioning Decisions and Statuses

A decision record should let audits distinguish **approved**, **dispatched**, and **confirmed at target**. Illustrative structure:

```json
{
  "changeId": "move-8051",
  "identityId": "id-5831",
  "sourceEventId": "hr-mover-8051",
  "effectiveAt": "2026-12-01T00:00:00+07:00",
  "policyVersion": "role-catalog-v14",
  "requestedChanges": [
    {
      "target": "finance-reporting",
      "action": "GRANT",
      "entitlement": "finance-report-read",
      "scope": "legal-entity-01",
      "approval": "POLICY_APPROVED",
      "executionStatus": "VERIFIED"
    },
    {
      "target": "crm",
      "action": "REVOKE",
      "entitlement": "customer-export",
      "approval": "POLICY_REQUIRED",
      "executionStatus": "VERIFIED"
    }
  ],
  "moverStatus": "COMPLETED",
  "reconciledAt": "2026-12-01T00:10:00+07:00"
}
```

This is an **illustrative schema**, not a protocol standard. Real systems must bind outcomes to request IDs and target accounts, processing timestamps/actors, approval evidence, and specific errors; never log secrets or access tokens.

**Statuses to separate:**

| Status | Meaning |
| --- | --- |
| `REQUESTED` | Access need exists, no decision yet |
| `PENDING_APPROVAL` | Checking policies, SoD, or waiting on approver |
| `APPROVED` | New access and conditions approved |
| `SCHEDULED` | Provisioning scheduled for effective timestamp |
| `SENT` / `IN_PROGRESS` | Command dispatched, target state unconfirmed |
| `VERIFIED` | Target permissions reconciled at destination |
| `FAILED` / `PARTIALLY_APPLIED` | Portion failed or mismatched; remediation needed |
| `EXPIRED` / `REVOKED` | Temporary access expired or revoked and verified |

An `APPROVED` request **does not equal** active effective access. Similarly, `SENT` does not mean `VERIFIED`. Concluding Mover completion requires meeting defined criteria across all required changes, including revoking old access.

## 12. Reconciliation, Alerts, and Completion Criteria

After dispatching grants, IAM/IGA must read back or obtain grounded confirmation from target systems. Observation can happen via API, SCIM readback, directory sync, group/permission queries, or documented manual verification workflows.

| Check | Question to Answer | If Failing |
| --- | --- | --- |
| Right subject | Does the grant attach to the exact `identityId` and target account? | Halt/revoke wrong access, investigate mapping |
| Right permission | Does new access match approved action, scope, and resource? | Narrow or fix permission, assess impact |
| Right timing | Did access activate per `effectiveAt` and approved duration? | Adjust schedule, assess early/overdue access |
| Zero SoD conflicts | Do old and new roles jointly enable policy-violating actions? | Prioritize remediation or lock risky path |
| Old access revoked | Did unjustified old rights vanish from every target? | Open incident/ticket, track until reconciled |
| Sessions/tokens | Do sessions/tokens reflect current privilege level as required? | Handle sessions/tokens per product support |
| Least privilege | Are there out-of-catalog or direct grants disallowed by policy? | Review exceptions, revoke or time-bound approve |
| Audit trail | Can source, version, approver, commands, and results be traced? | Supplement evidence or address control gap |

**Measurable operational metrics** include time from decision to confirmed target availability, provisioning failure rate, count of `PARTIALLY_APPLIED` movers, unresolved SoD conflicts, old permissions lingering post-effective date, and overdue handover exception rate. Specific targets depend on risk, resource type, and connector capability; never derive an SLA merely from "the app enabled SCIM."

### Audit Trail for New Access

Retain authoritative event source, effective time, identity and target accounts, before–after attributes, policy version, access decisions, approvers, rationale/exceptions, execution timestamps, per-connector outcomes, and reconciliation states. Logs must be access-protected, avoiding storing tokens, secrets, or unnecessary personal data; retention aligns with regulations and organizational policy.

## 13. Real-World Scenario: Transferring from Sales to Finance

An employee with `identityId=id-5831` works as `SALES_SPECIALIST`, holding `crm-customer-read`, `customer-export`, and `office-login`. Starting 01/12/2026 they become `FINANCE_ANALYST`.

**Before the effective date.** HRIS sends a verified Mover event containing `sourceVersion`, old/new department and title, new manager, and `effectiveAt`. IGA evaluates the role catalog: new access needs `finance-report-read`, `invoice-review`; `office-login` stays; `crm-customer-read` and `customer-export` require revocation. The new manager confirms duties, and app owners approve rights outside auto-policy. A request to keep CRM access seven days for handover is evaluated **separately**, with expiration and scope.

**On the effective date.** The orchestrator executes the approved plan. If `invoice-review` conflicts with old rights, conflicting rights are revoked before or at cutover per SoD rules. Connectors provision Finance permissions via IdP groups or APIs/SCIM, and dispatch CRM revocation requests. Changes carry individual correlation IDs supporting safe retries.

**After the transfer.** Reconciliation confirms Finance has the right permissions. However, CRM still displays `customer-export` because it was previously granted directly outside IdP groups. IAM marks `PARTIALLY_APPLIED`, notifies the app owner, removes the direct grant, and re-verifies. Only when invalid permissions vanish or are governed by valid exceptions does Mover qualify for completion.

**After seven days.** If handover CRM access was time-bound approved, the system auto-triggers revocation per policy and verifies. Successful SSO sign-in does not prove old data rights were revoked; each app must be verified individually.

Desired outcome:

```text
BEFORE:
  crm-customer-read
  customer-export
  office-login

AFTER:
  finance-report-read
  invoice-review
  office-login

TEMPORARY (only if approved):
  crm-customer-read until handover deadline
```

This example shows that granting new access is **a decision on post-change desired access**, paired with removing inappropriate permissions and verifying actual access. An identity should never hold permissions for two positions indefinitely merely because two systems operate independently.

## 14. Common Mistakes When Granting New Access

**Mistake 1 — Only adding new groups without revoking old groups and rights.** Mover causes privilege accumulation. Fix by calculating deltas from desired access, auditing direct grants, and reconciling targets.

**Mistake 2 — Using user-entered department or role names to grant access.** Sensitive attributes must come from authenticated authoritative sources; self-declared requests are only proposals for review.

**Mistake 3 — Relying solely on IdP/SSO update status.** App permissions can reside in local groups or stale tokens. Check mappings, connectors, and actual target states.

**Mistake 4 — Skipping SoD checks where old and new permissions overlap.** Can enable self-creating and self-approving transactions. Inspect all existing permissions and overlap windows.

**Mistake 5 — Granting immediately upon receiving a future-dated event.** New rights open earlier than the role start date. Enforce `effectiveAt` and verified execution schedules.

**Mistake 6 — Unconditional retries and processing stale events.** Causes duplicate accounts or restores revoked rights. Use correlation, versioning, idempotency, and current authoritative state guards.

**Mistake 7 — Defaulting to rolling back everything to old access on failure.** May restore privileges or SoD conflicts. Remediation plans must evaluate risk and safety per permission.

**Mistake 8 — Ignoring service accounts and guests.** These identities also change owners, contracts, or project scopes, even without HRIS department transfer events.

**Mistake 9 — Closing requests when connectors return success.** Verify target state, actual access, sessions/tokens, and open exceptions per policy.

## 15. Design and Operations Checklist

To implement **granting new access in the Mover lifecycle**, IAM/IGA teams and app owners must answer:

1. **Events:** which source authoritatively confirms mover; are stable subject keys, versions, and effective timestamps present?
2. **Identity:** do IdP/app accounts stay linked to `identityId` when users change names, emails, orgs, or contracts?
3. **Policy:** which RBAC roles and ABAC attributes drive new access, which are automatic, and which need approval?
4. **SoD:** do old plus new permissions create conflicts or excessive privileges? Did you check direct grants and nested groups?
5. **Desired access:** have additions, retentions, removals, and time-bound transition exceptions been computed separately?
6. **Approvals:** are managers/sponsors, app/data owners, and privileged admins routed properly at transition time?
7. **Schedule:** when do grants/revocations start, which systems must be ready first, and what order prevents disruption or over-privilege?
8. **Provisioning:** do IdP groups, SCIM/APIs, IAM connectors, PAM, and manual tasks have clear account mappings, scopes, and statuses?
9. **Asynchronous events:** how are retries, duplicate events, late events, concurrent changes, and partial successes handled?
10. **Active sessions:** how do apps evaluate groups/claims and permissions in sessions/tokens; when must sessions be refreshed or revoked?
11. **Reconciliation:** post-execution, have actual permissions across all target systems, revoked old access, expired exceptions, and active SoD been verified?
12. **Audit:** are source events, policy versions, approvals, grants/revocations, connector outcomes, accountable owners, and open drifts recorded?

**Granting new access in the Mover lifecycle must conclude with an access state aligned to current duties, not merely a successful group-addition command.** When access decisions rely on authoritative sources, RBAC/ABAC, approvals, and SoD; when grant/revoke timing is coordinated; and when actual permissions are reconciled across IdP, SSO, SCIM, PAM, and target applications, organizations support rapid role transitions while reducing residual access and maintaining audit trails.
