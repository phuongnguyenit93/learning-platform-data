# RBAC for PAM

## 1. Roles Answer Who Can Do What

Role-Based Access Control (RBAC) is a model for organizing permissions through roles. Instead of granting individual permissions directly to each person, the system assigns permissions to roles and assigns users to roles aligned with their responsibilities.

In PAM, tasks vary widely: requesting access, approving requests, opening sessions, rotating credentials, reviewing evidence, or administering the platform itself. If all of these are bundled into a single "PAM Admin" role, someone who only needs to operate one function may receive the ability to read secrets or expand their own privileges beyond what is needed.

For example, an engineer permitted to open a production diagnostic session after approval does not need permission to view administrative passwords. An auditor permitted to read certain evidence does not need permission to edit policies. An administrator configuring the broker does not automatically need to open sessions to every target host.

The goal of RBAC in PAM is to clarify those boundaries, reduce arbitrary privilege grants, and help explain why an action is permitted. However, checking a role does not replace the entire access decision: scope, grants, duration, object relationships, and session conditions must still be enforced.

This lesson belongs to the Authorization chapter, combining RBAC with least privilege, JIT/JEA, vaults, credential management, session monitoring, and audit evidence. The roles, permissions, and configurations below are illustrative models; their names are not mandatory standards or configurations of any specific product.

## 2. Components to Distinguish

NIST describes RBAC through relationships among users, roles, and permissions; the model can add role hierarchies and constraints. [NIST — Role Based Access Control](https://csrc.nist.gov/projects/role-based-access-control)

| Component | Meaning | Example in PAM |
|---|---|---|
| Subject | The entity being evaluated for access | A verified user or service identity |
| Role | A set of capabilities tied to a responsibility | Access approver, evidence reviewer |
| Permission | An action allowed on a type of object or specific object | Deciding a request, opening a session, reading a secret |
| User-role assignment | The relationship assigning a subject to a role | Binh holds the approver role |
| Permission-role assignment | The relationship assigning capabilities to a role | The approver role has permission to record decisions |
| Role activation/session | The roles used within a session under the model | Activating a subset of assigned roles |
| Constraint | A condition restricting assignment or use of permissions | Cannot self-approve one's own request |

It is necessary to distinguish **permission** from **role name**. A role named "Viewer" might read metadata, sensitive recordings, or even secrets, depending on its actual definition. A role name does not substitute for inspecting the capability set.

It is also necessary to distinguish a role from an identity group. A group can be a source of role assignment, but group relationships, nested groups, and membership synchronization must be managed. Belonging to a group does not allow the client to self-declare all permissions that the group may be mapped to.

A PAM system must explicitly state extensions such as per-tenant assignment, scope, or time conditions. All of that logic should not be called a built-in feature of basic RBAC.

## 3. Distinguishing Permissions in PAM from Permissions on Target Systems

A common point of confusion is that there are two permission spaces:

| Space | Protected Objects | Example |
|---|---|---|
| PAM control plane | Requests, grants, vault objects, broker config, recordings, policies | Who can approve, edit roles, view evidence? |
| Target systems | Servers, databases, cloud APIs, accounts, or services | What can the session account actually read or modify? |

A role in PAM determines the ability to use the platform. A target role or account determines what can be executed on the resource. The two layers must be mapped intentionally.

For example, the permission `session.open` may only allow opening a granted session to a specific host. It does not automatically restrict a full-privilege administrative shell on that host to read-only. If the task requires diagnostics, the target account/profile or a JEA mechanism must enforce the corresponding scope.

Conversely, a target account having high privileges does not mean every PAM user is allowed to use it. PAM must control who can request it, who can activate it, which access path is allowed, and whether the credential may be viewed.

### Using a Credential Differs from Reading a Credential

At least two capabilities must be separated:

- Allowing the broker to use a credential to open a session for an authorized subject.
- Allowing a subject to read or export a credential.

If only opening a session via the broker is needed, password-reading capability should not be automatically granted as well. Once a secret has been disclosed, the recipient can use it outside the session path if the system lacks other controls. Grant expiration in PAM does not automatically invalidate that secret on the target.

## 4. Designing Explainable Roles by Responsibility

A reference set of roles:

| Illustrative Role | Primary Responsibility | Capabilities Not Automatically Included |
|---|---|---|
| Access requester | Create and track requests within allowed scope | Approving requests, reading secrets, self-granting |
| Diagnostic session user | Open diagnostic sessions when a valid grant and conditions apply | Opening a broad shell, using other accounts, exporting credentials |
| Access approver | Review and decide requests within assigned responsibility | Self-approving, editing policies, using the approved user's privileges |
| Credential operator | Perform credential management tasks per profile | Reading secret values if the task does not require disclosure |
| Session operator | Monitor or terminate sessions within support scope | Opening arbitrary sessions or viewing all recordings |
| Evidence reviewer | Review assigned sets of evidence | Editing logs, deleting recordings, using credentials |
| Platform configuration administrator | Manage platform components within assigned scope | Reading secrets by default or assigning all roles |
| Access administrator | Manage a set of assignments within authority | Self-assigning higher privileges or editing all role definitions |

This is not a role list that must be applied verbatim. A small organization might combine some responsibilities; a large system might split them further. What matters is knowing which capabilities are combined and whether that creates conflicts or privilege escalation paths.

### 4.1. Permissions Should Express Specific Actions

Illustrative permissions might be:

```text
request.create
request.read
request.decide
grant.activate
session.open
session.terminate
session.recording.read
credential.use_via_broker
credential.value.read
credential.rotate
role.definition.update
role.assignment.create
audit.export
```

A string like `session.manage` usually needs to be decomposed if it includes viewing, opening, controlling, and closing other people's sessions. Similarly, `vault.manage` may hide permissions to edit policies, read secrets, and delete data.

Separating permissions helps assess impact and grant exact privileges. However, do not create excessive permissions that reflect no enforcement difference. The catalog must match the API and actual enforcement points.

### 4.2. New Permissions Should Not Automatically Fall into Broad Roles

When adding an API to read credentials or export recordings, it must be explicitly decided which roles receive that capability. A wildcard such as "all current and future actions" can escalate a role's privileges without a separate review.

Powerful roles may still be needed in operations, but their scope and change permissions must be governed. Do not use a wildcard merely to avoid updating the catalog when new features arrive.

## 5. Scope Must Accompany Assignments and Objects

A person holding an approver role for the payments system is not automatically permitted to approve for the HR system. The system must evaluate both **permission** and **scope**.

Scope can describe a tenant, environment, resource group, or specific object. This is part of authorization design combined with RBAC; its representation depends on the product.

Illustrative assignment description:

```yaml
assignment_ref: assignment-payments-approver-17
subject_ref: principal-reviewer-17
role_ref: pam-access-approver-v2
scope_ref: tenant-payments-production
state: active
valid_from: "2026-11-26T08:00:00+07:00"
valid_until: "2026-11-26T18:00:00+07:00"
assignment_policy_ref: access-reviewers-v3
```

This is mock data. The server must resolve subject, role, scope, and validity period from an authoritative source, rather than using a client payload directly as an active assignment.

### 5.1. Do Not Mix Permissions of One Scope with Another Scope

Suppose An has:

| Assignment | Permission | Scope |
|---|---|---|
| A | View metadata | Payments tenant |
| B | Read a set of secrets | Lab tenant |

If the system collapses these into two independent lists—"An's permissions" and "An's scopes"—it might combine the secret-reading permission from B with the production scope from A. That is a result not present in any assignment.

Evaluation must preserve the binding among role, permission, and scope. An action must be supported by a valid assignment for the right object, and then continue to be subject to other mandatory constraints.

### 5.2. Tenants and Resources Must Be Verified Server-Side

A client may send a resource ID or tenant selector to indicate the object it wants to act on. The server still needs to verify the object's actual relationship and the actor's permissions.

Do not treat a client-supplied `tenant_id` header, hidden field, or folder name as sufficient basis. An unguessable ID also does not replace object-level authorization checks.

Dynamic scopes require membership change rules. When adding a resource to an already authorized group, it must be clear whether permissions expand accordingly, who can modify the group, and whether re-evaluation of grants is required.

## 6. Assigned Roles, Eligible Roles, and Active Permissions

In RBAC there is the concept of a session that allows activating a subset of assigned roles. Thereby, a user does not necessarily use all the roles they have in the same context. [NIST — RBAC FAQs](https://csrc.nist.gov/Projects/role-based-access-control/faqs)

In PAM, it is also necessary to distinguish:

| Concept | Meaning |
|---|---|
| Role definition | Defined set of capabilities |
| Assignment | A subject bound to a role and scope |
| Eligibility | A subject can request activation subject to conditions |
| Activation | Privileges put into a time-bounded active state |
| Grant | A specific privilege record with resource, conditions, and duration |
| Session | An actual use of privilege over an access path |

Terms and linkages depend on the product. For example, Microsoft Entra PIM distinguishes an eligible assignment that requires activation from an active assignment, and supports time-bound or approval-based activation mechanisms. [Microsoft — Privileged Identity Management](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-configure)

Eligibility must not be treated as active privilege. If an API only looks at a role name in a token and ignores activation state, an eligible user could use privileges before completing mandatory conditions.

### JIT Example

An is eligible to be a diagnostic session user in the payments resource group. That gives An the right to request activation, not the right to open any session.

Only when there is a valid grant for host A for 20 minutes can An use the exact granted session/profile. An assignment still valid tomorrow does not extend today's grant. A still-logged-in PAM session also does not revive an expired grant.

If a "production admin" role is always active and only credentials are issued short-lived, the standing privilege level still needs evaluation. Credential lifetime and the duration during which underlying privileges can be used are two different questions.

## 7. Role Hierarchies Must Reflect Capabilities, Not Just Job Titles

Role hierarchies can help reuse permission sets. For example, a metadata management role may include the ability to view metadata. However, it should not be assumed that someone with a higher job title inherits all sensitive permissions of subordinates.

An illustrative design diagram:

```text
resource-metadata-editor
    includes resource-metadata-reader

session-operator
    has selected session monitoring/termination permissions
    does not implicitly include credential.value.read

platform-config-admin
    has assigned configuration permissions
    does not implicitly include access-approver or evidence-exporter
```

The inheritance direction in the actual engine must be understood accurately. Misreading a parent–child relationship can grant permissions in the opposite direction of intent.

When one role inherits from another, modifying the inherited role can affect many assignments and many people. Therefore, hierarchy changes must be reviewed alongside SoD and scope constraints, rather than checking a single role in isolation.

A hierarchy that is convenient to administer but causes many roles to receive secret-reading capabilities can erode responsibility boundaries. Sometimes using independent roles with clearly defined permissions is easier to audit than a deep inheritance tree.

## 8. Separation of Duties in PAM Workflows

NIST distinguishes static separation of duty related to role assignment and dynamic separation of duty related to roles activated within a session. [NIST — RBAC model components](https://csrc.nist.gov/Projects/role-based-access-control/faqs)

### 8.1. Assignment-Time Constraints

A design may prohibit the same person from holding both the permission to modify access policies and the permission to approve changes to those policies. When creating or modifying assignments, the system must check role combinations together with any inherited permissions.

If only direct role names are checked, a composite role or nested group can place that person back into a prohibited combination. Effective permissions and relationships must be evaluated by design.

### 8.2. Usage-Time Constraints

A person may be eligible for multiple responsibilities but only permitted to use an appropriate subset of roles in a given session or operational context. However, that is not yet enough to prevent self-approving a specific request.

The rule "the recipient of access must not approve their own request" must examine the actor, requester, beneficiary, and relationship to the exact request. Merely preventing activation of two roles in the same session might still let that person use two different sessions to perform both steps.

For workflows requiring two genuinely different people, multiple accounts belonging to the same person must be handled via an authoritative identity source. Two account IDs do not by themselves prove two independent people.

### 8.3. Role Administration Also Requires Separation of Duties

An approver should not modify their own role to become an access administrator and then self-assign privileges. An access administrator also must not implicitly be able to modify every role definition to bypass assigned limits.

Possible restrictions include:

- The set of roles an administrator is permitted to assign.
- The set of subjects and scopes managed.
- Ability to self-assign or assign on behalf of a submitter.
- Maximum roles or permissions that cannot be delegated.
- Validity period, approval, and authentication requirements for changes.
- Permission to modify the authorization policy of that assignment mechanism itself.

This is the platform's administrative authorization problem. An unconstrained `role.assignment.create` permission can become the ability to grant any privilege.

## 9. An Access Decision Needs More Conditions Than Role Alone

OWASP recommends deny by default, checking permissions on every request, and not using client-side checks as decision points. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

In this lesson's PAM model, decision semantics can be described as:

```text
Allow the action when:
    actor is appropriately authenticated
    AND has an active valid assignment/activation
    AND the role grants the required permission
    AND the assignment applies to the exact scope and object
    AND the grant is valid if the action requires a grant
    AND no SoD constraint or mandatory restriction is violated
    AND time, MFA, device, and channel conditions are met
    AND mandatory enforcement obligations can be satisfied
```

This is an expression of intent for a specific design, not a universal algorithm across all policy engines. Allow/deny combining rules, evaluation order, and semantics for missing data must be clearly defined in the implementation.

### 9.1. Keep Decisions Close to Enforcement Points

A gateway may perform preliminary permission checks, but the handling service still needs to ensure the action applies to the right object. In particular, an internal API must not accept arbitrary client-declared roles merely because the request passed through a gateway.

If the broker uses a service identity to call the vault, it must preserve binding to the actor, grant, and decided scope. The broker's strong identity must not turn every user-supplied parameter into an authorized request.

### 9.2. Obligations Must Be Enforced

A decision may require recording, using a specific profile, or withholding credentials. If the enforcement point cannot satisfy those obligations, the action must not be reported as compliant merely because the role is valid.

For example, a diagnostic session user has permission to open a recorded session. A failing recorder does not automatically permit switching to an unrecorded direct connection. Any alternative path must have an authorization decision matching actual conditions.

### 9.3. Approved Is Not a Permanent Condition

Between the time a user is approved and the time of activation, the assignment may expire, the grant may be revoked, or the resource may change state. The activation point must check against the defined current validity model.

It is also necessary to specify which conditions are pinned to the decision version and which conditions must always remain true. Do not leave different services with different interpretations of what "approved" means.

## 10. Example: Opening a Diagnostic Session Without Reading Secrets

### 10.1. Subjects and Roles

| Subject | Illustrative Role and Scope | Responsibility |
|---|---|---|
| An | Diagnostic session user, eligible in payments production | Request and perform diagnostics |
| Binh | Access approver within the same scope | Review other people's requests |
| Chi | Evidence reviewer for assigned evidence sets | Inspect activity afterward |
| Dung | Platform configuration administrator | Operate platform configuration within own scope |

No one in the table automatically has permission to read all secrets simply by virtue of their role name.

### 10.2. Illustrative Role Definition

```yaml
role_ref: pam-diagnostic-session-user-v2
permissions:
  - request.create
  - request.read_own
  - grant.activate_own
  - session.open_with_grant
  - session.read_own_metadata
excluded_capabilities:
  - credential.value.read
  - request.decide
  - role.definition.update
  - role.assignment.create
```

This is a description of intent, not the standard syntax of an engine. The `excluded_capabilities` field is used to explain the design; it does not automatically become an explicit deny in a real product. It must be determined how the engine handles permissions received from other roles.

If An also holds another role that actually grants `credential.value.read`, effective total permissions and applicable restrictions must be evaluated. Do not treat the absence of a permission in the diagnostic role as proof that An cannot receive it via another path.

### 10.3. Request, Grant, and Session

An submits a request for application host A, read-only diagnostic profile, maximum duration 20 minutes, and mandatory recording. Binh has the decision permission, but the server still checks scope, relationship to the request, and self-approval rules.

Once approved, the system creates a grant for the exact subject, host A, profile, and duration. When An activates it, PAM checks assignment/activation, grant, authentication freshness, and other conditions.

The broker uses the credential via vault integration without disclosing the value to An. The target account and JEA enforce diagnostic capabilities; RBAC at the portal is not the only layer restricting commands.

Chi can only view evidence within the granted scope and purpose. Recordings may contain sensitive data, so the reviewer role must not by default allow viewing every session across every tenant.

### 10.4. Decisions That Must Be Clear

| Action | Outcome Under the Model |
|---|---|
| An opens the exact session while the grant is active | May be permitted when all conditions are met |
| An reads the password because the session was opened | Denied; the two capabilities are separate |
| An substitutes host B for host A outside the grant | Denied even though the role is still valid |
| Binh approves a request outside assigned scope | Denied |
| Binh submits on behalf of An and then approves if policy forbids that relationship | Denied per constraint |
| Chi exports recordings outside the assigned set | Denied |
| Dung edits a role to self-read secrets | Must be blocked or subject to separate privileged controls by design |
| Grant expires while portal remains logged in | Must not open a new session based on that grant |

## 11. Role, Assignment, and Revocation Lifecycle

### 11.1. Role Definitions Need Owners and Versions

It should be known which task a role serves, who owns it, what permissions it contains, where it is used, and who is affected by changes. Adding a single permission to a role can elevate privileges for many people without changing any assignment.

The change process must examine blast radius, SoD conflicts, hierarchy, and potentially affected grants. A modified role should not silently expand an older grant beyond what was approved.

Depending on the design, a profile/role version can be pinned to a decision or re-evaluation can be required on significant changes. Emergency restrictions still need a separate revocation mechanism; pinning a version must not be used as a reason to ignore an authoritative revocation decision.

### 11.2. Joiner, Mover, Leaver, and Recertification

When someone takes on a new responsibility, assign appropriate roles rather than copying all privileges of a colleague. When transferring teams, check whether old privileges are still needed; when leaving the organization, handle related assignments, sessions, and grants.

Periodic reviews should examine total effective privileges, including nested groups, inherited roles, assignments across multiple scopes, and delegated privileges. Reviewing only direct roles can miss actual privilege usage paths.

An infrequently used permission is not automatically unnecessary; however, an owner must confirm the need. Conversely, a frequently used permission can still be broader than the task requires.

### 11.3. Deleting an Assignment Does Not Automatically End Every Session

A token or cache may still contain old roles. A broker session may already be open; a credential may have been issued or disclosed.

Revocation must distinguish:

1. Preventing new assignments/activations.
2. Preventing new actions using revoked privileges.
3. Handling affected grants or credentials.
4. Terminating existing sessions when policy requires.
5. Confirming results at enforcement points.

If enforcement at a layer has not been confirmed, the status must reflect what is still pending. Do not report that access has completely ended merely because the assignment record was deleted.

Caches and tokens need validity limits and appropriate change handling. Cache refresh must not be treated as extending an expired assignment.

## 12. Limits of RBAC and How to Combine Conditions

Roles are well suited to describing relatively stable responsibilities: approver, operator, evidence reviewer. Conditions such as exact tenant, exact grantee, exact device, and exact time usually require additional data and logic.

Creating a separate role for every combination of group, resource, time, device, and task can cause role explosion. When that happens, differences become hard to understand and lifecycle governance suffers.

One way to organize this can be:

```text
Role:
    describes the category of capability by responsibility

Assignment/scope:
    indicates the subject and managed scope

Grant:
    indicates specific time-bounded access for a task

Conditions:
    verify context, SoD, and obligations at time of use
```

This is a design decomposition and does not require every product to store four tables. What matters is not losing the relationships among the parts.

Additional attributes require authoritative sources and appropriate freshness. Do not replace a trusted role with conditions based solely on user-declared labels.

Application-level RBAC also does not automatically prevent someone with host, database, or platform backup administrative privileges from modifying data outside the API. Real protection boundaries must consider those administrative paths alongside infrastructure authorization, credential management, and change evidence.

## 13. Evidence Needed to Explain Decisions

An authorization event should help answer:

- Who the actual actor was, and on whose behalf they were acting if delegated.
- Which action was requested on which object.
- Which role and assignment supported that permission.
- Which scope was matched.
- Which grant/activation was active.
- Which policy and role version were used.
- Which conditions passed or failed.
- How the outcome was enforced at the vault, broker, or target.

It is not necessary to write all sensitive data into every log. References and access-controlled evidence stores can be used to link the chain. Do not log credential values, session tokens, or secrets merely for convenience in explaining permissions.

Audit must also cover changes to roles, assignments, hierarchies, scopes, and authorization administration operations. People permitted to view or manage requests must not automatically be allowed to delete this evidence.

An "allow" decision only proves the decision component allowed it given the data it had. Execution evidence must show whether the action executed, failed, or remains unconfirmed. Do not collapse allowing and completion into a single success event.

## 14. Common Mistakes and Practical Exercises

| Mistake | Impact | Adjustment |
|---|---|---|
| Using one admin role for all tasks | Concentrates excessive unnecessary capabilities | Separate by responsibility and impact |
| Checking role but omitting scope | Cross-resource or cross-tenant access | Preserve assignment–permission–scope binding |
| Mixing permissions and scopes across assignments | Produces privileges existing in no assignment | Evaluate per exact binding |
| Treating eligible as active | Bypasses mandatory activation steps | Check actual activation status and validity |
| Allowing session open so allowing password read | Increases off-broker usage capability | Separate credential use from credential disclosure |
| Banning two roles in one session as enough against self-approval | Multiple sessions or accounts can be used | Check actor relationship to the specific request |
| Admin role able to edit all roles | Creates self-escalation path | Restrict administrative authorization |
| Deleting assignment means revocation is complete | Sessions, tokens, or credentials may remain usable | Reconcile each enforcement layer |
| Role named Viewer means recordings are always safe | Sensitive data may be exposed | Consider data type, scope, and viewing purpose |
| Hiding buttons only in the UI | API can still accept unauthorized actions | Enforce server-side at authoritative points |

For practice, build a lab model consisting of a requester, diagnostic session user, approver, and reviewer. Choose two independent tenants or resource groups to test scope.

Create catalogs of permissions, role definitions, and assignments for each person. Add a time-bounded grant for exactly one host and profile. Write a decision table for valid actions and cases involving cross-scope access, reading secrets outside responsibility, self-approval, using an expired grant, and modifying a role while awaiting activation.

Finally, describe how to revoke an assignment that has an active session: which point blocks new privileges, which point handles existing sessions, and which data confirms the result. If a part cannot yet be enforced, document the gap explicitly rather than merely changing a status on the portal.

The output must show that privileges are organized by responsibility while remaining bounded by scope and actual task. An auditable RBAC model for PAM must be able to explain both why an operation was permitted and why similar operations were still denied.
