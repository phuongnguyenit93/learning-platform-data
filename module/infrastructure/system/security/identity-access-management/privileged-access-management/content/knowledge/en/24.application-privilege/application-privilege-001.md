# Application admin role

## 1. What is an application admin role?

An application admin role is a role that allows a principal to perform administrative operations within the scope of an application. Depending on the design, the role may manage configuration, users, integrations, operational data, access policies, or a specific set of administrative tasks.

The name "admin" does not fully describe the privilege level. An administrator who only edits notification templates differs significantly from someone who can create API keys, change login configuration, or grant administrative permissions to others.

In privileged access management (PAM), an application admin role should be viewed as a set of capabilities that can affect:

- Confidentiality of data and credentials.
- Integrity of configuration, data, and business workflows.
- Service availability.
- The ability to change who can access and how they access.
- The ability to create permissions that outlive the initial administrative session.
- The ability to record and investigate administrative actions.

This lesson uses "application admin role" in a general sense. When implementing a specific product, you must read the product's actual permission definitions; do not infer from the display name of the role.

After this lesson, you will be able to design an application admin role with a clear scope, separation of duties, need-based provisioning, temporary access controls, and evidence collection covering both usage and revocation.

## 2. How does application administration differ from infrastructure administration?

Someone without root privileges on a server can still make severe system changes using application admin privileges. For example, they can change where exported data is sent, create integrations with broad permissions, or alter transaction approval policies.

Conversely, infrastructure administrators may have paths to affect an application through code deployment, configuration, or credentials, even if they are not assigned a role in the application UI. The two privilege groups overlap, but they are not identical.

| Privilege layer | Example capabilities | Control question |
|---|---|---|
| Infrastructure | Manage machines, networks, runtime platform | Can this control the application's underlying code and data? |
| Identity and SSO | Manage groups, mappings, login sessions | Who can cause a principal to become an application admin? |
| Application administration | Edit configuration, integrations, accounts | Which operations can change access boundaries? |
| Business | Approve requests, edit records, export reports | Is an application admin implicitly allowed to perform sensitive business actions? |
| Data | Read, edit, delete, or export data | Does configuration admin permission provide a path to data? |

Good design needs to clarify each layer. "Application administration" should not be assumed by default to mean "allowed to view all business data."

A useful example is an HR records system. Someone managing UI configuration may need to edit page templates, without needing to read salaries. If an application only provides a single admin role covering both, that is an authorization limitation that must be evaluated, not a reason to treat every permission in the role as a real need.

## 3. Distinguishing roles, permissions, assignments, and activations

Four concepts are frequently conflated into one:

| Concept | Meaning | Example |
|---|---|---|
| Permission | A specific operation on a resource type | Edit integration configuration |
| Role definition | A packaged set of permissions and conditions | Application operations role |
| Role assignment | A relationship where a principal holds a role within a scope | An holds the operations role in tenant A |
| Activation | A single instance of bringing an eligible permission into effect | An activates production access for a maintenance request |

A simple application may only support standing role assignments. To implement temporary activation, it may be necessary to integrate an additional PAM system or orchestration mechanism. Do not mark JIT as implemented merely because a form contains a time field.

### 3.1. Who is affected when a role definition changes?

If you add the permission to create API keys to a role currently assigned to 100 people, the privilege scope of 100 people can change without any new assignment.

Therefore, two types of changes must be managed separately:

1. Changing who holds a role.
2. Changing what a role allows doing.

Both require appropriate owners, justification, impact assessment, and evidence. Monitoring only "user added to admin group" events may miss quietly making a role more powerful.

### 3.2. A role is only part of an access decision

An administrative decision should evaluate at least:

~~~text
Which principal?
+ Which operation?
+ Which resource?
+ Which application, environment, and tenant?
+ Is the permission currently active?
+ Which protective conditions must be met?
-> Allow or deny
~~~

For example, "An is an admin" is not enough to decide whether An can change the production configuration of tenant B. An might only be a staging admin for tenant A.

## 4. Design scope before designing role names

An administrative assignment must clearly answer five questions:

1. Which application?
2. Which environment?
3. Which tenant, organization, project, or workspace?
4. Which set of resources?
5. Which set of operations?

If a critical dimension is missing, the role may be broader than needed.

### Scope examples

| Assignment | Assessment |
|---|---|
| "CRM Admin" | Unclear environment, tenant, and operations |
| "CRM staging Admin" | Environment is bounded, functional scope is unclear |
| "Tenant A CRM production integration operations" | Clearer, still needs explicit permissions and limits |
| "Edit approved integration endpoint of tenant A during maintenance window" | Tied to a specific task, still requires an enforcement mechanism |

Permissions in tenant A must not become permissions in tenant B merely because a user changes a request parameter. OWASP recommends establishing tenant context from server-verified identity and relationships; a client-supplied tenant ID does not by itself prove authorization. [OWASP: Multi-Tenant Security](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).

Following this principle, the illustrative design in this lesson treats tenant selection as an input that must be verified. If a cross-tenant administrative path exists, that path must be designed and granted separately, rather than being implicitly open to every application admin.

### Human identities and automated identities

Administrators and automated pipelines should not share the same account merely for convenient role assignment. They have different authentication methods, lifecycles, evidence sources, and permission needs.

An automated job that modifies configuration on a schedule may need a workload identity with narrow task permissions. Assigning a full interactive admin role to a job should be treated as a choice that must be justified, not a default configuration.

## 5. Decomposing the admin role into governable capabilities

Instead of starting with a "super admin" role, inventory the operations and group them by purpose.

An example case management system has the following role groups. This is an illustrative design, not standard vendor roles:

| Role | Allowed to do | Not allowed by default |
|---|---|---|
| Application operations | Monitor status, perform defined operational tasks | Grant admin roles, read all business records |
| Regular user management | Invite, lock, and manage approved business roles | Manage admin accounts or edit authorization policies |
| Integration management | Manage approved connectors and configurations | Self-grant new scopes or create out-of-scope credentials |
| Security policy administration | Manage authentication and access policies via workflow | Self-approve all of their own changes |
| Reviewer | Read permission configurations and necessary evidence | Modify roles or delete logs |
| Supervised support | Perform limited support functions with a request ID | Impersonate users without limits |

Not every organization needs these exact six roles. The goal is to distinguish capabilities that carry different risks and needs.

### 5.1. Separating regular user management from administrator management

Support personnel who lock employee accounts do not necessarily need permission to reset an administrator's authentication methods.

If a role can take control of a stronger account through credential resets or authentication factor changes, that role has a significant privilege escalation path even without a "grant admin" permission.

When designing, ask:

- Can it act on all accounts or only regular accounts?
- Can it change recovery addresses or authentication methods?
- Can it transfer ownership of critical objects?
- Can it assign a group that already holds privileges?
- Can it create a new account and grant it a strong role?

The answers must be enforced in the system, not just written in guidelines.

### 5.2. Separating role management from permission approval

There are at least three distinct activities:

1. Defining permissions within a role.
2. Assigning a role to a principal.
3. Approving the need to receive a role.

One person may participate in multiple activities in a small organization, but conflicts must be identified. For sensitive changes, an appropriate independent checkpoint is required.

One person should not be able to create a powerful role, assign it to themselves, and confirm that the change was reviewed.

## 6. Administrative capabilities that can create indirect permissions

Role evaluation needs to go beyond the list of buttons on the UI.

| Capability | Potential impact path | Verification question |
|---|---|---|
| Change SSO configuration | Alter how users are identified and mapped | Can this cause a principal to become an admin? |
| Create API keys or client credentials | Create a new access path | What scope and expiration does the credential have? |
| Install plugins or custom code | Introduce code into the application context | What permissions does the identity running the code have? |
| Edit webhooks or export destinations | Change where data is sent | Can sensitive data be sent externally? |
| Change object ownership | Transfer management or access capabilities | Does the recipient gain implicit permissions? |
| Edit retention or audit policies | Reduce detection and investigation capability | Can evidence be deleted or made incomplete? |
| Restore backups | Bring back old configuration and data | Does it restore previously revoked permissions as well? |
| Control background tasks | Cause the application to act on behalf of a user | Does the execution identity have broader permissions than the requester? |

Not every product allows every impact path in the table. The table is a questioning tool to verify actual capabilities.

### Example: a configuration role without data read permission

Suppose a role does not have the "view records" permission, but has permission to configure a job that exports all records to a chosen destination.

If the export job can actually execute, the role still has an impact path on data confidentiality. Analysis based solely on the "read record" permission would miss this path.

It may be necessary to restrict the set of destinations, types of exported data, approvers, or separate creating and activating the configuration. Controls must match product capabilities and business needs.

## 7. Least privilege and separation of duties

A good administrative request starts with a specific task:

> Need to update the address of a service-owner-approved integration, in tenant A production, during the maintenance window.

A weaker request is:

> Need admin because I am in charge of the system.

From the task, determine the minimum permissions, resources, time window, and verification conditions.

### 7.1. Illustrative operation matrix

| Operation | Operations | Regular user management | Security administration | Reviewer |
|---|---|---|---|---|
| View service status | Allow | As needed | As needed | Read if needed |
| Edit operational config within scope | Allow conditionally | Deny | Not by default | Deny |
| Lock regular account | Not by default | Allow within scope | Per workflow | Deny |
| Grant administrative role | Deny | Deny | Per independent approval | Deny |
| Change login policy | Deny | Deny | Allow with controls | Deny |
| Read permission evidence | As needed | As needed | As needed | Allow within scope |
| Delete audit evidence | Deny | Deny | Not by default | Deny |

This table represents design intent. During implementation, every "as needed" cell must be translated into a concrete decision, rather than left as an ambiguous area in configuration.

### 7.2. Controlling permission combinations

Two separate roles can form a risky combination:

~~~text
Role A: create integration
Role B: approve integration
A + B: can create and self-approve a new access path
~~~

If each role is checked only independently, the organization may miss the conflict. Effective permissions of the principal must be evaluated, including direct assignments, groups, inherited roles, and other related permissions.

For sensitive functions, controls should bind to the actual actor. Two accounts controlled by the same person do not create independence merely by having two usernames.

## 8. Temporary access and operation limits

### 8.1. Eligibility to activate vs. active permission

A person may be eligible to request an administrative role without being able to use that role until a valid request exists.

Illustrative flow:

~~~mermaid
flowchart LR
    A[Task-bound request] --> B[Check scope and conflicts]
    B --> C[Appropriate approval]
    C --> D[Activate bounded permission]
    D --> E[Execute and record evidence]
    E --> F[Expire or revoke]
    F --> G[Verify permission has ended]
~~~

Grant details must include the user, role, scope, reason, request ID, approver, start time, and end time.

The goal of JIT is to reduce how long powerful permissions remain active. The goal of JEA is to reduce the set of operations that can be performed. Doing only one of the two can still leave risk from the other.

### 8.2. Token lifetime is not permission lifetime

An administrative session may hold a token that remains valid after the role assignment is removed, depending on authorization check and caching architecture.

Conversely, short-lived tokens do not reduce standing permissions if the user can obtain a new token with the same role at any time.

When designing, separate:

- How long the role assignment or permission activation exists.
- How long the token is valid.
- How long the application session remains usable.
- When the backend recognizes permission changes.
- How long a background task is allowed to continue.

These values need corresponding mechanisms and evidence.

### 8.3. Watch for artifacts created during a JIT window

If a temporary admin can create non-expiring API keys, ending the role does not automatically terminate the created access path.

Similarly, data export jobs, new accounts, integration credentials, or impersonation sessions can have their own lifecycles.

For such artifacts, one of the appropriate design approaches is needed:

- Disallow temporary roles from creating artifacts beyond the need.
- Limit the scope and lifetime of the artifact.
- Require separate approval.
- Link the artifact to the task ID and include it in final reconciliation.
- Have a revocation and verification mechanism when the task ends.

## 9. Enforcing permissions in the application

Hiding the admin menu improves UI clarity, not a security boundary. Authorization decisions must be enforced where the operation is processed.

OWASP recommends denying by default and checking permissions on every request, including requests that do not go through the normal UI. [OWASP: Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Following that principle, an illustrative design can use the model:

~~~text
administer_configuration(request):
    principal = verify_identity_and_session(request)
    if no principal:
        deny()

    context = establish_verified_scope(principal, request)
    resource = find_resource_within_scope(context, request.id)

    decision = evaluate_policy(
        principal,
        action = "integration.configuration.update",
        resource,
        context,
        active_permissions
    )

    if decision is not allow:
        record_security_denial_event()
        deny()

    validate_change_content(request)
    verify_approval_bound_to_change_if_required()
    execute_controlled_change()
    record_success_or_error_evidence()
~~~

This is pseudocode describing control points, not a complete implementation.

### 9.1. Do not trust client-asserted roles

Fields such as `isAdmin`, role names in a form, or tenant in a header may be request data. They must not become proof of permission without verification through a trusted source.

Even signed claims must be verified for the correct issuer, audience, expiration, and mapping to application permissions. A group named "admin" in another system does not automatically carry the same meaning in every application.

### 9.2. Approvals must bind to the exact change

If a request is approved to change endpoint A to B, but the executed operation changes it to C, the approval no longer proves an authorized person approved that result.

OWASP requires transaction authorization controls to be enforced server-side and critical transaction data to be protected from modification during the approval process. [OWASP: Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

Applied to administrative tasks, approval records should bind sensitive fields such as destination, permission type, scope, and duration. If they change, the system needs to re-evaluate according to policy instead of reusing a generic "approved" flag.

### 9.3. Permissions changing while a task is running

For long-running or asynchronous tasks, determine when permissions are checked: at request receipt, at execution start, before sensitive operations, or at designed checkpoints.

There is no single "cancel all tasks immediately" rule that fits every business case. However, behavior when permission is revoked must be clear, testable, and independent of an implicit UI assumption.

## 10. Protecting administrative accounts and sessions

### Attributable accounts

Each administrator should use an individual identity or a mechanism that reliably links actions to an individual. Shared accounts make it difficult to determine who performed a change.

If forced to use a shared account of a legacy product, evaluate compensating controls such as credential issuance via PAM, recipient restrictions, request ID binding, session controls, and reconciliation. Compensating controls do not automatically make a shared account equivalent to an individual identity.

### Authentication and re-authentication

Administrative accounts require authentication methods commensurate with risk. For sensitive operations, re-authentication or an additional verification step may be required by policy.

Having logged in earlier in the day is not sufficient basis for every critical change. At the same time, an additional authentication step does not substitute for authorization checks: someone with very strong authentication may still not be permitted to grant an admin role.

### Support or user impersonation sessions

If the application has a support feature acting under another user's context, both the real administrator and the supported user must appear in the evidence.

Clearly define which operations are allowed, which data may be viewed, what consent is required, and when the support session ends. Do not let logs record only the impersonated user's name, as that easily misattributes accountability.

## 11. Inventory, provisioning, and role changes

### 11.1. Record of an administrative assignment

The following template is illustrative inventory data, not configuration to be imported directly into a product:

~~~yaml
admin_assignment:
  record_id: APP-ADM-EX-014
  application: case-management
  environment: production
  principal_reference: "<administrator identity>"
  role_reference: "<actual role identifier>"
  role_definition_revision: "example-revision-3"
  scope:
    tenant_reference: "<permitted tenant>"
    resource_set_reference: "<managed configuration set>"
  purpose: update-approved-integration
  assignment_mode: temporary-activation
  request_reference: CHANGE-EX-014
  approver_reference: "<authorized approver>"
  activation_start: "<timestamp with timezone>"
  activation_end: "<timestamp with timezone>"
  evidence_reference: EVID-EX-014
  accountable_owner: team-application
~~~

Time values must be determined by the task and policy. Do not use a long default window merely because the user might need the permission again in the future.

### 11.2. When a user changes job roles

Old permissions do not disappear automatically just because a user receives a new title. Reconcile:

- Direct roles in the application.
- Identity groups mapped to roles.
- Object ownerships.
- Delegated permissions or nested roles.
- Credentials and integration accounts created or controlled by that person.
- Active sessions and support mechanisms.

If the provisioning process only adds new permissions without handling old ones, privileges can accumulate over time.

### 11.3. When a role is expanded

Changing a role definition can affect everyone holding that role. Before expanding it, identify the set of affected principals and check whether the new need actually applies to all of them.

A new permission meant for only two people should probably go into a separate role, rather than being added to a role assigned to the whole team.

## 12. Revocation must cover effective permissions

Removing a user from a group is an administrative action; it does not by itself prove the application has denied access.

The revocation process must reconcile:

1. Direct and indirect role assignments.
2. Active temporary activations.
3. Related application sessions and tokens.
4. Permissions cached or stored across multiple replicas.
5. Created API keys, delegations, or accounts.
6. Background tasks and support sessions.
7. Objects over which the user still holds ownership.

Depending on the architecture, it may be necessary to update permission state, refresh or invalidate caches, terminate sessions, or apply other measures. Choose mechanisms based on the product and verify actual results.

### Post-revocation testing

| Check | Expected evidence |
|---|---|
| Call admin operation with old session | Denied when policy requires the ended permission |
| New login | No longer receives the revoked role |
| Access via API or alternate path | Subject to the same permission limits |
| Execute on another replica | No longer privileged due to out-of-sync cache beyond acceptable limits |
| Use artifacts created during admin session | Validity handled properly per separate design |
| Continue non-privileged functions | Works if the user still holds valid business permissions |

There is no need to lock the entire account if only one role needs revocation and the application supports proper separation. Conversely, do not conclude revocation is complete merely because the admin button disappeared.

## 13. Administrative logs and evidence

Evidence must help answer: who did what, within what scope, using which permission, for what reason, at what time, and with what outcome.

An administrative event should have appropriate fields:

| Group | Suggested information |
|---|---|
| Principal | Real human identity, execution identity, support mechanism if any |
| Scope | Application, environment, tenant, resource |
| Permission | Relevant role, activation session, or authorization decision |
| Action | Operation, safely redacted before/after changes |
| Linkage | Request ID, approval ID, correlation ID |
| Time | Reconcilable timestamp |
| Outcome | Success, failure, denial, and appropriate reason code |

Do not log passwords, tokens, private keys, full personal data, or secret configurations merely to make evidence "complete."

If the application admin role can modify or delete logs, an appropriate evidence collection and protection path outside that role's arbitrary modification capability is required.

### Changes worth monitoring

- Adding someone to a powerful role or expanding a role definition.
- Changing group-to-role mappings.
- Changing SSO policy or admin account recovery methods.
- Creating API keys or integrations with broad scopes.
- Changing export destinations.
- Using permissions outside the scope of the approved task.
- Modifying or disabling auditing.
- Repeated access denials across tenants or environments.

Alerts must be correlated with change requests and context. A change may be legitimate; the goal is to have sufficient data to distinguish and respond.

## 14. Practical scenario: support team needs to fix an integration error

### Context

A case management system has two test tenants A and B. A support engineer needs to fix an integration endpoint for tenant A in production. That person currently only has status read permission.

A hasty solution might be granting a global admin role and reminding the user to only edit tenant A. That approach does not turn a reminder into a technical boundary.

### A better design

1. Identify the exact permission needed to fix the integration.
2. Restrict scope to tenant A and the relevant set of objects.
3. Use a change ID approved by the service owner.
4. Activate the permission for a time window fitting the task.
5. Re-verify sensitive details of the change before execution.
6. Record the actor, target object, and outcome.
7. Revoke the permission, verify old sessions, and reconcile resulting artifacts.

If the product only has a global admin role, document the limitation, consider an alternative execution path, or use an authorized exception with compensating controls. Do not describe a global permission as a tenant A permission if the system cannot enforce that boundary.

### Scenario testing

| Test case | Expected result |
|---|---|
| Read tenant A status before activation | Succeeds with existing read permission |
| Edit tenant A integration before activation | Denied |
| Edit approved integration after activation | Succeeds |
| Edit similar resource in tenant B | Denied |
| Grant admin role to another account | Denied |
| Create credential outside integration fix need | Denied |
| Edit again after permission is revoked | Denied per designed requirement |
| Read status after revocation | Still succeeds if read permission remains valid |

The test table proves both what is allowed and the boundaries of the permission. Running only positive test cases is insufficient to evaluate an administrative role.

## 15. Common design mistakes

### Using a single global admin flag

An `isAdmin=true` field may be simple initially but makes it hard to express environment, tenant, resource type, and usage conditions.

Not every application needs a complex policy system. However, the model must express the actual boundaries the organization commits to.

### Confusing account management with privilege management

A user support role may inadvertently receive the ability to reset administrators, change powerful groups, or transfer ownership. Each operation and target object must be analyzed.

### Protecting only the UI

A hidden menu where the API still accepts administrative requests is an incomplete control. Check actual execution paths, including bulk APIs, data imports, and background tasks if present.

### Generic approvals

A request ID not bound to a specific object, permission, or change can be reused outside its original intent. Approvals must contain sufficient data to reconcile outcomes.

### JIT creating long-lived credentials

Ending a role while leaving a powerful API key active is a residual path. Lifecycles of admin-created artifacts must be managed.

### Not managing role definitions

Reviewing only role holders while ignoring role contents will fail to detect that a role was expanded.

### Relying on guidelines instead of boundaries

"Do not use for other tenants" is a behavioral rule. If the system still permits it, record the control gap and decide on appropriate remediation.

### Equating read-only with harmless

A configuration-read role may see secrets or sensitive data if the product does not mask them appropriately. Evaluate based on accessible content, not just the read-only label.

## 16. Practical exercise

### Prompt

Design administrative roles for a test application with three needs:

- The operations team edits service configuration.
- The support team manages regular user accounts.
- The security team manages access policies.

The application has two tenants and two environments. Some operations require approval before execution.

### Required deliverables

1. A permission catalog describing operations and objects.
2. A role matrix with concrete allow, deny, and condition cells.
3. A scope model by application, environment, and tenant.
4. A temporary permission request with an owner and duration.
5. Analysis of at least two permission combinations that could create indirect escalation.
6. A revocation plan including old sessions and resulting artifacts.
7. A test table with allow, deny, cross-tenant, and post-revocation cases.
8. An audit event template containing no credentials.

### Evaluation hints

A passing solution needs to explain why each permission exists and who is accountable. The support role must not quietly manage admin accounts. The operations role must not implicitly hold permission to grant security roles. Testing must use an identity with the exact designed permissions, rather than substituting a stronger admin account.

If the test environment does not support a constraint, explicitly note that as un-enforced. A nice diagram does not substitute for evidence that the backend blocked out-of-scope operations.

## 17. Self-check questions

**Is an application admin implicitly allowed to read all business data?**

This should not be assumed by default in design. Determine actual permissions and any indirect access paths the role might create.

**Why is changing a role definition a privileged change?**

Because the permissions of every principal holding that role can change without any new assignment occurring.

**Does multi-factor authentication substitute for scope checks?**

No. Authentication helps identify the principal; permissions and scope must still be checked separately.

**When can a support role become an escalation path?**

When it allows controlling stronger accounts, changing privileged groups, transferring ownership, or creating credentials with permissions exceeding support needs.

**Why can a temporary role still create long-term access?**

Because an admin can create artifacts such as API keys, integration credentials, or delegations with independent lifecycles if the design does not restrict them.

**How do you prove a role has been revoked?**

Reconcile assignment paths, sessions, tokens, caches, and related artifacts; then verify privileged operations are denied under the established scope and conditions.

**What if a product only has a global admin role?**

Document the limitation, evaluate alternative execution options, and use an authorized exception process when needed. Compensating controls must have evidence and must not be described as technical boundaries that the product does not yet have.

An application admin role is governable when the organization knows its exact capability set, impact scope, eligible users, and how to prove permissions ended after the work.
