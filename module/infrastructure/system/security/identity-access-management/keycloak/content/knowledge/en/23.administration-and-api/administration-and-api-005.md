# Protecting Impersonation and Role Management

Impersonation allows an administrator to use a session under a user's identity to provide support or reproduce an issue. Role management allows modifying the capabilities an identity can exercise. Both can directly impact data access and accountability.

A design that only checks "is the user an admin?" is usually too broad. You must determine who may impersonate whom, which roles may be assigned to which targets, which inheritance paths could grant additional privileges, and what evidence is recorded when operations occur.

This lesson references Keycloak 26.8.2 and focuses on general administration via the Admin Console and API, independent of Java or Spring.

## 1. Understanding Impersonation Correctly

An administrator with appropriate permissions can initiate impersonation to investigate a user issue. In the Keycloak model, the `impersonation` admin role is a powerful capability; beyond broad roles, fine-grained admin permission mechanisms can constrain targets per version capability. See [Impersonating a user](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_impersonation).

Impersonation is not obtaining the user's password. Nor does it prove the real user is present or has just completed MFA for the operation performed.

| Concept | Meaning |
|---|---|
| Administrative actor | Human or machine identity initiating support |
| Target user | User selected as the target identity |
| Impersonation session | Session using the target identity per integration mechanism |
| Business outcome | What the application actually read or modified during that session |

If the application sees only the target's subject, the administrator's actions may look identical to the real user's actions. Therefore, visibility of the original actor is a critical design requirement.

### 1.1. Impersonation Is Not Automatically Read-Only Mode

If the target has permission to edit profiles, approve documents, or manage a tenant, a session acting under that identity may carry corresponding capabilities depending on how the application authenticates and authorizes.

Do not treat "open as user" as a default read-only mode. To restrict actions during a support session, the application and enforcement points must have trustworthy evidence of the session type and enforce that restriction. A banner or hidden button in the frontend is insufficient to block direct requests.

### 1.2. Do Not Conflate with Every Token Delegation Mechanism

Admin impersonation, token exchange, and a custom-built support flow do not share the same APIs or audit semantics. Do not infer that an admin endpoint returns an access token usable across all applications or automatically includes all claims about the original actor.

During integration, verify session types, cookies, responses, and permissions of the exact endpoint in the running version.

## 2. Evaluate the Need Before Granting Impersonation Capability

Not every support scenario requires acting under a real user's identity. Many issues can be investigated using logs with correlation IDs, scoped diagnostic data, or test accounts with equivalent configuration.

When impersonation is genuinely necessary, the requirement should carry explicit scope:

```text
Actor: assigned support staff
Target: users in the assigned customer set
Purpose: reproduce an identified issue
Application scope: permitted support features
Time window: within a governed support window
Audit: links original actor, target, and actions
```

This is an operational requirement template, not a default Keycloak configuration object.

Separate impersonation capability from routine user-viewing permissions. Reading a profile for support does not inherently require permission to operate under that identity.

## 3. Constrain Both the Actor and the Target

An impersonation policy must answer two questions:

1. Is the actor permitted to use this capability under current circumstances?
2. Does the target belong to the set of identities permitted to be impersonated?

Targets requiring separate evaluation typically include platform administrators, emergency accounts, users with financial authority, or accounts operating across sensitive tenants. Exact rules depend on the product, but helpdesk group membership must not accidentally allow impersonating every user.

### 3.1. FGAP Must Actually Be the Control Path

Keycloak includes administrative scopes such as `impersonate` for users and `impersonate-members` for groups in the referenced version. Group scopes can apply across group hierarchies, so subgroup members and exceptions must be checked. See [fine-grained admin permissions](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_fine_grain_permissions).

If the actor retains a broad administrative role that bypasses fine-grained controls, a narrow policy will not weaken that role. Do not grant broad `impersonation` or `realm-admin` roles expecting a permission on a small group to automatically block all other targets.

Inspect permissions received directly, via groups, via composites, and via mappers. An actor lacking a strong direct role may still inherit it.

### 3.2. Separate Support Identities from Emergency Privileges

Administrative accounts need appropriate authentication, such as policy-required MFA, and individual accountability. Do not use a shared helpdesk account if you need to know who started a support session.

If step-up authentication or justification logging is required before each impersonation, a real orchestrating flow or component must enforce it. Do not assume the default Impersonate button automatically requires a fresh MFA challenge, a ticket, or target confirmation.

Temporary permissions also require an expiration/revocation mechanism. A note reading "use only today" does not automatically expire an admin role at the end of the day.

## 4. Preserve the Original Actor Throughout the Support Session

```mermaid
flowchart LR
    A[Authenticated admin actor] --> G[Check permissions and support scope]
    G --> I[Initiate impersonation for target]
    I --> S[Support session with audit linkage]
    S --> P[Application enforces permissions]
    P --> L[Audit original actor + target + action]
```

The application must know which evidence source links actor and target reliably. Do not trust a query parameter such as `impersonation=true` or browser-supplied headers in place of verified information.

Nor should you assume every impersonation session token always contains a standard actor claim. Verify the version, actual payloads, and integration contract. If the application must distinguish support sessions to block sensitive side effects, a supported and trustworthy mechanism must exist for doing so.

### 4.1. UI Indicators Help but Do Not Replace Server Controls

A banner should inform support staff which target identity and tenant they are currently using. It reduces operator mistakes, especially when multiple tabs or applications share SSO.

Any restriction such as "no email changes", "no payout approvals", or "read-only data access" must be enforced at the API or enforcement point. Without reliable backend distinction, never claim a session is read-only simply because the UI hid buttons.

Use an isolated browser session profile for support work when needed to avoid mixing cookies/sessions. How admin sessions and target sessions change depends on realm topology and deployment; verify behavior rather than assuming closing a tab reverts to the prior state.

### 4.2. End Sessions Intentionally

When support concludes, terminate the proper session and clean up related state. Do not assume removing the `impersonation` role immediately makes all created tokens or sessions vanish across all applications.

If emergency session revocation is needed, target the exact support session to avoid accidentally terminating all legitimate work of the real user. Also account for token lifetimes and resource server caches.

## 5. Role Management Encompasses Multiple Distinct Capabilities

"Allowed to manage roles" is insufficiently specific. Separate the following:

| Capability | Impact |
|---|---|
| Create/edit/delete role definitions | Alters the permission model and references |
| Assign or remove roles on a user | Alters privileges of a specific identity |
| Assign roles to a group | Alters privileges of associated members |
| Modify composite roles | Causes composite recipients to inherit or lose privileges |
| Modify group membership | Can grant privileges indirectly via group roles |
| Modify client role scope mappings | Alters the scope of roles issuable/usable through a client per config |

Someone granted permission to assign basic business roles should not thereby be able to edit an administrative composite or assign administrative roles to themselves.

Distinguish realm roles from client roles. A role named `manager` in two different clients is not automatically the same permission. In documentation and allowlists, specify the client/realm namespace alongside object identifiers.

## 6. Role Mapping Must Constrain Both Role and Recipient

A role assignment request has two ends:

```text
Which role is being assigned?
To which user or group is it assigned?
```

Allowing an actor to manage user A does not mean the actor may assign every role to A. Conversely, allowing an actor to assign role `course-viewer` does not mean the actor may edit role mappings for every user in the realm.

In FGAP of the referenced version, capabilities such as `map-role`, `map-role-composite`, `map-role-client-scope`, and role-mapping permissions on the recipient target serve different purposes. See [Roles resource type and scopes](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_fine_grain_permissions).

A well-formed permission request might look like:

```text
Actor: tenant-support-acme
Recipient set: users within assigned Acme scope
Assignable roles: defined basic learning roles
Operation type: assign/unassign corresponding mappings
Edit role definitions/composites: out of scope for this task
```

Constraints must be enforced at the Admin API or a trusted orchestration layer per architecture. A dropdown showing only basic roles does not stop a caller from calling the API directly with a different role ID.

### 6.1. Do Not Control by Role Name Alone

A name may not reflect full privileges. An assignable role could be a composite containing strong privileges or could be modified after being placed on an allowlist.

Processes must inspect role contents and inheritance paths. If using an allowlist, track which realm/client owns the role, its ID, and how definition changes are governed.

Do not treat every role prefixed `business-` as safe to assign if the system allows adding administrative composites to those roles.

### 6.2. Group Membership Is Also a Permission-Granting Path

If group `tenant-admins` holds strong roles, adding oneself to that group can be equivalent to self-granting privileges. Check both group membership management permissions and the roles that the group carries.

Likewise, moving a group in the hierarchy or editing a group's role mappings can alter permissions for many users. Do not audit only direct role-assignment endpoints while ignoring these relational changes.

## 7. Two Capabilities Can Combine into an Escalation Chain

Consider a conceptual example:

```text
Actor is permitted to edit permissions of a test user
    -> assigns stronger permissions to that user
    -> actor impersonates that user
    -> executes privileged functions in the application
```

Or:

```text
Actor is permitted to edit a composite assigned to the support group
    -> adds a strong role to the composite
    -> all group members gain the capability
```

Specific Keycloak controls may reject out-of-bounds steps or protected operations in the running version. The lesson from these chains is to verify **effective permission combinations**, rather than evaluating each permission label in isolation and declaring it safe.

Review indirect paths such as role mappings, group memberships, IdP mappers, and administrative policies. If an actor can edit the very policy constraining them or pick their own source of strong roles, initial boundaries may become meaningless.

A useful design often separates the ability to approve permission changes, the ability to apply mappings, and the ability to act under a target identity per organizational needs. Separation of duties must be genuinely enforced, not merely documented.

## 8. APIs and Admin Tools Must Maintain the Same Controls

The Admin API provides an impersonation operation, generally represented as:

```http
POST /admin/realms/{realm}/users/{user-id}/impersonation
Authorization: Bearer <ADMIN_ACCESS_TOKEN>
```

Check version-accurate responses, cookies, and permissions in the [Keycloak Admin REST API](https://www.keycloak.org/docs-api/26.8.0/rest-api/#_users). This is not an endpoint that "returns the user's password" or a generic token exchange API.

Do not protect solely by hiding the Impersonate button in the Admin Console. Permissions must be enforced along the API path and any support portal acting on behalf of users.

If a backend portal uses an administrative service account, it must verify the real actor, target, tenant, and requested role before exercising its own permissions. Do not accept arbitrary user IDs or role IDs and forward requests with a strong admin token.

### 8.1. Inspect Effective Roles Before Changes

An example read via Admin CLI after obtaining an appropriately authorized session:

```powershell
kcadm.bat get-roles -r learning-prod --uusername helpdesk-lan --cclientid realm-management --effective
```

This command illustrates viewing effective administrative client roles in the target realm, not granting permissions. Combine it with checking assignment sources, groups/composites, and FGAP permissions; a role list does not describe every policy condition.

Syntax is documented in [Admin CLI — role operations](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_admin_cli).

### 8.2. Read Back After Changes

When applying role mappings, read back the exact user/group and role namespace to confirm the outcome. Do not treat HTTP success as proof that effective permissions match intent: another mapping may still grant the role you intended to revoke.

For bulk operations, record target realm, target set, before/after diffs, and per-item outcomes. Handle retries against current state rather than blindly repeating additions or removals.

## 9. Audits Must Link Actor, Target, and Permission Changes

For impersonation, investigative data should allow identifying:

- Original actor and administrative realm/identity.
- Target user, tenant, and support purpose per workflow.
- Start time, end time, and correlation/session ID if available.
- Actual business actions and outcomes.

For role management, capture actor, recipient, role namespace/ID, direct vs. indirect mapping, and related composite/group modifications.

Do not assume a single Keycloak event automatically contains the full support ticket and business audit. Verify actual event types, contents, and session linkages; supplement with portal/application audits where necessary.

Do not log tokens, session cookies, client secrets, or unnecessary sensitive data. If storing admin event representations, evaluate what data they contain and who may read them.

### 9.1. Detecting Anomalous Behavior

Signals warranting investigation include impersonating sensitive accounts, spikes in impersonation frequency, self-assigning roles, editing privileged composites, or adding users to strong groups outside process.

A good alert carries context: was the actor assigned that task, was the target in scope, and were post-impersonation actions reads or writes? Isolated event counts alone do not explain full intent or impact.

## 10. Revoking and Responding When Abuse Is Detected

If support privileges are misused, separate the actions:

1. Block further ability to initiate impersonation or modify roles.
2. Identify created sessions/tokens and where they remain usable.
3. Restore altered mappings/groups/composites to desired state.
4. Check sync sources or mappers that could re-grant privileges.
5. Reconcile business actions that occurred under the target identity.

Removing the actor's direct role may be insufficient if the role remains inherited. Removing a newly granted permission from the target also does not prove every application token or cache updated immediately.

Do not delete the actor or target prematurely if doing so destroys investigative linkages required by procedure. Specific response steps must follow system scope and incident response plans, with proper evidence access controls.

## 11. Verification Matrix for a Constrained Design

| Scenario | What to confirm |
|---|---|
| Helpdesk impersonates in-scope user | Permitted per workflow with audit linkage |
| Helpdesk impersonates out-of-scope user | Denied across both UI and API |
| Target holds admin roles or belongs to excluded group | Target restrictions remain effective |
| User in subgroups or multiple groups | Hierarchy rules and effective permissions match design |
| Actor tries assigning strong role outside allowlist | Denied, including direct API calls |
| Actor assigns basic role to out-of-scope user | Denied |
| Actor adds self to privileged group | Opens no out-of-task permission path |
| Actor modifies composite with inherited permissions | Does not expand privileges beyond assigned scope |
| Broad role coexists with narrow FGAP | Unintended bypass path detected and eliminated |
| Support session ends or permissions are revoked | No capability to continue beyond designed lifetime |
| Application claims read-only support | API genuinely blocks writes using trustworthy evidence |

Test using the constrained identity itself, with the right client and token issuance flow. A fully privileged account's token cannot prove delegated policies work properly.

## 12. Design Principles to Preserve

Impersonation must constrain initiator, target, and impact while preserving the distinction between the true actor and target identity. Role management must constrain assignable roles, recipients, and inheritance paths that create indirect privileges.

A well-protected system does not merely state that "helpdesk has restricted permissions." It proves those boundaries across APIs, composites, groups, sessions, and business audits—even when multiple privileges combine or right after permissions are revoked.