# Mapping Relationships Between Configuration, Tooling, State, and Target Systems

Infrastructure as Code (IaC) turns infrastructure into configuration that can be versioned, reviewed, tested, and deployed repeatably. To understand how an IaC change travels from source code to running resources, it is necessary to distinguish four components: **configuration**, **tooling**, **state**, and **target systems**.

Configuration describes the desired infrastructure state. The IaC tool reads configuration, resolves modules and dependencies, and works with providers to query or modify the platform. State records the mapping between a resource address in the configuration and the object the tool manages, along with its known attributes. The target system is the cloud account, virtualization platform, cluster, or service that actually holds the resources.

These four components coordinate through the plan and apply steps. If a team confuses state with actual infrastructure, treats the provider as the target system, or fails to verify the right environment, it can create resources in the wrong place, miss drift, or lose the ability to manage resources. This lesson walks through how to model these relationships, read the data flow, and trace a change from configuration to the target system.

## 1. Identifying the Four Components

### 1.1. Configuration: Describing the Desired State

Configuration is the set of files declaring resources, modules, variables, outputs, and dependency rules. With Terraform, configuration is typically written in HCL.

Example:

```hcl
variable "environment" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

variable "private_subnet_cidr" {
  type = string
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = {
    Name        = format("platform-%s", var.environment)
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.private_subnet_cidr

  tags = {
    Name = format("private-%s", var.environment)
  }
}

output "vpc_id" {
  value = aws_vpc.main.id
}
```

This configuration describes a VPC and a subnet that must belong to that VPC. The reference `aws_vpc.main.id` creates an implicit dependency: Terraform needs to know the VPC ID before sending the request to create the subnet.

Configuration is declared intent, not proof that a resource exists. Having a resource block in a file does not mean the cloud has successfully created the resource.

Configuration can be split across multiple files and modules. During evaluation, Terraform assesses them as one unified configuration in the active root module, along with the selected variables and dependencies.

### 1.2. Tooling: Analyzing and Orchestrating Changes

The IaC tool reads the configuration, builds the dependency graph, compares state, generates a plan, and invokes providers. In this example, the Terraform CLI is the primary orchestrator.

Related components:

- **Terraform CLI:** reads configuration, evaluates expressions, creates plans, and orchestrates apply runs.
- **Provider plugin:** translates resource/data source operations into platform-appropriate API requests and reads resource information.
- **Module:** packages reusable configuration and defines input/output interfaces.
- **Backend:** stores state and may provide locking mechanisms.
- **Registry or module source:** supplies providers and modules at the selected versions.
- **CI/CD runner:** executes IaC commands in a pipeline, providing the appropriate environment and identity.

The tool does not become the cloud account itself. The Terraform CLI orchestrates operations; the provider is the API integration layer; the cloud or virtualization platform is where resources are actually created.

### 1.3. State: Recording What the Tool Manages

Terraform state stores information to map resource addresses in configuration to real-world objects. State typically includes:

- Resource address, such as `aws_vpc.main`.
- Remote object ID, such as the VPC ID.
- Attributes recorded by the provider.
- Relationships and metadata for resource management.
- Lineage and serial information to identify state history.

State helps Terraform know which resource in configuration corresponds to which object on the platform. Without state or a valid mapping, Terraform may not recognize an existing resource as an object it should manage.

State is not the desired configuration. Nor is it a complete, always-up-to-date replica of actual infrastructure. State reflects the data Terraform recorded during the most recent refresh or apply; someone could have modified resources in the cloud after that point.

### 1.4. Target System: Where Resources Actually Exist

A target system can be:

- An AWS account and region.
- An Azure subscription and resource group.
- A Google Cloud project and region/zone.
- A Kubernetes cluster and namespace.
- A virtualization platform or private cloud system.
- An internal service with an API supported by a provider.

The target system holds the actual state of resources. For example, the VPC, subnet, security group, and route table exist in a specific AWS account/region.

When identifying a target system, you need to know at least the identity, account/project/subscription, region or cluster, backend, and workspace. A valid configuration can still create resources in the wrong place if the pipeline uses the wrong credentials or provider configuration.

## 2. Overall Relationship Model

The relationship among the four components can be drawn as follows:

```mermaid
flowchart LR
    C["Desired configuration<br/>HCL, variables, modules"]
    T["IaC tool<br/>Terraform CLI"]
    P["Provider plugin<br/>AWS/Azure/GCP/Kubernetes"]
    S["State<br/>Backend and resource mapping"]
    R["Target system<br/>Cloud, cluster, platform"]
    C --> T
    T <--> S
    T --> P
    P <--> R
    R --> P
    P --> T
    T --> S
```

This flow can be read in two directions:

- **Reading and planning:** the tool reads configuration, reads state, asks the provider to query the target system, and computes differences.
- **Execution:** the tool sends actions through the provider to the target system, then records the results in state.

State is the datastore the tool uses to manage resource mappings. The provider is the bridge between the tool and the target system's API. Configuration is the desired description. The target system is the entity being changed.

This model also shows how the four components can diverge:

- Configuration changes but has not been applied.
- The target system changes manually while configuration stays the same.
- State becomes stale or no longer maps accurately to resources.
- Tooling/provider or connection identity changes, causing the same configuration to produce different results.

## 3. Flow from Source Code to Resources

An IaC change goes through several steps. With Terraform, the basic workflow can be represented as follows:

```mermaid
flowchart TD
    A["Commit configuration"] --> B["CI runner checks out exact code version"]
    B --> C["Terraform init"]
    C --> D["Load modules and providers"]
    D --> E["Read configuration, variables, and dependencies"]
    E --> F["Read state from backend"]
    F --> G["Provider refreshes target system"]
    G --> H["Generate plan"]
    H --> I["Review and approval"]
    I --> J["Apply plan"]
    J --> K["Provider calls target system API"]
    K --> L["Resources created or updated"]
    L --> M["Write results to state"]
```

### 3.1. Initializing Dependencies

The command:

```bash
terraform init
```

initializes the working directory, downloads the required providers and modules, and configures the declared backend. A lock file keeps the selected provider versions consistent across runs.

If provider or module versions change, the tool may see different schemas or behaviors. Therefore, dependency changes should be reviewed, and providers should not be upgraded arbitrarily during production deployments.

### 3.2. Reading State and Refreshing

Terraform reads the current state from the backend. During a normal plan, providers are invoked to read the current attributes of queryable resources. This process updates observed information and detects out-of-band changes.

Refreshing does not mean Terraform has modified infrastructure. It gathers actual information so the tool can compute an appropriate plan.

### 3.3. Generating and Reviewing the Plan

The command:

```bash
terraform plan -out="staging.tfplan"
```

generates a plan based on configuration, variables, providers, state, and data read from the target system.

The plan shows proposed operations such as creating, updating, replacing, or deleting resources. Reviewers must verify the right environment, resource counts, and critical attributes before approving.

### 3.4. Applying and Writing State

The command:

```bash
terraform apply "staging.tfplan"
```

executes the saved plan. Terraform calls the provider; the provider calls the platform API; the platform performs the operations. Once results return, Terraform updates state to record the new mappings and attributes.

If an apply fails partway through, some operations on the target system may have already completed. Check state and actual resources, then generate a new plan to determine the remaining work.

## 4. Distinguishing State from Actual State

A common misconception is treating state as the infrastructure itself. The two are related, yet serve different purposes.

Suppose state records that a security group only allows HTTPS from the internal network. Later, an operator adds a rule allowing Internet access via the cloud console.

| Component | Before manual change | After manual change |
|---|---|---|
| Configuration | Allows HTTPS only from internal network | Unchanged |
| State | Records internal rule | May still record internal rule until refreshed |
| Target system | Only internal rule exists | Public rule added |
| Tooling | Has not observed new change yet | Can detect drift in the next plan |

This is configuration drift. Terraform must refresh through the provider to observe the new actual state. A normal plan afterward may propose removing the undeclared rule to bring the target system back to the desired configuration.

If the team decides to keep the new rule, the source code must be updated and reviewed. Updating state alone via refresh-only without modifying configuration means a normal plan may continue proposing to revert the resource to the old configuration.

### 4.1. What Is the Role of Refresh-Only?

The command:

```bash
terraform plan -refresh-only
```

creates a plan focused on updating state based on information the provider reads from the target system. When applying a refresh-only plan, Terraform updates state without making remote infrastructure changes the way a normal plan does.

Therefore:

- Use a normal plan to see how Terraform wants to change the target system to match configuration.
- Use refresh-only to see how state needs to be updated to reflect the target system.
- Do not treat refresh-only as an operation that automatically fixes drift.

## 5. The Provider Is a Bridge, Not Where State Lives

A provider implements the schema and behavior of resources/data sources for a platform. For example, the AWS provider supplies VPC, subnet, security group resources, and related data sources.

When configuration contains:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}
```

Terraform knows the resource address and desired attributes. The AWS provider knows how to translate the request into the right API call to create the VPC on AWS and how to read that VPC during future refreshes.

Keep these distinct:

| Component | Responsibility |
|---|---|
| Terraform configuration | Declares resources and desired attributes |
| Terraform CLI | Parses, builds dependency graph, plans, and orchestrates apply |
| Provider | Defines schema, reads and manipulates resources via API |
| Backend/state | Stores mappings and resource management metadata |
| Cloud API | Receives requests and returns results |
| Target system | Maintains actual resources |

A provider is not a state backend. A backend does not create VPCs. The Terraform CLI does not directly host resources like a cloud server. Understanding these boundaries helps pinpoint where to investigate when a step fails.

## 6. Dependency Graph Connects Resources

IaC configurations typically declare multiple interrelated resources. Terraform builds a dependency graph to determine execution order.

Example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.private_subnet_cidr
}

resource "aws_route_table" "private" {
  vpc_id = aws_vpc.main.id
}

resource "aws_route_table_association" "private" {
  subnet_id      = aws_subnet.private.id
  route_table_id = aws_route_table.private.id
}
```

Resource references establish dependencies:

- The subnet needs the VPC ID.
- The route table needs the VPC ID.
- The route table association needs the subnet ID and route table ID.

Simple graph:

```mermaid
flowchart TD
    VPC["aws_vpc.main"]
    SUB["aws_subnet.private"]
    RT["aws_route_table.private"]
    ASSOC["aws_route_table_association.private"]
    VPC --> SUB
    VPC --> RT
    SUB --> ASSOC
    RT --> ASSOC
```

Terraform can execute independent operations in parallel when the dependency graph allows. When deleting resources, the order is typically reversed to remove dependent objects first.

Avoid adding `depends_on` to every resource. Only use explicit dependencies when a real relationship exists that is not expressed through data references. A dependency graph describes operational ordering; it does not replace architecture design or application readiness checks.

## 7. State Backends and Environment Boundaries

State must be stored where it fits how the team operates. Local state can be useful for individual experimentation; team or production environments generally require a remote backend with authentication, encryption, locking, and backup.

A root module can use backends and workspaces to scope state. Ensure the backend key, workspace, account, and region match the intended deployment environment.

For example, two environments:

| Attribute | Staging | Production |
|---|---|---|
| Configuration | Same module, staging variables | Same module, production variables |
| Workspace/state key | `staging` | `production` |
| Account/project | Test account | Production account |
| Role | Staging permissions | Production permissions |
| Approval | Per staging workflow | Under production controls |

Do not rely solely on workspace names to confirm an environment. Pipelines must verify the cloud identity and target backend before planning/applying. If staging configuration accidentally runs with production credentials and production state, an operation intended as a test can affect a live system.

Separating state by environment or ownership boundary can reduce permission scope and contention, though cross-state dependencies must be designed clearly. Splitting state too finely can increase remote state complexity and deployment ordering overhead.

## 8. Example: Tracing a Change from Configuration to Target System

Suppose a team needs to expand the staging VPC from `10.40.0.0/16` to `10.50.0.0/16`.

Before the change:

- Configuration declares CIDR `10.40.0.0/16`.
- State maps `aws_vpc.main` to the current VPC ID.
- The target system has the VPC with the running CIDR.
- Terraform/provider can read the current attributes.

The team updates the variable in the staging file:

```hcl
vpc_cidr = "10.50.0.0/16"
```

When running plan, Terraform compares the desired value against the actual attributes and provider schema. Depending on the resource, changing a CIDR may not support an in-place update and may require replacing the VPC or related resources. Reviewers must read the exact action proposed by the plan.

Trace table:

| Step | Configuration | Tooling/provider | State | Target system |
|---|---|---|---|---|
| Before change | Old CIDR | Locked CLI/provider versions | VPC ID and known attributes | Existing VPC |
| Edit code | New CIDR | Not executed yet | Unchanged | Unchanged |
| Plan | New value evaluated | Refreshes and computes diff | Read, may be refreshed | Queried |
| Review | Plan inspected | Not applied yet | Unchanged by review | Unchanged by review |
| Apply | New config executed | Provider calls API | Records results | Created/updated/replaced per plan |

If the plan proposes replacing the VPC, the team must check subnets, routes, security groups, connectivity, and dependent data before applying. A small change in a variable file can have a major impact on the target system.

## 9. When the Four Components Fall Out of Sync

Different symptoms often point to which component or relationship has an issue.

| Symptom | Potentially broken relationship | What to check |
|---|---|---|
| Resource block exists, but resource does not | Configuration not applied yet, or apply failed | Plan, apply logs, and target API |
| Resource exists, but Terraform wants to create a new one | State lacks mapping or wrong state | Backend, workspace, import, and resource address |
| Plan wants to change an attribute nobody just edited in Git | Drift or differing refresh data | Audit logs and actual state |
| Apply affects wrong account/region | Wrong identity or provider configuration | Caller identity, account, region, and role |
| Provider reports resource not found | ID in state is invalid or wrong environment | State mapping and target API |
| Two pipelines collide | Same state accessed concurrently | State locking and concurrency controls |
| Apply errored, yet resource appeared | Partial operation completed | State, API, and a new plan |
| Different results between local machine and CI | Different tool version, variables, or credentials | CLI version, lock file, environment, and backend |

Do not edit state immediately when seeing an error. First, identify where configuration, state, tooling, and target system diverge. Operations like import, `state mv`, `state rm`, or `state push` alter how Terraform manages resources and must follow a controlled recovery procedure.

## 10. Tracing and Reproducing a Deployment

To know exactly which configuration a deployment used and where it acted, store metadata alongside the pipeline run:

- Commit SHA or source version.
- Root module and module sources/versions.
- Terraform/OpenTofu CLI version.
- Provider versions and lock file.
- Variable set or input configuration version identifier.
- Backend, state key, and workspace.
- Cloud account/project/subscription, region, or cluster.
- Role or workload identity used.
- Plan artifact and approval identifier.
- Start time, end time, and apply outcome.

Do not store secrets, tokens, or full state in metadata. Plan artifacts and state can contain sensitive data, so restrict read access, encrypt them, and set retention expiries.

When investigating a change, this metadata links a commit to a plan, a plan to an apply, and an apply to an identity and target system. Without environment or state key details, it is very difficult to prove which resources were changed.

## 11. Security and Access Control per Component

Each component requires appropriate permissions and safeguards:

| Component | Risk | Control |
|---|---|---|
| Configuration | Secrets committed, unreviewed changes | Git review, secret scanning, branch protection |
| Tooling/runner | Pipeline tampered with or credentials stolen | Isolated runners, pinned versions, short-lived identity |
| Provider/dependencies | Untrusted plugins or modules | Lock file, trusted sources, controlled upgrades |
| State/backend | Data leakage or concurrent writes | Encryption, IAM, locking, versioning, auditing |
| Target system | Actions in wrong account or overly broad permissions | Least-privilege roles, policies, account/region verification |
| Plan/artifact | Data exposure or applying wrong plan | Private artifacts, tied to commit, approval, and expiry |

Do not grant the same broad administrative permissions to every job. Jobs that only run formatting and validation do not need cloud credentials. Plan jobs need appropriate read permissions; apply jobs need resource modification permissions within the approved scope.

## 12. Exercise: Modeling an IaC Change

Use the following exercise to check understanding of the relationships among the four components.

**Scenario:** A team manages a VPC and private subnet with Terraform. The team updates the subnet CIDR in a pull request, generates a plan in CI, a reviewer approves it, and the pipeline applies it.

Fill in the role of each component:

| Component | Questions to answer |
|---|---|
| Configuration | Which file/module declares the new CIDR? Which variable supplies the value? |
| Tooling | Which CLI and provider versions run plan/apply? What ordering does the dependency graph require? |
| State | Which resource address maps to the VPC/subnet ID? Which backend/key holds the state? |
| Target system | Which account/project, region, and VPC will receive the change? |

Then trace the flow:

1. Commit contains the new configuration.
2. CI initializes the exact tool and provider versions.
3. Terraform reads the right state and refreshes via the provider.
4. The plan is saved along with commit and environment metadata.
5. Reviewer confirms create/update/replace/delete actions.
6. Apply uses the exact approved plan artifact.
7. Provider calls the target system's API.
8. Terraform writes the new state.
9. The team verifies actual resources and runs a verification plan.

A reference diagram:

```mermaid
flowchart TD
    G["Git commit"] --> CI["CI runner"]
    CI --> INIT["Terraform CLI + provider"]
    INIT --> CFG["Configuration and variables"]
    INIT <--> ST["Remote state"]
    INIT <--> API["Provider API calls"]
    API <--> CLOUD["Target cloud account/region"]
    INIT --> PLAN["Saved plan"]
    PLAN --> REVIEW["Review and approval"]
    REVIEW --> APPLY["Apply approved plan"]
    APPLY --> API
    APPLY --> ST
```

The exercise is complete when you can point out which data is read, which component generates requests, where state is stored, and which system is actually modified. If you cannot identify the account, region, workspace, or backend, the model is not yet safe enough for deployment.

## 13. Pre-Plan and Pre-Apply Checklist

Before executing an IaC change, verify:

- [ ] Configuration and variables reflect the reviewed desired state.
- [ ] Module, provider, and Terraform/OpenTofu versions are specified.
- [ ] Dependency graph has no missing relationships or cycles.
- [ ] Backend, state key, and workspace match the environment.
- [ ] State accurately maps resource addresses to resource IDs.
- [ ] Pipeline execution identity is verified.
- [ ] Account/project/subscription, region, or cluster matches the target system.
- [ ] Plan is refreshed and displays the expected operations.
- [ ] Replace/destroy operations and dependent impacts have been evaluated.
- [ ] Plan artifact is tied to the reviewed commit and environment.
- [ ] Apply uses the exact approved artifact.
- [ ] After apply, state and actual resources are verified.
- [ ] Logs and artifacts do not expose secrets or sensitive data.

## 14. Common Misconceptions

- **Treating configuration as actual resources:** a resource block only describes desired intent; it does not prove an apply succeeded.
- **Treating state as a live copy of the cloud:** state can become stale and requires refresh to detect drift.
- **Treating the provider as the backend:** the provider talks to resource APIs; the backend stores state.
- **Treating the Terraform CLI as the target system:** the CLI orchestrates, while resources live on the cloud or managed platform.
- **Failing to check workspace and account:** the exact same configuration can affect a different environment.
- **Assuming a no-change plan means everything is safe:** providers can only read supported attributes that permissions allow.
- **Assuming a failed apply means nothing changed:** partial API operations may have already completed.
- **Not tying plans to commits:** an apply might execute a plan generated from different configuration.
- **Editing state to hide errors:** this can break mappings or cause Terraform to manage the wrong resource.
- **Ignoring the dependency graph:** creation/deletion ordering might fail to satisfy relationships between resources.

## Conclusion

Configuration, tooling, state, and target systems are four distinct yet tightly linked components in IaC. Configuration describes desired state; tooling and providers analyze, plan, and call APIs; state records mappings and data Terraform knows; and target systems hold actual resources. Planning connects these components by comparing configuration, state, and refreshed data; applying executes actions via providers and updates state. When you can map that flow and accurately trace commits, tool versions, backends, identities, and environments, a team can understand where changes go, why drift occurs, and how to keep environments consistent.
