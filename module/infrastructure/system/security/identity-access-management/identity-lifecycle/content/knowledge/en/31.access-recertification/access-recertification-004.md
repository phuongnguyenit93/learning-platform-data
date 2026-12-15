# Certifying Retention in Access Recertification: Justified and Auditable KEEP Decisions

**Certifying retention** (*retain access*, *certify access*, commonly represented by the **KEEP** decision) is the act of an **authorized reviewer** confirming that **an existing granted entitlement** remains **necessary, job-appropriate, properly scoped, time-bound, and policy-compliant** at the time of *access recertification*.

For example, An is an internal auditor holding role `audit-reader` to read reports for unit `org-17`. In the recertification campaign, the manager confirms An is still responsible for auditing; the data owner confirms read-only access in `org-17` is appropriate; and policy detects no separation-of-duties conflict. That entitlement may then receive **KEEP**. However, if An also holds `finance-export-global` across the entire enterprise, the reviewer **must not KEEP the entire entitlement** simply because An needs to read reports for one unit. The proper decision may be **MODIFY** to narrow scope, or **REVOKE** if no basis remains.

This lesson belongs to the **Access recertification** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`, examining **Joiner–Mover–Leaver (JML)** identity lifecycle management: identity proofing, account creation and provisioning, review on role change, and revocation when a relationship ends. The material integrates **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**.

The core takeaway is: **KEEP is a conditional re-confirmation decision for an existing entitlement; it does not create new permissions, automatically extend expired terms, or override denial policies or newer JML events.**

After this lesson, you will be able to define criteria for a valid KEEP; distinguish KEEP from GRANT, EXTEND, MODIFY, and EXCEPTION; choose suitable reviewers; inspect grant sources and effective permissions; design auditable decision flows; handle stale snapshots, expired grants, Mover/Leaver events, and multiple grant sources; and test recertification so revoked access is never inadvertently re-provisioned.

## 1. What Is Access Recertification?

**Access recertification** is the periodic or event-driven **re-confirmation** of granted entitlements. While an **access request** asks “should this access be granted?”, **recertification** asks “should this existing access continue to be kept?”.

Privileges approved at Joiner may no longer be needed after Mover; a JIT privilege valid for an incident may have expired; a departed person may still retain access in an un-deprovisioned SaaS app. Recertification therefore detects unjustified privileges and reinforces **least privilege**.

### 1.1. Distinguishing Related Processes

| Process | Primary Question | Output |
| --- | --- | --- |
| **Access request** | Should the requested access be granted or changed? | Approval, provisioning, verification |
| **Access review** | What access exists and what issues are present? | Inventory, findings, assessment |
| **Access recertification** | Is existing access **re-certified**? | KEEP, REVOKE, MODIFY, ESCALATE, or exception |
| **Provisioning/deprovisioning** | What must target systems add/remove? | Entitlement operations via IdP, SCIM, API |
| **Authorization** | Is a specific request allowed to execute? | Permit/Deny at PDP/PEP |
| **Reconciliation** | Do expected access and actual access match? | Findings and remediation verification |

These processes are related but **do not replace one another**. An access right marked KEEP in recertification must still pass authorization policies when used. A REVOKE decision still requires deprovisioning and readback before declaring access terminated.

### 1.2. What Object Is Certifying Retention Certifying?

A reviewer should never certify an ambiguous role name string. The target must specify:

- **Subject:** stable `identityId` or workload principal ID.
- **Target account:** specific account at IdP, SaaS, DB, cloud, or app.
- **Entitlement:** role, group, permission, API grant, or resource share.
- **Scope:** tenant, project, unit, environment, and resource.
- **Grant source:** business role, group, direct grant, approved exception, JIT.
- **Validity:** start time, end time, and account/session status.
- **Risk level:** read, write, export, approve, admin, or policy-management privileges.

A KEEP decision on `report-reader` is meaningful only when it is clear **which reports, in which tenant, with which account, and on what basis**.

## 2. KEEP vs. GRANT, RENEW, MODIFY, and REVOKE

This is the most critical distinction in this lesson:

| Action | Meaning | Automatically Creates/Expands Access? |
| --- | --- | --- |
| **KEEP / RETAIN / CERTIFY** | Existing access, with current scope, remains valid at evaluation time | **No**; certifies existing access only |
| **GRANT** | Assigns a privilege that does not yet exist or is unassigned | Yes, after approval and provisioning |
| **RENEW / EXTEND** | Extends the validity of a time-bound grant | May prolong access; needs separate renewal workflow/policy |
| **MODIFY / REDUCE** | Adjusts existing access in scope, privilege level, or duration | Introduces change; often needs new entitlement and old removal |
| **REVOKE** | Withdraws the basis of a grant that is no longer valid | Requires removal/blocking action and verification |
| **EXCEPTION** | Allows retaining out-of-policy access under controlled exception | Only when properly authorized, with owner/scope/expiry |
| **ESCALATE / NEEDS_INFO** | Insufficient basis to decide | Must never be treated as KEEP |

**KEEP is not “Approve a new request” and not “re-provision if access is missing.”** Suppose a reviewer opens a snapshot when `crm-editor` still existed, yet before the reviewer decides, a Mover workflow removes it. Clicking KEEP on the stale snapshot **must not re-grant** `crm-editor`.

### 2.1. Does KEEP Reset Expiration Dates?

**Not by default.** If grant `report-export` is valid only until 17:00 on Dec 1, a KEEP decision at 15:00 does not turn it into a permanent grant. To extend it, **rationale, new timestamp, approval, and policy** must be explicitly established. Especially for PAM/JIT, review confirms **eligibility need**, not extending active sessions or credentials.

### 2.2. Does KEEP Erase Past Findings?

Historical evidence must not be erased. An item previously flagged as risky, reduced in scope, and then marked KEEP in the next cycle must retain its **decision and remediation history** so audits know why it changed.

## 3. Criteria for a Valid KEEP Decision

A decision to retain access should rest on **positive conditions**, not merely “nobody objected.”

| Criterion | Question to Answer | Example Evidence |
| --- | --- | --- |
| **Valid identity** | Is the account bound to the right person/workload? | Stable identity ID, verified account mapping |
| **Active relationship** | Is the employee/contractor/partner still eligible? | HRIS, contractor registry, `effectiveAt` |
| **Business need** | Does the person still have duties needing this access? | Job role, task, project, owner confirmation |
| **Accurate entitlement** | What capabilities does this access actually grant? | Role/permission catalog and target mapping |
| **Least privilege** | Is narrower access sufficient for the task? | Action/resource/scope comparison |
| **Correct scope** | Are tenant, data, application, and environment right? | Resource owner, project/tenant assignment |
| **SoD** | Are there conflicting roles or duties? | SoD matrix, creator/approver checks |
| **Validity term** | Are grant/approval still valid and not overly long? | `validFrom`, `validUntil`, approval |
| **Proper owner and reviewer** | Who holds authority to recertify? | Manager, app owner, data owner |
| **Fresh data** | Do snapshot and JML state reflect reality? | `snapshotAt`, source version |
| **No deny/incident** | Is the account suspended or privilege blocked? | Security restriction, incident state |
| **Clear provenance** | Did access come from a role, group, request, or direct grant? | Grant provenance, approval ID |

If critical basis is missing, the right decision is usually **NEEDS_INFO or ESCALATE** rather than defaulting to KEEP. If an active **Deny** or terminated relationship exists, a reviewer cannot make access valid merely by clicking retain.

### 3.1. “Had It for a Long Time” Is Not Enough

Access can persist for years due to legacy assignment, lack of owner, or never having been reviewed. **Historical existence does not prove current need.**

### 3.2. “Recently Used” Is Not Enough

A person might keep using an entitlement because the account still has it, even after the duty moved to someone else. Usage logs verify activity, yet **cannot replace business justification and policy**.

Conversely, rarely used access may support disaster recovery or quarterly duties. Do not auto-REVOKE solely from lack of logs; consult the owner, check telemetry, and evaluate shifting to JIT.

### 3.3. Account ACTIVE Does Not Prove Entitlement Validity

An employee may still be employed while their **Sales role has lost its basis** after moving to Audit. An ACTIVE account status is not evidence to KEEP every entitlement.

## 4. Who Is Authorized to Certify Retention?

Reviewers must **know why access is needed** and **hold authority** over the reviewed scope.

| Reviewer | Good at Confirming | Limitation |
| --- | --- | --- |
| **Line manager** | Duties, unit, project, employee need | May not know detailed technical permissions |
| **Business role owner** | Meaning and eligible audience of business roles | Does not see all direct app grants |
| **Application owner** | App permissions and operational impact | Does not unilaterally decide all business needs |
| **Data owner** | Data sensitivity, tenant, permitted read/export groups | Not the manager of all staff |
| **Security / IAM governance** | Least privilege, SoD, privileged access, and exceptions | Lacks full context to self-certify all duties |
| **Workload owner** | Jobs, service principals, API scopes, dependencies | Must coordinate with API/target owners |

### 4.1. Two-Layer Certification for High-Risk Access

Example privilege `finance-export-global`:

1. **Manager:** confirms An still performs reporting duties.
2. **Data owner:** confirms `org-17` scope fits and enterprise-wide access is unneeded.
3. **Security/IAM:** checks SoD, policy, and privileges.
4. Because current scope is too broad, the outcome is **MODIFY**, not KEEP full access.

This prevents cases where a manager understands the duty but does not realize a role also includes data deletion or bulk export.

### 4.2. Do Not Self-Certify Your Own Privileges

When policy requires an independent reviewer, the entitlement holder must not KEEP their own admin or SoD-sensitive privileges. Powers to **propose**, **approve**, **execute remediation**, and **inspect audit** should be segregated per risk.

### 4.3. Reviewer Delegation

A manager on leave may delegate to someone else per procedure, recording:

- Delegator and delegate.
- Scope of users/entitlements and delegation duration.
- Rationale, approval, and recipient authority.
- Audit identifying **who actually selected KEEP**.

Never implicitly hand review authority to a shared account or an unauthorized person.

## 5. Data to Display Before the KEEP Button

A good recertification screen does more than show a role name and KEEP/REVOKE buttons. It must give reviewers enough context to **make an accountable decision**.

| Display Field | Example | Value to Reviewer |
| --- | --- | --- |
| Subject | `iam-user-1042`, An | Who holds the access |
| Current role/job | `internal-auditor` | Current duty |
| Target account | `reports-saas:user-735` | Exact target account |
| Entitlement | `audit-reader` | Privilege under review |
| Permission impact | `reports.read`, `org-17` only | Real capability |
| Source | IAM role / group / direct grant | Why the privilege exists |
| GrantedAt / approver | 01/09, owner A | Initial grant basis |
| Last reviewed | 01/10 | Re-certification history |
| ValidUntil | 31/12 | Current end date |
| Risk | Medium / high | Sensitivity |
| SoD flags | None or conflicting role | Conflicts |
| Last observed usage | 15/11, if available | Reference signal |
| SnapshotAt / freshness | 20/11 02:00 UTC | Inventory freshness |
| Target verification state | Present / Unknown | State reliability |

**Do not expose secrets, tokens, credentials, or unnecessary personal data** to reviewers. Displayed data must follow reviewer role and security policy.

### 5.1. Present Access in Understandable Terms

If an entitlement is named `APP_FIN_OPER_214`, a reviewer can struggle to assess it. Provide **business description, specific actions, and scope**:

```text
Role: APP_FIN_OPER_214
Business name: Finance report reader
Impact: Can read financial reports
Scope: org-17 / monthly-report
Excludes: export, edit, payment approval rights
Source: finance-readers group
Owner: finance-data-owner
```

If role-to-permission mapping is unclear or lacks an owner, **do not certify by default**. Investigate the application policy.

## 6. Assigned Access, Inherited Access, and Effective Access

**Assigned access** does not always equal **effective usable access**. A KEEP decision must understand grant paths:

| Access Type | Example | What to Confirm |
| --- | --- | --- |
| Direct grant | App owner granted `crm-editor` directly | Who approved and why outside IAM? |
| Group membership | `finance-readers` in IdP | What target permissions does the group map to? |
| Nested group | Group A inside B, B grants export | Does inherited access cause privilege expansion? |
| Role hierarchy | `operator` inherits `viewer` | Are effective permissions and SoD accurate? |
| Resource sharing | Individual folder/database share | Restricted to the exact object and tenant? |
| PAM eligible | Can activate `prod-admin` | Is potential privilege need still valid? |
| PAM active/JIT | Privilege currently activated | Are task, duration, and session appropriate? |
| Cached token/session | Stale role claim still valid | Still effective after Mover/Leaver? |

Example:

```text
iam-user-1042
  └── group: reporting-team
       └── nestedGroup: reporting-all-tenants
            └── applicationRole: report-exporter
                 └── permission: reports.export.all
```

A reviewer assuming they are keeping only `reporting-team` may accidentally certify **tenant-wide export rights**. Show **inherited entitlements** and additional obligations/boundaries.

### 6.1. KEEP Applies to Which Source?

If the same `reports.read` permission appears via two grants:

- `grant-100`: business role `audit-reader`.
- `grant-200`: active project exception `PRJ-52`.

Keeping `grant-100` **does not certify `grant-200`**, nor prove old sessions complied with policy. The system must tie decisions to **specific grant sources**.

### 6.2. Roles Inside Tokens Can Be Stale

A Mover event removes the group at the IdP, yet an earlier issued access token still carries the old role. Assigned access at the IdP changed, while the API may still accept stale claims. Certifying KEEP on a role does not prove **all sessions and API paths** are safe; sensitive rights require verifying revocation controls at the PEP/API.

## 7. State-Driven KEEP Decision Flow

A recertification workflow can be modeled as:

```mermaid
flowchart TD
    A[Select entitlement to recertify] --> B[Collect identity, target, provenance]
    B --> C{Data complete and fresh?}
    C -- No --> N[NEEDS_INFO / ESCALATE]
    C -- Yes --> D{JML status and eligibility valid?}
    D -- No --> R[REVOKE / block per policy]
    D -- Yes --> E{Matches duties and least privilege?}
    E -- No longer needed --> R
    E -- Needed but scope too broad --> M[MODIFY / REDUCE]
    E -- Appropriate --> F{SoD, deny, and expiry valid?}
    F -- No --> R
    F -- Exception needed --> X[Time-bound EXCEPTION APPROVAL]
    F -- Yes --> G{Reviewer authorized?}
    G -- No --> N
    G -- Yes --> H[KEEP with reason and policyVersion]
    H --> I[Revalidate snapshot/role/JML]
    I --> J{Current conditions still met?}
    J -- No --> N
    J -- Yes --> K[Certify existing access, grant nothing new]
    R --> L[Remediation + readback]
    M --> L
    X --> L
    L --> Z[Verified / Partial / Finding]
    K --> Z
```

This is a **reference flow**, not a mandatory algorithm for every IGA. For special privileges, decisions may require multiple reviewers, exception approvals, or automatic blocking policies.

### 7.1. Item States

| Item State | Meaning |
| --- | --- |
| `PENDING_REVIEW` | No decision yet |
| `IN_REVIEW` | Reviewer evaluating |
| `NEEDS_INFO` | Insufficient basis |
| `ESCALATED` | Awaiting higher authority |
| `CERTIFIED_KEEP` | Existing access certified under matching snapshot/conditions |
| `DECIDED_MODIFY` | Scope modification required |
| `DECIDED_REVOKE` | Revocation required |
| `EXCEPTION_PENDING` | Awaiting exception approval |
| `REMEDIATION_PENDING` | Modification/removal work pending |
| `REMEDIATION_VERIFIED` | Target state verified |
| `STALE_DECISION` | Decision no longer applies because data/relationship changed |
| `CLOSED_WITH_FINDING` | Open discrepancy routed with owner and SLA |

**`CERTIFIED_KEEP` is a business outcome**, not a provisioning command, and must not create new permissions simply because a reviewer confirmed retention.

### 7.2. Cases That Must Never Auto-KEEP

- Overdue reviewer with no response.
- Stale snapshot or missing target data.
- Unverified identity mapping.
- Ended employee/contractor relationship.
- Entitlement subject to policy Deny or SoD conflict.
- Role with unclear scope or missing owner.
- Temporary entitlement past `validUntil`.
- KEEP decision submitted after access was already revoked by Mover/Leaver.

**No response is not proof of consent.** Organizations may define automated handling on timeout, but that is a **separate risk policy** that must be approved, recorded, and never presented as an attestation act by an unresponsive reviewer.

## 8. KEEP Must Bind to the Exact Snapshot and Version

A campaign can run for days. Meanwhile, employees change roles, privileges get revoked, or application role-to-permission mappings are updated.

Example:

```text
Day 01: Inventory shows An holds crm-editor.
Day 02: HR confirms An moves Sales -> Audit.
Day 02: IAM removes crm-editor.
Day 03: Reviewer opens old snapshot and chooses KEEP.
Day 04: Workflow must reject using this KEEP to re-grant crm-editor.
```

Principles:

1. Bind decisions to **subject ID, entitlement ID, target, scope, and snapshot/version**.
2. Before recording KEEP, check **current JML/eligibility state** if data could have changed.
3. If role mapping or resource scope changed materially, flag **STALE/REVIEW_AGAIN**.
4. KEEP must never be used to **re-provision validly removed access**.
5. Stale callbacks or events must never override newer **Leaver/deny** states.
6. Idempotency and optimistic concurrency prevent reviewers/workers from overwriting each other.

### 8.1. Decision Objects Need Immutable Identifiers

Example object:

```json
{
  "campaignId": "recert-2026-q4",
  "reviewItemId": "item-2098",
  "subjectIdentityId": "iam-user-1042",
  "targetAccountRef": "reports-saas/user-735",
  "entitlementRef": "audit-reader",
  "grantRef": "grant-884",
  "resourceScope": ["org-17"],
  "snapshotVersion": 42,
  "policyVersion": "recert-policy-v8",
  "decision": "KEEP",
  "reviewerIdentityId": "iam-manager-17",
  "reasonCode": "CURRENT_JOB_REQUIRES_ACCESS",
  "decidedAt": "2026-11-21T07:12:00Z"
}
```

This is an **illustrative schema**. `snapshotVersion` must reference the exact certified content; if someone alters the entitlement after the decision without bumping the version, audits may misread scope.

### 8.2. Concurrent Updates

If Security detects an SoD violation and decides REVOKE while a manager on an old snapshot clicks KEEP, the workflow must not follow “last write wins.” Actions must obey **versioning, policy precedence, and security guardrails**. Log rejected stale events for investigation.

## 9. KEEP Under RBAC: Is the Role Still Valid?

In **Role-Based Access Control (RBAC)**, users receive roles and roles receive permissions. When recertifying, reviewers need to know:

- **Role definition:** which duty does the role represent?
- **Permission mapping:** exactly what capabilities does the role currently grant?
- **Eligibility:** is the user still eligible per job/HR?
- **Assignment provenance:** granted via business role, group, or directly?
- **Role hierarchy:** are inherited permissions appropriate?
- **SoD:** does combining this role with others create conflict?
- **EffectiveAt/validUntil:** is the validity window still active?
- **Owner:** who has authority to approve keeping this role?

### 9.1. Example of a Role to Keep

An is an auditor holding `audit-reader` consisting of `reports.read` and `audit.log.read` in the right unit. Manager confirms duties, app owner confirms permission mapping, policy has no deny. **KEEP** can be valid.

### 9.2. Example of a Role to Reduce

Role `audit-admin` includes both `reports.read` and `audit.policy.modify`. An only needs to read data. **Do not KEEP** the admin role just to avoid changing permissions; the better choice is **MODIFY** to a read-only role, verify it supports the job, and remove the broad role.

### 9.3. Static Roles Do Not Mean Lifetime Grants

A static role has a predefined set of permissions, yet **user assignments must change with JML**. Recertification verifies that the assignment still has justification, not an excuse to freeze old access despite changing duties.

## 10. KEEP Under ABAC/PBAC: Are Scope and Conditions Still Right?

**ABAC** evaluates subject, action, resource, and environment; **PBAC** organizes and enforces these rules. For business access, merely confirming the role fits is not enough to KEEP the entire scope.

Example API policy:

```text
PERMIT reports.read when:
    subject.employmentStatus == ACTIVE
    AND subject has role audit-reader
    AND resource.tenantId in subject.allowedTenantIds
    AND resource.classification <= subject.clearance
    AND session meets authentication policy
    AND no active deny or SoD exists
```

Reviewers must distinguish:

- **KEEP role** because `reports.read` function is still needed.
- **MODIFY tenant scope** if `allowedTenantIds` includes tenants no longer supported.
- **REVOKE access** if the subject no longer holds a valid relationship.
- **ESCALATE** if classification/clearance lacks basis.

**A KEEP decision in IAM does not replace authorization at the PEP/API.** If the API ignores tenant conditions, a reviewer might certify a valid role while the system still leaks out-of-scope data. Test effective access and fix policies/PEPs when flaws appear.

## 11. SoD: Access Still Needed Yet Cannot Be Held Together With Another Privilege

**Separation of Duties (SoD)** prevents one subject from completing an entire risky sequence without independent control.

| Privilege A | Privilege B | Risk |
| --- | --- | --- |
| `invoice.create` | `invoice.approve` | Creating and self-approving an invoice |
| `vendor.create` | `payment.execute` | Creating a vendor and paying oneself |
| `access.request.approve` | `access.grant.admin` | Self-approving and self-granting access |
| `audit.log.modify` | `security.control.disable` | Disabling safeguards and altering trails |

An entitlement can be **individually valid** yet **cannot be kept simultaneously** with another entitlement.

### 11.1. Static, Dynamic, and Object-Level SoD

- **Static SoD:** prohibits simultaneous assignment of conflicting roles/privileges.
- **Dynamic SoD:** prohibits simultaneous activation per session/context where supported.
- **Object-level SoD:** prohibits someone from approving a transaction they themselves created, even if the Maker role was removed or sessions switched.

For instance, An previously created `payment-782` and now holds an approval role. Keeping `payment-approver` can be valid only if policy and API **block self-approval** on that transaction. If the organization forbids the role combination outright, resolve it at assignment time rather than delaying simply because a reviewer agreed.

### 11.2. Reviewer KEEP Cannot Override Guardrails

A reviewer can confirm business need yet **lacks authority to waive** mandatory SoD policies. Route to an authorized exception workflow, reassign duties, or revoke the conflicting access.

## 12. Direct Entitlements, Nested Groups, and Multiple Grant Sources

One permission can arrive from multiple sources:

```text
Identity An
  ├── IAM business role: audit-reader ----> reports.read
  ├── Project grant: PRJ-52 -------------> reports.read
  └── Nested group: legacy-finance ------> reports.export
```

If the reviewer keeps `audit-reader`, that **does not certify** grants from `PRJ-52` or `legacy-finance`. Some UIs collapse privileges into a single line like “reports access”; drill-down capability is required to see grant paths and scope.

### 12.1. Grant Provenance Rules

Store provenance such as:

| Field | Example | Role |
| --- | --- | --- |
| `grantId` | `grant-884` | Specific assignment key |
| `sourceType` | `BUSINESS_ROLE`, `DIRECT`, `JIT` | Grant path |
| `sourceRef` | `AR-2048` | Request/approval/task |
| `targetId` | `reports-saas` | Target system |
| `entitlementRef` | `reports.read` | Privilege |
| `scope` | `org-17` | Scope |
| `validUntil` | 31/12 | Expiry |
| `owner` | `data-owner-29` | Accountable party |

Keeping only the business role while an unowned direct grant `reports.export` remains means the campaign cannot claim all of An's access is certified.

### 12.2. What If Access Vanished Before the KEEP Decision?

**Do not restore it just because the old snapshot held the access.** Determine why it disappeared—new policy, new JML event, or grant source change. If work truly requires re-granting, use a **new Access Request** with independent approval/provisioning rather than turning recertification into a silent grant.

## 13. KEEP for Time-Bound, JIT, and PAM Access

Privileged or project-based access typically **carries an expiration date**. A KEEP decision must clarify whether it is:

1. Certifying **eligibility** to request activation.
2. Certifying an **active assignment** currently granted.
3. Requesting a **grant extension**.
4. Requesting **JIT session activation**.

These are **four distinct actions**.

| Scenario | Appropriate Decision | Must Not Infer |
| --- | --- | --- |
| Eligible PAM role still needed for on-call | KEEP eligibility if policy permits | Indefinite active production session |
| JIT grant expired after incident | REVOKE/expire on schedule | KEEP to prolong old session |
| Project approval expiring yet duty continues | RENEW via separate workflow | Auto-extended because reviewer clicked KEEP |
| Privileged role broader than needed | MODIFY to narrow scope or JIT | KEEP standing admin for convenience |
| Managed emergency credentials | Check owner, protection, and rotation | Retaining untracked shared passwords |

### 13.1. Standing Privilege vs. JIT

A `prod-deployer` role may be statically defined yet **activated only via PAM/JIT against a change ticket**. A reviewer can KEEP the ability to **request access per process**, yet has no basis to pre-grant `prod-admin` to a user 24/7.

### 13.2. Tokens, Sessions, and Grants Have Different Lifecycles

Even after an assignment expires, self-contained access tokens or local sessions may continue working. Certification or revocation must account for **PEP blocking, token lifetime, introspection, session invalidation, and target rights** aligned with risk. Never equate “removed IdP group” with “zero effective access remains.”

## 14. Certifying Retention in Joiner

During **Joiner**, many rights are granted under onboarding policies. Recertification can verify **baseline roles fit actual duties and timing**, especially for high-risk exceptions.

| Case | Review Question | Outcome |
| --- | --- | --- |
| Account pre-provisioned before start date | Has `effectiveAt` arrived? | Do not KEEP premature active access |
| `employee-basic` role | Does new hire have valid HR relationship and need portal? | Can KEEP |
| `sales-agent` role | Assigned to sales in the right region? | KEEP matching role/scope |
| `global-admin` appeared automatically | Is there separate privilege justification? | REVOKE/ESCALATE |
| App account does not exist yet | Is it a provisioning failure? | Do not use KEEP to create grants |

**Certifying retention does not replace initial provisioning checks.** If a Joiner has not received the right role, handle it via appropriate access request/assignment rather than marking KEEP for a missing entitlement.

## 15. Certifying Retention in Mover

**Mover** happens when an identity switches departments, roles, projects, units, or working status. This is hazardous because old access can **linger** even after duties change.

Example — An moves from Sales to Audit:

| Entitlement | Before Mover | Current Need | Decision |
| --- | --- | --- | --- |
| `employee-basic` | Yes | Still an employee | KEEP |
| `sales-agent` | Yes | No longer in Sales | REVOKE |
| `crm-editor` direct | Yes | No longer needs CRM edit | REVOKE |
| `audit-reader` | Yes | Matches audit duties | KEEP |
| `report-export-global` | Yes | Needs to read `org-17` only | MODIFY |
| `prod-operator` eligible | Yes | No longer in operations | REVOKE |

### 15.1. Do Not Default to KEEP Because the New Manager Does Not Understand Old Roles

A new manager may not recognize technical names of old roles. If descriptions or owners are missing, **ESCALATE** to the app owner/Security to verify. Never default to KEEP to retain everything across a staff transfer.

### 15.2. JML Revocation Does Not Wait for Recertification

If HR confirms Mover on 01/11, the system should remove Sales access per policy **right at effective time**, not wait for next quarter's campaign. Recertification is a layer to **verify and detect residual rights**, not a mechanism to delay revocation.

### 15.3. Post-Mover KEEP Must Use Current Context

If the snapshot was taken before Mover, a reviewer must not certify based on old functions. Update HR details, manager, unit, duties, and role mapping before making a decision.

## 16. Certifying Retention in Leaver

**Leaver** terminates access justification from the ended relationship. If accounts/privileges remain at targets, that is an **offboarding finding**, not an entitlement eligible for KEEP simply because it once had approval.

Related checks:

1. Are HR/contractor status and `effectiveAt` verified?
2. Are new sign-ins blocked at IdP/directory?
3. Are groups/application roles deprovisioned via SCIM/API?
4. Are local accounts, direct grants, or secondary accounts still active?
5. Are sessions, refresh tokens, access tokens, SSH keys, or PAM grants still usable?
6. Do privileges from other independent relationships still have clear justification and owners?
7. Has target state been read back and open remediation addressed?

**Never use KEEP to override an effective Leaver.** If an enterprise confirms a person still holds an independent partner relationship, **separate grant sources by relationship** and verify eligibility separately; never merge old contract privileges into the new relationship.

### 16.1. Leaver Occurs After a Reviewer Selects KEEP

```text
10:00 Reviewer KEEPs An's reports.read role.
11:00 HR confirms Leaver effectiveAt=11:00.
11:01 IAM must block access per Leaver.
11:10 Recertification worker receives delayed KEEP callback.
11:10 Must not restore role or session from stale decision.
```

**Newer authoritative JML events must be processed per policy**, never invalidated by stale KEEP callbacks.

### 16.2. Rehire

When someone returns, identity must be verified and entitlements computed from the new role. **KEEP from an earlier stint is no basis for auto-restoring** old roles, approvals, or privileges.

## 17. Contractors, Partners, and Multiple Valid Relationships

Not every subject belongs to a traditional employee HR record. Contractors have **sponsors**, contracts, and expiration dates; partners may hold project-scoped tenants/entitlements.

| Scenario | KEEP Conditions to Verify |
| --- | --- |
| Contractor extends contract | Extension recorded by authoritative source and approved by sponsor |
| Partner switches project | Does the new project still need the entitlement, and did scope change? |
| Sponsor leaves | Who has authority to take over and review? |
| One person holds two contracts | Which entitlement originates from which contract? |
| Account lacks an HR record | Is there another authority source, or is it an orphan identity? |
| Project access expired | Do not auto-extend via KEEP |

**No HR record does not always mean Leaver**, as enterprises may track partners in separate sources. Yet if no trustworthy relationship source or owner can be identified, mark **ESCALATE/UNKNOWN** rather than assuming access is justified.

## 18. Certifying Retention for Service Accounts and Workloads

**Service accounts, service principals, CI/CD runners, and workload identities** lack an employee “job title” in the ordinary sense. Reviewers are typically **system owners, workload owners, and API/resource owners**, not an HR manager for a machine principal.

| Question | Example Evidence |
| --- | --- |
| Is the workload still used? | Deployment, job schedule, owner confirmation |
| What is it used for? | `report-sync-prod` generates daily reports |
| Actual scope required? | `reports.write` on `org-17` |
| Excess privileges? | Holds `tenant.admin` when only report write is needed |
| Are credentials still valid? | Rotation, certificate/secret expiry, workload federation |
| Who is accountable? | Team owner and on-call operations engineer |
| Any dependencies if revoked? | Downstream services and transition plan |
| Any decommission plan? | Job retirement date and target access readback |

For example, `report-sync-prod` holds `tenant.admin`. Because the workload only needs `reports.write`, the proper decision is **MODIFY**, narrowing scope and testing the job—not keeping broad privileges simply because “the job still runs fine.”

### 18.1. Owner Leaves the Company

When the person who owned a workload becomes a Leaver, **transfer ownership, check dependencies, rotate potentially known credentials, and review API grants**. Do not auto-delete every service principal serving a valid system, nor keep unowned workloads indefinitely.

### 18.2. App-Only Tokens Do Not Prove User Authorization

If a backend calls an API with OAuth Client Credentials, that is **workload privilege**. When a user asks the backend to perform a business action, the backend must verify the user's own authorization; never use KEEP on an app-only grant as authorization for arbitrary user actions (*confused deputy*).

## 19. Exceptions: When Access Must Be Retained Beyond Baseline

Occasionally urgent work or handover requires retaining an entitlement outside baseline. Do not assign an ordinary KEEP and ignore policy. Require a governed **EXCEPTION** workflow.

An exception should include:

- Verified identity/workload and target.
- Specific entitlement, actions, and resource scope.
- Purpose, task/change/ticket, and owner.
- Why narrower access cannot be used.
- Authorized approval, independent when required.
- `validFrom`, `validUntil`, auto-expiration or termination condition.
- Compensating controls: strong MFA, session monitoring, dual control, audit.
- Post-use review and revocation verification.

**Break-glass does not mean permanent admin.** An emergency exception must not turn into a vague KEEP every cycle to preserve privileges without documenting risk and duration.

### 19.1. When Certification Cannot Be Completed

If source data is insufficient to determine what permissions a role grants, or the owner is unknown, the right decision is **NEEDS_INFO/ESCALATE** with an SLA. For high-risk privileges, temporary restriction per policy may be needed during investigation.

## 20. Evidence of a KEEP Decision

A recertification record must explain **who, what access, where, why, under which policy, and based on data from when**.

Design **YAML example**, not a mandatory IGA product schema:

```yaml
campaignId: recert-q4-2026
itemId: recert-item-2098
subject:
  identityId: iam-user-1042
  relationshipType: employee
  employmentStatus: ACTIVE
target:
  systemId: reporting-saas
  accountId: reports-user-735
  entitlementId: audit-reader
  resourceScope:
    - org-17
grant:
  grantId: grant-884
  grantSource: IAM_BUSINESS_ROLE
  validUntil: "2026-12-31T17:00:00Z"
snapshot:
  collectedAt: "2026-11-20T02:00:00Z"
  version: 42
review:
  decision: KEEP
  reasonCode: CURRENT_AUDIT_ASSIGNMENT
  reviewerIdentityId: iam-manager-17
  decidedAt: "2026-11-21T07:12:00Z"
  policyVersion: recert-policy-v8
  reviewerAuthorityVerified: true
  sodCheck: PASS
postDecision:
  action: NO_NEW_GRANT
  effectiveUntilUnchanged: true
  revalidation: PASSED
```

**Do not store tokens, passwords, client secrets, cookies, MFA seeds, or full HR records** in recertification decisions. Use IDs and controlled references when tracing back to evidence.

### 20.1. Distinguishing Timestamps

| Timestamp | Meaning |
| --- | --- |
| `snapshotAt` | When inventory was collected |
| `reviewAssignedAt` | When item was assigned to reviewer |
| `decidedAt` | When reviewer selected KEEP |
| `revalidatedAt` | When system verified conditions still held |
| `grantExpiresAt` | When grant validity expires |
| `nextReviewDueAt` | Next review milestone per policy |
| `revokedAt` | When revocation was sent/executed if needed |
| `revokeVerifiedAt` | When absence of access was verified at target |

**A new recertification date does not automatically become a new grant expiration date.** These are two timestamps with distinct meanings.

## 21. Safely Recording KEEP in a Workflow

### 21.1. Pseudocode

```text
certifyKeep(reviewItemId, reviewer, expectedVersion):
    item = loadReviewItem(reviewItemId)

    require(item.version == expectedVersion)
    require(item.status IN {PENDING_REVIEW, IN_REVIEW})
    require(reviewerIsAuthorized(reviewer, item))
    require(not prohibitedSelfCertification(reviewer, item))

    snapshot = loadTrustedSnapshot(item)
    require(snapshot.identityMappingVerified)
    require(snapshot.completeAndFreshForRisk)
    require(item.entitlementAndScopeMatch(snapshot))

    lifecycle = readCurrentTrustedLifecycle(item.subjectIdentityId)
    require(lifecycleAllowsEntitlement(lifecycle, item))

    currentGrant = readCurrentGrantProvenance(item.grantId)
    require(currentGrant.existsAndIsValid)
    require(currentGrant.entitlementScopeMatches(item))
    require(not currentGrant.expired)

    policy = loadCurrentApplicablePolicy(item)
    require(noApplicableDenyOrSoDConflict(policy, item, lifecycle))
    require(businessJustificationIsSufficient(item, reviewer))

    atomically:
        appendImmutableDecisionEvent(
            decision = KEEP,
            actor = reviewer.identityId,
            scope = item.scope,
            policyVersion = policy.version,
            snapshotVersion = snapshot.version
        )
        updateReviewItemVersionAndStatus(CERTIFIED_KEEP)

    // DO NOT emit ADD_ROLE, CREATE_GRANT, or EXTEND_EXPIRY
    return CERTIFIED_KEEP
```

This is **illustrative pseudocode**, not an actual IGA implementation. Systems allowing owners to change expiration when selecting KEEP must treat that as a **controlled renewal** with explicit separate approval; never silently alter `validUntil`.

### 21.2. Why Compare Versions?

Two reviewers or workers may act on the same item. If Security selects REVOKE for SoD while a manager on an old snapshot clicks KEEP, **last-write-wins** can erase a safe decision. Use **optimistic concurrency / compare-and-swap**, policy precedence, and auditing to reject stale updates.

### 21.3. Avoid Unnecessary Side Effects

KEEP on an existing entitlement generally requires recording **decision/evidence**, not calling a connector to “ensure the entitlement exists.” If access was already removed by Mover or an incident, auto-re-adding it creates an **out-of-policy regrant**. Access that is truly missing yet needed must go through a **new access request or authorized remediation**, checking JML and SoD.

## 22. After KEEP, Does the System Have Any Remaining Work?

KEEP does not mean zero follow-up work. Tasks may include:

- Storing audit records and **reason codes**.
- Marking the reviewer's item complete.
- Updating the **next review milestone** if policy allows, without auto-extending the grant.
- Checking snapshot validity and raising findings if role mappings change.
- Confirming **constraints/obligations** remain enforced at the application.
- Opening a **MODIFY** task if the reviewer confirmed business need yet wants narrower scope.
- Proposing JIT instead of standing privilege for the next cycle.
- Reporting uncertified entitlements or items awaiting an owner.

**KEEP does not mean every follow-up action is a NO-OP**, yet it **must never turn into granting extra permissions the reviewer did not approve**.

### 22.1. Can Many KEEP Items Close a Campaign?

A campaign may have 100 KEEP items and 20 unexecuted REVOKE items. **Review decisions completed** does not mean **remediation completed**. Reports must separate both metrics and open findings.

## 23. Remediation When Items Do Not Qualify for KEEP

A reliable process must handle alternative outcomes:

| Finding | Decision | Next Action |
| --- | --- | --- |
| No longer job-related | REVOKE | Remove grant or assignment, readback |
| Still needed but overly broad scope | MODIFY | Provision narrow right-scoped access, remove broad part, verify |
| Role creates SoD conflict | REVOKE/ESCALATE | Decide per policy, do not blindly retain |
| Missing owner | ESCALATE | Find owner, assess risk and deadline |
| Entitlement already expired | EXPIRED/REVOKE | Process grant lifecycle, do not KEEP to renew |
| Snapshot data missing | NEEDS_INFO | Supplement inventory, do not certify on incomplete data |
| User is Leaver | REVOKE/OFFBOARD | Block access, handle sessions/credentials |
| Access has grant path outside IAM | RECONCILE | Trace provenance, do not conclude from IdP group alone |
| Justified need outside baseline | EXCEPTION | Owner, approval, scope, expiry, and compensating controls |

### 23.1. Desired – Observed – Effective Access

Distinguish:

- **Desired access:** access permitted by HR, policy, roles, duties, and approvals.
- **Observed access:** actual accounts/groups/roles reported by target systems.
- **Effective access:** actions a user is actually allowed to execute at APIs, sessions, and resources.

A REVOKE decision completes only when **the required target state is verified**. If an old session still permits a sensitive action, handle tokens/sessions or the PEP per platform capabilities. `connector success` does not equal `effective access denied`.

### 23.2. Access With Multiple Grant Bases

An entitlement required by two valid roles may remain when one role is removed. Recompute expected access from **all grant sources** to avoid **wrongly removing still-needed access** or **retaining unjustified access**. If the goal is completely eliminating a permission, address all relevant valid and invalid grant paths.

## 24. Quality Controls When Reviewers Bulk-Select KEEP

A **KEEP ALL** button may fit low-risk baseline roles with strong evidence, yet easily causes **review fatigue** and rubber-stamping when used on sensitive privileges.

Signals to monitor:

- Reviewers KEEP hundreds of items within seconds.
- All entitlements, including admin/SoD conflicts, receive the same generic rationale.
- Ownerless or under-described privileges are still marked KEEP.
- Snapshot exceeded freshness requirements without UI warning.
- Manager always selects KEEP despite employee Mover events.
- Direct grants outside the catalog are not inspected in detail.
- Very broad roles are certified solely because “recently used.”
- Expired privileges have `validUntil` auto-extended on KEEP.

Controls:

1. **Prioritize review by risk:** high privileges require item-by-item evaluation and detailed justification.
2. **Show real impact:** which permissions does the role actually contain?
3. **Mandate reason code + justification** for sensitive privileges.
4. **Restrict bulk actions** or require extra confirmation for risky sets.
5. **Post-campaign sampling** to find poorly justified decisions.
6. **Retain audits** of rapid clicks, delegations, and overrides.
7. **Never use overdue timeouts as implicit Keep** when policy requires explicit attestation.

**The goal is not forcing reviewers to click more**, but giving them sufficient data for decisions to be accurate and auditable.

## 25. Metrics Measuring Retention Certification Quality

| Metric | Meaning |
| --- | --- |
| **KEEP rate by risk tier** | Detects abnormal retention rates on high-risk rights |
| **KEEP with sufficient justification** | Share of decisions with specific rationale |
| **Stale KEEP decisions blocked** | Stale decisions blocked before causing regrants |
| **KEEP of expired grants** | Errors retaining/extending temporary access against policy |
| **Privileged standing access retained** | Share of long-lived privileges remaining post-review |
| **SoD conflicts certified** | Indicator of broken process or policy needing remediation |
| **Unknown/incomplete entitlement items** | Data coverage gaps |
| **Review completion rate** | Decision progress |
| **Remediation verification rate** | Share of fixes/removals verified |
| **Unowned rights retained** | Privileges lacking clear owners still kept |
| **Role-to-permission drift** | Actual permissions differing from approved catalog |
| **Post-Mover excess access** | Old-role privileges lingering |
| **Post-Leaver residual access** | Access/sessions still working after offboarding |
| **Regrant after revoke** | Removed access re-granted without basis |
| **Reviewer bulk-KEEP anomalies** | Rubber-stamping signals |
| **Time to resolve escalations** | Ability to resolve under-evidenced items |

Never judge a campaign by **the higher the KEEP rate, the better**. A very high KEEP rate may simply reflect well-fitted baseline roles, or it may signal careless review. Analyze **risk, coverage, evidence, and remediation** together.

## 26. Practical Scenario: Four Different Decisions for the Same User

Suppose An is now an internal auditor in `org-17`. Previously An worked in Sales; accounts use SSO, and some SaaS apps still carry direct grants.

| Item | Observed | Current Need | Decision |
| --- | --- | --- | --- |
| `employee-basic` | IdP Group | Needs portal access | KEEP |
| `audit-reader/org-17` | IAM business role | Needs to read unit reports | KEEP |
| `crm-editor` | Old Sales group | No longer has Sales duties | REVOKE |
| `finance-export-global` | SaaS direct grant | Needs `org-17` reports only | MODIFY |
| `prod-operator` eligible | PAM | No longer on production on-call | REVOKE |
| `legacy-local-admin` | Local account | Unresolved owner/mapping | ESCALATE |

### Step 1 — Retain Baseline Access

Manager checks An is ACTIVE, needs the portal, and the role stays within baseline. `employee-basic` receives **KEEP**, records a reason code, and creates no new grant.

### Step 2 — Retain Scoped Audit Role

Manager confirms duties, data owner checks `org-17`, IAM checks SoD and version. `audit-reader/org-17` can receive **KEEP**. If the role was silently broadened to read all tenants unknown to the reviewer, the decision must be **re-evaluated**.

### Step 3 — Revoke Sales

`crm-editor` no longer has a basis. Workflow removes the role/group and checks the target; if an access token carrying Sales claims remains valid at the API, the system must not record “fully blocked” before handling per policy.

### Step 4 — Narrow Export Privilege

The data owner does not KEEP `finance-export-global`. The workflow provisions `org-17`-scoped permission if needed, verifies permitted actions, and removes the global role. Rollout order must evaluate SoD and risk rather than leaving both old and new rights active long-term.

### Step 5 — Handle PAM and Local Account

`prod-operator` is no longer needed, so revoke eligibility/active sessions per policy. `legacy-local-admin` lacks clear identity mapping, so **ESCALATE** to the target owner; neither certify nor remove blindly.

### Step 6 — Separate Review Results from Remediation

```text
Review decisions:
  employee-basic          KEEP
  audit-reader/org-17     KEEP
  crm-editor              REVOKE
  finance-export-global   MODIFY
  prod-operator           REVOKE
  legacy-local-admin      ESCALATE

Remediation after first run:
  crm-editor              VERIFIED_REVOKED
  finance-export-global   PENDING_TARGET_READBACK
  prod-operator           ELIGIBILITY_REMOVED / SESSION_UNKNOWN
  legacy-local-admin      OWNER_INVESTIGATION_OPEN

Conclusion:
  DECISIONS_RECORDED = TRUE
  REMEDIATION_COMPLETE = FALSE
```

**Two valid KEEP decisions do not make the campaign complete** while items requiring modification/removal remain open. Reviewers and IAM must track findings until evidence or approved exceptions exist.

## 27. Edge Cases to Consider

### 27.1. KEEP for an Unprovisioned Entitlement

Invalid as an attestation of **existing access**. If access is needed yet missing at the target, route to an **Access Request or approved provisioning remediation**, checking current state and verifying after provisioning.

### 27.2. KEEP on a Snapshot After User Changed Managers

Verify the reviewer still holds authority. The old manager may have lost approval rights by decision time; never accept approvals from someone lacking authority.

### 27.3. Two Reviewers Disagree

Manager picks KEEP, data owner picks REVOKE. The system must enforce designed **approval policies and conflict resolution**, not pick randomly or take the latest timestamp. For high-risk privileges, Deny/guardrails may carry mandatory precedence.

### 27.4. Role Changed Permission Mapping

The role is still called `audit-reader`, yet the app added `reports.export` to it. A KEEP based on old meaning does not certify the new export privilege. **Re-review role impact** against the current catalog/policy version.

### 27.5. User Holds Two Valid Relationships

A user is both a contractor on project A and a partner on project B. When A ends, revoke A's grants; independent grants from B may receive KEEP after verification. Do not default to deleting everything or keeping everything.

### 27.6. Target Lacks Permission Readback

If an app has no inspection API, use a manual procedure with an owner, controlled evidence, and documented confidence level. Never mark VERIFIED solely because a request sent successfully.

### 27.7. Marked KEEP Yet User Becomes Leaver Shortly After

A KEEP decision does not lock access until the next review cycle. A **Leaver event** must still block and revoke per policy, even if KEEP was signed minutes earlier.

### 27.8. System Auto-Regrants After REVOKE

A role provisioning rule may re-assign entitlements from stale HR/IdP data. Fix the **grant source and desired state**, not only remove once in SaaS; otherwise recertification decisions lack lasting effect.

### 27.9. Access Exists Without Clear Account Ownership

Do not KEEP based on name/email. Verify mapping, account owner, and identity source. For orphaned privileges, apply appropriate risk remediation.

### 27.10. “Unused” Privilege Serving DR

Have the owner confirm the special need and consider an **eligible/JIT** role with activation bounds instead of 24/7 standing privilege. If still retained with KEEP, explain why and apply compensating controls.

## 28. Test Matrix for KEEP Decisions

| Test Case | Expected Outcome |
| --- | --- |
| User ACTIVE, matching duty/scope, owner approves | KEEP with evidence |
| User lost old function after Mover | Do not KEEP old access |
| User Leaver yet reviewer clicks KEEP | Blocked/stale, no regrant |
| Role revoked before KEEP callback | Do not re-provision entitlement |
| Access past `validUntil` | No implicit extension |
| Unauthorized reviewer | Reject decision or ESCALATE |
| Reviewer self-KEEPs sensitive privilege against policy | Block self-certification |
| Role creates SoD conflict | Do not KEEP against guardrail |
| Scope broader than needed | MODIFY/REVOKE, do not KEEP as-is |
| App role mapping changed post-snapshot | Mark stale/re-review |
| Snapshot missing pagination | Do not certify as complete |
| Ownerless direct grant outside IAM | NEEDS_INFO/ESCALATE |
| Same permission from two grants | KEEP/REVOKE exact source, do not misinfer effective access |
| PAM eligible yet inactive | Include in recertification per risk |
| Active JIT session past expiry | Do not extend via KEEP |
| Workload with owner and minimal scope | KEEP per purpose + credential lifecycle |
| Workload no longer deployed | Decommission/REVOKE after dependency check |
| Two reviewers decide oppositely | Apply conflict policy, no last-write-wins |
| Reviewer bulk-KEEPs high-risk rights | Audit/alert or block per policy |
| Connector reports success yet target still holds right post-REVOKE | Not remediation verified |
| Rehired user with new role | Do not restore rights from old KEEP |
| API omits tenant check | Fix PEP/policy; KEEP role is insufficient |
| New Security Deny appears | Old KEEP cannot override Deny |
| Access still needed yet absent | New Access Request, do not turn KEEP into GRANT |

**Do not test decision labels alone.** Verify **audits, eligibility, lifecycle, target state, sessions, and PEPs** on high-risk paths.

## 29. Implementation Checklist for Certifying Retention

1. Does the reviewed access have exact **subject, account, entitlement, scope, and grant source**?
2. Have identity mapping and current HR/contractor/workload relationships been verified?
3. Do roles/permissions have **actual impact descriptions**, not only cryptic technical codes?
4. Is the snapshot fresh enough, targeting the right system, with complete pagination/tenants?
5. Is the reviewer authorized, knowledgeable about the business, and independent when needed?
6. Is there positive rationale that the job **still needs** this entitlement?
7. Can narrower access be used under **least privilege**?
8. Are SoD, tenant isolation, data classification, and policy Denies checked?
9. Are `validUntil`, grants/approvals still valid and protected from auto-extension?
10. Is **KEEP distinguished from GRANT, RENEW, and EXCEPTION**?
11. Is provenance clear for direct, group, inherited, and PAM/JIT grants?
12. For privileged rights, are owners, session/credential policies, and JIT considered?
13. For workloads, are purpose, dependencies, owner, API scope, and credential lifecycle covered?
14. Are decisions bound to policy version, snapshot version, and timestamps?
15. If Mover/Leaver or a new deny arrives, are stale KEEPs and regrants blocked?
16. Do REVOKE/MODIFY decisions undergo remediation and readback rather than stopping at reviewer click?
17. Does the campaign separate completion of **review decisions** and **verified remediation**?
18. Do audits include sufficient reason codes without storing secrets/PII?
19. Are bulk-KEEP anomalies, ownerless rights, and overdue exceptions tracked?
20. Is it clear to users that KEEP does not mean access lasts forever?

## 30. Self-Check Questions

**Question 1.** A manager chooses KEEP for `audit-reader`. Does this decision re-grant the role to the user?

**Answer:** No. KEEP is **confirmation to retain existing access** in the reviewed scope. If access was removed, investigate why and use a valid provisioning workflow if still needed; never auto-regrant from KEEP.

**Question 2.** A privileged entitlement expires tomorrow. Does a reviewer clicking KEEP today extend it for another quarter?

**Answer:** No. **Renewal (RENEW/EXTEND)** is a separate decision requiring workflow and policy time limits. KEEP does not auto-modify `validUntil`.

**Question 3.** An employee is still ACTIVE yet just moved from Sales to Audit. Is there sufficient basis to KEEP `crm-editor`?

**Answer:** Not simply because ACTIVE. Valid CRM duties must be demonstrated; otherwise REVOKE old access per Mover.

**Question 4.** A role includes `reports.read` yet also grants tenant-wide export. The employee only needs to read one unit. Should the whole role receive KEEP?

**Answer:** No. Consider **MODIFY/REDUCE** to a narrow role/scope, verify before/after, and remove broad privilege.

**Question 5.** A reviewer keeps access on day 1, yet HR reports Leaver on day 2. Is the KEEP decision still a basis to retain access after Leaver?

**Answer:** No. Effective Leaver removes the underlying basis; block, revoke, and reconcile per policy rather than relying on prior KEEP.

**Question 6.** A reviewer does not know what `APP_FIN_214` actually grants. Should they pick KEEP to move fast?

**Answer:** No. Require role/permission mapping, owner, and real impact; pick NEEDS_INFO/ESCALATE when evidence is insufficient.

**Question 7.** A permission comes from two grants. Does keeping one grant certify effective access through the other source?

**Answer:** No. Decisions must bind to the **reviewed source/assignment**. Access granted by another source has its own lifecycle and basis.

**Question 8.** A service principal runs a production job while holding `tenant.admin`. Is “the job has no errors” enough reason to KEEP?

**Answer:** No. Determine **minimum permissions** for the job, consider MODIFY scope, review owner/credentials, and test dependencies before changing.

**Question 9.** A campaign has 100% of items marked KEEP or REVOKE, yet REVOKE requests have not executed in SaaS. Can full remediation be reported?

**Answer:** No. **Decision completion differs from remediation verification completion.** Track target operations and verify access disappeared.

**Question 10.** A user lost a role after Mover, yet an old KEEP callback arrives. What must the system do?

**Answer:** Check snapshot/version and current JML status; **reject regrant**, log stale decision, and require a new review if access is genuinely needed.

## Conclusion

**Certifying retention (KEEP) in Access Recertification is a justified decision to continue maintaining an existing entitlement for the right person, right duties, right scope, and right term.** A valid decision requires **authorized reviewers, trustworthy and fresh data, clear grant provenance, and checks for least privilege, SoD, and current policies**. KEEP **never re-grants revoked access, never auto-extends temporary grants, and never overrides Mover/Leaver statuses**. When access is no longer appropriate, reviewers must choose REVOKE, MODIFY, ESCALATE, or an approved exception, while tracking remediation until target state and effective access are verified. Connecting recertification with **IdP/SSO, SCIM, RBAC/ABAC/PBAC, PAM, workload identities, and auditing** reduces residual access across **Joiner–Mover–Leaver** while ensuring legitimate workers retain **the exact access they genuinely need**.
