# Separating Permissions for Plan and Apply Jobs When Supported by the Platform

In a Terraform CI/CD workflow, the `plan` job and the `apply` job serve different purposes and therefore require different identities and permissions. The plan job reads state, queries existing infrastructure, and produces a change plan. The apply job creates, updates, or deletes resources, then writes the new state. Whenever the platform supports it, grant plan a read-only infrastructure role and grant apply a role with modification permissions strictly within the approved scope.

Separating permissions reduces blast radius if a pull request, runner, or verification step is compromised. Untrusted source code should never have deployment permissions. A reviewed plan should only be applied by an apply-privileged job after passing approval and policy gates.

Within module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, CI/CD connects HCL changes to a controlled plan/apply workflow. This lesson in the **CI/CD Integration** chapter focuses on permission boundaries between the two jobs, short-lived credential issuance, backend state access, plan artifact protection, approvals, stale plan handling, and limitations when platforms do not support separate per-stage credentials.

## 1. Why Separate Plan and Apply Permissions?

Terraform performs distinct operations across a deployment workflow:

- Reading configuration, modules, and providers.
- Reading current state from the backend.
- Refreshing resources via provider read APIs.
- Reading data sources and external dependencies.
- Computing proposed changes and generating a plan.
- Once approved, calling APIs to create, update, or delete resources.
- Writing the new state and releasing the lock.

A plan-only job needs no permissions to create or delete infrastructure when the architecture supports separating permissions. The apply job needs permissions to modify resources and update state. If both jobs share one role with broad administrative privileges, exploiting a source check or plan step can lead directly to infrastructure modification.

### 1.1. Goals of Each Job

| Job | Goal | Key Permissions |
|---|---|---|
| Plan | Read config, state, and remote infrastructure; compute changes | Read provider APIs, read state, backend lock operations |
| Policy/review | Evaluate plan and enforce rules | Read plan artifacts and policy metadata |
| Approval | Authorize change for deployment | Approval rights per protected environment |
| Apply | Execute the exact approved plan | Read APIs, modify resources, read/write state, and lock operations |

The plan job should not hold provider permissions to create/update/delete resources. The apply job should not run on every pull request; it triggers only after the plan is reviewed and deployment conditions are met.

### 1.2. Permission Boundaries to Separate

There are at least three permission planes:

1. **Provider permissions:** rights to call APIs of the cloud or service managed by Terraform.
2. **Backend permissions:** rights to read state, write state, create/delete locks, or access backend objects.
3. **Pipeline permissions:** rights to read the repository, obtain OIDC tokens, download artifacts, approve environments, and launch jobs.

Separating the provider role while leaving the plan job with resource write/delete access through another credential defeats permission separation. Likewise, separating the provider role while granting pull requests read/write access to production state still leaves significant risk.

## 2. Identifying Required Permissions for Plan

Plan needs current state to compute actions. By default, Terraform refreshes managed resources and reads required data sources before generating a plan.

A plan role typically needs:

- Read permissions on resources within the module or stack scope.
- Describe/list/get API permissions required for provider refresh.
- Read permissions for data sources used in configuration.
- Read state permission on the backend.
- State lock acquire and release permissions per backend mechanism.
- State decryption permissions if the backend uses a dedicated encryption key.
- Read permissions for external dependencies referenced during plan.

A plan role should not have:

- Permissions to create, update, or delete resources.
- Permissions to modify IAM policies or role assignments.
- Permissions to write secret values if plan does not need them.
- Permissions to delete state or alter backend configuration.
- Permissions to assume unrelated administrative roles.

### 2.1. Plan Is More Than Reading HCL

A `terraform plan` command can call providers to refresh resources and query data sources. For instance, a network module may need to read VPCs, subnets, route tables, and security groups. A compute module may read images, subnets, or cluster details.

If a data source calls an API requiring special permissions, the plan role needs those read permissions too. Therefore, you cannot derive full plan permissions merely by listing resource types in HCL; consider providers, data sources, modules, and backends.

### 2.2. Plan May Need to Write Lock Metadata

Reading state and writing locks are two distinct operations. The backend may require the plan job to create, update, or delete lock metadata to prevent two concurrent Terraform operations on the same state.

For example, with an S3 backend using a lock file, the plan role may need:

- Read the state object.
- Read, create, and delete the lock file object.
- List the required prefix in the bucket if needed by the backend.
- Decrypt state via KMS if configured.

Permission to write a lock file does not mean the job may overwrite the state object. Restrict resource ARNs and prefixes separately for the state key and lock file. Other backends use different locking mechanisms; grant permissions matching the exact backend in use.

### 2.3. Avoid Reducing Plan Permissions by Disabling Default Refresh

Do not default to `-refresh=false` simply to make a plan role easier to grant. Skipping refresh can hide out-of-band changes outside Terraform and base decisions on outdated state.

If an offline plan is needed for a specific purpose, document its limitations explicitly and never substitute it for standard deployment planning in real environments.

## 3. Identifying Required Permissions for Apply

The apply job executes approved actions. Beyond read permissions needed by providers to refresh and verify resources, the apply role needs mutation permissions for exact resource types within exact scopes.

An apply role typically needs:

- Create/update/delete for managed resources.
- Read/describe/list so providers verify state and finish operations.
- Permissions to associate resources with IAM roles or service identities if required by configuration.
- Permissions to update backend state.
- Permissions to acquire and release locks.
- State encryption/decryption permissions if the backend uses KMS or equivalent.

Do not grant account-wide admin permissions just because a module provisions a handful of resources. Scope actions, resource ARNs, tag conditions, projects, subscriptions, folders, or resource groups wherever supported.

### 3.1. Restricting Dangerous Permissions

Some API actions carry high impact even inside small modules:

- Assigning roles or policies to other principals.
- Creating access keys or credentials.
- Modifying trust relationships.
- Deleting databases, volumes, or buckets containing data.
- Modifying routes, firewalls, or security groups.
- Modifying encryption keys or key policies.
- Deleting state objects or backup versions.

For privilege-escalating permissions such as `iam:PassRole`, role assignments, or service account impersonation, allow only explicitly defined roles. Avoid wildcards across all roles or resources without specific justification.

### 3.2. Apply Must Not Regenerate Plans After Approval Without Review

When using saved plans, the apply job should apply the exact reviewed artifact. If the apply job generates a new plan with different credentials or inputs, changes may differ from what was approved.

If the plan is no longer valid, generate a new plan and require re-review. Do not silently fall back to applying without a saved plan just to let the pipeline finish.

## 4. Separating Provider Roles from Backend Roles

The provider role manages cloud resources. The backend role manages state and locks. The two roles can be granted separately, even when used inside the same job.

Example:

| Identity | Plan Job | Apply Job |
|---|---|---|
| Provider plan role | Read remote resources and data sources | Not needed |
| Provider apply role | Not needed | Read and modify approved resources |
| Backend plan role | Read state, lock operations | Not needed |
| Backend apply role | Not needed | Read/write state, lock operations |
| Artifact reader | Write plan artifact per pipeline policy | Read exact approved artifact |

Some platforms use a fixed backend identity or manage state access internally instead of issuing per-job roles. In those cases, treat backend permissions as an explicit boundary and ensure untrusted jobs cannot access production state.

### 4.1. Example Permissions for an S3 Backend

Suppose the state object sits at key `network/terraform.tfstate` in a dedicated state bucket using a lock file. Permissions can be scoped in principle as:

| Operation | Plan Backend Role | Apply Backend Role |
|---|---|---|
| Read state object | Yes | Yes |
| Write state object | No | Yes |
| Read lock file | Yes | Yes |
| Create lock file | Yes | Yes |
| Delete lock file on unlock | Yes | Yes |
| List bucket | Only required prefix | Only required prefix |
| KMS decrypt | Yes if state uses KMS | Yes |
| KMS Encrypt/GenerateDataKey | May be needed to write lock file if lock file uses SSE-KMS; pure plan does not write state object | Yes if backend uses SSE-KMS for state or lock file |

This is a conceptual model. Exact permissions depend on Terraform version, lock file options, workspace key structure, encryption, and backend behavior. Backends using DynamoDB or other services require different lock permissions.

### 4.2. Do Not Share One Broad State Role Across Every Pipeline

A role with read/write access to the entire state bucket can expose or corrupt state across multiple environments. Restrict:

- Dedicated buckets or containers for Terraform.
- Prefixes or keys by stack and environment.
- List permissions restricted to needed prefixes.
- Environment-specific KMS keys.
- State read rights separate from resource admin rights where platform-supported.

State holds internal data and can contain sensitive values. Never grant state access solely because a user has repository read access.

## 5. Issuing Per-Job Credentials via OIDC or Dynamic Credentials

The preferred approach is having each job obtain short-lived credentials from an identity provider. The plan job receives a read-only role; the apply job receives a modification-capable role after approval.

General flow:

```mermaid
flowchart TD
    A["Pull request or protected commit"]
    B["Plan job"]
    C["Plan job OIDC token"]
    D["Cloud IAM issues plan role"]
    E["Terraform plan and policy checks"]
    F["Review and approval"]
    G["Apply job"]
    H["Apply job OIDC token"]
    I["Cloud IAM issues apply role"]
    J["Terraform apply saved plan"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J
```

OIDC tokens must be bound to the matching repository, branch, workflow, environment, and audience. Never grant the production apply role to jobs from forks or unprotected branches.

### 5.1. Trust Policies for Plan Roles and Apply Roles

Two separate trust relationships can be created:

- The plan role accepts identities only from authorized plan workflows/jobs.
- The apply role accepts identities only from protected environments or post-approval apply jobs.
- Each role constrains audience and subject claims.
- The apply role cannot be assumed merely because a commit exists in the repository.
- Production roles reject tokens from untrusted pull requests.

Do not rely solely on job names. Constrain claims actually signed by the identity provider and verified by cloud IAM.

### 5.2. Short-Lived Credentials Do Not Replace Pipeline Controls

A token valid for only a few minutes can still cause severe damage if issued to an untrusted job with broad rights. Combine:

- Branch protection.
- Protected environments and approvals.
- OIDC trust conditions.
- Runner isolation.
- Least-privilege permissions per job.
- Audit logs and artifact provenance.

### 5.3. Passing Credentials Through the SDK Chain

Providers typically pick up credentials from the environment or SDK credential chain. The runner/platform performs federation and injects short-lived credentials into the job before running Terraform.

Example AWS provider declaring only scope and expected account:

```hcl
provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.expected_account_id]
}
```

Credentials are supplied to the job via OIDC federation and the AWS SDK credential chain. HCL does not need access keys or secret keys. The exact same provider configuration can run under either the plan role or apply role depending on which credentials the platform issues to the job.

For AzureRM and Google providers, use OIDC/Workload Identity Federation or Application Default Credentials as supported by the provider. Never store client secrets or service account keys in source code.

## 6. Separating Permissions by CI/CD Platform

Each platform represents jobs, environments, approvals, and OIDC differently. The principle stays constant: only an approved apply job receives modification credentials.

### 6.1. GitHub Actions or OIDC-Capable CI Platforms

A workflow design can be divided into:

- Source verification job: fmt, validate, lint, and unit tests; zero cloud credentials.
- Plan job: permitted to fetch an OIDC token to assume the plan role; saves the plan as an access-restricted artifact.
- Policy job: reads the plan artifact and evaluates policies; holds no provider mutation role.
- Apply job: runs only after approval; receives a different OIDC token and assumes the apply role.
- Post-check job: runs health checks and records results.

If the platform requires declaring token issuance permissions at the workflow/job level, grant OIDC permissions only to jobs needing to assume roles. Never grant token permissions workflow-wide when other jobs do not need them.

### 6.2. GitLab CI, Azure Pipelines, and Similar Runners

Use workload federation or OIDC-supported service connections where available. Separate service connections/roles across plan and apply stages. Protected branches, protected environments, and approval rules must constrain the apply job.

If the platform only provides a shared service connection, consider creating separate connections with distinct permission scopes. Never let lint/test jobs use a connection with apply rights.

### 6.3. HCP Terraform or Terraform Enterprise

Some Terraform platforms manage remote execution, workspaces, approvals, and dynamic provider credentials. If the platform supports distinct credentials for plan and apply, configure two corresponding roles or credential profiles.

If the platform provides only one credential for the entire run, you cannot claim full provider permission separation merely by displaying two visual stages. Use separate workspaces, execution environments, or pipelines if supported; otherwise, document the limitation explicitly and apply compensating controls such as Sentinel/OPA, approvals, workspace scoping, and IAM limits.

Never place secrets or credentials inside Terraform variables when the platform offers a suitable dynamic credential integration.

## 7. Protecting the Saved Plan Between Two Jobs

A saved plan is the input to the apply job. It must be treated as a sensitive artifact since it can contain configuration values, inputs, and data computed by Terraform.

Basic workflow:

```shell
terraform plan -out=tfplan
terraform show -no-color tfplan
```

After review and approval:

```shell
terraform apply tfplan
```

Applying a saved plan executes the actions recorded in the saved plan instead of interactively creating a new one. The apply job must use the exact artifact generated from the reviewed commit and configuration.

### 7.1. Metadata to Bind to Plan Artifacts

Every plan artifact should be tied to:

- Commit SHA and pull request or release ID.
- Terraform CLI version.
- Provider lock file and module sources/refs.
- Workspace and backend key.
- Environment and cloud account/project.
- Plan job run ID.
- Plan creation timestamp.
- Policy evaluation and approval record.
- Artifact checksum or provenance.

This metadata verifies the apply job uses the exact plan. Never consume an artifact solely by filename like `tfplan` if it could accidentally come from a different pipeline or commit.

### 7.2. Protecting Plan Contents

Plan files can hold sensitive data, even if the CLI masks certain values. Therefore:

- Store artifacts in an access-controlled store.
- Permit downloads only for the apply job and authorized reviewers.
- Never attach plans to tickets or public logs.
- Set short retention matching review needs.
- Never commit plans to Git.
- Never distribute plan JSON broadly.
- Delete artifacts per policy after deployment or expiration.

### 7.3. Verifying Integrity and Provenance

The apply job must confirm the artifact originated from the exact approved pipeline run and commit. Use checksums, artifact attestations, or CI platform provenance features.

Checksums detect tampering, yet do not prove plan contents are safe. Review and policy gates remain essential.

## 8. Handling Expired or Invalid Plans

A plan reflects state and remote infrastructure at creation time. While awaiting approval, another person or pipeline may apply, state may change, or external resources may drift.

If state serial or lineage no longer matches, Terraform may reject applying the saved plan. Even if apply proceeds, an old plan may no longer represent the changes reviewers saw.

When a plan becomes invalid:

1. Stop applying the old artifact.
2. Fetch the latest state and remote infrastructure.
3. Generate a new plan using the plan role.
4. Re-run policy checks.
5. Re-review the new actions.
6. Request new approval if contents changed.
7. Only then execute the apply role.

Never automatically regenerate a plan and apply immediately under the apply role when the old artifact fails. That bypasses review.

### 8.1. Concurrency and State Locking

Use CI concurrency groups or queuing mechanisms to prevent multiple pipelines from applying to the same state concurrently. Backend state locking coordinates Terraform operations, yet does not replace branch protection, pipeline queues, or external tool controls.

Plan jobs may also need locks during refresh/plan. Never disable locking just to let multiple jobs run concurrently against the same state.

## 9. Policy Gates and Approval Before Apply

Approval must bind to concrete change contents. Approvers must inspect the plan and evaluate risky actions.

Policies can block:

- Deleting or replacing stateful data resources.
- Creating public endpoints or public storage.
- Security groups opening admin ports to all addresses.
- IAM roles with broad permissions or unrestricted trust policies.
- Changes to encryption, backups, or retention.
- Changes to backend, state key, or workspace.
- Changes outside module or ticket scope.

Policy-as-code can be implemented via Sentinel, OPA, or equivalent tools. Policies must be tested against sample plans to prevent false positives and have an approved exception process.

### 9.1. Distinguishing Approval from Apply Permissions

Approval is a pipeline decision. It does not automatically constrain cloud API permissions. The apply role must still hold IAM policies limiting resource and action scopes.

Likewise, the apply role should not be granted to reviewers simply because they can approve. The pipeline is responsible for transitioning from approval to a job receiving credentials at the right moment.

### 9.2. Evidence to Retain

For every apply, retain:

- Commit and pull request/release.
- Saved plan identifier/checksum.
- Policy results.
- Approver and timestamp.
- Assumed OIDC subject or role.
- Workspace, backend, and environment.
- Apply and post-verification results.

Never store tokens or secret values in audit records. Record only identities, roles, request IDs, and required traceability fields.

## 10. Example Per-Job Permission Matrix

A reference matrix for a cloud stack with a remote backend:

| Capability | Source Checks | Plan | Policy Review | Apply |
|---|---:|---:|---:|---:|
| Read repository | Yes | Yes | Not necessarily | Yes |
| Request cloud OIDC token | No | Yes | No | Yes after approval |
| Read provider resources | No | Yes | No | Yes |
| Create/update/delete provider resources | No | No | No | Yes within scope |
| Read backend state | No | Yes | No | Yes |
| Create/delete backend lock | No | Yes | No | Yes |
| Write state object | No | No | No | Yes |
| Read saved plan | No | Can create | Yes | Yes |
| Approve deployment | No | No | By role | No |
| Record audit results | CI metadata | Yes | Yes | Yes |

Adjust the matrix to fit your backend and platform. For instance, a remote execution system may manage state access rather than letting CI jobs read state objects directly. Some policy engines run inside the Terraform platform and require no cloud credentials.

## 11. Common Errors When Separating Permissions

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Plan job gets AccessDenied during refresh | Missing describe/list or data source read permissions | Add exact read APIs and resource scopes |
| Plan fails to fetch state | Backend role lacks state read rights | Grant read access for exact key and verify workspace |
| Plan cannot create lock | Missing lock metadata write/delete rights | Add separate lock permissions for backend |
| Apply creates resources but fails to save state | Backend role lacks state write rights | Grant state write to apply role and check KMS |
| Plan role can delete resources | Provider policy has overly broad mutation rights | Remove create/update/delete and audit role |
| Apply role cannot read data sources | Granted mutation rights only, missing read rights | Retain required read permissions for apply |
| Apply job uses wrong plan artifact | Artifact not bound to commit/run ID | Enforce provenance and checksums |
| Apply rejected because state changed | Plan stale or another pipeline applied | Create a new plan and re-review |
| Fork PR receives production role | OIDC trust policy too broad | Restrict repository, branch, audience, and environment |
| Plan and apply share admin rights | Pipeline credentials not separated | Create separate roles/credentials or document platform limits |
| Backend state read by unnecessary reviewers | State role shared with artifact role | Separate backend identity from plan read access |
| Two applies run concurrently | Missing queue/concurrency and locks | Use pipeline concurrency alongside backend locking |

## 12. Procedure for Implementing Plan/Apply Permission Separation

Follow this sequence:

1. **List permission planes:** provider, backend, pipeline, artifacts, and approvals.
2. **Define stack scope:** account/project, workspace, backend key, providers, and resources.
3. **Design plan role:** read-only provider resources, read state, and required lock operations.
4. **Design apply role:** minimal read and scoped mutation, write state, and lock operations.
5. **Design trust policies:** accept OIDC tokens only from permitted jobs, branches, and environments.
6. **Configure short-lived credentials:** runners acquire the appropriate role at job execution time.
7. **Structure pipeline:** source checks, plan, policy/review, approval, and apply.
8. **Protect plan artifacts:** bind commit, run, workspace, checksum, and retention.
9. **Control concurrency:** prevent concurrent applies on the same state.
10. **Test permissions:** verify plan reads without mutating; apply mutates strictly within scope.
11. **Failure drills:** test wrong-subject tokens, stale plans, missing lock permissions, and denied applies.
12. **Audit and review:** monitor role assumptions, API actions, state access, and approvals.

## Checklist

- [ ] Provider permissions, backend permissions, and pipeline permissions are separated.
- [ ] Plan role has only required provider resource read permissions.
- [ ] Plan role has backend state read and lock operation permissions.
- [ ] Plan role has no resource create/update/delete permissions.
- [ ] Apply role has required read and mutation permissions strictly within resource scope.
- [ ] Apply role has state write and lock operation permissions.
- [ ] IAM escalation permissions such as PassRole/role assignment are restricted.
- [ ] OIDC trust policy restricts issuer, audience, repository, branch, and environment.
- [ ] Source check jobs receive no cloud credentials.
- [ ] Apply runs only after policy gate and approval.
- [ ] Apply uses the reviewed saved plan artifact.
- [ ] Artifacts bind commit, run ID, workspace, and checksum/provenance.
- [ ] Plans and state are protected as sensitive data.
- [ ] Stale plans must be regenerated and re-reviewed.
- [ ] Concurrency and state locking are configured.
- [ ] Tested that plan role fails when attempting mutations.
- [ ] Tested that apply cannot alter out-of-scope resources.
- [ ] Audit records capture role, actor, approval, and apply outcome.
- [ ] Platform limitations are explicitly documented if separate plan/apply credentials are unsupported.

## References

- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [Terraform CLI: apply](https://developer.hashicorp.com/terraform/cli/commands/apply)
- [Terraform: State Backends](https://developer.hashicorp.com/terraform/language/state/backends)
- [Terraform: S3 Backend](https://developer.hashicorp.com/terraform/language/backend/s3)
- [Terraform: Remote Operations](https://developer.hashicorp.com/terraform/cloud-docs/run/remote-operations)
- [Terraform: Dynamic Provider Credentials](https://developer.hashicorp.com/terraform/cloud-docs/dynamic-provider-credentials)
- [GitHub Actions: OpenID Connect](https://docs.github.com/actions/deployment/security-hardening-your-deployments/about-security-hardening-with-openid-connect)
- [GitLab CI/CD: OIDC authentication](https://docs.gitlab.com/ci/secrets/id_token_authentication/)
