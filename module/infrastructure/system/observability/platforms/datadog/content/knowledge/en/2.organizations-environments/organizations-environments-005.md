# User roles, teams, and service accounts

A Datadog organization usually has many people working together: development engineers viewing traces, on-call teams handling alerts, platform teams managing Agents, and automated programs calling APIs. If everyone shares one account or every program uses an administrator's key, it is very hard to tell who did what and hard to change permissions without causing disruption.

To govern properly, distinguish **users**, **roles**, **teams**, and **service accounts**. Users and service accounts are the identities performing actions. Roles describe granted permissions. Teams help organize people, ownership, and operational responsibilities. Credentials allow an identity or data sender to prove access rights through the corresponding mechanism.

This lesson focuses on how to coordinate these concepts in Datadog to grant appropriate permissions, manage automation, and maintain auditability when working with metrics, logs, traces, dashboards, and monitors.

## 1. Distinguish foundational concepts

| Concept | Core question | Illustrative example |
|---|---|---|
| User | Which person is performing the action? | On-call operations engineer |
| Role | Which group of actions is the identity allowed to perform? | View data, manage monitors, administer certain configurations |
| Team | Who shares responsibility for a service or domain? | Learning Platform team |
| Service account | Which program needs an identity independent of staff? | CI job sending deployment events |
| Key or credential | How is the request authenticated? | Key used by a program calling the API |

These concepts are related but not interchangeable.

For example, "Learning Platform" is the team responsible for the service. That does not automatically grant every member permission to edit all monitors, view all logs, or manage keys. Those permissions must be granted through the appropriate mechanism.

Similarly, the name of a service account does not by itself limit its permissions. An account named "read-only-bot" can still have broad permissions if the actual configuration grants them broadly.

## 2. Users: an identity for a human

### 2.1. Each person should have an individual identity

Individual accounts help:

- Apply permissions matching each person's job.
- Modify or revoke permissions when responsibilities change.
- Tie administrative activity to the actor when corresponding audit records exist.
- Avoid sharing passwords or credentials among multiple people.

A shared account like "team-admin" makes investigating changes harder: the same name can represent multiple people, and revoking one person's access often forces changing credentials for the entire group.

For human access, use login and account protection mechanisms appropriate to the organization. When there is a centralized identity system, clearly define where user lifecycle is managed and how those changes reflect into Datadog.

### 2.2. Organization membership is an important scope

One person can belong to multiple organizations yet hold different permissions in each.

Example:

| Organization | Responsibilities of the same person |
|---|---|
| Product Organization A | View data and manage monitors belonging to assigned work |
| Product Organization B | View only certain data for coordination |
| Sandbox Organization | Administer configurations for learning |

Permissions in one organization should not be inferred from permissions in another organization. When troubleshooting a "cannot edit monitor" error, confirm the user is in the right organization and holds the right permissions there.

### 2.3. Being able to log in does not mean having all permissions

Authentication answers "who is this?" Authorization answers "what are they allowed to do?"

A person who logs in successfully may still be unable to view a data type, edit a resource, or manage configurations. This can be the intended behavior of policy, not a login failure.

## 3. Roles: permission sets by job function

Datadog uses role-based permissions to govern the capabilities a user or account is permitted to perform. Specific permissions and customization capabilities must be determined according to the organization's configuration.

A useful approach is to start from the work to be done, then map to the corresponding permissions. Do not start by granting the broadest role and wait until a problem occurs to narrow it.

### 3.1. Separate view, edit, and administrative permissions

Three responsibility groups usually differ:

- **View and investigate:** read metrics, logs, traces, or dashboards within permitted scope.
- **Modify operational resources:** create or edit monitors, dashboards, or related configurations.
- **Organization administration:** manage users, permissions, credentials, or critical configurations.

An engineer who needs to search logs to troubleshoot errors does not necessarily need to manage users. A job creating deployment events does not necessarily need to edit monitors.

### 3.2. Roles should reflect stable responsibilities

Conceptual example:

| Job-based role | Typical needs |
|---|---|
| Operations viewer | Read information needed for monitoring and investigation |
| Service operator | Investigate and edit certain assigned operational resources |
| Observability platform administrator | Manage collection configurations and settings within responsibility |
| Access administrator | Manage identities and permissions according to process |

This is a design model, not a mandatory list of role names in the Datadog UI.

Check each specific permission rather than just reading the role name. Two organizations may use similar names yet have different configurations.

### 3.3. Permissions on data and resources must be reviewed completely

A permission model may include multiple layers: roles, resource-level permissions, and data restrictions supported for specific data types.

Therefore, avoid two inferences:

- "Having permission to view a dashboard definitely means viewing all data in the dashboard."
- "Not being able to edit a dashboard definitely means being unable to query its data."

Dashboards, underlying data, and edit actions can have different permission mechanisms. Verify against the actual account and resources.

A dashboard variable preset to an environment is not an authorization mechanism. If production data must be restricted, identify the policy actually enforced for the relevant data type.

## 4. Teams: organizing responsibility and ownership

### 4.1. Teams help describe who is responsible

A team can represent a product squad, a platform function, or an operations unit. In the Datadog context, attaching responsibility to a team helps others know who owns a service and who to contact when issues arise.

Example:

```text
Learning Platform team
  -> owns learning-api
  -> maintains course enrollment runbooks
  -> maintains related dashboards and monitors
```

Permissions to execute specific actions still need to be configured. "Ownership" in documentation or metadata does not automatically replace every authorization layer.

### 4.2. Teams in Datadog and groups in the identity system can differ

An organization may have:

- HR/organizational groups in the identity system.
- Groups used for permission mapping.
- Teams in Datadog used for ownership and coordination.
- On-call teams or alert notification channels.

These groups can be linked by configuration, but should not be assumed to always be identical.

If a person is added to a group in the identity system, you need to know what is actually synchronized: membership, roles, or other attributes. If no mapping exists, the change may not produce the expected permissions.

### 4.3. Team membership does not automatically guarantee receiving alerts

A monitor needs appropriate notification configuration. Simply listing a team name in one place does not prove on-call engineers will receive alerts.

Determine:

- Through what mechanism does the monitor send notifications?
- Which address or destination is being used?
- Who maintains the on-call schedule or recipient list?
- Does changing team membership update notification destinations?
- Are notifications tested according to an authorized procedure?

Service ownership, monitor edit permissions, and notification routing are related responsibilities that must be verified separately.

## 5. Service accounts: identities for programs

### 5.1. Automation needs an identity independent of staff

A program calling APIs has a different lifecycle from a person. The program may run continuously or on a schedule, while its creator may change teams or leave the organization.

A service account provides an identity not tied to the interactive login of a specific employee. In Datadog, service accounts can be used to own application keys for automation, with appropriate permissions governed for that account.

Examples:

- A CI job recording a deployment event.
- A program exporting an authorized dataset.
- A tool syncing monitor configurations within an assigned scope.
- A job checking an operational status via API.

Do not use an administrator's personal key as the default credential for every job.

### 5.2. Service accounts still need a human or team owner

"Non-human account" does not mean "nobody is responsible."

A minimal governance record should answer:

| Information | Illustrative example |
|---|---|
| Purpose | Send deployment events for learning-api |
| Identifier | svc-learning-deploy |
| Owner | Learning Platform team |
| Where used | Production deployment pipeline |
| Required permissions | Only the API actions required by the job |
| Secret storage location | CI system secret store |
| Key rotation procedure | Update secret, verify job, revoke old key |
| Decommission condition | Pipeline or service is retired |

This is a governance template in this lesson, not a Datadog schema requirement.

### 5.3. Permissions should match the program's purpose

A job that only reads data does not need permission to edit monitors. A job syncing monitors should not also have user-management permissions if the job does not require them.

If two programs have very different purposes and scopes, evaluate using separate identities or credentials. This makes revocation and investigation have a clearer scope.

However, creating too many accounts without owners also makes governance harder. The unit of separation should have a reason tied to actual responsibility, permissions, and lifecycle.

## 6. API key, application key, and usage identity

Credentials must be distinguished by function. For Datadog APIs, an API key and an application key are not two names for the same thing.

| Type | General meaning | Governance points to note |
|---|---|---|
| API key | Ties requests or senders to an organization per the corresponding API mechanism; commonly appears in telemetry ingestion paths | Manage usage sources, receiving organization, and revocability |
| Application key | Ties corresponding API operations to a user or service account and that identity's permissions | Manage owner, permissions, and key scopes when configured |
| Secret reference | How a program retrieves credentials from secure storage | Do not put secret values into source code or diagnostic output |

Specific authentication requirements depend on the endpoint and product type. Do not conclude that a single API key permits every administrative operation, or that every request needs the same key pair.

When using an application key, review the owning identity's permissions together with the key's scopes and applicable policies. A key should not be understood as a way to bypass the owner's permissions.

### Example of a lifecycle prone to failure

An engineer creates a personal application key for a reporting job. Later, the engineer's account is disabled or permissions are changed. The job may no longer be able to perform its previous operation.

The durable fix is identifying an appropriate identity for automation, granting the right permissions, and updating secrets per process. Re-granting broad administrative permissions to the personal account just so the job keeps running can break the accountability model.

### Do not use keys as people's names

If a job log only states "used deployment key" without a job identifier and owner, tracing remains difficult. Manage the relationship between program, service account, key, and execution location.

Do not log key values for traceability. Use non-secret names or governance references per system mechanisms.

## 7. Overall relationship model

```mermaid
flowchart TB
    HUMAN[Individual user] --> ROLE[Roles and permissions]
    BOT[Service account] --> ROLE
    TEAM[Responsible team] --> OWN[Service and resource ownership]
    TEAM -. mapped when configured .-> ROLE
    BOT --> APPKEY[Application key for API tasks]
    JOB[Automated program] --> APPKEY
    ROLE --> ACCESS[Permitted actions and data]
    APPKEY --> ACCESS
    ORG[Datadog organization] --> APIKEY[Organization-scoped API key]
    SOURCE[Telemetry source or eligible program] --> APIKEY
```

The diagram emphasizes three points:

1. Teams and roles can be linked by configuration, but are not automatically synonymous.
2. Programs need an identity and credentials appropriate for their actions.
3. Effective permissions must be evaluated alongside organization scope, data types, and resources.

This is a conceptual diagram and does not describe every supported authentication method.

## 8. Design a permission matrix by job function

Before configuring, you can write a requirements matrix.

Suppose there are four subjects:

- Report viewer.
- Service on-call engineer.
- Access administrator.
- Deployment pipeline service account.

| Task | Viewer | On-call engineer | Access admin | Pipeline account |
|---|---|---|---|---|
| View assigned data | Needed | Needed | Depends on responsibility | Only if task requires |
| Investigate related traces and logs | Depending on need | Needed | Depends on responsibility | Usually not needed |
| Edit assigned monitors | Not by default | Per responsibility | Not by default | Only if task has that goal |
| Manage users and permissions | No | Not by default | Needed | No |
| Send deployment events | No | Possibly via assigned tool | Not by default | Needed |
| Administer all integrations | No | Not by default | Per assignment | No |

This is a requirements matrix, not real permission configuration yet. The next step is mapping each "Needed" cell to supported permissions or resource mechanisms, then verifying.

Do not merge every "Needed" cell of every subject into one shared role. Doing so grants every subject extra permissions their work does not require.

## 9. Human access lifecycle

### 9.1. Upon onboarding

The process should determine:

1. Target organization to join.
2. Responsible team and approver per organizational process.
3. Work to be performed.
4. Appropriate role and resource scope.
5. Login method and account protection.
6. Evidence that the user has sufficient permissions to work.

Evidence can be performing a required read operation and confirming an out-of-scope operation is restricted, in an assigned sandbox or test resource.

### 9.2. Upon changing responsibilities

Adding new permissions must accompany reviewing old permissions. If permissions are only accumulated across multiple team transfers, a user can retain many permissions no longer needed.

Also review:

- Dashboard or monitor ownership.
- Alert notification destinations.
- Personal application keys currently used by programs.
- Resources needing handover.
- Permissions in other organizations.

### 9.3. Upon leaving the organization or offboarding

Revoking human access must be coordinated with inventorying automation and handing over resources. The goal is terminating invalid permissions while keeping organization-approved tasks running under appropriate identities.

Do not keep a personal account active indefinitely just because it is unknown which program uses that account's key. That is a sign that dependencies need to be clarified.

## 10. Lifecycle of service accounts and keys

### Creation

Record purpose, owner, organization, execution location, and required permissions. Create credentials using the appropriate mechanism, then store them in secret management.

### Deployment

Programs fetch secrets via the assigned mechanism. Do not put values into source code, public config files, dashboards, or task output.

### Verification

Confirm the needed operation succeeds. At the same time, safely test an important boundary within a test scope to verify permissions are not broader than intended.

### Key rotation

A key rotation workflow usually consists of:

1. Prepare a new key with appropriate permissions.
2. Update secret storage and consuming programs.
3. Confirm tasks operate using the new configuration.
4. Revoke the old key per process.
5. Confirm no program still depends on the old key.

Specific transition methods must suit the authentication mechanism and the organization's operational requirements.

### Decommissioning

When a program no longer exists, revoke credentials and handle service accounts that no longer have a usage purpose. A key not used recently does not by itself prove it can be deleted immediately; check infrequent or batch jobs.

## 11. Diagnose permission errors without over-privileging

### Case A: can view data but cannot edit monitor

Check monitor edit permissions and related resource restrictions. Read permission does not automatically include edit permission.

Do not grant organization administrator permissions just to solve a specific edit permission issue.

### Case B: new team member lacks expected permissions

Check the link between team membership and roles. The team may only serve ownership, or mapping from the identity system may not be set up or synced properly yet.

Do not assume appearing on a team roster completes permission provisioning.

### Case C: an API task starts getting rejected

Check layer by layer:

1. Right site and organization?
2. Are credentials still valid?
3. Does the application key owner still have the right permissions?
4. Do the key's scopes permit the needed operation?
5. Do the endpoint and resource require other permissions?
6. Are there related access policies or restrictions?

Rejection messages are evidence for isolating the cause. Do not copy an administrator key into the program as a default troubleshooting step.

### Case D: a person was revoked yet the task keeps running

If the task uses an independent service account, it may continue running as designed. Check which identity is actually used, rather than inferring the task must stop just because the person who deployed it left the team.

If the task is no longer supposed to operate, revoke the exact related account or key according to the scope of the decision.

## 12. Common mistakes

| Mistake | Consequence | How to fix the model |
|---|---|---|
| Using one shared account for the whole team | Hard to attribute accountability and revoke individually | Use individual identities |
| Treating teams as roles | Missing or mismatched permissions | Clearly define links among teams, roles, and permissions |
| Using personal keys for long-term automation | Depends on staff lifecycle | Use appropriate service accounts |
| Granting admin permissions to avoid API errors | Action scope broader than the job | Identify the endpoint and permissions actually needed |
| Treating dashboard filters as data permissions | May expose data outside expected scope | Use and verify appropriate permission mechanisms |
| Not recording service account owners | Hard to rotate keys or decommission | Manage purpose and accountability |
| Only testing successful operations | Fails to detect over-broad permissions | Verify important boundaries as well |
| Revoking keys without knowing usage locations | Valid tasks are disrupted | Inventory dependencies and transition with verification |

## 13. Access design exercise

### Context

A team operates `learning-api` and `notification-worker`. There are report-only viewers, on-call incident responders, permission administrators, and a pipeline sending deployment information.

### Requirement 1: Identify identities

List the individual users and service accounts needed. For each identity, record organization, purpose, and owner.

Do not create a single service account just for multiple people to log in with it.

### Requirement 2: Separate teams and roles

Create a service-owning team. Then separately describe the permissions needed for viewers, on-call responders, and the deployment program.

Explain what is merely an ownership relationship and what is an enforced permission.

### Requirement 3: Build a verification matrix

| Subject | Operations that must succeed | Boundaries to confirm |
|---|---|---|
| Viewer | View assigned data | No edit permissions outside job |
| On-call responder | Investigate and perform assigned operational actions | Does not automatically have user admin rights |
| Access manager | Manage access within scope | Does not by default need all business data |
| Pipeline account | Perform target API operations | Cannot edit resources outside target |

Verify on test resources or within the assigned scope. The table of expected behavior must be checked against actual permissions.

### Requirement 4: Describe key rotation

Write a procedure to rotate the pipeline's application key: who executes, where updated, how verified, and when the old key is revoked.

Do not put key values into the exercise document.

### Requirement 5: Handle personnel changes

Suppose the pipeline creator leaves the team. Point out what needs to be handed over and explain why the program should not depend on that person's individual account.

## 14. Knowledge self-check

1. In what responsibilities do users, roles, teams, and service accounts differ?
2. Why does membership in a team not automatically prove a user has permission to edit monitors?
3. Which two questions do authentication and authorization answer?
4. Why should an automated program have an identity independent of staff?
5. How do an API key and an application key differ in meaning?
6. How must a key owner's permissions and a key's scopes be evaluated together?
7. If an API task is rejected, what should be checked before expanding permissions?
8. Which dependencies must be inventoried when a person leaves the organization?
9. Why is verifying a successful operation not enough to confirm a permission configuration is correct?
10. What governance information does a service account need to be maintainable long-term?

Effective access governance begins with knowing clearly who or which program performs an action, what permissions that work requires, and who is accountable for the lifecycle of those permissions. When these relationships are clear, investigations, staff changes, and maintaining automation in Datadog will have a verifiable foundation.
