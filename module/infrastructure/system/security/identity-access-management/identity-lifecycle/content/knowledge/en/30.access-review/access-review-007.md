# Reviewer Assignment in Access Review and IAM Identity Lifecycle Management

## 1. What Is Reviewer Assignment?

**Reviewer assignment** is the process of identifying, verifying, and routing **the right authorized person or group** to evaluate each access item (*access review item*) in an access review (*access certification*) campaign. The system does more than send a notification: it must prove **why the reviewer was chosen, whether they possess sufficient context and decision authority, whether any conflict of interest exists**, and who takes accountability if the reviewer is absent or overdue.

For example, when reviewing employee Minh’s `finance-payment-approver` entitlement, a line manager can confirm Minh still handles payment duties; however, **the data owner or application owner** is needed to confirm whether that privilege level meets financial controls. Routing solely to “nearest manager” with an Approve button may finish the campaign administratively while **retaining sensitive privileges without proper authority**.

Within module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**, reviewer assignment supports **Joiner–Mover–Leaver (JML)** by placing granted/retained rights into an accountable attestation workflow. Decisions connect **HRIS/contract registries, IdP, SSO, SCIM, RBAC/ABAC, IAM/IGA, PAM, service identities, reconciliation, and auditing** to curb **accumulated or residual access** after role changes and departures.

After this lesson, readers can design reviewer routing by subject and entitlement, establish **owners, delegates, escalation chains, SoD, and multi-stage reviews**, handle mid-cycle manager/owner changes, and distinguish **assigned reviewer, decision recorded, remediation executed, and effective access verified**.

> Reviewer assignment is a **decision about review authority**, not proof that a user’s entitlements are accurate. Even when a reviewer confirms revocation, the workflow must still execute target updates and reconcile live state.

## 2. Where Reviewer Assignment Fits in IAM/IGA Architecture

In an Identity Governance and Administration (IGA) program, identities, accounts, roles, groups, and direct grants are consolidated into **items requiring attestation**. Policies govern which items need review and select qualified reviewers; reviewers decide keep, modify, revoke, or escalate; connectors execute changes; reconciliation verifies actual target state.

```mermaid
flowchart LR
    HR["HRIS / Contract / Service registry"] --> ID["IAM identity registry + JML"]
    ID --> R["IGA review campaign"]
    CAT["Role, app, and data-owner catalog"] --> ROUTE["Reviewer assignment policy"]
    R --> ROUTE
    ROUTE --> TASK["Review items + reviewer tasks"]
    TASK --> DEC["Reviewer decision / escalation"]
    DEC --> PLAN["Remediation orchestration"]
    PLAN --> CONN["IdP / SCIM / PAM / SaaS / Cloud"]
    CONN --> OBS["Observed entitlements"]
    OBS --> REC["Reconciliation + audit"]
    REC --> R
```

| Component | Responsibility | Reviewer Assignment Input |
| --- | --- | --- |
| **HRIS** | Workers, org units, managers, effective dates | Current manager, Joiner/Mover/Leaver status |
| **Contract/partner registry** | Guests, contractors, sponsors, end dates | Sponsor or partner relationship owner |
| **Identity registry** | Links one subject across system accounts | `identityId`, subject type, status, owner |
| **Role catalog / IGA** | Role catalog, risk, SoD, approvals | Business role owner, policy, risk tier |
| **Application/data catalog** | System/resource owners and sensitivity | App owner, data owner, scope |
| **Reviewer assignment engine** | Decides reviewers per policy | Candidates, authority, conflicts, fallbacks |
| **Review campaign** | Issues tasks, collects decisions, tracks due dates | Item snapshot, assignments, deadlines, evidence |
| **Provisioning connector** | Grants/revokes at targets | Execution outcomes after REVOKE/MODIFY |
| **IdP/SSO/PAM** | Authenticates reviewers and controls privileged sessions | Authentication assurance and operating rights |
| **Reconciliation/audit** | Compares actual/effective access vs. desired | Closure evidence for items/campaigns |

**Do not equate metadata storage with authoritative ownership.** Managers come from HRIS; role owners from IGA; data owners from resource catalogs; live permissions from applications. An IdP group named `reviewer-admins` does not automatically authorize approving every financial right.

## 3. Reviewers Differ from Requesters, Approvers, and Remediation Owners

In IAM, one individual may appear across multiple workflows, yet **duties and decision timing differ**.

| Role | Question Owned | Output |
| --- | --- | --- |
| **Access requester** | Who needs new or modified access? | Access request with rationale |
| **Access request approver** | Should this new request be granted right now? | APPROVE/REJECT pre-provisioning |
| **Access reviewer/certifier** | Is **existing** access still valid and necessary? | KEEP/REVOKE/MODIFY/ESCALATE |
| **Role owner** | Are role contents and permission sets still accurate? | Role definition and impact review |
| **Application/data owner** | Is access to this system/resource appropriate? | Scope confirmation and risk tiering |
| **Remediation owner** | Who removes/updates flagged entitlements? | Execution, readback, exception handling |
| **Auditor** | Does the program hold evidence and independent controls? | Quality assessment, never self-granting rights |

A manager may confirm **business need**, yet lack authority to evaluate **SoD policy design** or whether a cloud role can edit all production secrets. High-risk rights often require two attestations: **business need** and **technical/data risk**.

**A KEEP decision in an access review is not a new access request.** It attests to existing access. If the right is absent at the target, never provision it solely because a reviewer clicked KEEP; new provisioning belongs in an authorized request workflow.

## 4. Who Can Be a Reviewer?

Common reviewer types must map to explicit **authority scopes**.

| Reviewer Type | Best Suited When | Key Limitations |
| --- | --- | --- |
| **Direct manager** | Confirming employee still holds relevant duties | May lack permission/tenant/SoD knowledge |
| **Second-level manager** | Direct manager has conflict or oversight needed | Lacks deep resource detail |
| **Business role owner** | Business roles and eligibility criteria | Does not replace app/data owners for special rights |
| **Application owner** | Technical entitlements, direct grants, local accounts | May not know every user’s HR duties |
| **Data/resource owner** | Sensitive data, tenants, legal entities, documents | Requires sufficient subject and duty metadata |
| **Privileged access owner / PAM team** | Admin roles, break-glass, JIT eligible/active | Must stay independent from privilege holders |
| **Guest sponsor / contract owner** | Partner/guest access, contractual obligations | Cannot decide on behalf of host data owners |
| **Service/workload owner** | Service accounts, bots, CI/CD, automation | Not an “HR manager” of a workload |
| **Security/compliance reviewer** | SoD conflicts, high-risk exceptions, sensitive rights | Should coordinate with business/target owners |
| **Delegated reviewer** | Temporary backup for designated owner | Scoped, time-bound, conflict-checked delegation |
| **Fallback review board** | Missing owner metadata or edge cases | Must not become a convenient auto-approve path |

**No single reviewer fits every case.** A database-backup service account should have its need explained by the **service owner**, while the **data/platform owner** validates blast radius. A partner guest needs an internal sponsor confirming the contract, yet private-data access still requires the data owner.

## 5. Selecting Reviewers by Authority, Not Just Org Chart

Every **reviewer candidate** must simultaneously satisfy:

1. **Valid identity:** Verified identity/account, not a Leaver, not disabled, able to sign into the review portal.
2. **Authority:** Policy permits reviewing the exact entitlement type, resource/tenant, and risk tier.
3. **Independence:** No self-certification when policy demands independence; no SoD conflict.
4. **Knowledge:** Adequate business and entitlement context to decide soundly.
5. **Availability:** Able to complete within window, or covered by valid delegation/backup.
6. **Auditability:** Decision ties to an individual reviewer identity, never a shared account.
7. **Data visibility:** Authorized to read **just enough** review data within assigned scope.

Someone may be an employee’s nominal manager on paper yet **have transferred departments** before review day, or be a new app owner lacking visibility into a tenant’s entitlements. Routing must account for **effective dates, owner status, and scope**.

### Distinguishing Eligibility from Task Assignment

**Eligible reviewers** qualify to receive a class of items; **assigned reviewers** receive a specific task; **acting reviewers** actually decide and sign the audit record. All three may differ under valid delegation. Preserve **original assignee, effective reviewer, and substitution basis**—never overwrite the original assignee to erase history.

## 6. Unit of Assignment: Per Item, Account, or Campaign?

A campaign can span thousands of permissions. Overly coarse assignment risks **one reviewer certifying privileges beyond their authority**.

| Unit | Advantage | Risk |
| --- | --- | --- |
| **Campaign-level assignment** | Simple administration | Assignee may lack authority across all items |
| **Application-level assignment** | App owner understands system | May not know individual subjects’ job duties |
| **Identity/account-level assignment** | Manager/sponsor sees one person’s whole footprint | May miss direct grants and varying scopes |
| **Role/entitlement-level assignment** | Role/data owner decides on exact permissions | Requires accurate permission and owner mapping |
| **Resource-scope-level assignment** | Fits data, tenant, project access | Large task volume; requires sensible grouping |
| **Multi-dimensional assignment** | Pairs business need with data/technical risk | Needs orchestration and decision-aggregation rules |

**Design recommendation:** The core review unit should be an **explainable review item**: `(beneficiary identity, target account, entitlement, resource scope, grant source, snapshot)`. Tasks can batch identically authorized items to reduce clicks without **losing per-entitlement decision granularity**.

For example, `role=finance-analyst` in tenant VN can have job need verified by the manager, while `directGrant=payment-release` on the same account must be reviewed separately by **the data owner and financial controller**.

## 7. Minimum Metadata Required to Assign Reviewers

An assignment engine is unreliable if it sees only `userName` and `groupName`. Ingest sourced, versioned, timestamped metadata:

| Attribute | Example | Rationale |
| --- | --- | --- |
| `reviewItemId`, `campaignId` | `item-8041`, `q4-review` | Uniquely binds task and campaign |
| `identityId`, `identityType` | `id-518`, `EMPLOYEE` | Identifies subject and JML policy |
| `managerId` / `sponsorId` | `id-manager-22` | Business candidate |
| `roleId`, `roleOwnerId` | `FINANCE_READER`, role owner | Role candidate |
| `applicationId`, `applicationOwnerId` | `finance-saas`, app owner | System-level candidate |
| `resourceId`, `dataOwnerId` | `report-584`, data owner | Resource candidate |
| `tenantId`, `legalEntity` | `tenant-vn`, `VN` | Authority scope boundary |
| `riskTier`, `sodFlags` | `HIGH`, `PAYMENT_SOD` | Drives independence/multi-stage rules |
| `grantSource`, `observedAt` | `DIRECT`, timestamp | Provenance and snapshot |
| `sourceVersion`, `roleVersion` | HR version, policy version | Prevents decisions on stale data |
| `assignmentPolicyVersion` | `review-routing-v8` | Makes reviewer routing explainable |
| `reviewDueAt`, `timeZone` | Expiration timestamp and zone | Timely reminders/escalations |
| `currentReviewerState` | ACTIVE/DELEGATED/ABSENT | Avoids routing to unavailable owners |

**Never use email as the sole key:** emails and DNs change or get recycled. Correlate reviewers and beneficiaries by stable identity IDs from authoritative registries. Use explicit namespaces for externals and workloads to avoid cross-tenant collisions.

## 8. Reviewer Routing: Rule Matrix by Risk and Entitlement Type

A routing policy selects reviewers by entitlement category and risk tier. The table below is **illustrative**, not mandatory for all enterprises.

| Scope Under Review | Primary Reviewer | Additional Reviewer When Needed | Valid Fallback |
| --- | --- | --- | --- |
| Standard employee baseline | Current manager | Role owner if entitlement unusual | Skip-level manager / IGA triage |
| Finance business role | Manager + business role owner | Data owner for write/approve rights | Policy-designated Finance control owner |
| SaaS direct grant | Application owner | Manager confirming business need | Authorized backup app owner |
| Sensitive data access | Data owner | Security/privacy per risk tier | Data governance board |
| Cloud production admin | PAM/platform owner | Security + manager per policy | Privileged access review board |
| Break-glass admin | Security/platform owner | Independent post-use audit + ops owner | Approved emergency governance group |
| Guest/partner | Internal sponsor | Data/application owner | Backup sponsor or contract owner |
| Service account | Service/workload owner | Platform/application owner | Registered backup service owner |
| SoD conflict | Control owner / SoD authority | Business owner explanation | Escalation control board |
| Orphan account | Never assign to “default manager” | IAM investigation to find subject | Quarantine + owner resolution |

Policy must clarify whether **all** reviewers must approve or **any qualified one** suffices. Define **quorum**, **sequential review**, or **parallel review** explicitly rather than blending them into an ambiguous `APPROVED` state.

### Rule Precedence

When an item matches multiple rules (e.g., guest + admin role + sensitive data), combine rules **without weakening stricter controls**:

1. Enforce mandatory **Leaver/disabled identity, SoD, and privileged access** rules.
2. Apply **resource and tenant** ownership.
3. Confirm business need via manager/sponsor.
4. Select backups/delegates only with verified authority.
5. If still ambiguous, **escalate**—never route to the requester to hit targets.

## 9. Managing Owners and Sources of Truth for Reviewers

Reviewer assignment depends on an **ownership graph**: managers, sponsors, role owners, app owners, data owners, service owners, and security control owners. Each has distinct sources and lifecycles.

| Owner Type | Authoritative Source | Risk of Stale Data |
| --- | --- | --- |
| Manager | HRIS/org hierarchy | Movers leave old managers approving |
| Guest/contractor sponsor | Contract/partner registry | Expired guests KEPT by former sponsors |
| Role owner | Versioned IGA role catalog | Retired roles lack accountability |
| Application owner | Managed CMDB/app catalog | Team shifts route tasks to old owners |
| Data owner | Data catalog/resource governance | Confidential data certified by unauthorized staff |
| Workload owner | Service registry/CI/CD ownership | Orphaned service accounts keep cloud admin |
| Security/SoD owner | Policy/control catalog | Unresolved conflicts linger |
| Reviewer delegate | Scoped, time-bound delegation registry | Unqualified or departed substitutes |

**Never infer an entitlement’s owner from a technical group name** lacking a catalog mapping. For instance, `grp_fin_team` might be a mailing list rather than a payment-disbursement role. Verify against target and catalog before routing tasks.

### Source Precedence

If HRIS names B as the new manager while IGA cache still says A, the engine must know **which source wins at review time**. If an app owner changed in the catalog mid-sync, handle freshness rather than picking whichever name returns first. Store `sourceSystem`, `observedAt`, `effectiveAt`, and version.

## 10. Checking Conflicts of Interest and Self-Review

**Reviewer independence** is essential for sensitive privileges. Not every review demands multiple reviewers, yet **never allow self-review as the sole path for high privilege or policy-prohibited conflicts**.

Scenarios to block:

- Reviewer and beneficiary share **one identity**, even via two distinct accounts.
- Someone able to edit the role catalog acts as **sole reviewer** for their own policy-editing rights.
- Manager and beneficiary resolve to the same person due to broken identity correlation.
- A privileged admin can alter audit logs of their own certification.
- The person who granted an out-of-band entitlement certifies it without independent approval.
- Reviewer is a Leaver, suspended, or lost authority after a Mover event.
- Reviewer delegates to the item’s own beneficiary or a shared account.
- Circular delegation chains let the reviewed person certify themselves.

### Static SoD vs. Dynamic SoD

**Static SoD** prohibits holding conflicting reviewer and beneficiary roles simultaneously for sensitive entitlements. **Dynamic SoD** requires the certifying reviewer to differ from the actor who activated an admin session or executed the related transaction. In finance, **transaction-level** controls matter even more than role-name checks.

**When no independent reviewer exists**, move the item to `BLOCKED_REVIEWER_CONFLICT` or the policy-defined **control owner**—never silently drop SoD to close campaigns on time.

## 11. Reviewer Selection Algorithm: Filter, Rank, Validate, Record

An assignment engine needs a **deterministic**, explainable, testable pipeline: build candidates, filter out unauthorized/conflicted/unavailable ones, then apply priority rules or review stages.

```mermaid
flowchart TD
    A["Review item + snapshot + policy version"] --> B["Fetch candidates from manager/owner/sponsor catalogs"]
    B --> C["Resolve identityId + authority scope"]
    C --> D["Check ACTIVE, tenant, effectiveAt, availability"]
    D --> E["SoD/self-review/delegation conflict check"]
    E --> F{"Valid reviewers remain?"}
    F -->|Yes| G["Routing rule + risk tier + quorum"]
    G --> H["Assign task(s) and dueAt"]
    H --> I["Audit policy / source / chosen assignee"]
    F -->|No| J["Ownerless/conflict queue + fallback authority"]
    J --> K["Escalation and source-data remediation"]
```

### Illustrative Pseudocode

```text
assignReviewers(reviewItem, campaign, policy):
    assert reviewItem.belongsToCampaign(campaign)
    assert campaign.snapshotAndPolicyVersionAreKnown()

    candidates = candidateResolver.fromTrustedSources(
        beneficiary=reviewItem.identityId,
        roleOwner=reviewItem.roleOwnerId,
        applicationOwner=reviewItem.applicationOwnerId,
        dataOwner=reviewItem.dataOwnerId,
        managerOrSponsor=reviewItem.managerOrSponsorId
    )

    eligible = []
    for candidate in candidates:
        reviewer = identityRegistry.resolveStableId(candidate)
        if not reviewer.isActiveAt(campaign.assignmentTime):
            continue
        if not authorityPolicy.canReview(
            reviewer, reviewItem.entitlement, reviewItem.tenant,
            reviewItem.resourceScope, reviewItem.riskTier
        ):
            continue
        if conflictPolicy.hasSelfReviewOrSoDConflict(reviewer, reviewItem):
            continue
        if not availabilityPolicy.isAvailableOrHasValidDelegation(reviewer):
            continue
        eligible.add(reviewer)

    route = policy.chooseRequiredStagesAndQuorum(reviewItem, eligible)

    if not route.satisfiesIndependenceAndOwnerRequirements():
        return openTriageWithReasonAndDeadline(reviewItem)

    return persistReviewerAssignments(
        reviewItemId=reviewItem.id,
        policyVersion=policy.version,
        sourceVersions=campaign.sourceVersions,
        reviewerStages=route,
        idempotencyKey=campaign.id + reviewItem.id
    )
```

This is **pseudocode**, not an IGA API. In practice, absent reviewers should be **substituted** rather than discarded outright; primary vs. delegate selection must be explicit in policy. With multiple mandatory stages, routing must never drop a required stage merely because another stage has more candidates.

### Determinism and Idempotency

Retrying assignment must not spawn duplicate tasks for the same item/stage unless policy requires. Key by `assignmentId`, campaign/item/stage, version, and state ledger. When policy changes, perform **controlled reassignment** rather than overwriting old assignments and erasing history.

## 12. Manager-Based Review: Useful Yet Insufficient Alone

**Manager review** verifies whether an employee still needs an application/group for their job. It works well for job-function access, with clear limits:

1. Managers may not understand technical permissions behind a role.
2. Newly assigned managers may not yet know the employee’s full duties.
3. Managers may retain access for team convenience despite high data-owner risk.
4. Local or service accounts may lack an HRIS manager.
5. Multi-project staff need **project owner** attestation, not only line managers.
6. Nested groups or direct grants may be hidden from high-level role views.

**Solution:** Managers own **business need**, while technical/data owners own **permission scope and risk** per policy matrix. Basic document-reading roles might need only a manager; admin-creation or payment-disbursement roles need qualified independent reviewers.

### Manager Transfers Mid-Campaign

If manager A received a task and HRIS emits a Mover transferring the employee to manager B, policy must decide: **keep the snapshot reviewer**, transfer to B, or require both during handover. For high-risk access, revalidate reviewer authority before accepting decisions; **never accept A’s decision after A loses authority** when policy demands live authority.

## 13. Role Owner and Application/Data Owner Review

**Role owners** evaluate whether a role serves its intended purpose and avoids permission bloat; **application owners** understand technical entitlements and direct grants; **data owners** own resource scope, sensitivity, and data access.

For example, `finance-export` might be held via:

```text
IAM role: FINANCE_ANALYST
   |
   +-- IdP Group: finance-reporting
   |      |
   |      +-- SaaS entitlement: report:read
   |
   +-- Direct grant (legacy): data:export
   |
   +-- API role: invoice:approve (unexpected)
```

The manager confirms the user is a Finance Analyst; the data owner evaluates export rights, the application owner checks the direct grant, and the SoD control owner resolves `invoice:approve` against invoice creation.

### Does One Role Owner Govern All Holders?

If a role spans multiple legal entities/tenants, the role owner’s authority may cover only **role definition/eligibility**. Deciding **whether a specific person may read tenant B’s data** belongs to tenant B’s data/tenant owner. Routing must separate **role-wide review** from **assignment-level review** to stop cross-tenant overreach.

## 14. Multi-Reviewer: Sequential, Parallel, Quorum, and Conflicting Decisions

High-risk entitlements often require multiple sign-offs. Systems must define **decision aggregation semantics**, avoiding ambiguous single-button merges.

| Model | Execution | What to Watch |
| --- | --- | --- |
| **Single reviewer** | One valid reviewer decides | Fits scope and risk tier |
| **Sequential** | Manager first, data/role owner next | Later stages must see earlier outcomes and fresh changes |
| **Parallel all-required** | Concurrent owners; all must attest | Cannot finish while any mandatory stage stays open |
| **Parallel quorum** | Qualified subset decides | Quorum must preserve independence and mandatory owners |
| **Risk-triggered additional review** | First reviewer flags risk → Security joins | Early stage cannot grant/finalize risky keep |
| **Consensus/exception board** | Conflicts settled by authorized board | Record members, policy, rationale, and exception expiry |

**Never let a majority vote override a mandatory data-owner or SoD Deny**, unless an authorized exception board approves with evidence. Aggregation should default toward **Deny/REVOKE or escalation** on high-risk conflict per approved policy.

Example of a two-stage item:

```text
Stage 1 — Manager business-need review:
  Decision: KEEP (duties still require it)

Stage 2 — Data owner sensitive-scope review:
  Decision: MODIFY (restrict to VN legal entity only)

Final:
  Cannot record full KEEP across the role.
  Generate scope-narrowing remediation, then read back.
```

With `REVOKE` in one stage and `KEEP` in another, apply **risk-based conflict resolution** rather than blindly letting the last click win.

## 15. Delegation, Backup Reviewers, and Temporary Substitution

Delegation keeps campaigns moving during leave, yet **delegating never transfers all authority permanently**.

A delegation record should contain:

- **Delegator:** Original authorized reviewer.
- **Delegate:** Stable identity of the substitute.
- **Scope:** Specific apps, roles, tenants, resource classes, or review items.
- **Validity:** `effectiveFrom`, `expiresAt`, status.
- **Reason/approval:** Leave, shift handover, owner transition, exception.
- **Independence constraints:** No self-review, no SoD conflict, no circular delegation.
- **Audit:** Creator, approver, timestamps, and acting reviewer.

**Delegates must hold necessary authority**, not simply receive a “forwarded email” or shared link. For sensitive/privileged access, policy may require higher-level approval or prohibit self-delegation.

### Chains and Expiry

If A delegates to B and B delegates to C, enforce **delegation depth limits** and validate authority at every hop. Block `A → B → A` loops that bypass independence. Once a delegation expires, incomplete tasks revert to a valid owner or reassign per policy; **decisions signed by a valid delegate prior to expiry** remain valid with timestamp evidence.

### Never Use Shared Accounts

A `finance-approvers` group can act as a **candidate pool**, yet final decisions must bind to **an individual human reviewer identity** or transparently governed mechanism; avoid shared accounts that obscure accountability.

## 16. Escalation When Reviewers Are Absent, Overdue, or Lack Authority

Campaigns often stall because managers left, roles lack owners, or reviewers ignore emails. Define **escalation policies** before launch.

| Situation | Appropriate Response |
| --- | --- |
| Reviewer silent before reminder | Scheduled reminders showing entitlements and due date |
| Reviewer approaching deadline | Escalation notice to skip-level owner |
| Reviewer became Leaver/disabled | Recall tasks and route to valid substitute |
| Reviewer has SoD conflict | Exclude candidate; route to independent reviewer or control board |
| Ownerless role | Open owner-resolution/triage; never auto-approve |
| Manager missing from HRIS | Resolve sponsor/org unit from authoritative source; never pick random email |
| App retired yet role still assigned | Investigate residual access; deprovision if needed |
| Multiple reviewers disagree | Follow conflict-resolution rules; never assume last-click wins |
| Deadline passes on privileged access | Risk escalation, risk reduction/containment, owner, and SLA |

**Never default `NO_RESPONSE = KEEP`.** High-risk overdue items must escalate. **Never blindly default `NO_RESPONSE = REVOKE` everywhere** if doing so causes severe outages; calibrate policies by risk tier, entitlement, legal obligations, and recoverability.

### Fallbacks Must Rest on Authority

Lacking a manager does not empower the IAM helpdesk to KEEP cloud admin roles. **Fallback reviewers** must hold catalog/policy-recognized authority, such as a security control owner or review board. If none exists, the honest state is **BLOCKED/OWNER_UNRESOLVED**, not COMPLETED.

## 17. Lifecycle of Reviewer Assignments and Tasks

Reviewer assignment itself moves from nomination, task issuance, and reassignment through completion. Separate **assignment state** from **review decision** and **remediation outcome**.

```mermaid
stateDiagram-v2
    [*] --> CANDIDATE
    CANDIDATE --> ASSIGNED: Authority + conflict check OK
    CANDIDATE --> BLOCKED: No valid reviewer
    ASSIGNED --> IN_PROGRESS: Reviewer opens task
    ASSIGNED --> REASSIGN_PENDING: Owner/manager changed
    IN_PROGRESS --> REASSIGN_PENDING: Reviewer lost authority
    REASSIGN_PENDING --> ASSIGNED: Valid reassignment
    ASSIGNED --> OVERDUE: Past due
    IN_PROGRESS --> DECIDED: KEEP/REVOKE/MODIFY/ESCALATE
    OVERDUE --> ESCALATED: Escalate
    ESCALATED --> ASSIGNED: New reviewer
    BLOCKED --> ASSIGNED: New owner/authority
    DECIDED --> CLOSED: Decision confirmed
    CLOSED --> [*]
```

This is a **reference state machine**. **`CLOSED` on an assignment does not equal `REMEDIATION_VERIFIED` on the access review item.** If a reviewer decides REVOKE, their assignment closes while the provisioning connector may still have failed to remove access.

### Independent States to Persist

```text
reviewItem.assignmentState = DECIDED
reviewItem.decision         = REVOKE
reviewItem.executionState   = PARTIAL
reviewItem.observedAccess   = STILL_GRANTED
reviewItem.finalState       = REMEDIATION_REQUIRED
```

Maintaining this separation prevents declaring a campaign safe merely because reviewers clicked buttons.

## 18. Snapshots, Effective Dates, and Mid-Cycle Reviewer Changes

Access reviews typically run against a cutoff **snapshot**. Mid-campaign, reviewed subjects may Mover or Leaver; managers or role owners may also change.

**Distinguish two timestamps:**

1. **Observation time:** When was the entitlement observed at the target?
2. **Decision/authority time:** Were the reviewer’s authority and subject/resource status still valid when the decision posted?

An item snapshotted on 01/11 belongs to an employee who became a Leaver on 20/11. A reviewer clicking KEEP from an old inbox link on 23/11 **must never re-open access**. IGA must check live sources, event versions, and policies before accepting decisions or emitting connector actions.

### Conditional Reassignment

- **Manager change:** If business ownership transfers, update reviewers or require re-approval per rule while keeping old task history.
- **Role owner change:** Role-scoped tasks may require the new owner; revoke old owner authority where policy requires live authority.
- **Beneficiary Mover:** Re-evaluate desired roles, SoD, and scope; cancel stale items and issue fresh ones per live identity/status.
- **Beneficiary Leaver:** Prioritize revocation/termination without waiting for campaign certification.
- **Reviewer Leaver:** Recall tasks, revoke review portal access, and reassign via valid actor.
- **Policy update:** New routing rules need explicit effective dates and migration handling; never silently overwrite old decisions.

**Never use snapshots as truth to re-provision access.** Snapshots are observation artifacts evaluated alongside live source versions and policies before execution.

## 19. Reviewer Assignment Across Joiner–Mover–Leaver

### Joiner

At onboarding, IAM reads HRIS/contract registries for manager/sponsor and baseline roles. Birthright entitlements may auto-provision per approved policy. If review surfaces extra newly assigned rights, select reviewers by role, owner, and scope **at evaluation time**, not merely Day 1 department.

A Joiner lacking a clear manager **is never an excuse to auto-grant sensitive roles**. Mark `PENDING_OWNER` and issue only policy-approved baseline access.

### Mover

Movers alter managers, role eligibility, projects, legal entities, and owners. Open tasks must have **assignee validity rechecked**; obsolete rights must revoke via JML workflows. A new reviewer may need to certify new duties, while the prior reviewer may attest only to time-bound handover needs.

**Do not retain `customer-export` just because the former manager hasn’t finished the campaign.** Movers trigger independent deprovisioning; review catches leftovers.

### Leaver

Leaver events authoritatively trigger account/access termination within SLA. Reviewer assignment must never delay Leavers by “waiting for manager certification.” Departed beneficiaries’ items move to **remediation tracking** or policy automation; tasks where the departed user was the reviewer must be reassigned.

### Rehire

Returning individuals may link to historical identities under new engagements/roles. Never use KEEP decisions from a **prior lifecycle generation** to restore access. Reviewer assignment applies **new managers, owners, eligibility, and policies**, preventing resurrection of stale rights.

## 20. Reviewer Assignment for Guests, Contractors, and Partners

Guests or contractors may authenticate via a partner’s **home IdP**, yet access to the **host organization’s** resources must be reviewed by authorized reviewers on the host side.

Example: Vendor A’s employee holds a guest account in Company B’s tenant:

- **B’s sponsor** confirms the contract/project still requires this person.
- **B’s app/data owner** confirms right tenant, data, and scope.
- **Security control owner** joins for admin rights or sensitive data.
- **A’s home IdP** proves authentication yet **never holds authority to KEEP B’s entitlements**.

When B’s sponsor transfers or leaves, update guest ownership and **reassign items** without waiting for Vendor A’s HRIS. If a guest loses any authorized sponsor, quarantine or revoke per policy—never assign the guest to self-KEEP.

### Guests and Contract Expiry

Expired contracts are an authoritative truth **invalidating access need** regardless of reviewer response. Never let a KEEP decision from an old campaign extend guest access past `contractExpiresAt` without a valid contract amendment/approval.

## 21. Reviewer Assignment for Service Accounts and Workload Identities

**Non-human identities (NHIs)**—service accounts, bots, CI/CD runners, Kubernetes workloads, integrations—lack HRIS managers. Never assign reviewers via “manager of the creator employee.”

| Workload Attribute | Relevance to Reviewer Routing |
| --- | --- |
| `serviceId`, `workloadId` | Identifies the non-human entity |
| `serviceOwner`, `backupOwner` | Confirms operational need and dependencies |
| `applicationOwner` | Owns the target system granting access |
| `environment`, `tenant`, `namespace` | Scopes reviewer and entitlements |
| `credentialType` | Token, cert, secret, managed identity, federation |
| `trustPolicy` | Issuer/subject/audience and workload conditions |
| `riskTier` | Deploy, secret read, IAM policy mutation |
| `lastUsed`, `deploymentStatus` | Operational signal, never sole justification |
| `sourceRegistryVersion` | Prevents routing to outdated owners |

**Service owners** confirm ongoing workload need. **Platform/secret/data owners** confirm scope and risk. If a workload holds `cloud-admin`, prevent the pipeline author from being its sole certifier where policy demands independence.

### When an Owner Departs

Creator offboarding triggers **ownership transfer**, credential/trust review, and item reassignment—**never blindly deleting running production workloads**. Conversely, when the workload itself is decommissioned, reviews must revoke rights/credentials after dependency checks, blocking owners from clicking KEEP over lifecycle reality.

## 22. Privileged Access and Break-Glass: Independent Reviewers

Rights such as `tenant-admin`, `production-deployer`, `policy-editor`, `secret-reader`, and `payment-release` require reviewers possessing knowledge and authority matching **blast radius**. For PAM/PIM, review all of:

- **Eligible assignments:** Can the subject activate the privileged role?
- **Active/standing assignments:** When is the role live?
- **Sessions/credentials:** Are tokens, SSH sessions, or PAM sessions usable?
- **Direct grants:** Assigned outside IGA/IdP groups?
- **Role definitions:** Did permissions expand since the last review?
- **Break-glass accounts:** Owners, credential custodians, emergency purpose, test schedule, and post-use audits.

### Selecting Reviewers

For a production admin role, **managers** confirm on-call duty, **platform/role owners** confirm project scoping, and **Security/PAM owners** confirm JIT/SoD and duration. Multiple signatures may be mandatory per policy; **privilege holders never self-certify their own access**.

**Rarely used break-glass access is not automatically unnecessary.** It requires testing and review per emergency design; assigned reviewers must hold authority to safeguard recoverability without letting break-glass turn into daily-use admin.

## 23. Integrating IdP, SSO, LDAP/SCIM, RBAC/ABAC, and PAM

Reviewer assignment does not directly grant or revoke access; it is the **governance** layer deciding who certifies access. Underlying systems supply data and enforcement.

| Component | Role in Reviewer Assignment | What Must Not Be Inferred |
| --- | --- | --- |
| **IdP/SSO** | Reviewer login, principal proof, task visibility | Login implies authority to review any item |
| **LDAP/AD** | Group/manager/owner mappings when authoritative | `memberOf` equals approved business role |
| **SCIM** | Reads target Users/Groups and updates on remediation | SCIM defines a universal “assign reviewer” endpoint |
| **RBAC** | Grants portal review tasks by owner/scope role | Role `reviewer` grants cross-tenant review |
| **ABAC/PBAC** | Constrains reviewers by resource, risk, tenant, time, state | Coarse group suffices without object-level checks |
| **PAM/PIM** | Manages privileged roles/sessions and reviewer metadata | Eligible means active |
| **IGA workflow** | Campaigns, routing, delegation, decisions, audits | Reviewer decision equals final target state |
| **Target application** | Source of observed access and runtime outcomes | IdP group edits always kill direct grants |

### Review Portal Authorization

When a reviewer opens `/reviews/items/item-8041`, the backend must enforce `(actor, item, resource scope, tenant, assignmentState, delegation, action)`. Never trust a client-supplied `reviewerId`. This is **object-level authorization**: knowing a task ID must never leak another user’s HR/role info.

Tasks require **reviewer SSO login** via IdP while **review action authorization** executes at the app/PEP. If an assignment is revoked because the reviewer became a Leaver, stale SSO sessions must not succeed against APIs lacking live authority checks.

## 24. JSON Model for an Auditable Reviewer Assignment

This is an **illustrative application schema**, not a SCIM schema or mandatory IGA vendor format.

```json
{
  "assignmentId": "assign-8401",
  "campaignId": "access-review-2026q4",
  "reviewItemId": "item-8041",
  "beneficiaryIdentityId": "id-518",
  "targetSystem": "finance-saas",
  "targetAccountId": "sp-user-518",
  "entitlementId": "INVOICE_APPROVER",
  "resourceScope": {"legalEntity": "VN", "tenantId": "tenant-vn"},
  "riskTier": "HIGH",
  "snapshot": {
    "observedAt": "2026-11-23T01:00:00Z",
    "identitySourceVersion": 42,
    "roleCatalogVersion": "v6"
  },
  "routing": {
    "policyVersion": "review-routing-v8",
    "stage": "DATA_OWNER",
    "required": true,
    "allowDelegation": false
  },
  "reviewer": {
    "assignedIdentityId": "id-data-owner-44",
    "effectiveReviewerIdentityId": "id-data-owner-44",
    "assignedBy": "review-assignment-engine",
    "authoritySource": "data-catalog",
    "authorityScope": "tenant-vn"
  },
  "assignmentState": "ASSIGNED",
  "dueAt": "2026-11-30T10:00:00Z",
  "decision": null,
  "remediationState": "NOT_STARTED"
}
```

An assignment in `ASSIGNED` **does not keep the beneficiary’s access alive**. If revoked by Leaver while pending, re-evaluate the item; never use an old task to **re-grant access**.

### Preserving Provenance and Substitution History

When reviewers change, maintain an append-only/tamper-evident **assignment history** recording prior reviewer, new reviewer, reason, policy version, authority source, actor, timestamp, and prior decisions if any. Never overwrite `assignedIdentityId` and erase the original assignee.

## 25. End-to-End Flow: Creating, Assigning, and Completing Reviewer Tasks

A clear operational workflow enforces these gates:

1. **Prepare campaign:** Define apps, identity groups, entitlements, risk tiers, deadlines, and accountable owners.
2. **Capture observed snapshot:** Collect Users/Groups/roles/direct grants/privileged eligibility with timestamps and provenance.
3. **Compute desired state:** Compare against live HRIS/contracts, role policies, ABAC/SoD, and owners.
4. **Evaluate reviewer routing:** Pick manager/app/data/role/service owners per policy.
5. **Validate authority:** Check reviewer identity, JML status, tenant scope, and conflicts.
6. **Issue keyed assignments:** Create item/stage tasks with assignee, due date, policy/source versions; audit.
7. **Grant minimal visibility:** Reviewers view only data required for assigned items.
8. **Remind and escalate:** Run reminders, backups, valid substitutions, and high-risk SLAs.
9. **Record decision:** KEEP/REVOKE/MODIFY/ESCALATE/NEEDS_INFO with reason and evidence.
10. **Revalidate state:** Confirm reviewer authority and beneficiary status right before accepting decisions.
11. **Execute remediation:** Dispatch revoke/modify to IdP/SCIM/API/PAM/cloud per grant source.
12. **Readback and runtime check:** Verify target entitlements and address residual tokens/sessions where applicable.
13. **Audit and close:** Store decisions, approval chains, actions, observed states; never close `PARTIAL` remediation.
14. **Refine policies:** Fix owner catalogs, role definitions, routing rules, and source data on recurring gaps.

**Decision lifecycle and remediation lifecycle must remain separate.** A campaign with 100% reviewer decisions yet 10 active admin privileges waiting revocation **cannot claim “100% remediated.”**

## 26. Reviewer Decision Rules and Validity Over Time

Typical decisions mean:

| Decision | Meaning | Action |
| --- | --- | --- |
| **KEEP/CERTIFY** | Existing access stays needed and valid in scope | Record rationale, expiry, owner; never auto-create grants |
| **REVOKE** | Access lacks justification or is prohibited | Create revocation task and readback |
| **MODIFY** | Need exists, yet scope/role/duration is too broad | Update entitlement per policy and verify |
| **ESCALATE** | Risk/SoD or owner lacks authority to resolve | Route to appropriate reviewer/board |
| **NEEDS_INFO** | Missing description, grant source, or evidence | Request clarification; withhold conclusion |
| **EXCEPTION** | Approved exception with compensating controls and expiry | Track expiration and re-review |
| **NO_DECISION** | Overdue/unresponsive | Escalate; never auto-convert to KEEP |

**Verify reviewer authority at decision time**, not just at task assignment. In between, reviewers can leave, lose role ownership, lose delegations, or switch tenants.

### Reject Decisions from Stale Inbox Links

An email review link is not an eternal pass. Backends must fetch live `assignmentState`, verify the acting user, reviewer rights, task/item version, and JML state. Reassigned tasks must block stale KEEP submissions from the former reviewer.

### Review Decisions Never Override HR Sources

Clicking KEEP on a Leaver’s access **never constitutes rehiring**. HRIS/contracts govern lifecycle; reopening access requires an authoritative source and fresh onboarding flow.

## 27. Security and Privacy of Reviewer Assignment

Review portals expose **identities, privileged groups, org charts, and sensitive data rights**. Reviewers should view **only data necessary to decide**, never browsing all identities merely for belonging to a review group.

| Threat | Example | Control |
| --- | --- | --- |
| **BOLA/IDOR** | Changing `itemId` in URL to inspect another employee’s rights | Backend object-level authorization |
| **Cross-tenant leak** | Tenant A reviewer sees tenant B rights | Bind reviewer scope/tenant with trusted filtering |
| **Self-certification** | User KEEPs own admin role | Identity correlation and SoD enforcement |
| **Stale delegation** | Expired delegate still submits decisions | Live authority check at action time |
| **Shared reviewer account** | Unclear who approved | Individual SSO and audited actor identity |
| **Over-broad reviewer role** | Group reads whole HR campaign | Least privilege and data minimization |
| **Spoofed manager/owner** | Client-submitted owner attributes | Authoritative sources with versions/freshness |
| **Decision replay** | Replaying old decision post-Leaver | Versioning, lifecycle generation, idempotency |
| **Mass approve** | Rubber-stamping 1,000 items unread | Risk-based UX, reason codes, sampling, rate controls |
| **Log secret leakage** | Tokens/PII written into review audits | Redaction, retention, access controls |
| **Approval race** | Revoked item overwritten by stale KEEP | Conditional updates and current-state checks |
| **Queue failure** | Duplicate tasks or wrong recipients | Assignment ledger and consumer state checks |

**MFA/SSO authenticates the reviewer; it does not authorize what they can review.** Portals require API-level PEP enforcement, not merely hidden UI buttons or client-side checks.

### Data Minimization

Show role descriptions, resource scopes, owners, JML status, grant provenance, and valid usage cues; exclude national IDs, passwords, access tokens, private keys, full HR files, or unneeded financial data. Sanitize reviewer notes against XSS/log injection and enforce retention limits.

## 28. Concurrency, Idempotency, Delegation, and Reassignment

One review item may be touched concurrently by an old reviewer, a substitute, and escalation automation. Without concurrency controls, last-writer-wins can **erase earlier decisions or commit unauthorized approvals**.

### Conditional Update Pattern

```sql
-- Illustrative SQL, not a standard IGA query
UPDATE review_assignment
SET state = 'DECIDED',
    decision = :decision,
    decided_by = :authenticated_actor,
    version = version + 1,
    decided_at = :now
WHERE assignment_id = :assignment_id
  AND version = :expected_version
  AND state IN ('ASSIGNED', 'IN_PROGRESS')
  AND effective_reviewer_id = :authenticated_actor;
```

**SQL alone does not prove authority.** Before and within the transaction, the backend must verify tenant match, entitlement/scope review rights, active delegation, and live JML status—executing checks transactionally to avoid check-then-act races.

### Idempotency of Assignment/Reassignment

When queue retries replay assignment, key by `assignmentOperationId` or `(campaignId, reviewItemId, stage, assignmentPolicyVersion)`. Issue new tasks only upon **genuine assignment changes and version bumps**, avoiding triple emails/tasks from replayed events.

### Reviewer Changes Role After Deciding

Never rewrite audit logs to attribute a past decision to someone else. If the acting reviewer held **valid authority at decision time**, keep the record and check whether policy warrants re-review due to role/resource changes. If the reviewer **lacked authority at decision time**, mark the decision invalidated and re-run review with audit evidence rather than silently deleting it.

## 29. Auditing, Evidence, and Key KPIs

A trustworthy audit trail proves **who was assigned, why, when, who actually decided, and whether target access changed afterward**.

### Essential Evidence

- Campaign ID, snapshot time, scope, role/entitlement ID, resource/tenant, risk tier.
- Beneficiary identity ID, target account ID, JML source/version, effective time.
- Reviewer routing policy ID/version, source owner mappings, selection rationale.
- Original assignee, effective reviewer, delegate/backup, validity window/scope.
- Conflict/SoD checks, independent reviewer stages, quorums, multi-stage outcomes.
- Assignment history, reassignment reasons, reminders/escalations, deadlines, overdue actions.
- Reviewer decision, reason code, timestamp, relevant authn context.
- Revoke/modify operations, connector outcomes, target readbacks, runtime authorization results.
- Exception/control owners, expiries, compensating controls, remediation states, closure evidence.

**Never log passwords, ID/access tokens, private keys, session cookies, or full PII.** Protect audits from unauthorized alteration, restrict viewer roles, and enforce retention.

### Program Metrics

| Metric | Control Question |
| --- | --- |
| **Reviewer assignment coverage** | How many items hold valid reviewers without being BLOCKED? |
| **Assignment routing accuracy** | How many sampled items routed to the right owner/tenant/risk policy? |
| **Self-review conflict rate** | How many conflicts were blocked pre-decision? |
| **Ownerless entitlement backlog** | How many roles/accounts lack an authorized owner? |
| **Delegation validity** | Share of tasks acted on by unexpired, properly scoped delegates? |
| **Reassignment latency** | Time from owner/manager shift to valid task reassignment? |
| **Review decision completion** | Share of items with valid decisions? |
| **High-risk overdue items** | Duration sensitive rights wait past SLA? |
| **Reviewer workload skew** | Are high-risk items concentrated unfairly on one reviewer? |
| **Rubber-stamp signal** | Unusually rapid bulk approvals lacking reasons on sensitive items? |
| **Remediation verified rate** | Share of REVOKE/MODIFY items reconciled at targets? |
| **Leaver with active access** | Departed beneficiaries retaining active access? |
| **Direct grant visibility** | Out-of-IAM entitlements captured in review? |
| **Stale decision invalidation** | Stale decisions blocked from re-granting access? |

**High assignment coverage does not prove high review quality.** If reviewers lack authority or REVOKEs go unexecuted, risk persists even at 100% assignment.

## 30. Reviewer Assignment Test Matrix

Use **synthetic identities/tenants/entitlements in sandboxes**. Never simulate Leavers or revoke admin roles on live production users.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| RA-01 | ACTIVE employee, valid manager, standard right | Assigned to right manager per policy |
| RA-02 | Sensitive data access with data owner | Right owner and mandatory stage assigned |
| RA-03 | Cloud admin role | Independent reviewer and PAM/Security stage enforced |
| RA-04 | Beneficiary and candidate share identity via two accounts | Self-review blocked |
| RA-05 | Reviewer is a Leaver | Blocked from assignment/decision |
| RA-06 | Reviewer transfers teams, loses authority | Reassigned with history preserved |
| RA-07 | Manager missing in HRIS | Routed to authorized triage/fallback; no auto-approve |
| RA-08 | App owner in wrong tenant | Blocked from out-of-scope review |
| RA-09 | Role owner retired | Escalated for owner resolution |
| RA-10 | Guest has sponsor B, home IdP A | B governs B’s entitlements |
| RA-11 | Service account lacking HR manager | Assigned to service owner without erroring/skipping |
| RA-12 | Service owner Leaver | Backup owner/review assigned; no blind workload deletion |
| RA-13 | Valid, scoped delegation | Delegate decides; both original and effective reviewer logged |
| RA-14 | Expired delegation | Decision denied and reassigned |
| RA-15 | Circular delegation or self-review | Denied and escalated |
| RA-16 | Two-stage required quorum | Cannot complete missing a stage |
| RA-17 | Manager KEEPs, data owner MODIFIEs | Final decision is not full-scope KEEP |
| RA-18 | Reviewer opens cross-tenant item by ID | Info hidden / decision denied |
| RA-19 | Reviewer clicks KEEP via old email post-reassignment | Stale action rejected |
| RA-20 | Mid-campaign Mover | Beneficiary, roles, and reviewers re-evaluated |
| RA-21 | Beneficiary Leaver prior to decision | JML revoke prioritized; no access resurrection |
| RA-22 | Rehire in new lifecycle generation | Prior reviews blocked from reopening entitlements |
| RA-23 | Assignment queue event delivered twice | Idempotent; no duplicate tasks |
| RA-24 | Two reviewers update one item concurrently | CAS/version prevents lost updates |
| RA-25 | Role owner changes while reviewer reads screen | Authority checked at decision commit |
| RA-26 | Reviewer clicks REVOKE, connector errors | Assignment DECIDED while remediation remains PARTIAL |
| RA-27 | Ownerless direct grant | Escalated for owner resolution; not dropped from review |
| RA-28 | Reviewer bulk-KEEPs admin rights | Quality/risk controls and audits triggered |
| RA-29 | Reviewer silent past deadline | Reminders, escalation; never default KEEP |
| RA-30 | Resource authorization post-SCIM revoke | Readback/runtime deny verified independently |

**Run three separate layers:** (1) **routing/authority tests**, (2) **review decision tests**, (3) **end-to-end JML remediation**. An item assigned to the right reviewer may PASS layer 1 while FAILING layer 3 if entitlements remain active. Report `PASS`, `FAIL`, `SKIPPED_UNSUPPORTED`, or `BLOCKED_ENVIRONMENT` honestly—never count skips as passes.

## 31. End-to-End Scenario: Mover, Financial Rights, and Mid-Cycle Reviewer Change

An enterprise operates HRIS, IGA, IdP/SSO, CRM, Finance SaaS, and PAM. Employee **Lan** (`identityId=id-518`) moved from Sales to Finance; CRM retains direct grant `customer-export`, and Finance holds newly assigned `invoice-review`.

### Phase A — Campaign Initialization

IGA snapshots and creates two items:

```text
Item R-01: id-518 -> CRM -> customer-export (DIRECT_GRANT)
Item R-02: id-518 -> Finance -> invoice-review (ROLE_ASSIGNMENT)

Reviewer candidates:
  R-01: Sales manager / CRM application owner
  R-02: Finance manager / Finance data owner
```

Policy flags `customer-export` as sensitive. R-01 requires CRM owner confirmation plus manager business need; R-02 requires Finance owner scope confirmation. The engine refuses to assign one blanket reviewer just because both items belong to one employee.

### Phase B — Mover Alters Decision Authority

HRIS emits Mover `sourceVersion=42`, shifting Lan to Finance and a new manager. The Sales manager’s task from the old snapshot becomes suspect: CRM access is likely obsolete and the old manager lost ongoing authority. The engine checks effective time and **reassigns or escalates** R-01 per policy, while IAM concurrently plans CRM revocation via desired state without waiting for campaign close.

### Phase C — Conflicting Evaluations

The Finance manager KEEPs `invoice-review` because Lan handles invoices. Yet the Finance data owner uncovers an out-of-catalog direct grant `payment-release`. SoD prohibits one person from both creating and releasing payments. The system generates a control review item, blocking the manager from unilaterally KEEPing that sensitive privilege solely based on job title.

### Phase D — Partial Connector Execution

The CRM app owner clicks REVOKE on `customer-export`. IGA calls the API and times out; SCIM Group removal succeeded while the direct grant remained. The reviewer assignment marks `DECIDED`, while **remediation remains `PARTIAL`**. Reconciliation reads CRM again and escalates to the application owner. Only when the API actually denies unjustified export does remediation verify.

### Phase E — Leaver and Reviewer Authority

Lan later resigns. HRIS emits Leaver; IdP/SCIM/PAM handle accounts, roles, sessions, and credentials. Any tasks where Lan served as reviewer for others are reassigned. Stale KEEP decisions arriving post-Leaver are rejected. If Lan is rehired later, Finance access and reviewer authority are reassessed under **live generation and policies**.

**Lesson:** Reviewer assignment adapts to shifting authority and identity lifecycles; decision validity binds to **exact review items, timestamps, policies, and valid reviewers**; and revocation must be proven inside target apps.

## 32. Common Mistakes in Reviewer Assignment

**Mistake 1 — “Managers are always the right reviewers.”** Managers know job duties yet often lack visibility into technical entitlements and sensitive data.

**Mistake 2 — “Anyone in `reviewer-admin` can certify.”** Check resource, tenant, role, risk, and live JML state.

**Mistake 3 — “Let beneficiaries self-review for speed.”** Creates conflicts of interest, especially on high privileges and sensitive data.

**Mistake 4 — “Snapshot assignment keeps authority valid all month.”** Managers/owners Mover or Leaver; validate authority at decision time.

**Mistake 5 — “Route ownerless items to IAM helpdesk.”** Helpdesk lacks authority to approve financial or production admin access.

**Mistake 6 — “Cancel old tasks and overwrite with new reviewer.”** Preserve reassignment history, policy/versions, and decision provenance.

**Mistake 7 — “Delegation is just forwarding an email.”** Record scope, expiry, authority, SoD, and actual actor.

**Mistake 8 — “Two-reviewer quorum means any two people.”** If the data owner is mandatory, two managers cannot substitute.

**Mistake 9 — “Last click wins.”** Conflict resolution must follow risk policy, particularly on REVOKE/SoD.

**Mistake 10 — “Reviewer KEEP authorizes granting access.”** Certification attests to existing rights, never replacing access requests.

**Mistake 11 — “Wait for campaign close to handle Leavers.”** Leaver deprovisioning runs on authoritative events within SLA.

**Mistake 12 — “Assign service accounts to original creator.”** Workloads need live owners, service registries, and independent review for high privilege.

**Mistake 13 — “SCIM group removal removes all access.”** Direct grants, nested groups, PAM, and tokens can persist.

**Mistake 14 — “100% reviewer coverage equals campaign compliance.”** Measure assignment quality, decision quality, and verified remediation.

**Mistake 15 — “SSO login authorizes reviewing everything.”** Authentication never replaces object-level authorization.

**Mistake 16 — “Overdue silence equals KEEP.”** Escalate by risk, owner, and policy.

## 33. Reviewer Assignment Design Checklist in Access Review

1. **Scope:** Does each review item carry clear identity, account, entitlement, resource scope, target, and snapshot?
2. **Sources:** Are managers/sponsors and role/app/data/service owners read from versioned, timestamped authoritative sources?
3. **Policy routing:** Is there a routing matrix by entitlement type, risk tier, tenant, data classification, and subject type?
4. **Eligibility:** Are reviewers verified ACTIVE with resource/scope authority, knowledge, and capacity?
5. **SoD:** Are self-review, circular delegation, privilege conflicts, and multi-account single-person aliasing blocked?
6. **Item granularity:** Do we prevent routing entire campaigns containing out-of-authority entitlements to one reviewer?
7. **Multi-reviewer:** Are single/sequential/parallel, all-required/quorum, conflict resolution, and mandatory stages defined?
8. **Delegation:** Are original reviewer, effective reviewer, expiry, scope, approver, and audit history tracked?
9. **Ownerless:** Do triages/backups/boards hold genuine authority rather than auto-approving or defaulting to helpdesk?
10. **Escalation:** Are deadlines, reminders, escalations, risk-based SLAs, and safe no-response rules configured?
11. **Manager changes:** Do beneficiary or reviewer Movers trigger assignment re-evaluation?
12. **Leavers:** Are beneficiary Leavers revoked independently, and reviewer Leavers reassigned and blocked from stale sessions?
13. **Rehires:** Do lifecycle generations and live policies block stale decisions from resurrecting rights?
14. **Guests:** Are internal sponsors/contract owners paired with host resource owners?
15. **Workloads:** Do machine identities use service owners, backup owners, environments/trusts, and dedicated reviews?
16. **Privileged:** Do admin roles, PAM eligibility/activations, and break-glass have independent, properly scoped reviewers?
17. **Portal security:** Does backend enforce object-level authorization, tenant isolation, CSRF/replay protection, and privacy?
18. **Concurrency:** Do assignments/decisions enforce versioning, idempotency, and reassignment audits against lost updates?
19. **Stale data:** Are authority, entitlements, and live JML checked before committing decisions?
20. **Decisions:** Do KEEP/REVOKE/MODIFY/ESCALATE capture reasons, owners, and evidence?
21. **Provisioning:** Are REVOKE/MODIFY tasks routed to exact IdP/LDAP/SCIM/API/PAM grant sources?
22. **Runtime:** Are effective entitlements read back and sessions/tokens addressed when access is revoked?
23. **Audit:** Can we prove why each reviewer was chosen, who decided, substitutions, and downstream outcomes?
24. **Metrics:** Are assignment coverage, self-review conflicts, ownerless backlogs, overdue items, and verified remediation tracked?
25. **Testing:** Do test suites cover mid-campaign manager/owner Mover/Leaver, expired delegations, multi-stage flows, tenant bypass, and partial connectors?

**Reviewer assignment is not just picking a name from a list—it is governing decision authority inside Access Review.** When engines route every entitlement to scoped reviewers, enforce independence and SoD, support controlled delegation/escalation, adapt to Joiner–Mover–Leaver shifts, and preserve evidence, review decisions gain integrity. Integrated with **IdP/SSO, SCIM, RBAC/ABAC, PAM, service accounts, and reconciliation**, organizations move from “review emails sent” to **“access evaluated by the right owners, enforced, and verified at live resources.”**
