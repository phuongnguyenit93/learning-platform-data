# Granting Least Privilege to Identities Running IaC Tools

Infrastructure as Code (IaC) tools can read infrastructure state, create resources, modify networks, grant access, and delete running components. The identity used to run Terraform or another IaC tool can therefore wield enormous power. If a pipeline, personal workstation, or operator credential is compromised, an attacker can use those very permissions to seize control of the infrastructure.

The principle of *least privilege* requires that each identity has only the permissions needed for its task, within an appropriate resource scope and timeframe. For IaC, this must be applied separately to developers, plan jobs, apply jobs, state backends, workloads, and security tools. Never use a single account-wide administrative credential for every step just because it makes deployment convenient.

## 1. What Can an Identity Running IaC Do?

An IaC run typically interacts with multiple systems:

- **Cloud/provider APIs:** read resource information and create, update, or delete infrastructure.
- **State backend:** read/write state, manage locks, and potentially access sensitive values stored in state.
- **Secret manager:** read secrets or secret references required by the configuration.
- **Artifact registry:** read approved images, modules, or packages.
- **Identity system:** assume roles, obtain tokens, or grant permissions to workloads.
- **CI/CD system:** read repositories, download artifacts, run pipelines, and update deployment status.

These permissions do not need to belong to the same role. One job may need to read state and query resources to generate a plan, without needing permission to create or delete resources. Another job approved to apply needs permission to modify infrastructure. The state backend requires its own permission set to read/write state and lock operations.

## 2. Distinguishing Identities in the Workflow

Define identities by the person or component performing the action, rather than using a shared account:

| Identity | Responsibility | Typical Required Permissions |
|---|---|---|
| Developer | Edit code, run checks, and optionally generate plans in dev | Read repository, use scoped dev credentials; no default read access to production state or secrets |
| Reviewer/approver | Review changes, plans, and approve per process | Read diffs and required evidence; apply permissions only when operational role requires it |
| CI plan job | Run validate/plan and read infrastructure state | Read resource APIs, read state, manage locks, and read only required inputs |
| CI apply job | Execute an approved plan | Permissions to modify specific resource types in the target environment, plus required backend permissions |
| Destroy/break-glass operator | Perform emergency deletion or recovery | Elevated privileges, short duration, approvals, and enhanced auditing |
| Workload identity | Allow applications or servers to access services at runtime | Runtime application permissions only; no infrastructure deployment permissions |
| State administrator | Manage backend, locks, backups, and state recovery | Specialized backend permissions, tightly restricted membership, and audited access |

Separating identities limits the blast radius if a credential is exposed. If a developer only has permissions in dev, a compromised laptop cannot easily use that credential directly to modify production. If a plan job has no permissions to modify resources, running an untrusted pull request carries lower risk.

## 3. Separating Plan and Apply Permissions

Plan and apply serve different purposes and therefore typically require different permission sets.

| Capability | Plan job | Apply job |
|---|---|---|
| Read configurations and modules | Yes | Yes |
| Read state | Yes | Yes |
| Acquire/hold state lock | Required per backend mechanism | Required per backend mechanism |
| Read resource state via provider | Usually required | Usually required |
| Read data sources and allowed inputs | Scoped strictly to what plan needs | Scoped strictly to what apply needs |
| Create/update resources | Should not have if workflow permits separation | Yes, within approved scope |
| Delete resources | No | Only when process and permissions allow |
| Write new state after apply | Does not perform state apply | Yes |

One point to note: a plan job does not always require purely read-only permissions. A remote backend may need to create/delete locks to prevent two processes from writing state simultaneously; a provider may need to query APIs; data sources may need to read specific values. Therefore, separate backend permissions from provider permissions and grant only the exact operations required for backend locking.

Apply jobs typically require permissions to create and update resources. Delete permissions should be evaluated separately. For production, you may require an additional role or approval step for destroy/replace changes, or enforce policies blocking sensitive operations.

Do not assume every plan operation is risk-free. Plans can read state and secrets, produce saved plans containing sensitive data, or invoke data sources. Pull requests from untrusted branches should not be granted access to production state or production secrets just to generate a full plan.

## 4. Separating State Backend Permissions from Cloud Provider Permissions

Terraform has at least two critical permission surfaces:

1. **Backend identity:** authenticates to where state is stored, reads/writes state, and manages locks.
2. **Provider identity:** authenticates to the cloud or target service to read, create, modify, and delete resources.

These two identities can be provisioned separately. Anyone with read access to state can view sensitive information; anyone with write access to state can corrupt resource mappings. Anyone with provider permissions can modify infrastructure. Restrict each type of permission and audit both.

Example S3 backend:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-iac-state"
    key          = "production/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

The job needs backend permissions matching the state key and lock file of that root module. With an S3 backend supporting native lock files, permissions on the lock object may include read, write, and delete; permissions on the state object should be restricted by key. Encryption, versioning, public access blocks, and audit logging must be configured on the bucket and storage policy. `encrypt = true` does not automatically create all of these controls.

Do not grant read access to the entire state bucket if a job only manages a single state key. Do not let a dev pipeline use a backend credential that can access state across all environments. If the organization has multiple states or multiple teams, design access controls by environment and ownership.

## 5. Prefer Short-Lived Credentials and Workload Identity

Static credentials such as long-lived access keys, client secrets, or private keys can linger in CI variables, configuration files, or personal workstations for long periods. If copied, they can be reused until revoked or expired.

Prefer:

- **OIDC federation:** CI/CD obtains an identity token from the execution platform and exchanges it for temporary cloud credentials.
- **Workload identity:** servers, containers, or applications receive an identity from the runtime environment instead of storing access keys in code.
- **Role assumption:** an initial identity is only allowed to assume a specific role under constrained trust conditions.
- **Short-lived credentials:** limit validity duration and revoke when the job ends or during an incident.
- **Secret manager:** store necessary credentials and grant read permissions for the exact secret to the exact job/workload.

With OIDC, the trust policy should bind tokens to appropriate claims such as issuer, audience, repository, branch, tag, or protected environment. Do not blindly trust every token from the same CI platform. A job from a fork or an unprotected branch should not assume a production apply role.

Conceptual flow:

```mermaid
sequenceDiagram
    participant CI as CI/CD job
    participant IDP as OIDC identity provider
    participant STS as Cloud STS / IAM
    participant API as Cloud API
    CI->>IDP: Request token for job
    IDP-->>CI: Token with repository/branch/environment claims
    CI->>STS: Exchange token to assume role
    STS->>STS: Verify issuer, audience, and trust conditions
    STS-->>CI: Temporary credentials
    CI->>API: Call API within role scope
    API-->>CI: Result of authorized operation
```

Short-lived credentials reduce the exposure window, but they do not replace least privilege. A role with broad administrative permissions for 15 minutes can still cause massive damage within those 15 minutes.

## 6. Restricting Permissions by Environment and Resource Scope

Permissions should be constrained across multiple dimensions:

- **Environment:** dev, staging, and production have separate identities and permissions.
- **Account/project/subscription:** separate environments with different trust levels at platform boundaries where appropriate.
- **Action type:** read, create, update, delete, grant permissions, and modify security configurations.
- **Resources:** restrict by resource ARN/ID, resource group, project, tag, or provider equivalent.
- **Time:** short-lived credentials and elevated privileges enabled only when needed.
- **Conditions:** allowed branch, repository, protected environment, network source, region, or tag.

For example, the dev pipeline for the `orders` application can be permitted to manage that application's dev resource group. The pipeline does not need permissions to modify core networking, organization-wide IAM, or production databases. If the application needs to use a shared VPC, the pipeline can simply read published ID/subnet outputs.

Do not rely on a single tag as a security boundary if users can modify that tag themselves. Tags can assist policies, but must be combined with account/project boundaries, resource-level permissions, and controls over who can modify tags.

## 7. Exercise Caution with IAM Permissions and Privilege Escalation Paths

IaC often needs to create or update IAM roles, policies, service accounts, and trust relationships. This is a sensitive permission category because it can allow a workload or another user to gain additional privileges.

An application deployment pipeline should not by default have permission to:

- Create or modify any IAM policy in the account.
- Attach arbitrary administrative policies to roles.
- Modify trust relationships of privileged roles.
- Create long-lived credentials for users.
- Assume organization or account administrator roles.

If IaC must manage IAM, restrict the names/paths or scopes of roles it can create, limit the set of attachable policies, and use permission boundaries or equivalent guardrails if supported by the platform. Changes that can expand privileges require security review and separate approval.

Separate platform permissions and workload permissions:

- The IaC pipeline has permission to create a workload role within an assigned scope.
- The workload role only has runtime permissions, such as reading a specific secret or writing logs to a log group.
- The workload cannot use the pipeline's credentials to modify infrastructure itself.

## 8. Restricting Read Access to Secrets and Sensitive Data

Not every plan/apply job needs to read every secret. If Terraform reads a password from a secret manager via a data source, the value may appear in the plan or state depending on the provider and resource. Determine exactly which jobs need secrets and whether passing the value through Terraform can be avoided.

Principles:

- Prefer passing secret references so workloads read secrets at runtime.
- If a pipeline needs a secret, grant access only to the exact path/secret and only for the duration of the job.
- Separate secrets by environment and application.
- Do not grant list/read access to the entire secret store if a job only needs one secret.
- Do not print secrets, state, plan JSON, or environment variables to logs.
- Mark variables/outputs as `sensitive` to reduce accidental display, while still protecting state and artifacts as sensitive data.
- Rotate or revoke credentials when exposure is suspected.

A job generating a plan from an untrusted pull request must not receive production secrets. If configuration checks are needed, use mocks, non-sensitive values, or an isolated test environment.

## 9. Designing Permissions for Pull Requests and Pipelines

Pipelines should distinguish change sources and trust levels. For example:

| Pipeline Type | Appropriate Permissions |
|---|---|
| Pull request from internal branch | Format, validate, unit tests; plan in sandbox environment if needed |
| Pull request from fork | No production secrets; no privileged cloud roles |
| Merge to protected branch | Plan with read-only provider identity and required backend permissions |
| Dev/staging apply | Role writing resources in the corresponding environment's account/project |
| Production apply | Protected environment, approvals, dedicated role, and short-lived credentials |
| Production destroy | Specialized role, additional approvals, scope confirmation, and backup/restore plan |

Do not allow a pipeline to obtain production credentials simply by changing an environment name or passing arbitrary variables. Trust conditions and cloud permissions must be bound to protected branches/environments and verified job identities.

Example constraints to bind for OIDC:

```text
issuer      = Trusted CI identity provider
audience    = Audience dedicated to the cloud role
repository  = Allowed organization/repository
ref         = Protected branch or tag
environment = Approved production environment
```

This is a conceptual claim list; claim names and trust policy expressions vary across CI/CD platforms and cloud providers. Consult the official documentation of both sides and test with real tokens before deploying to production.

## 10. Building Permissions Based on Actual Need

Do not write overly broad policies hoping to narrow them later. You can build permissions using the following process:

1. **List operations:** identify the providers/resources that need to be read, created, updated, deleted, and queried.
2. **Separate services:** distinguish backend, provider, secret manager, registry, and identity system permissions.
3. **Start in a test environment:** run plan/apply with restricted permissions and record denied API calls.
4. **Add permissions with justification:** add the exact actions/resources needed, avoiding broad wildcards as a quick fix for AccessDenied errors.
5. **Check escalation paths:** inspect whether the role can create policies, assume roles, or modify trusts beyond its scope.
6. **Test denial scenarios:** verify the job cannot modify out-of-scope resources or read ungranted secrets.
7. **Review and version policies:** permission changes must go through pull requests and security reviewers.
8. **Audit periodically:** remove unused permissions, old credentials, and unnecessary trust relationships.

AccessDenied logs are useful for identifying missing permissions, but do not grant permissions in an "add whatever action errored" manner without understanding why the tool needs that action. A provider may call APIs to read or verify resources; distinguish necessary read permissions from dangerous write permissions.

## 11. Conceptual Example of Permission Separation

Suppose Terraform manages networking and servers for an application in a dev account. It can be split into three roles:

| Role | Scope | Example Permissions |
|---|---|---|
| `iac-dev-plan` | Read dev application resources and read dev state | Necessary describe/list, read dev state key, manage lock |
| `iac-dev-apply` | Assigned dev application resources | Create/update/delete scoped resources; read/write state and manage lock |
| `iac-state-admin` | Organization-managed state backend | Backend administration, versioning, backups, and recovery; not used for daily deployments |

This is an illustrative model. Specific actions and resources must be derived from actual resources/providers. If a pipeline creates IAM roles, modifies core networks, or touches production data, a separate role or approval is required. Do not copy a generic wildcard policy across every environment.

An AWS OIDC trust policy template can bind GitHub Actions to a repository and branch. Conceptual example:

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {
      "Federated": "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com"
    },
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringEquals": {
        "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
        "token.actions.githubusercontent.com:sub": "repo:example-org/infra-live:ref:refs/heads/main"
      }
    }
  }]
}
```

Account and repository values are placeholders. Production may use a `sub` claim tied to a protected environment as supported by the platform. This trust policy only controls who can assume the role; it does not define which APIs/resources the role is allowed to act upon. A separate permissions policy is required, restricting actions and resources to the task.

## 12. Auditing, Monitoring, and Credential Lifecycle Management

Least privilege must be maintained over time. A role that once needed permission to create databases may no longer need it after handing off to a platform team. Credentials for old runners or employees who changed roles may linger if no revocation process exists.

Record:

- The identity that assumed a role and start/end timestamps.
- The repository, branch, tag, environment, and pipeline run that requested credentials.
- Resource APIs called, actions performed, and outcomes.
- Who approved production apply or destroy operations.
- Changes to trust policies, permissions policies, and backend access.
- Secret usage, rotation events, and credential revocation events.

Warning signs to alert on include:

- A production apply role assumed from an unexpected branch or repository.
- A plan job calling resource creation/deletion APIs.
- An IaC identity reading secrets outside the application's scope.
- A role creating administrative policies or making unusual trust relationship changes.
- Long-lived credentials used from unfamiliar IPs or environments.
- Repeated AccessDenied errors followed suddenly by very broad new permissions.

Periodic reviews of policies and audit logs help detect excess permissions, but an emergency revocation process is also necessary. When a credential is suspected of being exposed, disable or revoke it, inspect related role assumption sessions, rotate potentially affected secrets, and investigate resource changes made.

## 13. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using one admin key for all pipelines | One compromised job can control the entire account | Separate roles by job, environment, and scope |
| Using long-lived credentials in CI variables | Credentials can be copied and reused | Use OIDC/workload identity and short-lived credentials |
| Granting apply permissions to plan jobs | Unapproved pull requests can alter infrastructure | Separate plan and apply permissions where appropriate |
| Treating plan jobs as purely read-only | Overlooks backend lock permissions, reading state, and data sources | Analyze backend/provider/secret permissions separately |
| Allowing any branch to assume production roles | Untrusted code can gain production privileges | Bind trust to repository, ref, and protected environment |
| Granting `iam:*` or broad wildcards to fix AccessDenied | Creates privilege escalation paths | Add minimal, justified actions/resources |
| Using pipeline roles for runtime applications | Workloads can deploy or delete infrastructure | Separate workload identity and deployment identity |
| Allowing reads across the entire state/secret store | Increases data exposure scope | Restrict by state key and secret path |
| Not auditing permissions and trust policies | Excess permissions persist long-term | Review, alert, and revoke periodically |

## 14. Checklist Before Granting Permissions to IaC

- [ ] Every person, pipeline job, workload, and backend has an appropriate separate identity.
- [ ] State backend permissions are separated from provider API permissions.
- [ ] Plan jobs only have permissions required to read resources, read state, and manage locks.
- [ ] Apply jobs have write permissions strictly for assigned resources and environments.
- [ ] Destroy permissions, IAM administration, and security changes have additional controls.
- [ ] Short-lived credentials or workload identity are preferred over static secrets.
- [ ] OIDC trust policies bind issuer, audience, repository, branch/ref, and environment appropriately.
- [ ] Permissions are restricted by account/project, resource, action, and conditions.
- [ ] Untrusted jobs cannot read production state or secrets.
- [ ] Runtime workloads do not use IaC deployment credentials.
- [ ] Both allowed and denied actions are tested.
- [ ] Policies, audit logs, credential rotation, and revocation procedures are maintained.

The identity running IaC is part of the infrastructure security boundary. When permissions are divided by task, environment, and resource; backends are protected separately; credentials are short-lived; and pipelines only receive permissions after meeting trust conditions, teams can automate deployments while containing the fallout of errors or compromised credentials.
