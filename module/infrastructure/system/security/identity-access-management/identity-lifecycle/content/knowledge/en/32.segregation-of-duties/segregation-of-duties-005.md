# Detecting Segregation of Duties (SoD) Violations in the IAM Identity Lifecycle

A procurement employee holds permission to create vendors. Upon transferring to accounting, the employee receives payment approval rights, yet their prior vendor-creation rights go unrevoked. From each application's perspective, both permissions appear "valid": the procurement app records the old role, and the accounting app records the new role. Combined, however, one person can **create a vendor, modify payment details, and approve fund transfers** with no independent check. This is a classic **Segregation of Duties (SoD) violation or conflict**.

A subtler failure: IAM removed the IdP group, yet the user retains a **direct role in SaaS**; a secondary admin account or stale token still executes the prohibited action. Checking only the directory role list misses the actual risk.

**SoD violation detection** is the process of identifying cases where a principal's **existing permission set, activation capabilities, or executed actions** fail to meet the organization's **segregation of duties, cross-control, or duty-independence rules**. The system must pinpoint **where the violation occurs, under which rule, on which scope/resource, at what time, with what evidence, and who remediates it**.

This lesson belongs to the **Segregation of duties** chapter of the **Identity Lifecycle** module in **Identity and Access Management (IAM)**. The focus is detecting permission conflicts across **Joiner–Mover–Leaver (JML)**—from identity verification, account creation, and provisioning to reviews, transitions, and revocation—integrating **IdP, SSO, SCIM, RBAC/ABAC, PAM/PIM, service accounts, auditing, reconciliation**, and minimizing **residual access**.

> **Key Message:** You cannot detect SoD accurately by asking only "does the user hold these two roles?" You must inspect **effective permissions, true underlying subjects, action sets, resources/scopes, timing, task history, and data sources**, and then separate **potential exposure** from **executed violations**.

## 1. What Is SoD and Why Detect Violations?

**Segregation of Duties (SoD)** is the principle of organizing and assigning access so critical workflow steps cannot be controlled end to end by a single individual or improper principal without independent checks.

Common duty pairs requiring evaluation:

- **Creating a vendor** and **approving payments** to that vendor.
- **Initiating a transaction** and **approving that transaction**.
- **Creating an access request** and **self-approving that request**.
- **Developing/changing source code** and **self-approving production deployment** when policy mandates independence.
- **Granting Administrator access** and **self-certifying access review results**.
- **Modifying audit log settings** and **holding permission to delete monitoring evidence**.
- **Editing HR records** and **approving payouts** for the same business workflow.
- **Managing secrets** and **using secrets to alter policies protecting that vault**.

This principle **does not mean every pair is prohibited in every organization**. A conflict is determined only against **approved SoD rules, scopes, risk levels, and specific operating models**.

### 1.1. From Principle to Technical Requirements

An SoD rule must answer:

1. Which **actions/entitlements** must be separated?
2. Does it apply to **the same person, same account, or same group of people**?
3. Does it apply across **all tenants** or only one project, resource, or transaction?
4. Does it forbid **concurrent holding**, **concurrent activation**, or **executing both steps on the same transaction**?
5. Which grant paths count: roles, groups, direct grants, delegations, nested memberships, PAM activations, service identities?
6. Are **approved exceptions or compensating controls** available?
7. Is the violation checked **pre-grant, at activation, at runtime execution, or periodically**?
8. What evidence proves effective access persists?

Failing to answer these causes **false positives** (flagging nonexistent conflicts) or **false negatives** (missing real conflicting access).

### 1.2. How SoD Differs From Least Privilege and Access Review

| Concept | Focus | Example |
|---|---|---|
| **Least privilege** | Each principal holds only permissions needed to work. | Do not grant Global Admin if log reading suffices. |
| **SoD** | Separate conflicting duties for independent oversight. | Invoice creator does not self-approve that invoice. |
| **Access Review** | Authorized reviewer confirms current access remains needed and accurate. | Manager/owner periodically reviews roles. |
| **Approval workflow** | Confirm access requests before provisioning. | Manager and data owner approve role. |
| **Reconciliation** | Compare desired access with actual/effective access. | Catch SaaS retaining grants after Mover. |
| **Audit** | Record who did what, with which access, and when. | Verify creator and approver of a transaction. |

A person may hold two permissions both "needed for their job" yet **forbidden to combine** on the same resource or at the same time. Least privilege and SoD thus reinforce each other.

## 2. Types of SoD Violations to Distinguish

### 2.1. Static Separation of Duties (SSoD)

**Static SoD** prevents a subject from being concurrently assigned conflicting roles or entitlements within the scope defined by the rule.

Example:

```text
Rule SOD-001:
  A single human identity must not hold both:
    - vendor.create
    - payment.approve
  within the same legal entity.
```

A user merely holding both permissions, before executing any payment, can already be flagged for an **access segregation conflict** under SSoD.

Consider:

- Direct and indirect role assignments.
- Nested groups.
- Secondary accounts belonging to the same employee.
- Eligible roles if the rule covers eligibility as well.
- Each permission's scope.

### 2.2. Dynamic Separation of Duties (DSoD)

**Dynamic SoD** lets a subject hold eligibility for different permissions, yet **must not activate or use them in a prohibited combination**.

For example, an engineer may be eligible as both operator and auditor, yet must not **concurrently activate both roles** in the same session if policy forbids.

```text
Eligible:
  operator, auditor

Allowed active states:
  [operator] or [auditor]

Denied active states:
  [operator, auditor]
```

Distinguish "eligible for two roles" from "both active." If a rule bans only concurrent activation, do not flag eligible-only as an executed violation; record **potential conflict** for tracking.

### 2.3. Transaction-Based or Object-Level SoD

A principal may hold create and approve permissions across separate scopes yet **must not self-approve a voucher they created**.

```text
DENY invoice.approve if:
  request.subjectHumanId == invoice.createdByHumanId
```

Here, holding the two permissions globally **does not necessarily create a static violation**. Violation occurs when a request/action hits **the same transaction or resource**.

### 2.4. History-Based SoD

A rule can depend on **who performed an earlier step** in a workflow:

```text
Whoever modified a vendor's bankAccount
must not be the first payout approver
for that vendor within the policy window/transaction.
```

This requires storing history events from business systems. IdP role inventory **is insufficient** to know operational history.

### 2.5. Preventive and Detective Controls

- **Preventive:** block before granting, activating roles, or executing actions.
- **Detective:** scan permissions or analyze audit logs to uncover existing conflicts or executed violations.
- **Corrective:** revoke/modify entitlements, reassign actors, apply compensating controls, investigate.
- **Compensating:** approved substitute controls, e.g., independent post-transaction review when strict separation is infeasible.

A mature program combines preventive and detective layers; **post-event detection** does not erase risk during the window access existed.

### 2.6. Detection Status Distinction Table

| Status | Example | Conclusion |
|---|---|---|
| **Potential conflict** | User has eligible roles combinable for escalation, inactive. | Probable risk; policy dictates severity. |
| **Assignment conflict** | Roles A and B both assigned in static rule scope. | SSoD violation if rule forbids assignment. |
| **Activation conflict** | Roles A and B active together in a forbidden session. | DSoD violation if rule forbids simultaneous activation. |
| **Transaction violation** | Creator self-approves same invoice. | Action violates object/transaction rule. |
| **Historical conflict** | Same person executes two forbidden steps in a business chain. | Behavioral and history-based violation. |
| **Exception in effect** | Conflict exists with an approved, unexpired exception. | Conflict remains present; risk is conditionally controlled/accepted. |
| **Unknown coverage** | Cannot read direct roles from SaaS. | Insufficient evidence to conclude "no violation." |

## 3. Defining the SoD Rule Catalog Before Scanning Access

Detection tools require a **versioned SoD rule set with owners**, rather than guessing from role names.

### 3.1. Minimum Components of a Rule

| Field | Question to Answer |
|---|---|
| `ruleId`, `version` | Which rule and version apply? |
| `businessProcess` | Which process requires segregation? |
| `conflictingActions` | Which action/entitlement pair or set conflicts? |
| `ruleType` | Static, dynamic, object-level, or history-based? |
| `principalScope` | Single human identity, account, team, or workload? |
| `resourceScope` | Legal entity, tenant, project, resource, or transaction? |
| `timeScope` | Concurrent, per-session, or within a time window? |
| `severity` | Handling priority and risk tier? |
| `requiredAttributes` | Which data is needed to evaluate the rule? |
| `sourceAuthorities` | Which systems provide trusted facts? |
| `exceptionPolicy` | Who may approve exceptions and for how long? |
| `ruleOwner` | Who holds business/security accountability? |
| `enforcementPoints` | Checked pre-grant, at activation, at API, or post-event? |

### 3.2. Example SSoD Rule

```yaml
ruleId: SOD-PROCURE-PAY-001
version: v4
ruleType: STATIC
businessProcess: procure-to-pay
principalScope: UNDERLYING_HUMAN_IDENTITY
resourceScope:
  key: legalEntityId
conflictingCapabilities:
  - vendor.create
  - payment.approve
evaluate:
  assignmentState: EFFECTIVE_OR_DIRECT
severity: HIGH
onConflict:
  beforeGrant: BLOCK_AND_REVIEW
  existingAccess: CREATE_FINDING
ownerTeam: internal-controls
```

This is an **illustrative schema**, not vendor YAML or a standard policy language. `evaluate.assignmentState` must be precisely defined in implementation—for instance "target-verified direct and inherited assignments"—never left vague.

### 3.3. Example Transaction-Level Rule

```yaml
ruleId: SOD-INVOICE-APPROVAL-002
version: v2
ruleType: TRANSACTION
subjectKey: underlyingHumanId
action: invoice.approve
resourceType: INVOICE
denyIf:
  sameHumanAs:
    - resource.createdByHumanId
    - resource.lastMaterialEditorHumanId
requiredResourceAttributes:
  - invoiceId
  - tenantId
  - createdByHumanId
  - lastMaterialEditorHumanId
ownerTeam: finance-controls
```

A rule of this type cannot be checked fully via permission tables alone. It requires **trusted resource history and attributes**.

### 3.4. Do Not Confuse "Role Name" With "Business Capability"

One system names a role `FinanceEditor`, another `FIN_OPS_3`. They may contain different permissions or evolve across versions. SoD rules should bind to **normalized business capabilities** (e.g., `vendor.create`, `invoice.approve`) backed by audited mappings from each target's permissions.

If a role → permission mapping changes without updating the SoD catalog, the detector can miss conflicts even though role names stayed identical.

## 4. Inputs Needed to Detect Real Violations

The detector must aggregate multiple data types:

1. **Identity:** stable human ID, linked accounts, HUMAN/CONTRACTOR/WORKLOAD type.
2. **Lifecycle:** ACTIVE, MOVER transition, LEAVER effectiveAt, contract expiry.
3. **Entitlement:** roles, groups, direct grants, nested memberships, eligible/active activations.
4. **Capability:** actual permissions bundled inside each target role.
5. **Scope:** tenant, legal entity, project, data classification, resource, action.
6. **History:** who created, edited, approved, or deployed the transaction.
7. **Session/credential:** tokens, PAM sessions, local admins, delegated access.
8. **Policy:** SoD rules, combining logic, exceptions, approvals, versions.
9. **Provenance:** source, timestamp, freshness, and coverage.
10. **Actual state:** access currently effective at apps/APIs/resources.

### 4.1. Distinguishing Desired vs. Actual

```text
Desired:
  Permissions IAM/IGA authorizes under current state.

Assigned:
  Roles/groups/grants configured across systems.

Effective:
  Set of actions the principal can genuinely execute
  given role hierarchies, scope, and current policies.

Exercised:
  Actions that actually occurred per audit logs.
```

SoD can uncover **assigned-layer conflicts**, **effective-layer conflicts**, or **exercised violations**. Reports must state which layer is evaluated.

### 4.2. Never Trust Client-Supplied Attributes

If a payment approval caller sends:

```json
{
  "invoiceId": "invoice-871",
  "createdBy": "person-other",
  "approverId": "person-1045"
}
```

The backend must not trust `createdBy` from the request body for SoD checks. Pull creator/last-editor from **trusted business storage**, and actor from the **verified session/token**. If clients can spoof creator, anti-self-approval rules break.

## 5. Normalizing Permissions and Computing Effective Access

### 5.1. Direct and Inherited Permissions

A user may obtain permissions via:

- Roles directly assigned to an account.
- IdP/directory groups.
- Nested groups.
- SaaS internal app roles.
- Role hierarchies (Role A inherits Role B's permissions).
- Project/team memberships.
- Cloud delegation or role assumption.
- PAM/PIM eligible/active privileges.
- Resource-based policies.
- Service principals or credentials acting on a user's behalf.

If a detector reads only **direct IdP groups**, it cannot ascertain real access in SaaS or cloud platforms.

### 5.2. Entitlement → Capability Matrix

Suppose:

| System | Entitlement | Normalized Capability | Scope |
|---|---|---|---|
| Procurement SaaS | `supplier-maintainer` | `vendor.create`, `vendor.update-bank` | Legal entity VN01 |
| Finance ERP | `invoice-approver` | `invoice.approve` | Legal entity VN01 |
| Finance ERP | `pay-runner` | `payment.release` | Legal entity VN01 |
| Procurement SaaS | `supplier-viewer` | `vendor.read` | Legal entity VN01 |
| Finance ERP | `finance-readonly` | `invoice.read` | Legal entity VN01 |

A rule forbidding `vendor.update-bank` combined with `payment.release` must detect both capabilities even when sourced from **two separate applications**.

### 5.3. Scope Is a Critical Condition

Suppose an employee holds:

```text
vendor.create in legalEntity=VN01
payment.approve in legalEntity=SG02
```

If the rule forbids only within the same legal entity and no cross-entity reachability exists, this is **not necessarily a violation under the rule**. Conversely, if the user holds org-wide payment approval rights, overlap with VN01 may exist.

Compute **scope intersections** rather than comparing only role names. For special policies, a rule may forbid across **all scopes**, yet this must be stated explicitly.

### 5.4. Capability Graph Model

```mermaid
flowchart LR
    HR["Human identity person-1045"] --> A["Procurement account"]
    HR --> B["Finance account"]
    A --> R1["supplier-maintainer"]
    B --> R2["invoice-approver"]
    R1 --> C1["vendor.create<br/>legalEntity VN01"]
    R2 --> C2["invoice.approve<br/>legalEntity VN01"]
    C1 -. "SoD conflict rule" .- C2
    HR --> F["Finding: same human + overlapping scope"]
```

The diagram stresses that SoD must **correlate both accounts to the same underlying identity** rather than scanning roles per account alone.

## 6. True User Identity and Secondary Accounts

### 6.1. One Person With Multiple Accounts

An employee may use:

```text
HR person:       person-1045
SSO account:     lan@example.invalid
Finance account: fin-lan
Admin account:   adm-lan
Legacy account:  ln1045
```

If the SoD engine checks only per username, separate accounts belonging to one person can bypass segregation of duties. Use **stable human identity IDs**, verified account linkage, and matching SoD rules.

### 6.2. SSO/IdP Identity Mapping

In OIDC, the `(iss, sub)` pair identifies a subject per issuer; in SAML, use a stably configured issuer and subject identifier.

Do not rely solely on email:

- Emails can change or be recycled.
- Two IdPs may issue identical emails.
- Aliases and secondary accounts may map to the same person.
- Contractors may hold federated accounts across multiple domains.

The SoD detector needs **identity correlation with provenance** and handling for unlinked accounts; never merge two individuals solely due to matching names/emails.

### 6.3. Shared Accounts and Attribution

Shared accounts like `root` or `admin-shared` complicate history-based SoD checks.

If both actions are logged under one shared username, there may be **insufficient evidence to conclude which individual acted**. PAM broker/session correlation can help identify the acting human; otherwise, record **ATTRIBUTION_UNKNOWN** instead of guessing.

### 6.4. Delegation and On-Behalf-Of

A workflow may involve:

- **Requester:** person initiating the request.
- **Beneficiary:** recipient of access.
- **Acting principal:** human/workload executing.
- **Delegator:** person delegating authority.
- **Approver:** person granting approval.
- **Resource owner:** accountable data owner.

SoD must know which roles each rule applies to. For instance, a manager using a secondary admin account to approve a request they created **can still constitute self-approval** if policy compares underlying human IDs.

## 7. Static SoD: Detecting Conflicts From Assignments

### 7.1. Detection Process

1. Select the SSoD rule and version.
2. Gather accounts of the same identity from authoritative links.
3. Fetch direct/inherited/eligible grants from targets.
4. Normalize permissions to business capabilities.
5. Compute scope overlap per rule.
6. Distinguish effective grants from inventory-only grants.
7. Check authorized, unexpired exceptions.
8. Generate findings with evidence + remediation owner.
9. If caught pre-grant, return **BLOCK/ESCALATE** per policy.
10. After fixing access, read back targets and verify conflict clearance.

### 7.2. SSoD Detection Pseudocode

```text
detectStaticSoD(humanIdentityId, rule):
    identities = identityResolver.getLinkedAccounts(humanIdentityId)
    grants = entitlementCollector.readAllRelevantTargets(identities)

    if grants.coverage < rule.requiredCoverage:
        record UNKNOWN_COVERAGE for missing targets

    capabilities = normalizePermissions(grants)
    sideA = capabilities.match(rule.conflictingCapabilityA)
    sideB = capabilities.match(rule.conflictingCapabilityB)

    for a in sideA:
        for b in sideB:
            if scopesOverlap(a.scope, b.scope, rule.scopeSemantics)
               and conflictStateMatches(rule, a, b):
                createOrUpdateFinding(
                    ruleId=rule.id,
                    identityId=humanIdentityId,
                    grants=[a.grantRef, b.grantRef],
                    evidence=[a.sourceVersion, b.sourceVersion]
                )
```

This is pseudocode. In practice, `scopesOverlap` and `conflictStateMatches` require **complete semantics** and dedicated testing.

### 7.3. Example SQL Against Normalized Permissions

Suppose IAM maintains a normalized table with identity and scope. The following query illustrates finding conflicting pairs:

```sql
SELECT a.human_identity_id,
       a.legal_entity_id,
       a.grant_id AS create_grant,
       b.grant_id AS approve_grant
FROM effective_capabilities a
JOIN effective_capabilities b
  ON b.human_identity_id = a.human_identity_id
 AND b.legal_entity_id = a.legal_entity_id
WHERE a.capability = 'vendor.create'
  AND b.capability = 'payment.approve'
  AND a.assignment_state = 'EFFECTIVE'
  AND b.assignment_state = 'EFFECTIVE';
```

This query **is not a full SoD engine**: it omits scope hierarchies, cross-tenant rules, eligibility, validity windows, exceptions, policy versions, provenance, and missing data. Use SQL only when **schemas and semantics** are designed properly.

### 7.4. Defining Conflict Keys

A finding key can take the form:

```text
findingKey = hash(
  ruleId,
  ruleVersion,
  underlyingIdentityId,
  normalizedScope,
  involvedGrantIdentifiers
)
```

Keys prevent duplicate findings from connector retries, yet **grant/scope changes or policy versions** must be handled deliberately. Never auto-delete prior finding history when access transitions states.

## 8. Dynamic SoD: Checking at Activation or Action Time

### 8.1. Pre-Activation Checks

A subject is eligible for `security-auditor` and `production-operator`. If a DSoD rule forbids concurrent activation in the same session:

```text
PERMIT activate(role=production-operator) if:
    subject.ACTIVE
    AND subject eligibleFor production-operator
    AND no activeRole security-auditor
    AND roleScope matches requestedTarget
    AND approval/MFA satisfies policy
```

Do not check only at session start and leave roles active indefinitely. Enforce TTLs, revocation, and target-side checks as supported by the product.

### 8.2. Transaction-Level Checks

Example:

```text
action: purchaseOrder.approve
resource:
  purchaseOrderId: po-871
  createdByHumanId: person-1045

actingHumanId: person-1045
=> DENY (self-approval)
```

This condition should be **enforced at the API/resource** before commit. Audit-log detectors catch improper actions post-facto, yet do not replace upfront blocking.

### 8.3. Action History Must Be Trusted

A system may record:

```json
{
  "transactionId": "payment-871",
  "createdByHumanId": "person-1045",
  "bankDetailsChangedByHumanId": "person-0099",
  "approvedByHumanId": "person-0099",
  "approvedAt": "2026-12-01T09:15:00+07:00",
  "policyVersion": "sod-payment-v3"
}
```

If policy prohibits whoever altered a bank account from self-approving payouts, this can constitute a **history-based SoD violation**. If logs omit `bankDetailsChangedByHumanId`, never report "no violation" merely because creator differs from approver.

### 8.4. TOCTOU and Concurrent Requests

**Time-of-Check to Time-of-Use (TOCTOU)**: two requests are checked at different instants and run concurrently, altering SoD conditions.

Example:

1. Request A reads invoice state and approver history.
2. Request B updates the responsible party.
3. A commits approval using stale metadata.

Sensitive operations require **transactions, concurrency control, version/conditional updates, or revalidation** near commit time.

## 9. Roles of PDP, PEP, PIP, and Policy Administration

In policy-based authorization:

- **Policy Administration Point (PAP):** manages SoD rules, versions, owners, and approvals.
- **Policy Decision Point (PDP):** evaluates rules against subject/action/resource/environment/history.
- **Policy Information Point (PIP):** supplies attributes and history from IAM, HRIS, directory, targets, and workflows.
- **Policy Enforcement Point (PEP):** rejects requests/grants/activations when policy requires.

### 9.1. Control Flow Diagram

```mermaid
sequenceDiagram
    participant U as Requester / Workload
    participant API as PEP - Business API
    participant DB as Resource & Transaction Store
    participant IAM as IAM/PIP
    participant PDP as SoD Policy Engine
    participant AUD as Audit/Monitoring

    U->>API: approve(invoice-871)
    API->>API: Authenticate principal, link human identity
    API->>DB: Load invoice & history + version
    DB-->>API: creator, editor, tenant, state
    API->>IAM: Load active grants and subject state
    IAM-->>API: attributes + source/version
    API->>PDP: subject, action, resource, history, session
    PDP-->>API: PERMIT or DENY / unknown
    alt PERMIT and resource version still matches
        API->>DB: Atomic state transition
        DB-->>API: Commit result
    else DENY / insufficient evidence / state changed
        API-->>U: Reject or require re-evaluation
    end
    API->>AUD: Decision + actual execution outcome
```

A backend must never merely hide an Approve button in the UI. If an API endpoint can be called directly, the PEP must enforce SoD rules using trusted principals and resources.

### 9.2. Distinguishing Pre-Grant Checks From Runtime Checks

| Checkpoint | Question | Outcome |
|---|---|---|
| **Access request/IGA** | Does granting this role create a static conflict? | BLOCK/REVIEW before provisioning. |
| **PAM activation** | Does activating this role trigger a DSoD conflict? | DENY activation or require remediation. |
| **Application API** | Can the actor approve this transaction? | PERMIT/DENY at resource. |
| **Event monitoring** | Has a violating action occurred? | Finding/incident and investigation. |
| **Periodic reconciliation** | Do targets hold conflicting permissions? | Uncover residual access/misconfigurations. |

These layers complement one another. Blocking a static conflict pre-grant **does not replace** per-invoice self-approval checks.

## 10. Avoiding False Positives and False Negatives

### 10.1. Causes of False Positives

- Two permissions reside in **different legal entities** while the rule forbids only same entity.
- Inactive eligible roles flagged under a rule banning only **concurrent activation**.
- Expired grants not yet cleared from inventory.
- Different individuals with matching email/display names erroneously merged into one identity.
- A role labeled "admin" whose actual permissions are read-only.
- Valid, unexpired exceptions with compensating controls reported as unhandled.
- A machine account inferred to be a personal account merely because someone created it.

### 10.2. Causes of False Negatives

- SaaS direct grants missing from IdP.
- Nested groups or inherited roles ignored.
- Secondary admin accounts unlinked from the HR person.
- Users retaining API keys, SSH keys, or privileged sessions.
- Permissions via delegation, on-behalf-of, or role assumption omitted.
- Outdated capability mappings relative to real roles.
- Checking only static assignments without reading transaction history.
- Resource tenant/scope read from the client rather than database.
- Expired exceptions treated by the engine as still valid.
- Stale caches preserving ALLOW from before Mover/Leaver.

### 10.3. UNKNOWN Is a Valuable Outcome

When a detector cannot read a target, it must not return **"No conflict."** Distinguish:

```text
NO_CONFLICT_VERIFIED:
  Within verified data, no conflict exists per rule.

CONFLICT_DETECTED:
  Sufficient evidence of a conflict.

UNKNOWN_COVERAGE:
  Missing source, corrupt/stale data, or insufficient authority to conclude.
```

Record the scope of conclusions. **Observing no violations** differs from **proving no violations exist**.

## 11. SoD Across the Joiner–Mover–Leaver Lifecycle

### 11.1. Joiner — Blocking Conflicting Grants From the Start

During Joiner:

1. HRIS confirms identity, department, manager, and effective date.
2. IAM/IGA creates accounts and computes **birthright roles**.
3. SoD rules check default roles together with requestable roles.
4. If conflicted, never auto-grant everything and schedule a later review.
5. Route to resource owners/Security per policy to adjust duties or roles.
6. Provision within proper scope and read back.
7. Track secondary accounts, direct grants, and pending activations.

A Joiner awaiting job roles should not receive Global Admin "temporarily to get started"; nor should pre-provisioned accounts count as active permissions before the start date.

### 11.2. Mover — Peak Risk for SoD Conflicts

An employee transferring Procurement → Finance:

```text
Before Mover:
  vendor.create (VN01)
  vendor.update-bank (VN01)

Desired post-Mover:
  vendor.create          -> REVOKED
  vendor.update-bank     -> REVOKED
  invoice.approve        -> GRANTED
  payment.release        -> Do not grant if rule/risk inappropriate
```

If IAM adds `invoice.approve` without removing `vendor.update-bank`, a **static conflict** can appear, especially during transition.

Required:

- Compute the new **desired state** before applying changes.
- Detect conflicts **in intermediate transition states**, not only the target end state.
- Favor **revoke-before-grant** for high-risk conflicts where workflow permits.
- If parallel rights are needed during handover, obtain approved exceptions/compensating controls.
- Inspect direct grants, nested groups, app-local roles, and active sessions.
- Read back targets to prove prior rights disappeared.

### 11.3. Leaver — SoD and Residual Access

At Leaver, the primary goal is **revoking all invalid personal access**, including access capable of causing conflicts:

- New logins at IdP.
- Users/Groups and direct roles at targets.
- PAM eligible and active privileged grants.
- Local admins, SSH/API keys, tokens, sessions per capability.
- Pending approval rights inside workflows.
- Secondary accounts linked to the same identity.
- Delegated approvals and authorizations.
- Shared secrets formerly known to the person, per risk assessment.

If two previously conflicting entitlements are marked "removed" in IAM yet one target still permits actions, that is **residual access**; SoD/reconciliation must use **actual effective state**.

### 11.4. Out-of-Order Mover/Leaver Events

Example:

```text
Version 41: ACTIVE, department=PROCUREMENT
Version 42: ACTIVE, department=FINANCE
Version 43: TERMINATED

Connector receives version 43 and then receives version 42.
```

If version 42 is treated as latest and provisions Finance roles, the system can re-open access for a Leaver. SoD detectors and remediation engines need version/effectiveAt, source authority, idempotency, and current desired-state checks.

### 11.5. Rehire Does Not Restore Old Conflicts

When a former Leaver returns:

- Verify identity linkage and new contract/role.
- Do not auto-restore old groups/roles from a pre-Leaver snapshot.
- Run SoD checks on the new permission set.
- Do not treat historical exceptions as permanent waivers.
- Reconcile stale grants that may linger in SaaS apps.

### 11.6. JML and Detection Checkpoints Table

| Event | When to Scan SoD? | What to Check |
|---|---|---|
| Joiner | Pre-role provisioning and post-readback. | Birthright + requestable roles do not conflict. |
| Mover | When computing desired, mid-transition, post-readback. | Old/new access coexistence, runtime SoD. |
| Leaver | At deprovisioning and verification. | No effective rights/personal approvals remain. |
| Contractor extension | Before extension and at contract expiry. | Scope, sponsor, expired old access. |
| Privileged activation | Before, during, and after JIT. | Eligible/active states and session SoD. |
| Service decommission | On owner change or workload role removal. | Privileged credentials, delegated rights. |

## 12. IdP, SSO, SCIM, and SoD Observability Limits

### 12.1. IdP/SSO Helps Identify the Subject

**IdP** authenticates users and can emit role/group claims via SAML/OIDC. However:

- An ID Token is not a full document of effective access across every API.
- Tokens/sessions can hold stale claims.
- SaaS apps may hold local access unsynchronized through the IdP.
- Users may hold separate accounts at targets.
- Apps may support local logins or API keys outside SSO.

Therefore **SoD cannot be concluded solely from successful sign-in or group lists inside an ID Token**.

### 12.2. SCIM Provisioning Does Not Detect Conflicts by Itself

SCIM typically supports Users/Groups and target-implemented attributes. Workflows can use SCIM to remove a conflict-causing group, yet:

- SCIM success does not confirm all direct grants are gone.
- Not every SaaS maps groups 1:1 to roles.
- Sessions and OAuth access tokens may remain usable.
- Resource-bound permissions may live outside SCIM.

**Target readback** and, for sensitive actions, PEP/API checks are required.

### 12.3. Layering Evidence

| Layer | Data | What Can Be Concluded? |
|---|---|---|
| HRIS | Identity, manager, department, lifecycle. | Who holds responsibilities, JML state. |
| IAM/IGA | Desired grants, approvals, SoD scans. | Which access should exist. |
| IdP/directory | Accounts, groups, SSO claims. | Access within IdP/directory scope. |
| SCIM/connector | Provisioning operation response. | Job processed at target API level. |
| SaaS/cloud/DB | Direct/inherited roles, resource policies. | Actual assignments per API capability. |
| PAM/PIM | Eligible, active, session, and approval data. | Privileged state governed by PAM. |
| PEP/API | ALLOW/DENY actions on resources. | Effective enforcement on specific paths. |
| Audit | Actual actions and attribution. | Behavior that occurred, within coverage limits. |

**One layer cannot substitute for another.** Specifically, an assignment conflict does not prove fraudulent transactions occurred; conversely, zero assignment conflicts does not prove runtime action SoD is enforced properly.

## 13. PAM/PIM, Privileged Access, and Special Conflicts

### 13.1. Eligible Roles Remain Potential Risks

A user has:

```text
PIM eligible:
  security-auditor
  production-operator

PAM active:
  production-operator until 10:00
```

If a static rule forbids **having both roles eligible**, that is an assignment conflict. If a dynamic rule forbids only **concurrent activation**, verify active states and sessions. Reports must specify the type.

### 13.2. Self-Escalation Paths

A principal may not hold two conflicting capabilities directly, yet can:

- Add themselves to an approval group.
- Modify IAM policies or assign roles to another account they own.
- Change resource owner/metadata to bypass ABAC.
- Edit a deployment pipeline running under a strong service principal.
- Read secrets of an account holding forbidden permissions.

These are **privilege escalation paths** that can defeat SoD. Detection should extend to **capabilities to grant access or control other principals**, with clear semantics so every indirect capability is not mislabeled as an executed violation.

### 13.3. Break-Glass

Emergency access may intentionally bypass certain routine segregation steps during severe incidents. Required:

- Defined triggers and scope.
- Verified identity/owner.
- Time bounds.
- Audit, alerts, and independent review.
- Approval or dual control where feasible.
- Post-event revocation and readback.

Client-supplied flags like `emergency=true` must never auto-bypass SoD. **Conditionally granted exceptions differ from dropping controls.**

### 13.4. Self-Approving One's Own Administrative Privileges

A classic IAM conflict:

```text
Requester: person-1045
Beneficiary: person-1045
Approver: person-1045 (via secondary admin account)
Requested entitlement: cloud-org-admin
```

If policy requires independent approval, compare **underlying human identities**, not merely usernames/roles. A manager clicking Approve for themselves through a delegate account must also undergo real-relationship SoD checks.

## 14. Service Accounts, Workload Identities, and SoD

### 14.1. Why Human Rules Cannot Be Copied Verbatim

A service account lacks an HRIS manager like an employee. It may legitimately execute multiple automated technical steps, such as loading data and writing results.

Questions to evaluate:

- Does the workload have a clear **owner team** and purpose?
- Can one principal both **modify code/pipelines** and **change IAM policies**?
- Can an operator steer the workload to indirectly perform prohibited actions?
- Are build, sign, deploy, and approve rights segregated per policy?
- Can another team read or misuse the credential out of scope?
- Are production/staging separation and audience restrictions enforced?
- Does audit link jobs/runs to the initiating actor and approval chain?

### 14.2. SoD in CI/CD

Example hypothetical policy requirement:

```text
Whoever modifies code in a PR
must not approve releasing that PR to production
when the workflow requires independent review.

Pipeline deployment principal:
  may deploy only signed/approved artifacts
  within the designated project and environment.
```

Verify:

- Whether `commitAuthor`, `reviewer`, and `releaseApprover` resolve to the same underlying human.
- Who can modify workflow files/runner secrets.
- Workload identities receive tokens strictly matching issuer/audience/scope.
- No actor can swap an artifact post-approval and still pass release gates.
- Logs distinguish human actors from executing service principals.

Never rely solely on a bot name like "deploy-service" to conclude segregation exists.

### 14.3. Owner Leaves While Workload Remains Valid

When the engineer who created a service account leaves (Leaver):

1. Revoke the engineer's **personal** privileges across cloud, repos, vaults, and CI/CD.
2. Check whether they could read the workload's secrets.
3. Hand over to an owner team.
4. Rotate/revoke credentials as needed per risk assessment.
5. Keep workloads with legitimate needs rather than blindly deleting them.
6. Re-evaluate SoD across teams/roles after ownership transfer.
7. If the workload is decommissioned, remove grants and verify targets.

The service account's original creator is not automatically "the person executing every job" once the workload operates independently; maintain accurate attribution.

## 15. Checking SoD in Approval Workflows

### 15.1. SoD at the Access Request Step

A policy may require:

- Requesters do not self-approve.
- Managers confirm business need.
- Data owners approve access to sensitive resources.
- Security/PAM owners approve high privileges.
- The SoD engine checks **the post-grant permission set**.
- Connectors provision only after all approvals pass and no unhandled conflicts remain.

A manager's approval **does not automatically authorize** an SoD violation unless policy offers an exception route.

### 15.2. Checking Before and After Changes

```mermaid
flowchart TD
    R["Request GRANT / CHANGE"] --> S["Resolve underlying subject + target"]
    S --> C["Load current effective grants + proposed grant"]
    C --> P["Evaluate SoD rules + scope"]
    P --> Q{"Conflict?"}
    Q -->|No| A["Other required approvals"]
    Q -->|Yes| F["BLOCK / Finding / Exception review"]
    F --> X{"Valid exception?"}
    X -->|No| D["DENY or require scope reduction"]
    X -->|Yes per policy| A
    A --> T["Controlled provisioning"]
    T --> V["Target readback + SoD re-check"]
    V --> E["Audit + report / open residual finding"]
```

Across multiple connectors, **partial provisioning** can occur. Never check proposed state before writing and assume the target applied it verbatim; verify actual state afterward.

### 15.3. When a Request Is Modified After Approval

If an approver signed off on `invoice-reader` and the requester/connector changes it to `invoice-approver`, the prior approval is void.

Sensitive fields such as role, action, target, tenant, resource scope, TTL, and beneficiary must bind to a **request revision**; changing them must trigger revalidation of rules/approvals.

## 16. Access Reviews and Periodic SoD Detection

### 16.1. SoD in Review Campaigns

An access review campaign can ask:

- Does the user still need Role A?
- Does Role B conflict with A?
- Do any Mover/Leaver users retain old direct roles?
- Is a reviewer **self-certifying their own access**?
- Does every privileged account have a valid owner?
- Are any SoD exceptions nearing expiry?
- Which targets lack data so no conclusion can be made?

Do not display individual roles without highlighting **conflicting pairs**. Reviewers need to see **toxic combinations and actual scopes** to decide accurately.

### 16.2. Reviewers Must Also Obey SoD

A person must not be allowed to **self-close their own SoD finding** when policy demands independent verification.

Example:

```text
Finding: person-1045 holds vendor.create + payment.approve.

Remediation owner: Finance IAM operator.
Independent verifier: Internal Controls.

Prohibited:
  person-1045 sets finding = RESOLVED
  without target readback/independent approval when policy requires.
```

### 16.3. Review Deadlines Do Not Replace JML Revocation

If a user leaves on 10/12 while a review campaign closes on 15/12, do not wait until 15/12 to remove roles. Reviews may uncover SoD conflicts, yet **Leaver deprovisioning has its own policy SLAs**.

### 16.4. Keep and Revoke Are Not the Only States

A finding may stand in:

- `CONFIRMED_CONFLICT`.
- `NEEDS_INVESTIGATION`.
- `EXCEPTION_APPROVED`.
- `REMEDIATION_IN_PROGRESS`.
- `APPLIED_UNVERIFIED`.
- `RESOLVED_VERIFIED`.
- `UNKNOWN_COVERAGE`.

Never treat `KEEP` as a permanent SoD waiver once policies or lifecycles change.

## 17. Multi-System SoD Violation Detection Architecture

### 17.1. Components

- **Rule catalog:** SoD rules, owners, versions.
- **Identity correlation:** links HR persons, admin accounts, service identities.
- **Target collectors:** directories, IdPs, SCIM-integrated apps, SaaS, cloud, DB, PAM.
- **Entitlement normalization:** role → action/capability; direct/inherited/eligible.
- **Resource & history collectors:** tenant, owner, creator, approver, transaction state.
- **Evaluation engine:** static/dynamic/transaction/history rules.
- **Finding service:** deduplication, severity, evidence, owner, status.
- **Workflow/remediation:** block grants or remediate roles/grants.
- **Verifier:** target readback and effective-access checks.
- **Audit/reporting:** logs, risk KPIs, exceptions, coverage gaps.

### 17.2. Overall Flow

```mermaid
flowchart LR
    HR["HRIS / Lifecycle"] --> ID["Identity correlation"]
    IDP["IdP / Directory / SCIM"] --> COL["Entitlement collectors"]
    APPS["SaaS / Cloud / DB / PAM"] --> COL
    ID --> NORM["Normalize permissions + scope"]
    COL --> NORM
    HIST["Business transaction history"] --> NORM
    RULE["SoD policy catalog"] --> EVAL["SoD evaluation"]
    NORM --> EVAL
    EVAL --> FIND["Findings + severity + coverage"]
    FIND --> WF["Approval / remediation / exception"]
    WF --> TARGET["Target revoke / modify"]
    TARGET --> VERIFY["Readback / effective access"]
    VERIFY --> FIND
    FIND --> AUD["Audit / KPIs"]
```

Separate physical services per box are unnecessary; this is a responsibility model. For runtime rules, **application PEPs** should call SoD policies before acting rather than waiting for batch collectors.

### 17.3. Batch, Event-Driven, and Real-Time Detection

| Approach | When It Runs | Advantage | Limitation |
|---|---|---|---|
| **Periodic batch scan** | Daily/approved cadence. | Aggregates across systems; supports reviews. | Detection latency. |
| **Event-triggered scan** | After Joiner/Mover/Leaver/grant change. | Early detection upon access shifts. | Events can be dropped/duplicated/out of order. |
| **Pre-provisioning check** | Before granting roles. | Blocks new conflicts upfront. | Requires fresh current effective access. |
| **Pre-activation check** | Before PAM/PIM activation. | Checks DSoD. | Does not replace subsequent session/TTL checks. |
| **Runtime API enforcement** | Before sensitive actions. | Enforces object/transaction SoD. | Requires low latency and reliable history sources. |
| **Post-action audit analysis** | After action executes. | Uncovers violations that occurred. | Does not replace preventive enforcement. |

**Detection latency** must match risk. Payment permissions with high abuse potential should not be scanned only once a quarter.

## 18. SoD Conflicts and Data Models

### 18.1. Example Normalized Data

```json
{
  "underlyingIdentityId": "person-1045",
  "identityType": "HUMAN",
  "lifecycleState": "ACTIVE",
  "effectiveCapabilities": [
    {
      "capability": "vendor.create",
      "target": "procurement-saas",
      "grantId": "grant-100",
      "assignmentPath": ["group-procurement", "role-supplier-maintainer"],
      "scope": { "legalEntityId": "VN01" },
      "observedAt": "2026-12-01T09:00:00+07:00"
    },
    {
      "capability": "payment.approve",
      "target": "finance-erp",
      "grantId": "grant-200",
      "assignmentPath": ["direct-app-role"],
      "scope": { "legalEntityId": "VN01" },
      "observedAt": "2026-12-01T09:00:02+07:00"
    }
  ],
  "ruleVersion": "SOD-PROCURE-PAY-001/v4"
}
```

Fields are illustrative. Sources may carry differing snapshot/versions and timestamps; never implicitly assume two observations happened simultaneously when one collector relies on stale data.

### 18.2. Finding Record

```json
{
  "findingId": "sod-finding-0871",
  "ruleId": "SOD-PROCURE-PAY-001",
  "ruleVersion": "v4",
  "underlyingIdentityId": "person-1045",
  "scope": { "legalEntityId": "VN01" },
  "findingType": "STATIC_ASSIGNMENT_CONFLICT",
  "severity": "HIGH",
  "evidenceGrantRefs": ["grant-100", "grant-200"],
  "status": "OPEN",
  "firstObservedAt": "2026-12-01T09:00:02+07:00",
  "lastObservedAt": "2026-12-01T09:00:02+07:00",
  "coverage": "BOTH_TARGETS_READ",
  "remediationOwner": "finance-access-control"
}
```

Never place passwords, raw tokens, secrets, or sensitive transaction payloads inside findings.

### 18.3. Multi-Capability Rules

Some rules are not simple A+B pairs. For example, a rule may forbid **3 steps**: create vendor, edit bank account, approve payment; or forbid **editing audit logs** combined with **deploying production changes**.

Data models must express **n-ary constraints** or graphs rather than assuming every SoD involves only two roles. Conversely, banning pairs overly broadly creates false positives if business policy prohibits only the full three-step chain.

## 19. Severity Classification and Remediation Priority

### 19.1. Severity Factors

- Ability to execute the full sensitive action chain.
- Whether permissions are **active** or merely **eligible**.
- Resource sensitivity and tenant/legal entity.
- Volume of funds/transactions/data exposed.
- Privilege escalation or audit-deletion capabilities.
- Subject state: ACTIVE, MOVER, LEAVER, or expired contractor.
- Whether indicators show actions actually occurred.
- Whether active compensating controls are operating.
- Evidence freshness and confidence.
- Availability of revocation paths and operational blast radius.

### 19.2. Triage Examples

| Finding | Suggested Classification | Response |
|---|---|---|
| User holds both create-vendor + approve-payment in same legal entity. | High potential conflict. | Verify scope, block new grants, remediate excess rights. |
| Same user created and approved a payment against policy. | Confirmed transaction violation. | Priority investigation, preserve evidence, inspect transactions. |
| Dual eligible privileged roles, inactive, DSoD rule. | Potential conflict per rule. | Check activation controls and exceptions. |
| Leaver retains payment.release in ERP. | High residual access. | Revoke per lifecycle and verify target. |
| Detector cannot read target payment API. | Unknown coverage. | Escalate to collector/owner; do not mark clean. |
| Conflict with unexpired exception and independent controls. | Accepted conditional risk. | Track expiry, control effectiveness, and review. |

Severity is a **risk-governance decision**, not derived solely from role count.

## 20. SoD Exceptions and Compensating Controls

### 20.1. When Is an Exception Needed?

In small teams or incident responses, staffing may prevent full duty separation. Still, exceptions must be governed:

1. Identify the conflict and why it cannot be eliminated yet.
2. Bound scope, resources/actions, and duration.
3. Obtain approval from an authorized independent risk authority.
4. Define compensating controls such as independent post-review.
5. Record owner, expiry, evidence, and reassessment schedule.
6. Ensure exceptions never survive Leaver or security revocations.
7. Auto-detect when exceptions expire or conditions change.

### 20.2. Example Exception Record

```yaml
exceptionId: sod-exception-0042
ruleId: SOD-PROCURE-PAY-001
subjectId: person-1045
scope:
  legalEntityId: VN01
reason: "Controlled job handover"
validFrom: "2026-12-01T09:00:00+07:00"
validUntil: "2026-12-03T17:00:00+07:00"
riskOwnerId: person-risk-008
compensatingControls:
  - independentPaymentReview
  - dailyTransactionMonitoring
state: APPROVED
```

Simulated example. Exceptions must be **verified at detection or execution time**; an `APPROVED` record whose validity expired must not grant an exemption.

### 20.3. Compensating Controls Do Not Erase Conflicts

An independent reviewer checking transactions post-payout reduces risk, yet **does not erase the fact that one user holds two conflicting permissions**. Reports should distinguish:

- Conflict exists.
- Authorized exception exists.
- Whether compensating controls are verified active or unverified.
- Residual risk.
- Target date to return to least privilege.

Never rewrite a finding to `NO_CONFLICT` solely because an exception exists.

### 20.4. SoD and Break-Glass

Break-glass may need to override certain normal steps, yet requires:

- Verified activation workflow and identity.
- Specific emergency purpose.
- Timestamps, scope, alerts.
- Records of actions executed.
- Independent post-event review.
- Post-use revocation/readback.

Emergency exceptions must never become a **long-term path to Global Admin**.

## 21. Remediating SoD Violations

### 21.1. Primary Remediation Paths

| Path | When Appropriate | What Must Be Verified |
|---|---|---|
| **Revoke entitlement** | Permission no longer needed for job. | Target holds no effective permission. |
| **Reduce scope** | Access needed only in smaller project/tenant. | New scope no longer overlaps conflict. |
| **Split roles** | Current role is too broad. | Accurate permission mapping, no alternate paths created. |
| **Reassign responsibility** | Approval duty can move to someone else. | Recipient has authority and no conflicts. |
| **Time-box JIT activation** | Short-term privilege needed, non-concurrently. | DSoD, TTL, and session enforcement accurate. |
| **Compensating control** | Cannot split immediately per exception policy. | Approval, independent review, expiry, risk owner. |
| **Decommission account** | Account lacks purpose/owner. | No disruption to legitimate workloads. |
| **Fix identity mapping** | Two accounts mis-linked or unlinked. | Authoritative identity proofing and re-scan. |

### 21.2. Remediation States

```text
DETECTED
  -> TRIAGED
  -> CONFIRMED or FALSE_POSITIVE or UNKNOWN
  -> REMEDIATION_PLANNED / EXCEPTION_REQUESTED
  -> REVOKE_OR_MODIFY_IN_PROGRESS
  -> APPLIED_UNVERIFIED
  -> VERIFIED_RESOLVED
```

This is a conceptual flow; exceptions may include **EXCEPTION_APPROVED_UNTIL** and **REVIEW_DUE** branches. Never transition `APPLIED_UNVERIFIED` to `VERIFIED_RESOLVED` based on a connector response alone.

### 21.3. Separating Decision and Execution

A manager selecting "Remove role" is a **remediation decision**. A connector returning HTTP success means the **operation was acknowledged**. SaaS readback showing zero remaining permission is **target evidence**. For high-risk items, also probe PEP/APIs to verify effective access and handle stale tokens/sessions.

### 21.4. Preventing Rollback From Restoring Conflicting Access

If a connector fails and rolls back, never restore an old Mover/Leaver role solely because an earlier provisioning snapshot contained it. Recompute desired state from **current lifecycle**, SoD policy, and unexpired exceptions.

## 22. Reconciliation and Residual Access

### 22.1. Why Reconciliation Is Mandatory

An IAM SoD scan can diverge from target reality due to:

- Connector failures or asynchronous processing.
- Direct roles outside IAM governance.
- App-local admin grants.
- Nested groups and inheritance.
- Live tokens and sessions.
- Secondary user accounts.
- Delayed or duplicate JML events.
- Recent permission edits before cache invalidation.

Therefore compare:

```text
Current lifecycle & policy
  -> Desired entitlements
  -> Observed assignments
  -> Effective permissions
  -> SoD rule evaluation
  -> Evidence & exceptions
```

### 22.2. Reconciliation Outcomes

| Outcome | Meaning | Action |
|---|---|---|
| **MATCH** | Actual access aligns with desired and obeys rules within checked scope. | Retain evidence, monitor on schedule. |
| **MISMATCH** | Unwanted access persists or required access missing. | Remediate by risk, re-scan SoD. |
| **CONFLICT** | Effective permissions violate SoD. | Block/triage/remediate per rule. |
| **UNKNOWN** | Insufficient facts for some targets/scopes. | Open coverage gap; never auto-certify clean. |
| **EXCEPTION** | Conflict covered by unexpired exception. | Track controls, expiry, and owner. |

Label names vary by system and are not universal standards. What matters is **scoped, evidence-backed conclusions**.

### 22.3. An SoD Conflict Can Signal Residual Mover Access

During Mover, someone holds a new Finance role and an old Procurement role. The conflict detector catches the pair, yet the root cause is **residual access** from an incomplete role transition.

Good remediation not only closes the SoD finding, it also **fixes the Mover pipeline**, checking direct grants, event ordering, and target readback to prevent recurrence.

## 23. Audit Logs and Violation Evidence

### 23.1. What to Retain

- SoD rule ID, version, owner.
- Principal/underlying identity and sourced account links.
- Conflicting capabilities, grant references, and scope.
- Target system, assignment path, source version/observedAt.
- Violation type: static/dynamic/transaction/history.
- Risk/severity, lifecycle state, and related events.
- Active or expired exception status.
- Detection time and latest verification time.
- Decisions/approvals and remediation owner.
- Operation IDs, target readback, closure outcome.
- Data that could not be collected or lacked authority.

### 23.2. Example Audit Evidence

```json
{
  "eventType": "SOD_CONFLICT_DETECTED",
  "findingId": "sod-finding-0871",
  "ruleId": "SOD-PROCURE-PAY-001",
  "ruleVersion": "v4",
  "underlyingIdentityRef": "person-1045",
  "conflictingCapabilities": [
    "vendor.create",
    "payment.approve"
  ],
  "scope": { "legalEntityId": "VN01" },
  "grantEvidenceRefs": ["grant-100", "grant-200"],
  "findingState": "CONFIRMED",
  "sourceCoverage": "BOTH_TARGETS_READ",
  "observedAt": "2026-12-01T09:00:02+07:00",
  "remediationTicketRef": "iam-find-0112"
}
```

IDs and data are illustrative. Never log passwords, raw tokens, private keys, session cookies, or unnecessary payment payload details in SoD detection logs.

### 23.3. Audits With Attribution Limits

If a shared account performs an action and logs record only the shared account name without PAM correlation, **who acted** may be uncertain. Reports must reflect evidence quality rather than blaming or attributing behavior to an individual without attribution proof.

### 23.4. Protecting Evidence From Privileged Users

A special SoD risk is an admin able both to perform sensitive actions and erase audits:

- Separate log administration from operational privileges.
- Enforce retention and log integrity protections.
- Synchronize source clocks.
- Log bypass events and log ingestion failures.
- Restrict read access to logs containing PII/security metadata.
- Maintain correlation across PAM sessions, target events, and IAM findings.

## 24. KPIs to Measure SoD Detection Effectiveness

| KPI | Question Measured | Note |
|---|---|---|
| **SoD rule coverage** | How many sensitive workflows/roles have approved rules? | Do not count rules alone. |
| **Account linking coverage** | How many admin/secondary accounts link to real identities? | Bad mappings skew results. |
| **Entitlement collection coverage** | How many targets/direct grants are read? | Not all permissions are equally observable. |
| **Confirmed conflict count** | How many verified conflicts per rule? | Categorize static/dynamic/transaction. |
| **Potential conflict count** | How many inactive/unexecuted conflict paths? | Do not lump with confirmed action violations. |
| **Unauthorized conflict after grant** | Are new conflicts appearing post-provisioning? | Measures preventive controls. |
| **Time to detect** | From grant/action occurrence to finding creation. | Critical for high-risk items. |
| **Time to remediate and verify** | Time until target blocks the access. | Do not stop counting at connector ACK. |
| **Mover residual SoD rate** | How many Movers create conflicting coexistence? | Detects privilege creep. |
| **Post-Leaver privileged access** | What admin/effective actions remain for Leavers? | Measures residual-access blocking. |
| **Exception aging** | How long exceptions persist and remain valid? | Risk acceptance does not erase conflicts. |
| **False-positive / confirmed ratio** | Are rule mappings and scopes accurate? | Review by rule category. |
| **UNKNOWN coverage gap** | Which sources lack evidence to conclude? | Never hide from dashboards. |

A dashboard claiming "0 SoD conflicts" is worthless if it observes only 20% of systems.

## 25. Testing SoD Detection Accuracy

### 25.1. Static/Dynamic Test Matrix

| Test ID | Scenario | Expected |
|---|---|---|
| `SOD-01` | One human holds two conflicting grants in same scope. | Static conflict detected. |
| `SOD-02` | Two grants apply in non-overlapping scopes per rule. | No conflict raised for same-scope rule. |
| `SOD-03` | One grant via nested group. | Effective conflict still detected. |
| `SOD-04` | Two grants on two secondary accounts of same human. | Correlated to same identity and detected. |
| `SOD-05` | Two distinct people share display name/email. | Not falsely merged into one identity. |
| `SOD-06` | Eligible roles A+B, rule bans simultaneous active only. | Not flagged as exercised violation; potential if policy requires. |
| `SOD-07` | Active roles A+B in same session forbidden by dynamic rule. | DENY activation/action and/or finding. |
| `SOD-08` | Creator self-approves same invoice. | DENY transaction per rule. |
| `SOD-09` | Creator and approver are distinct humans, otherwise eligible. | No violation of self-approval rule. |
| `SOD-10` | One person uses a secondary account to self-approve. | Still DENY by underlying human ID. |
| `SOD-11` | Missing creator/last editor needed for rule. | Do not auto-PERMIT sensitive action. |
| `SOD-12` | User sends forged creator in HTTP body. | Policy ignores forged input. |

### 25.2. Lifecycle, Target, and Exception Test Matrix

| Test ID | Scenario | Expected |
|---|---|---|
| `SOD-13` | Joiner requests role creating toxic combination. | Block/review pre-provisioning. |
| `SOD-14` | Mover adds new role before removing old role. | Conflict detected in transition state. |
| `SOD-15` | SCIM removes old group yet SaaS retains direct grant. | Finding stays open; readback detects it. |
| `SOD-16` | Leaver retains local admin/token at target. | Residual privilege recorded and remediated. |
| `SOD-17` | Stale Mover event version arrives after Leaver. | Does not re-grant access. |
| `SOD-18` | JIT role passed TTL yet target stays active. | Detect/revoke; do not close using PAM state alone. |
| `SOD-19` | Exception has authority, exact scope, and is unexpired. | Flag conflict with exception, monitor controls. |
| `SOD-20` | Exception expired. | Returns to actionable queue; no exemption. |
| `SOD-21` | New rule version alters permission mapping. | Re-scan; do not retain semantically stale clean results. |
| `SOD-22` | Target unreadable due to connector outage. | UNKNOWN coverage, never NO_CONFLICT. |
| `SOD-23` | Shared account lacks PAM attribution. | Never assert a human actor without proof. |
| `SOD-24` | Workload owner leaves (Leaver) while workload stays valid. | Triage/handover; do not delete machine solely due to personal owner. |
| `SOD-25` | Duplicate grant event or detector retry. | Idempotent finding, no duplicates created. |
| `SOD-26` | Grant revoked yet readback shows privilege remains. | Finding not RESOLVED. |
| `SOD-27` | Resource tenant changes mid-action. | Re-evaluation/transaction prevents TOCTOU. |
| `SOD-28` | Remediator self-approves closure of their own finding. | Blocked when rule mandates independent verifier. |

### 25.3. Positive Testing Is Also Essential

A detector flagging every user with two roles as conflicting creates excessive false positives. Test **legitimate combinations** as well:

- Two coexisting permissions with non-overlapping scopes for scope-bounded rules.
- Actions outside forbidden rules.
- Creator and approver belonging to distinct human IDs.
- Two eligible roles not concurrently active under DSoD.
- Valid exceptions accurately tracked while still showing the underlying conflict.
- Revoked accounts with verified readback showing zero remaining effective permissions.

**Negative tests PASS when bad access is blocked; positive tests PASS when legitimate actions are not falsely blocked.**

### 25.4. Mutation and Property-Based Tests

Test suite strength can be checked by injecting **deliberately faulty rule variants in a sandbox**:

- Drop same-tenant/legal-entity condition.
- Drop secondary-account correlation.
- Drop nested-group expansion.
- Change AND to OR in conflict conditions.
- Skip exception expiry checks.
- Skip transaction creator checks.
- Treat UNKNOWN as NO_CONFLICT.
- Skip post-Mover rule revalidation.

If the test suite still PASSES, SoD test coverage has blind spots. Never alter production rules for unauthorized experiments.

## 26. Case Study: Mover Creating a Procurement–Payment Conflict

### 26.1. Context

A company uses:

- HRIS managing identity/manager/department.
- IdP/SSO and group directory.
- Procurement SaaS with vendor management roles.
- Finance ERP with payment approval roles.
- IAM/IGA handling requests/provisioning/access reviews.
- SCIM/connectors managing a subset of Users/Groups.
- PAM managing privileged access; SIEM collecting audits.

Employee **An** transfers Procurement → Finance effective 09:00 on 2026-12-01.

### 26.2. Business Rules

```text
SOD-PROCURE-PAY-001:
  A single human identity must not concurrently hold:
    capability vendor.update-bank
    capability payment.approve
  within the same legal entity.

SOD-PAYMENT-002:
  Whoever updates a vendor's bank details
  must not self-approve related payments
  within the policy-defined business window.
```

The first rule is a **static** example; the second is a **history/transaction-based** example.

### 26.3. Before Mover

```yaml
subjectId: person-an
department: PROCUREMENT
accounts:
  - procurement-an
  - finance-an
observedCapabilities:
  - capability: vendor.update-bank
    system: procurement-saas
    scope: VN01
  - capability: invoice.read
    system: finance-erp
    scope: VN01
```

No conflict exists between `vendor.update-bank` and `invoice.read` if policy does not forbid that pair.

### 26.4. Post-Mover When Old Target Failed to Update

IAM desired state:

```yaml
department: FINANCE
desiredCapabilities:
  - capability: invoice.read
    scope: VN01
  - capability: payment.approve
    scope: VN01
revokedCapabilities:
  - vendor.update-bank
```

Actual state because the Procurement connector failed:

```text
Procurement SaaS:
  vendor.update-bank = STILL EFFECTIVE

Finance ERP:
  payment.approve = EFFECTIVE

Result:
  STATIC SOD CONFLICT on VN01
```

A detector inspecting only IAM desired grants **misses this** because desired state already removed Procurement. Checking only Finance ERP also misses the connection. Cross-target readback is essential.

### 26.5. Remediation

1. SoD engine opens a finding with grant refs and source/version.
2. IAM verifies Mover status and desired permissions.
3. Security/control owner sets priority and may block activation/payment approval per policy until old access is removed.
4. Connector or target owner removes the direct/legacy grant in Procurement.
5. Readback confirms `vendor.update-bank` is no longer effective.
6. Check sessions/tokens for residual usability of old access.
7. Re-run the SoD rule.
8. Mark finding **VERIFIED_RESOLVED** only with full evidence; if a target is unreadable, keep UNKNOWN.
9. Investigate why the connector missed the revoke to fix the Mover pipeline.

### 26.6. More Severe Scenario

If audit logs show An **updated the bank account and then self-approved a payment**, a **history-based SoD violation** may have occurred, no longer just a potential assignment conflict.

Responders must preserve evidence, audit transactions, assess impact, and investigate through authorized procedures. **Detecting an SoD conflict does not prove fraud or individual intent**; it is a control-violation indicator requiring verification.

## 27. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Looking only at role names. | Misses actual capabilities. | Normalized permission catalog. |
| Checking only one application. | Misses cross-system conflicts. | Cross-target collection. |
| Using only usernames. | Misses secondary accounts and self-approval. | Underlying identity linkage. |
| Reading only IdP groups. | Misses direct grants and local roles. | Target readback, entitlement mapping. |
| Ignoring scope. | False positives across legal entities or false negatives on global grants. | Scope overlap semantics. |
| Equating eligible with active. | Wrong DSoD reporting or missed SSoD risk. | Separate assignment/activation states. |
| Using client-supplied creator. | Users spoof metadata to self-approve. | Server-side resource/history. |
| Quarterly scans for sensitive payment access. | Detection far too slow. | Pre-grant/runtime/event checks. |
| Treating SCIM 200 as removed. | SoD persists at target. | Readback/effective-access tests. |
| Approving exceptions without expiry. | Toxic combinations become permanent. | TTL/risk owner/control reviews. |
| Closing findings on connector ACK. | Unproven conflict removal. | Verified target state. |
| Treating unknown sources as zero conflict. | False clean reporting. | Explicit UNKNOWN coverage. |
| Ignoring event ordering. | Old access reappears after Leaver. | Version/effectiveAt/idempotency. |
| Auto-deleting service accounts on owner Leaver. | Disrupts legitimate workloads. | Owner handover/controlled decommission. |
| Remediator self-certifying remediation. | Weakens control independence. | Independent verification per policy. |
| Rolling back provisioning to pre-Leaver snapshot. | Restores revoked access. | Recompute current desired state. |
| Treating conflicts as proof of fraud. | Overstates evidence. | Separate potential, confirmed access, historical action. |
| Treating zero findings as a clean system. | Masks coverage/rule mapping gaps. | Coverage metrics and negative tests. |

## 28. Case Exercises

### Scenario A — Same Permission, Different Scope

An employee holds `vendor.create` in legal entity VN01 and `payment.approve` in SG02. The rule forbids only when both share the same legal entity.

**Question:** Should a violation be flagged?

**Hint:** Compute scope intersection and rule semantics. Do not assume a conflict solely because capability names form a pair.

### Scenario B — Two Accounts, One Person

Someone holds `user-finance` to create payments and `adm-finance` to approve payments. The SoD checker evaluates each account separately.

**Question:** Why might self-approval be missed?

**Hint:** Both accounts must link to the same underlying human ID; SoD rules apply at the human identity level per policy.

### Scenario C — SCIM Reports Success

IAM removes a group granting payment approval. SCIM returns success, yet the ERP retains a direct role. The dashboard displays `NO_CONFLICT`.

**Question:** What went wrong?

**Hint:** Equating provisioning responses with effective access. Read back the ERP and inspect direct grants.

### Scenario D — Eligible but Inactive

An engineer holds eligible operator + auditor, without activating both simultaneously. The DSoD rule forbids only simultaneous active roles.

**Question:** Should this be flagged as an "executed runtime violation"?

**Hint:** No; it may be a potential conflict per policy. Distinguish assignment, activation, and action.

### Scenario E — Reviewer Self-Approving

A manager submits a Global Admin request for themselves using a normal account, then approves it using a secondary admin account.

**Question:** Which key must the SoD engine use?

**Hint:** Underlying human ID of requester/beneficiary/acting approver, not merely account names.

### Scenario F — Workload Modifying Its Own Policy

A CI/CD service principal has permissions to deploy to production and edit trust policies to grant higher roles.

**Question:** Is this an SoD risk?

**Hint:** Analyze the privilege escalation path and separate policy-administration rights from deployment execution per specific rules; do not inspect only two role labels.

### Scenario G — Former Employee Retains an Old Session

A Leaver is locked in the IdP, yet an ERP session still permits approvals.

**Question:** What should SoD scanning and lifecycle reconciliation report?

**Hint:** Residual privilege/effective-access risk; inspect sessions/tokens and targets rather than treating IdP lock as proof of completion.

### Scenario H — Expired Exception

A conflict was allowed until 10/12 with daily independent review. On 12/12 the detector still suppresses the finding because `exception.status=APPROVED`.

**Question:** What is the logic bug?

**Hint:** Failed to check validity window, scope, control status, and current lifecycle. Exceptions must never live indefinitely.

## 29. Checklist for Implementing SoD Violation Detection

1. Is there an **SoD rule catalog** with IDs, versions, owners, scopes, and severities?
2. Are **static, dynamic, transaction, and history-based SoD** distinguished?
3. Are **potential conflicts, effective conflicts, and executed violations** clearly defined?
4. Do rules rely on real capabilities rather than ambiguous role names?
5. Are role/group → permission mappings maintained by target version?
6. Are **direct, inherited, nested group, delegated, and eligible/active** grants included?
7. Are regular, admin, and legacy accounts linked to stable underlying human identities?
8. Are different individuals prevented from being merged merely for matching emails or names?
9. Do shared accounts receive PAM/session attribution where needed?
10. Do rules define **tenant/legal entity/project/resource overlap**?
11. Are time scopes and expiries defined accurately?
12. Is SoD checked **before granting access** via access requests/IGA?
13. Is SoD checked **before PAM/PIM activation** for dynamic rules?
14. Is transaction SoD enforced at **backend/API/PEP**, not solely the UI?
15. Do history-based rules rely on trusted audit/resource provenance?
16. When critical attributes are missing, are UNKNOWN outcomes handled and fail-open prevented on sensitive actions?
17. Are rights enabling **self-escalation, policy modification, role granting, or secret reading** accounted for?
18. Does scanning run cross-system rather than only on IdP groups?
19. Is SoD tested when **Joiners** receive default and requestable roles?
20. Is **Mover** tested in intermediate transition states, not solely desired end state?
21. Are high-conflict grant-before-revoke windows avoided per policy?
22. Is **Leaver** tested across direct grants, sessions/tokens, and secondary admin accounts?
23. Do version/effectiveAt/idempotency controls stop stale events from re-granting privileges?
24. Are contractor expiries, rehires, and manager reassignments handled?
25. Do service accounts/workloads have dedicated owners and tailored rules instead of fake HR managers?
26. Does CI/CD segregate change authors, approvers, deployment principals, and IAM policy editors?
27. Are privileged roles scanned across both eligible and active states per rule type?
28. Are dedicated break-glass policies and independent reviews established?
29. Do exceptions enforce authority, scope, TTL, compensating controls, and owners?
30. Do expired exceptions automatically return to the remediation queue?
31. Are findings distinguished among CONFIRMED, POTENTIAL, FALSE_POSITIVE, and UNKNOWN_COVERAGE?
32. Are remediation owners and SLAs assigned by risk tier?
33. Are manager approvals or SCIM successes never equated with cleared SoD conflicts?
34. Are target readbacks and effective-access checks performed before closing findings?
35. Are rules re-scanned after role/permission mapping changes?
36. Are rule versions, identity linkages, source timestamps, and grant evidence refs logged?
37. Are PII and secrets minimized in logs, and audits protected from unauthorized modification/deletion?
38. Are cross-scope, secondary-account, nested-group, stale-event, TTL, and transaction TOCTOU tests executed?
39. Do KPIs track coverage, false positives, time-to-detect, and verified remediation?
40. Can the organization prove it **not only detected conflicts, but also actually eliminated them or governed exceptions properly**?

## Conclusion

**Segregation of Duties violation detection** is an essential capability for preventing **a single principal or permission path** from concentrating conflicting steps within the same business process. Sound detection requires a **governed SoD rule catalog, identity correlation, normalized capabilities, scope/time semantics, actual permission data, and reliable transaction history**. Distinguish static assignment conflicts, dynamic activation conflicts, and executed actions; handle false positives, exceptions, and sources with insufficient data explicitly.

Within the **Identity Lifecycle**, SoD checks must run from **Joiner** before granting access, through **Mover** to avoid coexistence between old and new permissions, to **Leaver** to verify personal access is genuinely revoked. **IdP/SSO** handles authentication and identity, **SCIM/connectors** handle supported provisioning, **RBAC/ABAC/PBAC** decide permissions by role and context, **PAM/PIM** govern privileges, and **audit/reconciliation** provide execution evidence. Only when findings are verified at targets, exceptions are controlled, and missing data never yields a "safe" verdict does an enterprise genuinely reduce **residual access** and preserve independence in sensitive processes.
