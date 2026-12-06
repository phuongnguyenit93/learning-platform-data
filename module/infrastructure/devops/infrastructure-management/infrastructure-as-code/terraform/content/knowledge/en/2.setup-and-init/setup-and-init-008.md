# Destroying Practice Resources and Verifying No Billable Resources Remain

## 1. Why clean up infrastructure after practice?

When learning Terraform, we often create virtual machines, networks, disks, databases, storage buckets, or cloud services to observe resource lifecycles. These resources can continue incurring charges after the lab ends. A stopped virtual machine may still be attached to billable disks; IP addresses, NAT gateways, load balancers, backups, and stored data can also be billed independently.

Therefore, completing a Terraform lab must include destroying resources and verifying the result. The goal is to confirm that resources created by the lab have been reclaimed, dependent resources that might incur costs have been checked, and no remaining configuration or operation will accidentally recreate them.

Terraform assists cleanup by planning destruction and executing that plan according to the dependency graph. However, `terraform destroy` output covers only the resources managed by the current state in the active root configuration and workspace. To verify no charges remain, you must combine checking state, the provider's console, and billing data.

## 2. What does Terraform destroy?

`terraform destroy` instructs Terraform to destroy resource instances managed by the current state. Terraform reads state, refreshes resource info through the provider when possible, computes a deletion plan, and executes operations in the appropriate order. Dependent resources are typically removed before the resources they depend on. For example, a virtual machine may be deleted before its associated network or security group is deleted.

The scope of the command depends on several factors:

- **Root configuration directory:** Terraform processes only the configuration and state of the current working directory. A project with multiple independent root module directories must be checked and cleaned up separately.
- **Backend and workspace:** state is selected from the current backend and workspace. Destroying in a test workspace does not automatically destroy resources in another workspace.
- **Resources in state:** resources declared and managed by Terraform, including resources imported into state, can be included in the destruction plan.
- **Data sources:** a data source only reads information about an external object. Terraform does not destroy objects queried by data sources.
- **Resources outside state scope:** resources created manually in the provider's UI, managed by another state, or removed from state via `terraform state rm` are not included in the current state's destruction plan.

Consequently, a single successful `terraform destroy` does not prove an entire cloud account or project has zero billable resources left. You must know precisely which accounts, regions, workspaces, and configuration directories the lab used.

## 3. Preparation before destroying

Before proceeding, identify the exact practice environment and ensure it is not a shared or production environment. Selecting the wrong account, subscription, project, region, or workspace can result in accidentally deleting resources.

Inside the exact configuration directory used to create the infrastructure, initialize the backend and check workspaces:

```bash
terraform init
terraform workspace show
terraform workspace list
terraform state list
```

`terraform workspace show` prints the active workspace. `terraform workspace list` lists workspaces present in the current configuration; the `*` marks the selected workspace. If you need to clean up another workspace, select the right workspace with `terraform workspace select <workspace-name>` and re-check before planning.

`terraform state list` lists addresses recorded in state, helping cross-check against resources created in the lesson. Be sure to identify both resources inside modules, such as `module.network.aws_vpc.main`, and resources declared directly in the root module. Addresses containing a `data` segment represent data sources; they are read-only data references, not resource instances created by Terraform to be destroyed.

Before deleting, review:

- Right account or project, subscription, region, and workspace containing the practice resources.
- Whether resources in state belong to the lab and can safely be deleted.
- Whether any data needs to be retained, such as databases, stored files, snapshots, or backups.
- Whether any resources are shared with other lessons or systems, such as networks, subnets, DNS, encryption keys, or security groups.
- Whether protection policies, deletion protection, retention rules, or `lifecycle { prevent_destroy = true }` are blocking deletion.
- Whether the state backend is still reachable and has appropriate locking permissions to avoid two processes acting concurrently.

If data must be kept, back it up and verify restoration before destroying. Never run a destroy command just to empty state without understanding the impact on data and shared resources.

## 4. Planning destruction and reviewing impact

Generate a separate destruction plan so you can inspect all changes before executing:

```bash
terraform plan -destroy -out=destroy.tfplan
```

The command above only plans. It has not deleted any resources yet. Open the saved plan to inspect the specific operations:

```bash
terraform show destroy.tfplan
```

In the output, check each resource's name and address, the deletion action type, dependencies, and warning messages. The summary line may look like:

```text
Plan: 0 to add, 0 to change, 5 to destroy.
```

The numbers are just an example. Compare the actual count and list against what the lab created. Pay particular attention to servers, databases, disks, snapshots, IP addresses, NAT gateways, load balancers, and storage resources. If the plan proposes deleting shared resources or data that must be kept, stop to adjust the scope and re-evaluate.

If the plan reports no changes to destroy, that only means the selected state has no resource instances to delete under the current plan. You must still check resources created outside Terraform, other workspaces, and the provider console.

Plan files may contain sensitive values. Store them only in protected locations, restrict access, and delete them according to artifact retention policy once the work is complete.

## 5. Executing the destruction

There are two common ways to execute a destruction plan.

**Method 1: using `terraform destroy` with confirmation.**

```bash
terraform destroy
```

Terraform generates a destruction plan and displays the changes for the operator to review. Confirm only after verifying the right environment and agreeing to delete all resources belonging to the current state.

**Method 2: applying a reviewed plan file.**

```bash
terraform apply destroy.tfplan
```

This command applies the exact saved plan. This is appropriate when a process requires someone else to review the plan before deployment or when CI/CD separates the planning and approval steps. If state or the environment changes so the plan is no longer valid, Terraform may refuse to apply; in that case, create a new plan and review it again.

`terraform destroy` is equivalent to the `terraform apply -destroy` workflow. Avoid using `-auto-approve` in initial practice because this option skips interactive confirmation. In CI/CD, if automatic approval is used, corresponding environment protections, permissions, and plan checks must be in place.

Terraform automatically orders destruction according to the dependency graph. Normally, dependent resources are deleted before the foundational resources they reference. If an operation fails, read the provider message to identify the cause—for example, a resource still holds data, is in use, has a protection policy, or has an incomplete prior deletion. Fix the root cause and generate a new plan; never arbitrarily delete state to bypass errors.

## 6. Verifying state after destruction

After the command finishes, re-check state in the same directory, backend, and workspace:

```bash
terraform state list
terraform plan -destroy
```

Compare the post-destruction list with the pre-destruction list. Managed resource instances that were successfully deleted are no longer recorded as existing resources in state. Depending on the configuration, state may still hold data about data sources or outputs; the existence of a state file does not mean billable resources remain.

Running `terraform plan -destroy` after destruction checks whether the current state still has any resource instances Terraform expects to delete. If no destroy actions remain, resources managed by this state can be considered cleaned up according to the plan. This is still not proof regarding resources outside state.

Do not run a regular `terraform plan` solely to verify destruction while `resource` blocks remain in the configuration. A regular plan compares desired configuration against state and may propose recreating the resources just deleted. That does not mean destroy failed; it is expected behavior when the configuration still declares those resources as desired.

Do not use `terraform state rm` as a way to destroy resources. That command only removes the mapping from state without calling the provider to delete the object on the platform. If misused, resources may continue existing and incurring charges while Terraform no longer manages them.

## 7. Checking directly on the cloud platform

After checking state, log in to the exact account or project used in the lab and inspect the provider's inventory. Select the right region, and also check global or non-regional services if the platform supports them.

For an AWS lab, resource groups to inspect may include:

| Resource Group | Examples to Check | Why Pay Attention |
| --- | --- | --- |
| Compute | EC2 instances, Auto Scaling groups, ECS tasks, EKS nodes | Servers or workloads may continue running and incurring charges |
| Block storage | EBS volumes, snapshots, related AMIs | Disks and snapshots can incur charges even when VMs are stopped or deleted |
| Networking | NAT Gateways, Elastic IPs, load balancers, endpoints | Some networking components charge by time or traffic |
| Databases | RDS instances, clusters, backups, snapshots | Data, backups, and database resources have independent lifecycles |
| Object storage | S3 buckets, object versions, incomplete multipart uploads | Storage capacity and certain storage operations may continue billing |
| Monitoring and deployment | Log groups, log streams, image registries, artifacts | Long-lived logs, images, and artifacts can consume storage |
| Global services | DNS zones, domains, keys, or other managed services | Some services do not appear in the resource list of the active region |

This list is a verification guide, not an exhaustive catalog for every account. For Azure, check Resource groups, Disks, Public IPs, NAT Gateways, Load Balancers, snapshots, managed databases, and storage services. For Google Cloud, check VM instances, persistent disks, snapshots, static external IPs, load balancers, Cloud SQL, buckets, images, and active services. Exact names and locations of items depend on the platform and service type.

Cross-check each remaining resource against the configuration and lab history. Some deletion operations happen asynchronously so a resource may remain in a `deleting` state for a period of time. Wait until the provider confirms deletion or transitions to a non-billable state before concluding.

## 8. Verifying costs and remaining charges

Open the provider's cost management or billing tool, filtering by the appropriate account, project, subscription, region, service, tags, or time range. If the lab used tags such as `Environment=Practice` or `ManagedBy=Terraform`, use them to aid tracing. Not all resources support tags, so combine filters by service and inventory.

Read the cost report by service to find any usage still accruing after the destruction timestamp. Billing data typically has aggregation lag; invoices can also record usage accrued before the resource was deleted. Therefore, a new charge line appearing after the destroy time does not necessarily mean the resource is still running. Inspect the usage period, charge type, and resource status to distinguish them.

Certain charges may continue appearing even after the primary resource is deleted:

- Storage fees for retained snapshots, backups, object versions, logs, or images.
- Fees for un-reclaimed standalone IP addresses, NATs, load balancers, or endpoints.
- Usage charges incurred prior to deletion but aggregated or billed afterward.
- Usage commitments, support plans, licenses, domains, or subscription services with independent billing cycles not destroyed alongside Terraform resources.

If an unexpected charge appears, trace it by service name, region, resource ID, tags, and usage timeframe. Check whether the resource belongs to another Terraform workspace or configuration, or was created manually. If the source remains unidentified, record the identifier and billing details to investigate further through the provider's support tools.

You can only conclude that practice resources have been cleaned up once state and inventory confirm no resources within the lesson's scope remain, and the billing report shows no new usage from those resources after an appropriate aggregation window. `terraform destroy` alone cannot guarantee the account has zero remaining charges.

## 9. Cleaning up multiple workspaces and multiple configurations

A practice module may create infrastructure across multiple workspaces, multiple root module directories, or multiple accounts. A destroy command only affects the selected workspace and backend. Therefore, list the environments used and repeat the inspection, planning, destruction, and verification workflow for each environment authorized for cleanup.

For example, if you have `dev` and `test` workspaces, destroying in `dev` does not automatically affect `test`. You can switch to the workspace to clean up as follows:

```bash
terraform workspace select test
terraform workspace show
terraform state list
terraform plan -destroy -out=destroy-test.tfplan
terraform show destroy-test.tfplan
terraform apply destroy-test.tfplan
```

Run this command sequence only after verifying `test` is indeed a practice environment permitted for deletion. For each independent root module, enter the right directory, initialize the right backend, and check the corresponding state. Never assume a single destroy in one root directory deletes resources managed by another independent state.

After all practice environments are cleaned up, re-check the workspace list and used configurations. Do not delete workspaces or backends solely to tidy up the list before verifying the state and resources inside them. Workspaces and backends may hold audit trails needed for investigation or recovery.

## 10. Retaining state and handling files after completion

After destroying resources, the state backend still holds audit value: it helps confirm what Terraform managed and preserves records needed for operational workflows. Do not delete the backend or state file immediately after destroy. If state is stored remotely, maintain access permissions, version history, and backups according to team policy.

If the lab uses a billable remote backend, the backend itself or state storage may also incur charges. Clean up the backend only after confirming no workspaces, states, or projects still rely on it, backing up necessary records, and obtaining authorization to decommission that service. That is a separate lifecycle decision, not a default step of `terraform destroy`.

Plan files like `destroy.tfplan`, logs containing sensitive info, and temporary credentials must be handled according to security policies. Never commit state, plans, or secrets to the source repository. If you need to keep lab verification evidence, store plan outputs, verification status, and check timestamps in an access-controlled location.

## 11. Common cleanup errors

| Situation | Common Cause | Resolution |
| --- | --- | --- |
| Destroy reports no changes, yet resources still appear in the cloud | Using the wrong workspace, backend, account, or resources were created outside Terraform | Check identity, region, workspace, and provider inventory |
| A resource cannot be deleted | Deletion protection, `prevent_destroy`, unemptied data, or resource is in use by another service | Read the provider error, evaluate dependencies and data policies, then adjust intentionally |
| Bucket or repository cannot be deleted | Still contains objects, versions, or multipart data | Check storage mechanisms and clean up data per policy before retrying |
| State still contains addresses after destroy | Remaining resource instances, data sources, or state entries requiring inspection | Classify addresses and verify actual resources on the platform |
| Charges still appear after deletion | Auxiliary resources, prior usage, or reporting lag | Look up by service, resource ID, and timeframe in the cost report |
| Terraform proposes recreating resources | Ran a regular `terraform plan` while configuration still declares resources | Do not apply the recreation plan; use `plan -destroy` to verify cleanup status |

Avoid workarounds that break manageability. In particular, `terraform state rm` does not destroy resources; `-target` affects only part of the graph and can leave dependent resources behind; `-auto-approve` skips confirmation. Only use these options when there is a specific technical reason, you understand the consequences, and you follow team procedures.

## 12. Example workflow for completing a lab

Suppose a lab created a virtual network, subnet, security group, virtual machine, and storage disk. Upon finishing, the learner should perform these steps in order:

1. Open the exact Terraform directory and confirm the backend, account, region, and practice workspace.
2. Run `terraform state list` to record the resource instances managed by the lesson.
3. Check data on disks, virtual machines, and related services; back up any data to keep.
4. Run `terraform plan -destroy -out=destroy.tfplan`, then run `terraform show destroy.tfplan` to read each operation.
5. Confirm the plan deletes only practice resources, then run `terraform apply destroy.tfplan`.
6. Re-run `terraform state list` and `terraform plan -destroy` to verify managed resource instances have been reclaimed.
7. Open the cloud console, checking virtual machines, disks, snapshots, public IPs, NATs, load balancers, and services created in the lesson.
8. Open the cost report, filtering by service and time to look for remaining usage; wait for data updates if the report does not yet reflect the deletion time.
9. Save verification evidence per class procedure, safely handle plan files and sensitive info, and end the practice session.

The completion report should identify which environment was cleaned up, which state was checked, which resources were verified on the platform, and at what time the cost report was reviewed. If unexplained resources or charges remain, record their identifiers clearly and investigate further rather than marking the account clean.

## 13. Pre-completion checklist

- [ ] Confirmed the right account, project or subscription, region, backend, and workspace.
- [ ] Reviewed resources in state and identified data to retain.
- [ ] Generated and carefully read the `terraform plan -destroy` plan.
- [ ] Executed the destruction plan after confirming scope.
- [ ] Re-checked state in the right backend and workspace.
- [ ] Checked inventory on the platform, including auxiliary resources and global services.
- [ ] Reviewed cost reports while accounting for data aggregation lag.
- [ ] Safely handled plan files, logs, and temporary credentials.
- [ ] Preserved state/backend needed for auditing and recovery.

## 14. Conclusion

Destroying practice resources is part of the infrastructure management lifecycle with Terraform. Operators must verify the right state and workspace, review the destruction plan, execute with confirmation, verify state afterward, and cross-check directly against the provider's inventory. Cost reports help surface auxiliary resources or residual usage that state cannot fully reflect.

By combining these steps, learners can conclude labs in a controlled manner, reduce the risk of unexpected charges, and retain the evidence needed to explain infrastructure status after cleanup.
