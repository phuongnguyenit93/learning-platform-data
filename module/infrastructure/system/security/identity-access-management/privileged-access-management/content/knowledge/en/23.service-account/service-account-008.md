# Service account permission

## Lesson objective

A service account may authenticate successfully yet still should not be allowed to perform every action on the system. Credentials answer “which identity is sending the request”; permissions decide “what that identity can do, on which resources, and under what conditions”.

In the Service account chapter of the Privileged Access Management (PAM) module, this lesson focuses on designing, granting, verifying, and revoking permissions for non-human identities. The goal is keeping workloads operating functionally while limiting abuse potential when an application, pipeline, or credential encounters an incident.

After this lesson, you can:

- Translate workload needs into scoped permission sets.
- Distinguish directly assigned permissions from effective permissions and indirect privilege escalation paths.
- Separate runtime, deployment, migration, and emergency operations permissions.
- Verify permissions using both allowed and denied scenarios.
- Review, handle exceptions, detect drift, and revoke permissions with evidence.

Models and policies in this lesson are product-independent illustrative examples. When implementing, map them to actual authorization mechanisms of target systems; do not treat illustrative syntax as directly applicable configuration.

## 1. What is a service account permission?

A service account is an identity for workloads such as applications, jobs, pipelines, or automated tasks. A permission is the right to perform a specific action on a resource scope.

An access requirement can be described with four components:

> Subject → action → resource → execution conditions.

Example:

- Subject: identity of the production report export job.
- Action: read an approved dataset.
- Resource: a specific report view.
- Condition: accessed via an approved connection path and in the appropriate environment.

Another description:

- Subject: identity of the report export service.
- Action: write output objects.
- Resource: the report storage area belonging to that exact service.
- Condition: create content only within approved scope, per controls supported by the platform.

“Allow database access” or “has storage permission” are overly broad descriptions. They do not indicate whether reading, editing, deleting, listing, changing policies, or granting permissions to others is allowed.

### 1.1. Authentication does not replace authorization

Authentication verifies the subject; authorization evaluates that subject's access request.

Putting passwords in a vault, using certificates, or obtaining short-lived credentials helps manage how workloads prove identity. Those measures do not automatically reduce permissions.

If a well-protected credential is tied to system-wide administrative rights, a hijacked workload can still act across that administrative scope. PAM must control both credentials and the permissions usable after authentication.

### 1.2. Two sides of permissions to examine

When speaking of “service account permissions”, distinguish:

1. **Permissions the service account has on resources:** reading data, writing output, calling APIs, deploying, or managing configurations.
2. **Permissions other principals have over the service account:** reading credentials, using the identity, attaching the identity to workloads, editing configs, or altering its permissions.

An account with narrow runtime permissions can still become a target if many humans or pipelines are allowed to use its identity. Conversely, someone lacking permission to read secrets can still act under that identity if the platform permits impersonation or delegation via another mechanism.

Therefore, permission inventorying must examine both **what the account can do** and **who can control using the account**.

## 2. From workload needs to least privilege

Least privilege does not mean granting so few permissions that the workload constantly errors. It means granting only necessary actions, on necessary scope, for durations and under conditions appropriate to the task.

A practical approach is starting from each task rather than from pre-built role names.

Suppose the **report-export-prod** job performs:

1. Read data from an approved report view.
2. Create an output file in the service's storage area.
3. Write logs and processing status.
4. End the execution session.

From there, build a permission table:

| Task | Permissions to evaluate | Expected scope | Not granted by default |
|---|---|---|---|
| Read report data | Read approved view | Exact data object | Read entire database |
| Export output | Create or write output per design | Service's output area | Delete other services' data |
| Write logs | Send logs or events per deployment mechanism | Designated log destination | Delete or modify log history |
| Read needed config | Read permitted config items | Exact namespace or object | Read all secrets in environment |

Do not add administrative rights merely to avoid analyzing permission errors. If it is unclear which permissions are needed, investigate specific requirements in a test environment and refine the model.

### 2.1. Three questions for each permission

For every proposed permission, ask:

- **Why is it needed?** Which task does it link to?
- **Where is it needed?** Can resource, environment, or tenant be scoped?
- **How long is it needed?** Standing for runtime or only during a single change?

If a permission cannot be tied to an approved need, that permission is a candidate for removal or clarification.

### 2.2. Consider data, not only technical operations

Read permissions are not always low risk. A service account with read-only access that can read all sensitive data still carries a large blast radius.

Similarly, write permissions to an output area can affect downstream systems if consumers trust the written contents. Examine where resources sit in the processing flow and who consumes the outputs.

When platforms support it, restrict by data object, view, namespace, or business boundary. Verify actual protective effectiveness and related permissions; do not assume naming a view or prefix blocks all other access paths.

## 3. Assigned permissions and effective permissions

A direct role list is an input, not a conclusion about actual access capability.

Effective permissions can be affected by:

- Policies assigned directly to the identity.
- Group or role memberships.
- Permissions inherited from parent scopes.
- Policies attached to resources.
- Permissions delegated via another identity.
- Boundaries, conditions, or deny rules.
- Session state, credentials, and caching mechanisms.
- Controls at the target system itself.

How these layers combine depends on the platform. No single permission-addition or deny-precedence formula applies uniformly to every system.

### 3.1. Example where direct permissions look narrow yet effective permissions are broad

A service account is assigned only a reader role on one resource. However, it also belongs to a group granted administrative permissions at a parent scope.

If the platform's authorization mechanism allows such inheritance, actual access capability can exceed the direct reader role. Exporting only resource-level role assignments will miss this grant path.

Another example: an account is allowed to retrieve credentials of a more privileged identity. Current permissions do not directly say “system admin”, yet indirect access paths can lead to administrative actions.

### 3.2. Permission grant paths must be verified

When reviewing a sensitive permission, record:

- Where the permission originates.
- Over which scope it applies.
- Which conditions are actually evaluated.
- Whether intermediate identities or trust relationships exist.
- What verification evidence exists at the target system.

Concluding “no direct admin role remains” is insufficient if another path achieves equivalent capability.

### 3.3. Network and permissions are complementary layers

Restricting connection sources can reduce reachability, yet does not replace authorization.

A workload inside an allowed network still needs appropriate permissions. If that workload is hijacked, an attacker can leverage its network position to send requests under the assigned identity.

Conversely, a request blocked at the network layer does not prove the target's authorization policy properly constrains access. Testing must distinguish which layer caused the denial.

## 4. Separating permissions by task and environment

A common design flaw is using one service account for deployment, migration, and runtime.

| Phase | Typical needs | Risk if shared with runtime |
|---|---|---|
| Build | Read code, fetch dependencies, create artifacts | App may reach unneeded build resources |
| Publish | Write artifacts to approved repository | Runtime workload could alter content to be deployed |
| Deploy | Update workloads and deployment configs | Application flaw could become infrastructure change |
| Migration | Modify data structures per plan | Runtime could damage schema outside processing needs |
| Runtime | Execute business functions | Typically needs narrower, stable permissions |
| Emergency maintenance | Authorized actions in special situations | Emergency rights become standing privileges |

Separating identities ties each permission set to its own duty, owner, active duration, and evidence. Deployment identities also need protection because they can influence workloads and runtime identities.

### 4.1. Separate production from other environments

Identities used in development should not implicitly access production. Having the same service name does not mean environments share the same trust level.

A usable model:

- Dedicated runtime identity for production.
- Dedicated identities for testing.
- Production deployment identity controlled via workflows.
- Migration permissions available only when executing approved changes.

Exact separation levels depend on architecture, yet boundaries must be clear and verifiable. Do not copy production credentials into lower environments for testing convenience.

### 4.2. Time-bound when appropriate

Standing tasks need sufficient permissions for normal operations. Rare or highly privileged tasks should be evaluated for time-bound or on-demand permission grants, if the platform supports it.

JIT can reduce privilege lifetime, yet does not replace restricting actions and resources. System-wide admin rights granted briefly can still cause major impact during that window.

Clarify what expires: the permission grant, ability to fetch credentials, or the credentials themselves. They do not always share the same lifecycle.

### 4.3. Do not blindly implement JEA via an all-powerful script

The idea of allowing only a limited set of administrative actions can help automated tasks. However, a script exposing only a few parameters that can still be edited or command-injected can still open paths to the executing process's privileges.

To enforce operational limits effectively, control inputs, executable code, who can edit code, and permissions of the executing component. Calling something “limited automation” does not create a security boundary on its own.

## 5. Identifying administrative rights and indirect escalation paths

Sensitive permissions do not consist only of reading, writing, or deleting data. Capabilities to control identities, configurations, or executable code can create equivalent impact.

| Capability | Why special scrutiny is needed |
|---|---|
| Grant roles or alter policies | Can expand own or other principals' permissions |
| Read or export credentials | Can use another identity |
| Use or impersonate another identity | Can acquire delegated identity's permissions |
| Attach privileged identity to workload | Can place rights into an environment someone else controls |
| Edit code, scripts, or artifacts run under high privilege | Can alter behavior of privileged processes |
| Edit deployment configs or task parameters | Can alter execution flows or data targets |
| Manage keys protecting data | Can affect data access or availability |
| Delete or disable audit mechanisms | Can reduce detection and investigative capability |

These paths lead to privilege escalation only when necessary conditions exist. Inspect trust models, related permissions, and enforcement mechanisms; do not infer exploitability solely from a permission name.

### 5.1. Example of an impact chain

Suppose a deployment identity is allowed to update configs of a workload running under a privileged service account. If it can introduce arbitrary code into the workload without additional blocking controls, it can influence actions performed under the runtime identity.

In that case, reviewing only the deployment account's data permissions is incomplete. Examine workload modification rights and the privilege level of the identity attached to that workload.

~~~mermaid
flowchart LR
    A[Deployment identity] -->|Can edit deployment| B[Workload]
    B -->|Uses assigned identity| C[Runtime service account]
    C -->|Has granted permissions| D[Sensitive resource]
~~~

The diagram illustrates a relationship to analyze, not a claim that every deployment permission enables exploiting every runtime permission.

### 5.2. Owners must not implicitly self-approve privilege increases

Owners are accountable for the account's usage need, yet granting additional permissions requires proper resource authority and separation of duties policies.

Separate clearly:

- Requester explains the need.
- Owner confirms alignment with the service.
- Authorized party approves access scope.
- Custodian or administrator implements.
- Verifier confirms outcomes per risk requirements.

Not every change needs the same number of manual steps. Approved rules can be automated, yet applicability conditions and decision evidence must be preserved.

## 6. Illustrative policy model

Below is example data describing permission intent. **This is not syntax for cloud IAM, a database, or any specific PAM product. Do not apply directly to systems.**

~~~yaml
permission_intent:
  subject: svc-report-export-prod
  environment: production
  purpose: Export approved reports
  allowed_operations:
    - action: read
      resource: reporting.approved_export_view
    - action: create_report
      resource: report-output/reporting-export/
    - action: append_event
      resource: telemetry/report-export
  operations_not_justified:
    - manage_identity
    - grant_permissions
    - modify_database_schema
    - read_unrelated_secrets
    - delete_other_service_outputs
  decision_references:
    request: request-demo-072
    owner_acceptance: acceptance-demo-018
    resource_approval: approval-demo-033
  review:
    trigger: Service or permission change
    next_due: Per internal policy
~~~

The **operations_not_justified** list documents unneeded actions. It is **not an executed deny policy script**.

To turn intent into actual controls, you must:

1. Map each action to real platform permissions or roles.
2. Identify resources and boundaries actually supported by the platform.
3. Check inherited permissions, resource policies, and delegation paths.
4. Apply changes through change control workflows.
5. Verify authorization results at the target system.
6. Retain configuration versions and verification evidence.

### 6.1. Built-in roles or custom roles?

Built-in roles reduce management overhead but may be broader than needed. Custom roles can be narrower, yet increase maintenance, testing, and change-tracking responsibilities.

Decisions should weigh:

- Actions genuinely required.
- Ability to scope resources.
- Excess permissions inside the role.
- Stability and testability.
- Governance mechanisms when permissions or services change.

Do not pick a role solely by names like “viewer”, “operator”, or “service user”. Inspect contents and how the role applies in the specific system.

### 6.2. Conditions have value only when enforced

A condition like “production only” or “registered workloads only” must be evaluated by the platform using trustworthy attributes.

If the subject itself can edit the label or attribute used to grant permissions, assess boundary-bypass potential. Likewise, writing a condition in a ticket does not mean the system enforces that condition.

When a platform lacks support for a necessary boundary, restructuring resources, splitting identities, adding control points, or recording time-bound exceptions may be required. Do not claim a constraint is in place when the underlying mechanism cannot enforce it.

## 7. Permission granting and modification workflow

### Step 1 — Confirm identity and owner

Identify account ID, workload, environment, owner, and custodian. Do not rely solely on display names because same-named accounts can exist across different systems.

### Step 2 — List tasks and resources

Every permission must tie to a specific task. Distinguish runtime permissions from resource creation, deployment, or emergency handling permissions.

### Step 3 — Assess scope and impact paths

Examine direct permissions, inheritance, trust relationships, ability to manage other identities, and effects on workloads with higher privileges.

### Step 4 — Approve via proper authority

Record requester, rationale, scope, duration, and approver. For non-standard permissions, record exceptions and a privilege-reduction plan.

### Step 5 — Deploy traceably

Apply configurations via change control. If using declarative configs, know which version is deployed, not merely what sits in the code repo.

### Step 6 — Verify with the actual identity

Test required functionality and boundaries that must deny. Know which service account tests actually run under.

### Step 7 — Monitor and review

Record effective permissions, test evidence, and review due dates. Consumer or environment changes must trigger reviews when appropriate.

## 8. Verifying permissions

A workload running successfully only proves it has enough permissions for the executed code paths. It does not prove the permission set is minimal.

Combine **allow tests** and **deny tests**.

### 8.1. Test matrix for the report export job

| Scenario | Expected result | What to verify |
|---|---|---|
| Read approved report view | Allow | Correct account, exact object |
| Create report in approved area | Allow | Correct resource boundary |
| Read out-of-scope data | Deny | Denied by proper authorization |
| Write to another service's area | Deny | No unintended inherited permissions |
| Modify data schema | Deny | Not misusing migration identity |
| Grant permissions to itself | Deny | No unneeded policy management path |
| Read secrets not belonging to service | Deny | No broad or indirect read access |
| Use production identity from unapproved workload | Deny per design | Verify trust relationship and credential issuance path |

Do not perform destructive operations on production just to prove a permission is denied. Use test environments, mock resources, or platform-appropriate policy evaluation mechanisms.

### 8.2. Distinguish enforcement results from simulation

A simulation tool can help analyze policies, yet may not cover all real controls: network, target system, session state, or environmental conditions.

Conversely, a real request can fail because a resource does not exist or parameters are invalid, rather than because permissions blocked it.

When recording evidence, state:

- Testing tool or method.
- Subject used.
- Action and resource.
- Control layer evaluated.
- Result and limitations of the conclusion.

“Request failed” is weak evidence without knowing the failure cause.

### 8.3. Pseudocode for permission testing

The example below is conceptual pseudocode in a test environment; not calls to a real API:

~~~text
subject = test_identity("svc-report-export-prod")

assert_allowed(
    subject,
    action = "read",
    resource = "reporting.approved_export_view"
)

assert_allowed(
    subject,
    action = "create_report",
    resource = "test-report-output/reporting-export/sample"
)

assert_authorization_denied(
    subject,
    action = "read",
    resource = "unrelated_dataset"
)

assert_authorization_denied(
    subject,
    action = "grant_permissions",
    resource = "test_identity_scope"
)
~~~

Denial assertion helpers must distinguish authorization denials from connection failures, input errors, or nonexistent resources. Using an administrator's credentials instead of the service account invalidates all conclusions about the account under test.

### 8.4. Evidence must not contain secrets

Store references to accounts, policies, test resources, outcomes, and timestamps. Do not place passwords, bearer tokens, private keys, or secret-bearing connection strings in test logs.

When investigating credential issuance failures, prefer metadata and properly sanitized event codes. Do not enable debug logging that leaks credentials just to make identity verification convenient.

## 9. Permission reviews and detecting permission drift

Permission drift occurs when actual permission state diverges from approved or expected state.

Examples:

- An administrator grants a broad role while troubleshooting and forgets to revoke it.
- The account gets added to a group with inherited permissions.
- A resource moves into a scope with a different policy.
- A role's contents change.
- A new pipeline uses the account outside registered consumers.
- Emergency permissions persist beyond their approved window.

Reviews should not just ask owners “are you still using the account?”. Examine **which permissions remain necessary** and **through which paths they are granted**.

### 9.1. Combine desired state, actual state, and observed activity

These three sources answer different questions:

| Source | Answers | Limitations |
|---|---|---|
| Approval records or desired config | Which permissions were approved? | May not reflect actual deployment |
| Actual config and effective permissions | What can the account currently do? | Requires analyzing all grant paths |
| Usage telemetry | Which actions were observed? | Does not prove all unobserved permissions are redundant |

Reconciling all three detects missing permissions, excess permissions, and process deviations.

### 9.2. Do not remove permissions solely because they were unseen over a short window

A task may run only quarterly, on events, or during recovery. Logs may be incomplete, have short retention, or miss certain actions.

Unobserved permissions are a signal to investigate. Before revoking, confirm with the owner, check consumers, activity schedules, and impact. For high-risk permissions, prioritize moving to on-demand grants rather than keeping them standing.

### 9.3. Exceptions must be bounded

If a legacy system does not yet support sufficiently narrow authorization, exception records should specify:

- Which permissions are broader than needed.
- Why they cannot yet be narrowed.
- Owner and authority accepting the exception.
- Expiration date and review milestone.
- Enforceable compensating controls.
- Root-cause remediation plan.

Heightened monitoring helps detect abuse, yet does not turn broad permissions into least privilege. Accurately describe residual risk.

## 10. Revoking permissions and rotating credentials

Revoking permissions and rotating credentials solve different problems.

- Rotation changes or reissues authentication material.
- Permission revocation changes the capability to perform actions.
- Disabling accounts or terminating trust relationships impacts usability of the identity.
- Ending existing sessions or issued credentials may require separate mechanisms.

Changing a secret does not fix an overly broad policy. Deleting a role also does not guarantee all already-issued sessions or credentials lose validity immediately.

### 10.1. Verifiable permission revocation workflow

1. Identify the exact permission, grant path, and resource.
2. Confirm need has ended or a remediation decision exists.
3. Assess impact on consumers.
4. Revoke at the appropriate permission grant source.
5. Check related sessions, tokens, or credentials per platform mechanism.
6. Retest actions previously allowed.
7. Confirm still-needed functions remain working.
8. Save changes, outcomes, and remaining issues.

Policy propagation delays, caching, and token lifetimes depend on the system. Verify empirically and consult platform docs when implementing; do not assume a universal fixed delay applies everywhere.

### 10.2. When credentials are suspected compromised

Simultaneously examine permission scope, ability to keep obtaining credentials, active sessions, and actions that occurred.

If you only change a password while a compromised source can still obtain fresh credentials, abuse can continue. If you only narrow one role while another delegation path exists, risk is also incompletely addressed.

Containment follows incident response authority, coordinating with owners and custodians to understand impact. In emergencies, escalation paths must not force every action to wait on a single individual.

## 11. Real-world scenario: runtime account with migration permissions

### Context

A reporting application uses a service account to read data and generate output. During initial deployment, the engineering team used the same account to create database schemas.

After deployment, schema-modification permissions were retained because “we might need them on the next upgrade”. Credentials were vaulted and rotated per process, so the team assumed risk was controlled.

### Analysis

Vaulting and rotation improve credential management, yet do not alter permissions. If the application is hijacked, an attacker may gain migration rights that runtime does not need.

Actual permissions must be determined, because role names or initial descriptions may be incomplete. Also check who can retrieve credentials, change pipelines, and edit application configs.

### Remediation plan

**Separate duties.** The runtime identity keeps only permissions needed for reporting functions. Migrations use a dedicated identity via a controlled change workflow.

**Narrow scope.** Runtime reads only approved data and writes output to the service's area. Grant no policy or other identity management rights without justified need.

**Constrain migrations.** Assess resource scope and grant duration per platform capability. Do not let change-execution rights become standing application privileges.

**Verify.** In a test environment, confirm runtime still exports reports and is denied schema-modification operations. Test using the exact identity, not a deployer's account.

**Deploy and monitor.** Execute planned changes, test consumers, watch for errors, and confirm excess permissions were revoked across relevant grant paths.

### Evidence needed

- Runtime permission needs confirmed by owner.
- Resource scope approvals.
- Before-and-after configs or change references.
- Allow and deny test results.
- Actual identity used in testing.
- Post-deployment confirmation results.
- Remaining exceptions and remediation deadlines, if any.

## 12. Common pitfalls

### Granting admin to resolve every permission error

This may make errors vanish while hiding actually needed permissions. Investigate denied actions, map needs, and inspect scopes instead of keeping broad roles.

### Checking only directly assigned permissions

Groups, inherited roles, resource policies, and delegation relationships can create additional permissions. Reviews must uncover effective grant paths.

### Using the same account for unrelated workloads

Hard to tell which permission belongs to which need, hard to revoke, and hard to distinguish behavior during investigations. Evaluate splitting by duty, environment, and owner boundaries.

### Treating read permissions as always safe

Permissions to read sensitive data or credentials can have severe consequences. Inspect resource contents and scope, not just action names.

### Docs state prohibited, yet system has not blocked it

Intended policy is not enforced policy. Map configurations, check effective permissions, and verify at target systems.

### Tests pass using administrator credentials

That outcome does not prove the service account has the right permissions. Each test must confirm the identity and credential retrieval path.

### Testing only allowed paths

A running workload does not prove absence of excess permissions. Test critical deny boundaries using appropriate methods.

### Believing short-lived tokens equal narrow permissions

Short-lived tokens can still carry broad permissions. Manage duration and scope separately.

### Removing permissions without checking sessions and other grant paths

Active sessions, inherited policies, or delegation relationships may persist. Revocation must cover related mechanisms and include target readback verification.

## 13. Practical exercise

A catalog synchronization service has three tasks:

- Read an approved source dataset.
- Update the service's own catalog.
- Send status to the monitoring system.

The service account currently has admin permissions on the data source, write access to all team storage areas, and read access to all environment secrets.

Work on simulated data and resources:

1. Build a subject, action, resource, and condition matrix for each task.
2. Identify permissions lacking business justification.
3. Separate runtime permissions from deployment or maintenance permissions.
4. List indirect grant paths needing inspection.
5. Design at least two allow tests and three deny tests.
6. Specify evidence to retain after changes.
7. State how to handle cases where a needed boundary is unsupported by the platform.

### Assessment hints

A good solution does not merely swap an “admin” role for a smaller-sounding role name. It must specify retained actions, resource scopes, and checked grant paths.

Secret read permissions should be narrowed to items actually needed by the workload, or issuance mechanisms changed if appropriate. If secrets are unnecessary for a task, do not retain permissions just in case.

Deny tests can include out-of-scope data access, writing to another service's area, and modifying the account's own permissions. Distinguish authorization denial results from errors caused by nonexistent test resources.

If the platform does not yet support needed limits, redesign boundaries or record time-bound, owned exceptions. Do not claim least privilege is achieved while broad unneeded permissions persist.

## 14. Self-check questions

**1. Does storing credentials in a vault give the service account fewer permissions?**

No. Vaults control credential storage and issuance. Permissions at target systems still must be designed and managed separately.

**2. Why look at effective permissions instead of only direct roles?**

Because permissions can arrive from multiple sources such as groups, inheritance, resource policies, and delegation relationships. Another grant path can make actual scope broader than expected.

**3. Why should runtime identities not retain migration permissions by default?**

Runtime usually does not need schema changes or system administration. Sharing increases blast radius if the app is hijacked and blurs per-phase accountability.

**4. Does a task running successfully prove least privilege?**

No. It only proves sufficient permissions for the actions executed. Actions that must be denied and other grant paths must also be verified.

**5. Can all permissions absent from recent logs be deleted automatically?**

No. Check log coverage, workload schedules, recovery activities, and owner confirmation before deciding.

**6. Does deleting a role guarantee all existing tokens expire immediately?**

Cannot be assumed generally. Revocation effectiveness depends on the system's policy, session, and token mechanisms; verify per platform.

**7. Can owners self-approve all permissions for their accounts?**

No. Owners confirm service need; permission approvals must follow resource authority and separation of duties requirements.

**8. Why examine who can use or control a service account?**

Because rights to retrieve credentials, use the identity, modify workloads, or alter trust relationships can open paths to exercise the account's permissions even without holding those permissions directly.

## 15. Key takeaways

Service account permissions must be justified by actual tasks, resources, conditions, and lifecycles. Well-managed credentials are one part of PAM; effective permission scope and identity control paths are equally vital.

A verifiable control model knows where permissions come from, who approves them, which workloads use them, and how to confirm permissions were revoked. Least privilege must manifest in actual system capabilities, not merely in role names or ticket descriptions.
