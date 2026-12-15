# Conflicting Permissions in Segregation of Duties and IAM Identity Lifecycle

## 1. What Are Conflicting Permissions?

**Conflicting permissions (toxic combinations)** describe a situation where a principal holds or can exercise **two or more permissions that, when combined, cross control boundaries defined by the organization**. In access management, conflicts commonly arise when the same person can **initiate and approve**, **create and disburse**, **grant and self-certify access**, or **deploy and bypass independent checks**.

For example, a financial system separates two actions:

- **vendor.create**: create a new vendor.
- **vendor.payment.approve**: approve a payment to a vendor.

If one individual holds both permissions within the same control scope, they could create a fictitious vendor and approve a payment to that entity. This is a **permission combination carrying potential fraud risk**. The organization may stipulate **never allowing one individual to hold both permissions** or impose stricter constraints by workflow, amount limit, and accountability.

Within **Segregation of Duties (SoD)**, identifying and handling conflicting permissions separates sensitive duties across independent principals or control steps. **Not every case of holding two roles is a conflict**; conflict depends on **action, resource, scope, timing, permission source, and SoD rules**.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, covering **Joiner–Mover–Leaver (JML)** identity management: verification, account creation, access provisioning, review, and revocation after role changes. The content ties together **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and the goal of reducing **residual access**.

### Learning Objectives

After this lesson, you will be able to:

1. Explain conflicting permissions and distinguish them from **broad privileges, excess permissions, SoD violations, and actual misuse**.
2. Differentiate **static SoD**, **dynamic SoD**, and workflow-based conflicts.
3. Detect conflicts at the **effective permissions** level, including role hierarchies, nested groups, direct grants, and multi-application access.
4. Evaluate **subject, action, resource, scope, conditions, timing, and employment relationships** accurately.
5. Build an **SoD rule catalog/conflict matrix** and handle false positives.
6. Apply **preventive, detective, corrective, and compensating** controls.
7. Integrate controls with **access requests, approval workflows, access reviews, PAM/JIT**, and policy governance.
8. Verify permission removal on **Mover or Leaver** events rather than only changing IdP configuration.
9. Test, monitor, and manage conflicting-permission exceptions in production-like systems.

## 2. Why Are Conflicting Permissions a Serious Issue?

In sensitive business operations, one person controlling every step of a workflow can **eliminate independent oversight**. This increases the likelihood of:

- **Fraud:** creating data or entities and then self-approving transactions.
- **Privilege abuse:** granting high roles to oneself, altering policies, or erasing trails.
- **Undetected errors:** the same person making changes and checking the results.
- **Residual access after Mover:** transferring between departments while retaining conflicting actions.
- **Unclear accountability:** multiple sensitive steps lacking an independent controller.
- **Internal policy or control-obligation breaches:** access certifications failing to reflect actual effective permissions.

For example, someone can **deploy** a release and **approve the production change** for that same release. If the organization requires independent peer review, this combination of permissions or execution is a problem even when no attack occurs.

**Having conflicting permissions does not automatically mean fraud has occurred.** It is a **risk signal or policy violation** requiring assessment and handling. Conversely, **finding no conflicting role pairs does not prove safety**, because an actor could still abuse an overly broad single role or alternative access paths.

## 3. How Do SoD, Least Privilege, and Authorization Relate?

The concepts are complementary but distinct:

| Principle | Question | Example |
|---|---|---|
| **Least Privilege** | Does the subject have the minimal access needed for the job? | Analyst only needs report.read |
| **Segregation of Duties** | Does one subject hold or execute duties that must remain independent? | Vendor creator does not approve payouts to that vendor |
| **Authorization** | Is this subject permitted to perform this action on this resource in this context? | Should invoice.approve on INV-873 be Permitted? |
| **Access Review** | Does existing access still have a valid basis? | Should FINANCE_APPROVER be retained after Mover? |
| **Audit** | Who did what, who authorized it, and what actually took effect? | History of creation, approval, and payment |

An action may satisfy **least privilege** in isolation yet become dangerous **when combined with another action**. Conversely, two seemingly conflicting actions applied to **two strictly isolated tenants** may not violate policy.

### Inputs to an SoD Decision

\[
SoDDecision = F(Subject,\ EffectivePermissions,\ Actions,\ Resources,\ Context,\ History,\ Policy)
\]

This formula is a conceptual model, not the syntax of a specific policy engine. Data such as roles, department, tenant, createdBy, workflow history, and grant expiration must come from **trusted sources**, never blindly from the client.

## 4. Static SoD vs. Dynamic SoD

### Static Separation of Duties (SSD)

**Static SoD** typically restricts **concurrent assignment** of conflicting roles/permissions. The system can reject granting the second permission even before the subject takes any action.

Example policy:

> One person must not concurrently hold **vendor.create** and **vendor.payment.approve** within the same legal entity scope.

When an access request asks to add vendor.payment.approve, IAM/IGA computes current permissions. If the user already holds vendor.create in an overlapping scope, the request must **Deny, remediate, or go through a controlled exception process**.

### Dynamic Separation of Duties (DSD)

**Dynamic SoD** checks **at permission use time, role activation time, or transaction state transitions**. The same person may hold two general functions yet **must not execute conflicting steps on the same transaction**.

Example:

> An approver with role FINANCE_APPROVER may approve others' invoices, but must not approve an invoice they created themselves.

The critical check is **invoice.createdBy != authenticatedSubject.id**, not merely checking role membership.

### Comparison

| Aspect | Static SoD | Dynamic SoD |
|---|---|---|
| **Timing** | At role/entitlement assignment or periodically | At activation or decision of an action/transaction |
| **Primary Data** | Effective permissions, assignments, scope | Permissions, resource state, actor history, context |
| **Example** | Do not hold create and approve simultaneously in the same scope | Do not self-approve a voucher created by oneself |
| **Enforcement Point** | IAM/IGA, access requests, role assignments | API/service/PDP/PEP, workflow engine |
| **Strength** | Prevents toxic role combinations upfront | Flexible when work requires multiple functions |
| **Limitation** | May over-block when scopes differ | Unsafe if any execution path bypasses the check |

**SSD and DSD do not replace each other.** For high-impact actions, an organization may use both: prevent conflicting role assignments upfront and verify the actor at each step in the API.

## 5. Duty-Based and Transaction-History Conflicts

Many workflows involve more than two steps, for example:

~~~mermaid
flowchart LR
    A[Create vendor] --> B[Verify bank details]
    B --> C[Approve vendor]
    C --> D[Create payment order]
    D --> E[Approve payment]
    E --> F[Execute payment]
    F --> G[Reconcile and audit]
~~~

Policy may require:

- The **vendor creator** must not **approve that vendor**.
- The person **modifying bank account details** must differ from the person **confirming the change**.
- The **payment order creator** must not **self-approve their own order**.
- The **payment executor** must not **self-confirm reconciliation results** when the process requires independent oversight.

This is **workflow-level SoD**: the decision depends on the **specific object and the history of who performed prior steps**, not static permissions alone.

### Why Checking the Creator Alone Is Not Always Enough

An invoice may be created by a service account, imported from an external system, or submitted via a delegate. In those cases, record **human actor, initiating principal, delegatedBy, responsible owner, and transaction provenance** appropriately so a bot cannot mask the real approver.

**Business history data must be protected from unauthorized modification**; otherwise an attacker could alter createdBy and then self-approve.

## 6. Distinguishing Role-Level and Permission-Level Conflicts

Many systems start with a rule like "Role A must not go with Role B." That is easy to implement but can miss cases where **the same permission is granted through a different role**.

Example:

| Role | Permissions |
|---|---|
| **PROCUREMENT_CREATOR** | vendor.create, vendor.edit |
| **FINANCE_APPROVER** | vendor.payment.approve |
| **PROCUREMENT_SUPERUSER** | vendor.create, vendor.edit, vendor.payment.approve |
| **AUDIT_VIEWER** | vendor.read, payment.read |

A rule forbidding only **PROCUREMENT_CREATOR + FINANCE_APPROVER** fails to stop a user holding **PROCUREMENT_SUPERUSER** from holding both permissions. You must compute each subject's **effective permission set**.

### Design Principles

1. Identify the **truly sensitive permissions/actions**.
2. Enumerate roles, groups, policies, and direct grants that can confer them.
3. Check **role hierarchies, group nesting**, and mappings at target applications.
4. Compute the **scope of each permission**, rather than treating permissions as plain strings.
5. Enforce rules before granting additional access **and** when out-of-band permission changes are detected.
6. Enforce **dynamic SoD at the resource server** for operations requiring per-transaction separation of duties.

**Role names alone are insufficient grounds to conclude conflict or non-conflict.**

## 7. Effective Permissions: Real Access Across Multiple Paths

A person may receive **payment.approve** through Group A, and **vendor.create** from local account B, even though IGA sees only one role, FINANCE_READER.

~~~mermaid
flowchart TD
    P[Person / Identity ID] --> A[IdP account]
    P --> B[Local application account]
    A --> G[Group: Finance Approvers]
    G --> R[Role: Payment Approver]
    R --> PAY[payment.approve]
    B --> DG[Direct grant: Vendor Editor]
    DG --> VEN[vendor.create]
    PAY --> SOD[SoD conflict evaluation]
    VEN --> SOD
~~~

Evaluating solely from roles in an **IdP token** can miss conflicts in **SaaS local roles, cloud IAM, databases, or service accounts**.

### Permission Sources to Inventory

| Source | Example | Concern |
|---|---|---|
| **Direct RBAC role** | FINANCE_APPROVER | Requires knowing real permission mapping |
| **Role hierarchy** | ADMIN inherits FINANCE_APPROVER | Can grant permissions implicitly |
| **Nested group** | Group A is a member of Group B | Multi-hop inherited access |
| **Direct grant** | User granted SELECT directly | Outside the role catalog |
| **SCIM Group** | Group.members in SaaS | Target mapping may differ from IdP |
| **Local admin** | Account in a legacy application | Not subject to automatic IdP disable |
| **Cloud IAM** | Resource-scoped role binding | Requires conditions and scope |
| **PAM/JIT** | Eligible + Active privileged grants | Must distinguish activation capability from running rights |
| **Delegation/ReBAC** | Delegated approver | Time-bound relationship |
| **Token/session** | Stale claims still in a JWT | Effective runtime rights may differ from desired state |

**A complete conflict assessment must state its coverage level.** If local grants in a SaaS app cannot be read, you cannot conclude "no conflicts remain" across the entire environment.

## 8. Scope and Conditions: Same Permission Name Does Not Automatically Mean Conflict

A permission typically carries an **action and a scope**:

\[
Grant = (Subject,\ Action,\ ResourceScope,\ EffectiveInterval,\ Conditions)
\]

Two permissions conflict only when **control scopes intersect** or when policy forbids the combination enterprise-wide.

Examples:

| Permission 1 | Permission 2 | Assessment |
|---|---|---|
| vendor.create in tenant A | vendor.payment.approve in tenant A | May conflict under static SoD |
| vendor.create in tenant A | vendor.payment.approve in tenant B | Do not assume conflict if tenants are genuinely isolated |
| invoice.create in team X | invoice.approve in team X | May require dynamic SoD per invoice |
| deployment.author in dev | deployment.release in prod | Requires reviewing CI/CD workflow and policy |
| user.assignRole for team A | accessReview.certify for team B | Depends on review scope and SoD policy |
| report.read | report.export | Does not inherently conflict; export may still require separate approval |

### Risk of Incorrect Tenant Assumptions

Two tenants may be distinct in data, yet an **admin role may carry organization-wide scope**, or the system may allow cross-tenant capabilities. Assuming "different tenants, so no overlap" can be wrong.

**Scope must come from trusted sources and be enforced at the target**, not solely from client-supplied request fields.

### Temporal Conditions

Two permissions granted in non-overlapping time windows might not create a **concurrent conflict**, yet **tokens, sessions, background jobs, issued credentials**, and transaction history still need control. DSD can still forbid someone from approving an object they created **prior to a role change**.

## 9. SoD Conflict Matrix

A core step is building an **SoD rule catalog** or **conflict matrix** over **business permissions**, then mapping to technical entitlements.

| Rule ID | Permission A | Permission B | Control Type | Scope and Notes |
|---|---|---|---|---|
| **SOD-FIN-01** | vendor.create | vendor.payment.approve | Static or hybrid | Same legal entity |
| **SOD-FIN-02** | invoice.create | invoice.approve | Dynamic | Same invoice or same creator subject |
| **SOD-IAM-01** | user.assignRole | accessReview.certifyOwnGrant | Static/workflow | Same subject/grant |
| **SOD-DEP-01** | release.author | release.approve | Dynamic | Same release |
| **SOD-SEC-01** | security.policy.edit | security.policy.publish | Workflow | Policy changes require independent review |
| **SOD-OPS-01** | backup.delete | backup.recovery.verify | Contextual | Requires separated authority per policy |
| **SOD-PAY-01** | payment.initiate | payment.approve | Dynamic | Same payment/transaction |

**The matrix is a design illustration**, not a mandatory SoD rule set for every enterprise. Organizations must define scope, risk level, and targets, because smaller processes may use approved compensating controls.

### Recommended Metadata per Rule

- **ruleId, title, businessOwner, securityOwner**.
- **action/permission identifiers** and corresponding technical entitlements.
- **type**: assignment/static, activation/dynamic, workflow, cross-system.
- **resourceScopeMatch**: same tenant, same legal entity, same invoice, same project.
- **subjectResolution**: same personId or same account, delegated/impersonation rules.
- **severity/riskTier, prevention requirement, response SLA**.
- **effectiveFrom/effectiveUntil** of the rule.
- **approved exceptions** with owner and expiry.
- **policyVersion, test cases, and audit expectations**.
- **rationale** regarding business risk, not merely "two similar role names."

A conflict matrix lacking owners or unmaintained as application permissions evolve produces both false positives and false negatives.

## 10. Multi-Permission Conflicts, Not Just A–B Pairs

Some risks emerge only when **three or more permissions** are combined.

Example:

- **customer.bankAccount.edit**.
- **payment.initiate**.
- **payment.approve**.

An individual holding the first two permissions might not be able to complete fraud alone, yet adding the third completes a **dangerous operational chain**. Policy may define a **forbidden set** of three permissions or multiple business-step rules.

### Modeling Approach

~~~text
Rule SOD-PAY-CHAIN-01:
  subjectScope: sameNaturalPersonAcrossAccounts
  forbiddenCombination:
    - customer.bankAccount.edit
    - payment.initiate
    - payment.approve
  resourceConstraint: sameLegalEntityOrLinkedPaymentFlow
  response: DENY_NEW_GRANT_OR_ESCALATE
~~~

This is an **illustrative DSL**, not a standard language of any product.

### Do Not Check Only Newly Requested Pairs

When an access request asks for the third permission, the system must compute the **post-grant permission set**:

\[
EffectiveAfter = EffectiveBefore \cup RequestedGrants
\]

Then evaluate **all relevant rules**, rather than comparing the new role against only a single existing role.

### Indirect Roles and Control Permissions

A **user.assignRole** permission can let a user grant themselves permission B even if they do not yet hold B. Threat modeling should cover **authorized escalation capabilities** and approval workflows, not only static permission lists.

## 11. Detecting Conflicts via Permission Graphs

Organizations can model access as a graph:

- Person → Account.
- Account → Group.
- Group → Role.
- Role → Permission.
- Permission → Action/Resource.
- Person → Delegation/JIT Grant.
- Transaction → CreatedBy/ApprovedBy.
- Permission A ↔ Permission B per SoD rule.

~~~mermaid
flowchart LR
    PERSON[Person identity] --> ACC1[IdP account]
    PERSON --> ACC2[Local account]
    ACC1 --> G[Group A]
    G --> PA[Permission A]
    ACC2 --> RB[Role B]
    RB --> PB[Permission B]
    RULE[SoD Rule: same scope] --> EVAL[Conflict evaluator]
    PA --> EVAL
    PB --> EVAL
    JML[Relationship and lifecycle] --> EVAL
    SCOPE[Tenant, project, resource] --> EVAL
    EVAL --> DEC[Conflict finding or Permit]
~~~

**Graphs are very useful for effective permissions and provenance**, yet do not replace runtime policies when a rule depends on **transaction state or who performed a prior step**.

### Complex Cases

- Deeply nested groups may contain cycles or special inheritance semantics.
- One person may hold multiple accounts across different applications.
- Identically named permissions may behave differently across SaaS apps.
- Permissions may carry conditional scopes or deny policies.
- Roles allowing token creation, user invitations, or policy modification enable indirect escalation.

**Effective permission resolution must reflect the target system's semantics**, not plain string concatenation of group names.

## 12. Permission Conflict Detection Pipeline

A detection pipeline can include:

1. **Inventory identities and accounts:** personId, relationshipId, workloadId, target account IDs.
2. **Collect grants:** roles, groups, direct permissions, cloud policies, delegations, JIT.
3. **Normalize permissions:** map technical entitlements to business actions.
4. **Resolve inheritance:** nested groups, role hierarchies, ownership/relationships, scopes.
5. **Compute effective permissions:** active rights with applicable conditions and expiries.
6. **Apply SoD rules:** check forbidden combinations, scope overlap, subject identity.
7. **Incorporate workflow history:** check dynamic SoD on in-flight transactions.
8. **Generate findings:** ruleId, scope, grant source, severity, and evidence.
9. **Assign owner:** Security, application owner, or business owner handles triage.
10. **Remediate:** deny new grant, remove excess access, apply JIT or approved exception.
11. **Readback:** verify the target no longer has an effective conflict per policy.
12. **Monitor drift:** repeat upon JML, entitlement, role mapping, or policy changes.

### Event-Driven and Periodic Detection

| Mechanism | Timing | Strength | Limitation |
|---|---|---|---|
| **Pre-grant check** | Before granting new role/permission | Stops conflicts at the source | Misses out-of-band grants |
| **Pre-activation** | Before JIT/PAM activation | Reduces temporary conflicts | Depends on current data |
| **Runtime check** | When user executes action | Enforces dynamic SoD on transactions | Must cover all APIs/consumers |
| **Scheduled scan** | Daily/weekly/quarterly by risk | Finds drift and legacy accounts | Has detection latency |
| **Event-triggered scan** | On Mover/Leaver or role changes | Responds rapidly to lifecycle events | Events may be lost or out of order |
| **Access review** | During campaigns/attestations | Includes business owner sign-off | Does not replace runtime blocking |

**A batch SoD scan run once per quarter cannot protect a payment executed today.** Preventive or runtime controls are required for sensitive conflicts.

## 13. Pseudocode for Pre-Grant Conflict Checking

Illustrative algorithm:

~~~text
function evaluateProposedGrant(subjectId, proposedGrant):
    subject = loadTrustedSubject(subjectId)
    relationship = loadCurrentAuthoritativeRelationship(subject)

    if not relationship.isActiveFor(proposedGrant.effectiveWindow):
        return DENY_LIFECYCLE

    existing = resolveEffectiveGrantsAcrossInScopeSystems(subject)
    prospective = union(existing, [proposedGrant])

    for rule in activeSoDRules():
        applicableGrants = filterByActionsAndConditions(
            prospective, rule.requiredActions, rule.conditions
        )

        if not allRequiredActionsPresent(applicableGrants):
            continue

        if not scopesOverlapAsDefined(rule, applicableGrants):
            continue

        if not temporalConditionsConflict(rule, applicableGrants):
            continue

        if rule.type == STATIC:
            return DENY_OR_ESCALATE(rule.id, evidence(applicableGrants))

        if rule.type == DYNAMIC:
            return ALLOW_ASSIGNMENT_WITH_RUNTIME_GUARD(rule.id)

    return PERMIT_IF_OTHER_AUTHORIZATION_POLICIES_ALLOW
~~~

This is **conceptual pseudocode**, not defining standard semantics for any specific engine. With multiple rules, you must not **return Permit early** when the first rule does not match; all relevant rules and mandatory deny conditions must be evaluated.

### Why Distinguish DYNAMIC?

A dynamic rule may **not forbid assigning two roles together**, yet require the backend to verify creator/approver at action time. If the application lacks a reliable runtime guard, the system may need static denial or another design to prevent bypass.

### Handling Missing Data

If effective grants cannot be loaded or tenant/scope cannot be verified for privileged access, **do not grant broad access by default**. Record an **INDETERMINATE/NEED_REVIEW** outcome per workflow and, in emergencies, use a pre-designed break-glass path.

## 14. Java Example: Scope-Aware Static Conflict Detection

The following Java snippet illustrates checking **whether two actions are concurrently forbidden and intersect in scope**. This is a simple educational example, not a production implementation.

~~~java
import java.util.List;
import java.util.Set;

record Grant(
        String subjectId,
        String action,
        String tenantId,
        String legalEntityId,
        boolean active
) {}

record ConflictRule(
        String ruleId,
        Set<String> forbiddenActions,
        boolean sameTenantRequired,
        boolean sameLegalEntityRequired
) {}

public final class SodChecker {
    public static boolean conflicts(
            List<Grant> grants, ConflictRule rule
    ) {
        for (int i = 0; i < grants.size(); i++) {
            Grant left = grants.get(i);
            if (!left.active()) continue;

            for (int j = i + 1; j < grants.size(); j++) {
                Grant right = grants.get(j);
                if (!right.active()) continue;

                if (!left.subjectId().equals(right.subjectId())) {
                    continue;
                }

                // Example handles only forbidden pairs of exactly two actions.
                if (rule.forbiddenActions().size() != 2) {
                    throw new IllegalArgumentException("Pair rule required");
                }
                if (!rule.forbiddenActions()
                        .equals(Set.of(left.action(), right.action()))) {
                    continue;
                }

                if (rule.sameTenantRequired()
                        && !left.tenantId().equals(right.tenantId())) {
                    continue;
                }

                if (rule.sameLegalEntityRequired()
                        && !left.legalEntityId()
                                .equals(right.legalEntityId())) {
                    continue;
                }

                return true;
            }
        }
        return false;
    }
}
~~~

### Limitations to Keep in Mind

- The example compares only **two actions**, without supporting three-permission forbidden sets, role hierarchies, or deny policies.
- It lacks **time windows/expiries**, so the active flag must be computed from trusted sources prior to calling.
- Checking **tenantId/legalEntityId by equality** is simplified; production systems may use hierarchical scopes, wildcards, or cross-tenant grants.
- **subjectId must map properly to the person/workload**. Two local accounts belonging to one person must not be treated as two individuals solely because their usernames differ.
- Set.of cannot represent a pair of two identical actions; if policy requires "same action on two resources," a different model is needed.
- It does not handle **nulls**, corrupt metadata, PIP errors, race conditions, or evaluating across all conflict rules.
- **Runtime dynamic SoD** such as preventing invoice self-approval must still be checked in the business service.

A production-ready approach uses a **policy model with explicit scope semantics, trusted data sources, comprehensive tests, and enforcement across every execution path**.

## 15. Runtime Dynamic SoD: Preventing Invoice Self-Approval

Consider an API:

~~~http
POST /api/invoices/INV-873/approve HTTP/1.1
Host: finance.example.org
Authorization: Bearer <REDACTED_ACCESS_TOKEN>
Content-Type: application/json
~~~

A logical policy:

~~~text
permit(invoice.approve) only if
    subject.lifecycleState == ACTIVE
    and subject.hasPermission("invoice.approve")
    and subject.tenantId == invoice.tenantId
    and invoice.state == SUBMITTED
    and subject.id != invoice.createdBy
    and invoice.amount <= subject.approvalLimit
    and currentSession.meetsAuthenticationPolicy
~~~

Points to observe:

1. **invoice.createdBy** comes from a trusted database, never trusting request JSON.
2. **subject.id/permission** comes from a verified session/token and current entitlements.
3. **state SUBMITTED** must still hold at commit time, not just at read time.
4. **Do not check only the HTTP POST route**; the actual action must be **invoice.approve** on this invoice.
5. If delegation is used, both the **actual acting principal** and the delegator must be known.
6. Control **concurrency/TOCTOU** using appropriate transactions/locking.
7. If an API allows direct editing of **status=APPROVED**, block that bypass path.
8. Audit must record actor, resource, outcome, and policy decision.

**An approver holding RBAC permission invoice.approve is still barred from self-approving their own invoice** when dynamic SoD forbids it.

## 16. Preventive, Detective, Corrective, and Compensating Controls

Conflicting permissions require layered controls:

| Type | Objective | Example |
|---|---|---|
| **Preventive** | Block before conflicting access is granted or used | SoD policy denies the second grant |
| **Detective** | Detect improper permissions that already exist | Scheduled conflict scan, audit alerts |
| **Corrective** | Remove or remediate conflicting permissions | Revoke role, narrow scope, invalidate tokens |
| **Compensating** | Reduce risk when standard full segregation is infeasible | Independent oversight, dual approval, JIT, and audit |
| **Governance** | Keep rule catalog accurate with owners | SoD matrix reviews and role mining |
| **Verification** | Prove policy-violating access is blocked | Target readback and negative action tests |

### Why Not Use Detective Controls Alone?

An end-of-day scan will not stop a fraudulent payment executed at 10:00. Conversely, IAM-only preventive checks miss **direct grants outside IAM or tokens carrying stale claims**. Controls must be combined according to risk and architecture.

### Compensating Controls Are Not a Bypass Button

When duties cannot be separated due to small team size, the organization may use **independent post-transaction review, transaction limits, JIT, two-person approval, or tamper-resistant logs**. Yet this requires a **risk owner, justification, scope, duration, and effectiveness verification**. If policy specifies a hard deny, exceptions must not be added to evade a mandatory rule.

## 17. Exception Management for Conflicting Permissions

An SoD exception should have structured data rather than just a note saying "allowed because urgent":

~~~json
{
  "exceptionId": "sod-ex-20261123-019",
  "ruleId": "SOD-FIN-01",
  "subjectId": "person-2046",
  "relationshipId": "employment-2046-v1",
  "conflictingActions": [
    "vendor.create",
    "vendor.payment.approve"
  ],
  "scope": {
    "legalEntityId": "company-vn-01",
    "maxAmountMinor": 5000000
  },
  "reason": "Small branch during process transition window",
  "riskOwnerId": "risk-owner-821",
  "securityReviewId": "sec-review-20261123-071",
  "compensatingControls": [
    "INDEPENDENT_POST_TRANSACTION_REVIEW",
    "JIT_APPROVAL_WINDOW",
    "ENHANCED_AUDIT_ALERT"
  ],
  "validFrom": "2026-11-23T09:00:00+07:00",
  "validUntil": "2026-12-07T09:00:00+07:00",
  "status": "PENDING_RISK_ACCEPTANCE"
}
~~~

This is an **illustrative model**, not a SCIM, OIDC, or XACML standard.

### Exception Handling Sequence

1. Verify the rule and **why it cannot be immediately resolved through narrower access design**.
2. Analyze impact/frequency and abuse potential.
3. Identify an **authorized risk owner** along with appropriate Security/business owners.
4. Propose compensating controls with **enforcement points and verification methods**.
5. Restrict **resource scope, amount, duration, and beneficiary**.
6. Approve per policy; **PENDING_RISK_ACCEPTANCE does not authorize access**.
7. Enable properly scoped enforcement once approved.
8. Monitor usage, alerts, and review prior to expiration.
9. Revoke/retire the exception upon expiry or after Mover/Leaver.
10. Read back any residual permissions or sessions.

**Do not allow SoD exceptions to renew indefinitely simply because no one remediates them.** Nor does an exception protect an actual action if the PEP/target fails to check applicable conditions.

## 18. Conflicting Permissions in Access Request and Approval Workflows

When a user requests a new entitlement, the system must evaluate **post-grant effective permissions**, not only the requested role.

### Illustrative Flow

~~~mermaid
sequenceDiagram
    participant U as Requester
    participant IGA as Access Request / IGA
    participant SOD as SoD Policy Engine
    participant OWNER as Owner / Security
    participant TARGET as App / SCIM / PAM
    U->>IGA: Request new permission + scope + reason
    IGA->>IGA: Verify beneficiary / JML / eligibility
    IGA->>SOD: Existing + proposed effective grants
    SOD-->>IGA: No conflict / Conflict finding
    alt Conflict exists
        IGA->>OWNER: Review / reject / scope-reduction option
        OWNER-->>IGA: Authorized decision and conditions
    end
    IGA->>SOD: Revalidate before fulfillment
    SOD-->>IGA: Decision based on latest state
    IGA->>TARGET: Provision if permitted
    TARGET-->>IGA: API result / target observed state
    IGA->>IGA: Readback + audit + reconciliation
~~~

### States to Distinguish

- **REQUESTED:** access requested, not yet approved.
- **SOD_CHECKED:** conflicts evaluated on a given snapshot.
- **APPROVED/CONDITIONAL:** decision granted with conditions, not yet verified at target.
- **PROVISIONING:** connector actively executing.
- **VERIFIED:** access matches approved scope and creates no prohibited conflict within coverage.
- **PARTIAL/FAILED:** discrepancy remains or cannot be verified.

### Preventing Stale Approvals

If a request is approved at 09:00 but at 09:05 the subject receives another role, the 09:00 SoD check may no longer hold. **Re-evaluation before fulfillment and versioning/fencing** are required to prevent policy-violating grants.

**Manager approval does not replace an SoD check.** Managers confirm business need, whereas SoD rules may require independent Security/risk owners and hard denials.

## 19. Conflicting Permissions in Access Review / Certification

**Access reviews** surface existing permission combinations and confirm whether each permission remains needed.

Reviewers should see:

- **Conflicting permission pairs/sets** along with SoD rule IDs.
- Which **role/group/direct grant** each permission comes from.
- Whether **scopes and effective dates** overlap.
- Employment relationships and permissions changed since the last review.
- Actions actually performed, and whether they involved the same transactions.
- Whether a **valid exception** exists versus an unapproved note.
- Which systems lack adequate readback or logging.

### Review Decisions

| Review Decision | When Appropriate | Next Required Action |
|---|---|---|
| **REVOKE** | Access no longer has a valid basis | Remove grant and verify target |
| **MODIFY** | Keep function but narrow scope | Replace role/grant, check residual access |
| **RETAIN** | Justified and compliant with current policy | Store evidence, review next cycle |
| **NEED_MORE_INFO** | Permission or owner is unclear | Investigate, do not auto-certify |
| **ESCALATE** | SoD conflict or privileged grant | Route to Security/risk owner |
| **EXCEPTION_REQUESTED** | Cannot separate immediately | Time-bound risk acceptance workflow |

**A RETAIN decision from a past review cycle must not reopen permissions revoked by Leaver/Mover.** Reviewers must inspect the current snapshot and **active JML version**.

## 20. SoD and RBAC: Preventing Role Explosion Without Merging Dangerous Roles

RBAC aids role management, yet **role explosion** often scatters conflicting rights across many variants:

~~~text
finance_checker_north_prod
finance_checker_north_legacy
finance_checker_south_prod
payment_authorizer_special
vendor_creator_project_a
~~~

This must not be solved by creating a single **FINANCE_ALL** role containing every permission; that increases SoD risk.

### Recommended Design

- Define functional **business roles**, e.g., PAYMENTS_CREATOR and PAYMENTS_APPROVER.
- Keep **actions and SoD rules** explicit; handle tenant/region scope via policy when supported.
- Separate SaaS **technical entitlements** from business roles.
- Apply **ABAC/ReBAC** for resource scope, ownership, and project membership.
- Evaluate SoD at **permission-level after inheritance**, not only by role names.
- For rare, privileged needs, consider **JIT/temporary access** rather than permanent bespoke roles.
- Audit **role hierarchies** to prevent a senior role from inheriting both conflicting functions.

**Minimizing role count is not the sole goal**: the role model must remain certifiable and never merge duties required to remain independent.

## 21. PBAC/ABAC and Conflict Scope Evaluation

A **Policy-Based Access Control (PBAC)** engine can combine **RBAC, ABAC, ReBAC, and SoD** for decisions.

Conceptual rule example:

~~~text
deny if
    subject.lifecycleState != ACTIVE

deny if
    action == "invoice.approve"
    and resource.createdBy == subject.identityId

deny if
    action == "vendor.payment.approve"
    and subject.hasActivePermission(
        "vendor.create",
        legalEntityId = resource.legalEntityId
    )
    and policy.forbidsSameSubjectHoldingBoth

permit if
    otherAuthorizationConditionsPass
    and noMandatoryDenyApplies
~~~

This is **pseudocode**, not Rego, Cedar, or XACML syntax. Allow/deny rules must have clear **combining semantics**, especially across multiple policies.

### Attribute Trust Is Mandatory

- **createdBy** from an immutable/controlled database.
- **identityId/relationshipId** from verified IAM/IdP.
- **role/permission** from current entitlements and target-aware mappings.
- **resource scope** from a resource registry/database.
- **time/expiry** from a trusted server clock.
- **MFA assurance** from verified IdP/session state.

**Policy cannot be sound if critical attributes are spoofed by clients or stale after Mover/Leaver.**

## 22. Conflicting Permissions in JIT/PAM/PIM and Privileged Access

JIT reduces **how long privileges are held**, yet does not eliminate conflicts by itself.

An engineer may be **eligible** for both **change.author** and **production.deploy**. If policy forbids **concurrent activation** or self-approving one's own release, the broker/PDP must check at activation and runtime.

| Scenario | SoD Question | Mitigation |
|---|---|---|
| Eligible for two conflicting roles | Is eligibility itself forbidden or only Active? | Per static/dynamic SoD policy |
| Activate Role B while A is active | Do scopes and durations overlap? | Deny activation or revoke A first |
| PAM privileged session | Who is actually operating? | Session brokering, per-command audit |
| CI/CD production deploy | Did the change author self-approve the release? | Independent approval and provenance |
| Break-glass | Is there an approved emergency path? | Scope, expiry, alert, post-review |
| Token retaining old role | Does practical conflict persist after revoke? | Token/session invalidation or runtime checks |

### Eligible vs. Active

- **Eligible**: may request role activation.
- **Active**: permission currently in effect within time and condition bounds.
- **Expired/Revoked**: grant no longer provides basis for actions.

A **static SoD** policy may forbid even eligibility when self-activation lacks controls. A **dynamic SoD** policy may permit eligibility for two roles while forbidding concurrent activation or performing two steps on the same object.

### JIT Does Not Replace Human Independence

Someone authoring for 10 minutes and then approving in the next 10 minutes can still violate **dynamic SoD on the same release**, even without holding both roles simultaneously. **Action history** must be stored and checked.

## 23. Conflicting Permissions in the Joiner Lifecycle

**Joiners** typically receive baseline roles followed by duty-specific entitlements. SoD should be applied **before** completing provisioning.

### Safe Flow

1. HRIS/contract authority establishes **personId, relationshipId, job function, effectiveAt**.
2. Identity proofing and enrollment link the right account/credentials.
3. IAM/IGA computes **birthright access** and functional business roles.
4. Check **post-assignment effective permissions** and relevant SoD rules.
5. Grant additional entitlements only after required approvals/SoD checks.
6. IdP/SSO authenticates the user; SCIM/APIs provision accounts/groups.
7. Applications enforce runtime dynamic SoD on actions.
8. Reconciliation confirms accurate access with no out-of-policy toxic combinations.

### Do Not Copy All Peer Permissions

A predecessor may hold **direct grants, exceptions, or JIT eligibility** from prior projects. Copying every role can give the newcomer conflicting rights on day one even though their job description does not require them.

### Before effectiveAt

An account prepared ahead of time does not mean sensitive rights should be usable immediately. SoD and lifecycle policies must evaluate **effective dates**, not merely whether the account exists.

## 24. Conflicting Permissions in the Mover Lifecycle

**Movers** are a common source of **privilege accumulation**, because many systems only add new roles and forget to remove old ones.

Example: Lan moves from **Procurement** to **Finance Payments**:

| Permission | Before Mover | Desired After Mover | Conflict if Not Removed |
|---|---|---|---|
| vendor.create | Held in Procurement | Revoke | Combines with payment.approve |
| vendor.editBankAccount | Held per duty | Revoke | Combines with initiate/approve |
| payment.read | None | Grant | Typically requires Finance scope |
| payment.approve | None | Only after approval | Requires SoD check against prior rights |
| procurement.admin | Held via legacy group | Revoke | Could still create vendors |

### Conflict-Checking Mover Workflow

1. Receive **Mover event** from an authoritative source with sourceVersion.
2. Compute **desired permissions** for the new job/relationship.
3. Compute **observed effective permissions** at targets, including nested groups/direct grants.
4. Identify old rights to remove and **conflicts with new rights**.
5. Determine **revoke-before-grant** ordering when overlap windows must be avoided.
6. Grant new access after approvals and policy checks.
7. Check tokens/sessions/PAM grants still holding old rights.
8. Reconcile that old actions are blocked and new actions are permitted only within scope.
9. Open a finding when a connector fails to revoke completely.

### Race Conditions

Jobs granting FINANCE_APPROVER and revoking PROCUREMENT_CREATOR may run asynchronously. If the new grant activates before the old revoke completes, the user experiences a **toxic combination window**. For severe conflicts, enforce sequencing, versioning/fencing, PEP blocking policies, or appropriate temporary compensating controls.

**A Mover is not complete merely because the new role appears.** Old conflicting rights must be proven no longer effective.

## 25. Conflicting Permissions in the Leaver Lifecycle

When an employment/engagement relationship ends, the objective is **preventing all ungrounded actions**, rather than addressing only a single SoD pair.

### Layers to Revoke

| Layer | Residual Risk | Mitigation |
|---|---|---|
| **HRIS/IGA** | Identity relationship ended yet desired state unchanged | Process Leaver event with proper version/effectiveAt |
| **IdP/SSO** | Only new logins blocked, SP sessions persist | Disable and handle active sessions |
| **SCIM/App** | Users/Groups/direct grants remain at target | Deactivate/remove entitlements and read back |
| **PAM/PIM** | Privileged grants/sessions remain Active | Revoke and terminate sessions |
| **OAuth/JWT** | Old access tokens carry roles/scopes | Revocation/introspection mechanisms, policy checks |
| **Local account** | Accounts bypassing IdP | Direct disable and inventory |
| **API key/SSH key** | Independent credentials | Revoke/rotate per scope |
| **Policy cache** | Old permissions still Permit | Invalidate or bound TTL appropriately |
| **Audit/reconciliation** | Unknown whether actions still work | Negative tests/readback and findings |

**Do not wait for an SoD campaign or access review to end before processing a Leaver** if policy requires cutting off access at termination effective time.

### One Person with Multiple Relationships

If one individual has two relationships with different active/expired states, determine **which rights belong to the terminated relationship**. SoD should also evaluate **the same natural person** when policy requires, preventing using two accounts to evade conflict rules. However, do not erroneously delete valid rights of another relationship without evaluation.

### Rejoiner

A returning employee must not automatically receive old roles/conflicting permissions based on sharing an email. Verify the new relationship, recompute baseline/SoD, and verify target accounts do not restore historical direct grants.

## 26. How Identity Proofing, IdP, and SSO Affect SoD

Applying SoD to **the same individual** requires solving **person–account linking** accurately.

### Abuse Paths

- An individual holds both an **employee** account and a **contractor** account.
- Email addresses are **changed or reused**, creating wrong mappings.
- An admin holds a **privileged account** separate from their user account.
- A user holds a local SaaS account unlinked from the IdP.
- An account is **delegated/impersonated** to perform actions.
- Shared accounts obscure the real actor.

### Rules

1. Use an **immutable person/identity ID** from an authoritative source.
2. Link exact **target account IDs**, not only usernames/emails.
3. Track **relationship ID** to know the basis of every entitlement.
4. For separate privileged accounts, maintain a **link to the human owner** and session actor.
5. Do not use **shared accounts** for SoD steps requiring individual accountability.
6. IdP/SSO only authenticates the subject; SoD policies still need permission data and business history.
7. Account lifecycle and credential revocation must follow the right relationship and timing.

**Strong MFA does not eliminate conflicting permissions**: a properly authenticated user still must not self-approve a transaction they created if policy forbids it.

## 27. SCIM and Entitlement Mapping When Removing Conflicting Permissions

SCIM 2.0 is commonly used to sync **Users and Groups**. A conflict may be remediated by removing a **Group.members** membership at the target.

Example: a review outcome requires removing Lan from group VENDOR_CREATOR in a SaaS app:

~~~http
PATCH /scim/v2/Groups/group-vendor-creator HTTP/1.1
Host: procurement.example.org
Authorization: Bearer <REDACTED_CONNECTOR_TOKEN>
Content-Type: application/scim+json
~~~

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"user-2046\"]"
    }
  ]
}
~~~

This syntax follows SCIM PatchOp; confirm **the service provider supports PATCH/valuePath filters** and the exact Group path. **SCIM User.groups in the core schema is typically read-only**, so modifying that attribute must not be assumed as a generic way to remove access.

### What to Verify After PATCH?

- Correct **User ID/Group ID/tenant**.
- Membership no longer exists at the target.
- **vendor.create** no longer comes from another role/direct grant.
- Cached authorization or old sessions/tokens do not continue to Permit.
- SoD evaluator recomputes effective permissions against the new state.
- If access persists, open a **PARTIAL/OPEN finding** rather than closing the conflict based on HTTP success.

**SCIM group synchronization is not an SoD policy engine.** It is an entitlement delivery/revocation path, while conflict decisions depend on policy and business data.

## 28. How OAuth/OIDC, Tokens, and Sessions Affect Conflicts

An **access token** containing scopes or role claims is issued while a user still holds access. After a Mover or SoD remediation, a JWT may still be valid by signature and exp.

Example:

- 09:00 user holds role VENDOR_CREATOR; receives an access token.
- 09:05 IAM removes the role due to conflict with PAYMENT_APPROVER.
- 09:06 API continues trusting role claims from the 09:00 token.
- 09:07 user executes **vendor.create**, creating an execution-capability conflict even though IGA assignments appear clean.

### Controls to Consider

- Token TTL proportionate to action risk.
- Accurate token **audience/scope** per API; scopes do not replace SoD or object-level policies.
- Current permission-state checks or introspection for sensitive actions.
- Revocation/denylist mechanisms, cache invalidation, and session termination per system capability.
- Never use an **OIDC ID token** as a credential for a resource server.
- Track local sessions, PATs, API keys, and background jobs independent of SSO.

**Unassigned access does not prove an existing token can no longer be used.** For high-risk conflicts, controls must verify that **the actual action is blocked**.

## 29. Non-Human Identities and Conflicting Permissions

SoD must also cover **service accounts, bots, CI/CD pipelines, workload identities, device identities, and cloud service principals**.

For example, a deployment pipeline holds permissions to:

- **deployment.artifact.create**.
- **deployment.policy.override**.
- **deployment.production.release**.

If the same pipeline can build an artifact, override check policies, and release to production without independent approval, the organization can lose software supply-chain control.

### Questions to Ask

| Component | Verification |
|---|---|
| **Workload identity** | Registry, client ID, owner, and scope |
| **Action permissions** | Can it alter both the build artifact and approval gates? |
| **Credentials** | Managed identity/federation or shared secret? |
| **Pipeline provenance** | Who triggered, who approved, does the artifact have integrity? |
| **Approval independence** | Is the reviewer truly independent of the change creator? |
| **Resource scope** | Is CI/CD scoped to one service/environment or cloud-wide? |
| **Time limit** | Standing role or short-lived token/grant? |
| **Owner lifecycle** | When the owner leaves (Leaver), does the workload get a new owner and review? |

### Do Not Apply Human SoD Mechanically to Workloads

A legitimate batch job may need to **read and write** the same dataset within a technical workflow; those two permissions do not automatically constitute a conflict. SoD rules must derive from **business risk and trust boundaries**, not a generic rule to "split every action."

### When an Owner Leaves (Leaver)

Do not blindly delete an approved production workload merely because its individual owner left. **Transfer ownership, inspect previously accessible secrets, rotate as needed, and review effective permissions**, while revoking human grants tied to the terminated relationship.

## 30. Contractors, Partners, Delegation, and Conflicting Permissions

Contractors may hold **guest accounts, local accounts, and federated identities**. A delegate may perform actions on a manager's behalf.

### Risks

- A contractor both **proposes changes** and **self-accepts** their own work.
- A partner holds permissions to **edit data** and **approve data** in the same project.
- A sponsor leaves (Leaver) while privileged guest entitlements remain.
- A **delegated approver** approves a request they themselves created.
- One individual holds both an **employee account and partner account**, causing per-account SoD scans to miss the conflict.

### Controls

1. Verify **contract/sponsor relationships and expiry** from authoritative sources.
2. Link accounts to **natural persons or workload owners** as needed for SoD.
3. Constrain delegation by **scope, action, resource, and time**.
4. Distinguish **actingAs, onBehalfOf, and actual human actor** in audit logs.
5. Evaluate SoD on the **executing person**, not only the represented identity when policy requires.
6. Revoke access when contracts/delegations end and verify targets.

**Valid delegation is not permission to bypass SoD**: the delegate must still satisfy independence constraints.

## 31. Audit Trail and Conflicting-Permission Evidence

An SoD finding record should answer:

> Which conflict was detected, for which subject/resource/scope, where did each permission originate, under which rule/policy version, how was it handled, and what is the effective access state now?

### Illustrative JSON Event

~~~json
{
  "findingId": "sod-20261123-031",
  "ruleId": "SOD-FIN-01",
  "policyVersion": "sod-finance-v7",
  "subjectId": "person-2046",
  "relationshipId": "employment-2046-v1",
  "conflictingPermissions": [
    {
      "action": "vendor.create",
      "grantSource": "group:procurement-vendor-creator",
      "targetSystem": "procurement-saas"
    },
    {
      "action": "vendor.payment.approve",
      "grantSource": "role:finance-payment-approver",
      "targetSystem": "payments-api"
    }
  ],
  "scope": {"legalEntityId": "company-vn-01"},
  "severity": "HIGH",
  "detectedAt": "2026-11-23T09:16:00+07:00",
  "sourceVersion": "relationship-2046-v4",
  "state": "OPEN",
  "remediationOwnerId": "security-team-finance",
  "correlationId": "corr-sod-8af2"
}
~~~

This is an **illustrative internal schema**, not a standard SCIM event or XACML response.

### Connecting Events

- **GrantRequested/Approved:** new request and approving actor.
- **SoDCheckExecuted:** rule, data/as-of timestamp, outcome.
- **ConflictDetected:** permission set and source.
- **ExceptionRequested/Approved/Denied:** rationale and duration.
- **RemediationDispatched/Acknowledged:** connector, operation ID.
- **EntitlementObserved:** readback at target system.
- **ActionDenied/ActionExecuted:** actual runtime policy enforcement.
- **ConflictClosed:** evidence that effective access is safe within coverage.

### Data to Protect

Never log **passwords, access tokens, refresh tokens, private keys, MFA codes, or full sensitive transaction payloads**. Store only metadata, control read access, apply retention, and protect logs from unauthorized tampering.

## 32. Metrics and Alerting for SoD Conflict Management

| Metric | Meaning | Interpretation Caveat |
|---|---|---|
| **Open conflict findings** | Open conflicts by severity | Few findings does not prove full scan coverage |
| **New conflicts after grants** | Conflicts introduced by new provisioning | Evaluates pre-grant check coverage |
| **Mover conflicts** | Old/new permission combinations after Mover | Indicator of privilege accumulation |
| **Leaver residual conflicts/access** | Residual permissions after Leaver | Prioritize verifying effective usability |
| **Prevented activation attempts** | JIT/PAM activations blocked due to SoD | Shows policy working or misconfigured requests |
| **Dynamic SoD denied actions** | Blocked self-approvals or transaction conflicts | Review for false positives and abuse signals |
| **False positive rate** | Findings not violating policy due to scope/definition | Improve rule catalog |
| **Rule coverage** | Proportion of sensitive actions with SoD policies | Combine with endpoint coverage |
| **Unmapped entitlements** | Target permissions not mapped to actions | False-negative risk |
| **Remediation latency** | From detection to blocking policy-violating access | Measures response effectiveness |
| **Verified closure rate** | Findings closed with readback/runtime evidence | Not equivalent to merely removing role names |
| **Expired exception rate** | Expired exceptions not yet handled | Controls accumulated risk |
| **Role hierarchy drift** | Uncontrolled changes to inherited permissions | Requires re-evaluating effective permissions |
| **Cross-system mapping coverage** | Share of SaaS/cloud/local accounts inventoried | Bounds overall conclusions |

### Metrics That Should Not Be Gamed

A team can shrink finding counts by **disabling rules** or multiplying exceptions without reducing real risk. Evaluate alongside **coverage, policy validity, time-to-revoke, and negative authorization tests**.

## 33. Testing Conflicting Permissions: Positive, Negative, and Race

| Test Case | Scenario | Expected Result |
|---|---|---|
| **No conflict** | User only holds vendor.create | No finding for the pair rule |
| **Same scope, two permissions** | vendor.create + vendor.payment.approve | Conflict under SSD |
| **Non-overlapping scopes** | vendor.create tenant A, approve tenant B | No conflict if policy/tenant isolation confirmed |
| **Role hierarchy** | Superuser inherits both permissions | Must be detected |
| **Nested group** | Role A via nested group | Must be detected |
| **Direct + role grant** | Permission A direct, B via role | Must be detected |
| **Two accounts, one person** | Employee and privileged account | Must correlate per person policy |
| **Different user creates invoice** | Approver approves valid invoice | Permit if other conditions pass |
| **Self-approval** | createdBy matches approver | Deny |
| **Delegated approval** | Acting human created the invoice | Deny if SoD applies to the human actor |
| **JIT role activation** | Role A active, request conflicting B | Deny/controlled transition |
| **Historical dynamic SoD** | Creator in role A switches to role B and self-approves | Deny on same resource |
| **Mover retains old rights** | Grant Finance while Procurement rights persist | Block conflict / revoke old first |
| **Leaver** | Relationship ended yet token retains role | API must not Permit policy-violating action |
| **Retry provisioning** | Connector timeout followed by worker retry | Readback, no duplicate/regrant |
| **Stale approval** | Approval predates a recent Mover event | Re-evaluate before fulfillment |
| **Unapproved exception** | PENDING_RISK_ACCEPTANCE | Cannot be used to bypass |
| **Expired exception** | Token retains role after expiry | Deny/block action per policy |
| **PDP unavailable** | Missing SoD data for sensitive action | Do not Permit automatically |
| **Bulk action** | One request affects multiple objects | Evaluate each resource or enforce safe set check |
| **API bypass** | Call endpoint directly bypassing UI | SoD remains enforced |
| **Local account** | IGA removes role yet app keeps direct grant | Finding stays OPEN |
| **Service identity** | Pipeline self-approves deployment | Check trust boundary/human approval |
| **Cross-tenant global admin** | Org-wide scope labeled tenant A | Detect true scope rather than label |

### Testing Layers

1. **Rule unit tests:** forbidden pairs/sets, conditions, and scopes.
2. **Schema tests:** missing subject ID, tenant, expiry, or invalid enums.
3. **Entitlement mapping tests:** roles, groups, direct grants, and hierarchies.
4. **Integration tests:** IAM/IGA, HRIS, IdP, SCIM, PAM, apps, policy engine.
5. **Workflow tests:** self-approval, createdBy, duplicate/late events.
6. **JML tests:** Joiner, Mover, Leaver, Rejoiner.
7. **Concurrency tests:** grants racing revokes, approvals racing Movers.
8. **Adversarial tests:** forged resource IDs, payload fields, actingAs.
9. **Audit tests:** complete evidence without leaking secrets.
10. **Reconciliation tests:** target actually blocks access and alternate grant paths.

**Tests verifying only forbidden role names are insufficient.** Test **actual actions on specific resources**, especially dynamic SoD.

## 34. Runbook: Detecting and Handling Conflicting Permissions

### Case A — Conflict Detected During an Access Request

1. Identify **beneficiary, identity/relationship, target, action, and scope**.
2. Read current effective grants from in-scope sources.
3. Match SoD rule ID, severity, and cause.
4. If the conflict is genuine and prohibited by policy, **do not provision the new access**.
5. Consider substituting narrower permissions, revoking old rights first, or JIT workflows.
6. If an exception is needed, route to authorized risk owner/Security.
7. Revalidate right before granting and read back after granting.
8. Do not mark fulfilled while a policy-violating toxic combination exists.

### Case B — Conflict Detected During an Access Review

1. Verify reviewer authority and freshness of review data.
2. Inspect **grant source/provenance** and scope of each permission.
3. Verify current job need, role, and department.
4. Select **REVOKE/MODIFY** for unneeded rights, or escalate.
5. Execute cleanup across SCIM/API/PAM/cloud/local apps.
6. Reconcile effective permissions after changes.
7. Check active sessions/tokens holding old rights.
8. Close the finding only with appropriate evidence.

### Case C — System Still Permits Prohibited Action

1. **Prioritize blocking the risky action at the PEP/RS** as feasible.
2. Identify actor, action, resource, transaction history, and policy version.
3. Check whether runtime SoD hooks are called on every API/consumer path.
4. Verify roles, groups, direct grants, sessions/tokens, and caches.
5. Check whether resource.createdBy or other attributes can be altered by clients.
6. Open an incident and review executed transactions if abuse is possible.
7. Fix controls, run negative tests, audit, and reconcile.
8. Never treat hiding a UI button as remediation.

### Case D — Conflict After Mover or Leaver

1. Fetch the latest source JML event with version and effectiveAt.
2. Cancel grant/regrant jobs triggered by stale requests or approvals.
3. Revoke old roles and active JIT grants lacking ongoing basis.
4. Handle local sessions, JWTs/PATs/API keys, and external accounts.
5. Verify target account mapping, avoiding email as sole identifier.
6. Run controlled probes confirming no out-of-policy Permits remain.
7. Record findings with owners/SLAs for any target not yet revoked.

## 35. End-to-End Scenario: From Joiner to Leaver

Suppose **Lan** joins the enterprise in Procurement, later transfers to Finance Payments, and eventually leaves the company. The organization uses **HRIS, IAM/IGA, IdP SSO, SCIM, and a finance API with RBAC/ABAC**.

### Phase 1 — Joiner

HRIS creates personId and relationshipId for Lan. IAM assigns **VENDOR_READER** and **VENDOR_CREATOR** because Lan manages suppliers. The SoD engine checks the catalog; Lan does not hold payment.approve, so no corresponding forbidden pair is flagged. The app continues enforcing tenant and resource scope at runtime.

### Phase 2 — Out-of-Baseline Access Request

Lan requests **PAYMENT_APPROVER** to help with a short project. IAM computes prospective permissions and flags **vendor.create + vendor.payment.approve** in the same legal entity. The manager confirms business need, yet Security requires **not granting both concurrently**. The resolution is finding an independent approver or revoking vendor.create before granting the new role, depending on business needs.

### Phase 3 — Mover

Later, Lan officially moves from Procurement to Finance Payments. IAM receives the Mover event and recomputes desired state: **remove VENDOR_CREATOR**, grant **PAYMENT_READER**, and after valid approval, grant **PAYMENT_APPROVER**. Due to SCIM lag, group VENDOR_CREATOR persists for several minutes. Under strict static rules, the system must **hold/wait on granting PAYMENT_APPROVER** or block rights at the API until the old revoke is verified; do not mark Mover complete while both permissions remain effective.

### Phase 4 — Dynamic SoD

Lan receives approve permission but attempts to approve a transaction Lan initiated earlier. The API checks **transaction.createdBy** and current actor and returns **DENY** under dynamic SoD, even though vendor.create was revoked by this point.

### Phase 5 — Access Review

A quarterly campaign displays Finance entitlements plus a direct grant from a legacy system. The reviewer catches an undesired direct grant **VENDOR_EDIT_BANK_ACCOUNT**. Decision is **REVOKE**; the connector revokes it, and readback checks whether any other group/role confers the same action. The finding closes only after the action is blocked.

### Phase 6 — Leaver

Lan leaves effective immediately. The IdP disables login, SCIM deprovisions groups and accounts, PAM revokes sessions, and IAM handles OAuth tokens, PATs/API keys, and local accounts within scope. A reviewer cannot use a past RETAIN decision to restore access. SoD checks and access reconciliation confirm no access inconsistent with JML remains.

### Phase 7 — Rejoiner

If Lan returns as a Data Analyst, IAM verifies the new relationship and grants needed roles **without automatically restoring VENDOR_CREATOR/PAYMENT_APPROVER**. The SoD engine recomputes effective permissions and policies for the new job.

### Scenario Takeaways

**Conflicting permissions do not live solely in a role-pair table.** They emerge from effective permissions across multiple sources, scopes, and transaction histories, shifting on every JML event. Effective control requires spanning **preventive assignment checks through dynamic enforcement and reconciliation**.

## 36. Checklist for Designing Conflicting-Permission Controls

1. **Definition:** Does every conflict rule have a clear business rationale and owner?
2. **Classification:** Are static, dynamic, and workflow SoD distinguished?
3. **Permission-level:** Are business actions checked rather than only role-name pairs?
4. **Scope:** Are tenant, legal entity, project, resource, and environment verified from trusted sources?
5. **Natural person:** Is the same person across multiple accounts/relationships properly linked?
6. **Effective grants:** Are role hierarchies, nested groups, direct grants, delegations, and JIT included?
7. **Multi-action:** Are forbidden sets of two and more permissions supported where needed?
8. **Mapping:** Do technical entitlements across apps/cloud/DBs have clear action semantics?
9. **Catalog:** Does the SoD matrix include rule ID, version, severity, expiry, and test cases?
10. **Least privilege:** Do new roles avoid granting broad access beyond need?
11. **Access requests:** Are conflicts checked pre-grant and revalidated before fulfillment?
12. **Approvals:** Can managers not override hard denies; do Security/risk owners hold authority?
13. **Exceptions:** Do exceptions have scope, owner, duration, compensating controls, and reviews?
14. **Dynamic enforcement:** Do APIs/transactions check createdBy/actor and business state?
15. **SoD across time:** Are transaction creators blocked from self-approving after role transfers?
16. **JIT/PAM:** Are eligible vs. active states, activation conflicts, and session revocations handled?
17. **Joiner:** Are baseline/role assignments checked for SoD before taking effect?
18. **Mover:** Are old rights revoked before or in controlled coordination with new grants?
19. **Leaver:** Is access cut off without waiting for campaigns, including tokens/sessions/local credentials?
20. **Rejoiner:** Are prior roles and exceptions blocked from restoring from old relationships?
21. **Service accounts:** Do workloads have owners, narrow permissions, and clear trust boundaries?
22. **Contractors:** Are contracts, sponsors, and delegations incorporated into policy?
23. **IdP/SSO:** Are sessions/claims not treated as sole evidence of effective access?
24. **SCIM:** Are memberships removed from the right Groups/targets with readback?
25. **Policy inputs:** Are identity, tenant, resource, and time never trusted from client declarations?
26. **Concurrency:** Do retries/versions/fencing stop old jobs from re-granting access?
27. **Authorization:** Is there default deny for sensitive actions when data is missing?
28. **Reviews:** Do reviewers see SoD findings and grant provenance?
29. **Audit:** Are rule, subject, actions, source, scope, time, and remediation evidence logged?
30. **Metrics:** Are findings, coverage, false positives, and verified closures measured?
31. **Testing:** Are negative, cross-tenant, dynamic/self-approval, and race tests included?
32. **Reconciliation:** Is effective access verified at targets, including out-of-band paths?
33. **Risk closure:** Do exceptions/partial findings have owners, deadlines, and protection against KPI masking?

### Takeaways

**Conflicting permissions are the risk created when a principal holds or executes a combination of permissions that policy requires to remain segregated.** **Static SoD** controls concurrent permission assignment; **dynamic SoD** controls runtime actions, resources, and transaction history. Conflict detection must rely on **effective permissions, scope, multiple accounts, role hierarchies, nested groups, direct grants, JIT, and trusted business data**, rather than role names alone. In **Joiner–Mover–Leaver** management, **check before granting, revoke old rights on Mover, block access on Leaver, and verify at target systems**. Only by combining **RBAC/ABAC/PBAC, IdP/SSO, SCIM, PAM/JIT, approvals, SoD rules, audit, and reconciliation** can you prevent **residual access and actions violating segregation of duties**.
