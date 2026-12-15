# Reclaiming Licenses in Account Deprovisioning

## 1. What is License Reclamation and Why Does It Matter?

In **Identity and Access Management (IAM)**, **license reclamation** (*license reclamation/revocation*) is the removal or termination of a product usage right, service plan, paid feature, or licensing seat assigned to an identity, account, or workload, based on lifecycle decisions and governance policies. The goal is to **bring licensing status back into line with actual need**, avoiding wasted license seats when there is no longer a reason for use, while neither losing business data nor creating unauthorized access risks.

For example: a departing employee previously used a collaboration suite, an analytics tool, and project management software. After blocking access rights, the organization must determine which licenses are assigned to the account, whether data needs handover, which source granted the license, and which operation will actually free the usage seat. Merely disabling login at the Identity Provider (IdP) **does not guarantee** all licenses have been reclaimed; conversely, removing a license **does not guarantee** all access methods have been blocked.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, license reclamation belongs to the **Account deprovisioning** phase and ties closely to **Joiner–Mover–Leaver (JML)**. This process takes events from HRIS, contractor systems, or service management; coordinates with **IdP, SSO, SCIM, RBAC/ABAC, IGA**, service account governance, auditing, and reconciliation to reduce both **residual access** and **license waste**.

After this lesson, readers will be able to distinguish licenses from accounts and access rights, design a safe reclamation order, handle group-assigned or direct licenses, preserve necessary data, verify seats are actually freed, and manage exceptions within the JML workflow.

## 2. Distinguishing Account, Access Rights, License, and Cost

Four concepts often travel together but should not be conflated:

| Concept | Example | Who Usually Manages It? | What to Confirm After Leaver |
| --- | --- | --- | --- |
| **Identity** | `identityId=id-518` of an employee | IAM / identity registry | Accurate lifecycle state and departure event |
| **Account** | User `u-783` in a SaaS | Target app, IdP, or provisioning connector | Account disabled/locked per policy |
| **Entitlement** | Group `report-editors`, permission `project-admin` | IGA, application owner, API/SCIM | No remaining unauthorized access permissions |
| **License** | Seat for plan `COLLAB_STANDARD`, add-on `ANALYTICS_PRO` | SaaS admin, license manager, or IAM/IGA | License assignment removed when eligible and target state confirmed |
| **Subscription/billing** | Annual contract purchasing 500 seats | Procurement, Finance, SaaS vendor | Seat can be reused or contract adjusted per commercial terms |

**Reclaiming a license does not equal a refund.** A seat removed from a user can be returned to the pool for reassignment to someone else, while contract billing stays unchanged until renewal or plan adjustment. For traffic- or usage-based licenses, cost may be billed under different mechanisms; never assume "removing one user = saving a fixed dollar amount."

### Different License States

For a single SaaS product, there may exist:

- **Purchased/committed license:** contractual capacity and terms.
- **Assigned license:** seat currently attached to an account/user.
- **Effective license:** features actually usable per product policy.
- **Reusable license:** seat freed and eligible for reallocation.
- **Billable license:** actual billing criteria per contract, potentially independent of when IAM removes access.

In data design, do not rely solely on a `hasLicense` flag. Know the **SKU or plan, assignment source, target account, effective timestamp, and observed state**. One account may hold multiple base and add-on licenses, or receive the same capability through multiple groups.

## 3. Licensing Models to Recognize

| Model | Illustrative Example | Reclamation Considerations |
| --- | --- | --- |
| **Named-user / assigned seat** | One SaaS seat assigned to one user | Remove actual assignment, verify seat returns to pool; account may still exist |
| **Group-based license** | Members of `design-users` receive `DESIGN_PRO` | Remove group relationship or change group policy; check other assignment sources |
| **Add-on or tier** | User holds basic plan and advanced analytics plan | May only need to revoke add-on upon role change; check dependencies between plans |
| **Concurrent / floating** | Limits only the number of running sessions | Check active sessions/checkouts and release mechanism on license server; removing account may not suffice |
| **Device-based** | License bound to device | Must return/remove from device or update inventory, not just user account |
| **Consumption / metered** | Billed per request, resource, or usage | Revoke tokens/service call permissions and monitor usage/billing; there may not always be a seat to return |
| **Service / workload-based** | License for bots, agents, integration accounts, or background resources | Verify owner, function, technical dependencies, contract, and replacement plan |

These types can be combined within the same product. For multi-component SaaS, **user licenses**, **tenant access**, **per-workspace permissions**, **admin rights**, and **billing quotas** may be managed in separate places.

## 4. Which JML Events Trigger License Reclamation?

License reclamation does not happen only when a user resigns. Within **Joiner–Mover–Leaver**, every type of change can alter the desired license set.

| Phase | Example Event | License Action |
| --- | --- | --- |
| **Joiner** | New employee receives account and toolset per position | Assign only policy/owner-approved licenses; set expiration if temporary need |
| **Mover** | Employee moves from Design to Accounting | Remove no-longer-needed design license, add accounting plan if valid, manage handover window |
| **Leaver** | Employee resigns or contractor contract ends | Block access by priority; inventory, hand over, and remove license per data/retention policy |
| **Rehire** | Former employee returns | Verify identity and new employment period; re-assign licenses based on current need, do not auto-restore all old plans |
| **Access review** | Owner confirms user is not using an add-on | Verify need, notify, and remove license if no basis to retain |
| **Service retirement** | Integration bot or workload is retired | Revoke permissions, credentials, and corresponding licenses after checking dependencies |

**Trigger sources must be trustworthy:** HRIS confirms employee status; vendor/contract management confirms contractor end date; sponsors and application owners confirm project duration; service registry confirms workload shutdown. A "no login for 90 days" signal can justify **proposing a review**, but is not necessarily sufficient to automatically revoke licenses of accounts with business obligations or special data retention needs.

## 5. Orchestration Architecture for License Reclamation

```mermaid
flowchart TD
    A["HRIS / Contract registry / Service registry"] -->|Authoritative JML event| B["Identity registry + IAM"]
    B --> C["IGA / Access policy / License policy"]
    D["Application owner / Data owner / Compliance"] -->|Approve exceptions, preserve data| C
    C --> E["Compute desired accounts, permissions, and licenses"]
    E --> F["Orchestrator: plan by dependency order"]
    F --> G["IdP / SSO / PAM: block access, sessions, credentials"]
    F --> H["SaaS/SCIM/API: accounts, groups, licenses"]
    F --> I["Data handover and retention process"]
    G --> J["Reconcile observed state"]
    H --> J
    I --> J
    J --> K{"Completion criteria met?"}
    K -->|Yes| L["Close request + audit + update inventory"]
    K -->|No| M["Partial / retry / escalation / temporary controls"]
```

In practice, the branches of the diagram **do not necessarily run in parallel**. Some applications allow exporting or transferring data only while the license remains assigned; others allow keeping an unlicensed account as an archive. The workflow must represent **dependencies and deadlines** for each target system. The diagram does not prescribe removing licenses before or after disabling accounts for every product.

### Three State Layers to Track

1. **Desired license state:** which licenses the organization has decided are permitted to exist after the event.
2. **Provisioning/execution state:** whether the license removal request has been created, approved, sent, retried, or failed.
3. **Observed license state:** which assignments the application or license inventory currently shows as actually existing and which seats are reusable.

When these three layers differ, never record `COMPLETED` merely because an API returned success. Clearly distinguish `APPROVED`, `SENT`, `APPLIED`, `VERIFIED`, and `PARTIAL`.

## 6. Safe License Reclamation Process

A complete workflow should be structured into stages with clear conditions.

### Step 1 — Confirm Event and Identity

Verify the authenticated source, `sourceSubjectId`, `identityId`, subject type, and effective timestamp. For Leaver, know whether this is a formal resignation, contract end, emergency suspension, or role change. Never search accounts solely by email, because emails can change or be reused.

The event must have a correlation ID and version to guard against duplicate or late-arriving processing. Never allow an old joiner/mover event to restore permissions or licenses already revoked by a newer leaver.

### Step 2 — Identify Assigned Licenses and Assignment Sources

Aggregate data from IAM/IGA, SaaS admin APIs, IdP groups, SCIM, license inventories, workspaces, and local administrative exceptions. Capture **direct assignments**, **group assignments**, **add-ons**, and licenses lacking automated APIs.

For example, a user is assigned `ANALYTICS_PRO` via the `finance-users` group and simultaneously assigned directly by an admin. Simply removing the user from the group may not revoke the license. If full reclamation is the goal, check all valid grant sources and handle per policy.

### Step 3 — Prioritize Security and Data Dependencies

For a Leaver, typically **timely blocking of invalidated login/access rights** must happen without waiting for license accounting. However, **removing a license too early** in some products can restrict data export, mailbox/document handover, or content preservation. Understand product mechanisms, retention periods, and data preservation requirements before removing licenses.

Separate at least two tasks:

- **Revoking access capability:** disable account or authentication mechanism, revoke permissions/sessions/tokens per system capability; prioritize security and Leaver effective time.
- **Reclaiming license seat:** after verifying data retention conditions, content ownership, and business needs, remove assignment via approved API or procedure.

If delaying the second step is necessary, create an **exception with an owner, reason, expiration deadline, and blocked access rights**. Never use data retention needs as an excuse to keep unauthorized login rights active.

### Step 4 — Transfer, Retain, or Process Data per Policy

Before reclaiming a license with data impact, identify content requiring handover: documents, mailboxes, dashboards, workflows, calendars, reports, automations, or transaction records. Data managers identify recipients and deadlines. Transfers must comply with authorization, personal data protection, legal holds, or retention rules where applicable.

**Do not delete accounts by default to free licenses.** Applications may support unlicensed/inactive states, transferring data to another owner, or lawful export. Nor should you assume removing a license preserves data permanently: specific impacts must be verified against each product's contract and features.

### Step 5 — Execute License Removal

Identify the exact target account and SKU. If the license was granted via group, change membership or license policy at the authoritative source; if granted directly, remove the direct assignment. Some systems may have multiple grant sources, dependent add-ons, or base-plan locks: ensure you do not mistakenly remove another still-approved license.

Use official APIs, least-privilege connectors, or verified manual procedures. Log `requestId`, `identityId`, `targetAccountId`, `licenseSku`, `assignmentSource`, status, and result code; **never log tokens or secrets**.

### Step 6 — Readback and Reconciliation

After the operation, check actual status in the application. If license removal takes effect asynchronously, wait and recheck per the connector's schedule/agreement; do not claim a seat is freed when the API has only accepted the request. Reconcile both residual access rights and data requiring handover.

### Step 7 — Close Request, Update Inventory, and Audit

Mark complete when defined conditions are met: account blocked per policy, target license no longer assigned, data handled validly, no uncontrolled connector errors, and evidence stored. License inventory is updated after confirmation; reallocating the seat to someone else must rely on verified state.

## 7. Deprovisioning Order Decision Table

No single fixed order fits every SaaS. This table helps select a plan based on risk and dependencies.

| Condition | Priority Decision | What Not to Do |
| --- | --- | --- |
| User leaves immediately | Block login paths and privileges per policy; flag license request for processing | Wait for license removal before blocking access |
| App has data to transfer and loses features when unlicensed | Block Leaver access; transfer data using authorized account/role before removal | Remove license unchecked, disrupting data or workflows |
| License assigned via automated group | Update membership/policy at assignment source; read back at provider | Remove only directly at provider and let group re-assign it |
| Access via multiple groups or grant paths | List and process every approved grant source | Conclude complete just because one group was left |
| Mover only loses advanced features | Remove unneeded add-on, keep valid base license | Disable entire account when employee still needs the app |
| Guest contract expires | Block access per deadline; assess data and remove license/guest | Extend access because seat was prepaid |
| Machine-to-machine integration still active | Evaluate owner, technical details, and contract before removing license | Revoke and break production integration by mistaking machine account for departing employee |
| Target system failing | Set partial status, apply temporary controls, and escalate | Report license revoked without evidence |

### Handover Period Scenarios

An employee transferring roles may still need legacy software during a handover window. If approved, assign a **usage deadline** and schedule automated revocation or a verified task. At expiration, the system must execute even if the manager forgets to close the ticket; extension exceptions require new approval.

## 8. Group-Based vs. Direct License Assignment

Two common assignment mechanisms cause many discrepancies in deprovisioning.

**Group-based licensing:** members of group `project-designers` receive `DESIGN_PRO`. When an employee leaves the project, the correct flow updates membership or attributes driving group assignment. If only the direct assignment in SaaS is removed while the user remains in the license-granting group, sync may **re-assign it** after one cycle.

**Direct assignment:** an application admin assigns `DESIGN_PRO` directly to the user. Leaving the group does not affect this assignment. A user may receive rights from both sources, so the system must resolve **overlaps** according to provider capabilities.

| Grant Source | How to Detect | Appropriate Removal Method |
| --- | --- | --- |
| IdP group | Group-to-SKU mapping or license policy | Remove from group / change membership rule and verify sync |
| In-SaaS group/role | Application license policy or membership | Update in SaaS via API or console |
| Direct assignment | Assignment record in SaaS admin / license portal | Remove assignment for approved account and SKU |
| Workspace access | Workspace membership determines plan or seat | Remove/change role membership per workspace policy |
| Special workflow | Time-bound exception from IGA/ticket | Terminate exception and handle related grant source |
| Unknown grant source | Inventory reports seat but IAM has no record | Reconcile, find owner and controlling source; do not remove blindly |

**A single system should be authoritative for each provisioning relationship.** If IAM and SaaS admins both modify assignments arbitrarily without syncing decisions, "drift" will recur every cycle.

## 9. SCIM, IdP, SSO, and Licenses: Heterogeneous Relationships

**SCIM** is a common REST protocol for identity resource management, with operations for User/Group and attributes such as `active`. SCIM **does not universally define a mandatory standard operation "reclaim license SKU X" across all products**. Many SaaS tools have dedicated license APIs, or licenses are inferred from groups/roles; some connectors embed internal rules.

Illustrative example of a SCIM PATCH request disabling a user:

```http
PATCH /scim/v2/Users/sp-user-518 HTTP/1.1
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "replace", "path": "active", "value": false}
  ]
}
```

This request changes account status **if the provider supports and interprets it per convention**, but does not automatically prove the license seat has been freed or all sessions/tokens invalidated. Read product documentation and check assignments separately.

**IdP and SSO:** disabling an account in the IdP can prevent new logins via SSO, yet the SaaS application may still retain the account, license, sessions, or API tokens. With OIDC/SAML federation, the relying organization must also handle guests and local permissions per the trust agreement.

**RBAC/ABAC:** role and attribute policies can determine which licenses are needed per title/project, but serve only as the **source generating desired state**. An assigned license does not mean that person is still permitted to access resources; runtime authorization at the application still needs enforcement.

**PAM:** administrative rights may be granted temporarily and need revocation earlier than the license cycle. Never let a paid seat become justification for maintaining production admin roles after a mover/leaver event.

## 10. Data Design for License Reclamation Requests

A deprovisioning request must identify **exact subject, exact licensing entitlement, exact grant source, and deadline**. Below is an **illustrative business schema**, not a universal vendor API template:

```json
{
  "requestId": "lic-reclaim-8041",
  "sourceEventId": "hr-leaver-552",
  "identityId": "id-518",
  "sourceEventVersion": 42,
  "reason": "EMPLOYEE_LEAVER",
  "effectiveAt": "2026-12-01T00:00:00+07:00",
  "targetSystem": "collaboration-saas",
  "targetAccountId": "sp-user-518",
  "licenseSku": "COLLAB_STANDARD",
  "assignmentSources": [
    {"type": "GROUP", "id": "all-employees"},
    {"type": "DIRECT", "id": "assignment-9882"}
  ],
  "dataDisposition": {
    "status": "PENDING_TRANSFER",
    "ownerId": "id-176",
    "reviewBy": "2026-12-03T17:00:00+07:00"
  },
  "accessRevocation": "BLOCKED",
  "licenseReclamation": "WAITING_FOR_DATA_TRANSFER",
  "policyVersion": "deprov-policy-v6"
}
```

The example above separates **access revocation status** from **license reclamation status**. If the application must keep a license for data handover operations, `accessRevocation=BLOCKED` must still be enforced per Leaver policy; the request must not be marked fully complete while `licenseReclamation` is waiting.

| Data Field | Why It Is Needed |
| --- | --- |
| `identityId`, `targetAccountId` | Links canonical identity to target account, avoiding removing the wrong person |
| `sourceEventId` and version | Explains decision, guards against retries or out-of-order events |
| `licenseSku`, `assignmentSources` | Identifies which plan and via which grant paths to revoke |
| `effectiveAt` | Distinguishes early request creation from effective time |
| `dataDisposition` | Tracks handover, retention, or legal hold per authoritative decision |
| `accessRevocation` | Controls access paths during license processing |
| `licenseReclamation` | Reflects assignment removal progress and seat confirmation |
| `policyVersion`, actor/approval refs | Proves rules and accountable parties at decision time |

**Never use email address as the sole license-removal key.** If an email changes or is reused, API calls by email can revoke the wrong person's license. Use verified account ID mappings and resolve ambiguity before execution.

## 11. Fault-Tolerant License Reclamation and Idempotency

Processes typically span multiple systems: HRIS emits events, IAM decides, connectors call APIs, SaaS updates asynchronously, and inventory reads back. Design must therefore account for **retries, timeouts, race conditions, and late-arriving events**.

### Idempotency

A `revoke license` request may be resent because an API response was lost. Store requests by `requestId` and observed state, checking **whether the license is still currently assigned** before retrying. Removing an assignment that is already gone can indicate the target state was reached, not an error requiring account recreation.

**However, per-request idempotency is not enough.** If a valid new grant is approved after mover/rejoiner, a late-arriving old revoke request must not remove a license just issued for a new relationship. Reconcile `identityId`, `sourceVersion`, current decision, effective time, and lifecycle **generation/epoch** where appropriate.

### Handling Concurrent Changes

For example, at 10:00 the system revokes an old license per Mover; at 10:01 the user is granted a new license for another role. Two tasks may modify the assignment concurrently. The orchestrator should serialize or apply concurrency control per **(targetAccountId, licenseSku)**, re-comparing the latest desired state before each critical step and reading back the outcome.

### Reclamation Flow Pseudocode

```text
reclaimLicense(event, identityId, target, sku):
    require trustedSourceAndAuthorizedEvent(event)
    require stableIdentityAndTargetAccountMapping(identityId, target)

    if event.isStaleComparedToCurrentLifecycle():
        return IGNORED_STALE_EVENT

    desired = recomputeDesiredLicenses(identityId, target, currentPolicy)
    if sku in desired:
        return NO_ACTION_STILL_AUTHORIZED

    ensureRequiredAccessRevocationControls(identityId, target)

    disposition = checkDataRetentionAndTransfer(identityId, target, sku)
    if disposition.requiresLicenseTemporarily:
        registerTimeBoundException(disposition.owner, disposition.deadline)
        return WAITING_FOR_DATA_DISPOSITION

    lockAssignment(target.accountId, sku)

    sources = discoverAllActiveAssignmentSources(target.accountId, sku)
    for source in sources:
        removeAssignmentAtAuthoritativeSource(source, target.accountId, sku)
        recordAttemptAndCorrelationId(source, event)

    observed = queryLicenseAndAssignmentState(target.accountId, sku)
    if observed.hasNoEffectiveAssignment(sku):
        markVerifiedAndUpdateInventory(event, target, sku)
        return VERIFIED

    createRetryOrEscalationWithOwnerAndDeadline(event, target, sku)
    return PARTIAL
```

The code above is **pseudocode**, not handling every vendor feature. Exceptions may stem from data retention requirements, reassigned groups, dependent plans, or asynchronous app permissions. Real implementations need transaction/outbox design, retry limits, rate limits, connector credential protection, and approver controls. On failure, preserve state for recovery **without duplicating or overwriting newer decisions**.

### Status Codes That Should Be Separated

| Status | Meaning |
| --- | --- |
| `REQUESTED` | Revocation request event received |
| `VALIDATED` | Identity, source, scope, and decision authority verified |
| `WAITING_FOR_DATA_DISPOSITION` | Account access controlled; handover/retention work remains |
| `APPROVED` | License removal conditions approved |
| `SENT` | Authoritative grant source or SaaS asked to remove assignment |
| `APPLIED` | API/connector reported processed, inventory may not reflect yet |
| `VERIFIED` | Observed state confirms no assignment remains within request scope |
| `PARTIAL` | One or more grant paths/targets still differ from desired state |
| `FAILED` | Cannot proceed, requires intervention by an accountable person |

Statuses should be tracked **per license/target**, as well as aggregated per JML request. If an employee has four licenses and one has not yet been freed, deprovisioning for the license portion is **partial**, even if the other three plans are complete.

## 12. License Reconciliation: Confirming Actual Reclamation

A successful workflow must distinguish three checks:

1. **Assignment:** is the target license still assigned to any account? Is another source automatically reassigning it?
2. **Access:** does the account still have sessions, tokens, direct permissions, or unauthorized access paths?
3. **Capacity/billing:** has the seat returned to the reusable pool? Has cost/contract status actually changed?

| Desired State | Actual Observation | Interpretation / Handling |
| --- | --- | --- |
| No SKU `DESIGN_PRO` | Assignment gone; pool increased by one seat per vendor data | License reclaimed; check related access rights separately |
| No SKU `DESIGN_PRO` | Direct assignment deleted but still assigned via group | Incomplete; handle group and reconcile again |
| Account disabled | SaaS still reports license active | Access may be blocked, yet license has not been reclaimed |
| Account has no license | SaaS still allows access via another session/token | Residual access risk; handle in security workflow |
| License removed | Billing report has not decreased | May be due to contract/billing model; reconcile with procurement, do not alter figures arbitrarily |
| License held temporarily due to legal hold or handover | Account blocked, exception within deadline and has owner | Valid temporary state, must review before deadline |
| License quota still full | Vendor not yet synced or other licenses occupy seats | Check status and seat-counting rules, do not assume API error |

### Periodic Reconciliation

Even with automated workflows, periodically reconcile **active personnel/partners/units**, **target accounts**, **license assignments**, **source groups**, and **active exceptions**. Useful reports include licenses assigned to Leavers, expired guest licenses, add-ons without matching roles, ownerless seats, and licenses removed in IAM that still exist in SaaS.

For legacy applications lacking status-read APIs, establish a report-export procedure or evidence-backed confirmation by an authorized person. **Ticket status "Closed" alone does not prove a license was actually reclaimed.**

## 13. Data, Retention, Legal Hold, and Functional Dependencies

This is easily missed when optimizing licenses. Some applications tie data management capabilities to licenses or account status. Upon reclamation, identify:

- **Documents and content:** who is the new owner of files, dashboards, workspaces, notebooks, calendars, or reports?
- **Workflows/automation:** which tasks run under the departing person's account and will stop if the license is removed?
- **Mail and communication:** do relevant mailboxes, appointments, or archives have handover or retention policies?
- **Retention and eDiscovery:** are archival policies, investigations, legal holds, or legal obligations active?
- **Personal data:** do copy retention periods, viewer permissions, and timely deletion need adjustment per policy?

There is no universal answer like "must keep licenses for 30/60/90 days": durations depend on contracts, products, data policies, and legal rules. Workflows must reference active policy and authorized owner decisions, **never inferring a hardcoded duration**.

### Exception: Keeping License While Blocking Access

An application may require keeping a license to transfer data, even though the user has resigned. In that case:

1. Block the departing person's access per security policy.
2. Assign an accountable person and clear purpose for retaining the license.
3. Allow only authorized administrators/recipients to process necessary data.
4. Set a firm deadline, alerts, and an approved extension mechanism.
5. Verify transfer/retention completion, then remove the license and reconcile.

Do not share the departing person's password to access data. Use provider-permitted transfer capabilities or administrative rights and audit all actions.

## 14. Service Accounts, Bots, and External Identities

### Workload / Service Accounts

Not every license belongs to an individual. Some products bill for bots, agents, integration accounts, tenants, or workloads. A service account may hold a license essential to production processes; deleting the seat when the **original creator resigns** can break services.

Verify:

- Does the workload/service continue operating?
- Who is the current **service owner**, is there a successor, and are contract/costs still approved?
- Is the license bound to an account, tenant, device, or processing capacity?
- If the workload stops, which credentials, secrets, API keys, and integration permissions must be revoked alongside the license?
- If only the owner changes, does the assignment need changing or only accountability/cost records?

A **human owner's leaver** event first triggers transferring accountability of the service account; a **workload leaver** is the basis for considering deprovisioning the service identity when no longer needed.

### External Identities, Contractors, and Guests

For B2B contractors, the authoritative source may be a contract, sponsor, or partner management system. When a contract expires, the host organization should not wait for the external IdP to delete the user before revoking access and licenses in its own tenant.

For example, a guest from `partnerId=vendor-b` holds an analytics license. If the guest can still log into the partner's IdP after the contract with the host organization ends, the host organization must still **block local rights**, handle data, and reclaim the license on time; those are two independent responsibilities.

## 15. Security, Auditing, and Quality Metrics

### What Should the Audit Trail Store?

A license reclamation decision must be traceable from input event to final state:

- Trusted JML event source, received time, effective time, and version.
- `identityId`, provider account ID, application ID, SKU, and assignment source.
- Policy/version, reason, approver, data owner, temporary hold or transfer decision.
- Operations per grant source, request/correlation ID, sent timestamp, outcome, and errors.
- Assignment reconciliation result, access state, freed seat capacity, ticket status, and exceptions.
- Closure timestamp, accountable person if incomplete, and next review cycle.

**Never log access tokens, passwords, secret keys, or unnecessary personal data.** Cost-optimization dashboards typically need only aggregated metrics and access-controlled references, not copies of identity documents.

### Operational Metrics

| Metric | Explanation |
| --- | --- |
| **License reclaim completion rate** | Percentage of licenses due for reclamation confirmed to have no remaining assignment |
| **Time to reclaim** | Time from mandatory reclamation milestone until observed state meets requirements |
| **Leaver with paid license** | Number of Leaver identities still holding paid seats, separating approved exceptions from unhandled cases |
| **Stale license assignments** | License assignments lacking business justification or mismatching desired state |
| **Partial/failure backlog** | Number of failed requests, request age, and affected target systems |
| **Seat reuse rate** | Percentage of freed seats reallocated per policy |
| **Potential avoidable cost** | Estimated optimization opportunity based on pricing and contracts, **not automatically treated as realized savings** |
| **Retention exception overdue** | Licenses retained for data/exceptions that are past review deadline |

Targets must reflect risk levels and commercial terms; do not apply a single reclaim duration across document management SaaS, design tools, privileged apps, and device-based licenses.

## 16. Common Mistakes

**Mistake 1 — Disabling IdP and assuming licenses are reclaimed.** Applications may still have paid seats assigned; assignments must be checked at the vendor.

**Mistake 2 — Removing licenses before knowing data impact.** Can disrupt transfers or archiving; requires a retention plan with an owner while still blocking invalid access.

**Mistake 3 — Removing only direct assignment while a group re-assigns it.** Find the exact grant source and reconcile after sync.

**Mistake 4 — Deleting accounts immediately to save money.** Deleting accounts can have different data and workflow impacts than removing licenses; evaluate each product's unlicensed/inactive capabilities.

**Mistake 5 — Using email as the execution key.** Email changes or reuse can remove the wrong user; use stable target account mappings.

**Mistake 6 — Removing all licenses when an employee changes departments.** The person may still need baseline licenses; Mover requires recomputing desired state and removing only what is no longer needed.

**Mistake 7 — Marking complete when connector returns HTTP success.** Verify assignments and seats after the provider updates.

**Mistake 8 — Neglecting service account licenses.** Machine accounts have their own owners and lifecycles; ignoring them creates residual costs, while blind removal can cause production outages.

**Mistake 9 — Treating reclaimed licenses as immediate billing reduction.** Contracts may be pre-committed; distinguish reusable seats, purchased capacity, and actual billing.

**Mistake 10 — Stale event removing a license just granted to a rehire.** Enforce versioning, current decisions, and safe concurrency handling.

## 17. Complete Scenario: Leaver With Data Requiring Handover

Employee An has IdP account `idp-518` and account `sp-user-518` in a collaboration app. Two assigned licenses are `COLLAB_STANDARD` (via group `all-employees`) and `ANALYTICS_PRO` (direct assignment). An resigns on 01/12/2026; a critical dashboard and multiple documents are owned by this account.

**Stage 1 — Confirm leaver.** HRIS emits an event with stable employee identifier and effective date. IAM correlates to `identityId=id-518`, confirms version is not stale, and blocks access per policy when the leaver takes effect. The SaaS account and all related access paths are handled per policy without waiting for license removal.

**Stage 2 — Inventory licenses and data.** The connector reports `COLLAB_STANDARD` is granted via group, `ANALYTICS_PRO` directly. The data owner determines the dashboard must transfer to the Finance team. The app requires a specific configuration to complete handover; the admin team establishes a short-term exception keeping the needed license, with an accountable person and approval deadline. An is not permitted to continue logging in.

**Stage 3 — Reclamation.** After the dashboard is handed over and verified, the orchestrator removes the account from the group granting `COLLAB_STANDARD` and removes `ANALYTICS_PRO` directly. If the provider processes slowly, the workflow stays in `SENT` or `PARTIAL`, not yet treating the seats as free.

**Stage 4 — Reconciliation.** The API reads back the account and confirms both assignments are gone; inventory updates reusable capacity. If `COLLAB_STANDARD` reappears, the system checks remaining granting groups or policies and remediates. Logs link `sourceEventId`, `identityId`, SKU, owner, data exception, and each outcome.

**Stage 5 — Financial reporting.** Licenses return to the pool per provider data. Procurement reviews the contract to decide reallocation or quantity reduction at the next renewal. Do not report "immediate savings of two seats" if the contract still bills through the next term.

This scenario shows that **license reclamation is an activity constrained by technical, business, data, and commercial factors**. Only when these constraints are controlled can the organization reduce excess costs without reopening access paths or disrupting data.

## 18. License Reclamation Implementation Checklist

1. **Right identity:** does the JML event have an authoritative source, with `identityId` and target account ID verified?
2. **Right target:** do we need to block the account, revoke entitlements, remove licenses, cancel subscriptions, or multiple distinct actions?
3. **Right grant source:** do licenses come from groups, direct assignments, workspaces, devices, or automated policies? Are multiple grant sources active simultaneously?
4. **Right timing:** how do access-blocking time and license-removal time differ, and are there effective dates/exceptions?
5. **Data safety:** is there content, workflows, legal holds, or retention to process before unlicensing? Who approves and is accountable?
6. **RBAC/ABAC:** does Mover recompute licenses and permissions to keep/remove from verified roles/attributes?
7. **IdP/SSO:** have login paths, sessions, tokens, and privileges been handled independently of license removal?
8. **SCIM/API:** which license operations does the connector genuinely support, and can responses be verified at the provider?
9. **Fault tolerance:** are retries, timeouts, versioning, concurrency handling, group re-assignment, and rehires safely handled?
10. **Service accounts:** are workloads and owners still valid, and will removing licenses affect running services?
11. **Reconciliation:** are licenses no longer assigned across all grant sources, invalid accounts/access paths blocked, and reusable seats confirmed?
12. **Auditing:** are event source, policy, decision, owner, outcomes, exceptions, and resolution schedules tracked to completion?
13. **Cost:** have licenses returned to the pool been distinguished from actual invoice savings under the contract?

**Reclaiming licenses in Account deprovisioning is not merely unchecking a box in an admin UI.** It is the process of confirming need has ended, preventing unauthorized access, handling data responsibly, removing the right licensing sources, and reconciling actual outcomes. Connected with JML, IdP, SSO, SCIM, RBAC/ABAC, service account management, and auditing, this activity enables organizations to reduce redundant licensing while curbing residual access.
