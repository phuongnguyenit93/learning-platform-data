# Access Review Testing in IAM Identity Lifecycle

## 1. What is Access Review?

An **access review** is the process by which accountable reviewers certify that accounts, groups, roles, and access permissions remain necessary, job-appropriate, and properly approved. In **Identity and Access Management (IAM)**, access review is also known as access certification or entitlement review. It is a crucial control for uncovering **residual access**, particularly where automated provisioning and revocation do not yet span every application.

In module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`, access reviews connect to the **Joiner–Mover–Leaver (JML)** model: Joiners must receive properly scoped permissions; Movers must be reviewed to strip old-role permissions; Leavers must retain no active access. The process may pull data from HRIS, IAM, IdP, SSO, SCIM, RBAC/ABAC, application provisioning systems, and audit stores.

**Access review testing** verifies more than just the UI displaying a permission list and a reviewer clicking a button. Its goal is proving the review list is **complete, timely, and bound to the right subjects**, review decisions are valid, revocation requests execute down to target applications, and discrepancies carry documented remediation evidence.

## 2. Common Types of Access Reviews

| Review Type | Appropriate Certifier | Typical Scope | Risks to Test |
|---|---|---|---|
| Manager review | Authorized direct manager | Employee and contractor permissions | Former manager certifying after employee transferred departments |
| Application owner review | Application owner | SaaS internal roles and permissions | Missing direct grants assigned outside IAM |
| Privileged access review | System/security owner | Admin roles, elevated rights, break-glass | Rubber-stamping or ignoring expired exceptions |
| Role/entitlement owner review | Role definition owner | RBAC roles, groups, entitlement sets | Inherited roles bundling excess permissions |
| Service identity review | Application/machine owner | Service accounts, API keys, certificates | Ownerless machine accounts or overdue credentials |
| Event-driven review | Manager/owner post-event | Movers, expiring contracts | Legacy permissions not reviewed promptly |
| Periodic certification | Approved periodic reviewers | Critical accounts and entitlements | Omitted identities or superficial completion |

Cycles (monthly, quarterly, or risk-based), SLA thresholds, and certifier eligibility are **organization-specific policies**; tests pull them from the current baseline rather than assuming a universal cadence.

## 3. Data Architecture and Review Flow

~~~mermaid
flowchart TD
    H[HRIS / Identity Status Source] --> I[IAM Identity Inventory]
    D[IdP / Directory Groups] --> C[Entitlement Collector]
    S[SCIM / Applications / ACLs] --> C
    I --> R[Reconcile and Build Review Snapshot]
    C --> R
    R --> O[Select Right Reviewer / Approver]
    O --> V[Decide KEEP / REVOKE / ESCALATE]
    V --> A{Valid Decision?}
    A -->|No| E[Block or Require Re-review]
    A -->|Yes| P[Provision / Deprovision]
    P --> B[Readback Effective Access]
    B --> Q{Matches Decision?}
    Q -->|Yes| L[Audit and Close Review]
    Q -->|No| F[Alert / Retry / Remediation]
~~~

The workflow typically distinguishes two milestones: **the snapshot used by reviewers to decide** and **the actual permission state at execution time**. If a Mover or Leaver occurs mid-review, a `KEEP` decision from a stale snapshot must never restore revoked permissions. Tests must verify policy re-validation before applying decisions.

Sources to reconcile:

1. **HRIS or HR source:** active status, department, manager, contract end date.
2. **IAM policy:** RBAC roles, ABAC attributes, exceptions, Separation of Duties (SoD).
3. **IdP/Directory:** accounts, direct groups, nested groups, authentication status.
4. **Applications:** local roles, direct resource shares, non-SSO/non-SCIM accounts.
5. **Workload inventory:** service principals, owners, secrets, tokens, and review dates.
6. **Audit:** requester, approver, timestamps, decision rationale, and modification history.

## 4. Test Oracle: What Makes an Access Review Pass?

Define an oracle independent of the UI under test. For example, a review requirement passes when:

- All in-scope objects appear completely in the snapshot without duplicates or misattribution.
- Reviewers hold authority and do not violate self-approval or SoD policies.
- Every decision is recorded with subject, entitlement, state, timestamp, and required justification.
- `REVOKE` decisions trigger actual permission removal within SLA or report clear error states; `KEEP` maintains only permissions still valid under current policy.
- Overdue reviews, unassigned reviewers, unrevokable apps, or ownerless permissions trigger alerts/escalations.
- Outcomes can be reconciled via readback at enforcement points, not solely via portal task statuses.

Illustrative logical sets:

~~~text
scope = inventory.identitiesAndGrants(campaignPolicy)
snapshot = review.listedIdentityGrantPairs()
missingFromReview = scope - snapshot
unexpectedInReview = snapshot - scope

revoked = review.approvedRevocations()
stillEffective = app.effectiveGrants() ∩ revoked

PASS if missingFromReview = {}
     and unexpectedInReview = {}
     and stillEffective = {} after revocation SLA
     and every decision has a valid reviewer.
~~~

Valid permissions can arise via multiple grant paths, so comparisons should use `(identity, entitlement, target)` tuples alongside grant source and timestamp to avoid erroneous merging. For overlapping permissions, removing one role is insufficient if effective access persists through another role.

## 5. Test Data and Edge Cases

Use synthetic identities and resources in an isolated environment. A minimal fixture set should include:

| Identity | Status | Initial Permissions | What Must Be Detected |
|---|---|---|---|
| `test-new-01` | Joiner ACTIVE | Valid Sales role | Reviewer sees permissions and grant basis |
| `test-move-02` | Mover Sales → Finance | Sales and Finance | Sales permissions no longer valid |
| `test-leave-03` | TERMINATED | CRM group still exists | Residual access |
| `test-contractor-04` | Expiring contract | Project role | Expiring permissions and right reviewer |
| `test-admin-05` | ACTIVE | Temporary admin | Expiry, approvals, and owner |
| `test-service-06` | Machine identity | API integration | Owner/secret rotation and least privilege |
| `test-orphan-07` | No valid owner | Direct app grant | Escalation and remediation |

Each entitlement should carry `grantId`, `sourceSystem`, `target`, `role`, `effectiveAt`, `expiresAt`, `lastUsedAt` (when a reliable source exists), `approvedBy`, and `policyVersion`. A `lastUsedAt` timestamp never proves a permission is unneeded: applications might not log every activity, so revocation decisions must still rest on policy and authorized review.

## 6. Testing Completeness and Accuracy of Review Scope

A major risk is campaigns reporting "100% reviewed" while silently omitting entitlements because a connector failed to collect full data. Create tests reconciling raw inventory against snapshots:

1. Enumerate in-scope users and service principals by immutable ID.
2. Read roles, direct groups, nested groups, direct grants, and local permissions from each application.
3. Reconcile counts and identifiers, testing pagination/filtering, tenants, inactive accounts, malformed records, and accounts lacking HRIS mapping.
4. Simulate an unresponsive connector or truncated payload; the campaign must report missing data rather than treating an incomplete snapshot as complete.
5. Test events changing mid-snapshot: the system needs data watermarks, versioning, or incremental reconciliation.

Example: an employee holds CRM access via an IdP group plus `crm.export.all` granted directly inside CRM. If the review lists only IdP groups, the test **must FAIL on completeness**. An unreviewed sensitive permission remains a gap even if every displayed row was certified.

## 7. Testing Reviewer Assignment, SoD, and Delegation

Reviewers need sufficient context to decide, yet cannot arbitrarily self-approve sensitive permissions if policy forbids it. Scenarios to test:

- Manager mapping from HRIS is accurate at campaign launch; recently transferred employees are not routed to old managers.
- Reviewer departs, is locked, loses authority, or changes roles; tasks reassign/escalate accurately.
- Reviewer delegates to another person: duration, scope, and delegation authority are validated.
- Self-certification of one's own permissions is blocked when policy requires independent review.
- Non-reviewers cannot view or modify others' decisions (test API authorization).
- Bulk approvals, batch APIs, or automated workflows never bypass SoD warnings, privileged checks, or mandatory justifications.
- Elevated privileges require additional approvers or two-level reviews if mandated by policy.

When a reviewer chooses `KEEP`, generic reasons like "needed for work" may be insufficient without role or exception justification. Test field enforcement per policy and verify subsequent audit traceability.

## 8. Testing KEEP, REVOKE, and ESCALATE Decisions

| Decision | Outcomes to Test | Common Pitfalls |
|---|---|---|
| `KEEP` | Permissions retained only if still policy-compliant | Retaining expired permissions because reviewer saw an old snapshot |
| `REVOKE` | Generates revocation action and verifies at application | Ticket closed while permission remains effective |
| `ESCALATE` | Routes to proper owner or approval tier | Task forgotten or loops without an owner |
| Undecided | Reminds/escalates per deadline and applies default policy | System auto-marks approved upon expiration |
| Modified decision | Tracks version, actor, and history | Post-completion edits leaving no trail |

For `REVOKE`, test scenarios where the app returns `200/204` yet old sessions or API tokens still work. For `KEEP`, verify departed Leavers are not re-granted permissions if a late decision arrives. Campaign status should reach "completed" per published definitions, distinguishing **certification completion** from **remediation completion**.

## 9. Testing Post-Decision Deprovisioning Execution

Revocation decisions may pass through IAM orchestration, IdP, SCIM, and applications. Verify:

~~~mermaid
sequenceDiagram
    participant R as Reviewer
    participant I as IAM Review
    participant D as IdP
    participant A as App
    R->>I: REVOKE(user, entitlement)
    I->>D: Remove group if applicable
    D-->>I: Success
    I->>A: SCIM/API remove grant
    A--xI: Timeout
    I->>A: Readback current grants
    A-->>I: Grant still effective
    I->>A: Retry/remediate
    A-->>I: Removed
    I->>A: Authorization test
    A-->>I: DENY
    I-->>R: Remediation verified
~~~

With direct roles or nested groups, deleting membership in one place may not eliminate access. Test effective access at the PEP, SSO sessions, and tokens within the approved deadline. Some JWTs stay valid until expiry if apps validate signatures offline; test cases must align with actual revocation policy.

Simulate connector failures, rate limits, timeouts after execution, and repeated retries. Outcomes must be idempotent, surface clear `PENDING/FAILED` states, alert on SLA breaches, and verify post-retry. Prevent stale `KEEP` decisions from overriding a Leaver or newer entitlement changes.

## 10. Access Review Test Case Matrix

| ID | Scenario | Expected | Priority |
|---|---|---|---|
| AR01 | Create campaign from full inventory | All in-scope entitlements appear | Very High |
| AR02 | Application returns only first page | Pagination data loss detected | Very High |
| AR03 | Direct grant absent from IdP | Still included in review | Very High |
| AR04 | Manager changed due to Mover | Task routes to valid reviewer | High |
| AR05 | Reviewer tries self-approving privileged grant | Blocked per SoD | Very High |
| AR06 | Reviewer disabled before deciding | Reassigned/escalated | High |
| AR07 | Keep valid permission | Permission continues per policy | High |
| AR08 | Keep expired permission | Unauthorized permissions not restored or extended | Very High |
| AR09 | Revoke standard role | No effective access remaining after SLA | Very High |
| AR10 | Revoke admin role via nested group | No effective grant path remaining | Very High |
| AR11 | SCIM or connector failure | Reports partial failure and retries | High |
| AR12 | Leaver occurs while review is open | Permissions not re-granted via late decision | Very High |
| AR13 | Reviewer fails to decide before deadline | Reminded/escalated/closed per policy | High |
| AR14 | Contractor expiration | Permissions and account follow expiry policy | High |
| AR15 | Ownerless service account | Detected, routed for controlled handling | High |
| AR16 | Bulk approve | Does not bypass mandatory validation/approvals | Very High |
| AR17 | Modify completed decision | Versioned/audited or blocked | High |
| AR18 | Permission removed but session still accesses | Residual access reported | Very High |

For each case, record `caseId`, `campaignId`, `identityId`, `entitlementId`, `reviewerId`, `expected`, `actual`, `observedAt`, `deadline`, `evidence`, and `outcome`.

## 11. Test Automation Example

Python pseudocode below illustrates testing a revocation decision. `eventually`, IAM client, and application client are test harness abstractions:

~~~python
def test_access_review_revokes_stale_grant(review, iam, crm, policy):
    campaign_id = review.start_test_campaign("quarterly-privileged-review")
    user_id = "test-move-02"
    grant = "crm.customer.export"

    # Application permission must appear in snapshot.
    snapshot = review.get_snapshot(campaign_id)
    assert snapshot.contains(user_id, grant, target="crm")

    reviewer = review.authorized_reviewer(campaign_id, user_id)
    review.decide(
        campaign_id=campaign_id,
        user_id=user_id,
        entitlement=grant,
        decision="REVOKE",
        reviewer_id=reviewer,
        reason="No longer required after Mover",
    )

    eventually(
        lambda: grant not in crm.effective_permissions(user_id),
        timeout_seconds=policy.review_remediation_sla_seconds,
    )
    assert crm.request_as(user_id, "customer.export").denied
    assert iam.audit_has_decision(
        campaign_id=campaign_id, user_id=user_id, decision="REVOKE"
    )
~~~

The snippet assumes test fixtures carry initial permissions and simulated states. In real tests, `request_as` must use authentication and authorization at the target application rather than mocking a check method. Add test cases for unauthorized reviewers, incomplete snapshots, and Leaver events arriving while campaigns remain open.

## 12. Metrics, Auditing, and Completion Criteria

Useful metrics:

| Metric | Measurement | Notes |
|---|---|---|
| Coverage | Reviewed identity–grant pairs / in-scope pairs | Denominator must come from reliable inventory |
| Decision completion | Valid decisions / total requiring review | Does not substitute for remediation completion |
| Revocation completion | REVOKE grants deactivated / total REVOKE grants | Verify via readback |
| Overdue reviews | Tasks past deadline | Segment by risk severity |
| Remediation latency | Time from decision to access blocked | Compare against entitlement SLA |
| Orphan identities | Accounts/service principals lacking valid owners | Investigate before deletion |
| Residual access findings | Unapproved permissions still effective | Require severity and remediation owner |

Audit trails must log review ID, snapshot version, actor/reviewer, authority, decision, rationale, timestamp, remediation request, per-target responses, and readbacks. Avoid storing passwords, tokens, or secrets in reports.

A test campaign passes when it demonstrates **complete scope, right reviewer assignment, valid decisions, effective permission revocation within SLA, and error handling paths**. If unresolved residual access remains, report status accurately rather than declaring complete success.

## 13. Hands-on Exercise

Assume an organization has an HRIS, IdP, CRM via SCIM, financial reporting system, and a deployment bot. Build a synthetic access review campaign featuring a Sales employee who transferred to Finance, a Leaver holding local CRM permissions, an expired admin role, and an ownerless service account.

1. Collect inventory from both IdP and applications, verifying every in-scope permission appears in the snapshot.
2. Assign reviewers by manager and application owner; test an attempt to self-approve a privileged entitlement.
3. Decide KEEP for valid Finance permissions, REVOKE for legacy Sales permissions, and ESCALATE for the ownerless service account.
4. Simulate a SCIM timeout, then verify incomplete remediation state and safe retries.
5. Dispatch a Leaver while an old KEEP decision is pending; verify permissions are not restored.
6. Call APIs using a session created prior to revocation to detect residual access.
7. Build a results table with `caseId, campaignId, expected, actual, reviewer, evidence, deadline, observedAt, remediation, status`.

Results must isolate discrepancies across **inventory, reviewer assignment, policy decision, provisioning, or enforcement**. Access reviews provide control value only when revocation decisions are tracked all the way to **effective access**, thereby reducing privilege accumulation across the entire JML lifecycle.
