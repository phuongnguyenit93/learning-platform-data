# Inventorying Resources, Ownership, and Managing Tools

When starting to manage a system with Infrastructure as Code (IaC), teams rarely work with a completely brand-new environment. Infrastructure may already have been created via a cloud console, CLI, Terraform, Ansible, Kubernetes, GitOps, or various pipelines. Some resources are shared across multiple applications; some no longer have an assigned owner; and others are automatically adjusted by runtime services.

Before writing IaC code or importing resources, it is necessary to know what currently exists in the system, who is responsible, and which tool manages each resource or attribute. Inventorying helps avoid creating duplicates, overwriting configurations, losing management control, or causing conflicts between tools. This is the foundational step for bringing existing infrastructure into a controllable and reproducible workflow.

## 1. Why Is Inventorying Needed Before Bringing Infrastructure into IaC?

If a team looks only at the repository, they may see part of the configuration without knowing all the resources that actually exist. Conversely, if they look only at the cloud inventory, they know which resources are present, but may not know the purpose, owner, or how those resources were created.

Inventorying needs to answer four questions:

1. **What exists?** Which resources, services, connections, data, and dependencies currently exist?
2. **Who is responsible?** Which team or individual owns operations, cost, data, and change decisions?
3. **Which tool is managing it?** Does Terraform state, Ansible, GitOps, an image pipeline, a cloud-native controller, or manual operation have write access?
4. **Which state is authoritative?** Which source—code, state, CMDB, cloud inventory, or a controller—is considered the authoritative source of truth for each attribute?

Failing to answer these questions can lead to Terraform creating a VPC that duplicates an existing VPC, another team continuing to manage the same security group, or a critical resource being deleted because it is absent from the new state.

## 2. Distinguishing Inventory, State, and Declarative Configuration

Three data sources are commonly used during inventorying, each serving a different purpose:

- **Resource inventory:** a list of existing resources and observable attributes retrieved from cloud APIs, platforms, or asset management systems.
- **IaC state:** the mapping between a resource address in the configuration and the real-world resource identifier managed by a given state.
- **Declarative configuration:** source code describing the desired state and parameters used to create or update resources.

A resource that appears in the cloud inventory but is missing from Terraform state may be an unmanaged resource, a resource managed by another tool, or an abandoned resource. A resource present in state that no longer exists in the cloud may be a stale mapping or a resource deleted out-of-band. Investigation is required before deciding to import, remove the mapping, or recreate it.

| Source | Question Answered | Limitations to Keep in Mind |
|---|---|---|
| Cloud/provider inventory | Which resources currently exist? | May lack purpose, owner, and change history |
| Terraform state | Which resource addresses is this state managing? | Does not list all resources in an account; reflects only the state's scope |
| IaC repository | What does the code declare? | May be unapplied, outdated, or missing manually created resources |
| CMDB/asset register | Who owns it and which service does the resource serve? | May lag behind actual runtime state |
| Audit log | Who or which tool modified the resource? | History may be limited by retention policies or service coverage |
| GitOps/config management | Which tool is syncing the configuration? | May manage workloads or in-host configuration rather than all cloud resources |

No single source is always accurate for every question. Sources must be cross-referenced, data collection timestamps must be recorded, and an authoritative source must be designated for each type of information.

## 3. Defining the Inventory Scope

Before collecting data, boundaries must be defined to avoid missing items or inspecting out-of-scope assets:

- Cloud account, subscription, project, or tenant.
- Region, zone, cluster, and network segment.
- Dev, staging, production, and disaster recovery environments.
- Application group, product, business service, or cost center.
- Shared platforms such as network hubs, DNS, identity, logging, and registries.
- On-premises systems, network appliances, or SaaS services connected to the cloud.
- Data resources and services with specific retention or compliance requirements.

A consistent inventory snapshot time should be agreed upon. If data from different sources is collected at different times, newly created or deleted resources can cause mismatches. For continuously changing systems, recording timestamps and repeating discovery helps detect resources created during the inventory process.

## 4. Collecting Inventory from Multiple Sources

### 4.1. Cloud Console, CLI, and API

Cloud providers typically offer APIs or CLI commands to list resources by account, region, resource type, and tag. This is a useful source for discovering resources that are not in the IaC repository.

For example, with AWS, the Resource Groups Tagging API can be used to query tagged resources in specified regions:

```bash
aws resourcegroupstaggingapi get-resources \
  --region ap-southeast-1
```

This command only returns resources within the API's scope and support coverage; it should not be treated as a complete list of every service or untagged resource. It must be combined with dedicated inventory services, resource-type-specific APIs, and account/region traversal.

For large environments, cloud asset inventory/configuration services can be used to store configuration history and query resources centrally. Account scope, region, resource types, and data retention periods must be verified before concluding a resource does not exist.

### 4.2. Terraform State and Workspaces

Terraform state shows which resource addresses are managed by a given state. Within the verified root module and backend, you can run:

```bash
terraform init
terraform workspace show
terraform state list
terraform state show 'aws_vpc.main'
```

`terraform state list` only lists addresses in the current state. If an organization has multiple backends, keys, workspaces, or root modules, each assigned scope must be inventoried. Do not assume a single run in the current directory covers the entire organization.

`terraform state show` displays resource attributes in state and may expose sensitive data. Do not paste verbatim output into tickets or public logs. When saving reports, extract only non-sensitive fields and protect artifacts according to policy.

Do not run `terraform apply` solely to collect inventory. If information needs to be refreshed from the provider, use an approved plan/refresh workflow and review changes before writing to state.

### 4.3. Repositories and Configuration Management Tools

Inspect accessible repositories and pipelines to identify:

- Root modules, module sources, Terraform workspaces, and backends.
- Provider/module versions and apply history.
- Ansible inventories, playbooks, roles, and host groups.
- Packer templates, image build pipelines, and deployed image IDs.
- Kubernetes manifests, Helm charts, Kustomize overlays, and GitOps applications.
- Cloud CLI scripts, deployment templates, or pipelines operating directly via APIs.
- Policy/remediation tools capable of automatically modifying configurations.

Each tool may manage a different layer. Terraform may create the cluster and node groups; GitOps manages Deployments and Services inside the cluster; Ansible configures the operating system; and an image pipeline builds the base images. Boundaries must be clearly documented rather than merely listing tool names at the system level.

### 4.4. CMDB, Operational Documentation, and Audit Logs

A CMDB or asset register can provide the owner, application, criticality, cost center, expiration date, and service relationships. Runbooks, architecture diagrams, and change tickets help explain a resource's purpose.

Audit logs help determine who created or modified a resource and which tool made the API call. However, audit logs are not necessarily retained indefinitely and may not capture all actions inside a host. Cross-reference with pipeline logs and configuration management systems when investigating origins.

## 5. Identifying Resource Ownership

A resource may have multiple stakeholders, and roles should be clearly distinguished:

- **Service owner:** responsible for the application's business outcomes and service levels.
- **Technical/resource owner:** responsible for designing, configuring, and operating the resource.
- **Data owner:** decides data classification, access permissions, retention, and recovery.
- **Platform owner:** manages shared platforms and boundaries between teams.
- **Cost owner:** tracks budgets, allocates costs, and addresses wasteful resources.
- **Change approver:** approves changes affecting a service or environment.

A single generic `owner` field should not replace distinct responsibilities when workflows require separation. For example, the platform team may own a shared VPC, while the application team is responsible for workloads and the data team is responsible for database content.

### Ownership Metadata to Record

A basic metadata set may include:

| Field | Purpose | Example |
|---|---|---|
| `service` | Service using the resource | `orders-api` |
| `owner_team` | Primary responsible team | `commerce-platform` |
| `technical_contact` | Technical contact channel | On-call rotation group or team alias |
| `environment` | Environment | `production` |
| `criticality` | Importance level | `high` |
| `cost_center` | Cost allocation | `CC-204` |
| `data_classification` | Data classification | `confidential` |
| `managed_by` | Managing tool or system | `terraform`, `gitops`, `ansible` |
| `lifecycle` | Lifecycle status | `active`, `deprecated`, `temporary` |
| `review_date` | Next review date | `2026-12-31` |

Field names and values should follow organizational standards. Do not place personal email addresses, tokens, or sensitive data in public tags. Metadata should be updated alongside change workflows and validated when creating new resources.

## 6. Identifying the Tool Managing Each Resource

A resource may be visible to many tools, but there should be only one primary writer for each potentially conflicting attribute. For example, cloud inventory reads the resource, Terraform manages the security group, a policy scanner inspects rules, and a cloud remediation service can automatically modify rules. Observers must be distinguished from tools with write permissions.

A management matrix can use the following columns:

| Resource/Scope | Primary Managing Tool | Observer/Audit Tool | Other Write Access | Notes |
|---|---|---|---|---|
| VPC, subnet, route | Terraform network root module | Cloud inventory, policy scanner | Break-glass console access | Changes go through pull requests |
| OS packages and config files | Ansible or image pipeline | Compliance scanner | Cloud-init during bootstrap | Choose a single owner per attribute |
| Kubernetes Deployment | GitOps controller | Kubernetes API, monitoring | HPA adjusts replicas | Git manages desired config; HPA manages runtime replicas |
| Database instance | Terraform data platform module | Cloud config inventory | Managed service auto-failover | Terraform manages base config; service manages internal state |
| DNS record | DNS IaC module | DNS monitoring | Incident operator in emergencies | Exceptions require a ticket and expiration |

This matrix is an example. Organizations need to populate it with actual tools and may break it down to the attribute level. A Terraform resource may manage `min_size`/`max_size`, while an autoscaler manages `desired_capacity`. Simply noting "Terraform manages the Auto Scaling Group" does not define the boundary clearly enough.

### Distinguishing Tool Roles

- **Authoritative writer:** the single source permitted to write an attribute's configuration.
- **Observer:** reads and displays state without modifying the resource.
- **Policy evaluator:** evaluates state and reports findings.
- **Runtime controller:** automatically adjusts a set of attributes according to defined rules.
- **Emergency operator:** holds temporary modification permissions during incidents, which must be logged and reconciled afterward.

If two tools are both considered the authoritative writer for an attribute, the conflict must be resolved before bringing the resource into IaC.

## 7. Detecting Unowned, Orphaned, and Duplicate Resources

Inventorying often uncovers cases requiring investigation:

- **Unowned resource:** missing an owner, or the responsible team is no longer active.
- **Orphan resource:** a resource with no clear consumer or no actively maintained management configuration.
- **Unmanaged resource:** exists on the platform but has not been brought into a controlled management system.
- **Duplicate resource:** multiple resources serving similar functions due to duplicate creation or incomplete migrations.
- **Stale resource:** old resources, images, volumes, IPs, or snapshots that are no longer needed.
- **Conflicting ownership:** multiple tools or teams writing to the same resource or attribute.

Do not delete a resource solely because it lacks tags or does not appear in a repository. The resource could be a shared dependency, backup, standby, or DR component. Network flows, attachments, DNS, API references, audit history, backup policies, and owners must be checked before drawing conclusions.

A triage workflow can follow these steps:

1. Flag the finding and the data confidence level.
2. Look up owner, service, and dependencies from the CMDB, tags, tickets, and operational docs.
3. Check recent activity via metrics, logs, and audit events.
4. Confirm with the responsible team.
5. Choose an action: assign an owner, continue managing, transfer, bring into IaC, mark as deprecated, or schedule deletion.
6. Delete only after obtaining approval, ensuring appropriate backups/retention, and verifying consumers.

## 8. Reconciling Inventory with Terraform State

When deciding that a resource will be managed by Terraform, compare three things: the existing resource, the intended managing state, and the declarative configuration.

| Situation | Possible Meaning | Next Action |
|---|---|---|
| In cloud, in state, in code | Actively managed according to configuration | Review plan and current owner |
| In cloud, not in state, not in code | Unmanaged or created by another tool | Trace origin, owner, and decide whether to bring into IaC |
| In cloud, not in state, in code | May be a new unapplied resource or an existing resource not yet imported | Generate a plan and verify whether Terraform intends to create or import |
| In state, no longer in cloud | May have been deleted out-of-band or be a stale state mapping | Run controlled refresh/plan and investigate before modifying state |
| In state, not in code | Resource block may have been removed, refactored, or state needs handover | Check destroy plan and refactor history |
| In multiple states | Risk of two root modules managing the same resource | Halt changes, identify owner, and consolidate/hand over mapping |

Before importing, confirm the resource ID, account/project, region, resource type, and the correct target state. Importing into the wrong state or targeting the wrong resource can cause Terraform to manage the wrong infrastructure.

Example using an import block:

```hcl
import {
  to = aws_s3_bucket.logs
  id = "company-production-logs"
}

resource "aws_s3_bucket" "logs" {
  bucket = "company-production-logs"
}
```

The block above illustrates how to declare a resource address and ID so Terraform imports the existing resource into state when running an appropriate plan/apply workflow. The resource configuration must accurately describe current attributes, and required attributes, policies, or lifecycle rules must be added. Importing does not guarantee the configuration code is complete or that there will be no subsequent changes.

After importing:

1. Check `state list` and `state show` in the correct backend.
2. Run `plan` to see what else Terraform intends to change.
3. Investigate every diff, especially replace, destroy, public access, IAM, encryption, and retention.
4. Adjust the code to reflect the approved state or create a separate change plan.
5. Apply only when the owner confirms the expected behavior.

## 9. Defining the Authoritative Source and Handling Multiple Tools

A system may have multiple data sources and multiple tools. It is necessary to specify which source is authoritative for each type of attribute.

For example:

| Scope | Authoritative Source | Execution Tool | Verification Tool |
|---|---|---|---|
| Cloud network topology | Approved IaC repository | Terraform | Cloud inventory, policy scanner |
| OS package baseline | Image pipeline or config repository | Packer/Ansible | Vulnerability scanner |
| Kubernetes workload spec | Git repository | GitOps controller | Kubernetes API, monitoring |
| Runtime replica count | Autoscaling policy/metrics | HPA or autoscaler | Monitoring, policy bounds |
| Cloud resource ownership | Process-governed CMDB/asset register | Inventory automation updating metadata | Audit and ownership review |

If Terraform manages a resource while GitOps also writes the same attribute, either choose a single owner or clearly separate attributes. For instance, Terraform can create the cluster and node pools; GitOps manages workloads; and HPA manages the replica count. Never let both Terraform and HPA continuously write replica values.

When transferring management from a legacy tool to IaC, define when to stop the old writer, how to transfer state/mappings, who is responsible, and the verification criteria. During the transition period, avoid uncoordinated applies from two tools.

## 10. Assessing Risk Before Adopting Existing Resources

Not every resource should be imported immediately. Resources can be categorized by criticality and readiness for adoption:

| Category | Examples | Approach |
|---|---|---|
| Shared platform, critical | Hub VPC, core DNS, platform IAM, KMS | Thorough inventory, clear owner, dedicated import plan, and multi-layer review |
| Critical data | Databases, data buckets, volumes | Verify backups, retention, encryption, dependencies, and deletion protection first |
| Application workloads | VMs, load balancers, security groups, clusters | Adopt per service/module after identifying owner and consumers |
| Temporary resources | Test instances, preview environments, ephemeral volumes | Verify lifecycle and creation/deletion automation; long-term import may be unnecessary |
| Resources with unknown owner | Old IPs, disks, snapshots, security groups | Investigate first; do not import or delete before knowing their purpose |

For critical resources, establish a change window, backups, state backups, approvers, and a recovery plan. Importing usually does not modify cloud resources, but subsequent applies can modify or delete resources if configurations do not match.

## 11. Inventory and IaC Handover Workflow

A workflow can be divided into the following steps:

1. **Define scope:** accounts, regions, environments, services, and related platforms.
2. **Collect inventory:** use APIs/cloud inventory, Terraform state, repositories, CMDB, and audit logs.
3. **Standardize identifiers:** resource ID, ARN, project, region, name, type, and tags.
4. **Identify owners:** service owner, technical owner, data owner, and operations team.
5. **Identify managing tools:** authoritative writer, observer, controller, and emergency path.
6. **Reconcile state:** compare inventory, state, and declarative code; flag unmanaged, orphaned, duplicate, and conflicting items.
7. **Assess risk:** data, IAM, network, availability, cost, and rollback capability.
8. **Plan adoption:** choose module/root module, resource address, backend/state, and import order.
9. **Review and execute:** import or hand over in small batches, generate plans, and approve.
10. **Verify and maintain:** confirm no unintended diffs, update metadata, and schedule periodic reviews.

Start with a group of resources that have clear owners and moderate risk to validate the workflow before adopting core networking, identity, or databases.

## 12. Minimal Inventory Table Template

A useful inventory record can follow this structure:

| Field | Content to Record |
|---|---|
| Resource ID/address | Provider ID and IaC address if already managed |
| Resource type | Resource/service type |
| Account/project/region | Deployment boundary |
| Environment | Dev, staging, production, DR |
| Service/application | Consuming service |
| Owner team | Responsible team |
| Data classification | Data classification level if applicable |
| Managed by | Terraform state, Ansible, GitOps, cloud service, or manual |
| Authoritative writer | Tool permitted to write configuration |
| Dependencies | Consumers, network, identity, storage, and related services |
| Lifecycle/status | Active, temporary, deprecated, orphan candidate |
| Last observed | Timestamp when inventory was collected |
| Evidence/source | API, state, repository, CMDB, or audit log |
| Next action | Keep, import, transfer, investigate, or decommission |

There is no need to collect every attribute of every resource into a single table. Keep a summary inventory and link to details in specialized systems. Avoid storing secrets, private keys, or raw state contents in the inventory table.

## 13. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Inspecting only the IaC repository | Misses manually created resources or those managed by other tools | Cross-reference cloud inventory, state, and audit logs |
| Treating Terraform state as an account-wide inventory | Misses resources outside that state's scope | Inventory per account/region and per tool |
| Importing immediately upon seeing an unstated resource | Imports the wrong resource or creates owner conflicts | Verify ID, owner, origin, and target state first |
| Multiple states managing the same resource | Two pipelines can overwrite each other | Choose one state owner and perform a controlled handover |
| Omitting owner and lifecycle metadata | Resources are forgotten or nobody approves deletion | Mandate owner metadata and review schedules |
| Grouping Terraform, Ansible, and GitOps under one owner | Tools overwrite the same attributes | Separate ownership by resource and attribute |
| Deleting untagged resources | May delete shared or DR dependencies | Investigate consumers, audits, backups, and owners |
| Pasting full `state show` output into tickets | Risk of exposing secrets and internal information | Store only necessary fields and protect artifacts |
| Not recording inventory timestamps | Unknown whether data is still current | Record timestamps and repeat discovery |

## 14. Checklist Before Adopting Existing Infrastructure

- [ ] Account/project, region, environment, and service scopes are clear.
- [ ] Inventory is reconciled across cloud APIs, IaC state, repositories, and CMDB.
- [ ] Every critical resource has a service owner and technical owner.
- [ ] Data owner, cost owner, and approver are identified where needed.
- [ ] Authoritative writer tool is identified per resource/attribute.
- [ ] Observer, policy evaluator, runtime controller, and emergency operator roles are distinguished.
- [ ] Unmanaged, orphaned, duplicate, and conflicting-ownership resources are categorized.
- [ ] Dependencies and consumers are checked before importing or deleting.
- [ ] Target backend, state key, resource ID, account, and region for import are verified.
- [ ] Backups/state backups and recovery plans match the risk level.
- [ ] Post-import plan shows no unexplained replace/destroy or unintended changes.
- [ ] Ownership metadata, evidence sources, and inventory timestamps are recorded.
- [ ] An owner and periodic review schedule exist for existing resources.

Inventorying is the step that helps a team accurately understand a system before bringing it into IaC. When resources, owners, dependencies, and managing tools are clearly identified, teams can select the right resources to import, prevent two tools from writing the same attribute, and handle orphaned resources responsibly. Inventory must be maintained as an ongoing operational activity so that IaC code always reflects the system's true management boundaries.
