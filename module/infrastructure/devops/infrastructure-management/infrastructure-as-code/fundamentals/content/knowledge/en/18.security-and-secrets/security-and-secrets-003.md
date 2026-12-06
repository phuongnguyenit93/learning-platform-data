# Separating Proposal, Approval, and Execution Permissions in Critical Environments

Infrastructure as Code (IaC) changes can create, modify, replace, or delete resources serving users. In critical environments like production, if a single person or pipeline can write code, approve it, and execute the change without independent oversight, a misconfiguration or hijacked account can have severe consequences.

Separating proposal, approval, and execution permissions (separation of duties) reduces the chance that a single actor can push risky changes into critical environments on their own. The proposer describes the change; the reviewer evaluates the code and plan; an authorized person or mechanism approves it; and the pipeline uses a dedicated execution identity to apply it. Each role holds only the permissions it needs and leaves auditable evidence.

In the `DEVOPS_IAC_FUNDAMENTALS` module, this control connects secret management, identity, state, plans, and CI/CD workflows. The goal is to ensure changes are executed with the right code, in the right environment, within the approved scope, and remain traceable afterward.

## 1. Why Separate Responsibilities?

IaC makes infrastructure changes reviewable like source code changes, yet the permissions required to run IaC commands carry heavy impact. A production apply pipeline may have permissions to create networks, modify firewalls, change IAM, delete databases, or read state containing sensitive data.

If the same identity can edit code, approve, and apply, the remaining controls can easily be bypassed by mistake or intent. Separation of duties creates multiple independent checkpoints:

- The proposer cannot grant themselves production deployment permissions simply by editing the pipeline.
- Reviewers can catch out-of-scope changes, overly broad permissions, or destroy/replace operations.
- Approvers confirm impact and deployment timing under their authority.
- The execution identity is only granted permissions when the pipeline meets conditions and holds valid approval.
- Logs record who proposed, who reviewed, who approved, and which identity executed.

Separation of duties does not mean every operation requires multiple people clicking buttons. Some checks can be automated via policies; low-risk changes can use a streamlined workflow. The level of control should match the impact, data sensitivity, and criticality of the environment.

## 2. Four Roles in the Change Workflow

A common model distinguishes proposer, reviewer, approver, and execution identity. Depending on organization size, one person may wear multiple hats in lower-risk environments, but production should enforce independent oversight for critical permissions.

| Role | Primary Responsibility | Permissions to Grant | Permissions to Restrict |
|---|---|---|---|
| Proposer | Create branch/pull request, describe rationale and scope of change | Read repository, create branches, submit pull requests, run unprivileged checks | Self-approving production changes or using production apply credentials |
| Reviewer | Read diffs, evaluate design, security, dependencies, and plans | Read code, plans, and check results; request changes | Direct edits using deployment permissions if outside duties |
| Approver | Authorize change according to policy, risk, and release schedule | Approve protected environments or change requests | Arbitrarily altering plan contents after approval |
| Execution identity (executor) | Run apply via authorized pipeline or service | Minimum API permissions required for deployment scope | Arbitrary interactive login, editing code, or self-approving |

The executor is typically a service account, workload identity, or role assumed temporarily by the pipeline. It is not the proposer's personal account. Separating this identity helps constrain credentials and ties execution actions to a specific job.

### Technical Review and Business Approval

These two activities have different objectives:

- **Technical review** examines code, plans, dependencies, security, resilience, and architectural fit.
- **Change approval** confirms that risk, impact, timing, ownership, and operational readiness are accepted.

One person can serve as both reviewer and approver if policy permits, but criteria and authority must be clearly defined. For high-impact changes such as IAM, network boundaries, encryption keys, or production databases, organizations may require sign-off from both the service owner and security/operations teams.

## 3. Proposal, Review, Approval, and Execution Flow

The change flow should pass through stages with clear boundaries. The proposer creates the content; automated checks and reviews evaluate it; the approval gate confirms the plan; and only then does the pipeline obtain the identity with apply permissions.

```mermaid
flowchart TD
    A[Proposer creates Pull Request] --> B[Format, validate, lint, and policy checks]
    B --> C[Generate plan for target environment]
    C --> D[Reviewer evaluates diff and plan]
    D --> E{Passes technical review?}
    E -- No --> F[Request changes]
    F --> A
    E -- Yes --> G[Approver confirms change]
    G --> H{Approved?}
    H -- No --> I[Halt or defer deployment]
    H -- Yes --> J[Protected deployment job]
    J --> K[Obtain short-lived execution identity]
    K --> L[Apply exact approved plan]
    L --> M[Verify, record audit, and notify]
```

The pipeline must ensure failed check branches cannot reach the apply job. Approval must not be a merely informational step; it must be a technical condition enforced by the CI/CD system or execution service before granting deployment permissions.

## 4. Different Permissions Between Plan and Apply

Plan and apply have different permission requirements. Plan typically needs to read state, query providers, and evaluate data sources; apply additionally needs permissions to create, update, or delete resources. Not every provider can run a plan purely with read-only permissions, as certain inspection APIs or data sources may require more specific permissions. Nevertheless, identities should still be separated and granted the minimum permissions possible.

### Identity for Code Checks

Jobs like format, validate, lint, and static analysis typically do not need credentials to access the cloud or production state. Running them in a secret-free environment reduces blast radius if malicious code or dependencies are introduced in a pull request.

### Identity for Plan

Plan may need to:

- read state from the backend for the right workspace;
- read resource details via providers;
- query necessary data sources;
- read minimal variables and secrets to evaluate configuration;
- write plan artifacts to controlled storage.

Where possible, use a read-only plan identity against target resources. Separate backend and provider permissions so a bug in a plan job does not automatically grant permission to delete infrastructure.

### Identity for Apply

Apply needs permission to modify the target resource group and environment. Restrict permissions by account/project, region, resource scope, and API action. Do not use an organization-wide admin role for every pipeline when narrower roles can be created.

The apply identity should only be granted after the approval gate, for a short duration, and strictly for the specific job. When the job completes or fails, temporary credentials expire; do not store long-lived keys on runners or in repositories.

## 5. Separating User Identities and Pipeline Identities

Users authenticate to Git hosting, CI/CD, or IaC management platforms with personal identities. Pipelines authenticate to the cloud with dedicated workload identities. The two identity layers should be linked in audit trails, but should not share a single long-lived secret.

### Prefer Workload Identity and Short-Lived Credentials

Where supported by the platform, use OIDC federation or workload identity mechanisms so pipelines receive short-lived tokens and exchange them for appropriate roles. Trust policies should restrict token issuers, repositories, branches/tags, workflows, environments, or audiences as supported by the platform.

Example authorization principles:

- jobs from untrusted pull requests only run checks without secrets;
- production plan jobs can only be triggered from protected branches or workflows;
- apply jobs only receive the production role when valid approval exists;
- tokens expire quickly enough for the run and cannot be reused arbitrarily.

If long-lived access keys are unavoidable, store them in a secret manager, restrict permissions and usage scope, rotate periodically, and revoke when no longer needed. Do not place access keys in `.tf` files, `.tfvars`, shell scripts, or runner images.

### Prevent Untrusted Pull Requests from Accessing Production Secrets

Pull requests from forks or untrusted branches may contain modified pipeline code, scripts, or dependencies. If that job is given production secrets, malicious code can read or exfiltrate them.

Separate unprivileged check jobs from jobs requiring secrets. Only jobs running on trusted code sources, inside protected environments, and meeting review conditions should access deployment credentials.

## 6. Protecting Plan Artifacts and Binding Approval to Exact Contents

Approvers need to see the exact changes that will be applied. With Terraform, pipelines can generate a saved plan, store the artifact, and apply that exact file after approval.

```shell
terraform plan -out=tfplan
terraform show -no-color tfplan
```

After approval, the deployment job runs:

```shell
terraform apply tfplan
```

Saved plans prevent the apply job from generating a new plan whose contents differ from what was reviewed. However, plan files can contain sensitive information and must be protected like state.

### Binding Plans to Deployment Context

Artifacts should be linked with:

- commit SHA or source code version;
- reviewed pull request/change request;
- environment, workspace, and backend;
- Terraform, provider, and dependency lock file versions;
- variable sets and configurations used to generate the plan;
- pipeline run ID, creation timestamp, and approver;
- artifact hash or identifier to verify integrity if supported by the platform.

The apply job must download the exact approved artifact, verify metadata, and disallow replacement with user-uploaded files. If code, variables, workspace, or the plan change, a new plan must be generated and re-reviewed/re-approved.

### State Changes Between Plan and Apply

Terraform can reject a saved plan if state has changed since the plan was created. This is an important safeguard against applying changes based on stale state. When encountering a stale plan error, the pipeline must halt, generate a new plan, and require re-evaluation if contents changed.

Approval should not be treated as a blanket license for every plan in the same pull request. Approval is bound to specific content and context.

## 7. Approval Gates and Protected Environments

CI/CD platforms commonly provide protected environments, deployment approvals, or required reviewer rules. These mechanisms can block deployment jobs until an authorized person approves.

When configuring approval gates, determine:

- which environments require approval, such as staging or production;
- which groups or individuals hold authority;
- whether the proposer is allowed to self-approve their own changes;
- how many approvals are needed and whether independent reviewers are required;
- whether approval is invalidated when commits or artifacts change;
- whether change windows or deployment expiration times apply;
- what conditions revoke approval or cancel the job.

For production, prevent the pull request author from satisfying all approval requirements themselves. Use CODEOWNERS, branch protection, required reviewers, or protected environments depending on the platform. Also check repository admin permissions, as users with policy-bypass permissions can weaken the workflow.

### Approval Does Not Replace Automated Policy

Humans can miss details or fail to recognize dangerous configurations. Policy as code can block disallowed conditions, such as:

- opening administrative ports to the Internet;
- creating resources without standard encryption;
- granting wildcard or overly broad administrative permissions;
- deleting databases or keys marked protected;
- deploying into unauthorized accounts/regions;
- missing owner, environment, or data classification tags.

Policy gates and approvals are two distinct layers. Policies check automatable rules; approvals confirm risk and authority for a specific change. A policy pass does not mean a change is approved, and approval should not allow bypassing mandatory policies without an exception process.

## 8. Separating Permissions by Environment and Risk Level

Development, test, and production should not share a single apply identity with identical permissions. Critical environments require clear permission and data boundaries.

| Environment | Developer Permissions | Pipeline Permissions | Approval Controls |
|---|---|---|---|
| Development | Can plan/apply in sandbox within assigned scope | Dedicated identity, permissions limited to dev resources | Team review or lightweight approval depending on risk |
| Test | Can propose changes and view results | Test job has permissions on test resources | Automated checks and team owner when needed |
| Staging | Primarily propose and review | Dedicated staging identity | Approval per release process |
| Production | No direct apply permissions by default | Dedicated production identity, granted only to protected jobs | Independent review, policy gate, and authorized approval |

Isolation can be implemented using separate cloud accounts/projects, separate roles, separate backends/state, controlled workspaces, and separate secret scopes. Workspaces alone do not replace IAM or network boundaries.

### State Backend Permissions Must Also Be Separated

State can contain sensitive attributes. People with read access to production state can access data they do not need for daily work. Therefore:

- separate state read permissions from state write permissions where supported by the backend;
- allow only appropriate jobs to access production state;
- do not share backend credentials across environments;
- protect plan artifacts and state backups similarly to primary state;
- log access and modifications as supported by the backend.

## 9. Example Permission Matrix

A simple matrix helps teams define the permissions granted to each role:

| Action | Proposer | Reviewer | Approver | Plan job | Apply job |
|---|---:|---:|---:|---:|---:|
| Read source code | Yes | Yes | Yes | Yes | Yes |
| Create/edit pull request | Yes | Optional | Not needed | No | No |
| Run format/validate | Yes | Yes | Not needed | Yes | Can re-verify |
| Read plan artifact | Optional | Yes | Yes | Creates | Reads approved artifact |
| Approve production | No self-approval | Per policy | Yes | No | No |
| Read production state | Not by default | As needed | Not by default | Yes if needed for plan | Yes if needed for apply |
| Modify production resources | Not directly | Not directly | Not directly | No | Yes, within role scope |
| Modify policy/branch protection | Not by default | Not by default | Not by default | No | No |

This matrix is a reference template, not a fixed authorization scheme for every organization. Explicitly determine administrative permissions for CI/CD, repositories, cloud IAM, and secret managers, since those administrative permissions can allow bypassing other controls.

## 10. Audit Trail and Traceability

During an incident or audit, the organization must be able to reconstruct the chain of events: who proposed, who reviewed, who approved, which pipeline generated the plan, and which identity applied it.

A change record should link:

- pull request or change request ID;
- commit SHA and review comments;
- format, validate, lint, policy, and test results;
- plan artifact, hash/ID, workspace, and creation timestamp;
- approver identity and approval timestamp;
- pipeline run ID and cloud identity used;
- apply logs, verification results, and post-deployment status.

Audit logs should be stored in a location with restricted write permissions, appropriate retention, and searchability. Executors should not have permission to modify or delete audit evidence of their own runs if avoidable.

Do not write secrets, tokens, or private keys to logs. If you need to prove a secret version was used, log metadata or the version ID rather than the secret value.

## 11. Emergency and Break-Glass Procedures

Some incidents require production changes faster than standard release workflows allow. Break-glass is a special access mechanism for handling emergencies, not a daily shortcut.

A break-glass procedure should specify:

- clear activation criteria, such as a severe service-impacting incident;
- who has authority to grant or confirm emergency access;
- a dedicated identity with bounded permissions and short lifetime;
- strong authentication and recording of reason, ticket, and operator;
- restricting actions to the scope necessary to restore service;
- immediate alerts to operations/security teams;
- post-incident independent review and immediate revocation once finished.

If an emergency change is made directly outside IaC, update the code to reflect the desired state or plan to bring the infrastructure back under standard management. Then run plan, review, and reconcile drift. Do not let emergency exceptions linger as unmanaged configurations.

Break-glass must not completely bypass auditing, authentication, or scope limits. If pre-action approval must be shortened, post-action review and mandatory reporting are required.

## 12. Common Risks When Separating Permissions

| Risk | Consequence | Control Measure |
|---|---|---|
| One person self-proposes, self-approves, and self-applies | Loss of independent oversight | Required reviewers/approvers and protected deployments |
| Untrusted pull request granted secrets | Malicious code can extract credentials | Separate unprivileged jobs from deployment jobs |
| Using personal credentials to apply production | Hard to revoke, hard to trace, and permissions may be too broad | Use dedicated workload identity for pipelines |
| Plan approved but a different file applied | Executes unreviewed changes | Bind approval to artifact, commit, workspace, and hash |
| Approval remains valid when commits change | Post-review content may differ from approved content | Require fresh approval when commits or plans change |
| Apply job holds cloud-wide admin permissions | A pipeline bug can cause widespread impact | Environment- and resource-scoped roles, least privilege |
| Approvers can bypass all policies | Mandatory security rules are neutralized | Separate policy enforcement from approvals and control exceptions |
| No audit trail | Cannot determine who executed a change | Link PR, approval, run ID, identity, and logs |
| Break-glass never revoked | Emergency privileges persist long-term | Short-lived credentials, expiration, and mandatory post-review |

## 13. Recommended Practice Workflow

When designing an IaC change workflow for production, follow these steps:

1. Classify environments and identify high-criticality resources.
2. Define proposer, reviewer, approver, and executor roles; specify when independent individuals are required.
3. Protect branches, workflows, and environments with appropriate administrative permissions.
4. Run format, validate, lint, and policy checks in jobs without production apply permissions.
5. Generate plans from specified commits, backends, workspaces, and production variables.
6. Store plan artifacts securely, attach metadata, and present exact contents to reviewers.
7. Require approval bound to the exact plan; invalidate approval if commits or artifacts change.
8. After approval, the pipeline obtains a short-lived workload identity with minimal apply permissions.
9. Apply the exact artifact, verify results, and retain the audit trail.
10. For emergencies, use bounded break-glass with alerting and post-incident review.

## 14. Self-Check

For a production change opening a network port and updating IAM permissions, answer:

- Who is the proposer and who is responsible for technical review?
- Who holds authority to approve changes affecting networking and IAM?
- Does the format/validate job need cloud credentials?
- What permissions does the plan identity need and what permissions does the apply identity need?
- How do we ensure untrusted pull requests cannot read production secrets?
- How is approval linked to the commit and plan artifact?
- If state changes after approval, does the workflow force generating a new plan?
- Which logs prove who approved and which pipeline identity executed the apply?
- During an emergency, how is break-glass granted, bounded, and revoked?

Separating proposal, approval, and execution permissions turns the IaC workflow into a verifiable chain of controls. By combining dedicated identities, least privilege, protected plan artifacts, policy gates, and audit trails, organizations reduce the risk of unauthorized production changes while maintaining controlled deployment velocity.
