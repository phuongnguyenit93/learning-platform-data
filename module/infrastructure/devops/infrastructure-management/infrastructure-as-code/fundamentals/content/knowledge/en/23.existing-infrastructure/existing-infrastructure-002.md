# Distinguishing Existing Infrastructure Adoption from Greenfield Provisioning

Infrastructure as Code is commonly applied in two scenarios: building a new environment and adopting an already running system. Both share the same goal of managing infrastructure as code, but their starting points and risks are very different.

When creating from scratch, IaC code describes the required resources and the tool creates them. When adopting existing infrastructure (brownfield adoption), resources already exist, are serving users, and may contain critical data. Teams must discover the actual configuration, establish ownership, bring the exact resources into state, and prove that the next plan does not cause unexpected replacements or deletions.

Successful adoption means IaC recognizes and manages current resources without disrupting services. This requires inventorying, dependency analysis, resource importing, configuration reconciliation, management scoping, and staged handover of write permissions.

## 1. Two Different Starting Points

In greenfield provisioning, the team starts from requirements and creates resources according to the designed configuration. Naming, networking, permissions, tags, and state boundaries can be standardized before resources are created.

In brownfield adoption, the system already has an actual state. Some components may have been created manually, some managed by other tools, and some created by cloud services or other teams. IaC code must accurately reflect existing resources and approved decisions.

| Aspect | Greenfield Provisioning | Brownfield Adoption |
|---|---|---|
| Starting point | Requirements and design | Running resources and actual configuration |
| Resources | Do not yet exist or created in a new scope | Already exist, possibly serving production |
| Primary risk | Incomplete design or misconfiguration at creation | Wrong import, replacement, deletion, or service disruption |
| State | Created on initial apply | Must identify and bind to existing resources |
| Configuration | Can be standardized before deployment | Must discover, reconcile, and handle discrepancies |
| Dependencies | Designed from the start | May not be fully documented |
| Deployment approach | Provisioned layer by layer | Adopted in small scopes, verified before enabling write access |
| Testing | Verify new resources and services | Ensure unchanged behavior during adoption |

Brownfield adoption should not be treated like a routine apply. If state is unaware of a resource, Terraform may propose creating a duplicate. If the declared configuration does not match the existing resource, a plan may propose an update, replace, or destroy.

## 2. Defining Scope and Ownership Before Importing

Before writing resource blocks or running imports, determine precisely which parts of the infrastructure will be managed by IaC.

A system may include:

- Resources owned by the platform team.
- Resources owned by the application team.
- Services provided by a shared services group.
- Resources managed by another tool.
- Resources automatically created or controlled by the cloud provider.
- Ephemeral resources created automatically with short lifecycles.

Not every resource visible in an account needs to be imported. Adoption requires owner agreement and clear boundaries of responsibility.

Create a list for each resource group:

| Information | Questions to Answer |
|---|---|
| Owner | Which team is responsible for changes and operations? |
| Purpose | Which workload or service does the resource serve? |
| Environment | Development, staging, production, or shared? |
| Lifecycle | Who is permitted to create, update, replace, and delete? |
| Dependencies | Which resources depend on it? |
| Existing manager | Is another Terraform root, CloudFormation, Ansible, or another controller managing it? |
| Data impact | Does it store data or hold critical state? |
| Criticality | What is the impact if the resource is modified or goes down? |

If a resource is already managed by another state, do not import it into a new state before resolving ownership. Two states managing the same object can produce conflicting applies and cause loss of control.

## 3. Discovering and Inventorying Existing Infrastructure

Discovery is the step of gathering evidence about actual resources. Do not rely solely on outdated documentation or operator memory.

Usable sources include:

- Cloud inventories or resource graphs.
- Provider APIs and CLIs.
- Resource tags and metadata.
- Cloud audit logs and change history.
- Existing Terraform state, if present.
- Stacks or templates from other management tools.
- Dashboards, monitoring, and dependency maps.
- Architecture documentation and owner runbooks.

Discovery results should produce a traceable inventory, including resource ID, resource type, account/project, region, name, tags, status, owner, and key dependencies.

Example inventory record:

| Resource Type | Identifier | Environment | Owner | Notes |
|---|---|---|---|---|
| VPC | vpc-0abc123 | Production | Platform | Contains private subnets |
| Subnet | subnet-0def456 | Production | Platform | Hosts application workloads |
| Security group | sg-0123abcd | Production | App Platform | Allows HTTPS from load balancer |
| Database | db-orders-prod | Production | Data Platform | Holds critical data |
| Load balancer | alb-orders-prod | Production | App Team | Endpoint actively serving users |

Values in this table are illustrative examples. Actual inventory must come from authoritative sources and distinguish resource IDs from display names, as names can duplicate or change.

### Checking for Missed Resources

Cross-reference multiple sources to find:

- Resources without owner or environment tags.
- Resources absent from documentation.
- Manually added security rules or routes.
- Volumes, snapshots, DNS records, or secrets not attached to any workload.
- Deleted resources still referenced in configurations.
- Resources automatically created by managed services.

The inventory must be confirmed by owners before selecting the import scope.

## 4. Mapping Dependencies and Determining Adoption Order

Existing resources rarely stand alone. An application may depend on a VPC, subnets, security groups, a load balancer, DNS, IAM roles, secrets, and a database.

A dependency diagram helps identify which resources can be adopted independently and which require coordinated changes.

~~~mermaid
flowchart TD
    DNS["DNS record"] --> LB["Load balancer"]
    LB --> SG["Security group"]
    SG --> APP["Application instances"]
    APP --> DB["Database"]
    APP --> SECRET["Secret manager"]
    APP --> LOG["Logging service"]
    NET["VPC / Subnets"] --> LB
    NET --> APP
    NET --> DB
    IAM["IAM role"] --> APP
    IAM --> SECRET
~~~

This diagram only illustrates common relationships. Actual dependencies must be verified via configuration, APIs, and discussions with owners.

Some principles:

- Adopt stable foundational components first, such as networking and DNS zones.
- Identify shared resources before placing them into an application-specific state.
- Treat databases and storage as resources with high data risk.
- Verify IAM and secret access before running application tests.
- Do not modify multiple dependency layers simultaneously without an impact-control plan.

A dependency graph also helps identify resources shared by multiple applications. Those resources may need their own root configuration and separate owner.

## 5. Choosing the Right Management Approach for Each Resource

Not every discovered resource must be imported. There are three common options.

**Import into state:** when IaC needs to own the resource's lifecycle and the owner agrees to transfer management control.

**Reference via data source:** when a resource exists under another team's or system's management. IaC only reads the required information to configure its own resources.

**Keep out of scope:** when a resource is temporary, self-managed by a service, or has no adoption decision yet. The owner and change-control method must be clearly documented.

| Option | Does IaC Manage Lifecycle? | When Appropriate |
|---|---|---|
| Import resource | Yes | The team is responsible for updates and lifecycle |
| Data source/reference | No, read-only lookup | Resource is managed by another owner |
| Keep out of scope | No | Not yet eligible or outside responsibility |

Example Terraform data source:

~~~hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

resource "aws_security_group" "application" {
  name   = "orders-application"
  vpc_id = data.aws_vpc.shared.id
}
~~~

In this example, the root configuration reads the shared VPC and creates the application's security group. The VPC is not brought into the application's state.

Do not use a data source as a way to avoid transferring management when the current team has already assumed operational responsibility for the resource. Ownership must be decided clearly.

## 6. Preparing State Before Adoption

State is where Terraform stores the mapping between resource addresses in code and real-world resource identifiers. When adopting infrastructure, state must be organized prior to importing.

First, determine:

- Which root configuration will own the resources.
- Target backend and workspace.
- Read, write, and locking permissions.
- Key naming conventions by environment and scope.
- List of resources approved by owners.
- Which resources already reside in other states.
- Backup and recovery procedures.

Do not import unrelated resources into a single state just because they are in the same account. State scope should reflect ownership and lifecycle boundaries.

Before modifying state:

~~~bash
terraform workspace show
terraform state list
terraform state pull
~~~

Store backups in a protected location. State can contain sensitive data, so never commit it to Git or paste it into unprotected tickets.

If the target state already contains resources, verify whether duplicate addresses or resource IDs are already managed. Never use import to create an additional binding for a resource already managed by another state.

## 7. Writing Configuration Matching Existing Resources

After discovery, create resource blocks reflecting the confirmed desired state. Do not guess values from resource names or declare only a few attributes and immediately apply.

Example of an existing instance:

~~~hcl
resource "aws_instance" "application" {
  ami                    = var.approved_ami_id
  instance_type          = "t3.large"
  subnet_id              = var.application_subnet_id
  vpc_security_group_ids = var.application_security_group_ids

  tags = {
    Name        = "orders-api"
    Environment = "production"
    ManagedBy   = "Terraform"
  }

  lifecycle {
    prevent_destroy = true
  }
}
~~~

This is an example illustrating structure. When adopting a real instance, read actual attributes such as AMI, instance type, subnet, security group, IAM profile, EBS mappings, metadata options, and tags. Do not apply example configurations directly to production.

### Distinguishing Configurable Attributes from Provider-Computed Attributes

Some attributes are generated by the cloud/provider or only become available after a resource is created—such as IDs, ARNs, auto-assigned IPs, or runtime status.

You do not need to assign every attribute visible from the API into configuration. Identify which attributes are manageable inputs, which are computed, and which may change over time.

### Using `prevent_destroy` Within the Right Scope

For critical resources, `lifecycle.prevent_destroy` can add a layer of protection while the resource block remains in configuration:

~~~hcl
lifecycle {
  prevent_destroy = true
}
~~~

This is not an absolute safeguard. If the resource block is removed from configuration, the lifecycle rule no longer applies as expected. Combine it with plan reviews, apply permissions, policies, and backups.

## 8. Importing Resources into Terraform State

Importing links a resource address in configuration to an existing resource ID. Importing does not recreate the resource and does not automatically ensure the configuration matches completely.

With modern Terraform, an `import` block can be used in configuration:

~~~hcl
import {
  to = aws_instance.application
  id = "i-0123456789abcdef0"
}
~~~

Then run:

~~~bash
terraform plan
~~~

Terraform displays the import plan and differences that need handling. After review, you can apply to write the binding into state.

You can also use the CLI command:

~~~bash
terraform import aws_instance.application i-0123456789abcdef0
~~~

ID syntax depends on the resource and provider. Some resources require composite IDs or specific formats; check the documentation for the resource type in use.

### Importing Does Not Mean Adoption Is Complete

After importing, run `plan` and adjust the configuration to match the desired state. If the plan proposes updates, replacements, or destructions, identify the cause before applying.

A workflow can follow these steps:

1. Create the resource block.
2. Declare an `import` block or run CLI import.
3. Run `plan` to inspect the binding and differences.
4. Add required configuration attributes.
5. Re-run `plan` until no unexpected changes remain.
6. Review and record the import record.
7. Run `plan` again to confirm a stable state.

Do not use imports to mask discrepancies between configuration and reality. The goal is to establish a desired state with clear ownership and repeatability.

## 9. Adopting in Small Batches

Importing an entire account at once increases blast radius and makes investigation difficult. Divide by domain, workload, or dependency boundary.

A reference sequence:

1. Low-churn foundational resources with clear owners.
2. Shared networking and DNS after aligning ownership.
3. IAM roles and policies tied to workloads.
4. Compute and load balancers.
5. Databases, storage, and secrets after verifying data and permissions.
6. Monitoring, backups, and supporting resources.

The exact order depends on the dependency graph. Some components can be imported independently; others require coordination with service owners.

Each batch should have:

- Resource list and IDs.
- Target root configuration and state.
- Owner approval.
- State backup.
- Import plan.
- Post-import plan results.
- Functional testing and evidence.
- Stop or recovery plan.

After each batch, verify that state and plan are stable before proceeding to the next batch.

## 10. Handling Pre-Existing Drift Before Adoption

Existing infrastructure may already have drifted from documentation or policy. Importing without understanding existing drift can introduce unsafe configurations into code or unintentionally propose modifying many attributes.

Classify each difference:

| Difference Type | Handling Approach |
|---|---|
| Approved change that should be retained | Update code to reflect the new desired state |
| Unintended change | Plan remediation based on policy and risk level |
| Attribute controlled by another service | Identify owner; use management boundaries or scoped ignores where appropriate |
| Dynamic or computed attribute | Verify provider behavior before adding to configuration |
| Unknown origin | Leave unchanged, gather evidence, and ask the owner to confirm |

Do not fix all drift in the first import batch. If impactful changes are needed, split them into separate pull requests or changes to review impact.

## 11. Preventing Two Systems from Managing the Same Resource

A critical mistake in brownfield adoption is allowing new Terraform and a legacy tool to both write to the same resource.

For example, CloudFormation manages a security group, yet a team imports that same security group into Terraform. Both tools may produce conflicting plans and overwrite each other's changes.

Before transferring control:

1. Identify which tool or state currently owns the resource.
2. Understand how the legacy tool stores and updates state.
3. Choose a handover point.
4. Block legacy pipelines from writing during the transition.
5. Perform the handover steps documented for the source tool.
6. Import into the new state.
7. Run `plan` and tests.
8. Enable write access for the new tool only after verification.

Never simply delete a resource from a legacy template if that action could delete the real resource. Use retain, detach, or ownership-transfer mechanisms appropriate to the source tool.

## 12. Refactoring Addresses and Module Structure After Importing

After resources are imported, they may need to be moved into modules or reorganized in the root configuration. This is a state address change and should be performed separately and checked carefully.

Example `moved` block:

~~~hcl
moved {
  from = aws_instance.application
  to   = module.application.aws_instance.main
}
~~~

This block informs Terraform that the resource has moved to a new address in the configuration. It preserves the state binding when refactored properly.

Avoid bulk importing, moving modules, changing provider aliases, and switching backends in a single change. Separating steps makes it easier to distinguish import errors from refactoring or migration errors.

When resources are split across multiple states, establish a clear binding-transfer plan and verify both sides. Never leave the same resource in multiple states.

## 13. Protecting Data and Lifecycle-Sensitive Resources

Databases, object storage, volumes, encryption keys, backup vaults, and secrets require a stricter adoption workflow.

Before importing:

- Identify data and owners.
- Check backups and restore capability.
- Verify retention and deletion protection.
- Review encryption keys and usage permissions.
- Check replication, failover, and maintenance windows.
- Identify which attributes can trigger replacement.
- Determine which actions are disallowed on the first apply.

Policies can be added to block `destroy` on critical resource types. However, policies must be tested and require approved exceptions for planned replacements.

Never attempt imports or applies on production resources holding data without appropriate backups and a recovery plan.

## 14. Testing After Adoption

After importing, prove that Terraform accurately recognizes the resources and proposes no unintended changes.

Checks include:

- Resource address exists in state.
- Resource ID matches the platform API.
- Account, region, and provider alias are correct.
- Plan proposes no unexpected creates or destroys.
- Key attributes match the approved configuration.
- Network, IAM, and readiness tests still pass.
- Monitoring and backups continue operating.
- Legacy management systems no longer write to the same resources.

Basic commands:

~~~bash
terraform state list
terraform state show aws_instance.application
terraform plan
~~~

If the goal is to adopt without changing infrastructure, a stable plan with no unexpected changes is an important criterion. However, still verify actual behavior that the provider cannot fully observe.

### Do Not Use Apply to "See If It Works"

Plans must be read and reviewed. If there is a replace or destroy, stop and investigate. Never apply merely to complete an import.

## 15. Organizing CI/CD When Transitioning to IaC Management

During the adoption phase, pipelines need specific guardrails because resources already exist and may be sensitive.

A reference pipeline:

~~~mermaid
flowchart TD
    DISCOVERY["Inventory and owner approval"] --> CONFIG["Write config and import mapping"]
    CONFIG --> STATIC["Format, validate, lint, policy"]
    STATIC --> BACKUP["Backup state and verify backend"]
    BACKUP --> IMPORTPLAN["Import plan"]
    IMPORTPLAN --> REVIEW["Review resource ID and diff"]
    REVIEW --> IMPORT["Import into state"]
    IMPORT --> VERIFY["State list, state show, and normal plan"]
    VERIFY --> TEST["Network, IAM, readiness, and backup tests"]
    TEST --> GATE{"No unexpected changes?"}
    GATE -- "No" --> HOLD["Stop and investigate"]
    GATE -- "Yes" --> HANDOVER["Transfer write control and enable pipeline"]
~~~

Required controls:

- Verify account, region, backend, and workspace before importing.
- Least-privilege import role.
- Resource owner approval.
- State backup before state-modifying operations.
- Review import ID and target address.
- Block plans with unapproved destroy/replace actions.
- Enforce per-state concurrency limits.
- Store logs and evidence tied to commits and pipeline runs.
- Do not enable automated apply pipelines before adoption is complete.

In the early stages, only allow plans and imports with manual approval. Once ownership and tests stabilize, teams can expand automated apply workflows appropriately.

## 16. Special Situations During Adoption

### Resources with Changing Names or IDs

Display names may not be unique. Use official provider resource IDs and verify account/region. Never import based on similar names.

### Resources Automatically Created by Services

Some services create auxiliary resources such as network interfaces, attachments, or managed nodes. Not all of them should be imported. Check provider documentation to see which resources are managed directly and which belong to a parent resource's lifecycle.

### Resources That Do Not Support Import

Some resource types or scenarios do not support import. In those cases, consider data sources, keeping them out of scope, or planning a controlled replacement. Do not delete a resource just to recreate it with IaC if it can be preserved.

### Resources Already Imported in Another State

Do not re-import. Identify the current state owner and agree on a handover or reference. If moving a resource between states is needed, use a supported state migration workflow and verify both sides.

### Resources with Partially Unreadable Attributes

A provider may not expose the entire actual configuration. Use platform APIs or inventories to supplement evidence and document limitations. Do not infer that a clean plan means every attribute is managed.

## 17. Common Mistakes When Adopting Existing Infrastructure

| Mistake | Consequence | Prevention |
|---|---|---|
| Importing before inventorying | Missing dependencies or owners | Complete inventory and dependency map |
| Importing resources in another state | Two states managing one resource | Verify state owner first |
| Omitting important attributes | Plan proposes update or replace | Reconcile actual config and provider schema |
| Applying immediately after import | May unintentionally modify production | Review plan and test before applying |
| Importing an entire account at once | Large blast radius and difficult rollback | Split by domain and small batches |
| Using data source for resources needing handover | Lack of required lifecycle control | Establish ownership and import when appropriate |
| Deleting legacy templates to transfer control | May delete real resources | Use source tool's retain/detach workflow |
| Ignoring pre-existing drift | Brings unsafe state into code | Classify and handle each difference |
| Moving modules and importing simultaneously | Hard to diagnose state address mismatches | Separate importing from refactoring |
| Skipping state backups | Hard to recover from bad imports | Back up and verify readability first |
| Skipping post-adoption testing | Resource may be managed while service breaks | Run network, permission, and readiness tests |
| Enabling auto-apply too early | Unexpected changes deployed automatically | Enable write access after adoption sign-off |

## Checklist Before Moving Existing Infrastructure to IaC

- [ ] Resource scope and owners are confirmed.
- [ ] Inventory contains resource ID, account/project, region, and status.
- [ ] Dependency map and shared resources are reviewed.
- [ ] Tool or state currently managing each resource is identified.
- [ ] Decisions are made on which resources to import, reference, or keep out of scope.
- [ ] Backend, workspace, and state boundaries are designed.
- [ ] State backup is created and protected.
- [ ] IaC configuration reflects actual state and approved desired state.
- [ ] Import IDs and resource addresses are verified.
- [ ] Import plan has no unexpected operations.
- [ ] Post-import `state list` and `state show` match real resources.
- [ ] Normal plan proposes no unintended create, replace, or destroy.
- [ ] Network, IAM, readiness, backup, and monitoring tests pass.
- [ ] Legacy management tools have handed over write permissions safely.
- [ ] CI/CD has approvals, concurrency control, and evidence logging.
- [ ] Auto-apply is enabled only after owners accept adoption results.

Adopting existing infrastructure is a controlled handover of management authority. Discovery clarifies resources and dependencies; inventory and owner approval define scope; importing binds resources to state; and plans and tests prove the new configuration does not alter behavior unexpectedly. By completing small batches and transferring write access cleanly, IaC becomes a reliable source of management for running systems while preserving service continuity.
