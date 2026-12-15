# What is Least Privilege in IAM Identity Lifecycle Management?

**Least privilege** (*principle of least privilege*) is a security principle requiring that **each principal receive only the permissions truly necessary to complete a legitimate job, on the right resources, within the right scope, and for the required duration**. A principal can be an employee, partner, administrator, service account, or automated workload.

For example, a support agent who only needs to read assigned tickets should not have permission to view all customer records, delete databases, or administer accounts. A job that only needs to download reports from an API should not use an access token with `admin` privileges. Least privilege does not mean **forbidding everything**, but rather **designing permissions that are just enough for the job to be performed safely and under control**.

In **Identity and Access Management (IAM)**, least privilege must be maintained throughout **Joiner–Mover–Leaver (JML)**: granting initial permissions according to duties, reducing or replacing permissions when roles change, and revoking them when the relationship ends. To achieve this, organizations need to combine **IdP, SSO, SCIM/connectors, RBAC/ABAC, service account governance, auditing, and reconciliation of actual permissions**.

## 1. Why is least privilege important?

The more permissions an account holds, the greater the impact of a compromised account or an accidental operation. An account that can only read documents of one project has a very different impact from an account that can delete production data, create administrators, or access every tenant.

| Without least privilege | Risk | When properly applied |
| --- | --- | --- |
| Every employee has data export permissions | Widespread data leakage | Export is granted only to roles and data that require it |
| Mover employees retain old roles | Privilege accumulation | Recompute and remove permissions that no longer have justification |
| All service accounts use admin permissions | Privilege propagation if a secret is exposed | Partition scopes by workload and resource |
| Emergency privileges persist permanently | Abuse of special privileges | Time-bound, approved, and monitored privileges |
| Departed users still have active SaaS sessions | Residual access after Leaver | Block sessions, tokens, and entitlements at the target |
| Shared role across multiple partners | Cross-tenant access | Isolate tenants, contracts, and projects using ABAC |

Least privilege reduces the **attack surface** and **blast radius**: an attacker who obtains a credential cannot automatically perform every action.

However, granting minimal permissions alone does not guarantee security. Systems still require strong authentication, patching, data protection, authorization checks, and monitoring for anomalous activity.

## 2. Along which dimensions is least privilege "least"?

A valid permission should be constrained at least along:

1. **Principal:** who or which workload is granted the permission?
2. **Action:** read, create, update, approve, export, or delete?
3. **Resource:** which project, database table, folder, API, or tenant?
4. **Context:** production or staging environment, which device and session?
5. **Time:** from when, until when, and is re-authentication required?
6. **Purpose and relationship:** which job, contract, or responsibility serves as justification?
7. **Enforcement path:** through which role, group, ACL, token, or API key is the permission applied?

For example, `orders:read` may be a valid OAuth scope, but **not sufficient** if the API does not restrict orders by owner or tenant. Conversely, checking only the same tenant is not enough to allow a `delete` operation when the user only needs to read.

## 3. Distinguishing least privilege from closely related principles

| Principle | Content | Relationship to least privilege |
| --- | --- | --- |
| **Need to know** | View only information that is needed to know | Focuses on data; is a specific application |
| **Deny by default** | Deny unless there is a valid basis to permit | Enforcement mechanism protecting least privilege |
| **Separation of Duties (SoD)** | Separate conflicting duties | Prevents dangerous permission combinations even when each permission is justified |
| **Just-in-Time (JIT)** | Activate permissions only when needed, for a short duration | Reduces the lifetime of privileges |
| **Zero Trust** | Do not implicitly trust by network location | Combines continuous verification and least privilege |
| **Defense in depth** | Multiple independent layers of protection | Least privilege is one important layer |

For example, one person might genuinely need both invoice creation and invoice approval permissions in two different duties, yet an **SoD** policy can still forbid them from self-approving an invoice they created. Therefore, least privilege and SoD must be evaluated together, not as replacements for each other.

## 4. Least privilege across authorization models

**RBAC (Role-Based Access Control)** bundles permissions into roles assigned by responsibility. A sound role requires a just-enough permission set, a clear owner, and reviewability.

**ABAC (Attribute-Based Access Control)** restricts permissions based on attributes of the principal, resource, action, and environment. It avoids creating countless roles for each project, tenant, or region.

**PBAC (Policy-Based Access Control)** organizes allow/deny rules into policies that can be governed, tested, and enforced consistently.

**ACLs or direct permissions** may still be needed for a specific resource, but must be included in audits because they are easily missed when checking only central groups.

Example pseudocode policy combining RBAC and ABAC:

```text
PERMIT read_customer_ticket IF
    subject.lifecycle_status == "active"
    AND "support-reader" IN subject.effective_roles
    AND subject.tenant_id == resource.tenant_id
    AND resource.assigned_team IN subject.authorized_teams
ELSE DENY
```

This is not the syntax of a specific IAM product. Information about roles, tenants, groups, and JML status must be verified from a trusted source, not accepted directly from fields submitted by the user.

## 5. Least privilege is not just assigning roles

```mermaid
flowchart TD
    A[HRIS / contracts / workload registry] --> B[IAM/IGA determines required permissions]
    B --> C[RBAC/ABAC policy + approvals]
    C --> D[Provision via AD/IdP/SCIM/connector]
    D --> E[Actual entitlements at application/API]
    E --> F[PEP checks action and resource]
    F --> G{Permission within scope?}
    G -->|Yes| H[Allow operation and log audit]
    G -->|No| I[Deny and log audit]
    E --> J[Reconciliation and access review]
    J --> B
```

**Assigning the right role in IAM without updating it at the application** can leave users under-privileged. Conversely, removing an IdP group while the application still retains a local role can allow a Mover or Leaver to continue accessing the system.

Therefore, **effective entitlements** must be observed where resources are actually protected, rather than trusting only the intended state of a workflow.

## 6. Determining the required permission set

Before granting a permission, answer:

- Which task requires this permission?
- Does the principal need to **view**, **edit**, **approve**, or **administer**?
- Is the data scope one record, one project, one tenant, or the entire system?
- Can the permission be granted via a less privileged role?
- Is approval from the data owner/application owner required?
- When does the permission start and end?
- Does a separation of duties conflict occur with existing roles?
- Are there alternative access paths via nested groups, secondary accounts, or tokens?

Example in a CRM system:

| Business need | Permissions to consider | Permissions that should not be granted by default |
| --- | --- | --- |
| Handle assigned tickets | `ticket.read`, `ticket.comment` within team | `crm.admin`, `customer.export_all` |
| Manage on-call schedule | `schedule.update` for assigned group | Manage all company-wide accounts |
| Approve discounts | `discount.approve` within limit | Modify limit configuration |
| View summary reports | `report.read` for valid dataset | Retrieve unnecessary PII fields |

Permissions must match **actual job duties**, not merely job titles. Two people with the same job title may have different projects and responsibilities.

## 7. Joiner: grant the minimum without under-provisioning

Joiner is the starting point of the permission lifecycle. A new hire needs enough permissions to perform their job without receiving privileges beyond their duties.

Sample workflow:

1. HRIS or the engagement source confirms identity, department, manager, and effective date.
2. IAM verifies and links the right identity to the target account.
3. RBAC calculates minimal **birthright access** for the position.
4. ABAC restricts tenant, project, data region, and time.
5. Sensitive permissions go through owners and separate approvals.
6. SCIM/connectors create the account and synchronize roles/groups as supported.
7. IdP/SSO and MFA ensure sign-in matches the risk level.
8. IAM reads back permissions at the application, tests Permit/Deny, and logs audit records.

**Preparing an account before the start date does not mean allowing use before the start time.** If the effective date has not arrived, the application must enforce the corresponding status and policy.

Granting so few permissions that work is blocked often drives users to share accounts or use unmanaged credentials. Therefore, least privilege means **just enough with a clear mechanism to request additions**, not denying every legitimate need.

## 8. Mover: remove old permissions, not just add new ones

Mover occurs when an employee changes department, project, job role, or scope of responsibility. A typical risk is **privilege accumulation**: new permissions are added while old permissions are not removed.

| Before Mover | Desired after Mover | Drift to detect |
| --- | --- | --- |
| `invoice-approver` | `analytics-reader` | ERP still retains invoice approval role |
| Project A permissions | Project B permissions | Residual Project A ACLs |
| Infrastructure admin permissions | Non-admin role | Secondary admin token or account still active |
| Region-wide scope | Single-branch scope | API continues accepting old scope |

A proper workflow must recompute **desired entitlements**, compare them against **observed entitlements**, and handle both under-provisioning and over-provisioning.

When a handover is needed, exception permissions may be maintained **with a time limit, owner, reason, and monitoring**. Do not let handover exceptions become permanent permissions that are never re-evaluated.

## 9. Leaver: least privilege becomes zero remaining work access

When an employment/contract relationship ends, the departed person's business permission set must generally be revoked per policy. However, **disabling the account at the IdP does not guarantee that all sessions and tokens have been invalidated**.

| Access path | Leaver action | Evidence |
| --- | --- | --- |
| IdP/directory account | Disable and prevent new authentication | Cannot sign in again |
| SaaS/application | SCIM/connector/API deprovision account and roles | Account/entitlement readback |
| Session/SSO | Revoke or block sessions at the application | Old session cannot exercise permissions |
| Access/refresh token | Revoke where supported; control TTL and state | API denies access violating policy |
| Local ACL/group | Remove direct permissions and nested groups | No effective permissions remain |
| API key/secondary credential | Revoke or rotate if associated | No independent access path remains |

A self-contained JWT may still be accepted by an API until expiration if there is no current-state check or corresponding revocation mechanism. **Leaver is complete from an access perspective only when the relevant access paths have been handled and verified**.

Retaining a user record for audit purposes does not mean retaining sign-in rights or resource access permissions.

## 10. How do IdP, SSO, and SCIM serve least privilege?

| Component | Contribution | Limitation |
| --- | --- | --- |
| **IdP** | Authentication, MFA, partial management of account/group state | Does not autonomously decide all application permissions |
| **SSO/OIDC/SAML** | Federates authentication between IdP and RP/SP | Does not automatically revoke all app sessions |
| **SCIM** | Create/update/disable users and groups | Not an API authorization enforcement protocol |
| **RBAC** | Bundles permissions into job roles | Overly broad roles cause overprivilege |
| **ABAC/PBAC** | Restricts access by resource/context/policy | Requires trusted attribute sources and PEP |
| **IGA/JML** | Approvals and granting/removing permissions by relationship | Requires readback to prove the target applied changes |
| **Audit/reconciliation** | Tracks changes and residual permissions | Does not replace blocking requests |

An **OIDC ID token** proves authentication information to the RP; an **access token** is intended for the resource server with appropriate audience/scope. APIs must not accept ID tokens as arbitrary access credentials. OAuth scopes are one layer of restriction, but **do not replace per-resource permission checks**.

## 11. Least privilege for service accounts and workloads

Workloads typically run continuously or on a schedule and rarely have interactive human authentication. Therefore, overly powerful or long-lived credentials can create major risk.

Required controls:

- **Dedicated identity per workload or clearly bounded workload group**, avoiding shared admin accounts.
- **Minimal API scopes**: read-only if only reading; a single bucket, queue, namespace, or database schema when sufficient.
- **Short-lived credentials/managed identities** whenever possible; manage secrets and rotation.
- **Bind audience, issuer, and environment** so staging tokens cannot call production APIs.
- **Do not use employee tokens** as long-lived job credentials.
- **Clear owner** and handover process when the workload maintainer experiences Mover/Leaver.
- **Audit by service identity** and separate it from human administrative actions.

For example, a reporting job needs `reports.read` on aggregated data. Do not grant `database.owner` or table-drop permissions to "avoid permission errors." If minimal permissions are insufficient, identify the specific missing operation and update policy in a controlled way.

**A service account is not automatically deleted when the engineer who created it leaves.** Dependencies must be checked, ownership transferred, personal access to secrets/CI-CD revoked, and workload permissions adjusted to ongoing operational needs.

## 12. Privileged accounts and Just-in-Time Access

Permissions to administer systems, create accounts, change policies, or access sensitive data require tighter controls than standard permissions.

**Privileged Access Management (PAM)** and **Just-in-Time (JIT)** allow eligible users to activate privileges for a bounded time, with justification/approval and auditing.

Illustrative flow:

```mermaid
flowchart TD
    A[User requests privileged access] --> B[Check eligibility and SoD]
    B --> C{Valid approval?}
    C -->|No| D[Deny, log audit]
    C -->|Yes| E[Step-up MFA if required]
    E --> F[Activate role with limited scope and duration]
    F --> G[Perform work, log audit]
    G --> H[Expired / completed]
    H --> I[Revoke role and related sessions/tokens]
    I --> J[Readback and verify effective permissions]
```

**MFA does not automatically grant privileges.** Someone who authenticates very strongly still needs justification and approval to use the `production-admin` role.

JIT duration must be enforced at the target system or via an appropriate session/token control mechanism. **Deleting a permission only in the IAM UI while the API still accepts an old session** does not satisfy time-bound least privilege.

## 13. Separation of Duties and least privilege

**Separation of Duties (SoD)** restricts a principal from holding conflicting permission sets, such as both creating and approving the same payment.

- **Static SoD:** prohibits assigning two conflicting roles simultaneously.
- **Dynamic SoD:** restricts activating conflicting roles simultaneously in context per policy.
- **Transaction-level SoD:** prohibits self-approving a resource one created.

One person may be assigned multiple legitimate responsibilities, yet the organization still needs to separate critical control steps. If an emergency exception occurs, independent approval, time limits, monitoring, and post-event reconciliation are required.

## 14. Least privilege in multi-tenant and partner systems

A B2B partner who signs in successfully via their own IdP must still not automatically have permissions over all data of the providing enterprise.

Example policy:

```text
PERMIT read_order IF
    subject.lifecycle_status == "active"
    AND subject.partner_id == resource.partner_id
    AND resource.contract_id IN subject.active_contracts
    AND "partner-order-reader" IN subject.effective_roles
ELSE DENY
```

This is pseudocode. The `partner_id` and `contract_id` fields must come from verified sources and server-side resource data. **Do not use IPs, emails, or uncontrolled group claims as sole proof of tenant and permissions.**

When a contract expires, the application owner must proactively revoke B2B permissions, even if the partner's IdP still allows the user to sign in.

## 15. Common implementation risks

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Using the `admin` role to fix permission errors | Increases blast radius | Identify the actually needed permission |
| Assigning roles by department without checking resources | Over-scoped access | Combine RBAC with ABAC |
| Hiding action buttons only in the UI | APIs can still be called unauthorized | Enforcement at backend |
| Relying solely on OAuth scopes | Object-level BOLA/IDOR | Check owner/tenant/resource |
| Old permissions after Mover not revoked | Privilege creep | Recompute and reconcile |
| Disabling only IdP on Leaver | Residual app sessions/roles | Revoke at RP/API and verify |
| Nested groups not inspected | Missed effective permissions | Compute effective permissions |
| Long-lived tokens/secrets | Exposed credentials remain usable | Short TTL, rotation, revoke when feasible |
| JIT permissions do not expire in the app | Privileges become permanent | Enforce expiry and readback |
| Unclear entitlement owner | Nobody reviews | Add role/application owners |

A common mistake is applying least privilege **only at grant time**. This principle must be maintained continuously because duties, resources, employment relationships, and risk levels all change.

## 16. Object-level authorization: preventing BOLA/IDOR

Suppose an API:

```http
GET /api/customer-tickets/T-1002
Authorization: Bearer <access-token>
```

Checking that the token has the `tickets:read` scope is necessary but insufficient. The API must also ask: **Does T-1002 belong to the subject's tenant, project, and assigned scope?**

If a user changes the ID from `T-1002` to `T-1003` and the API returns another department's ticket, the application may suffer from **Broken Object Level Authorization (BOLA/IDOR)**.

Prevention:

1. Validate the access token's issuer, audience, and required conditions.
2. Resolve the subject from a trusted source.
3. Load resource owner/tenant attributes from the server.
4. Evaluate the `read` action against that exact resource.
5. Deny if required permissions or attributes are missing.
6. Apply the same checks to list queries, exports, and sensitive field updates.

**Minimal roles without resource checks can still cause major data leaks.** Checks must happen at the enforcement point on every request, not only on a preceding UI page.

## 17. Account reconciliation and access review

Least privilege requires evidence from the systems that store and enforce permissions.

```text
desired_entitlements =
    valid permissions per JML + roles + approvals + unexpired exceptions

observed_entitlements =
    roles + groups + ACLs + local permissions observed at target system

missing = desired_entitlements - observed_entitlements
excess  = observed_entitlements - desired_entitlements
```

This is a logical model. In practice, implementations must account for inherited roles, nested groups, direct permissions, secondary accounts, sessions, and tokens. `excess` cases may be truly excess permissions or valid unrecorded exceptions; an investigation and approval process is required.

Closed-loop workflow:

1. Receive a JML event or access review cycle.
2. Compute desired state from authoritative sources.
3. Read observed state at IdP/AD and each application.
4. Classify missing permissions, excess permissions, and exceptions.
5. Execute controlled provisioning/deprovisioning.
6. Read back state and test Permit/Deny actions.
7. Store audit logs and raise alerts if sensitive permissions remain active.

**Do not conclude success just because a connector returns HTTP 200.** The application may still retain local roles or old sessions; actual permission state must be verified.

## 18. Measuring effectiveness and auditing

Useful metrics:

- **Excess entitlement count:** number of observed permissions outside desired state.
- **Privileged account coverage:** percentage of privileged accounts with an owner, MFA, and governance policy.
- **Mover residual access:** number of old-role permissions not yet revoked.
- **Leaver time to deny:** time from termination event until actual access is denied.
- **JIT privilege duration:** duration for which privileges are active.
- **Orphaned identity/entitlement rate:** accounts or permissions without a valid principal/owner.
- **Access review completion:** percentage of permissions certified or revoked on time.
- **Cross-tenant negative test coverage:** test coverage of wrong-tenant access attempts.
- **Service-account scope violations:** workloads granted permissions beyond need.

Audits must record stable identity, target account, permission/role, approval source, owner, timestamp, target system, and readback evidence. **Do not include passwords, OTP codes, tokens, cookies, private keys, or raw secrets in logs.**

A small number of excess permissions does not mean low risk if a single excess permission is `production-admin`. Prioritization must be based on **sensitivity, blast radius, and exploitability**.

## 19. Least privilege checklist

| Question | Expectation |
| --- | --- |
| Does the account have a valid identity or owner? | Yes, including workloads |
| Is the permission tied to a specific task? | Has justification and owner |
| Does the role include admin rights beyond need? | No |
| Does the API check both action and object? | Yes, at the backend |
| Are tenant/project/contract boundaries enforced? | Yes, via appropriate ABAC/policy |
| Do sensitive permissions have approval and expiration dates? | Yes |
| Did Mover remove old roles? | Yes, with readback |
| Did Leaver block sessions/tokens and local permissions? | Yes, per capability and policy |
| Do service accounts have scope, owner, and credential lifecycle? | Yes |
| Does reconciliation detect residual entitlements? | Yes, with a remediation process |

## 20. Self-check questions

**Scenario A:** A developer needs to read production logs but is granted `production-admin` because it is faster. Does this follow least privilege? **No.** Scoped log-read permissions and proper approval are needed.

**Scenario B:** An employee transfers from Finance to Support but keeps invoice approval permissions. What is wrong? **Privilege accumulation after Mover**; old roles must be revoked and ERP reconciled.

**Scenario C:** IdP has disabled a Leaver, but a CRM cookie can still access data. Is least privilege satisfied? **No.** Sessions and entitlements at the CRM/API must be handled.

**Scenario D:** An access token has `orders:read`, so the API allows reading all orders. Is this safe? **No.** Owner/tenant checks per order are required.

**Scenario E:** A backup job only needs to write to one bucket but has permission to delete all buckets. How to fix? **Restrict permissions by action/resource and workload identity.**

**Scenario F:** A JIT admin role has expired, yet an old administrative session still works. What must be done? **Ensure expiration is enforced at API/session/token**, then read back and test denial.

## Key Takeaways

**Least privilege** means **granting the exact permissions needed, for the right resources, at the right time, and revoking them as soon as justification ends**. Sustaining it requires combining **RBAC/ABAC/PBAC, SoD, JIT/PAM, IdP/SSO, SCIM, service account governance, access reviews, and reconciliation**. In **IAM Joiner–Mover–Leaver**, do not look only at permissions recorded in the management system; **verify effective permissions at applications, sessions, and APIs** to reduce excess privileges and residual access.
