# Do not use human accounts for services

A payment reconciliation task runs every night using the account of the person who wrote it. That account has permissions to read production data, adjust configurations, and access multiple systems for daily work. When that person changes roles, enables new authentication policies, or leaves the company, the task can stop running. When the task is compromised, an attacker can inherit the privileges meant for a human.

The problem does not lie solely in passwords stored in configuration. Execution identity, permission lifecycle, and accountability are bound to the wrong entity.

In Privileged Access Management (PAM), an important design principle is:

> Workloads must use identities provisioned for those workloads themselves. The humans who build, approve, and operate workloads must be identified separately.

This lesson explains how to apply that principle to service accounts, scheduled tasks, applications, pipelines, and infrastructure components. The goal is to separate machine execution privileges from operator privileges, control credentials, and preserve sufficient evidence for traceability or incident response.

## 1. Desired outcomes

After this lesson, you can:

- Distinguish human identities, workload identities, and OS identities under which processes run.
- Recognize ways services implicitly use human privileges, even when no password appears in configuration.
- Design dedicated identities by workload and environment, with clear owners and justified permissions.
- Plan the migration of a service using a human account without missing dependencies.
- Build tests proving a workload no longer depends on interactive login sessions or personal account lifecycles.

## 2. Three questions that must be answered separately

When reading an access log, separate three questions:

1. **Who is accountable for the workload?** This is the governance responsibility of a designated team or person.
2. **Which identity executes the request?** This is the principal authenticated by the target system.
3. **Who changed or triggered the action?** This may be a deployer, approver, scheduler, or another service.

A person may own a business process without being the principal running that process.

Example:

| Component | Appropriate identity | Accountability |
| --- | --- | --- |
| Engineer modifying source code | Engineer's personal account | Create traceable changes |
| Release approver | Approver's personal account | Approve within assigned scope |
| Deployment pipeline | Pipeline's dedicated identity | Deliver approved releases to target environment |
| Running service | Service's runtime identity | Perform assigned business functions |
| Incident responder | Personal account and controlled privilege elevation | Investigate and intervene within authorized window |

There is no default reason for a pipeline to inherit all permissions of the person clicking deploy, or for a service to inherit all permissions of the pipeline.

A clear design must answer all three questions without guessing from the name of a shared account.

## 3. “Human accounts” are more than username and password

A human account is an identity governed by an individual's lifecycle and serving that individual's interactive activities. It typically relates to logins, personal devices, job role groups, sessions, and HR processes.

A workload can depend on a human account through many paths:

- A service logging into a target system using a personal username and password.
- A cron job running under a personal user on a host.
- A scheduled task using an employee's saved credentials.
- An application using an API key or personal access token created by an individual.
- A pipeline using the refresh token of whoever originally configured the integration.
- A container receiving credential files from the deployer's home directory.
- An SDK falling back to credentials in the developer's login session when workload config is missing.
- A script using an SSH agent or an active authentication session of someone with an open terminal.

Therefore, the verification question is not just “Is there a personal password in a file?” but also:

> If all login sessions, personal tokens, and permissions of the service's creator are revoked, does the service continue operating as designed?

The answer must be proven through appropriate configuration and testing, not merely by renaming an environment variable from `USER_PASSWORD` to `SERVICE_PASSWORD`.

## 4. Distinguish identity layers

A single process can carry different identities across different boundaries.

### 4.1. Identity at the operating system

This identity determines which files a process can read, which resources it can open, and which local operations it can perform.

For example, a process on Linux might run under a dedicated user `svc_invoice_export`; a service on Windows might run under a service account aligned with the organization's governance model.

A local identity does not automatically become the identity accessing a database or API.

### 4.2. Identity when accessing target systems

This is the principal seen by databases, data stores, APIs, or cloud platforms.

An application running under a dedicated OS user still violates identity separation if it connects to the database using an administrator's personal account.

Conversely, an application using a workload identity to call an API yet running with overly broad OS privileges still carries unnecessary risk.

Each boundary must be checked: process → OS, process → secret store, process → database, process → API.

### 4.3. Identity of the initiating actor

A user may click a button requesting a report. The service processes the request using the service's identity and records who requested the report.

In this case:

- The user is the business actor.
- The service is the execution actor.
- The user's permissions on the report and the service's permissions on the storage system are two separate scopes.

The service does not need to log in with the user's password to record who requested the operation.

### 4.4. Delegated on-behalf-of flows

Some applications genuinely need to call other systems in a user's context. This is an explicitly designed delegation case, not a reason to store personal credentials and use them indefinitely.

Such a flow must clearly specify:

- Which applications are permitted to receive delegation.
- Which user granted or initiated delegation.
- Scope and duration of the permissions.
- How to revoke permissions.
- How target systems and logs distinguish the application from the represented user.

If a background task must keep running even after the initiator leaves the organization, reconsider whether it is truly an on-behalf-of task or an organizational function requiring its own workload identity.

Do not unilaterally convert a user-delegated flow into broader application-level permissions just to avoid token errors. Changing the permission model requires approval from the resource owner.

## 5. Why do human accounts complicate PAM?

### 5.1. Permissions bloat with individual work

An employee may be granted extra permissions to handle another project. If a service uses the same account, the service may inherit unrelated permissions.

The reverse also happens: to keep the service working, operations retains elevated privileges on an employee's account even when that person no longer needs them.

PAM requires permissions to be justified by specific duties and resources. An account serving both human and machine makes this relationship difficult to evaluate.

### 5.2. HR lifecycle becomes service lifecycle

Legitimate events like password changes, extended leave, device replacement, role changes, or departures can disrupt workloads.

When that happens, operations teams easily request exceptions: skip password rotation, disable authentication requirements, or keep a departed employee's account active. Those exceptions prolong a flawed design and create additional hard-to-control exposure points.

### 5.3. Logs lose the ability to distinguish action sources

If the same account runs queries from a laptop and a nightly job, logs recording only the username will be insufficient to assign accountability.

IP addresses or execution times aid investigation, but do not replace separate identities. Proxies, shared hosts, failover, and remote access can blur those signals.

### 5.4. Workload incidents can spill into human privileges

When an attacker obtains a credential used by a service, the blast radius depends on that credential's permissions.

If the credential belongs to a personal account with broad administrative rights, an application flaw can become an entry point into many other systems. Separating identities helps establish permission boundaries; actual risk reduction also depends on authorization, credential protection, and usage controls.

### 5.5. Revocation becomes a difficult choice

If an account is used by both a service and a human, locking the account to handle a suspicion can disrupt the service. Keeping the account active can prolong risk.

Separate identities allow more precise investigation and revocation per entity. However, issued tokens, open sessions, and permission caches must still be accounted for; changing a password or locking an account does not guarantee all sessions terminate immediately.

## 6. What does a proper service account need?

A name starting with `svc_` is only an identification convention. To become a governed identity, a service account needs a minimum record:

| Attribute | Question to answer |
| --- | --- |
| Consuming workload | Which application or task does the account serve? |
| Environment | Used in development, test, or production? |
| Owner | Which team is accountable and who is the backup contact? |
| Resource owner | Who has authority to approve access to target systems? |
| Permission scope | What can it do, on which resources, and why? |
| Authentication mechanism | Platform identity, certificate, token, or secret? |
| Valid execution context | From which platform or context may the workload authenticate? |
| Lifecycle management | Who creates, reviews, updates permissions, rotates credentials, and revokes? |
| Observability and evidence | Which logs prove the account is used for its intended purpose? |

Ownership must be transferable when staff change. A record saying “owner is Person A” without an accountable team and takeover process still creates individual dependency.

The example record below is an **internal documentation template**, not a configuration that can be loaded directly into a PAM product:

```yaml
identity_record:
  workload: invoice-export
  environment: production
  purpose: "Read eligible invoices and write scheduled export files"
  owner_team: finance-platform
  backup_team: platform-operations
  resource_approver: finance-data-owner
  runtime_principal: invoice-export-prod
  authentication: platform-issued-workload-credential
  permissions:
    - resource: invoice_export_view
      action: read
    - resource: invoice-export-output
      action: create-approved-output
  interactive_login: prohibited-by-policy
  review_trigger:
    - ownership-change
    - dependency-change
    - security-incident
    - scheduled-review
```

The `interactive_login: prohibited-by-policy` line expresses governance intent. Turning it into an actual control requires appropriate configuration across the OS, target systems, and identity platform.

Do not simply rename an existing personal account into a service account. That can preserve leftover permission groups, old credentials, and delegation history. Usually, a separate principal must be created, deliberately granted permissions, and workloads migrated to the new principal.

## 7. Choosing the right level of identity separation

The goal is isolation along boundaries that need control, not creating the largest possible number of accounts.

### 7.1. Separate humans from workloads

This is a mandatory boundary in this lesson's design. Deployers do not lend personal credentials to services for long-term execution.

### 7.2. Separate environments

Test identities should not access production just because both environments run the same source code. Development environments typically have different user access scopes and operational practices from production.

If the same credential is used across environments, an incident in a less-protected environment can impact more sensitive resources.

### 7.3. Separate workloads with different permissions and lifecycles

A report export job should not share an account with a schema migration task.

Further separation by tenant, data domain, or sensitivity level may be applied when isolation demands it. Conversely, multiple replicas of the same workload can use the same logical identity if the platform supports it and logs still distinguish executing instances.

### 7.4. Separate deployment from runtime

Permissions to modify configurations or deploy releases do not equal the permissions an application needs at runtime.

Runtime usually does not need to manage accounts, alter access policies, or change infrastructure. If a service only needs to read a view and write export files, deployment credentials should not remain inside the container after deployment.

This separation also helps investigators distinguish “who changed the program” from “what the program did”.

## 8. Choosing workload authentication mechanisms

Choose based on platform and target system capabilities while reducing long-lived credentials the application must hold.

### 8.1. Platform-provided workload identity

In some environments, the platform can attest to the workload and issue time-bound credentials or support identity federation with target systems.

The design must strictly restrict which workloads can receive which identities. If any pod, host, or repository can obtain the same production privileges, eliminating passwords has not properly solved access boundaries.

Evaluate trust conditions such as environment, namespace, platform service account, deployment source, or equivalent attributes actually enforced by the system.

### 8.2. Managed service accounts

Some platforms support service accounts with automated credential management replacing manual password distribution by humans.

Benefits materialize only when workloads and target systems support that exact mechanism. Hosts or workloads permitted to use the identity and the permissions it receives must still be controlled.

### 8.3. Secrets or certificates when required by target systems

If passwords, API keys, private keys, or certificates must be used, credentials must belong to the workload identity and be managed under a dedicated lifecycle.

Specify:

- Where secrets are stored and how the workload retrieves them.
- Who or which principal is allowed to read credentials.
- How the application receives new credential versions.
- How old credentials are revoked and active sessions handled.
- How credential reads and usage are monitored.
- Procedures when secret exposure is suspected.

A vault solves secret storage and distribution when configured properly. A vault does not turn a personal password into an appropriate service credential.

A service fetching an administrator's password from a vault is still using the administrator's identity.

### 8.4. Do not silently fall back to personal credentials

A common design flaw is an authentication chain with fallback branches:

```text
Try workload credential
    ↓ fails
Try credential in user home directory
    ↓ fails
Try cached interactive login session
```

Such fallback branches can make tests pass on a developer's machine yet fail in production, or cause runtime to unintentionally use human privileges.

The pseudocode below illustrates the validation principle; functions are conceptual, not an API of a specific SDK:

```text
identity = load_expected_workload_identity(runtime_configuration)

if identity is unavailable:
    emit_error_without_secrets("WORKLOAD_IDENTITY_UNAVAILABLE")
    stop_or_apply_documented_failure_policy()

if identity.principal_id != expected_runtime_principal:
    emit_error_without_secrets("UNEXPECTED_RUNTIME_PRINCIPAL")
    stop_or_apply_documented_failure_policy()

connect_to_target_using(identity)
```

In real implementations, use principal checks or binding configurations supported by the platform. Application-level checks are an additional layer; the identity provider and target systems must still enforce permission boundaries.

Do not log access tokens, passwords, or private keys to prove identity.

## 9. Design example: invoice export job

Suppose `invoice-export` runs on a schedule, reads eligible invoices, and writes files to an output area. It does not need to create users, modify permissions, delete source data, or read all financial data.

### 9.1. Current state

```text
Operator Lan
  ├── logs in using lan.personal
  ├── deploys using lan.personal
  └── nightly job also connects to database using lan.personal

Database only sees: lan.personal
```

The nightly job inherits Lan's permissions and depends on Lan's account lifecycle. Database logs cannot distinguish interactive queries from workload queries without supplemental evidence.

### 9.2. Target design

```text
Lan ── changes / approves per personal permissions ──> Release workflow
                                                             │
                                                             ▼
                                              Dedicated deploy identity
                                                             │
                                                             ▼
                                                     invoice-export
                                                             │
                                                 Dedicated runtime identity
                                                    ┌────────┴────────┐
                                                    ▼                 ▼
                                              Invoice view       Output area
```

Illustrative permission table:

| Identity | Permitted | Not in default permissions |
| --- | --- | --- |
| Operator | View status, request reruns per process | Use runtime credentials for arbitrary logins |
| Deploy identity | Update the specific application component | Read invoice data merely because of deploy rights |
| Runtime identity | Read approved view, create files in designated output area | Alter schemas, manage accounts, grant permissions |
| Temporary investigation identity | Operate per incident approval and time limit | Retain administrative privileges indefinitely |

View names and output areas must map to actual authorization mechanisms of the target system. If storage requires additional operations to finalize file writes, the implementation team must verify those exact operations and grant corresponding permissions.

Do not merely grant permissions on paper and assume the system has constrained them properly.

### 9.3. Note on deployment permissions

A principal that can modify running source code or configuration has the potential to make the workload use runtime permissions differently.

Therefore, separating deploy and runtime principals is necessary but insufficient. Control release sources, change approvals, rights to edit identity parameters, and ability to push arbitrary code into production.

Do not conclude that “the pipeline has no database read permission” means “someone editing the pipeline cannot affect data at all”.

## 10. Migrating a service using a human account

Migration must be executed dependency-by-dependency with an observation window. Do not lock the personal account immediately after creating a new account.

### Step 1: List usage points

For each workload, record:

- Host, container, service, or scheduler where it runs.
- Target systems and actions actually required.
- Current principal recorded by target systems.
- Credential source and credential loading path.
- Run schedule, retries, infrequent jobs, and sub-processes.
- Business owner, technical owner, and resource owner.
- Behavior when authentication or permissions are lost.

Include error-handling paths, cleanup processes, helper scripts, and monthly or quarterly jobs. An infrequent dependency can still cause incidents after cutover.

When collecting, prioritize metadata on credential location and type. Do not copy passwords or tokens into inventory sheets or tickets.

### Step 2: Confirm whether the source account is a human account

Check the account's lifecycle and governance, not just its name.

An account named `batch-admin` created manually by an individual, used interactively every day, and holding personal tokens may still carry all the issues of a personal account.

Conversely, an identity with a cryptic legacy name might already be governed as a workload account. In that case, clarify records and permissions before deciding to create a new one.

### Step 3: Design target permissions and identity

Break requirements down into specific actions on specific resources.

For example, “needs database access” is not specific enough. The actual requirement might be “read approved columns from the invoice export view in production”. The resource owner must confirm this scope.

Create a new workload principal when needed. Do not copy all of a human's permission groups to the new principal and call it least privilege.

### Step 4: Establish credential delivery path

Configure the appropriate identity source or secret store; restrict which workloads can use it.

If the system uses secrets, generate a new credential for the new principal rather than reusing the personal account's secret value. If certificates or trust relationships exist, verify bindings to the exact workload and environment.

Update configuration so the credential retrieval path is explicit and no longer has a fallback branch to human sessions.

### Step 5: Test functionality and permission boundaries

Test both allowed and denied paths in an authorized environment:

- Workload completes minimum business functionality.
- Workload cannot read or modify out-of-scope resources.
- Workload still runs without an interactive human session.
- Workload does not continue using personal credentials when the target identity is missing.
- Target system logs record the new principal.
- Retries do not mask authentication errors or create overload loops.

If the task produces external side effects like transferring funds, sending emails, or issuing invoices, do not run two versions in parallel merely to compare. Use a test environment, dry-run reconciliation mode, or a duplicate-controlled cutover plan.

### Step 6: Controlled cutover

Select a window suited to run schedules and impact level. Record:

- Cutover time and accountable person.
- Configuration versions before and after.
- New principal expected to appear in target systems.
- Success criteria.
- Rollback conditions and procedure.
- How to handle running jobs, connection pools, and credential caches.

Rollback must restore an approved, documented state. If the effort originated from a compromised old credential, rolling back to that credential is not an appropriate recovery option.

For jobs with locks, queues, or side effects, verify mechanisms ensuring only one valid execution occurs during version transition. Changing principals can alter permissions on lock files, temp areas, or checkpoints.

### Step 7: Remove old dependencies

After sufficient operational evidence across run schedules:

- Remove old credential references from configurations and distribution systems.
- Revoke tokens, grants, or permissions specifically granted so the workload could use the human account.
- Handle leftover secret copies in old configurations, operational backups, or other stores per organizational process.
- Check for remaining access from the old principal.
- Update ownership records and runbooks.

Do not delete or lock the entire human account if that account still serves other legitimate duties. Revocation scope must target the workload's dependent credentials and permissions; personnel account handling follows a separate process.

If personal credentials were ever embedded in source code or dispersed, treat it as potential credential exposure: revoke or rotate relevant credentials and review scope. Simply deleting a line from the current config version does not invalidate old copies.

## 11. Verifying “no remaining human dependency”

A service running successfully once is insufficient to prove identity separation.

The test suite below represents design criteria. Choose an approved test scope; do not arbitrarily lock someone else's production account to test.

| Check | Expected outcome | Evidence |
| --- | --- | --- |
| No personal login session on test runtime | Workload still authenticates with target identity | Identity source config and principal logs on target system |
| Workload credential not provisioned | Task reports clear error or applies approved failure policy | Error logs without secrets, no access attempts using human account |
| Change deployer's permissions in test environment | Does not automatically alter designed runtime permissions | Principal comparison and permission test results |
| Attempt out-of-scope operation | Target system denies | Denial event showing principal and resource |
| Revoke workload permissions in test environment | Access blocked per system's enforcement characteristics | Revocation timestamp, token/session expiry, and access result |
| Rerun after fresh startup | No prior human login required | Execution results from fresh runtime, no personal credential cache |
| Transfer owner per process | Service stays operational and records hand over | Ownership record with operational evidence |

When evaluating revocation tests, note whether self-contained tokens, long-lived sessions, connection pools, or permission caches exist. You must know which mechanism invalidates permissions and what time delay is acceptable.

If the workload uses on-behalf-of delegation, expectations differ from an independent organizational workload: revoking a user's delegation may require related tasks to stop. What must be proven is behavior matching the designed model, not that every task must survive independently of every user.

## 12. Logs and evidence to retain

Good logs connect the chain “who changed → which workload ran → which principal accessed → which resource was affected”.

The event example below is an illustrative structure, not a mandatory schema:

```json
{
  "event_type": "scheduled_export_completed",
  "workload": "invoice-export",
  "environment": "production",
  "runtime_principal_id": "invoice-export-prod",
  "trigger_type": "schedule",
  "execution_id": "export-run-example-01",
  "release_id": "release-example-17",
  "target_resource": "invoice_export_view",
  "result": "success"
}
```

For user-requested actions, the initiator's identity may be recorded in a separate field per data policy and system trust mechanisms.

Do not take a client-supplied `requested_by` string and treat it as verified proof. Bind actor information to an authenticated context at the request ingress boundary.

Beyond application logs, retain evidence from the identity system and target systems when possible. A compromised application can log false information about itself.

Do not place the following values into logs, tickets, or evidence screenshots:

- Passwords or private keys.
- Access tokens, refresh tokens, and session cookies.
- Connection strings containing credentials.
- Full secret records from the vault.

Principal identifiers, non-secret credential versions, timestamps, and event codes are usually more useful than collecting raw secret values.

## 13. Common misconceptions

### “The password is stored in the vault, so using a personal account for the service is fine”

A vault improves password protection and distribution; the target principal is still that human. Lifecycles, permissions, and logs remain mixed.

Migrate to an appropriate workload identity, then manage that identity's credentials.

### “Create one all-powerful service account for all applications to share”

This replaces dependency on one person with dependency on an overly broad shared identity.

When the account is compromised or locked, multiple workloads are affected together. During audits, it is hard to tie actions to specific workloads. Separate by actual permission boundaries, environments, and lifecycles.

### “An account prohibited from interactive login is already secure enough”

Prohibiting interactive login is one control, not the entire design. The account's API keys or passwords can still be used elsewhere if target systems and authentication conditions permit.

Control usage sources, resource permissions, and credentials.

### “Service accounts must have administrative rights”

Service account describes who uses the identity, not the privilege level. Many services only need narrow business permissions.

If a workload genuinely needs administrative operations, grant the smallest possible scope and consider time limits, approvals, or dedicated execution components depending on system capabilities.

### “Just have the service use the employee's MFA”

Workloads should not depend on a human approving repeated authentication prompts to run scheduled tasks.

Select machine-oriented authentication mechanisms. For humans managing workload identity creation and use, continue applying appropriate authentication and privilege elevation controls.

### “Operators need to know the runtime password to fix incidents”

Operational authority does not implicitly equal permission to retrieve application credentials.

Prefer administrative actions via personal identities, controlled access paths, and approved scope. If an exceptional situation forces accessing runtime credentials, record the purpose, actor, deadline, and post-use credential handling per policy.

Do not use service accounts as shared login accounts for the team.

## 14. Practical scenario

The finance team has a `settlement-summary` job running at end of day. The job runs under a personal user on a server and reads an API token from the user's directory. The job creator is about to transfer teams.

The job performs three tasks:

1. Read finalized transactions.
2. Write reports to the finance team's storage area.
3. Send completion notifications via an integration.

The current token belongs to the job creator and also has permission to manage integration configurations. A weekly cleanup script also uses the same token.

### Analysis requirements

- Identify which identity boundaries are currently mixed.
- Propose OS identities and access identities for each target system.
- Point out which permissions should not be migrated to the new runtime.
- Plan a migration accounting for the weekly script.
- Define evidence proving the job does not use personal tokens.
- Describe how to handle the case where the notification system only supports user-bound tokens.

### Explanation guide

First, separate the job creator from the process-running principal and from the API-calling principal. Permission to manage integration configurations does not belong to sending notifications and must not be copied by default.

One runtime identity may be used for the same workload if authentication mechanisms and permission boundaries allow; multiple target principals may also be needed because each system has its own identity model. Crucially, those principals must all tie clearly to the workload, environment, and owner.

The cleanup script must be analyzed separately regarding deletion scope and lifecycle. Do not implicitly carry deletion rights into the reporting job if those functions can be separated.

If the notification system only supports user tokens, verify integration options supported by the system and clarify the authorization flow. Changing the integration or accepting a governed transitional exception may be necessary. Do not fabricate a “fake human” account and claim you have a supported workload identity.

Exceptions must document technical limitations, scope, owner, review deadline, and remediation plan. They neither remove risk nor replace the need to move to an appropriate model.

Evidence must connect deployed configuration, credential source, principal appearing in target systems, and execution results across relevant cycles. Do not take the job succeeding while the creator is still logged in as final proof.

## 15. Completion criteria for a migration

A migration meets requirements when it clearly satisfies the following points:

- The workload has an execution identity suited to each target system and no longer borrows personal credentials outside designed delegation flows.
- Identities and permissions are separated by environment, duty scope, and controllable lifecycle.
- Owners and resource approvers are documented, with a handoff mechanism.
- Runtime does not silently use personal credentials as a fallback.
- Credentials are issued, stored, rotated, and revoked per workload identity workflows.
- Testing covers functionality, denial of out-of-scope permissions, and infrequent dependencies.
- Logs distinguish changers, initiating actors, and executing principals.
- Old references and permissions serving the workload have been cleaned up, with sufficient audit evidence.

Separating human accounts from services lays the foundation for least privilege, credential management, monitoring, and incident response. The value of separation lies in verifiable identity boundaries: humans are accountable via personal identities, while workloads execute using permissions granted for their exact tasks.
