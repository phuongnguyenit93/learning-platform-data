# Group Membership Revocation in the Leaver Lifecycle

## 1. What Is Group Membership Revocation?

**Group membership revocation** is the process of removing an identity or account from groups that granted it access permissions, while verifying that the permissions provided by those groups are **no longer in effect**. In **Identity and Access Management (IAM)** lifecycle management under the **Joiner–Mover–Leaver (JML)** model, this operation is especially critical when an employee departs, a contractor's contract expires, or an access relationship is terminated.

Groups are commonly used for centralized permission management. Instead of granting permissions directly to each person, organizations assign permissions to groups and add users to the appropriate groups:

- `employees` may grant access to the internal portal.
- `project-p1-readers` may allow reading Project P1 documents.
- `finance-report-exporters` may allow exporting a certain report type.
- `production-admins` may map to sensitive administrative privileges.

For example, when an employee with account `user-1042` leaves, the Leaver workflow must identify the groups that account belongs to, revoke the corresponding memberships, and verify across relevant systems. If login at the IdP is locked while group memberships remain, accidental reactivation or an alternate access path can cause old permissions to resurface.

**Removing a member from a group is not the same as deleting the group itself.** When one employee leaves, typically only **that employee** should be removed from the group; deleting a shared group can strip access from many others or disrupt operations.

### 1.1. Three Objects to Distinguish

| Object | Example | Appropriate action during Leaver |
| --- | --- | --- |
| **Identity** | Person with HR ID `W-1042` | Confirm relationship status and termination policy |
| **Account** | Account `user-1042` at IdP or SaaS | Disable/deprovision per each system's policy |
| **Group membership** | `user-1042 ∈ finance-readers` | Revoke membership, verify effective permissions |

One identity may have multiple accounts across different systems; each account may have multiple permission sources. Thus, deleting one membership guarantees handling only **one relationship** in **one place**, not proving all access has been revoked.

## 2. Where Does Group Revocation Fit in Joiner–Mover–Leaver?

In **Joiner**, groups are assigned once the identity is verified, HR/contract source is approved, and needed permissions satisfy RBAC/ABAC. In **Mover**, groups are added or removed when the user changes roles or projects. By **Leaver**, most employment relationships are no longer valid, so groups tied to those relationships must be removed or disabled under policy.

| Stage | Question for membership | Example |
| --- | --- | --- |
| **Joiner** | Which groups does the newcomer need to do their job? | Add `user-1042` to `project-p1-readers` |
| **Mover** | Which groups are still needed, and which are no longer needed after a role change? | Remove `sales-report`, add `finance-report` |
| **Leaver** | Which groups are still granting access for a terminated relationship? | Remove memberships that no longer have a valid basis |
| **Review / Reconciliation** | Are any memberships lingering compared to source data and policy? | Detect direct or nested groups still granting access |

**Leaver timing** must originate from an authoritative source such as HRIS, contract systems, or partner sponsors. In high-risk cases, policy may require immediate emergency login blocking upon receiving a valid event, while group removal and reconciliation continue under tracking.

## 3. Group Types and Related Permission Sources

Not all groups in a system operate identically. When planning revocation, you must know where the group resides, who manages membership, and how actual permissions are computed.

| Group type | Common mechanism | Risk during revocation |
| --- | --- | --- |
| **Static group in IdP/directory** | Admins or IAM add/remove accounts from the member list | Removing the wrong group or missing groups assigned directly |
| **Dynamic group** | Membership is computed automatically from attributes like department, contract type, status | Manual direct removal may not stick; rules may re-add the user |
| **Nested group** | Child group members inherit permissions from parent groups depending on platform | Removing one membership path leaves another inheritance path intact |
| **SaaS application group** | Group stored and governed separately by the application | May not sync when the IdP changes |
| **SCIM-provisioned group** | IAM/IdP syncs user/group memberships to SCIM-capable apps | Sync lag, connector errors, or differing app mapping interpretation |
| **SSO-claim-mapped group** | App maps group claims from SAML/OIDC into roles | Old sessions/tokens may retain pre-revocation claims |
| **Privileged/PAM group** | Grants admin rights or opens privileged sessions | Requires revoking sessions, credentials, and non-group rights if any |
| **Project or tenant group** | Bound to resources and collaboration scope | May exist across multiple organizations or admin domains |

### 3.1. Direct Membership vs. Effective Membership

Suppose:

```text
user-1042
  ├── direct member: finance-analysts
  │     └── nested in: corporate-report-readers
  └── direct member: export-exception
```

In a system supporting nested groups, `user-1042` may inherit permissions from `corporate-report-readers` through `finance-analysts`. Revoking `finance-analysts` removes that inheritance path **if no other membership path exists**. If another group also nested in `corporate-report-readers` still contains the user, that permission may persist.

Permission calculation must evaluate **every granting path supported by the system**, while also checking direct roles or grants. Nested group behavior varies by IdP and application: some support nesting, some flatten memberships, and some do not support nesting at all.

### 3.2. Dynamic Groups and Source Attributes

A dynamic group might use a rule such as:

```text
include(user) when
    user.employment_status == "ACTIVE"
    and user.department_id == "FIN"
```

If the rule evaluates stale data, manual membership removal may be undone when automated sync **re-adds** the user. Leaver must update the authoritative attribute source, handle group rules, block access paths where needed, and verify the account no longer appears in the group after rule recalculation.

**Do not edit a shared group's rule just because one employee left**, unless a policy defect is discovered and impact on remaining members has been assessed.

## 4. Objectives and Scope of Group Revocation

At offboarding time, IAM must determine both **desired memberships** and **actual memberships**.

- **Desired memberships:** the set of groups an account is still permitted to belong to based on valid relationships, policies, and active exceptions.
- **Actual memberships:** the direct or effective groups currently enforced by the source system and target applications.
- **Delta to remove:** actual memberships that are no longer permitted.
- **Post-revocation access:** entitlements an application may still allow via other paths.

When **all employment relationships have ended**, business-access groups should typically be empty or disabled per policy. However, someone holding **multiple valid relationships** requires separate evaluation. For instance, one assignment ending does not automatically require stripping every account and group if another contract remains valid.

The outcome to achieve is not merely "membership deleted," but **no remaining access violating the Leaver state**.

### 4.1. Avoiding Removal of Other People's Access

Clearly distinguish these operations:

| Operation | Impact | When to use |
| --- | --- | --- |
| **Remove member from group** | Removes one or more memberships of a subject | Offboarding one person or account |
| **Disable user account** | Prevents the account from logging in per system capabilities | Leaver requiring access blocking |
| **Deprovision account** | Disables/deletes account and related resources per policy | Completing handling at target application |
| **Delete group** | Deletes the group structure, potentially affecting many users | Only when the group itself is no longer needed and approved |
| **Remove role from group** | Changes permissions for **all** members of the group | Changing group policy, not revoking for one person |

## 5. Preparation Before Removing Group Memberships

Before calling membership-removal APIs, the system must have sufficient facts about identity, target systems, and revocation basis.

### 5.1. Verify the Leaver Event

The authoritative source must supply or allow verifying:

- Durable worker ID/identifier and corresponding work relationship.
- Event type: resignation/termination, contract expiration, partnership end, or assignment closure.
- Effective date/time; priority when emergency locking is required.
- Current status, including cancellation or departure-date modification events.
- Event source, version, and transaction ID for auditing.

**Do not use display email as the sole key** to remove members. Emails can collide, change, or be reused. IAM must map from identity ID/worker ID to the **specific target account**, then confirm that application's tenant and user ID.

### 5.2. Inventory Groups and Granting Paths

Collect:

1. **Directly assigned groups** in the IdP or directory.
2. **Dynamic groups** whose conditions the account currently satisfies.
3. **Nested groups** and inherited permissions requiring inspection.
4. **Synchronized groups** via SCIM or custom connectors.
5. **App-internal groups/roles** not directly managed by the IdP.
6. **Privileged groups, project groups, and external tenant groups**.
7. **Direct roles or grants** that may preserve permissions even after group removal.
8. **Sessions, tokens, or credentials** that may still carry old permissions.

For each membership, know its **provisioning source**, **purpose**, **owner**, **expiration**, and **execution path** so revocation hits the exact target.

### 5.3. Prioritize by Risk Level

An offboarding plan may prioritize:

- Locking login and privileged sessions when immediate response is needed.
- Revoking memberships granting administrative rights or sensitive data access.
- Revoking business, project, and cross-organization groups.
- Checking low-usage apps, legacy systems, tokens, and local accounts.
- Reconciling and storing per-application evidence.

Ordering may vary by organization. **Do not delay revoking high-risk permissions just to wait for the entire group inventory to finish syncing.**

## 6. End-to-End Group Revocation Workflow

A workflow may include the following steps:

1. **Ingest Leaver:** receive event from HRIS, VMS, or sponsor; verify authenticity, effective timestamp, and identity.
2. **Lock access as needed:** block IdP login and apply urgent measures for privileged access per policy.
3. **List memberships:** gather group memberships and application mappings; distinguish static, dynamic, nested, and local.
4. **Compute revocation scope:** identify groups lacking a valid basis; check other still-valid contracts or assignments.
5. **Execute at governance source:** remove static memberships, update status/attributes driving dynamic groups, revoke corresponding direct grants.
6. **Sync to targets:** send SCIM/API calls or run appropriate workflows to update user/group state in applications.
7. **Handle sessions and tokens:** invalidate access paths remaining active via issued sessions, tokens, or credentials.
8. **Reconcile:** re-check memberships and entitlements at both source and each target, computing effective permissions rather than checking only API responses.
9. **Track failures:** retry safely, create manual remediation tasks, and alert on SLA breaches.
10. **Store evidence:** record source event, actions, statuses, and verification timestamps.

```mermaid
flowchart TD
    HR["HRIS / contract: Effective Leaver"] --> IAM["IAM/IGA: verify identity and policy"]
    IAM --> LOCK["Lock login / urgent privileges"]
    IAM --> INV["Inventory groups and effective permissions"]
    INV --> D{"Other valid relationships exist?"}
    D -->|Yes| PART["Compute groups to keep vs. remove per assignment"]
    D -->|No| FULL["Revoke business-access groups"]
    PART --> EXEC["Update IdP, directory, and target systems"]
    FULL --> EXEC
    EXEC --> SCIM["SCIM/API / local workflow"]
    EXEC --> TOK["Revoke related sessions/tokens/credentials"]
    SCIM --> VERIFY["Read back memberships and entitlements"]
    TOK --> VERIFY
    VERIFY --> OK{"Matches desired state?"}
    OK -->|Yes| AUD["Record VERIFIED and evidence"]
    OK -->|No| ERR["Retry / alert / handle exceptions"]
    ERR --> VERIFY
```

Where a user is locked but group removal is incomplete due to a target system failure, the workflow must show **partially complete**. Never use the IdP lock to hide unverified revocations.

## 7. Revoking Memberships in IdP and Directory

In RBAC-based systems, users often belong to security groups, role groups, or application groups. Leaver must distinguish the **source controlling membership**.

### 7.1. Static Groups

For directly managed groups, IAM can call APIs or SDKs to remove the user ID from the group ID. When doing so:

- Use **stable group IDs**, rather than only display names that can be renamed.
- Confirm exact tenant and account IDs.
- Remove only the assigned subject's membership; leave all other members untouched.
- Do not make unrelated role/group structural changes.
- Log execution results and read back membership.
- Handle idempotently: an already-absent membership can be treated as **target state achieved** after confirming the exact account/group.

### 7.2. Dynamic Groups

For policy-calculated groups, inspect the **attribute source** and **membership logic**. When employment status changes to Leaver, a rule matching only `status=ACTIVE` can automatically drop the user. However, if the rule ignores status or HR data lags, residual access may remain.

It may be necessary to **lock the account immediately**, fix status at the authoritative source, trigger synchronization, and re-verify after group recalculation. Do not manually override HR status or modify shared rules without authorization.

### 7.3. Nested Groups

Removing membership from a child group may eliminate one inheritance path without guaranteeing removal of **all permission paths**. Verification steps include:

- List direct and effective groups per platform capabilities.
- Check whether the user holds membership through another child group.
- Identify which groups actually grant access into the application.
- Verify permissions via an entitlement list or an appropriate query in the target system.

Some applications do not support nested groups or only receive flattened group lists during provisioning; always inspect **actual application state** rather than guessing from the IdP group tree.

## 8. Revocation via SCIM and SaaS Applications

**SCIM (System for Cross-domain Identity Management)** is commonly used to manage users and groups across target applications. SCIM can support updating memberships, though each application has its own limits: some do not sync groups, some convert groups into roles, and some retain manually assigned permissions.

### 8.1. Illustrative SCIM PATCH Removing a Member

An **illustrative** SCIM 2.0-structured request to remove a user from a group:

```http
PATCH /scim/v2/Groups/finance-readers-001 HTTP/1.1
Host: scim.example.org
Authorization: Bearer <access-token>
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"user-1042\"]"
    }
  ]
}
```

Here, `finance-readers-001` and `user-1042` are **hypothetical IDs**. The filter expression selects a member by `members.value`. Actual availability depends on the connector and SCIM provider's level of support: some apps implement a subset of features or impose extra requirements. The credential in the example is a placeholder only, and **real tokens must never be placed in documentation or logs**.

Key verification steps:

1. Verify the request targets the exact tenant, Group ID, and User ID.
2. Handle API responses according to the provider's contract.
3. Read back the group or membership list in the application after changes are applied.
4. Check actual roles/entitlements, including local permissions or directly assigned roles.
5. If the provider processes asynchronously, hold a pending-verification status rather than reporting immediate completion.

### 8.2. Disabling Users vs. Removing Memberships

During offboarding, SCIM may be used to set a user account inactive (e.g., a provider supporting `active=false`). However:

- **Disable user** blocks account access in the app per provider semantics.
- **Remove membership** deletes group relationships that are no longer valid.
- **Revoke sessions/tokens** addresses sessions and credentials that may exist independently.
- **Delete account** is a data- and account-lifecycle step that may require retention beforehand.

A system may require all of these steps. Never assume a single SCIM PATCH suffices to terminate all access.

### 8.3. What If SCIM Is Unavailable?

For apps lacking SCIM or group sync:

- Use other official administrative APIs where available.
- Follow a manual admin workflow with an assigned owner and result confirmation.
- Explicitly classify the application as **not automated**.
- Create tasks with deadlines and risk-based priority.
- Verify status in the application rather than marking "sent request to admin."

## 9. SSO, SAML/OIDC, and Residual Access After Group Removal

**SSO** and **federated identity** commonly use the IdP to authenticate users and pass group or role claims to apps. However, removing membership may **not immediately affect** active sessions.

### 9.1. Group Claims in Tokens or Assertions

- **OIDC:** apps may receive an ID token with identity details and configurable group claims; APIs may rely on access tokens per authorization server contract.
- **SAML:** SPs may receive group/role attributes in assertions at login time.
- **Application sessions:** post-login, apps may store computed roles in session cookies or local caches.

Once group membership is removed in the IdP, **already-issued tokens or sessions do not mutate**. An app relying on cached data can continue allowing access until the session expires or is revoked as supported.

### 9.2. Controls to Combine

- Disable the account at the IdP to prevent new authentication sessions per policy.
- Revoke SSO sessions and application sessions where platforms provide mechanisms.
- Revoke refresh tokens or credentials the user can still use.
- For high-risk permissions, consider short-lived tokens, token introspection, or access-time authorization checks depending on architecture.
- Ensure applications refresh local roles/permissions after membership changes.
- Document which systems **do not support immediate token/session revocation**, as this represents residual risk requiring compensating controls.

**Removing groups is not token revocation.** Both must be verified separately if actual access blocking must be guaranteed.

## 10. Pseudocode for a Safe Group Revocation Workflow

An orchestrator can use **desired-state reconciliation**: rather than assuming sending a delete command suffices, it computes which groups should remain and iterates reconciliation until actual state matches policy.

```text
event = verify_authoritative_leaver_event(event_id)

identity = resolve_identity(
    event.worker_id,
    event.employment_id,
    event.source_system
)

if event.is_stale_or_superseded:
    stop_and_reconcile_current_authoritative_state()

remaining_assignments = list_active_assignments(identity)
desired_groups = evaluate_allowed_groups(
    identity,
    remaining_assignments,
    active_approved_exceptions
)

for account in enumerate_known_accounts(identity):
    actual_groups = read_direct_and_effective_groups(account)
    groups_to_remove = actual_groups - desired_groups_for(account)

    for group in groups_to_remove:
        if group.membership_is_directly_managed:
            remove_membership_idempotently(account, group)
        else:
            reconcile_authoritative_attributes_and_group_rule(account, group)

    reconcile_target_applications(account)
    revoke_related_sessions_or_credentials(account, according_to_policy)
    verify_effective_access(account)

record_results_per_target()
escalate_any_unverified_or_failed_revocations()
```

This is **pseudocode to explain design thinking**, not a ready-to-use algorithm. In particular, computing `actual_groups - desired_groups` must account for **provisioning source** and **owning authority**: never invoke a direct removal API on a dynamic group or a group owned by another system if unsupported. Non-group entitlements must also be checked.

### 10.1. Idempotency

A Leaver event may arrive multiple times due to retries. For group removal:

- Removing an existing member → goal is the member no longer belongs to the group.
- Removing again when already absent → after confirming the right subject/group, **consider desired state reached**.
- Never delete the whole group, alter other users' memberships, or re-grant permissions because of a retry.
- Use event IDs/operation IDs and source versions to distinguish new events from stale ones.

### 10.2. Per-Target Status

Avoid using a single global `DONE` flag while an error persists in one SaaS app. Track status per account or group:

| Illustrative status | Interpretation |
| --- | --- |
| `PLANNED` | Memberships to revoke have been identified |
| `SENT` | Request dispatched to API/connector |
| `APPLIED` | Target system reported the operation was applied |
| `VERIFIED` | Read back and verified membership/permissions within scope |
| `RETRY_PENDING` | Requires retry due to transient failure |
| `MANUAL_ACTION_REQUIRED` | Cannot automate; requires owner intervention |
| `BLOCKED` | Missing execution data/permissions or conflict requiring resolution |

Never auto-transition `SENT` to `VERIFIED` without evidence from the target system.

## 11. Verifying Revocation and Preventing Residual Access

After removing group memberships, verify across three levels.

### 11.1. Level 1 — Membership

- Account is **no longer a direct member** of removed groups.
- Dynamic groups have recalculated against the new state.
- No indirect membership path continues granting prohibited permissions.
- If the application syncs groups, target membership lists match the new state.

### 11.2. Level 2 — Entitlement

- Roles or policies granted by those groups no longer apply.
- No **direct grant** preserves equivalent permissions.
- Privileged rights, delegations, or time-bound exceptions are handled.
- ABAC-evaluated application permissions no longer satisfy conditions once identity status is Leaver.

### 11.3. Level 3 — Actual Access

- New login paths are blocked per policy.
- Sessions/refresh tokens/access tokens or independent credentials are revoked or controlled per system capabilities.
- VPN, SSH, local apps, privileged accounts, and API integrations have been reviewed.
- Results are verified via state readback or authorized checks—never arbitrarily logging in with an offboarded user's credentials to test access.

| Verification level | What it confirms | What it does **not** prove by itself |
| --- | --- | --- |
| IdP membership removal succeeded | One group relationship in IdP changed | Target app synced, tokens invalidated |
| SCIM returned success | Provider accepted/applied action per contract | All local roles and direct grants are revoked |
| Application membership readback | Target group membership is accurate | No non-group permissions remain |
| Entitlement and session reconciliation | Broader actual access scope is controlled | Unintegrated or unobservable systems are also safe |

**A Leaver cannot be marked complete while a critical access path remains unverified**, unless the workflow explicitly records out-of-automation scope, accountable owners, and approved compensating controls.

## 12. Practical Example: Revoking Groups for a Departing Employee

Suppose employee **Minh** has ID `W-1042`, IdP account `user-1042`, and works in Finance. Prior to departure, Minh belongs to:

| Group / permission | Provisioning source | Impact |
| --- | --- | --- |
| `employees` | Default employee group | Internal portal access |
| `finance-readers` | Department-based RBAC | View financial reports |
| `report-exporters` | Approved exception permission | Export reports |
| `project-p7-members` | Project group | View P7 documents |
| `production-support` | Temporary privileged membership | Access production support tools |

HRIS confirms the effective departure date. IAM resolves the exact account, identifies memberships, and starts offboarding.

**Phase 1 — Lock access:** per policy, IAM disables the IdP account, handles active privileged sessions, and prevents new login sessions.

**Phase 2 — Remove groups:** IAM removes Minh from disallowed static groups; Leaver status causes dynamic group `employees` membership to recalculate if dynamic rules are configured. SCIM-synced groups are updated in target apps.

**Phase 3 — Inspect non-group permissions:** an admin discovers the reporting app still has an `exporter` permission granted **directly** to Minh's account. Because it is not a group membership, IAM must revoke that grant separately.

**Phase 4 — Verify sessions/tokens:** an app previously issued an access token with an independent lifetime. IAM applies supported revocation, disabling, or access restriction mechanisms, documenting any tokens that cannot be terminated immediately.

**Phase 5 — Reconcile:** target systems confirm post-change memberships and permissions. One SaaS app hits an API error and retains `project-p7-members`; the workflow sets `RETRY_PENDING`, opens an alert, and transitions to `VERIFIED` only after successful reconciliation.

This scenario shows that **removing members from IdP groups is vital**, but does not replace handling direct grants, tokens, and target systems.

### 12.1. What If Minh Still Holds Another Contract?

Suppose Minh leaves Project P7 while keeping an active contract on Project P9. This may be an **assignment termination** rather than a full-identity Leaver. IAM must verify the source of truth and revoke only P7 permissions if foundational permissions remain justified. Never wipe every group on a single project-end event.

## 13. Exceptions and Difficult Edge Cases

### 13.1. User Is Still a Group Owner

An account may be a **manager or owner** of a group. During Leaver, beyond removing membership, transfer ownership to an approved successor if the group still serves business needs. Never delete a shared group just because its owner left.

### 13.2. Groups Granting Permissions to Service Accounts

If a group contains active service accounts, bots, or workload identities, do not automatically remove them when the human group manager leaves. **Transfer ownership**, review entitlements, control credentials, and prevent unnecessary service disruptions.

Conversely, if the workload itself is decommissioned, the service account lifecycle may require group removal and credential revocation based on a separate authoritative source such as a service catalog or CMDB.

### 13.3. Federated Guest / Partner Accounts

A partner may use a **federated identity** from an external IdP. The resource-owning organization must revoke memberships and permissions in **its own systems**, even though the partner IdP still authenticates that account. Inspect guest accounts, tenant groups, shared resource access, and app sessions.

### 13.4. Groups Shared Across Multiple Roles

One group might grant access for both Sales and Finance staff. If a person ends one assignment while keeping another valid one, removing the group immediately might break still-needed access. Compute the **set of remaining valid bases** before removal.

### 13.5. Sync Errors or Re-Added Memberships

After removal, a connector or dynamic rule might re-add the account. Inspect source data, group policies, membership-management systems, and related sync jobs; simply retrying deletion can loop without fixing the root cause.

### 13.6. HR Event Canceled or Modified

If a departure notice is canceled, IAM must re-read authoritative state and run an approved reactivation workflow. **Do not automatically re-add all historical groups**, because permissions and approvals may have changed; recompute desired access from current roles and active policies.

## 14. Auditing and Revocation Evidence

For each processed membership, logs should explain: **who was removed, from which group, why, when, which system executed it, and who verified the outcome**.

| Data | Meaning |
| --- | --- |
| `identity_id`, `worker_id` | Links to authoritative identity |
| `leaver_event_id`, `source_system` | Traces source event and termination type |
| `effective_at` | Timestamp when relationship became invalid |
| `target_account_id`, `target_tenant` | Identifies exact account at target |
| `group_id`, `membership_source` | Group and source managing membership |
| `revocation_reason`, `policy_version` | Basis and revocation policy |
| `operation_id`, `attempted_at` | Tracks operation and retries |
| `execution_result`, `observed_state` | Distinguishes command sent from actual state |
| `verified_at`, `verifier` | Timestamp and verifying system/person |
| `exception_id`, `owner`, `due_at` | Tracks incomplete revocations |

Illustrative audit record **containing no real credentials**:

```json
{
  "event_id": "leaver-2026-0031",
  "identity_id": "identity-1042",
  "target_system": "finance-saas",
  "target_account_id": "user-1042",
  "group_id": "finance-readers-001",
  "operation": "REMOVE_GROUP_MEMBERSHIP",
  "state": "VERIFIED",
  "source": "HRIS-PRIMARY",
  "policy_version": "OFFBOARDING-V3",
  "executed_at": "2026-11-23T08:22:00Z",
  "verified_at": "2026-11-23T08:23:10Z",
  "observed_member": false
}
```

Logs need only metadata and audit-sufficient references; avoid storing passwords, access tokens, refresh tokens, or unnecessary sensitive HR data.

### 14.1. Tracking Metrics

- **Group revocation latency:** time from Leaver effective timestamp until membership is verified revoked.
- **Unverified membership count:** memberships requested for removal but not yet reconciled.
- **Residual entitlement count:** permissions still effective after relevant groups were removed.
- **Provisioning failure rate:** percentage of group-removal requests failing or needing manual handling.
- **Dynamic group re-add rate:** dynamic groups or syncs that accidentally re-added users.
- **Critical-group SLA compliance:** SLA adherence for revoking privileged groups.
- **Application coverage:** percentage of applications whose memberships can be reliably observed and revoked.

Specific SLAs depend on policy and risk; no single default revocation window suits all organizations.

## 15. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Deleting the group when one employee leaves | Disrupts access for all other members | Remove only membership by user ID |
| Only disabling IdP and skipping groups | Old memberships persist and can re-grant access upon reactivation | Revoke and reconcile groups/entitlements |
| Removing only static groups | Dynamic or nested groups still grant access | Inspect rules, attributes, and effective access |
| Removing groups only in the IdP | SaaS apps with local roles or internal groups keep access | Read back apps and revoke local grants |
| Trusting API response as complete | Async sync or app errors go undetected | Separate APPLIED from VERIFIED |
| Ignoring old sessions/tokens | Removed group member keeps using prior session | Revoke sessions and credentials per system capabilities |
| Removing all groups when one assignment ends | Loses valid permissions from another assignment | Evaluate overall active relationships |
| Finding users by email | Wrong account affected when email changes/collides | Use durable identity IDs and target account IDs |
| Missing replay/stale-event protection | Wrongly removes access after HR cancels/updates event | Check version, effective time, and current state |
| Neglecting group owners | Active group lacks accountable owner | Hand over approved ownership |
| Skipping error handling and periodic reconciliation | Residual access persists undetected | Retry, alert, and reconcile regularly |

## 16. Essential Test Scenarios

| Scenario | Expected result |
| --- | --- |
| User in static group with valid Leaver | Only that user removed from that group; other members preserved |
| User already absent from group on retry | Desired state achieved without business errors or extra changes |
| User in dynamic group keyed on `status=ACTIVE` | Source updated and membership verified recalculated |
| Group grants access via nested groups | No inherited prohibited access paths remain |
| User has two membership paths to same permission | Target group removed while remaining path is still detected |
| App has directly assigned roles alongside groups | Direct roles revoked if no valid basis remains |
| SCIM returns success but app still reports membership | Not marked VERIFIED; opens reconciliation/failure |
| App lacks SCIM support | Routed to manual workflow with owner and verification |
| Token carries stale group claims | Appropriate session/token controls applied and unresolved risk recorded |
| One contract ends while another remains valid | Only permissions lacking valid basis are revoked |
| HR cancels Leaver event | State re-evaluated; does not auto-restore all old groups |
| Partner-IdP contractor expires | Guest/local groups on enterprise resources revoked |
| Group has departing owner | Ownership transferred; shared group not deleted |
| Service account also in group | Still-valid workloads remain unaffected |
| Connector re-adds membership post-removal | Faulty policy/source detected and process fixed |
| Target app unreachable for verification | Status remains exception; full completion not declared |

## 17. Principles to Remember

**Group revocation is a key part of the Leaver lifecycle, but the ultimate goal is revoking actual access.** When designing and operating it, maintain these principles:

1. **Right identity and right source:** process only authoritative Leaver events using durable identity IDs and target account IDs.
2. **Remove memberships, preserve shared groups:** never delete group structures or other users' access.
3. **Understand how every group works:** static, dynamic, nested, SaaS-local, and SCIM-managed groups behave differently.
4. **Compute access from current valid bases:** evaluate remaining active contracts/assignments before revoking.
5. **Coordinate IdP, SSO, SCIM, RBAC/ABAC, and target apps:** changing groups in one place does not prove others updated.
6. **Handle sessions, tokens, and non-group grants:** never let access persist via local accounts, direct roles, or independent credentials.
7. **Execute safely and idempotently:** handle duplicate events, API errors, and dynamic-rule re-additions.
8. **Read back state and keep evidence:** mark `VERIFIED` only once memberships/permissions are confirmed within control scope.
9. **Manage exceptions and owners:** transfer ownership of groups, service accounts, and ongoing work when owners depart.
10. **Monitor residual access:** reconcile periodically to catch drift even after Leaver workflows have run.

When executed with verification, group revocation reduces the risk that departed individuals retain access through stale groups while providing reliable evidence for **offboarding and IAM audits**.
