# Limitations of Workspaces or Directories in Guaranteeing Isolation

When organizing Infrastructure as Code (IaC), teams often separate environments using workspaces, directories, or separate root modules. This organization makes managing configurations and state more convenient, but workspace names or directory paths themselves do not create a security boundary. If environments still share credentials, access permissions, cloud accounts, or state backends, a mistaken operation can still affect another environment.

To understand the actual level of isolation, distinguish between **configuration organization boundaries**, **state boundaries**, and **security/operational boundaries**. Workspaces and directories primarily support the first two layers. Strong isolation additionally requires separate IAM permissions, separate accounts or projects, authorized backends, segmented networks, and independent deployment workflows.

## 1. Three Isolation Layers to Distinguish

An IaC environment can be examined across three layers:

| Layer | Goal | Example Mechanisms |
|---|---|---|
| Configuration organization | Help teams identify each environment's configuration set and inputs | dev, staging, production directories; workspaces; root modules |
| State management | Prevent runs from overwriting or managing the same set of resources | Separate state, separate backend keys, locking, state read/write permissions |
| Security and operations | Restrict who can affect an environment and limit blast radius on errors | Separate accounts/projects/subscriptions, separate IAM roles, network policies, separate pipelines and approvals |

A production directory may make production configuration easy to recognize, yet the operating system still allows anyone with access to read or run those files. A production workspace may keep separate state, yet users can still select another workspace if they have access to the backend and appropriate credentials.

Therefore, when evaluating isolation, do not stop at asking whether workspaces or directories have been separated. Also ask where state is stored, who has permission to read/write state, which identity the tool is using, and which resources that identity can affect.

## 2. Limitations of Terraform CLI Workspaces

Terraform CLI workspaces allow a single configuration directory to work with multiple independent states. Each workspace has its own state, allowing the same configuration to manage multiple similar infrastructure instances.

For example, an operator can create and switch workspaces:

~~~bash
terraform workspace new dev
terraform workspace new staging
terraform workspace new production

terraform workspace select staging
terraform workspace show
~~~

Terraform can use the workspace name via the `terraform.workspace` expression to change resource names or certain parameters:

~~~hcl
locals {
  environment = terraform.workspace
}

resource "aws_s3_bucket" "logs" {
  bucket = format("example-%s-logs", local.environment)
}
~~~

The snippet uses the workspace name to generate different bucket names across deployments. This naming helps avoid resource name collisions, but it does not prevent an identity with broad permissions from accessing or modifying resources in another workspace.

Workspaces have separate state, yet they still share the configuration directory, backend configuration, and most of the execution context. If the same provider configuration uses an AWS identity with permissions across both dev and production, anyone able to run Terraform with that identity can still affect both environments.

Terraform CLI workspaces do not automatically provide:

- Authorization so dev users can only see the dev workspace.
- Separate cloud identities per workspace.
- Independent network policies or cloud accounts.
- Physically separate backends or separate access permissions per state.
- Mandatory approval mechanisms before applying production.
- Guarantees that the operator has selected the right workspace before running commands.

As a result, CLI workspaces are generally suitable when multiple similar deployments are needed under the same operations team and the same access permission model. They are less suitable when production requires separate permission boundaries, identities, approval workflows, or security policies.

### Do not confuse Terraform CLI workspaces with remote orchestration service workspaces

The term "workspace" is also used in services such as HCP Terraform. A remote service workspace can serve as a unit for managing configuration, state, variables, member permissions, and run workflows according to the service's capabilities. Those controls come from the remote orchestration platform and how configurations are organized, not automatically from the Terraform CLI workspace concept.

When evaluating a design, clarify whether you mean a CLI workspace, a remotely managed service workspace, or a working directory in a repository. The concepts share a name, but their boundaries and authorization capabilities differ.

## 3. Limitations of Separating Directories

A common pattern is creating a separate root module for each environment:

~~~text
infrastructure/
  modules/
    network/
    application/
    storage/
  environments/
    dev/
      main.tf
      backend.hcl
      terraform.tfvars
    staging/
      main.tf
      backend.hcl
      terraform.tfvars
    production/
      main.tf
      backend.hcl
      terraform.tfvars
~~~

Each environment directory can hold its own root module configuration, input variables, and backend configuration. This helps teams clearly see the entry point of each run and reuse the same modules with different parameters.

However, directories are only filesystem boundaries:

- Anyone with repository read access can read multiple environment directories.
- Anyone permitted to run pipelines can pick another environment's path if the pipeline does not restrict it.
- Two directories can accidentally point to the same backend key or the same state.
- Two root modules can share an IAM role that has permissions across all accounts or projects.
- A script in a parent directory can run multiple root modules within the same job.
- Separating directories does not stop users from calling cloud APIs directly using available credentials.

Thus, separating directories reduces confusion in code structure, but it is not enough to prevent unauthorized access or changes.

## 4. Separate State Is Necessary but Not Sufficient

Each environment should have its own state so plans/applies only track resources within the defined scope. For example, dev and production should not share a single state containing both test servers and production databases.

With an S3 backend, separate keys can be used:

~~~hcl
terraform {
  backend "s3" {}
}
~~~

Example backend configuration file for dev:

~~~hcl
bucket = "company-terraform-state"
key    = "dev/network/terraform.tfstate"
region = "ap-southeast-1"
~~~

The backend configuration file for production uses a different key:

~~~hcl
bucket = "company-terraform-state"
key    = "production/network/terraform.tfstate"
region = "ap-southeast-1"
~~~

The team can initialize the corresponding directory with the selected backend file, for instance:

~~~bash
terraform init -backend-config=backend.hcl
~~~

Separate keys prevent states from overwriting the same object. However, if the same IAM role has permission to read, write, or delete across the entire bucket, production state can still be accessed from a dev pipeline. Separating keys does not automatically create independent access permissions.

To protect state, consider:

- Read, write, and delete permissions scoped per environment or per backend.
- Encryption at rest and in transit.
- State locking or concurrency controls appropriate for the backend.
- State backups and recovery capabilities.
- Access and change logs.
- Restricting state access because state can contain sensitive data.

If sensitivity is high, use a separate bucket, storage account, or backend for production with dedicated IAM policies. This creates a clearer permission boundary than merely using different keys in the same bucket.

## 5. Credentials and IAM Permissions Determine Blast Radius

An IaC tool executes operations using the identity leveraged by the provider or deployment system. If all environments share a single credential with broad administrative privileges, separate workspaces or directories cannot prevent affecting the wrong environment.

A safer design typically includes:

- The dev deployment identity has permissions only on the dev account or project.
- The staging identity has permissions only on staging.
- A dedicated production identity, usable only by the production pipeline or authorized personnel.
- Separating read/plan permissions from apply permissions where tools and workflows support it.
- Granting state access permissions by environment and by role.
- Short-lived credentials or workload identities instead of long-lived access keys where supported by the platform.

Example separation:

| Identity | Permitted Scope | Operations |
|---|---|---|
| iac-dev-runner | Dev account/project | Plan and apply dev |
| iac-staging-runner | Staging account/project | Plan; apply per staging workflow |
| iac-production-plan | Production account/project, required read permissions | Read state and generate plans |
| iac-production-apply | Production account/project, scoped modification permissions | Apply after approval |

Identity names in the table are examples only. What matters is that actual permissions are constrained by IAM, trust policies, and cloud platform policies. Do not rely on a variable name like `environment=production` or conditionals in source code to replace platform-side access controls.

## 6. Accounts, Projects, and Subscriptions Create Stronger Boundaries

When high isolation is required, consider separating environments at the account or equivalent management unit level:

- Separate AWS accounts for dev, staging, and production.
- Separate Azure subscriptions or management groups with appropriate policies.
- Separate Google Cloud projects, which may reside in folders or organizations according to the governance structure.

This boundary separates many resource types and policies such as IAM, quotas, billing, audit logs, networks, and policies. It reduces the likelihood that a test-environment credential can modify production resources, provided cross-account trust and permissions are properly configured.

Separating accounts/projects does not automatically guarantee absolute safety. Cross-account permissions, service principals, role assumption, network peering/topology, and central admin accounts can still create access paths between environments. Both inherited permissions and trust relationships must be inspected.

For critical environments, establish organization-level guardrails such as policies prohibiting disabling audits, deleting security logs, restricting deployment regions, or requiring encryption. These guardrails reduce risk even when IaC code contains errors.

## 7. Networks and Data Also Need Isolation

Two environments with separate state and separate IAM can still share a flat network or the same data store. This can create unwanted access paths.

Evaluate:

- Do network ranges, subnets, routes, and firewalls distinguish environments?
- Can production be reached directly from dev networks or test workstations?
- Do databases and buckets have access policies restricted by identity and environment?
- Can production secrets be read from a dev pipeline?
- Do logs, backups, and test data contain production information?
- Are there any data-sharing flows that require approval, filtering, or anonymization?

Dev environments should use synthetic data or appropriately processed data. Do not copy production data to a less protected environment simply because directories and state are separated.

## 8. Pipelines Can Break Isolation If Permissions Are Not Restricted

A repository may contain multiple environment directories, yet the pipeline still decides which commands run, with which credentials, and on which branch or event.

For example, a pipeline might accidentally run `terraform apply` in the production directory when a pull request only modified dev configuration. Or a dev job might receive production secret variables because secret scoping is configured too broadly.

CI/CD workflows should:

1. Determine the environment from controlled pipeline configuration, not solely from a user-supplied string.
2. Bind jobs to the exact corresponding root module directory and backend.
3. Issue separate credentials per environment and only for the duration the job needs.
4. Scope secrets by environment, branch, repository, or appropriate deployment context.
5. Require separate review and approval for production.
6. Use plan artifacts tied to a specific commit and environment; re-verify before apply.
7. Record the approver, execution identity, commit, backend, and deployment outcome.
8. Block dev jobs from accessing production credentials or backends using permissions in the CI/CD system and cloud platform.

Conditions in pipeline YAML or shell commands help reduce operational mistakes, but actual permissions must still be enforced at the credential issuer and target platform. If a dev job can obtain production credentials, a flawed or bypassed check can defeat directory separation.

## 9. Comparing Isolation Levels Across Organizational Approaches

| Organizational Approach | Separates Configuration | Separates State | Separates Execution Permissions | Achieved Isolation Level |
|---|---|---|---|---|
| Workspace names only | No; shared configuration | Separate state per workspace | Not separated automatically | Low |
| Separating directories only | Yes | Depends on configured backend | Not separated automatically | Low |
| Separating directories and backend keys | Yes | Yes | Not separated if backend/cloud permissions are shared | Moderate for organization and state |
| Separating root modules, backends, and IAM roles | Yes | Yes | Authorized by role | Higher, depending on permission scope |
| Separating accounts/projects, state backends, IAM, networks, and pipelines | Yes | Yes | Multi-layer boundaries | Stronger for sensitive environments |

No single model fits every organization. The isolation level should correspond to the impact of modifying the wrong environment, compliance requirements, ownership, and operational cost.

## 10. A Reference Model for Dev, Staging, and Production

An organization can structure its repository and platform as follows:

~~~text
infrastructure/
  modules/
    network/
    application/
    storage/
  environments/
    dev/
    staging/
    production/
~~~

Shared modules are versioned and tested. Each environment directory is a separate root module with its own inputs and state backend. On the cloud side, there are separate accounts or projects along with deployment identities scoped by environment. The production pipeline has separate approvals and credentials.

~~~mermaid
flowchart TD
    A["IaC Repository"] --> B["Shared modules"]
    A --> C["Root module: dev"]
    A --> D["Root module: staging"]
    A --> E["Root module: production"]
    B --> C
    B --> D
    B --> E
    C --> F["Dev state + dev identity"]
    D --> G["Staging state + staging identity"]
    E --> H["Production state + production identity"]
    F --> I["Dev account/project"]
    G --> J["Staging account/project"]
    H --> K["Production account/project"]
    H --> L["Production approval gate"]
~~~

In this model, modules are reused while state and deployment permissions are separated by environment. Teams can share configuration logic while applying different scale, quotas, networking, and policies through controlled inputs.

## 11. Common Isolation Pitfalls

| Mistake | Why Workspaces/Directories Do Not Prevent It | Control to Add |
|---|---|---|
| Running in the wrong workspace | Users can still switch workspaces if permitted | Workspace checks, pipeline guards, and per-environment credentials |
| Two directories sharing state | Different paths but the same backend key | Define separate backends and verify state mapping |
| Dev using an org-wide admin credential | Workspaces do not restrict cloud permissions | Separate IAM roles and least privilege |
| Dev pipeline reading production secrets | Directories do not control CI/CD secret scopes | Separate secret scopes and deployment permissions |
| Shared module deleting out-of-scope resources | Module may be called with the wrong provider or state | Verify passed providers, ownership, and plans |
| Dev accessing the production database | Separate state does not block network paths or data permissions | Network segmentation, IAM/database policies, and appropriate data |
| Users having permission to delete production state | Separate keys do not help if IAM allows deleting all keys | Separate backends/accounts, policies, and backups |

## 12. How to Verify an Isolation Design

Before putting a model into use, check these questions:

- Does each environment have a clearly defined root module or configuration?
- Is the workspace in use a Terraform CLI workspace or a remote service workspace?
- Does each environment have its own state and exact backend key?
- Are state read, write, and delete permissions restricted per environment?
- Which identity is the provider using, and which environments can that identity affect?
- Are accounts, projects, or subscriptions separated according to risk level?
- Are networks, secrets, data, logs, and backups appropriately restricted?
- Does the pipeline bind directories, backends, credentials, and approvals to the right environment?
- Are plans inspected to catch resources outside the intended scope?
- Is there a state recovery and investigation procedure if the wrong environment is targeted?

A useful test is using the dev identity to attempt reading production state and calling a non-modifying operation on production resources. If the dev identity can still access or operate outside its intended scope, the isolation boundary is not enforced at the permission layer.

## 13. Design Principles

- Use workspaces or directories to organize configurations and state as needed; do not treat their names as a security mechanism.
- Create separate state per environment and protect backend access permissions.
- Use separate execution identities with least privilege for each environment.
- Separate accounts, projects, or subscriptions when blast radius and security requirements demand strong boundaries.
- Segment networks and control data access between environments.
- Scope secrets and credentials by pipeline, environment, and identity.
- Require separate approvals and audit trails for production.
- Verify plans, backends, and identities before apply.
- Test cross-environment access permissions to verify boundaries through actual behavior.

Workspaces and directories are useful organizational tools in IaC. They help teams work more clearly with configurations and state, but true isolation depends on backends, identities, access permissions, platform accounts, networks, and pipelines. Designing these layers together reduces the risk that an operation in one environment impacts another.
