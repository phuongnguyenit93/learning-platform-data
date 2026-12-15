# Least privilege

## 1. What is the principle of least privilege?

**Least privilege** requires that every subject be granted only the permissions necessary to perform authorized tasks, on the right resources, under the right conditions, and for an appropriate duration.

A subject can be a user, administrator, application, service account, background job, or deployment pipeline. Permissions must be evaluated by actual actions and real-world impact, not merely by role name.

For example, a job that generates revenue reports needs to read aggregated data for tenant An and write report files to a designated storage area. That does not mean it needs permission to:

- Read all employee records across every tenant.
- Modify or delete invoices.
- Assign roles to users.
- Create administrative credentials.
- Change access policies on the data store.

Permissions broader than needed increase impact if a credential is leaked, code has a bug, or an operational action is mistaken. Least privilege reduces the blast radius, though it does not replace authentication, credential protection, input validation, or monitoring.

"Least" must be grounded in legitimate tasks and defined operational capabilities. Arbitrarily stripping permissions to the point where business work cannot be completed is not good design; granting admin rights to avoid analyzing requirements does not satisfy this principle either.

## 2. Analyzing permissions across multiple dimensions

A grant should be able to answer the following questions:

| Dimension | Question | Example |
|---|---|---|
| Subject | Who or which workload receives the permission? | `svc-report-generator` |
| Action | Which operation is allowed? | Read aggregated data |
| Resource | On which object or scope? | Reports of tenant An |
| Data | Which fields or detail level may be viewed? | Total revenue, no personal data |
| Condition | What conditions must remain true? | Tenant is active, grant is not revoked |
| Time | When is the permission valid and until when? | During execution of an approved task |
| Delegation | Can it grant onward or act on behalf of others? | Cannot assign roles to other subjects |
| Environment | Which system does it apply to? | Production of the specific application |

Simply writing "read permission" still leaves unclear which data may be read, which tenant it belongs to, or whether bulk export is permitted. Read access to all sensitive data can have severe impact even without the ability to modify records.

Similarly, "application operator" permission does not automatically include editing IAM policies, reading secrets, or changing workload identities. Those capabilities must be evaluated separately.

## 3. Distinguishing least privilege from related controls

| Control | Objective | Relationship to least privilege |
|---|---|---|
| Authentication | Verify the subject | Identifies who is using permissions, does not determine whether permissions are too broad |
| MFA | Increase authentication assurance | Reduces some account takeover risks, does not narrow granted permissions |
| Default deny | Deny when no valid allow basis exists | A useful foundation, but an allow grant can still be too broad |
| Need-to-know | Restrict information access by job need | Complements the data-scope dimension |
| Separation of duties | Separate conflicting duties | Prevents one subject from completing an entire sensitive chain alone |
| Just-in-time access | Activate permissions only when needed | Reduces the lifetime of privileges |
| Audit | Record actions and permission changes | Provides evidence for review and investigation |

An `ADMIN` account protected by MFA still holds `ADMIN` permissions. Comprehensive logging also cannot stop an over-privileged action if policy still allows it.

Default deny must be applied at the right action and resource boundaries. A deny-by-default policy paired with a grant of "all actions on all resources" for the entire staff group still grants overly broad permissions.

## 4. Defining needs before creating roles

You can start by describing the job rather than picking an existing role with a similar-sounding name.

Example for a support agent:

```text
Job: check processing status of customer requests.
Needs: view request ID, status, and processing history within assigned scope.
Does not implicitly need: read secrets, export all records, change billing,
                          grant permissions, or access all tenants.
```

A process for determining permissions:

1. List the legitimate tasks of the position or workload.
2. Map each task to specific business actions.
3. Identify the required set of resources and data.
4. Define conditions and expiration.
5. Inspect onward delegation or indirect access capabilities.
6. Document the permission owner and justification for the grant.
7. Verify legitimate tasks work while out-of-scope actions are blocked.

Avoid copying all permissions from someone currently in the same position without review. That person may have accumulated permissions from previous projects or retained an exception whose purpose has ended.

Infrequent operational permissions, such as incident recovery or end-of-period processing, still need to be modeled. They can be separated into temporary permissions or conditional privileged workflows rather than granted permanently to everyone.

## 5. Designing sufficiently narrow roles and policies

### 5.1. Roles describe responsibilities

A role like `REPORT_VIEWER` can group permissions for viewing reports. A role name is just a label; the actual underlying permissions must be inspected.

For example:

| Illustrative role | Reasonable permissions under chosen model | Permissions to separate |
|---|---|---|
| REPORT_VIEWER | View assigned reports | Delete source data |
| REPORT_OPERATOR | Regenerate reports within allowed scope | Grant administrative roles |
| TENANT_MEMBER_MANAGER | Manage certain tenant memberships | Self-grant permissions above delegated scope |
| DEPLOY_OPERATOR | Deploy approved releases | Modify all foundational identity policies |

There is no need to create a separate role for every resource combination if conditions can be expressed clearly via policy. For instance, a role grants the read action while a policy restricts resources by tenant and project group.

### 5.2. RBAC and ABAC can be combined

RBAC helps group permissions by role. ABAC adds conditions based on attributes of the subject, resource, and context.

A conceptual rule:

```text
Allow document.read when:
    subject has a role supporting document reading
    AND membership in target tenant is ACTIVE
    AND document.tenant_id matches target tenant
    AND subject belongs to a group permitted to read the document
    AND other protective conditions of the document are met
```

Roles are not a shortcut to bypass tenant or resource attributes. Attributes must also come from authoritative sources; do not trust client-asserted `department=Finance` or `tenant_id`.

### 5.3. Limiting wildcards and overly broad permissions

Grants with "all resources", "all actions", or general administrative roles must be analyzed carefully because they can encompass new actions added to the system later.

If a wildcard is necessary within a defined scope, its effective expansion, permitted subjects, and accompanying controls must be understood. Do not treat a naming prefix or naming convention as a security boundary if the enforcement point does not check it.

Sufficiently specific permissions also make approvals and audits meaningful: "read aggregated reports for tenant An" is easier to evaluate than "application permission".

## 6. Evaluating effective permissions, not just visible grants

A subject can receive permissions through multiple paths:

- Direct assignment.
- Role within a tenant.
- Groups and nested groups.
- Inherited roles.
- Policies attached to resources.
- Sessions or temporary grants.
- Impersonation or acting-on-behalf mechanisms.
- Permission to modify code, configuration, or credentials of a more powerful workload.

Removing a direct role does not guarantee losing permission if another group still grants equivalent access. A role named "read-only" is not necessarily low-privilege either if it allows reading secrets that can access other systems.

A conceptual formula can be used:

```text
effective permissions =
    result of combining all permission grant sources
    with the system's restrictions, conditions, and deny rules
```

This is not simple addition or a universal precedence order across all IAM products. You must understand the exact policy-combining mechanism of the system in use; do not assume every type of `DENY` or restriction has the same effect.

### 6.1. Indirect permissions

Consider an illustrative chain:

```text
Modify job configuration
        |
        v
Change behavior of job running with a powerful service account
        |
        v
Impact resources beyond the modifier's need
```

Looking only at a configuration-edit permission can underestimate actual privilege. You must inspect permissions to alter the execution environment, use workload identities, read credentials, mint tokens, or edit policies.

The goal is to identify potential privilege paths in the architecture, then restrict them through appropriate administrative permissions, approvals, and isolation. Do not merely count permissions inside a role.

### 6.2. Tenant and environment scope

A person may be `ADMIN` in tenant An and `VIEWER` in tenant Binh. Permissions must be bound to each relationship, not aggregated as a global `ADMIN` attribute on the user.

Development, staging, and production must also be treated as separate scopes. Development credentials should not automatically access production simply because they share a service name or identity system.

## 7. Least privilege for workloads

Workloads typically run repeatedly and can process large volumes of data, so broad credentials can cause significant impact even without a human signing in.

Design principles:

**Separate identities by responsibility.** Separate report-reading jobs from membership administration or data migration components where needs and boundaries permit.

**Grants per required resource.** A report generation service does not need to read the entire secret store or every storage bucket.

**Separate runtime and deployment permissions.** An application process does not implicitly need permission to alter schemas, create database users, or modify its own identity.

**Limit credential lifetime.** Prefer mechanisms with manageable expiration, revocation, and rotation. A short-lived credential carrying very broad permissions is still an over-privileged credential.

**Control impersonation / identity usage.** Permission to attach a powerful service account to a job or generate its credentials must be evaluated as a privileged capability.

### Example: report generation workload

Suppose `svc-report-generator` only needs to aggregate revenue already prepared by the system for tenant An.

| Need | Appropriate grant in the example | Unnecessary permissions |
|---|---|---|
| Fetch metrics | Read aggregated dataset granted for tenant An | Read all business tables |
| Create report | Write objects under tenant An's report area | Delete any object in storage |
| Read required config | Read only the designated config or secret | List and read all secrets |
| Send results | Call report delivery endpoint with required scope | Assign roles or create accounts |
| Operations | Write controlled logs and required metrics | Modify platform IAM policies |

If a workload serves multiple tenants, the architecture needs tenant and grant checks per task or corresponding isolation mechanisms. Do not treat a tenant ID in a payload as proof of permission merely because the message came from an internal queue.

A service with a valid identity must still be constrained by action and resource. Workload authentication does not equate to platform-wide permissions for the service.

## 8. Reducing the duration of privileges

A standing sensitive privilege persists even when the subject is not using it. You can separate:

- Eligibility to request privilege activation.
- Approved for a specific task.
- Permission `ACTIVE` for a specific duration.
- Permission expired or revoked.

For example, operations engineers normally use accounts without administrative privileges. When handling an incident, they request a specific permission with a ticket ID, resource scope, duration, and appropriate confirmation mechanism.

A temporary permission grant record might include:

```json
{
  "subject_id": "u-174",
  "tenant_id": "tenant-an",
  "permission": "report.retry",
  "resource_scope": "report-job-508",
  "reason_reference": "operation-728",
  "approved_by": "u-009",
  "expires_at": "2026-06-12T10:30:00Z"
}
```

This is an illustrative structure, not a policy to apply verbatim. The server must verify that the approver has authority to grant that permission and that the requester cannot modify the scope or expiration after approval.

The expiration time must be checked at the enforcement point or realized by an effective revocation mechanism. Merely having an `expires_at` column in a database that the API ignores means the permission does not actually expire.

Similarly, a revocation scheduler can fail or run late. The design must clearly define behavior upon expiration, acceptable delay, and how issued sessions or tokens are handled.

Emergency recovery accounts also need scope, credential protection, monitoring, and a post-use review process. They should not become everyday accounts for convenience.

## 9. Managing the full permission lifecycle

### 9.1. Granting permissions

A permission request needs a purpose, scope, duration, and accountable owner. The approver must hold authority over the granted permission, not merely the ability to click a button on an admin screen.

Membership management permissions should include limits on onward granting. Someone invited as a member should not thereby be able to grant `OWNER` to anyone or escalate their own role.

### 9.2. Job changes

When switching teams or responsibilities, only adding new permissions leads to privilege creep: old permissions continue to exist and accumulate over time.

Both adding new permissions and revoking permissions that no longer have a purpose must be evaluated. Do not assume all old permissions should be kept to support handover; if handover is needed, define a clear duration and scope.

### 9.3. Review

Reviews should examine effective permissions, grant paths, ongoing justification, and business owners. Usage data supports evaluation but is not the sole evidence.

A permission not used recently may serve a rare incident or end-of-period task. Conversely, a frequently used permission may still be inappropriate for authorized responsibilities. Combine observed data with job descriptions and policies.

Review frequency should be based on risk and permission characteristics, rather than applying an arbitrary interval across all systems.

### 9.4. Revocation

Revocation must remove the ability to use the permission at enforcement points, including related sessions, tokens, caches, credentials, and jobs.

Removing a role in the UI does not prove that tokens carrying an old permission snapshot have been invalidated. The system needs a mechanism to check current state or defined expiration and revocation latency.

When someone leaves tenant An, permissions belonging to tenant An must be revoked while preserving legitimate relationships in tenant Binh. Global identity and tenant membership are two lifecycles that must be distinguished.

## 10. Implementing the principle in applications

An application can enforce least privilege by combining:

- Verified identity context.
- Scoped permissions or roles.
- Resource attributes from an authoritative source.
- Authorization checks before side effects.
- Tenant-scoped data queries.
- Restrictions on returned fields and detail levels.
- Constrained credentials at the data layer and dependent services.

Pseudocode for a report-reading action:

```text
readReport(request):
    identity = authenticate(request)
    tenant = resolveRequestedTenant(request)

    report = findReportWithinTenant(tenant.id, request.reportId)
    state = loadCurrentAuthorizationState(identity, tenant, report)

    decision = evaluate(
        subject = identity.subject,
        action = "report.read",
        resource = report,
        state = state
    )

    if decision is not ALLOW:
        reject()

    if cannotApplyRequiredRestrictions(decision):
        reject()

    return renderOnlyPermittedFields(report, decision)
```

This pseudocode describes responsibilities. It does not imply that the request supplies a trusted identity on its own or that reading a report automatically allows loading all source data.

Administrative actions require separate checks. A profile-editing endpoint must not allow updating every field on an entity, including role or tenant, just because the user has permission to edit their display name. Allowed mutable fields must be defined, and sensitive actions must be evaluated against the right permissions.

At the data layer, runtime credentials should be restricted to required functions. If an application only needs to read an aggregated dataset, granting database administrator rights removes an important containment layer when the application has a bug or is compromised.

## 11. Verifying with both allowed and denied cases

A configuration tested only by checking that "the task runs successfully" does not prove least privilege.

For tenant An's reporting workload, an expected matrix can be defined:

| Scenario | Expected result |
|---|---|
| Read granted aggregated data for tenant An | Allow |
| Read tenant Binh's data | Deny |
| Read tables containing out-of-scope information | Deny |
| Modify source data | Deny |
| Write report to granted storage area | Allow |
| Delete report area outside grant | Deny |
| Read ungranted secret | Deny |
| Create or assign administrative roles | Deny |
| Run after grant expires | Deny per designed validity mechanism |
| Call internal path instead of external endpoint | Still requires appropriate permissions |
| Use development credential against production | Deny when no corresponding grant exists |

For users, permissions via groups, inheritance, delegation, and resource policies must be checked. After revocation, verify that no other grant paths continue to retain the same capability.

A privilege-narrowing rollout can be executed on a small scope, monitoring legitimate tasks and maintaining an approved rollback plan. Incident handling should not consist of automatically attaching system-wide admin rights whenever a missing-permission error occurs.

When a check fails because the authorization system is unavailable, that failure does not create new permissions. Degraded operation behavior must be defined in advance, with clear validity and scope limits.

## 12. Observability and common misconceptions

Indicators that can be tracked include:

- Number of standing privileged grants and their owners.
- Permissions with wildcards or very broad resource scopes.
- Temporary grants still persisting past expiration.
- Credentials without an owner or not reviewed for too long.
- Users holding permissions from multiple overlapping groups.
- Time from revocation decision to permission invalidation.
- Exceptions without a re-evaluation date.
- Business errors arising after a permission narrowing change.

Indicators support decisions, not targets to optimize by ignoring real needs. A role with few permissions that includes permission to grant an admin role can still create massive privilege.

| Misconception | Accurate understanding |
|---|---|
| Having MFA means least privilege is achieved | MFA protects authentication; permission scope still requires separate design |
| Read-only is always safe | Read access can expose sensitive data or credentials |
| Internal services should be fully trusted | Workloads also need grants and resource limits |
| Short-lived tokens fix overly broad permissions | They reduce lifetime, not the actions currently granted |
| Removing one role removes all permissions | Other groups, policies, and delegation paths may still grant access |
| A role named VIEWER can surely only view | Actual permissions and resources must be inspected |
| Unused recently means delete automatically | Rare tasks, responsibilities, and business evidence must be considered |
| Granting temporary ADMIN and forgetting to revoke is fine | Temporary permissions need expiration mechanisms and verification |
| Stripping all permissions is the best least privilege | Permissions must suffice for authorized work, with appropriate operations and recovery |

Least privilege is an ongoing process of maintaining alignment between tasks and effective permissions. Good design clarifies who needs to do what, on which data, and for how long; constrains both direct permissions and indirect privilege paths; and confirms that old permissions actually cease to take effect when the need ends.
