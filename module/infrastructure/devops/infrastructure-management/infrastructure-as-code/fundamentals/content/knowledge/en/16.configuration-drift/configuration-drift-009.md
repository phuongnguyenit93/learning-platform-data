# Keeping One Authoritative Source of Management per Resource or Attribute

An infrastructure environment can be managed by multiple tools: Terraform or OpenTofu creates cloud resources, Ansible configures the operating system, CloudFormation manages certain AWS stacks, Kubernetes controllers maintain workloads, and GitOps synchronizes manifests from Git. Each tool can suit a different layer of work. Problems arise when two tools both claim authority over the state of the same resource or the same attribute.

For example, Terraform sets a Deployment's replica count to 3 while a Horizontal Pod Autoscaler (HPA) adjusts replicas based on load. One apply may reset replicas to 3; HPA scales back up to 6; the next apply may overwrite the autoscaling result. Similarly, Ansible might edit a configuration file on a server while an image or cloud-init writes different content to the same file.

To prevent conflicts, define **one authoritative source of management for each resource or attribute scope**. This does not mean the entire system can only use a single tool. Multiple tools can collaborate if ownership boundaries are clear, handoff interfaces are controlled, and every change has a defined path.

## 1. What Is an Authoritative Source of Management?

An authoritative source is the place that defines the desired state and holds authority to apply changes to a specific resource or attribute.

That source can be:

- A Terraform/OpenTofu root configuration along with its corresponding state.
- A CloudFormation stack and its stack template.
- A Pulumi project and stack.
- An Ansible playbook or role responsible for server configuration.
- A Git repository synced by a GitOps controller.
- A Kubernetes controller such as a Deployment controller, HPA, or operator.
- A configuration management system or cloud platform with its own control mechanism.

Distinguish the source describing desired state from the execution tool. Git can hold reviewed manifests; Argo CD or Flux is the controller reading Git and applying manifests into the cluster. In that case, Git is the desired source, while the GitOps controller is the reconciling agent.

Similarly, Terraform code in a repository describes resources, backend state tracks the objects Terraform manages, and the pipeline runs plan/apply. These three parts have distinct roles yet belong to one management chain.

## 2. Why Should One Resource Not Have Multiple Uncoordinated Writers?

When multiple tools manage the same object, each tool may maintain its own description or state record. If they do not share changes, reconciliations can overwrite each other.

Common issues include:

- **Ping-pong overwrites:** tool A sets value X, tool B sets value Y; every run flips the state back and forth.
- **Continuous drift:** tools detect differences and repeatedly try to force the resource back to their own state.
- **Loss of valid changes:** an autoscaler, operator, or operator user adjusts an attribute, only for another tool to revert it.
- **Hard to trace:** audit logs show multiple identities altering the same resource; it is unclear which change was intentional.
- **Unpredictable plans:** a tool reads stale state or does not know another tool modified an attribute.
- **Inconsistent recovery:** rolling back one tool can break state managed by the other tool.

For example, Terraform manages an EC2 instance and Ansible installs packages on that machine. This is sound coordination if boundaries are defined: Terraform owns the instance lifecycle, network interfaces, and security groups; Ansible owns packages, services, and configuration files inside the OS. Conflicts occur if both manage user data, configuration files, or an attribute both frequently write.

## 3. Distinguishing Resource Ownership and Attribute Ownership

There are two boundary levels to define.

**Resource ownership** defines which tool creates, updates, and deletes the object. For example, one Terraform state owns a VPC and its subnets.

**Attribute ownership (field/attribute ownership)** defines which tool is permitted to adjust a subset of an object's configuration. This level is useful when multiple controllers need to interact with the same object, each responsible for a distinct set of fields.

For example, a Kubernetes Deployment may be managed by a GitOps controller while HPA adjusts replica counts based on metrics. One design lets Git manage templates, images, labels, resource requests, and application configuration fields, while HPA manages runtime replica counts through autoscaling. Git manifests should not continually force replicas to a static value if HPA is authoritative for that attribute.

However, not all tools support fine-grained field ownership. Terraform typically manages a resource according to the provider's schema and can send updates for many attributes together. If multiple writers must touch the same resource, verify that the provider, API, and tools support that split. When no reliable field ownership mechanism exists, split the resources or pick a single owner.

## 4. Mapping Ownership Before Deployment

An ownership map clearly records the resource, desired source, execution tool, state or scope, owning team, and parties permitted only to read or request changes.

Example:

| Resource / Scope | Authoritative Source | Execution Tool | Consumers |
|---|---|---|---|
| VPC, subnet, route table | Terraform platform state | Terraform | Workload modules |
| IAM role for workload | Terraform identity state | Terraform | Kubernetes service account / applications |
| Packages and services on VM | Ansible role | Ansible | Applications running on VM |
| Nginx configuration file | Ansible role or image build (pick one) | Ansible or image pipeline | Nginx |
| Kubernetes Deployment spec | Git repository | Argo CD / Flux | Kubernetes controllers |
| Dynamic replica count | HPA policy and metrics | HPA controller | Deployment controller |
| Database schema | Migration repository | Migration job | Applications |
| Database instance and backup policy | Data foundation state | Terraform or CloudFormation | Workload applications |

This table is only an example. An organization may choose different tools, but it must document actual decisions and avoid leaving any row with multiple uncoordinated authoritative sources.

An ownership map should answer:

1. Who creates the resource initially?
2. Where is the desired state stored?
3. Which tool has permission to update or delete?
4. Which teams only read or consume outputs?
5. Which attributes are automatically adjusted by controllers/runtime?
6. Where are emergency changes made and how are they brought back to the management source?
7. Who approves transfers of ownership?

## 5. Separating Boundaries Between Terraform and Ansible

Terraform/OpenTofu typically manages infrastructure lifecycle: instances, networks, databases, load balancers, IAM, and cloud services. Ansible typically manages inside-the-machine state: packages, users, services, config files, and operational tasks.

A common coordination workflow:

1. Terraform creates VMs, network interfaces, security groups, and connection details.
2. The pipeline extracts addresses or inventory data from Terraform outputs.
3. Ansible connects to the VMs and installs packages and configures services.
4. Applications are deployed via a separate release pipeline.
5. If a VM is replaced, Terraform creates a new machine and the pipeline re-runs Ansible on the new machine.

Example of Terraform publishing a machine address:

~~~hcl
output "web_private_ip" {
  description = "Private address of the web server"
  value       = aws_instance.web.private_ip
}
~~~

Ansible inventory can be generated from this output or pulled from a centralized inventory source. Ansible should not create a separate VM to replace an object managed by Terraform.

### Avoiding Two Tools Managing One File

If cloud-init writes an Nginx file at boot and Ansible also manages that file, an Ansible run can modify the file; the next instance replacement lets cloud-init write different content. Pick one mechanism as the primary source for the file:

- If the file is part of an immutable image, manage it in the image build.
- If the file varies by host or environment, manage it with Ansible.
- If cloud-init only bootstraps an agent for Ansible to take over, limit cloud-init to bootstrapping and stop it from rewriting files owned by Ansible.

Document the boundary clearly in roles, templates, and operational runbooks.

## 6. Separating Boundaries Between Terraform and CloudFormation

Both Terraform and CloudFormation can manage AWS resources. Do not let both create and update the same VPC, bucket, or database without a clear handoff mechanism.

Coordination can follow two patterns:

- Split by resource: CloudFormation owns one stack, Terraform owns other resources and only references the stack's outputs.
- Split by system domain: one team manages foundation stacks with CloudFormation, while another uses Terraform to manage workloads in its own scope.

If Terraform needs information from CloudFormation, consume outputs through a controlled interface. Avoid re-declaring the same resource in Terraform simply to reference it.

When migrating resources from CloudFormation to Terraform or vice versa, follow an import/adoption and ownership-handoff workflow. Never run two tools concurrently on the same resource during transition without a concrete plan to prevent overwrites.

## 7. Separating Boundaries Between Terraform and Kubernetes/GitOps

Terraform can create clusters, node groups, networks, IAM roles, and certain Kubernetes resources. GitOps controllers usually manage application manifests inside the cluster.

A common split:

- Terraform owns clusters, node pools, networks, IAM, and foundational components.
- The GitOps repository owns Deployments, Services, ConfigMaps, and application manifests.
- Kubernetes controllers own controller-driven runtime state, such as actual Pod counts for a Deployment.
- HPA owns dynamic replica targets based on metrics.
- Operators own child resources generated from custom resources per operator logic.

Avoid having both Terraform and GitOps apply the same Deployment. If Terraform creates that object while Argo CD/Flux also reconciles the manifest, each run can overwrite the other's fields or create continuous drift.

Terraform can install Argo CD or Flux, but once the controller takes over applications, Terraform should not continue managing those same application manifests unless using a supported and verified handoff mechanism.

## 8. Kubernetes Field Ownership and Server-Side Apply

Kubernetes Server-Side Apply (SSA) lets the API server track which field manager manages which fields in an object via `managedFields` metadata. This supports multiple actors updating an object when field scopes are cleanly partitioned.

For example, a GitOps manager can manage image, labels, and pod templates; the HPA controller updates the `replicas` field. The API server can detect conflicts when a manager attempts to claim ownership of a field currently managed by another manager.

Notes to keep in mind:

- Field managers need stable names for auditing and identification.
- Avoid using `force conflicts` by default; that action can seize field ownership from another manager.
- Inspect `managedFields` when investigating conflicts.
- Do not assume every client or controller uses SSA; some use update/patch through other mechanisms.
- GitOps configuration must exclude or ignore fields owned by other controllers when the integration pattern requires it.
- Check specific behavior for your Kubernetes version and GitOps tool.

SSA helps share field ownership at the API object level; it does not automatically resolve all conflicts among Terraform, Helm, kubectl, operators, and GitOps. You must still define who manages each field and how each tool submits updates.

## 9. Runtime Controllers and Self-Adjusting System Data

Not every change on a resource is drift needing rollback. Some attributes are designed to change at runtime:

- HPA modifying replica counts.
- Cluster autoscaler scaling nodes up or down.
- Kubernetes controllers updating status and endpoints.
- Cloud providers assigning IP addresses, ARNs, endpoints, or metadata.
- Load balancers updating backend health status.
- Managed services self-adjusting operational attributes.

Distinguish **spec/configuration** (desired configuration set by maintainers), **status/runtime** (state reported by controllers and platforms), and **computed attributes** (attributes allocated by the platform).

The authoritative source should own intentional configuration fields. Do not try to overwrite status or runtime values managed by controllers. When a provider's schema surfaces such fields, consult documentation and use appropriate ignore or field-ownership mechanisms rather than ignoring all drift.

## 10. Using `ignore_changes` Selectively

Terraform provides the lifecycle meta-argument **ignore_changes** to ignore changes to certain attributes during update planning. This mechanism is useful when another system is designated to manage a specific attribute.

Illustrative example:

~~~hcl
resource "aws_autoscaling_group" "app" {
  name             = "payments-app"
  min_size         = 2
  max_size         = 10
  desired_capacity = 3

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
~~~

In this case, Terraform continues managing the Auto Scaling Group and its other attributes, while changes to `desired_capacity` are ignored so another autoscaling mechanism can adjust it.

Verify interactions with the specific provider and autoscaling policies. **`ignore_changes` does not automatically transfer ownership** to another tool; it only alters how Terraform plans changes for that attribute. The organization must still document who is authoritative, who is permitted to make changes, and how to handle situations where the other system stops operating.

Do not apply `ignore_changes` broadly across many attributes just to make plans clean. Doing so can mask critical drift and cause configuration to stop reflecting desired state. Every ignored attribute needs its own justification, owner, and verification method.

## 11. Sharing Resources by Reference, Not Duplication

A shared resource should have one owning location. Other components consume needed information through outputs, data sources, APIs, or configuration stores.

For example, a network state creates the VPC and subnets; a workload state only receives subnet IDs:

~~~hcl
variable "private_subnet_ids" {
  type        = list(string)
  description = "Private subnets provided by network foundation"
}

resource "aws_instance" "app" {
  count         = 2
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.private_subnet_ids[count.index]
}
~~~

The workload uses the provided IDs. It does not re-declare the VPC or subnets. This keeps ownership in the network foundation and reduces the risk of two states managing the same resource.

When sharing data between states, publish only required outputs. Remote state may contain far more sensitive data than consumers need. For high security requirements, use a parameter store or narrow interface rather than granting read access to an entire state.

## 12. Importing and Transferring Ownership

In practice, resources may be created manually or managed by another tool. To transition to a new authoritative source, follow an adoption workflow instead of simply adding a resource block and applying.

A typical handoff workflow:

1. Identify the resource, real ID, current owner, and all tools touching it.
2. Choose the new management source and define the scope of attributes to take over.
3. Pause or lock old pipelines that could write to the resource during handoff.
4. Back up state and configuration of the current tool; save critical attributes.
5. Import/adopt the resource into the new tool using a supported mechanism.
6. Complete configuration to reflect actual state and desired policies.
7. Run plan/preview and confirm there is no unintended destroy/create.
8. Only after verification, detach the old management link using the old tool's workflow.
9. Update the ownership map, IAM permissions, pipelines, and documentation.
10. Monitor subsequent reconciliations to confirm no further overwrites occur.

Terraform `import` or `import` blocks link an existing resource to a resource address in state. They do not automatically generate complete configuration and do not guarantee a post-import plan will make zero resource changes. Check schemas, defaults, computed attributes, and provider replacement behavior.

Do not delete the old state before handoff is complete. Losing state can make the old tool forget the resource still exists, while old pipelines may still run and cause conflicts.

## 13. Handling Emergency Changes and Drift

Direct edits in the console or cluster may be needed during an incident. That is not necessarily wrong, but there must be a process to bring changes back to the authoritative management source.

Recommended workflow:

1. Record the emergency reason, implementer, timestamp, and scope of changes.
2. Identify which resource/attribute was edited and which tool owns it.
3. If the change should persist, update the source of truth and review via pull request or equivalent workflow.
4. If the change is temporary, record its expiration and rollback procedure.
5. Run appropriate plan/refresh/diff checks to understand the drift.
6. Verify whether other tools might overwrite the change.
7. Sync state and verify the next reconciliation.
8. Close the incident with evidence and update the ownership map if old boundaries were unclear.

Do not edit directly on the platform and leave old code intact. Subsequent applies or reconciliations may revert the change, cause outages, or leave the team unable to reproduce the environment.

## 14. Controlling Write Permissions in Pipelines and Platforms

Clear ownership must be enforced through access controls and pipeline design.

Measures:

- Use separate IAM roles or service identities per pipeline/state.
- Restrict update/delete permissions by resource scope.
- Consumer pipelines only read needed outputs or configuration.
- Separate compute deployment permissions from database and backup modification permissions.
- Use concurrency controls to prevent multiple jobs from writing to the same state or stack.
- Require review/approval for high-impact changes.
- Record audit logs and retain request IDs for traceability.
- Avoid using full-admin credentials across all tools.
- Enforce policy checks on ownership metadata or tags if the platform supports it.

Tags like **ManagedBy**, **Owner**, **Environment**, and **Service** help querying and auditing. However, tags are just metadata; they do not replace state, IAM permissions, or mechanisms preventing another tool from modifying a resource.

## 15. Checking Ownership Conflicts in Reviews

Before merging or applying, reviewers can check:

- Does the new resource already have an owner in the ownership map?
- Does the resource already exist in another state or stack?
- Does another pipeline have permission to write to the same resource?
- Does any controller/autoscaler manage an attribute in the manifest?
- Are any attributes under `ignore_changes` or ignored in GitOps? Who owns them?
- Are outputs/data sources used to reference shared resources?
- Does the change transfer a resource from one tool to another?
- Is there an appropriate import/adoption and rollback plan?
- Do pipeline permissions match ownership scope?
- Can audit logs and drift alerts identify the write source?

Automated checks can be added via policy as code, static analysis, or scripts comparing an ownership registry against resource addresses, tags, and stack inventory. Automated checks help spot overlaps, though they do not replace defining business accountability.

## 16. Comprehensive Example: Terraform, Ansible, and Kubernetes Working Together

A web application can be managed as follows:

~~~mermaid
flowchart TD
    A["Terraform platform state"] --> B["VPC, subnet, security group, VM/cluster"]
    B --> C["Outputs / inventory"]
    C --> D["Ansible"]
    D --> E["OS packages and host services"]
    F["Git repository"] --> G["GitOps controller"]
    G --> H["Kubernetes Deployment and Service"]
    H --> I["Deployment controller"]
    J["HPA metrics policy"] --> K["HPA controller"]
    K --> I
~~~

Ownership is divided as follows:

| Scope | Owner | What Other Tools Are Permitted to Do |
|---|---|---|
| VPC, subnet, security group | Terraform platform state | Read IDs and reference |
| VM and cluster infrastructure | Terraform | Ansible configures inside the VM |
| OS packages, services, and files | Ansible | Applications use the service |
| Deployment manifest | Git repository | GitOps controller applies |
| Runtime replica count | HPA | GitOps does not force conflicting static values |
| Pod status and ReplicaSet | Kubernetes controllers | Operators observe and investigate |
| Database schema | Migration repository/job | Applications use the released schema |

If Terraform and Ansible both edit the Nginx file, or Terraform and GitOps both apply the Deployment, this boundary is broken. Adjust the ownership map and pipelines so each scope has one decision source.

## 17. Common Mistakes

**Assuming only one tool is needed for all infrastructure.** Multiple tools can coexist if each manages a clear scope. The problem is uncontrolled overlapping write permissions.

**Letting two states manage the same resource.** Each state may think it owns the object and generate conflicting actions. Define one authoritative state and hand over under control.

**Letting Terraform and Ansible edit the same on-host configuration.** One run can revert the other's changes. Pick one owner per file or clearly split bootstrap from runtime configuration.

**Letting Terraform and GitOps manage the same Deployment.** Two controllers may continuously overwrite the spec. Choose one side to manage the manifest and define runtime fields owned by other controllers.

**Using `ignore_changes` to hide all drift.** Ignored attributes are no longer checked by Terraform's normal workflow. Only ignore fields with another owner and separate monitoring.

**Assuming a `ManagedBy` tag prevents conflicts.** Tags aid identification but do not lock write permissions. You need state ownership, IAM, and pipeline controls.

**Importing a resource without stopping the old tool.** The old tool may keep reconciling and overwriting the resource after the new tool takes over. Include freeze and handoff-verification steps.

**Deleting old state too early.** Doing so can sever management links and complicate rollbacks. Keep backups and finish the transfer before cleaning up state.

**Habitually using force apply or force conflict.** Forced writes can seize field ownership or overwrite valid changes. Use only when the current owner is understood and approval is granted.

**Failing to bring emergency changes back to the source of truth.** Subsequent reconciliations may revert fixes. Update code or record a time-bound exception.

## 18. Takeaways

Multiple IaC and automation tools can collaborate within one system, but each resource or attribute scope needs a single authoritative source of management. Terraform can own cloud infrastructure, Ansible owns OS configuration, GitOps owns application manifests, while Kubernetes controllers and HPA maintain runtime state assigned to them.

Build an ownership map, separate resource and field boundaries, use outputs or APIs to consume shared resources, restrict pipeline write permissions, and follow an import/adoption workflow for handoffs. For emergency changes, record the cause and return desired state to the authoritative source. These practices reduce ping-pong overwrites, keep drift traceable, and make every deployment outcome more predictable.