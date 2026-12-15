# Cloud privileged account

## Lesson objectives

In the **Privileged Accounts** chapter, a cloud privileged account is an account or principal capable of performing privileged actions in a cloud environment. That subject may be an administrator, a federated identity from an external system, a service account, or an automated workload.

Within **Privileged Access Management (PAM)**, identities, permissions, trust relationships, credentials, and permission-usage sessions must all be managed. This lesson focuses on inventory, least privilege, JIT/JEA, vaulting, credential rotation, and evidence for audits and incident response.

After this lesson, you can:

- Distinguish administrative principals from resource containers such as accounts, subscriptions, or projects.
- Analyze privileges at the control plane, data plane, and indirect authorization paths.
- Design access for humans and workloads by scope, time, and task.
- Explain limitations of MFA, short-lived credentials, and role revocation.
- Determine how to link a cloud action to its subject, session, and approved request.

## 1. Clarifying the word "account" in cloud environments

The word "account" can refer to two different objects:

| Usage | Meaning | Conceptual example |
| --- | --- | --- |
| Access account or principal | Subject that is authenticated and authorized | Administrator, service identity, federated principal |
| Resource container and governance scope | An organizational unit for resources, policies, or billing | Cloud account, subscription, or project depending on platform |

These containers do not have identical semantics across providers. Examine the platform's concrete model rather than directly swapping names inside an authorization design.

In this lesson, **cloud privileged account primarily refers to a privileged subject**. When referring to resource containers, the lesson uses "resource scope" or explicitly names account, subscription, or project.

An identity is considered privileged when it can perform sensitive actions, such as:

- Managing identities, roles, policies, or trust relationships.
- Creating, modifying, or deleting production resources.
- Reading or exporting sensitive data on a large scale.
- Reading secrets or using data-protection keys.
- Modifying networking, auditing, backups, or recovery mechanisms.
- Assigning strong identities to workloads or changing code running under those identities.

Privileges do not reside only in a role named "Administrator". Evaluate every capability that can create equivalent impact.

## 2. Cloud has multiple permission layers to view together

### 2.1. Control plane: managing resources and configuration

The control plane is the layer used to create and control resources, policies, or service configurations.

Example:

- Creating virtual machines, altering service configurations, or deleting clusters.
- Modifying IAM policies, networking, and trust relationships.
- Creating snapshots/copies or restoring resources.
- Configuring audit destinations and protection mechanisms.

A principal with strong control-plane permissions may not be granted direct data-read permissions, yet can still have paths affecting data via configurations, identities, or snapshots. That capability depends on the actual service and protections.

### 2.2. Data plane: using service data and functions

The data plane is the layer performing operations such as:

- Reading or writing objects in storage buckets.
- Querying databases.
- Reading secret values.
- Sending, receiving, or processing messages.
- Performing authorized cryptographic operations on a key.

The two layers may use different authorization mechanisms. Resource management permissions do not automatically equal data-read permissions, nor should they be treated as completely independent if paths exist to grant additional permissions or create copies.

### 2.3. Organization, identity, and financial administration

Beyond individual resources, cloud platforms have broader administrative layers:

- Organizational structure and resource hierarchy.
- Identity providers and federation mechanisms.
- Policies applied at parent scopes.
- Billing, quotas, or resource usage conditions.
- Deployment tools and security platforms.

Financial permissions do not automatically grant data access, yet some operations can affect service availability or continuity. Inventory each capability rather than inferring from job titles.

## 3. Common privileged subject types

| Group | Permission usage paths | Risks to watch |
| --- | --- | --- |
| Cloud administrators | Console, CLI, API, or admin tools | Standing permissions, multi-environment access, copied credentials |
| IAM or org administrators | Managing roles, groups, policies, federation | Self-elevation, granting onward permissions, altering trust boundaries |
| Platform or bootstrap identities with very high privileges | Initialization, recovery, platform-specific operations | Huge blast radius, rarely used yet needing emergency accessibility |
| Service and workload accounts | APIs, jobs, controllers, applications | Long-lived credentials, excess permissions, unclear owners |
| Deployment pipelines | Assuming roles then modifying production | Untrusted code or workflows reaching release permissions |
| External principals | Identity federation, delegation, or vendor access | Broad trust relationships, unclear duration and sponsor |
| Security, backup, or vault tool identities | Collecting, protecting, restoring resources | Can access wide data or weaken protections |

Names and permissions of root identities or bootstrap accounts vary by provider. Do not equate them with operating system `root` accounts inside virtual machines.

An account signing into the console may also assume multiple different roles. The initial subject, assumed role, and principal appearing in target audits must be linked rather than recording only one login name.

## 4. How is privilege scope constructed?

A principal can gain permissions through multiple paths:

```text
Initial identity
       |
       +--> Directly granted permissions or roles
       |
       +--> Groups and inheritance relationships
       |
       +--> Federation / delegation to assume another principal
       |
       +--> Policies attached to resources
       |
       +--> Ability to modify workloads or authorization mechanisms
                         |
                         v
             Effective capability set on resources
```

Effective permissions are not always simple addition. Platforms may apply conditions, permission boundaries, multi-level policies, and specific evaluation rules. Verify the exact mechanism of each service.

### 4.1. Parent scopes can broaden permissions unexpectedly

A role assigned at the organization or parent scope can affect many child resources according to the platform's inheritance model.

If a team only reviews roles assigned directly to one resource, it may miss permissions coming from another level. Conversely, do not assert all roles inherit identically across every service.

### 4.2. Permission to grant onward access is a critical privilege

The following capabilities must be evaluated separately:

- Assigning a strong role to oneself or another subject.
- Editing trust policies to accept other principals.
- Attaching a high-privilege identity to a workload.
- Modifying code or configuration of a high-privilege workload.
- Managing credentials of another principal.
- Changing secret storage locations or secret access policies.

A narrowly named role can still open paths to broad permissions if it contains these capabilities.

### 4.3. Resource labels do not by themselves create security boundaries

Labels or tags can be used in policies where the platform supports them. However, if users can arbitrarily edit the very tags deciding permissions, the boundary can be weakened.

Control both authorization conditions and the ability to alter input data for those conditions.

## 5. Why do cloud privileged accounts easily create wide-area impact?

### One credential can control many resources

Strong API credentials or sessions can be used via automation tools to affect resources in bulk within permission scope. There is no need to open interactive sessions on each server individually.

### Permissions can cross trust boundaries

A principal in a test environment might have a path to assume a production role if trust relationships are overly broad. An incident in a less sensitive area can affect a more sensitive one.

### State changes rapidly

Resources, workloads, and bindings can be created or deleted by automation. A static inventory quickly ceases to describe the system fully if not updated with changes.

### The control plane can affect protection and recovery capabilities

Permissions to edit audits, alter backup policies, modify network configs, or manage keys can affect incident detection and recovery.

Anti-deletion or backup-protection mechanisms create boundaries only according to actual service capability and configuration. Do not treat a feature's name as proof that all administrators are unable to weaken it.

### The console is only one of many access paths

Protecting console login does not cover CLI, API keys, tokens, SDKs, pipelines, and delegated principals. PAM controls must cover actual permission-usage paths.

## 6. Inventorying cloud accounts and permissions

An inventory should answer the following questions:

| Group | Details to establish |
|---|---|
| Subject | Human, workload, federated principal, or special account |
| Owner | Accountable individual or team, sponsor, and incident contact |
| Purpose | Task requiring permissions, required resources, and actions |
| Scope | Organization, tenant, account, subscription, project, or specific resources per platform |
| Effective permissions | Roles, groups, conditions, inherited permissions, and other grant paths |
| Credential | Credential type, issuer, lifetime, revocability, and distribution locations |
| Trust relationships | Identity source, accepted subjects, conditions, and who can edit policies |
| Usage paths | Console, CLI, API, workload, intermediary tools, and exception paths |
| Evidence | Source audit, target audit, session identifiers, and log protection locations |
| Lifecycle | Review date, termination conditions, revocation method, and dependency handling |

Do not record passwords, secret keys, or tokens in inventory tables.

Permissions at external identity providers must also be inventoried. If someone has no direct cloud role yet can edit groups or federated apps leading to a cloud admin role, that person still holds a path impacting privileges.

## 7. Least privilege and administrative boundaries

### 7.1. Write requests in terms of actions and resources

Requests like "need cloud admin permissions" should be clarified, for example:

> Application A team needs to update application A's service version in production, view related status, and perform defined operational actions.

From there, distinguish permissions not inherently required:

- Managing all of IAM.
- Reading other applications' secrets.
- Altering audit configurations.
- Deleting backups.
- Managing organization-wide data-protection keys.

### 7.2. Separating environments and duties

Separation directions may include:

- Production and development environments.
- Application deployment and identity administration.
- Platform administration and reading business data.
- Creating backups and deleting or altering backup protection policies.
- Executing operations and managing evidence.

Separation levels must fit platform capabilities. Merely creating two differently named roles establishes no boundary if the first role can assign itself the second role.

### 7.3. Combining policies across layers

Cloud platforms may support limits at organization, identity, session, or resource scopes. These can reduce the risk of a local role expanding permissions unintentionally.

Specify who can modify each layer, which services policies apply to, and what exceptions exist. Do not assume an organization-level rule covers every data plane or every access path.

## 8. Human access: identity federation, MFA, JIT, and JEA

### Identity federation

Federating with a central identity system supports lifecycle management and reduces the need to create many standalone accounts. However, still control:

- Which groups or claims map to cloud roles.
- Who can edit mappings and policies.
- Whether users have local accounts or other credentials to bypass the flow.
- What happens when the source identity is disabled.
- Which target sessions or tokens remain valid.

### MFA

MFA strengthens human authentication steps. Verify enforcement mechanisms across console, role-assumption flows, and actual command-line tools.

A single MFA check at the source does not prove every API credential enforces the same condition. Independent credentials or an already-issued session may have different lifetimes and verification mechanisms.

### JIT

Just-in-Time limits how long administrative permissions are granted or used per task. Requests should specify resources, actions, justification, and duration.

Upon expiration, define how roles, tokens, sessions, and new credential requests are handled. Revoking a binding does not automatically invalidate every already-issued session instantaneously.

### JEA

Just Enough Administration limits the administrative capability set. In cloud environments, this principle can be implemented via narrow roles, API policies, or controlled task interfaces.

Permission to restart one service differs from permission to modify every resource in a project. At the same time, permission to edit configuration or code of a powerful workload can create impact beyond the task's label.

JIT and JEA in this lesson are design principles; not every provider has features with the exact same names or identical behavior.

## 9. Workload access and credential management

### 9.1. Use dedicated identities per task

Pipelines, services, and controllers should have identities aligned with appropriate workload, environment, and task boundaries. Do not use personal administrative accounts as credentials for automated execution.

A build pipeline does not inherently need the same permissions as a production release flow. Untrusted code or jobs must be isolated from contexts able to receive production permissions.

### 9.2. Short-lived credentials and federation

When supported by the platform, workloads can receive time-bound credentials based on runtime identity or attestations from a trusted source.

Verify:

- Attestation issuer.
- Accepted subjects.
- Intended audience of the attestation.
- Lifetime and conditions for exchanging or using credentials.
- Effective permissions of the target principal.
- Who controls the runtime or workflow generating the attestation.

Do not grant broad trust relationships to every workload merely because target credentials are short-lived. If the runtime is compromised and continues being issued new credentials, permission-abuse risk persists.

### 9.3. When long-lived keys or secrets are still required

Some integrations require long-lived credentials. In those cases:

1. Have a clear owner and purpose.
2. Store and distribute via a vault or appropriate secret management mechanism.
3. Restrict permissions and usage scope.
4. Control copies in configurations, tools, and job outputs.
5. Rotate on schedule in coordination with dependents.
6. Revoke upon suspected exposure or end of need.
7. Confirm the old credential has been handled per platform mechanism.

Updating a value in the vault does not prove every application has switched to the new credential. Similarly, blocking secret-retrieval permissions does not invalidate copies retrieved earlier.

## 10. Example: release permissions for application A

A hypothetical system has a protected release flow for application A. That flow needs to update service A in production.

The following description expresses **control intent, not a deployment configuration for a specific provider**:

```yaml
principal:
  purpose: application-a-production-release
  type: federated-workload
  owner: application-a-operations

trust:
  accepted_source: approved-release-identity-provider
  accepted_subject: protected-application-a-release-workflow
  intended_receiver: production-credential-service

permissions:
  scope: application-a-production
  capabilities:
    - update-application-release

lifecycle:
  credential: short-lived
  access: limited-to-accepted-release-context
  revocation: covers-future-issuance-and-issued-access

evidence:
  correlate:
    - workflow-run-id
    - artifact-digest
    - target-principal-id
    - credential-session-id
    - cloud-audit-event
```

When translating into real configuration, check:

- Does the target role contain IAM management permissions or resources outside application A?
- Can the principal attach another strong identity to a workload?
- Who can edit the workflow, trust policies, and production environment?
- Do untrusted jobs have a path to receive the same role?
- Can credentials be extracted from a shared runtime?
- Do audits link actions to the exact run and artifact?
- Does revocation handle both new credential issuance and already-issued access?

If only the request mentions a narrow scope while the actual role still holds broad permissions, the design misses its goal.

## 11. Very high-privilege accounts and emergency access

Some platforms have root identities, bootstrap accounts, or special administrative capabilities used for specific operations. Identify their exact roles per platform.

Management directions include:

- Restrict usage to defined purposes.
- Protect authentication factors and recovery mechanisms.
- Define accountable owners and access conditions.
- Have alerts and post-use reviews.
- Test accessibility in recovery scenarios per plan.
- Manage exceptions and separate evidence.

Avoid circular dependencies that render emergency plans unusable when primary components fail. For example, if recovery credentials are retrievable only through the very identity system experiencing an outage, the organization needs a controlled alternative.

Emergency plans must still enforce limits and accountability. Never turn these accounts into daily operational shortcuts.

## 12. Evidence and monitoring of cloud privileges

Cloud environments typically have multiple audit sources. Design correlation across them:

```text
Initial human or workload
            |
            v
Authentication event / source identity proof
            |
            v
Role assumption or credential issuance event
            |
            v
Target cloud principal and session
            |
            v
Actions on control plane or data plane
```

Useful information includes:

- Identifiers of source subject, target principal, and session.
- Related access request ID, incident ID, or run ID.
- Role, conditions, and scope granted at that point in time.
- Resource, action, outcome, and timestamp.
- Changes to policies, trust relationships, credentials, and auditing.
- Connection source alongside context useful for investigation.

Network addresses or client-supplied session names are only part of the evidence. Do not use a mutable field to conclude with certainty who acted.

### Behaviors requiring review

- Granting strong roles outside workflows or expected scope.
- Creating new credentials for a sensitive principal.
- Altering trust policies across environments.
- Modifying audit configuration or log storage destinations.
- Accessing secrets, data copies, or resources outside the task.
- Workload identities exercising inappropriate IAM administrative permissions.
- Using emergency identities.

These events need context; they do not automatically prove malicious behavior. Legitimate recovery or approved changes may occur yet still require cross-checking.

### Protecting logs and sensitive data

Define appropriate access permissions, storage locations, and evidence protection mechanisms. If the same principal can perform operations and delete all related evidence, investigative capability is weakened.

Do not log full secret keys, passwords, or tokens. Some audit sources do not automatically cover all data-plane activity; specify exact observability rather than inferring from "auditing is enabled".

## 13. Permission revocation and incident response

Suppose an administrative credential is discovered in pipeline output.

### Step 1: Determine scope

Clarify which principal owns the credential, what scope it is valid over, how long it existed, and where it may have appeared. Cross-check policies and permissions at the relevant time, not only current state.

### Step 2: Prevent further access

Depending on urgency and platform mechanisms, it may be necessary to restrict the suspected principal, credential issuance path, trust relationship, or runtime.

Stopping credential printing in logs fixes only future leakage; it does not revoke the already-exposed credential.

### Step 3: Handle issued permissions

Check keys, tokens, sessions, and related target credentials. Some granted access may have independent lifetimes or revocation mechanisms.

Do not assume disabling the source identity immediately invalidates every target token. Confirm system behavior and apply suitable supplementary controls.

### Step 4: Find resulting changes and impact

Within investigation scope, check:

- New principals, keys, or credentials.
- Modified roles, policies, and trust relationships.
- Workloads, tasks, or configurations able to maintain persistence.
- Accessed data, secrets, and copies.
- Changes to auditing, networking, keys, and recovery capability.

Revoking only the initial credential can miss access paths created afterward.

### Step 5: Recover and confirm

Preserve necessary evidence, fix root cause, remediate untrusted runtimes or configurations, and reissue minimal appropriate permissions. Confirm legacy access paths have been handled while checking operational impact.

No events appearing in an incomplete log source is insufficient to prove no unauthorized access occurred.

## 14. Self-assessment scenario

An organization has the following design:

- Administrators sign into the console via a centralized identity system with MFA.
- Several people still keep long-lived API keys of the administrative cloud account.
- Test pipelines can assume the production deployment role.
- The deployment role is allowed to modify application resources, assign roles, and edit audit configurations.
- Pipeline tokens have a short lifetime.
- The team believes MFA and short-lived tokens control all risks.

### Analysis

**Inconsistent access paths:** MFA on the console does not prove long-lived API keys face the same conditions.

**Weak environment boundaries:** test pipelines can reach production permissions.

**Deployment permissions exceed task:** permissions to assign roles and alter auditing enable privilege expansion or evidence weakening.

**Duration alone is insufficient:** pipelines can still request new tokens if trust relationships remain unchanged; short-lived tokens do not fix overly broad permission scope.

### Improvement direction

- Inventory and handle long-lived administrative credentials alongside dependencies.
- Narrow trust relationships to protected release flows.
- Separate permissions by application, environment, and task.
- Remove IAM or audit administration permissions from deployment roles when unneeded.
- Protect runtimes, workflows, and configurations governing permission issuance.
- Link source subjects, credential issuance events, and target actions.
- Define how to block new issuance and handle issued sessions and tokens during incidents.

Changes must be coordinated to preserve operations and recovery. Do not delete credentials with unclear dependencies and treat disruption as unavoidable.

## 15. Key takeaways

- A cloud privileged account is a principal with sensitive capabilities; distinguish it from resource containers named account, subscription, or project.
- Privileges can reside in the control plane, data plane, IAM, workloads, secrets, keys, and recovery capabilities.
- Evaluate direct, inherited, and federated permissions as well as abilities to grant onward permissions or modify stronger workloads.
- MFA and short-lived credentials are important components yet do not replace least privilege, JIT/JEA, and trust-relationship controls.
- Vaulting and rotation must manage distribution, dependencies, credential copies, and revocation.
- Evidence must link **source subject, target principal, session, permissions, resources, actions, and revocation outcome**.
