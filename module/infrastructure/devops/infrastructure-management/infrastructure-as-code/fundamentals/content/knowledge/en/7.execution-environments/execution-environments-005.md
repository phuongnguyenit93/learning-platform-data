# Read Permissions for Preview and Write Permissions for Apply

In an Infrastructure as Code (IaC) workflow, previewing changes and applying changes are two activities with very different impact levels. When previewing, the operator needs to read configuration, state, and current resource information to build a plan. When applying, the tool can create, modify, replace, or delete resources in the target environment.

Therefore, execution environments should separate identities and permissions for preview/plan from those for apply. Preview steps typically use read permissions on cloud resources; apply steps use write permissions scoped strictly to approved changes. This separation reduces the risk of a pull request or check job accidentally altering infrastructure, while keeping tight control over who can perform impactful actions.

## 1. Distinguishing Preview from Apply

**Preview (preview/plan)** is the process of computing what changes the tool intends to make by comparing the declarative configuration against state and data read from the platform. With Terraform, `terraform plan` typically:

- Reads configuration files and input variables.
- Reads current state from the backend.
- Calls providers to refresh resource metadata and read required data sources.
- Compares known state with desired state.
- Produces a list of planned actions such as create, in-place update, replace, or destroy.
- Can save the plan to a file for human review and subsequent use by the apply job.

**Apply** is the step that executes the actions in the plan. The tool calls vendor APIs to modify resources, waits for operations to complete, reads back required information, and updates state. Depending on the changes, apply can create new resources, alter configurations, replace servers, update permissions, or delete resources.

| Activity | Goal | Permissions on target resources |
|---|---|---|
| Preview/plan | Understand projected impact | Primarily read and list permissions on resources, metadata, and status queries |
| Apply | Execute the approved plan | Read permissions plus required create, update, replace, or delete permissions |
| Post-apply verification | Confirm results | Typically read permissions for status, service checks, and telemetry |

Read and write permissions here refer to resource management APIs. A plan command may still require write access on the backend to acquire or release a state lock. Separate backend permissions from cloud resource mutation permissions to accurately understand actual privilege levels.

## 2. Permissions Required for Running Preview/Plan

A plan job needs enough permissions to read required data and compute the plan. Depending on the provider and resource types, read permissions may include:

- Listing resources within permitted projects, subscriptions, accounts, or regions.
- Reading attributes of VMs, networks, subnets, firewalls, databases, storage, and load balancers.
- Reading metadata, status, tags, versions, and dependency relationships.
- Reading IAM or policy details to evaluate current configuration when required by the plan.
- Reading data sources and platform details referenced in the configuration.
- Reading state from the backend and accessing credentials required by the provider.

Not every resource uses the same permission set. For example, a network plan may need permissions to describe VPCs, subnets, and routes; an IAM plan may need permissions to read roles, policies, and trust relationships. Determine permissions based on the APIs actually called by the provider rather than granting broad administrative privileges simply to avoid missing-permission errors.

### Read Permissions Do Not Mean Zero Side Effects

Plan usually does not modify managed resources, but the entire preview process should not be assumed completely write-free or side-effect-free:

- Backends supporting locking may need to write a lock record when the plan starts and delete it when finished.
- Providers or data sources may issue read API calls, generate query load, or incur platform charges depending on billing models.
- Certain external data sources or programs invoked by the configuration can execute commands on the runner. If that code has side effects, read-only cloud permissions cannot prevent local changes or changes in external systems.
- Plugins, providers, and scripts are executable code inside the pipeline environment; their sources and versions must be controlled.

Accordingly, plan jobs must run vetted code in controlled runners and receive only necessary credentials. For pull requests from forks or untrusted sources, do not automatically inject secrets or cloud credentials with access to sensitive environments.

## 3. Permissions Required for Running Apply

Apply requires permissions to execute the exact actions in the plan. A single change may require multiple permission groups:

| Change type | Potentially required permissions |
|---|---|
| Create network and subnets | Create networks, subnets, routes, associations, and related components |
| Update security group/firewall | Read and modify rules within permitted scope |
| Create server | Create instance, attach network interfaces, volumes, profiles, or roles |
| Update server | Modify provider-supported attributes; may require replace or recreate permissions |
| Manage identities | Create or update permitted roles, policies, and trust relationships |
| Delete resources | Delete exact resource types and scope approved |
| Update data services | Modify database, storage, or backup policy configurations per plan |

Apply permissions must follow the principle of least privilege:

- Restrict by account, project, subscription, region, and resource group.
- Permit only actions genuinely needed by the IaC workload.
- Separate production permissions from dev and staging.
- Separate plan identities from apply identities.
- Restrict permissions to create or modify IAM, policies, keys, and trust relationships to what is necessary; these are typically high-impact permissions.
- Avoid using organization-wide admin credentials across all pipelines.
- Prefer short-lived credentials or workload identity over long-lived access keys.

Do not infer apply permissions solely from the resource name. Changing an attribute can force a provider to replace the entire resource; thus, a plan might require create and delete permissions even if the original request was merely "update configuration." Reviewers must inspect the exact actions before approving.

## 4. Distinguishing Provider Permissions from State Backend Permissions

A Terraform pipeline typically interacts with at least two independent protection zones:

1. **Provider credentials:** permission to call cloud or target service APIs to read and modify resources.
2. **Backend credentials:** permission to read, write, and lock state in remote storage.

These two permission sets serve different purposes. A plan job may only need read permissions on cloud resources while still needing permission to create/delete lock records in the backend. An apply job needs permission to update state after modifying resources. If state cannot be written after resources have changed, actual infrastructure and state can fall out of sync.

| Task | Provider / resource API | State backend |
|---|---|---|
| Plan | Read resource details and data sources | Read state; may create/delete lock |
| Apply | Read and modify resources per plan | Read state, lock, and write new state |
| Verification | Read resources and service status | Usually no state write needed; access only when reconciling |

The backend should have independent access controls, encryption at rest and in transit, backups, audit logs, and appropriate locking. Do not grant broad state read access to unnecessary users or jobs, as state can contain sensitive values even when terminal output masks certain attributes.

Do not disable state locking to work around permission errors or avoid waiting on locks. Grant proper lock/unlock permissions for the backend and handle stale locks through controlled procedures. Running concurrent applies against the same state without locking can corrupt consistency.

## 5. Separating Identities in CI/CD

A common design uses separate identities per stage:

| Job | Identity | Primary permissions |
|---|---|---|
| Code and static policy checks | Runner with no cloud credentials or minimal permissions | Read repository, run formatter/linter/scanner |
| Plan for non-sensitive environments | Plan role | Read resources and state; required backend locking permissions |
| Plan for production | Production plan role | Read exact production resources and production state; no resource mutation permissions |
| Apply dev/staging | Environment-specific apply role | Modify resources in the corresponding environment and write state |
| Apply production | Production apply role | Restricted mutation permissions, granted only to the job after approval |
| Verification | Verification role | Read status, run health checks, and query telemetry |

Separate identities ensure audit logs identify which job read or modified resources. When a pipeline shares a single credential across all steps, it is very hard to constrain a plan job's impact or prove that apply was properly gated.

With platforms supporting OIDC or workload identity federation, CI/CD can obtain short-lived credentials tied to repository, branch, environment, or workflow identity. Trust conditions should tightly restrict token issuers—for instance, allowing only protected branches or approved production environments.

If static access keys are used, store them in the CI/CD secret store, rotate them per policy, and keep them out of configuration files, logs, or artifacts. Never pass credentials from a plan job to an apply job as plain strings or files downloadable by unauthorized users.

## 6. Preview, Approval, and Apply Workflow

A reference workflow for Terraform:

```mermaid
flowchart TD
    A[Pull request] --> B[Lint, validate, and policy check]
    B --> C[Plan role: read resources and state]
    C --> D[Generate saved plan]
    D --> E[Review diff and impact]
    E --> F{Approved?}
    F -- No --> G[Request edits]
    G --> A
    F -- Yes --> H[Apply role: scoped write permissions]
    H --> I[Apply exact saved plan]
    I --> J[Verify resources and services]
    J --> K[Record results]
```

Basic commands used in these steps:

```bash
# Preview/plan job using a resource read-only identity
terraform init
terraform validate
terraform plan -out=tfplan

# Reviewer or pipeline inspects the plan
terraform show tfplan

# Apply job runs only after approval and uses an identity with write permissions
terraform apply tfplan
```

These are illustrative commands; credential provisioning must be configured separately per job. Do not export plan credentials into variables reusable by apply. Apply must use an identity granted write permissions only after valid approval.

### Preserving the Approved Plan

If a pipeline uses a saved plan, the artifact should be bound to:

- The reviewed commit SHA.
- The workspace or state and target environment.
- The Terraform/OpenTofu version and provider lock file.
- The input variables and configuration values used to generate the plan.
- The approver or approval rule and approval timestamp.

The apply job should execute the exact approved saved plan. If configuration, state, or inputs change and invalidate the plan, generate a new plan and require re-review. Never apply a stale plan merely because it was previously approved.

Saved plans can contain sensitive data. Store them in an artifact store with access controls, retention limits, and audit logging; do not commit them to Git, attach them to public pull requests, or print full sensitive contents into logs.

## 7. Example Permission Scopes by Environment

Suppose a team has three environments: `dev`, `staging`, and `production`. Permissions can be designed as follows:

| Identity | Dev | Staging | Production |
|---|---|---|---|
| Developer plan | Read resources, read state, and backend lock as needed | Read permitted resources | No access or read-only on specific request |
| CI plan | Read resources and state | Read resources and state | Read resources and state via production plan role |
| CI apply | Write dev resources, write dev state | Write staging resources, write staging state | Never automatically receives production permissions |
| Production apply job | Not needed | Not needed | Granted only after approval, restricted write access and production state write |
| Auditor | Read scoped logs and evidence | Read scoped logs and evidence | Read audit logs and reports, no apply permissions |

Roles can share a policy template, but must be scoped to the respective account or resource group. Do not rely on a pipeline variable `environment=production` as the sole guard controlling permissions; effective permissions must be enforced at the IAM/cloud and trust policy level.

## 8. Controlling Pull Requests and Untrusted Code Sources

Plan jobs typically run on pull requests, yet code inside a pull request can alter workflows, providers, data sources, or scripts. Therefore, granting production read access to every pull request requires careful consideration.

Key safety principles:

- For pull requests from forks or untrusted contributors, run formatters, linters, validation, and static policies without providing cloud secrets.
- Run credentialed plans only when the code source, workflow, and submitter satisfy organizational trust criteria.
- Use isolated runners or ephemeral execution environments for jobs accessing state or cloud APIs.
- Limit production read access when unnecessary; use test environments or mocked data for initial checks.
- Protect workflow files, actions/plugins, providers, and scripts invoked during the job.
- Prevent artifacts or outputs generated by untrusted code from automatically flowing into privileged apply jobs without provenance verification.

Read permissions can still expose sensitive details: resource metadata, internal names, network layouts, policies, tags, and service attributes. Thus, read-only does not mean public. Restrict who can view plan outputs, logs, and state.

## 9. Verification and Auditing After Apply

After apply, use a read-only verification identity to check:

- Resources exist or were updated in the right account, project, region, and environment.
- Critical attributes match requirements and the approved plan.
- No out-of-scope changes or unexpected resource deletions occurred.
- State was written successfully and can be read back.
- Health checks, smoke tests, logs, metrics, and alerts show the service operating normally.
- Audit logs correlate the action with the apply identity, pipeline run, commit, and execution timestamp.

The verification identity needs only read permissions and required service query access. Do not use the apply role merely to inspect post-deployment results. If verification uncovers drift or errors, submit a new change request and plan through the normal workflow; never grant extra permissions to a job just because a previous apply failed.

## 10. Common Mistakes When Separating Preview and Apply Permissions

| Mistake | Consequence | Fix |
|---|---|---|
| Using one write-capable role for both plan and apply | Preview jobs or pull request code could modify infrastructure | Separate plan role and apply role |
| Assuming plan needs no backend write permissions | Plan fails when backend must create/delete locks | Grant minimal backend locking permissions separately |
| Using account-wide admin role to avoid permission errors | Excessive blast radius if the pipeline is compromised | Identify needed APIs and scope by resource/environment |
| Sharing credentials between dev and production | Errors or malicious code in dev can impact production | Separate identities and trust policies per environment |
| Apply generates a fresh plan post-approval without re-review | Actual actions may differ from the approved plan | Apply the exact saved plan or require re-approval |
| Saving saved plans in public artifacts | Exposure of sensitive details | Protect artifacts and restrict access windows |
| Running plans on untrusted PRs with cloud credentials | Malicious code can exfiltrate info or call read APIs | Withhold secrets; use isolated runners and trusted flows |
| Disabling state locking so pipelines run in parallel | State can be overwritten or corrupted | Enable locking and coordinate concurrency |
| Using the apply role for post-deployment verification | Unnecessary privileges used broadly | Create a read-only verification role |

## 11. Permission Design Checklist

- [ ] Plan and apply use separate identities.
- [ ] Plan has only read permissions on target resources and backend permissions needed to read/lock state.
- [ ] Apply has write permissions strictly for resources in its assigned environment.
- [ ] Provider credentials and backend credentials are managed separately.
- [ ] State backend has access control, encryption, audit logs, backups, and locking.
- [ ] Production apply requires approval and is enforced via IAM/environment protection.
- [ ] Short-lived credentials are preferred; secrets never appear in logs or repositories.
- [ ] Saved plans are bound to the reviewed commit, state, environment, and tool versions.
- [ ] Untrusted pull requests never receive sensitive credentials.
- [ ] Post-apply verification uses read permissions and retains evidence.

Separating read permissions for preview from write permissions for apply makes IaC workflows much easier to govern. When identities, provider permissions, backend permissions, and plan artifacts are managed distinctly, teams can let many reviewers inspect changes while ensuring only approved jobs can modify infrastructure.
