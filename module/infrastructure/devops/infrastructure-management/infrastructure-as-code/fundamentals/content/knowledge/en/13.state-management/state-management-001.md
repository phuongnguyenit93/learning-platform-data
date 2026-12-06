# Distinguishing Desired Configuration, Real Infrastructure, and Tool State

When using Infrastructure as Code (IaC), a team writes code to describe the required infrastructure, the IaC tool interacts with the platform's API to create or modify resources, and it simultaneously stores information that helps identify the resources it manages. These three parts are closely related, yet they are not the same thing: **desired configuration**, **real infrastructure**, and **tool-stored state**.

Confusing these three parts can lead operators to think that editing code already changed the infrastructure, assume that state is a complete copy of the running system, or delete state to resolve an error without understanding the consequences. Understanding them accurately helps you read a Terraform plan, handle configuration drift, adopt existing resources, and protect state data more safely.

## The three core parts of an IaC system

### Desired configuration

Desired configuration is the definition a team writes in IaC code to describe the resources needed and the attributes the team wants to control. In Terraform, the configuration typically lives in `.tf` files and may include resources, data sources, modules, variables, locals, outputs, providers, and other configuration blocks.

Example:

```hcl
resource "aws_instance" "web" {
  ami           = var.web_ami_id
  instance_type = "t3.small"

  tags = {
    Name        = "web-server"
    Environment = var.environment
  }
}
```

This snippet describes an AWS virtual machine with a specified image ID, instance type, and tags. It expresses the team's configuration intent. Merely writing or committing this snippet does not mean the virtual machine has been created or updated on AWS.

Desired configuration is usually managed in Git for change history, review, and reproducibility. Values that vary by environment can be passed through variables, configuration files, or pipelines. A configuration may contain attributes computed at deployment time; not every value is known before the tool queries the provider or creates the resource.

### Real infrastructure

Real infrastructure consists of the objects that actually exist or are provisioned on the platform, such as virtual machines, virtual networks, subnets, buckets, databases, IAM roles, firewall rules, or volumes. Actual state is managed by the API of the cloud provider, virtualization platform, network device, or target system.

Real infrastructure may be created by:

- The IaC tool in question, after a successful apply.
- Another IaC tool or another stack.
- An operator acting directly via the management console or CLI.
- An automated service, autoscaling system, or provider process.
- Legacy processes that existed before the organization adopted IaC.

Therefore, not every resource in a cloud account falls under the management of a specific Terraform configuration. The team needs to clearly establish which stack owns which resources and who has permission to modify them.

### Tool state

State is the data an IaC tool stores to record the relationship between declarations in code and the infrastructure objects the tool manages. In Terraform, state typically stores the resource address in the configuration, the object identifier from the provider, and the attributes the provider has read or the tool knows about.

For example, the address `aws_instance.web` in the configuration may be mapped to a specific EC2 instance ID. Thanks to this mapping, Terraform knows which virtual machine in AWS the `aws_instance.web` declaration represents, instead of creating a new machine on every run.

State is neither configuration code nor a complete, always-up-to-date copy of every infrastructure detail. It is management data required for planning and execution. Some attributes can be re-read by the provider during refresh; some values are computed during apply; some information may not be supported by the provider or may not be stored in the way an operator expects.

## How do the three parts relate to each other?

An IaC loop can be visualized as follows:

```mermaid
flowchart TD
    A[Desired configuration in code] --> C[IaC tool]
    B[Stored state] --> C
    D[Real infrastructure via API] <--> C
    C --> E[Plan: create, update, replace, or destroy]
    E --> F[Review and approval]
    F --> G[Apply]
    G --> D
    G --> B
```

During planning, the tool uses the desired configuration, the existing state, and information read from the target system to compute the required actions. When apply succeeds, the tool changes the real infrastructure and updates the state to reflect the new management result.

The three parts can diverge in several situations:

- Code has changed but has not been applied yet: the new desired configuration differs from the real infrastructure.
- An operator modifies a resource outside IaC: the real infrastructure differs from the configuration and prior state information.
- State is lost or corrupted: the resource still exists, but the tool no longer has the right mapping to it.
- A new resource is created outside the tool: the infrastructure contains an object that the stack's state does not yet manage.

Reading a plan and investigating discrepancies requires examining all three parts, not merely opening the code file or looking at the cloud console.

## Example of a single resource across the three parts

Suppose a Terraform configuration declares a web virtual machine:

```hcl
resource "aws_instance" "web" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"

  tags = {
    Name = "web-server"
  }
}
```

After a successful apply, an illustrative example can be interpreted as follows:

| Part | Content |
|---|---|
| Desired configuration | A resource with address `aws_instance.web`, declared image ID, instance type `t3.small`, and tag `Name=web-server` |
| Real infrastructure | An existing EC2 instance in AWS with an instance ID such as `i-0abc123...` along with its actual attributes |
| State | Records that `aws_instance.web` maps to that instance ID and the attributes stored by the provider for management |

If an operator changes the instance type directly on AWS to `t3.medium`, the real infrastructure now differs from the configuration. State may still hold the value known from the previous run until the tool re-reads the information. On the next plan, Terraform may detect the difference and propose updating the instance back to `t3.small`, or behave differently depending on the attribute, provider, and lifecycle rules.

If the operator only edits the code from `t3.small` to `t3.medium` without applying, the real infrastructure is still running `t3.small`. The state also does not yet represent an apply of the new configuration. The plan will show the proposed action to bring the resource to the new configuration.

## Resource address and resource identity

Terraform needs a stable address in the configuration to manage each resource instance. This address is formed from the module path, resource type, resource name, and optionally a key or index if `count` or `for_each` is used.

Examples:

| Configuration address | Meaning |
|---|---|
| `aws_vpc.main` | VPC resource named `main` in the root module |
| `aws_instance.web[0]` | First instance of a resource using `count` |
| `aws_instance.web["frontend"]` | Instance with key `frontend` of a resource using `for_each` |
| `module.network.aws_vpc.main` | VPC resource `main` inside the `network` module |
| `module.app["blue"].aws_instance.web` | Resource inside the module instance with key `blue` |

A resource address is an identifier in the configuration and state; it is not necessarily the same as the name or ID assigned by the provider. A provider ID is typically the identifier of the real object, such as an instance ID, ARN, resource ID, or API object name.

When renaming a resource or moving it into another module, Terraform may interpret the old address as removed and the new address as a different resource. Without instructing the tool about the address move, the plan may propose destroying the old resource and creating a new one. For purely structural changes, a `moved` block or appropriate state command can preserve the link between the old and new addresses.

Example:

```hcl
moved {
  from = aws_instance.web
  to   = module.compute.aws_instance.web
}
```

The `moved` block declares that the resource's address was moved in the configuration. You must verify that the Terraform version supports it and inspect the plan to confirm the operation is a state move rather than a virtual machine replacement. Do not delete resources or edit state manually just to make a destroy line disappear from the plan.

## How does Terraform use state during plan?

When running `terraform plan`, Terraform reads the configuration, reads the state, and queries providers to update information about managed resources (the refresh step, unless disabled with the corresponding option). The tool then compares the desired configuration against the known state and calculates the proposed changes.

A simple way to understand this flow:

1. Read the configuration in the root module and referenced modules.
2. Read the state from the configured backend.
3. Use providers to query the objects mapped in state, updating observed information.
4. Build the dependency graph and compute the necessary actions.
5. Display the plan showing resources to create, update, replace, or destroy.
6. If the plan is applied and the operation succeeds, write the new state to the backend.

In practice, some values are only known after a resource is created. The plan may show `known after apply` for these attributes. This is not necessarily an error; it is information that cannot be determined before the provider performs the operation.

A Terraform plan does not always see every attribute of every system. Refresh and drift detection capabilities depend on the provider, API, read permissions, and how attributes are modeled. Therefore, a plan showing no changes does not prove that the entire environment is free of drift.

## Common mismatch states across the three parts

### Code changed, infrastructure unchanged

A pull request has been merged and the new configuration is in Git, but the pipeline has not applied it yet. The desired configuration has changed while the real infrastructure remains in its previous state.

For example, the team changes `instance_type` from `t3.small` to `t3.medium`. Before apply, the virtual machine continues running the old instance type. The plan helps determine whether the change will happen in place or require replacing the resource, depending on the attribute and provider.

### Infrastructure modified outside IaC

An operator or another system modifies the resource directly. This is a common source of configuration drift. State may not yet reflect that change; the next refresh can read the new attribute.

The team needs to determine whether the out-of-band change was approved. If the change is valid, update the configuration to reflect the approved state. If the change is unauthorized, generate a plan to restore the state defined in code after evaluating the impact.

### Resource exists but is not yet managed by state

A virtual machine or network already existed before the team brought the project under Terraform. If you only declare a new resource without importing the existing object, Terraform may propose creating another resource.

The resource adoption workflow typically includes:

1. Identifying the exact existing object and its provider ID.
2. Writing a resource block describing the desired attributes.
3. Using an `import` block or the appropriate import command to bind the resource address to the existing object.
4. Running plan and adjusting the configuration to match the managed attributes.
5. Reviewing to ensure the tool does not propose unintended replacement or deletion.

Import brings a resource into Terraform state scope; it does not automatically write the entire desired configuration for the team. Operators still have to inspect the resource block and plan before applying.

### State lost or corrupted

If the state file is deleted, corrupted, or the backend becomes unreachable, real infrastructure does not vanish on its own. However, Terraform may lose the mapping between resource addresses and provider objects. Continuing to apply without restoring or re-establishing bindings properly can cause the tool to propose duplicate creation, omissions, or improper handling of resources.

When a state incident occurs, halt related applies, identify the backend and latest state version, inspect backups, and recover according to procedure. Do not delete state or create an empty state to "clear" an error without evaluating existing resources.

## Configuration drift and the role of state

Configuration drift is the difference between actual state and the state described or expected in code. State participates in detecting and managing differences, but it is not the sole source of truth.

You can distinguish:

- **Desired configuration:** what the team wants to maintain, described in code and inputs.
- **Observed infrastructure:** attributes the tool reads from the API or target system at refresh time.
- **Stored state:** data the tool keeps to map resource addresses to objects and store required attributes.

When a plan detects a difference, the proposed action depends on the configuration, state, provider, and lifecycle rules. It may update the resource back to the value in code, replace the resource, ignore an attribute configured with `ignore_changes`, or be unable to detect a change if the provider does not read that attribute.

You should not assume that every drift must be automatically overwritten. A direct change may be an approved emergency remediation. Before applying, find the source of the change, identify the owner, and decide whether the code needs updating or the infrastructure should converge back.

## State is not an infrastructure backup

State helps the tool manage relationships with resources, but it does not replace data backups or service configuration backups. For example, state may record a database instance ID and configuration attributes, but it does not contain a full copy of the business records inside the database.

Teams need separate protections for each layer:

| Data type | Purpose | How to protect |
|---|---|---|
| IaC code | Describes desired state and change history | Git, branch protection, review, and repository backup |
| State | Maps configuration to managed resources | Secure backend, versioning, locking, backup, and RBAC |
| Application data | Preserves business content | Database backups, snapshots, replication, and restore testing |
| Deployment artifacts | Records plans, images, packages, or binaries | Registry/artifact store, checksums, access control, and retention |

Restoring state does not restore database data. Restoring a database does not automatically restore state either. Recovery plans must handle these layers in the proper order and dependency sequence.

## Why must state be protected?

State can contain resource identifiers, internal addresses, network configurations, connection information, and sensitive values returned by providers. Some values marked `sensitive` can still appear in state or plan files.

Protection principles:

- Use an appropriate remote backend for team environments and restrict access permissions.
- Enable encryption at rest and in transit according to backend capabilities.
- Enable versioning or backup mechanisms so previous state versions can be recovered.
- Use locking if supported by the backend to prevent concurrent writes by multiple processes.
- Separate state by environment, account, or ownership boundary to limit blast radius.
- Do not commit `terraform.tfstate`, state backups, or plan artifacts into regular repositories.
- Do not print state or secrets into CI logs or pull request comments.
- Log backend access and periodically review identities with read/write permissions.

State read permissions must also be controlled because anyone with read access can view sensitive data stored inside. Do not focus solely on protecting write permissions.

## Example: reading a plan to identify which part is out of sync

Suppose code declares a security group allowing SSH only from an administrative IP range. Someone edited it directly in the cloud console to open SSH from all addresses. When running plan, Terraform may display a change reverting the CIDR back to the range declared in code.

Reviewers should ask:

1. Which CIDR does the desired configuration in Git currently specify?
2. Which actual CIDR is the API returning?
3. Which ID does state map the security group to, and when was it last updated?
4. Who expanded the rule and why?
5. Is there a related incident or emergency approval?
6. Does the plan change only that rule, or other rules as well?
7. Should the code be updated to keep the new change, or should apply restore the approved rule?

The plan indicates the proposed action, but the final decision must be based on operational and security context. If the manual action was a valid emergency change, the team should update the code after verification so the source of truth reflects the approved state.

## Operations that can alter state bindings

Certain operations require caution because they affect how the tool identifies resources:

- **Import:** brings an existing resource into state so the tool starts managing it.
- **Move:** changes a resource address or module path while keeping the link to the same resource, typically using a `moved` block or the appropriate state command.
- **Remove from state:** removes the management mapping from state. Depending on the command and version, the real resource may still exist; understand the behavior before operating.
- **Replace:** creates a new resource and destroys the old one according to the plan. This is a real infrastructure change, not merely a state metadata change.
- **Refresh:** re-reads information from the provider to update state data on observed attributes.

Do not use `state rm` to delete a resource from the cloud. This command removes the mapping from state and can leave the tool no longer managing that resource. If the goal is to delete a resource, use configuration and a controlled plan. If the goal is to stop managing a resource while keeping it, follow a clear ownership handoff process and verify afterward.

## Combined example: the three parts across a change

A team manages a web virtual machine with Terraform. Initially, the desired configuration declares `t3.small`, state maps `aws_instance.web` to instance ID `i-0abc123`, and AWS reports the machine is running `t3.small`.

Three scenarios follow:

| Scenario | Desired configuration | Real infrastructure | State and action to consider |
|---|---|---|---|
| Team changes code to `t3.medium` | `t3.medium` | Still `t3.small` before apply | Plan proposes change per provider behavior; review then apply |
| Operator changes directly to `t3.large` | Still `t3.small` | `t3.large` | Refresh/plan may detect drift; investigate reason then decide to converge or update code |
| State is lost | `t3.small` | `t3.large` still exists | Restore state or import the exact object; do not blindly apply to create a new machine |

In all three scenarios, real infrastructure does not change simply because code or state changed. The tool must perform a controlled operation through the provider to change infrastructure. State is updated after the tool manages the change successfully, while code remains the desired definition that the team reviews and maintains.

## Common misconceptions

- **Treating configuration as infrastructure:** committing code does not create resources by itself. Plan, apply, and verify results.
- **Treating state as the single source of truth:** state can be stale, incomplete, or missing attributes. Read data from the API and compare with code.
- **Treating state as an application data backup:** state does not contain a full copy of business data. Maintain separate backups for databases and storage.
- **Deleting state to fix errors:** resources may still exist while losing their management mapping. Restore or import following procedure.
- **Assuming all cloud resources belong to Terraform:** only resources managed in the stack's state fall within that management scope.
- **Not reading the plan after direct cloud edits:** manual changes can be overwritten by the next apply or lead to resource replacement.
- **Renaming resources without handling addresses:** the tool may interpret it as destroying the old resource and creating a new one. Use `moved` blocks where appropriate.
- **Assuming an empty plan means zero system-wide drift:** providers only observe supported attributes that they have permission to read.
- **Allowing multiple stacks to own one resource:** states can conflict and applies can overwrite one another. Define one owner per resource.

## Checklist when reading and handling state

Before modifying or recovering a resource, confirm:

- Which commit and root module contain the desired configuration?
- Which account, project, region, or endpoint does the real resource live in?
- What is the resource address in the configuration?
- Which provider ID does state map that address to?
- Can the provider read the critical attributes?
- Does the plan propose create, update, replace, or destroy?
- Is there drift or an out-of-band change to investigate?
- Is the resource being managed by another stack or tool?
- Are state and plans properly protected, backed up, and locked?
- After the operation, can both the real resource and updated state be verified?

## Conclusion

Desired configuration describes what the team wants; real infrastructure consists of the objects existing on the platform; state is the data the tool uses to link configuration to the objects it manages. The IaC tool reads and compares all three parts to build a plan, then changes infrastructure and updates state on apply.

Understanding this distinction helps teams safely handle unapplied code changes, configuration drift, resources created outside IaC, resource address changes, and state incidents. Code must be reviewed as the source of desired definitions, resources must be verified against the target system, and state must be protected as critical management data throughout the entire IaC lifecycle.
