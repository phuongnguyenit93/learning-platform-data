# Configuring Variables, Variable Sets, and Team-Based Access Control

HCP Terraform and Terraform Enterprise provide a central place to manage input values, environment details, and operator permissions. Rather than storing every value independently in each workspace, teams can organize variables by scope, group shared values into variable sets, and assign permissions through teams. This structure reduces configuration duplication, restricts who can view or modify sensitive data, and establishes clear boundaries of responsibility between platform teams and application teams.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, HCP Terraform and Enterprise serve as the platform orchestrating remote runs, state, and access control. This lesson focuses on workspace variables, variable sets, scopes of application, distinguishing Terraform variables from environment variables, managing sensitive values, and designing team access following the least-privilege principle.

## Objectives

After this lesson, learners can:

- Distinguish Terraform variables from environment variables in HCP Terraform.
- Configure workspace variables for a specific environment.
- Create variable sets to share configuration across multiple workspaces.
- Choose an appropriate global, project, or workspace scope.
- Understand conflict resolution and precedence across variable sources.
- Mark and protect sensitive values.
- Grant team-based permissions at the organization and workspace levels.
- Distinguish permission to manage variable sets from permission to run plan/apply.
- Design a team, workspace, and variable set model following least privilege.
- Control changes, auditing, and rotation for variables/credentials.

## 1. Workspaces as units of configuration and permissions

In HCP Terraform, a workspace represents a scope of infrastructure management. A workspace has its own state, run configuration, and can have its own variables, execution settings, VCS connection, policies, and access permissions.

For example, an organization might create these workspaces:

| Workspace | Purpose | Typical input data |
| --- | --- | --- |
| `network-development` | Networking for development environment | Region, CIDR, development account |
| `network-production` | Production networking | Region, CIDR, production account, deployment role |
| `application-staging` | Staging application | Image tag, instance size, staging endpoint |
| `application-production` | Production application | Approved image tag, production sizing, production role |

A workspace is where runs execute and state is managed. Granting a user access to a workspace does not mean that user has administrative rights across the whole organization or all other workspaces.

HCP Terraform can group workspaces into projects to manage structure and the scope of certain settings. Projects help organize workspaces by service, team, or environment; they do not replace organization and workspace permission policies.

## 2. Two types of variables in HCP Terraform

HCP Terraform distinguishes two primary variable categories:

| Category | Purpose | Examples |
| --- | --- | --- |
| Terraform variable | Supplies values for `variable` blocks in HCL | `environment`, `instance_type`, `network_cidr` |
| Environment variable | Sets environment variables for the Terraform/provider process | `AWS_REGION`, `ARM_SUBSCRIPTION_ID`, `TF_LOG` |

A Terraform variable must match the variable name declared in the configuration:

```hcl
variable "environment" {
  type        = string
  description = "Deployment environment name"
}

variable "instance_type" {
  type        = string
  description = "Instance type for the workload"
}
```

In the workspace, you can create Terraform variables with keys `environment` and `instance_type`. Terraform receives these values as root module inputs.

Environment variables are passed to the process running Terraform or the provider. For instance, `AWS_REGION` can influence the AWS provider or SDK if the configuration does not specify region directly. `TF_LOG` controls Terraform's logging verbosity; enabling debug logs in real environments can expose sensitive data, so enable it only under strict control.

Do not confuse the names of the two categories. Creating `environment` under the Environment variable category will not make Terraform treat it as `var.environment`. To pass a value to a Terraform variable via the environment, use the `TF_VAR_environment` convention.

## 3. Terraform variables and environment variables in HCL

Example input declarations:

```hcl
variable "environment" {
  type = string
}

variable "allowed_regions" {
  type = list(string)
}
```

Terraform variables are referenced via `var`:

```hcl
locals {
  deployment_name = "orders-${var.environment}"
  primary_region  = var.allowed_regions[0]
}
```

Environment variables are not referenced directly via `var`. They are read by Terraform CLI, providers, SDKs, or scripts by environment variable name. For example:

```powershell
$env:TF_VAR_environment = "staging"
$env:AWS_REGION = "ap-southeast-1"
terraform plan
Remove-Item Env:TF_VAR_environment
Remove-Item Env:AWS_REGION
```

This example illustrates how a local runner receives values. With HCP Terraform remote execution, variables are configured in the workspace or variable set and injected into runs according to their category.

## 4. Workspace variables for dedicated configuration

Workspace variables fit values that apply only to a single workspace, such as:

- A CIDR specific to one environment.
- Instance count for a specific workload.
- A feature flag enabled only in staging.
- Terraform inputs not shared with other workspaces.
- Environment variables needed for a specific integration.

For example, the `network-production` workspace might have:

| Category | Key | Illustrative value | Sensitive |
| --- | --- | --- | --- |
| Terraform variable | `environment` | `production` | No |
| Terraform variable | `network_cidr` | `10.40.0.0/16` | No |
| Environment variable | `AWS_REGION` | `ap-southeast-1` | No |
| Environment variable | `TFC_AWS_RUN_ROLE_ARN` | ARN of the deployment role | Per policy |

Values in the table are structural examples. Never put real credentials into documentation, tickets, or pull requests.

Workspace variables avoid having to commit `production.tfvars` containing environment data into the repository. HCL configuration remains under version control; environment-specific values are managed where execution occurs.

## 5. What is a variable set?

A variable set is a collection of Terraform variables and/or environment variables that can be applied across multiple workspaces. Instead of copying the same value into every workspace, administrators create one set and assign it to the required scope.

Example variable set `aws-shared-nonsecret`:

| Category | Key | Illustrative value |
| --- | --- | --- |
| Environment variable | `AWS_REGION` | `ap-southeast-1` |
| Terraform variable | `organization_name` | `example-platform` |
| Terraform variable | `default_tags` | Shared tag map |

A variable set can contain sensitive values such as credentials, though a set holding secrets requires a narrow scope and strict administrative permissions. Do not dump all production values into an organization-wide set just for convenience.

A variable set can be applied across scopes supported by the HCP Terraform/Terraform Enterprise version and configuration, typically including:

- Organization-wide (global).
- A project or group of workspaces belonging to a project.
- A selected set of workspaces.

The wider the scope, the larger the blast radius of a change or leak. Choose the smallest scope that satisfies the sharing need.

## 6. Choosing the variable set scope

Example breakdown:

| Variable set | Scope | Suitable contents |
| --- | --- | --- |
| `org-baseline` | Global | Default tags, organization name, non-secret endpoints |
| `aws-development` | Development project | Region and shared settings for development |
| `aws-production-identity` | Selected production workspaces | Identity/role information dedicated to production |
| `application-observability` | Application project | Monitoring integration endpoints and settings |

Do not place production secrets in a global variable set if development or sandbox workspaces do not need access. Any workspace assigned to a set can receive the values in that set during runs; broad application expands the data exposure surface.

Before applying a variable set, verify:

- Which workspaces will receive the variables?
- Are there sandbox or untrusted fork workspaces within scope?
- Are the values appropriate for every workspace in scope?
- Who can edit the set and who can run the workspaces?
- How many pipelines could a change to the set affect at once?

## 7. Precedence and avoiding variable conflicts

A workspace can receive values from multiple sources: variable sets, workspace variables, and other Terraform variable sources. HCP Terraform supports priority variable sets to manage cases where a set needs higher precedence than normal values.

Practical guidelines:

- Avoid declaring the same key in multiple variable sets without a clear reason.
- Avoid creating a workspace variable duplicating a variable set "just in case."
- Use priority variable sets deliberately when the organization needs a mandatory overriding value.
- Check the precedence behavior of the HCP Terraform/Terraform Enterprise feature and version in use before rolling out policies.
- Document the owning source of each key so operators know where to make edits.

For example, `environment` should have one owning source per workspace or project. If a global variable set defines `environment = "development"` while a production workspace sets `environment = "production"`, the team must know which precedence rules apply and verify inside the workspace before relying on that value.

Do not use precedence as a secret override mechanism across teams. Keep value sources predictable and reviewable.

## 8. Creating and assigning a variable set

General process in HCP Terraform:

1. Open the organization and navigate to Variable Sets.
2. Create a variable set with a name reflecting its scope and purpose.
3. Add Terraform variables or environment variables under the proper category.
4. Mark values as Sensitive when they need masking from UI/log display.
5. Choose global, project, or workspace scope as needed.
6. Review the list of workspaces that will receive the set.
7. Save and verify inside the target workspace.
8. Run a non-destructive plan to confirm variables are picked up properly.

Menu names and navigation paths may differ across UI versions. Check organization permissions and documentation for your deployed version if the Variable Sets option is not visible.

## 9. HCL values and data types

Terraform variables can be string, number, bool, list, map, object, or complex types. When entering values in HCP Terraform, specify whether the value should be parsed as HCL or as a literal string.

List variable example:

```hcl
variable "allowed_regions" {
  type = list(string)
}
```

Corresponding HCL value:

```hcl
["ap-southeast-1", "ap-northeast-1"]
```

Map example:

```hcl
variable "default_tags" {
  type = map(string)
}
```

Value:

```hcl
{
  ManagedBy = "Terraform"
  Team      = "platform"
}
```

When configuring a Terraform variable in the UI, enable the HCL option if the parser needs to interpret lists/maps/objects rather than treating the entire content as a string. Environment variables are inherently passed as strings; the receiving provider or program parses them according to its own conventions.

## 10. Sensitive variables and the limits of value masking

When a variable contains a password, token, or private key, mark it Sensitive. HCP Terraform masks the value in the UI after saving and restricts redisplaying it through standard flows.

However, Sensitive does not mean the value cannot be exposed anywhere:

- Terraform/providers still need to read the value to execute runs.
- The value may appear in state or saved plans if used in resource attributes.
- Configurations may inadvertently send the value into outputs, files, or logs.
- Provider diagnostics or debug scripts might write data to logs.
- Users with high privileges or runner access could reach runtime data.

In HCL, declare:

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}
```

`sensitive = true` is a display directive in Terraform, not a substitute for encryption, IAM, secret rotation, or state controls. Protect state and plan artifacts at the same sensitivity level as the data they may contain.

## 11. Do not use variables as a long-term secret vault

Variable sets are convenient for distributing configuration, yet they should not become a storage vault for all long-lived credentials when short-lived identity options exist.

Prefer:

- Workload identity/OIDC so runners obtain temporary credentials.
- Dynamic provider credentials supported by HCP Terraform for the corresponding cloud provider.
- A cloud or organizational secret manager when issuing secrets at runtime.
- Separate roles per workspace or environment.
- Short credential lifetimes and least privilege.

If static secrets must still be placed in a variable set, narrow the scope, mark them Sensitive, restrict which teams administer them, audit changes, and enforce a rotation schedule. Never reuse the same access key across all workspaces and environments.

## 12. Teams in HCP Terraform/Terraform Enterprise

Teams group users by role, for example:

- `platform-admins`: administer the platform and organization.
- `network-operators`: manage network workspaces.
- `application-developers`: view and plan application workspaces.
- `production-approvers`: review and approve production changes per policy.
- `security-auditors`: view configurations and runs for auditing.

A user can belong to multiple teams. Effective permissions must be evaluated across all memberships and directly granted permissions, not just a single team.

Teams allow managing permissions by group rather than per individual user. When staff change roles, administrators update team memberships so related permissions adjust consistently.

## 13. Permissions at organization and workspace levels

HCP Terraform has permissions at multiple scopes. Distinguish:

- **Organization permissions:** rights to manage organization-wide resources and functions, such as teams, projects, workspaces, or variable sets depending on granted permissions.
- **Workspace permissions:** access to a specific workspace, such as viewing, planning, applying, or administering the workspace.
- **Project-level organization:** grouping workspaces under a management scope; specific permissions and inheritance depend on product/version configuration.

Do not grant organization admin rights just because a group needs to run apply in one workspace. Assign appropriate workspace access or custom permissions where supported.

Example role matrix:

| Team | Required scope | Target permissions |
| --- | --- | --- |
| Platform admins | Organization | Administer structure, policies, and workspaces per responsibility |
| Network operators | Network workspaces | Plan and apply assigned network changes |
| Application developers | Application development/staging workspaces | View, plan, and develop configurations |
| Production approvers | Production workspaces | Review/approve per workflow, without implicit rights to modify all settings |
| Security auditors | Workspaces and audit scope | Read-only where possible |

Specific permission names and granularity options can vary by version, license, and custom workspace permissions. Always verify actual permissions in the organization before enforcing a matrix.

## 14. Workspace access levels

HCP Terraform provides standard workspace access levels and may support custom permissions depending on version:

- **Read:** view workspace information and readable data.
- **Plan:** read and queue/trigger plans within granted scope.
- **Write:** broader permissions to perform mutating operations, including apply per policy.
- **Admin:** administer the workspace and its settings/permissions.
- **Custom:** combine granular permissions when the organization needs separation of duties.

These are directional descriptions. Do not infer exact permissions solely from a role name; check enabled workspace permissions, approval policies, and active organization permissions.

Key principles:

- Developers do not need Admin permissions to edit HCL in a repository.
- VCS permissions and HCP Terraform permissions belong to two different systems.
- Workspace apply rights do not imply cloud IAM management rights.
- Users authorized to manage variable sets can alter inputs affecting multiple workspaces; review this permission separately.

## 15. Permissions for managing variable sets

Variable sets can affect many workspaces, so permission to create, edit, delete, or assign a variable set has a wider blast radius than a change in a single workspace.

Separate responsibilities:

- The platform team manages shared variable sets.
- Service teams propose application-specific values.
- The security team controls secrets and credential scopes.
- Workspace operators run operations in assigned workspaces.
- Auditors view change history and configurations with read-only access.

Grant organization-level variable set management only to teams genuinely responsible for shared data. If a team only needs to consume variables inside a workspace, it does not necessarily need permission to edit the source variable set.

In particular, permission to change a global variable set can impact every applied workspace. Before saving changes, review the scope list and assess effects across development, staging, and production.

## 16. Separating HCP Terraform permissions from cloud provider permissions

HCP Terraform access controls who can view workspaces, modify variables, or trigger runs. Cloud provider permissions control what the Terraform runner is allowed to do on AWS, Azure, Google Cloud, or other systems.

These two permission layers are independent:

| Layer | Question to answer | Example mechanisms |
| --- | --- | --- |
| HCP Terraform | Who can edit variables, queue plans, or apply? | Teams, workspace permissions, organization permissions |
| Cloud provider | Which resources can the run create/delete? | IAM roles, service principals, workload identity, cloud policies |
| Repository/VCS | Who can modify HCL and workflows? | Branch protection, CODEOWNERS, review rules |
| CI runner | Which jobs can access credentials and artifacts? | Runner isolation, secret scope, OIDC trust |

A user with Write access on a workspace whose provider identity only has read permissions cannot successfully apply. Conversely, a pipeline holding cloud admin credentials but barred from the workspace should still have no uncontrolled deployment path.

## 17. Team and variable set model by environment

Example organizing a platform with three environments:

```mermaid
flowchart TD
    O[Organization] --> G[Global variable set: non-secret baseline]
    O --> P1[Project: Development]
    O --> P2[Project: Production]
    P1 --> W1[Workspace: network-dev]
    P1 --> W2[Workspace: app-dev]
    P2 --> W3[Workspace: network-prod]
    P2 --> W4[Workspace: app-prod]
    G --> W1
    G --> W2
    G --> W3
    G --> W4
    P1 --> V1[Project variable set: dev defaults]
    P2 --> V2[Project variable set: prod defaults]
    V1 --> W1
    V1 --> W2
    V2 --> W3
    V2 --> W4
```

Organizational rules:

- The global set holds only genuinely shared, non-secret baseline values.
- Project sets hold project/environment-specific configurations.
- Workspace variables hold service- or state-specific values.
- Production secrets apply only to production workspaces that need them.
- The platform team manages global/project sets within assigned scope.
- Application teams receive only required workspace permissions.
- The security team reviews secret scopes and variable set administration rights.

## 18. Process for creating workspaces and provisioning variables

A workspace onboarding process may include:

1. Identify owner, project, environment, and backend/state identity.
2. Create the workspace or connect it to the VCS repository.
3. Assign team access by operational role.
4. Apply appropriate variable sets for the project/workspace.
5. Create service-specific workspace variables.
6. Mark values needing masking as Sensitive and verify secrets are not committed to VCS.
7. Configure cloud identity, preferring workload identity/dynamic credentials.
8. Verify precedence and variable types with a safe plan.
9. Review team permissions, provider permissions, and policies before the first apply.
10. Document the owner and rotation/incident response procedures.

Do not grant apply rights to all members just so they can view plan results. Use the smallest permission set needed for each team's duties.

## 19. Managing secrets and rotation

If a variable set contains credentials:

- Mark them Sensitive.
- Apply only to workspaces needing the credentials.
- Restrict teams allowed to edit the set.
- Use separate credentials per environment or workload.
- Set lifetimes, rotation schedules, and revocation procedures.
- Track variable set changes via audit logs or the organization's auditing mechanism.
- Never place secret values into outputs, debug logs, or commits.

When rotating:

1. Create a new credential or configure a new workload identity.
2. Update the secret in the managed source.
3. Verify the workspace/run receives the new credential.
4. Run a plan or appropriate connectivity check.
5. Revoke the old credential after confirming the cutover.
6. Inspect logs and audits to detect unintended usage.

Do not change a production secret in a global variable set if unrelated workspaces also consume that set. Split the scope before rotating when needed.

## 20. Auditing and change control

Variables can alter deployment behavior without touching HCL. Therefore, changes to variable sets or workspace variables require review processes equivalent to impactful source code changes.

Record:

- Who created, edited, assigned, or deleted a variable set.
- Which workspaces/projects a variable set applies to.
- Who edited workspace variables.
- Timestamp and reason for the change.
- Which run used the configuration after the change.
- Approver if required by process.

Do not write secret values into tickets or audit notes. Record the key name, scope, and reason for change; let the secret management system hold the value.

Before changing a shared variable set, review the list of receiving workspaces and assess the potential to alter plans across multiple environments. Use a change window or phased rollout across workspace groups when the blast radius is wide.

## 21. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `var.environment` has no value | Created environment variable `environment` instead of Terraform variable or `TF_VAR_environment` | Choose the right category and key. |
| List/map treated as string | HCL toggle not enabled for the Terraform variable | Format HCL value properly and check type constraints. |
| Workspace receives wrong value | Duplicate keys across variable sets or unexpected precedence | Identify owning source, check priority, and remove duplicates. |
| Workspace does not receive variable set | Set not assigned to right scope or workspace outside project | Check application scope and workspace membership. |
| Development receives production secret | Secret variable set scope is too broad | Narrow scope, rotate if exposed, and re-review permissions. |
| User edits variable set outside responsibility | Team has overly broad organization permissions | Separate variable set management rights from workspace access. |
| Plan fails to use desired credential | Wrong environment variable/provider auth or identity mapping | Inspect run environment, workload identity, and provider config. |
| Sensitive value appears in log/state | Sensitive only masks display; does not strip runtime/state data | Protect state/plans/logs and remove unsafe log sources. |
| Workspace operator cannot apply | Provider identity lacks cloud permission or team lacks workspace permission | Check both independent permission layers. |
| Variable set change hits many workspaces at once | Global/project set has wide scope | Split sets, roll out carefully, and review plans per scope. |

## 22. Permissions and variables design checklist

Before putting a workspace into production, verify:

- Terraform variables and environment variables are categorized properly.
- Every key has a clear owning source.
- Variable sets apply only to required workspaces/projects.
- There are no unintended duplicate keys.
- Priority variable sets are used only when explicitly justified.
- Sensitive values are marked Sensitive and protected across runtime/state/plans.
- Production secrets are never distributed to development workspaces.
- Team access follows least privilege.
- Permission to manage variable sets is separated from queue/apply rights where possible.
- HCP Terraform permissions are not confused with cloud provider permissions.
- Rotation, revocation, and auditing procedures exist.
- Wide-reaching variable set changes undergo proper review and rollout.

## 23. Hands-on exercise

Design two workspaces `app-development` and `app-production` inside a simulated organization. The goal is to identify shared variables, per-environment variables, secrets, and team permissions.

Illustrative Terraform configuration:

```hcl
variable "environment" {
  type = string
}

variable "region" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "database_password" {
  type      = string
  sensitive = true
}

resource "terraform_data" "deployment" {
  input = {
    environment   = var.environment
    region        = var.region
    instance_type = var.instance_type
  }
}
```

Variable sets design:

| Set | Scope | Variables |
| --- | --- | --- |
| `org-baseline` | Global | `organization_name` or non-secret tags |
| `app-development` | Development workspace or development project | `environment`, `region`, `instance_type` |
| `app-production` | Production workspace or production project | `environment`, `region`, `instance_type` |
| `production-secrets` | Only production workspaces needing the secret | `database_password` (Sensitive) |

Team design:

| Team | Target permissions |
| --- | --- |
| `platform-admins` | Administer organization and shared variable sets |
| `app-developers` | Read/Plan or appropriate access on development; do not manage production secrets |
| `production-operators` | Operate production workspace under approval policy |
| `security-auditors` | Read-only and auditing within assigned scope |

Tasks:

1. Classify each variable as a Terraform variable or environment variable.
2. Determine which variables belong to global, project, or workspace scope.
3. Identify which variables require Sensitive and explain why.
4. Draw a team-to-workspace and team-to-variable-set mapping diagram.
5. Specify which team can create/edit variable sets and which teams can only run plans.
6. Describe how to verify precedence when a workspace variable and a variable set share a key.
7. Design a rotation workflow for `database_password` without putting the value into Git or logs.
8. Identify how to provision cloud credentials via workload identity if supported by the platform/provider.
9. Create a review checklist before assigning a production variable set.
10. Describe the audit evidence to retain when modifying a shared variable set.

The lab uses `terraform_data` to focus on variable configuration without creating cloud resources. Results can be presented with diagrams and permission tables if you do not have an experimental HCP Terraform organization.

## Self-check

- How do Terraform variables differ from environment variables?
- Why does a key `environment` in the Environment category not automatically become `var.environment`?
- How do variable sets reduce duplicated configuration?
- When should you use global, project, or workspace scope?
- Why should you avoid the same key appearing in multiple variable sources?
- What scenario do priority variable sets solve?
- Where does Sensitive mask values and what does it not protect?
- How does workspace access differ from organization permissions?
- Why should variable set management permissions be reviewed separately?
- How are HCP Terraform permissions independent from cloud provider permissions?
- How can you prevent development workspaces from receiving production secrets?
- What must be audited and rotated when changing credentials?

## References

- HCP Terraform variables: https://developer.hashicorp.com/terraform/cloud-docs/workspaces/variables
- HCP Terraform variable sets: https://developer.hashicorp.com/terraform/cloud-docs/workspaces/variables/variable-sets
- HCP Terraform teams and permissions: https://developer.hashicorp.com/terraform/cloud-docs/users-teams-organizations/permissions
- HCP Terraform workspace access: https://developer.hashicorp.com/terraform/cloud-docs/workspaces/settings/access
