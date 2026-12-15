# Hands-on Project: Running an Access Review for the IAM Identity Lifecycle

## 1. Context, Objectives, and Deliverables

An **access review** (or **access certification**) is a periodic or event-driven campaign to verify which identities hold which access permissions, whether that access is still needed, and who is authorized to approve it. Unlike simply listing accounts, a meaningful access review must flow from **actual permission inventory → KEEP/REVOKE/ESCALATE decision → revocation execution → target verification**.

Within the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, this lab ties into **Joiner–Mover–Leaver (JML)**. On Joiner, rights must fit the new role; on Mover, permissions from prior roles must not accumulate; on Leaver, all invalid access paths must be revoked. Data typically lives scattered across HRIS, IAM, Identity Provider (IdP), SSO, SCIM, RBAC/ABAC models, apps with local roles, and service accounts. Therefore, practitioners must collect and reconcile multiple sources rather than merely rubber-stamping IdP group lists.

**Deliverables to submit** include: campaign scope; identity–permission inventory and snapshot; reviewer matrix; decision evidence; remediation requests; readback and live access test results; KPI report, exceptions, and operational lessons. All exercises use a sandbox tenant, dummy identities, and assumed policies; never modify real employee permissions.

## 2. Project Business Scenario

Simulate **Northwind Labs**, using HRIS as the personnel status source, an IdP for groups and SSO, CRM supporting SCIM, a Finance system with a proprietary API, and a CI/CD bot managed as a service principal.

| Identity | Latest State | Initially Observed Access | What Needs Review |
|---|---|---|---|
| `test-join-101` | Active Joiner, Sales VN | `crm.customer.read.vn` | Does new grant follow least privilege? |
| `test-move-102` | Mover Sales → Finance | `crm.export` and `finance.report.read` | Stale Sales permission remains |
| `test-leave-103` | Effective Leaver | Local CRM account still active | Residual access |
| `test-admin-104` | Active, temporary admin access expired | `finance.payment.approve` | Overdue privilege, potential SoD violation |
| `test-contractor-105` | Contractor past project end date | Group `project-alpha` | Project access no longer valid |
| `test-bot-106` | Active CI/CD service principal | High-privilege deploy, owner departed | Owner handover and secret review |
| `test-active-107` | Active, Finance | `finance.report.read` | Valid access to KEEP |

Example **lab-approved rules**:

- Active Sales VN staff may read VN CRM customers but have no full-export permission.
- Active Finance staff may read Finance reports; old Sales access may stay only with an independent, valid, unexpired exception.
- Leavers hold zero interactive access past the revocation deadline.
- Sensitive admin/SoD rights require separate approval and time bounds.
- Service principals need a current owner and least privilege; an owner's departure is not automatically grounds to delete the bot.

SLAs and review frequencies must come from approved policy in real deployments. In the lab, set explicit deadlines via test parameters without treating simulated values as universal standards.

## 3. Designing the Review Campaign

Create campaign `review-jml-2026-q4-sandbox` scoped to the identities above and permissions in IdP, CRM, Finance, and CI/CD. Define the **snapshot** timestamp, reviewer decision deadline, and post-decision remediation deadline upfront.

~~~yaml
campaignId: review-jml-2026-q4-sandbox
environment: sandbox
scope:
  identities: [employee, contractor, service-principal]
  targets: [idp, crm, finance, cicd]
  includeDirectGrants: true
  includeNestedGroups: true
  includeInactiveAccounts: true
snapshotAt: "2026-12-06T02:00:00Z"
decisionDueAt: "2026-12-08T17:00:00Z"
reviewPolicyVersion: "lab-policy-1"
~~~

This is a campaign description sample, not a built-in API of any IAM product. Including inactive accounts in scope detects incomplete Leaver revocations; it does not mean every inactive account must have its archived data deleted.

A complete campaign must define:

1. Who/what is in scope: employees, contractors, machine identities, and privileged access.
2. Which grant sources are collected: direct grants, nested groups, local roles, and SCIM-provisioned entitlements.
3. Who decides: managers, application owners, security, or validly delegated reviewers.
4. Which decisions are allowed: KEEP, REVOKE, and ESCALATE.
5. Closure criteria: whether decisions alone close it, or remediation readback and live access checks are required.

## 4. Building an Evidentiary Inventory and Snapshot

Do not start by asking managers to bulk-click KEEP. First correlate current identity sources with actual permissions:

~~~mermaid
flowchart TD
    H[HRIS: identity status / manager] --> I[Identity inventory]
    D[IdP: groups / SSO mapping] --> G[Grant inventory]
    A[CRM / Finance: local roles / ACL] --> G
    S[Service principals / secret owner] --> G
    I --> R[Normalize identity-grant pairs]
    G --> R
    R --> V[Validate completeness / freshness]
    V --> N[Review snapshot]
    N --> O[Assign reviewer]
    O --> E[KEEP / REVOKE / ESCALATE]
    E --> P[Provision / Deprovision]
    P --> Q[Readback and access test]
    Q --> L[Evidence / findings]
~~~

Structure an inventory row as follows:

~~~json
{
  "personId": "test-move-102",
  "employmentStatus": "ACTIVE",
  "department": "FINANCE",
  "target": "crm",
  "entitlementId": "crm.export",
  "grantSource": "LOCAL_ROLE",
  "grantedAt": "2026-10-01T09:00:00Z",
  "observedAt": "2026-12-06T02:00:00Z",
  "reviewerId": "app-owner-crm",
  "policyVersion": "lab-policy-1"
}
~~~

When access arrives from multiple sources, key rows by `(subjectId, target, entitlementId, grantSource)` to avoid merging a local permission with the same permission inherited via a group. Revoking one grant source may still leave **effective entitlement** intact through another source.

### Completeness Verification Table

| Check | Question | Passing Criterion |
|---|---|---|
| Source coverage | Did every in-scope target respond? | No missing source goes unmarked |
| Pagination | Were all pages/groups collected? | Inventory count matches enumeration |
| Identity mapping | Does `externalId` point to the right person? | No two identities merged due to matching email |
| Nested groups | Were inherited rights resolved? | Effective grants accurately reflected |
| Local grants | Does the app hold direct rights outside IAM? | Local permissions appear in snapshot |
| Temporal validity | Is data accurate as of snapshot time? | Explicit timestamp and version recorded |
| Machine identity | Do bots have owner, scope, expiry? | Review rows present with owner or finding |

If the CRM connector fails, **do not** turn CRM's list into empty and conclude all access was reviewed. The appropriate state is `UNKNOWN/INCOMPLETE`, with an alert requiring re-collection.

## 5. Assigning Reviewers and Enforcing SoD

Assign reviewers per approved policy. Illustrative responsibility table:

| Target | Suggested Reviewer | Addition |
|---|---|---|
| Standard business role | Current manager | App owner consulted as needed |
| Sensitive application role | Application owner | Security if privileged scope |
| SoD exception | Independent approver | With justification and expiration date |
| Contractor | Sponsor or contract owner | Verify contract end date |
| Service principal | App/workload owner | Security reviews sensitive credentials |
| Orphan account | IAM Ops routes for handling | Never auto-confirm KEEP |

Consider `test-move-102`, who transferred to Finance while the reviewer defaulted to the former Sales manager. Verify the latest HR data or snapshot responsibility rules; if the former reviewer no longer holds authority, reassign the task to someone authorized.

Safety principles:

- Never let reviewers self-approve their own privileged access when prohibited by policy.
- If reviewer delegation exists, verify delegation source, scope, and expiration.
- Bulk approvals must enforce the same validation as individual decisions.
- Reviewer API access does not imply permission to edit any campaign; enforce campaign- and entitlement-level authorization.
- Suspended or Leaver reviewers cannot continue certifying access.

## 6. Executing KEEP, REVOKE, and ESCALATE Decisions

Have learners make evidence-based decisions:

| Identity | Entitlement | Expected Decision | Justification |
|---|---|---|---|
| `test-join-101` | `crm.customer.read.vn` | KEEP | Active Sales VN requires access |
| `test-move-102` | `crm.export` | REVOKE | Moved to Finance, no valid exception |
| `test-move-102` | `finance.report.read` | KEEP | Matches current role |
| `test-leave-103` | CRM local access | REVOKE | Effective Leaver |
| `test-admin-104` | `finance.payment.approve` | REVOKE or ESCALATE per policy | Expired privilege / SoD review needed |
| `test-contractor-105` | `project-alpha` | REVOKE | Project expired |
| `test-bot-106` | CI/CD deploy | ESCALATE | Needs new owner and secret review |
| `test-active-107` | `finance.report.read` | KEEP | Valid access |

**KEEP** means the reviewer confirms access remains valid under approved conditions—it does not grant immunity against subsequent HRIS changes. **REVOKE** must trigger revocation and target reconciliation. **ESCALATE** requires an owner, reason, and deadline; never leave items hanging indefinitely.

Sample decision record:

~~~json
{
  "campaignId": "review-jml-2026-q4-sandbox",
  "subjectId": "test-move-102",
  "target": "crm",
  "entitlementId": "crm.export",
  "decision": "REVOKE",
  "reviewerId": "app-owner-crm",
  "reasonCode": "NO_LONGER_REQUIRED_AFTER_MOVER",
  "decidedAt": "2026-12-07T03:00:00Z",
  "snapshotVersion": "snapshot-001",
  "policyVersion": "lab-policy-1"
}
~~~

Audit decision and execution states **separately**; never share a single `completed=true` field for both "reviewer clicked REVOKE" and "connector successfully removed the permission."

## 7. Executing Revocation and Verifying at Target Systems

Once a reviewer selects REVOKE, IAM can execute via IdP groups, SCIM PATCH, app APIs, or manual tickets. Example membership removal via SCIM Group PATCH:

~~~http
PATCH /scim/v2/Groups/group-crm-sales
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "remove", "path": "members[value eq \"user-102\"]"}
  ]
}
~~~

This is an illustrative payload; the SCIM server must support the matching path/filter syntax. A local CRM role outside SCIM groups requires an independent API call or evidenced manual process.

~~~mermaid
sequenceDiagram
    participant R as Reviewer
    participant I as IAM
    participant D as IdP
    participant A as CRM
    R->>I: REVOKE test-move-102 / crm.export
    I->>D: Remove mapped group if any
    D-->>I: Updated
    I->>A: Revoke local role
    A--xI: Timeout
    I->>A: Read current role
    A-->>I: Role still present
    I->>A: Retry safely
    A-->>I: Removed
    I->>A: Test export with old session
    A-->>I: DENY
    I-->>R: Remediation verified
~~~

For Leavers, check new logins, sessions, and access/refresh tokens against architecture and SLAs. Self-contained JWTs may remain accepted until `exp` if resource servers only verify signatures; disabling at the IdP does not automatically invalidate every JWT. If access is removed from the IdP yet the API still returns data, report **residual access** and do not mark remediation complete.

## 8. Post-Campaign Access Reconciliation

Compare the current snapshot against decisions, policy, and HRIS status:

~~~text
desired = policy.evaluate(authoritativeIdentityState, approvedExceptions)
observed = inventory.effectiveGrants(allTargets)

unexpectedGrants = observed - desired
missingRequiredGrants = desired.required - observed

revokedButEffective = reviewedRevocations ∩ observed
~~~

Real calculations must preserve scope by subject/target/permission alongside consistent timestamps and source state. With multi-path grants, `revokedButEffective` can persist even after one path is removed; locate the remaining grant source.

Test two deterministic edge cases:

1. **Late stale Mover:** after HRIS records a newer Leaver version, an old Mover event arrives from a queue. Replaying it must not resurrect access due to a prior KEEP decision.
2. **Active local permission:** the IdP reports group removal succeeded, yet CRM still permits `crm.export`. The campaign must open a finding, assign an owner, and verify DENY post-remediation.

Link every discrepancy to `campaignId, eventId, personId, target, entitlement, observedAt, reviewerId, owner, deadline`. Never auto-delete inactive accounts retaining data under retention mandates; the question is whether live access remains usable.

## 9. Failure Testing and Workflow Resilience

Run at least the following tests:

| ID | Failure / Scenario | Expectation |
|---|---|---|
| AR-L01 | CRM source unresponsive during snapshot | Report incomplete scope, never claim 100% coverage |
| AR-L02 | Email changes after Mover | Still correlated via stable ID |
| AR-L03 | Reviewer loses authority | Block decision and reassign |
| AR-L04 | Reviewer self-approves privileged grant | Blocked by SoD policy |
| AR-L05 | Bulk approve skips reason | Reject or require valid justification |
| AR-L06 | SCIM timeout after grant was already removed | Lookup/readback before retry |
| AR-L07 | Connector returns `429` | Bounded backoff, keep pending status |
| AR-L08 | Residual local app grant | API test detects and opens finding |
| AR-L09 | Leaver occurred before stale KEEP decision | Does not reactivate access |
| AR-L10 | Old session token still works | Alert and measure against revocation SLA |
| AR-L11 | Service account owner departed | Escalate and execute approved handover |
| AR-L12 | Missing decision audit | Cannot close review as complete |

For single-target errors, separate `DECISION_COMPLETE` from `REMEDIATION_PENDING/FAILED`. Retries may append audit records but must never create new entitlements or re-grant revoked access.

## 10. Automating Smoke Tests

The following Python pseudocode illustrates an access review test; clients and `eventually` are abstractions provided by a test harness:

~~~python
def test_review_revokes_stale_sales_access(review, crm, iam, policy):
    campaign = review.start_test_campaign("review-jml-2026-q4-sandbox")
    user = "test-move-102"
    grant = "crm.export"

    snapshot = review.snapshot(campaign)
    assert snapshot.contains(user, target="crm", entitlement=grant)

    reviewer = review.authorized_reviewer(campaign, user, target="crm")
    review.decide(
        campaign=campaign,
        subject=user,
        target="crm",
        entitlement=grant,
        reviewer=reviewer,
        decision="REVOKE",
        reason="No longer required after Mover",
    )

    eventually(
        lambda: grant not in crm.effective_permissions(user),
        timeout_seconds=policy.remediation_sla_seconds,
    )
    assert crm.authorize(user, "customer.export") == "DENY"
    assert iam.audit_contains(campaign=campaign, subject=user, decision="REVOKE")
~~~

Add test cases for local permissions, stale sessions, connector errors, and unauthorized reviewers. Never replace all verification with mock policies: invoke enforcement endpoints on test applications to confirm actions are denied.

## 11. KPIs and Acceptance Evidence

| Metric | Conceptual Formula | Notes |
|---|---|---|
| Review coverage | Identity–grant pairs in snapshot / total in-scope pairs | Denominator from trusted inventory |
| Decision completion | Valid decisions / total decisions due | Does not imply access was revoked |
| Revocation verified | Revoked grants actually inactive / due revocations | Based on readback and API checks |
| Overdue review | Tasks past deadline without decision | Assign owner/escalation |
| Remediation latency | Time from decision to target DENY | Compared to approved SLA |
| Orphan service identities | Machine identities lacking valid owners | Prioritize by risk tier |
| Residual access findings | Excess grants still effective past deadline | Never ignore because a ticket closed |

Never report "100% reviewed" when connectors are incomplete. When a source is missing, mark coverage **UNKNOWN/INCOMPLETE** and document limitations clearly.

## 12. Campaign Report Template

~~~markdown
# Access Review Campaign Report

Campaign ID:
Policy version:
Environment:
Snapshot version / time:
Campaign owner:
Decision deadline / remediation deadline:

| Subject | Target | Entitlement | Reviewer | Decision | Remediation | VerifiedAt | Evidence |
|---|---|---|---|---|---|---|---|
| test-active-107 | Finance | finance.report.read | ... | KEEP | N/A | ... | ... |
| test-move-102 | CRM | crm.export | ... | REVOKE | ... | ... | ... |
| test-leave-103 | CRM | local-access | ... | REVOKE | ... | ... | ... |
| test-bot-106 | CI/CD | deploy | ... | ESCALATE | ... | ... | ... |

Scope gaps and freshness:
Reviewer / SoD exceptions:
Outstanding remediations:
Evidence references:
Final approver:
~~~

Minimum audit data includes campaign, snapshot, reviewer, entitlement, decision, justification, timestamp, revocation actions, connector responses, readback, and test outcomes. Never write passwords, tokens, secrets, HR payloads, or sensitive customer data into reports.

## 13. Project Execution Plan

### Phase A — Preparation

Define scope, policy, sandbox tenant, reviewers, snapshot time, SLAs, and simulated permissions. Prepare dummy accounts and grants matching the scenario table.

### Phase B — Collection

Collect inventory from HRIS, IdP, applications, and service principals. Verify pagination, IDs, freshness, and grant paths. Block claiming full coverage if any connector is missing.

### Phase C — Decision Making

Assign reviewers, enforce SoD, record KEEP/REVOKE/ESCALATE with justifications. Test unauthorized reviewers and bulk approvals to verify validation.

### Phase D — Execution and Verification

Dispatch remediations to IdP/SCIM/APIs, handle errors, read back roles/groups, test live API/session ALLOW/DENY, and reconcile with HRIS.

### Phase E — Reporting

Calculate coverage, decision completion, verified revocations, open findings, and latencies. Record lessons learned, owners, and due dates for all discrepancies.

## 14. Project Grading Rubric

| Criterion | Max Points | Evidence |
|---|---|---|
| Clear scope and policy definition | 10 | Campaign definition and criteria |
| Complete snapshot including nested/local grants | 20 | Inventory and source reconciliation |
| Authorized reviewers with SoD | 15 | Reviewer mapping and negative tests |
| Justified decisions, complete audit | 15 | KEEP/REVOKE/ESCALATE records |
| Target execution and access verification | 20 | SCIM/API readback and access DENY |
| Error handling, stale events, service accounts | 10 | Fault-injection findings |
| KPI report, owners, remediation | 10 | Report with metrics and limitations |
| **Total** | **100** | **Passing at 80 points with zero unresolved critical residual access** |

Points serve as a learning rubric, not a substitute for real audit or compliance standards. A campaign is not secure merely because reviewers achieved a high click-through rate.

## 15. Self-Assessment Questions

1. Why is a snapshot containing only IdP groups insufficient for reviewing CRM access?
2. When a manager changes due to Mover, which source determines the valid reviewer?
3. How does issuing REVOKE differ from verifying that access is no longer effective?
4. If a KEEP decision arrives after a Leaver, how must the system respond?
5. When SCIM times out after revoking access, should another mutation immediately be sent?
6. How do you prove that local permissions and stale sessions no longer permit access?
7. Why should an unowned service account trigger ESCALATE rather than immediate deletion?

**Conclusion:** Running an access review is not a checkbox exercise. A meaningful campaign must have **complete scope, authorized reviewers, decisions grounded in current JML state, real permission revocation, and verified evidence**. This prevents entitlement creep across Joiner, Mover, and Leaver and reduces residual access across IAM.
