# Revoking Old Access in the Mover Lifecycle

When an employee changes departments, titles, duties, or areas of responsibility, the Identity and Access Management (**IAM**) system must adjust what that person is permitted to do. In the **Joiner–Mover–Leaver (JML)** model, a **Mover** event is not merely about granting new access: a particularly critical step is **revoking permissions that are no longer appropriate** for the post-change role.

This is the **"Revoking Old Access"** topic of the **Mover lifecycle** chapter in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module studies identity lifecycles from verification, account creation, and provisioning through review, adjustment, and revocation; accordingly, this lesson links HR sources, IdP/SSO, provisioning/deprovisioning via SCIM, RBAC/ABAC, service accounts, auditing, and preventing **residual access**.

**Running scenario:** Mai previously worked in Sales with permission to view Northern region customer profiles. Mai is transferred to Finance with permission to view approved invoices. If IAM only **adds Finance groups** without **removing old Sales permissions**, Mai holds both permission sets concurrently. This creates **privilege creep** (access accumulation over time), increasing data leakage risk, separation of duties violations, and permissions lingering beyond job necessity.

## 1. What Is Old Entitlement Revocation?

**Old entitlement revocation** is the process of identifying, removing, and verifying the removal of permissions a subject no longer needs or is no longer approved to hold following a role change event.

"Permission" here spans more than a single role line in an IdP. It can include:

- Membership in IdP groups, nested groups, or application groups.
- RBAC roles, cloud IAM permissions, database roles, SaaS permissions.
- Direct user entitlements, folder/document ACLs, project share rights.
- ABAC attribute-based permissions, resource relationships (owner, manager, approver), organizational unit/tenant, or data region.
- Temporary privileges, elevated access via PAM/PIM, delegation rights on others' behalf.
- Active sessions, tokens, API keys, app credentials, or offline access rights from the prior role.
- Indirect access via service accounts, repositories, secret managers, automation, or local accounts.

**Successful revocation** cannot be measured solely by a "remove group succeeded" message. It requires proving at the **final enforcement point** that old permissions can no longer execute protected actions, and explicitly managing access paths that cannot be revoked instantaneously.

### Difference Between Updating Info and Revoking Permissions

| Activity | Example | Sufficient for Revocation? |
| --- | --- | --- |
| Changing job title in HRIS | `department=Finance`. | Not yet: target systems may still hold Sales permissions. |
| Removing group in IdP | Removing `Sales-North` from membership. | Not certain: direct permissions, old sessions, local accounts, or nested groups may remain. |
| Hiding app on SSO launcher | Hiding the CRM icon. | No: CRM APIs/sessions may still accept requests. |
| Removing role in app | Deleting `crm.customer-reader`. | Requires verifying effective permissions and other grants. |
| Revoking session/token | Terminating sessions or invalidating refresh tokens. | Must combine with entitlement removal; does not replace target-system rights. |
| Reconciling end-to-end access | Access attempt denied; querying actual state. | Crucial evidence, yet must cover enough resources and paths. |

## 2. Why Is Mover Harder Than Joiner and Leaver for Permissions?

In **Joiner**, the system typically starts from a fresh baseline permission set; in **Leaver**, the goal is generally halting all enterprise access for the departing identity per policy. **Mover** is more complex because it must **keep exactly the permissions still valid**, **remove exactly the old permissions**, and **add new permissions** without disrupting legitimate work.

Someone moving from Position A to Position B may have:

1. **Organization-wide baseline rights** to keep (e.g., employee portal).
2. **Permissions valid only for Role A**, which must be revoked.
3. **Permissions valid only for Role B**, which must be newly granted after approval.
4. **Permissions shared by both A and B**, kept if conditions remain satisfied.
5. **Temporary exceptions** for handover, requiring an owner and expiration deadline.
6. **Permissions of unclear provenance**, requiring investigation before deciding.

Hence, Mover must be handled as **recomputing desired access** from identity sources and current policies, rather than manually "adding a few groups."

## 3. Event Sources and Effective Milestones in Mover

Change events may come from HRIS, contractor management systems, internal organizational directories, or approval workflows. Each event must carry enough data for IAM to determine **when** permissions must change.

| Data Field | Purpose |
| --- | --- |
| Stable `subjectId` | Matches the exact subject without relying purely on mutable emails. |
| `eventId` and event version | Detects duplicate events and prevents applying stale records over newer states. |
| `effectiveAt` | When the role transition takes effect per authoritative source. |
| `previousRole`, `newRole` | Describes the change; input for recalculating access. |
| Department, unit, tenant, manager, territory | ABAC attributes and relevant resource scopes. |
| Approver / request source | Evidence that the change is valid and has an accountable person. |
| Handover/exception deadline | Permits old access during a controlled window if policy allows. |
| Correlation ID | Connects HR events, IAM, IdP, SCIM, SaaS, and audit. |

**Do not activate new access simply because an HR line was entered prior to the effective date.** Likewise, if an event arrives late, define rules so old access is not extended indefinitely.

### Example Mover Event

~~~json
{
  "eventId": "mover-2026-1042",
  "type": "workforce.mover.effective",
  "subjectId": "person-4821",
  "previousDepartment": "SALES_NORTH",
  "newDepartment": "FINANCE",
  "effectiveAt": "2026-11-25T00:00:00Z",
  "source": "trusted-hris",
  "revision": 12,
  "approvalRef": "approval-872"
}
~~~

This event is **illustrative**. Consumers must not trust JSON from arbitrary sources: verify source identity, emission authority, integrity, version, and ordering. Duplicate events must be handled **idempotently**; stale events arriving late must not restore revoked roles.

## 4. Computing Desired Access Before Revocation

The core of the workflow distinguishes:

- **Actual entitlements:** permissions genuinely present across IdP, applications, data systems, and access paths.
- **Desired entitlements:** permissions the user **ought to have** after Mover, per new role, attributes, approvals, and valid exceptions.

Notation:

\[
\text{RevokeCandidates} = \text{Actual} \setminus \text{Desired}
\]

\[
\text{GrantCandidates} = \text{Desired} \setminus \text{Actual}
\]

\[
\text{Keep} = \text{Actual} \cap \text{Desired}
\]

These sets are a conceptual model; in reality, a single permission can come from **multiple grant paths**. For instance, `read.customer` may be assigned via both the `Sales` group and a direct ACL. Removing the group leaves access intact via the ACL, so **effective access** and **grant provenance** must be computed rather than only diffing role labels.

### Mai's Before/After Matrix

| Permission | Before Mover | Desired After Mover | Handling |
| --- | --- | --- | --- |
| SSO login, corporate email | Yes | Yes | Keep; continue enforcing auth policies. |
| View Northern region CRM | Yes via Sales-North group | No | Remove group/role and check CRM ACLs/sessions. |
| Export all CRM customers | Yes via old exception | No | Revoke direct exception, API tokens, export rights. |
| View approved Finance invoices | No | Yes | Grant after approval and access conditions. |
| Approve payments | No | No | Do not grant solely for joining Finance. |
| Shared document repo access | Yes | Yes | Keep if still within shared baseline. |
| 3-day CRM handover access | Not present by default | Only if approved | Issue separate narrow, self-expiring exception. |

**Desired access is a business decision encoded into policy**, which cannot be fully inferred from a department name string. Within Finance, one person may only read invoices, another may approve disbursements, and a third holds audit permissions.

## 5. Classifying Permission Sources Needing Revocation

To revoke accurately, know where each permission originates and what mechanisms might re-create it.

| Permission Source | Example | Appropriate Revocation Method |
| --- | --- | --- |
| **Group-based RBAC role** | `Sales-Reader` membership grants CRM access. | Update group/role at authoritative source, sync to app, verify final access. |
| **Nested groups** | `Regional-Sales` nested inside `CRM-Users`. | Analyze membership paths; removing one link may leave another path open. |
| **Direct entitlement** | `Export-All-Customers` role assigned directly. | Revoke direct grant where managed; do not wait for group sync. |
| **ACLs and shares** | Read rights on customer folders, dashboards, or docs. | Remove ACLs, share links, and invalid ownership/delegation. |
| **ABAC/attribute-based** | `department=Sales` unlocks policy access. | Update trusted attributes and invalidate caches/policies using stale values. |
| **Temporary privileges** | Out-of-scope PAM/PIM activations, emergency or break-glass roles. | Terminate active sessions and revoke eligibility if invalid; verify sessions. |
| **Data-system permissions** | Database roles, row-level permissions, BI workspaces. | Revoke local grants/roles, policies, and secondary accounts. |
| **API tokens/local credentials** | CRM API keys, personal access tokens, SSH keys. | Revoke tokens/keys and check services/automation still depending on them. |
| **Service account control** | Ability to read secrets or alter integration trust policies. | Revoke vault, repository, cloud role, and CI/CD rights; assess credential rotation. |
| **Active login sessions** | SSO or SaaS sessions carrying old group claims. | Session invalidation/token revocation or permission re-evaluation per app model. |

Not every permission is directly managed by the IdP. If an app lets admins grant roles manually, **inventory and reconcile** permissions inside that app. If access stems from resource ownership, transfer ownership properly before revoking.

## 6. Standard Old-Access Revocation Workflow

~~~mermaid
flowchart TD
    HR["Verified Mover event"] --> ID["Identify subject, effective time, new attributes"]
    ID --> SNAP["Snapshot actual entitlements and grant provenance"]
    SNAP --> CALC["Compute desired entitlements"]
    CALC --> DIFF["Classify KEEP / REVOKE / GRANT / EXCEPTION"]
    DIFF --> SOD["Check separation of duties and approvals"]
    SOD --> EXEC["Revoke across permission sources and target apps"]
    EXEC --> SESS["Handle sessions, tokens, caches, credentials"]
    SESS --> REC["Reconcile effective access / readback"]
    REC --> DEC{"Old permissions still usable?"}
    DEC -->|Yes| FIX["Retry / escalation / compensating control"]
    FIX --> REC
    DEC -->|No| AUDIT["Store evidence and close Mover"]
~~~

Recommended operational workflow:

1. **Verify event:** ensure change comes from HRIS or authorized source, matches `subjectId`, timing, and revision.
2. **Capture baseline state:** collect roles, groups, entitlements, ACLs, keys/sessions across in-scope systems. Record grant provenance for reconciliation.
3. **Determine target permissions:** compute new role baseline, ABAC conditions, approved exceptions, and separation of duties.
4. **Plan deltas:** classify permissions into **KEEP, REVOKE, GRANT, INVESTIGATE, TEMPORARY**; assign an owner to each action.
5. **Assess conflicts:** avoid simultaneously allowing two roles that enable misconduct; for sensitive rights, block conflicts before opening new access.
6. **Revoke old permissions:** remove at governing sources and each target system using corresponding APIs/connectors/SCIM or internal mechanisms.
7. **Handle sessions and credentials:** identify access remaining active from tokens/cached claims, sessions, personal tokens, or keys.
8. **Reconcile and test access:** check state in target systems alongside real actions; discover leftover permission sources.
9. **Handle errors and exceptions:** retry safely on transient failures, escalate on denials or missing connectors, apply compensating controls if needed.
10. **Close Mover record:** only when final-state evidence exists or open exceptions are approved and governed under SLA.

Organizations may prioritize revocation/grant sequencing based on risk and business continuity, yet **must never allow dangerous duties conflicts to persist solely to avoid disruption**.

## 7. IdP, SSO, SCIM, and Synchronization Boundaries

### IdP and Groups

The IdP typically manages identities, groups, and partial entitlements. Removing `Sales` from the IdP is vital, yet does not conclude access vanished across all applications. Some applications maintain **local groups**, run on separate sync cycles, or grant permissions outside the IdP.

### SCIM Provisioning/Deprovisioning

**SCIM** supports user/group sync operations for compatible applications. In Mover, connectors can update user attributes, remove membership from old groups, and add new groups. However:

- SCIM is not a login or session/token termination protocol.
- Not every application maps SCIM groups directly to every role/ACL.
- API success responses must be **read back** and checked for meaning at the target system.
- Direct in-app grants survive even after SCIM membership changes.
- Systems must handle transient failures, retries, rate limits, versions/ETags, or concurrency where supported.

Illustrative example of a SCIM **PATCH Group** operation removing a member:

~~~http
PATCH /scim/v2/Groups/group-sales-north HTTP/1.1
Host: apps.example.org
Authorization: Bearer <valid-scoped-connector-token>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"user-4821\"]"
    }
  ]
}
~~~

This is an **illustrative request**, not a production command: exact path/filter syntax and server support depend on actual SCIM configuration. `user-4821` must be the **member ID understood by the target system**, usually mapped via connector inventory; do not blindly pass internal `subjectId` if target IDs differ. Connector tokens must carry least privilege, and real secrets must never appear in documentation or logs.

After PATCH, read back the Group/User or corresponding entitlements, inspect in-app access, and reconcile. If membership is re-added by another sync rule, fix the **authoritative source**, not merely removing it manually at the target.

### SSO, Stale Tokens, and Claims

An SSO session may have authenticated while the employee was still in Sales. The application may have created a **local session** and stored roles/claims in a cookie or token. Even after the IdP removes the group, that session may keep exercising old rights until the token expires or the app re-evaluates.

**Distinguish four states:**

| State | Example | What Must Be Checked |
| --- | --- | --- |
| Identity/group at IdP | Sales group removed. | Exact attributes and desired memberships. |
| Account/role in app | CRM received the change. | Actual CRM roles/ACLs lack old grants. |
| Session/refresh token | CRM session or refresh token still works. | Revoke/logout support, lifetime, ability to mint new sessions. |
| Self-contained access token/permission cache | Token or cache holds old Sales rights. | Token lifetime, revocation/version/introspection, or live permission checks at API. |

**Never claim "immediate revocation" solely from changing an IdP group** when applications trust unexpired self-contained tokens without checking current state. Design revocation SLAs based on resource sensitivity, reasonably short token lifetimes, and blocking/re-verification mechanisms for high risk.

## 8. RBAC, ABAC, and Object-Level Authorization Checks

Some permissions vanish immediately after updating RBAC, whereas others depend on ABAC, object relationships, or business data. Practical authorization often combines:

- **RBAC:** remove `SALES_CUSTOMER_READER`, keep `EMPLOYEE_BASIC`, add `FINANCE_INVOICE_READER` if approved.
- **ABAC:** update `department`, `costCenter`, `region`, `employmentCategory` from trusted HR sources; policies dynamically compute new access.
- **Resource ownership/relationships:** remove Mai from Sales report owner lists, customer ACLs, and old reviewer groups.
- **Segregation of Duties (SoD):** if new Finance permissions conflict with old Sales permissions, prevent dangerous overlap windows or require independent controls.

### Before/After Policy Example

~~~yaml
policyId: crm-customer-read
effect: allow
when:
  subjectEmploymentStatus: ACTIVE
  subjectRoleContains: SALES_CUSTOMER_READER
  subjectRegionEqualsResourceRegion: true
  subjectTenantEqualsResourceTenant: true
fallback: deny
~~~

This is pseudoconfiguration illustrating permission semantics. After Mover, `SALES_CUSTOMER_READER` is gone; the API must deny immediately per active policy, even if the user still knows the customer URL or ID.

**Prevent broken object level authorization (BOLA/IDOR):** removing a group while the API still returns data when guessing `customerId` is inadequate. Enforcement points must validate subject, action, tenant, data region, and object rather than just hiding UI menus.

### When One Permission Has Multiple Grant Paths

Suppose Mai holds CRM access through two paths:

\[
P_{\text{CRM}} =
(\text{SalesGroup} \rightarrow \text{CRMReader})
\;\cup\;
(\text{DirectGrant} \rightarrow \text{CRMReader})
\]

Removing `SalesGroup` does not eliminate `DirectGrant`. Trace **effective permissions** and remove every disallowed grant path. In systems with group nesting, inherited ACLs, or dynamic policies, analysis must cover corresponding inheritance paths.

## 9. Revoking Privileged Access and Preventing Duties Conflicts

Moving into sensitive roles or out of privileged roles demands stricter handling than ordinary read permissions.

For instance, an employee previously held **create vendor** rights and the new role holds **approve payment** rights. The organization may enforce an **SoD** policy prohibiting one person from both creating and approving an object. Granting the new role before removing the old one—even for a few minutes—allows executing unauthorized action chains.

Controls to consider:

1. Identify **toxic combinations** and separation of duties policies upfront.
2. Plan to cut conflicting old permissions before opening new ones.
3. Terminate both `active` and `eligible` roles in PAM/PIM when no longer valid.
4. Revoke privileged sessions, sudo/admin rights, console/cloud roles, and secret control access.
5. Block re-provisioning via invalid groups, automation, or backup accounts.
6. Monitor anomalies during handover and store approval evidence.

**Break-glass accounts** or emergency access must be governed separately. Never treat emergency accounts as a "convenient exception" to retain old privileges; require owners, logs, usage bounds, and reviews.

## 10. Job Handover Without Accumulating Privileges

Sometimes a transitioning person must read old data to complete handover. Cutting off all permissions instantly can disrupt operations; retaining all old rights indefinitely causes privilege creep.

**Proper handling:** use a dedicated **temporary exception** with minimal scope, clear reason, and automatic expiration.

Example: Mai needs to view **only 20 assigned customer records** for three days to hand over responsibilities to her replacement:

~~~yaml
exceptionId: handover-2026-019
subjectId: person-4821
reason: "Hand over customer list before transferring to Finance"
approvedBy: sales-manager-17
resourceScope:
  crmCustomerListRef: approved-handover-20
allowedActions:
  - crm.customer.read
deniedActions:
  - crm.customer.export-all
  - crm.customer.delete
validFrom: "2026-11-25T00:00:00Z"
validUntil: "2026-11-28T00:00:00Z"
autoRevoke: true
reviewOwner: iam-governance
~~~

This is an **illustrative policy description**, not directly executable YAML. Choosing to grant an exception must weigh data classification and SoD; for severe conflicts, alternative handover approaches—such as the replacement performing the work or sharing filtered reports—may be required.

**Do not retain a full Sales role simply to view a few records.** Where possible, use object-level, read-only, time-bound grants with auditing. At `validUntil`, access must automatically cease at the enforcement point, not merely email an administrator a reminder to remove it.

### When Should Old Permissions Not Be Extended?

- Old and new roles create an unacceptable separation of duties conflict.
- Resources contain sensitive data lacking processing basis under the new duties.
- The employee shows signs of abuse or is under investigation.
- Old access is high administrative privilege lacking legitimate need.
- There is no way to guarantee automatic revocation or no accountable owner for reconciliation.

## 11. Revoking Access Related to Service Accounts

An employee may not log in directly using a **service account**, yet still hold permissions to:

- Read/rotate client secrets or private keys in a vault.
- Edit workload identity federation trust policies.
- Deploy containers/jobs granted production privileges.
- Modify repositories, CI/CD variables, or Kubernetes service account bindings.
- Read access tokens from logs/artifacts or use SaaS integration credentials.
- Approve access requests or use PAM to access service identities.

When that person changes roles, **control permissions and credential access** must be removed even if the service identity must continue operating. If the employee knew long-lived secrets, evaluate **rotation** and revoking secrets/tokens per risk; removing current vault read access does not erase secrets they could already have copied.

**Do not automatically delete a service account simply because its former owner switched departments.** Services have their own lifecycle; hand over ownership, approvers, and operational rights, and verify no interference paths remain for the former subject.

## 12. Execution Ordering, Error Handling, and Consistency

Mover typically spans multiple disparate systems without a single ACID transaction covering HRIS, IdP, SaaS, and databases. Updates can therefore complete **partially**.

Example:

1. HRIS confirms Mai moved to Finance.
2. IAM removes the Sales group successfully.
3. The SCIM connector fails to update CRM due to API limits.
4. The Finance app granted the new role.
5. CRM still holds old sessions and ACLs.

Looking only at steps 2 and 4 could falsely report Mover complete. **Track per-system states**, retry appropriately, apply restrictive measures if sensitive access persists, and never close the workflow prematurely.

### Revocation Job State Model

| State | Meaning | Action |
| --- | --- | --- |
| `PLANNED` | Permissions needing revocation identified. | Await effective time and preconditions. |
| `IN_PROGRESS` | Calling connector/API. | Save attempt and correlation ID. |
| `APPLIED` | System accepted the change. | Do not close; must readback/reconcile. |
| `VERIFIED` | Final enforcement state meets requirements. | Can count this step complete. |
| `RETRYABLE_FAILURE` | Transient error: timeout, rate limit, service unavailable. | Retry with backoff/idempotency. |
| `BLOCKED` | Permission error, unclear mapping, policy conflict, inconsistent data. | Escalate, investigate, do not skip silently. |
| `EXCEPTION_APPROVED` | Justified temporary retention with clear expiry. | Track expiry, audit, and auto-revoke. |

**Beware overwrite conditions:** an API timing out may have already executed the operation before returning an error. Retries must read back state or use idempotency/version comparison to prevent unintended re-granting.

### Out-of-Order Events

Mai moves Sales → Finance, then Finance → Audit within the same month. If the Sales → Finance event arrives late after Finance → Audit, the system must not restore Finance groups. Execution must verify **authoritative revision/effectiveAt** and compute permissions from current state rather than relying purely on message arrival order.

### Bounded Rollback

If provisioning new Finance access fails, **do not default to restoring all revoked Sales access**. Sales access may already be unauthorized as of the effective date; restoring it creates risk. Any recovery plan must be approved under least privilege, potentially granting a safe temporary mode to handle disrupted operations.

## 13. Pseudocode for Delta Calculation and Revocation Execution

The example below illustrates the rule "compute desired access, determine access to remove, execute, and reconcile." This is **not directly deployable Java**, as APIs and entitlement models depend on the platform:

~~~java
// Pseudocode: HR data, policy, and entitlements are fetched from trusted sources.
MoverResult processMover(MoverEvent event) {
    verifyTrustedEvent(event);
    if (event.revision() <= moverState.lastAppliedRevision(event.subjectId())) {
        return MoverResult.ignoredDuplicateOrStale();
    }

    WorkforceState workforce = hrRepository.currentState(event.subjectId());
    if (!workforce.matchesApprovedMove(event)) {
        return MoverResult.blocked("HR source/approval mismatch");
    }

    EntitlementSnapshot actual = entitlementReader.readEffectiveGrants(
        event.subjectId()
    );
    DesiredAccess desired = policyEngine.calculateDesiredAccess(
        workforce,
        approvals.forSubject(event.subjectId()),
        exceptions.validAt(event.subjectId(), event.effectiveAt())
    );

    RevocationPlan revocations = accessPlanner.findRevocations(actual, desired);
    GrantPlan grants = accessPlanner.findNewGrants(actual, desired);
    sodPolicy.assertNoProhibitedOverlap(actual, desired, grants);

    // Execute only necessary actions, in risk-controlled order.
    for (RevocationAction action : revocations.orderedByRisk()) {
        connectorFor(action.target()).revokeIdempotently(action);
        revocationVerifier.verifyEffectiveAccessRemoved(action);
    }

    tokenSessionController.invalidateOrReevaluateAffectedAccess(
        event.subjectId(), revocations
    );

    for (GrantAction action : grants.afterRevocationBarriers()) {
        approvalPolicy.assertAllowed(action);
        connectorFor(action.target()).grantIdempotently(action);
    }

    reconciliation.assertDesiredAccess(event.subjectId(), desired);
    moverState.markVerified(event.subjectId(), event.revision());
    audit.recordMoverCompletion(event, actual, desired);
    return MoverResult.completed();
}
~~~

Practical requirements to add:

- Failed connectors must yield an **incomplete state** with retries/escalation; never let an uncaught exception drop work.
- `readEffectiveGrants()` must cover direct grants, inherited grants, ACLs, and in-scope target-system permissions; if sources are missing, record a **coverage gap**.
- `revokeIdempotently()` and `grantIdempotently()` require idempotency keys/concurrency controls, handling applied-but-unacknowledged errors.
- `verifyEffectiveAccessRemoved()` passes only when checking relevant enforcement points, not merely an HTTP 200 status.
- `markVerified()` runs only after all mandatory permissions are verified or valid exceptions are recorded per policy.

If a system lacks an automated revocation API, create a task for the application owner to perform manually **with readback evidence and an SLA**. Never mark `VERIFIED` solely because a ticket was created.

## 14. End-to-End Verification: From "Removed" to "No Access Remaining"

A solid verification of old permissions checks both **configuration state** and **execution capability**.

| Check | Example | Required Outcome |
| --- | --- | --- |
| **IdP membership** | Mai is no longer in `Sales-North`. | Old membership removed. |
| **SCIM/app roles** | CRM no longer has Mai's Sales groups/roles. | Accurate readback; not re-added by another rule. |
| **Direct grants/ACLs** | Mai no longer has customer export via ACL or manual grant. | No active grant paths remain. |
| **ABAC policy** | Mai belongs to Finance per HR and API uses fresh attributes. | No decisions based on old department. |
| **Sessions/tokens** | Pre-Mover CRM sessions can no longer use Sales rights. | Revoked or API re-evaluates access accurately. |
| **Direct API path** | Request reading customer via valid ID and old session. | Denied per policy, zero data leakage. |
| **Vault/service account** | Mai cannot read keys or edit old team's pipelines. | Management/secret access removed; known credentials handled. |
| **Exception access** | Read-only handover expires automatically after 3 days. | Scope and expiration genuinely enforced. |

**Access testing must be organized safely**, using test principals/fixtures or authorized checks, avoiding accessing real sensitive data just to prove revocation. Where direct testing is impossible, obtain configuration evidence and corresponding confirmation mechanisms.

### Why Checking One API Is Insufficient

Someone unable to open the CRM UI may still call APIs with a personal access token; lose `customer.read` while retaining `customer.export`; or be removed from the primary group while keeping access via nested groups or ACLs. Select **security-meaningful access paths** to test, especially export, approve, admin, secret-read, and data-write permissions.

## 15. Auditing and Evidence to Retain

Each Mover should produce an **audit trail connecting HR events to target-system decisions**:

| Evidence | Suggested Details | Meaning |
| --- | --- | --- |
| Mover source | Event ID, subject ID, old/new role, effectiveAt, revision, approval. | Why did permissions need to change? |
| Before/after | Entitlement snapshot, grant provenance, read timestamp, desired state. | Which rights needed removal/retention/granting? |
| Policy decision | Policy version, SoD result, exceptions, approver. | Why was a permission kept or removed? |
| Revoke operation | Target system, entitlement, actor/connector, attempt, timestamp, outcome. | What was each system asked to do? |
| Readback | Effective permission, app state, session/token, appropriate API checks. | Did revocation genuinely take effect? |
| Errors and handling | Error codes, retries, escalations, owner, and SLA. | Do any access paths linger? |
| Closure | Completion time, active exceptions, reviewer. | Did Mover satisfy policy or carry remediation debt? |

Do not put passwords, private keys, client secrets, access tokens, or refresh tokens in logs. All account IDs and HR details must be access-controlled and stored per data protection policies. Use correlation IDs and synchronized clocks to reconstruct event ordering.

### Tracking Metrics

- **Revocation latency:** time from Mover effective milestone until old permissions genuinely lose effect at each target.
- **Residual entitlement count:** permissions persisting without justification from the new role or valid exceptions.
- **Mover completion rate:** percentage of events with full readback and zero remaining blockers.
- **Reconciliation drift:** discrepancy between desired entitlements and actual effective access.
- **Exception aging:** overdue handover exceptions still retaining access.
- **Privilege creep rate:** trend of entitlements accumulating beyond baseline across multiple role transitions.
- **SoD violations:** instances of conflicting permission pairs appearing or remaining unresolved.
- **Orphaned ownership:** service accounts, folders, repositories, resources whose owner still reflects the old role without handover.

Do not set a single metric across all systems. Revoking payment approval rights may need to be far faster than revoking general document reading; each resource tier requires approved priorities and SLAs.

## 16. Common Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Mover only adds new roles. | Old rights accumulate, potentially causing duties conflicts. | Compute desired state and revoke/grant deltas. |
| Only changing `department` in HRIS. | Groups and rights in old apps stay unchanged. | Link event to IAM/connectors and final readback. |
| Only removing the IdP group. | Direct rights, ACLs, nested groups persist. | Collect grant provenance and verify effective permissions. |
| Hiding the app icon. | Old sessions/API tokens still access. | Revoke permissions in backend and handle sessions/tokens. |
| Allowing tokens with old roles to live too long. | APIs keep permitting via stale claims. | Appropriate token TTL, revoke/version/introspection, or re-evaluation. |
| Granting new rights before removing conflicting ones. | Opens an SoD violation window. | Design revoke-before-grant barriers per risk. |
| Keeping full Sales role to hand over a few records. | Overly broad access lingers. | Resource-limited, read-only, auto-revoking exceptions. |
| Ignoring secret/pipeline rights. | Transferring staff still control old workloads. | Review vaults, CI/CD, repos, service account ownership. |
| Marking complete when API returns 200. | Target may not have applied or rights get re-added. | Readback and authorization decision checks. |
| Retrying stale events without checking revision. | Restores revoked roles. | Idempotency, ordering, and calculating from current source. |
| Restoring all old access when new grant fails. | Violates policy past effective date. | Escalation/compensating controls, approved temporary access if genuinely needed. |

## 17. Practice Scenario: Transferring from Sales to Finance

**Context:** Mai transfers to Finance at 00:00 UTC on 25/11. Previously Mai held `Sales-North`, directly assigned `crm.customer.export`, access to a shared folder, a CRM token, and read access to a secret serving a Sales job. Finance requires reading approved invoices without payment approval rights.

### Step 1 – Inventory Existing Access

~~~text
SSO / basic employee access                     KEEP
Sales-North group                               REVOKE
crm.customer.read (inherited from Sales-North)  REVOKE
crm.customer.export (direct grant)              REVOKE
Sales shared folder ACL                         REVOKE
Sales integration secret-reader                 REVOKE
CRM session and personal API token              INVALIDATE / REEVALUATE
Finance invoice.approved.read                   GRANT AFTER APPROVAL
Finance payment.approve                         DO NOT GRANT
~~~

### Step 2 – Decide Sequencing

Prior to the effective time, the organization confirms Finance access and checks SoD. At the transition milestone, IAM removes sensitive Sales rights—especially `export` and `secret-reader`—before opening potentially conflicting Finance entitlements. Baseline employee rights are kept.

### Step 3 – Execute and Reconcile

Connectors remove memberships/roles in the IdP and CRM, delete direct grants/ACLs, lock vault read access, and revoke corresponding personal tokens. One SCIM call might fail: the workflow records `RETRYABLE_FAILURE`, retries per policy, and does not report CRM done until read back.

The CRM API must deny Mai's requests to view/export customers, even from a pre-Mover session. The invoice API must show only records within Finance's permitted scope; never auto-grant `approve`.

### Step 4 – Handover Case

Sales management requests Mai view three handover records for two days. Data owners and IAM assess sensitivity/SoD; if allowed, issue a **read-only exception for three records**, auto-expiring and logged. Full CRM export rights are not restored.

### Step 5 – Closure Criteria

The record closes when all `REVOKE` rights show `VERIFIED`, new rights match approvals, open exceptions have expirations/owners, and zero unhandled duties-conflict windows exist. Logs store timestamps and verification sources.

## 18. Required Test Suite

| Scenario | Expected Outcome |
| --- | --- |
| Sales → Finance, Sales group removed yet direct export grant stays active. | Mover incomplete; trace direct grant and revoke. |
| Employee holds both direct membership and nested group membership. | No access remains from any invalid grant path. |
| CRM accepts SCIM PATCH yet API still allows reading customers via old session. | Revocation unsatisfactory; handle session/token or re-evaluate access. |
| Finance role needs approval; HR changed department without approval. | Do not auto-grant sensitive access. |
| Sales and Finance permissions conflict under SoD. | Prevent overlap; remove conflicting access before granting. |
| Older Mover event arrives after a newer Mover event. | Do not restore old access; inspect revision and current source. |
| CRM connector times out after completing revocation. | Safe retry via readback/idempotency; do not reverse state. |
| User still has vault access containing old team's secrets. | Remove vault access; assess rotating credentials that could be copied. |
| Handover exception past deadline. | Auto-revoked at enforcement point; alert if still accessible. |
| Granting Finance fails after revoking Sales. | Do not auto-restore Sales; use approved remediation/exception workflow. |
| UI hides CRM yet direct API call still returns data. | Test fails; add server-side authorization. |
| Mai keeps baseline access like email, SSO, employee portal. | Do not mistakenly revoke valid baseline. |
| Sales job identity remains active while owner transfers departments. | Transfer owner and remove Mai's control rights; keep job if still needed. |

## 19. Self-Check Questions

**Q1.** An employee transfers from Sales to Finance, and IAM granted the Finance role. Why can't Mover be considered complete yet?

**Answer:** Unneeded Sales roles, groups, ACLs, tokens, and directly assigned permissions must be identified and revoked; target-system access must also be reconciled to prevent privilege creep.

**Q2.** The user was removed from the Sales group in the IdP. Does that prove CRM can no longer be accessed?

**Answer:** No. CRM may retain direct grants, nested groups, sessions, or old tokens. Inspect effective access inside the app and related API paths.

**Q3.** During Mover, why calculate the desired permission set before executing?

**Answer:** Because some permissions must be kept, some revoked, and some newly granted. Blindly deleting everything named after the old role risks stripping baseline access or missing out-of-group grants.

**Q4.** When job handover is needed, should all of the employee's Sales permissions be retained for a month?

**Answer:** Not by default. If genuinely needed, grant the smallest exception in actions, resources, and time, with approval, auditing, SoD constraints, and auto-revocation.

**Q5.** Why is an API returning HTTP 200 for a SCIM remove request insufficient to prove successful revocation?

**Answer:** The target system may still grant access from another source or have not applied it to authorization/sessions. Read back state and test meaningful access decisions.

**Q6.** A service account still supports an existing integration, yet the employee managing it switches departments. What must be done?

**Answer:** Keep the service identity if the integration is still needed; transfer ownership, remove the departing employee's admin/vault/pipeline rights, and assess rotating credentials they may know.

**Q7.** If granting Finance fails after revoking Sales, should the system automatically return all Sales permissions to avoid disruption?

**Answer:** No. Sales permissions may no longer be valid past the role change milestone. Handle the failure, escalate, or issue an approved temporary plan with clear scope/expiry and zero SoD violations.

---

**Key takeaway:** Revoking old access in Mover is the process of **recalculating desired access, locating all unjustified grant paths, actually revoking at target systems, and verifying via effective access**. IAM must connect HRIS, IdP/SSO, SCIM, RBAC/ABAC, ACLs, sessions/tokens, and service accounts to preserve necessary job permissions while preventing **privilege creep, duties conflicts, and residual access**.
