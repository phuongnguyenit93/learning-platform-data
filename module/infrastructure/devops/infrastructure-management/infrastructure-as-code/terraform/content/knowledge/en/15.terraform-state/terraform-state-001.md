# Understanding state as a mapping from configuration to real resources

**Chapter: Terraform State**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to the plan/apply workflow and the dependency graph. To manage infrastructure safely, Terraform needs to know which existing object on the cloud platform or external system corresponds to each resource instance in the configuration. Terraform State stores that relationship, along with the attributes Terraform needs to plan subsequent changes.

State is a central part of the Terraform lifecycle. By understanding state as a mapping between a resource address in the configuration and a real-world object identifier, operators will understand why state must be protected, why multiple applies require state locking, why changes made outside Terraform create drift, and why state operations must be performed carefully.

## 1. What is Terraform State?

Terraform State is the data Terraform maintains to keep track of the resources a configuration is managing. State links the address of each resource instance in the configuration to the identifier of the corresponding object in the target system, while also storing the attributes and metadata required for the planning process.

For example, the configuration has a resource:

~~~hcl
resource "aws_vpc" "application" {
  cidr_block = "10.100.0.0/16"
}
~~~

The logical address of the resource in the root module is **aws_vpc.application**. After Terraform creates the VPC, the provider returns a real-world identifier, such as a VPC ID. State stores the binding between the address **aws_vpc.application** and that ID. During the next plan, Terraform uses the binding to know which VPC to read or update instead of creating an unrelated new VPC.

State is neither a complete copy of the HCL configuration nor a live database of the cloud. It is management data that Terraform uses to track the objects attached to resource instances and their related values.

## 2. State maps configuration addresses to real-world objects

The basic relationship can be visualized as follows:

~~~text
HCL Configuration
resource "aws_vpc" "application"
          |
          v
Resource Address
aws_vpc.application
          |
          v
Terraform State
binding + attributes + metadata
          |
          v
Real-world Object
VPC ID: vpc-...
~~~

Where:

- **Resource address** identifies the location of a resource or instance in the Terraform configuration.
- **Binding** links that address to a specific object managed by the provider.
- **Real-world identifier** is usually an ID issued by the target API or service.
- **Attributes and metadata** help Terraform compare the known state against the configuration and the data read from the provider.

A single resource block can create multiple instances via **count** or **for_each**. In that case, state needs to record a separate binding for each instance.

For example:

~~~hcl
resource "aws_subnet" "application" {
  for_each = {
    app_a = "10.100.1.0/24"
    app_b = "10.100.2.0/24"
  }

  vpc_id     = var.vpc_id
  cidr_block = each.value
}
~~~

The corresponding instance addresses are:

~~~text
aws_subnet.application["app_a"]
aws_subnet.application["app_b"]
~~~

Each address has its own binding to a subnet ID. Thanks to that, Terraform knows which subnet belongs to the key `app_a` and which subnet belongs to the key `app_b`. If a key is removed from the configuration, Terraform can determine exactly which instance is no longer desired.

## 3. What information does state store?

Depending on the Terraform and provider version, state may contain:

- Resource and module instance addresses.
- Object identifiers from the provider, such as VPC ID, instance ID, or database identifier.
- Read or recorded attributes of the resource.
- Metadata used for managing instances and providers.
- Information related to dependencies and how Terraform tracks resources.
- Root module outputs.
- Identification and version information of the state snapshot.

State typically has metadata such as **lineage** and **serial**. Lineage helps identify the history of a state; serial increments with updates to the state. These values help Terraform and the backend distinguish different snapshots, while helping detect certain overwrite situations or the use of an incorrect state version.

State can contain more information than what a user sees in a plan command. An attribute marked sensitive and masked in the CLI may still be stored in state. Therefore, state should be treated as sensitive data if the configuration or provider handles credentials, tokens, passwords, or internal data.

## 4. How does state participate in the plan and apply workflow?

When running Terraform, state helps Terraform answer three questions:

1. What resources does the current configuration desire?
2. What objects is Terraform tracking in state?
3. What real-world state does the provider read from the target system?

A high-level workflow:

~~~mermaid
flowchart TD
    A[HCL configuration] --> D[Terraform plan]
    B[Terraform state] --> D
    C[Remote infrastructure via provider] --> D
    D --> E[Execution plan]
    E --> F[Review]
    F --> G[Terraform apply]
    G --> H[Provider calls API]
    H --> I[Updated state]
~~~

During the plan phase, Terraform typically refreshes managed resources by asking the provider to read their real-world state. Terraform compares the read data with the configuration and state to compute the required changes.

During apply, the provider performs create, update, replace, or delete operations according to the execution plan. After the operations complete, Terraform updates the state to reflect the new bindings and attributes.

State is therefore part of the management loop: the configuration describes the desired state, the provider reads and modifies the target system, and state stores the relationships and data Terraform needs for the next run.

## 5. State is not an instantaneous live status

State stores a snapshot of the information Terraform recorded during the previous operation. Another person or system may modify resources directly through the console, API, or another tool without updating Terraform's state.

For example:

- Terraform records a VPC with CIDR **10.100.0.0/16**.
- An administrator changes a tag on the VPC outside Terraform.
- State does not reflect the new tag until Terraform re-reads the resource and updates the snapshot.

Therefore, state may not fully reflect the current status of the target system. The default plan command typically refreshes before calculating changes, but if **-refresh=false** is used or data cannot be read due to a provider/API error, Terraform may plan based on outdated information.

State should not be treated as absolute proof that the real infrastructure is identical to the snapshot. State should be examined together with refresh results, plans, and external observability systems.

## 6. Refresh and drift detection

**Refresh** is the process where Terraform asks the provider to re-read managed objects and update state information based on the retrieved results.

**Drift** occurs when the actual state of a resource differs from the state desired by the Terraform configuration. Drift can arise due to:

- Direct changes through the cloud console or API.
- Another pipeline modifying the resource.
- An external service automatically adjusting attributes.
- A manual change during incident response.
- A resource being deleted or modified outside Terraform.

For example, the configuration desires the tag **Environment=production**, but someone changes the tag to **staging** in the console. During the next plan, Terraform refresh can detect the difference and propose updating the tag back to match the configuration.

Related plan modes:

~~~bash
terraform plan
terraform plan -refresh-only
~~~

The regular **terraform plan** command refreshes resources and then computes changes to bring the system closer to the desired configuration. **terraform plan -refresh-only** creates a plan that only updates state to match the observed real-world state, without proposing infrastructure changes to match the configuration.

If you want to record the actual state into state, you can review and then run:

~~~bash
terraform apply -refresh-only
~~~

Refresh-only is useful when the organization decides to accept an out-of-band change and wants to update state to reflect reality. However, the HCL should be reviewed afterward: if the configuration still describes the old value, the next regular plan may propose reverting the resource back to the old value.

Do not use refresh-only as a way to automatically accept every out-of-band change. Before writing to state, determine whether the change is valid, approved, and whether the configuration needs to be updated.

## 7. Relationship between resource address and state

A resource address is the identifier Terraform uses to reference a resource instance. Some common address forms:

| Type | Example |
|---|---|
| Resource in root module | **aws_vpc.main** |
| Resource with count | **aws_instance.worker[0]** |
| Resource with for_each | **aws_subnet.private["app_a"]** |
| Resource in a module | **module.network.aws_vpc.main** |
| Module with for_each | **module.region["ap-southeast-1"]** |
| Resource in a module instance | **module.region["ap-southeast-1"].aws_vpc.main** |

The address is the identity on Terraform's side; the ID is the identity issued by the target system. The two values serve different purposes.

For example:

~~~text
Terraform address:
module.network.aws_vpc.main

AWS ID:
vpc-0123456789abcdef0
~~~

If a resource is renamed from **aws_vpc.main** to **aws_vpc.application** without informing Terraform, the new address may be treated as a new resource, while the old address may be deleted. When only changing the address while wanting to continue managing the same object, a **moved block** can be declared:

~~~hcl
moved {
  from = aws_vpc.main
  to   = aws_vpc.application
}
~~~

A moved block tells Terraform that the binding should be moved from the old address to the new address. Check the plan to confirm the operation is a state address move rather than an unintended destroy/create.

## 8. State file and state snapshot

With the local backend, Terraform typically stores state in the **terraform.tfstate** file in the working directory. Depending on the operation, Terraform may also create a backup file such as **terraform.tfstate.backup**.

The state file is in JSON format, but it should not be edited directly with a text editor. State structure is internal data that Terraform and providers need to parse accurately; an incorrect manual change can break bindings, corrupt attributes, or cause Terraform to produce unsafe plans.

With a remote backend, state is stored in a remote storage system rather than only on the machine running the command. A backend can provide versioning, encryption, access control, and state locking depending on the service and configuration.

Whether using a local or remote backend, state must be treated as an important asset. Losing state does not necessarily destroy cloud resources immediately, but Terraform can lose the ability to know which objects are under the configuration's management.

## 9. One state corresponds to one management scope

State represents the set of resources managed by a root module and backend/workspace. An overly large state can make plan/apply complex and increase the blast radius of errors. Splitting state into multiple stacks can help separate ownership and deployment permissions.

For example:

~~~text
network stack
  └── VPC, subnet, route, gateway

application stack
  └── compute, load balancer, application security group

data stack
  └── database, storage, backup policy
~~~

Stacks can share certain data through outputs or appropriate integration mechanisms. It is necessary to clearly define which stack owns each resource to avoid having two states manage the same object.

Do not declare the same real-world object in two independent states and have both stacks apply against it. That can cause conflicts, overwrites, or unexpected changes.

## 10. Workspaces and multiple states

Terraform CLI workspaces allow a single configuration to work with multiple separate states. Each workspace has its own state within the same backend, helping separate the state of environments or deployment variants when the structure is appropriate.

For example:

~~~bash
terraform workspace list
terraform workspace show
terraform workspace new staging
terraform workspace select production
~~~

In the local backend, workspaces are typically stored in separate state locations under the **.terraform** directory. Remote backends have workspace-based state storage rules depending on the backend type.

Workspaces are not a complete security boundary. Anyone with access to the backend may have access to multiple workspaces; credentials and cloud permissions also need to be separated by environment. For production environments with strict access control, lifecycle, and independent operations requirements, separate root modules, backends, or accounts can be used instead of relying solely on workspaces.

Before running plan/apply, always confirm the current workspace:

~~~bash
terraform workspace show
terraform state list
~~~

An operation that is safe in staging can have serious consequences if accidentally run in production.

## 11. Basic commands for reading state

Terraform provides commands to inspect state without having to open and edit the JSON file directly.

List the resource instances currently tracked by state:

~~~bash
terraform state list
~~~

Display details of a specific address:

~~~bash
terraform state show aws_vpc.application
~~~

Display state or configuration information from Terraform's perspective:

~~~bash
terraform show
terraform show -json
~~~

These commands are useful when checking recorded bindings, addresses, and attributes. However, the output may contain sensitive information. Do not send state results or state JSON to public logs, tickets, or widely accessible chat channels.

## 12. Operations that modify bindings in state

Certain **terraform state** commands alter how Terraform tracks objects. They are not the same as creating or deleting resources via a provider.

| Command | Purpose | Impact |
|---|---|---|
| **terraform state mv** | Move a resource address in state | Keeps the binding under the new address if executed properly |
| **terraform state rm** | Remove an address from state | Terraform stops tracking it; the real-world object is not automatically deleted |
| **terraform import** | Attach an existing object to a resource address | Adds a binding so Terraform can manage it from configuration |
| **terraform state show** | View details of an instance | Read-only |
| **terraform state list** | List addresses | Read-only |

For example:

~~~bash
terraform state mv aws_vpc.main aws_vpc.application
terraform state rm aws_instance.legacy
terraform import aws_vpc.shared vpc-0123456789abcdef0
~~~

Commands that modify state must be executed in the correct backend and workspace, after verifying the addresses, taking a backup, and coordinating with others operating on the same state.

**terraform state rm** does not delete resources in the cloud. After removing the binding, if the configuration still declares that resource, the next plan may propose creating a new object. If the goal is to stop managing the resource while keeping the object, update the configuration and clarify ownership.

**terraform import** creates a binding for an existing object but does not automatically generate the complete HCL configuration. The operator still needs to write an appropriate resource block and review the plan to prevent Terraform from modifying or replacing the object after import.

## 13. State locking protects against concurrent writes

When multiple people or pipelines operate on the same state, two applies could read the same snapshot and then attempt to write different results. State locking helps prevent concurrent write operations on the same state when the backend supports it and locking is properly configured.

General flow:

1. Terraform asks the backend to lock the state before a write operation.
2. The backend grants the lock if the state is not already held by another operation.
3. Terraform performs plan/apply and updates state.
4. Terraform releases the lock upon completion.

State locking protects state consistency. It does not lock cloud resources against direct changes via the console or API, nor does it restrict all API requests in the account.

If you encounter a state lock error, verify whether another Terraform process is actively running. Do not delete the lock or use **force-unlock** merely to bypass the warning. Only use force-unlock after confirming the lock was left behind by an abnormally terminated process and making sure no operation is still running against that state.

## 14. Protecting state as sensitive data

State can contain passwords, tokens, connection strings, private endpoints, or sensitive attributes returned by providers. The **sensitive** attribute primarily helps mask data in supported display outputs; it does not ensure secrets are excluded from state.

Measures to apply:

- Use a remote backend with encryption at rest and in transit according to service capabilities.
- Restrict read/write permissions to state following the principle of least privilege.
- Enable state locking if supported by the backend.
- Enable versioning or backup mechanisms and control access to older versions.
- Monitor backend audit logs.
- Do not commit state, state backups, or plan artifacts to the repository.
- Do not print state JSON or sensitive outputs into CI/CD logs.
- Protect the credentials used to access the backend.

If using the local backend, the state file resides on the workstation and may contain sensitive data in readable form. Protect the device, file permissions, and backup copies; for teams, a remote backend is generally more suitable because access control and locking can be centralized.

## 15. Recovering when state is lost or corrupted

Losing state does not mean real-world resources are automatically deleted. However, Terraform may no longer have bindings to know which resources belong to the configuration. If apply is run in this situation, Terraform risks proposing to recreate resources.

A recovery procedure should include:

1. Stop related pipelines and state-writing operations.
2. Identify the correct backend, workspace, and most recent valid snapshot.
3. Check versioning, backups, and change history.
4. Restore the snapshot using the mechanism supported by the backend.
5. Verify lineage, serial, and state contents after restoration.
6. Run plan to reconcile state against configuration and real-world resources.
7. Only proceed with apply after confirming bindings and impacts.

If no suitable snapshot remains, it may be necessary to re-import existing resources. This requires a complete inventory and should be executed in groups to avoid binding the wrong resource address or missing objects.

Do not overwrite state with a file of unknown origin or a state from another workspace. Before any recovery operation, ensure a copy of the current state is saved so you can revert if the wrong snapshot is chosen.

## 16. Common mistakes when understanding and operating state

| Mistake | Possible consequence | Remediation |
|---|---|---|
| Thinking state is the HCL configuration | Confusion between desired state and tracking data | Distinguish configuration, state, and real infrastructure |
| Assuming state always reflects live infrastructure | Overlooking out-of-band changes or stale snapshots | Refresh and review plan |
| Deleting the state file to "clean up" | Lost bindings; plan may propose recreating resources | Restore from backup or import the proper objects |
| Manually editing state JSON | Can corrupt structure or bindings | Use dedicated state commands and review |
| Sharing one state across two independent stacks | Ownership and dependency conflicts | Separate state along management boundaries |
| Two states managing the same object | Applies may overwrite each other | Designate one state to own the resource |
| Committing state to Git | Exposure of sensitive data and state history | Use a secure backend and ignore the right files |
| Using state rm thinking the resource was deleted | Object still exists in the cloud | Distinguish removing a binding from a destroy operation |
| Using force-unlock while apply is still running | Two processes may write to state simultaneously | Verify active processes before releasing the lock |
| Selecting the wrong workspace | Changes applied to the wrong environment | Confirm workspace and backend before plan/apply |

## 17. Safe workflow for working with state

Before modifying infrastructure, the following workflow can be applied:

1. Confirm the root module directory, backend, and workspace.
2. Confirm which state is being used and that appropriate locking is active.
3. Inspect state with **terraform state list** or **terraform state show** when needed.
4. Run plan to refresh and compare configuration with real-world state.
5. Analyze drift, replacements, destroys, and unexpected changes.
6. Review the plan before apply; protect saved plans if using an approval workflow.
7. Apply and let Terraform update state.
8. Verify resources and state after the operation.
9. Ensure state snapshots and logs are stored according to security policies.

Basic commands:

~~~bash
terraform init
terraform workspace show
terraform state list
terraform plan
terraform apply
terraform state list
~~~

The commands above illustrate the operational sequence, not a command chain to run blindly in production. In real-world environments, proper input variables, access permissions, plan review, and approval are required before apply.

## 18. Conclusion

Terraform State stores bindings between resource addresses in configuration and real-world objects managed by providers, along with attributes and metadata needed for planning. Terraform uses state combined with configuration and refreshed data from providers to determine whether to create, update, replace, or delete resources.

State is neither an instantaneous live copy of infrastructure nor a place to store desired configuration. It must be protected as sensitive data, backed by an appropriate backend and locking, and backed up and restored in a controlled manner. Understanding resource addresses, bindings, refresh, drift, and state commands helps operators maintain accurate management control and reduce the risk of unintended infrastructure changes.
