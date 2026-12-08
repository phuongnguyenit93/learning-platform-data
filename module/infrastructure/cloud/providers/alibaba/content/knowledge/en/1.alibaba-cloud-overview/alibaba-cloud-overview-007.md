# Resource Lifecycle and Dependencies on Alibaba Cloud

## 1. Objectives and Context

An application running on Alibaba Cloud rarely consists of a single standalone resource. An ECS server needs a VPC network, vSwitch, and Security Group; an application may access ApsaraDB RDS, store files on Object Storage Service (OSS), receive traffic through a load balancer, and use observability and authorization services. Each component has its own lifecycle, yet acting on one component can affect many others.

After this lesson, learners can:

- Explain the stages from designing, creating, configuring, operating, and modifying to decommissioning Alibaba Cloud resources.
- Distinguish technical state, service readiness, billing duration, and data existence.
- Identify mandatory creation/deletion dependencies, runtime connectivity dependencies, and security, data, and cost dependencies.
- Draw a dependency graph for a system using VPC, vSwitch, ECS, RDS, OSS, and load balancing.
- Propose controlled ordering for deployment, updates, backups, and teardown.
- Use Infrastructure as Code (IaC), logs, and inventories to reduce manual operational errors.

**Scope:** This lesson focuses on lifecycle and dependency management mindset for Alibaba Cloud infrastructure. Exact parameters, quotas, state names, and deletion behaviors of each service may differ by resource type, region, and API version; always verify against the specific service's documentation during real deployments.

## 2. What Are Resources, States, and Dependencies?

A **resource** is an entity managed by Alibaba Cloud, typically having an identifier, deployment location, configuration, state, and dedicated API operations. For example:

| Resource | Role | Scope / Placement to Watch |
|---|---|---|
| VPC | Isolated private network for the system | By region |
| vSwitch | Partitions the VPC's address space | By zone within the VPC |
| Security Group | Controls network traffic for ECS and supported resources | Bound to VPC or corresponding network |
| ECS instance | Runs the operating system and application | Single zone; attaches networking, disks, and security configs |
| Cloud disk, snapshot | Block storage, data point-in-time capture | Bound by region/zone and retention policies |
| ApsaraDB RDS | Managed database | Region, network config, and zones per edition/architecture |
| OSS bucket | Object storage namespace | Bucket's region; objects have an independent lifecycle |
| ALB/NLB and backend attachments | Distributes traffic | Depends on network config and linked targets |

**State** is what the management system reports at a given moment. **Service health** is the ability to serve actual requests. The two concepts are not equivalent: an ECS instance can report Running while the HTTP application inside it is failing; an RDS instance can exist while users cannot connect due to Security Groups, routing, account config, or application errors.

A **dependency** is a condition where an operation on resource A requires another resource or configuration B. In this lesson, the notation **B → A** means A requires B to exist or be prepared first for the operation under consideration. This is an analytical direction for planning, not necessarily a parent–child link enforced by Alibaba Cloud across every API.

Categorize relationships to avoid confusion:

1. **Mandatory creation dependency:** a vSwitch requires a VPC; an ECS instance deployed in a VPC requires a vSwitch and appropriate network configuration.
2. **Association dependency:** an EIP can be allocated beforehand, yet reaching a target object requires an associate action; registering a backend requires both the backend and target group to exist.
3. **Runtime dependency:** an application running on ECS needs RDS up to process orders; the system can still create the ECS instance before RDS is ready.
4. **Data and security dependency:** disk data requires backups, and an application needs RAM permissions and access secrets; deleting a shared object can impact multiple services.
5. **Governance dependency:** Resource Groups, tags, quotas, cost policies, and operational permissions help manage resources, but should not be assumed to form a physical ownership tree.

For example: **RDS is not necessarily a prerequisite for the ECS creation API to succeed**, yet it may be a prerequisite for the application on ECS to pass readiness checks. Draw the exact relationship types before sequencing deployment.

## 3. Stages in the Resource Lifecycle

A reference lifecycle can be described as follows:

~~~mermaid
flowchart LR
    A["Design and verify prerequisites"] --> B["Create / provision"]
    B --> C["Wait for readiness"]
    C --> D["Configure and associate"]
    D --> E["Operate and monitor"]
    E --> F["Modify / scale"]
    F --> E
    E --> G["Decommission"]
    G --> H["Back up and detach dependencies"]
    H --> I["Release / delete"]
    I --> J["Verify leftovers and costs"]
~~~

| Stage | Decisions Needed | Evidence to Advance |
|---|---|---|
| Design | Region/zone, CIDR, quotas, permission model, costs, data to retain | Diagrams, dependency list, approved config |
| Provision | Create VPC, vSwitch, Security Group, ECS, RDS, OSS... | Resource creation API returns ID or task ID |
| Wait for readiness | Monitor transitional states; never assume immediate usability | Stable state plus required checks |
| Configure / associate | Attach disks, configure network, permissions, secrets, backends, DNS | Associations established and target reachable |
| Operate | Health checks, logs, alerts, backups, utilization, and costs | SLO/health checks, metrics, backups |
| Modify | Scale up, swap images, scale out, upgrade, update permissions | Change plan and post-deploy verification |
| Decommission | Block new traffic, drain/migrate users, stop processes | No dependent workloads remain |
| Teardown | Disassociate links, export data, delete in proper order | Confirmed remaining resources and charges |

This is a **governance model**, not a universal API state machine across all services. A resource may return to the modify stage many times; some services support only certain state transitions, while some changes force full resource replacement.

### 3.1. Distinguishing Existence, Serving Status, and Billing

For **ECS**, API states may include Pending, Starting, Running, Stopping, and Stopped. Transitional states must be tracked until completion. Some statuses displayed in the Console map differently to API states, so use information aligned with your automation tools.

- **Stop**: halts the OS and workload; the instance still exists and can be restarted. Charges may still accrue depending on billing method, stop mode, and attached resources.
- **Release**: reclaims/terminates the instance. The system disk and disks set to delete with the instance may be deleted; standalone disks, EIPs, and snapshots retained per configuration may continue incurring charges.
- **Delete object in OSS**: an operation on data, not deleting the bucket. **OSS lifecycle rules** transition storage classes or delete objects based on conditions; this is a data lifecycle distinct from the bucket lifecycle.

Therefore, before any operation, answer four questions: **does the resource still exist, is the application serving traffic, what data remains, and which charges are still running?**

### 3.2. Asynchrony and Consistency

A resource creation command can succeed at the API layer before the resource is ready for connections. Automation must:

- Re-read the resource by ID; track state via bounded polling with explicit timeouts.
- Distinguish transient initialization waits from permanent configuration errors (wrong region/zone, CIDR conflict, missing permissions, exceeded quota).
- Before retrying a create command, check the previous outcome to avoid duplicates if the request was received yet the response was lost; use idempotency/client tokens when supported by the API.
- Run application-level health checks after the resource reports ready; never treat a single successful create call as end-to-end proof.

## 4. Reading an Alibaba Cloud Application Dependency Graph

Suppose an e-commerce app has one ECS running APIs, RDS storing orders, OSS storing images, and ALB distributing traffic. ECS and RDS use networking inside the same VPC. The diagram below shows **typical deployment prerequisites**, not every constraint of every SKU/service:

~~~mermaid
flowchart TD
    VPC["VPC (region)"] --> VSA["vSwitch A (zone A)"]
    VPC --> VSB["vSwitch B (zone B)"]
    VPC --> SG["Security Group"]
    VSA --> ECS["ECS running application"]
    SG --> ECS
    VSB --> RDS["ApsaraDB RDS"]
    VSA --> ALB["ALB / zone configuration"]
    VSB --> ALB
    ECS --> REG["Register backend"]
    ALB --> REG
    ECS --> APP["Application ready"]
    RDS --> APP
    OSS["OSS bucket for images"] --> APP
    REG --> SERVE["Serve traffic"]
    APP --> SERVE
~~~

How to read it:

- **VPC → vSwitch → ECS**: creation dependency chain. When deleting, release or move resources using the vSwitch first before deleting the vSwitch; VPC is deleted last in the network group.
- **VPC → Security Group → ECS**: Security Group must be configured in the appropriate network; ECS attaches the security group per design.
- **ECS and ALB → register backend**: do not confuse creating an ALB with registering ECS as a backend. An ALB can exist without ECS attached yet.
- **RDS/OSS → application ready**: runtime dependency paths. If the image feature supports graceful degradation, OSS may be an optional dependency for certain endpoints; document per business rules.

**What the diagram does not yet show:** route tables, ACLs, DNS, EIP/NAT, service permissions, credentials, snapshots, backups, billing terms, supported zones, and autoscaling-driven changes. Production graphs must include these layers.

### 4.1. Region and Zone Are Design Constraints

A VPC is a **regional** resource; a vSwitch belongs to **one zone** inside that region. ECS must use a vSwitch in a zone matching the instance, instance family, and available capacity. RDS and ALB/NLB components have product-specific zone configs. A multi-zone design must select zones supported by each service, reserve non-overlapping CIDRs, and account for intra-region connectivity and data transfer costs.

Do not assume every resource's region or zone can be changed via a single attribute. Many network/location changes require provisioning replacement resources and migrating data or traffic.

### 4.2. Creation Graph Differs from Teardown Graph

Given a mandatory dependency **A → B**, A is typically created before B, while during teardown B must be detached/deleted before A. However, **never mechanically reverse the entire graph**:

- Preserve data before deleting workloads or databases.
- Detach backends, DNS, connections, or shared configs in the right order to avoid outages.
- Shared services (VPC, KMS keys, centralized log buckets) may have other consumers; never delete them simply because application A stops running.
- Some resources are protected by policies or fail deletion checks even after direct components are removed.

## 5. Common Dependency Matrix

| Managed Object | Must Exist / Check Before Creating or Attaching | Before Deleting or Replacing |
|---|---|---|
| VPC | Region, CIDR, quotas, connectivity plan | Release resources inside VPC; detach related network links such as CEN if any |
| vSwitch | VPC exists; valid, non-overlapping zone and CIDR | Remove ECS/RDS/ENIs and active links; check route tables, network ACLs, shares |
| Security Group | Matching network; ingress/egress rules per least privilege | Detach from instances/network interfaces or related resources |
| ECS instance | Image, available instance type/zone, vSwitch, Security Group, permissions, and quotas | Drain traffic, back up, verify whether disks/EIPs/snapshots are deleted or retained |
| Cloud disk | Disk type, compatible zone, capacity, encryption policy | Unmount safely, snapshot, detach if needed, check release options |
| RDS instance | Engine, service tier, VPC/vSwitch, zone, access accounts/permissions | Export/back up data, switch connections, check backup retention policy and charges |
| OSS bucket | Region, valid bucket name, permissions, encryption, access rules | Stop writes; clean up current objects, versions, delete markers, and multipart uploads before deleting bucket |
| Load balancer backend | Backend and corresponding target/listener/server group objects exist | Remove backend from group and drain traffic before releasing backend |
| Function Compute / event trigger | Function, event source, execution role, VPC connectivity if used | Disable triggers/sources, check retries/pending events, and preserve logs before deleting |

This matrix is a verification checklist. Exact operation names and deletion rules depend on the resource, creation method, and service documentation at the time of use.

## 6. Modeling Dependencies with Infrastructure as Code

IaC expresses target state as code, enables change review, and infers relationships from resource references. Minimal example with Terraform and the Alibaba Cloud provider:

~~~hcl
terraform {
  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
    }
  }
}

variable "region" {
  type = string
}

variable "zone_id" {
  type = string
}

provider "alicloud" {
  region = var.region
}

resource "alicloud_vpc" "app" {
  vpc_name   = "learning-app-vpc"
  cidr_block = "10.20.0.0/16"
}

resource "alicloud_vswitch" "app" {
  vswitch_name = "learning-app-vswitch"
  vpc_id       = alicloud_vpc.app.id
  zone_id      = var.zone_id
  cidr_block   = "10.20.1.0/24"
}

resource "alicloud_security_group" "app" {
  security_group_name = "learning-app-sg"
  vpc_id              = alicloud_vpc.app.id
}
~~~

Key observation: **alicloud_vswitch.app.vpc_id** references the VPC's ID, so Terraform knows the vSwitch depends on the VPC. Security Group also references the VPC. The two child resources can be planned in parallel once the VPC is ready if no further constraints exist.

Run in an authorized test environment with a region/zone that actually supports the resources:

~~~bash
terraform init
terraform fmt -check
terraform validate
terraform plan -var="region=<appropriate-region>" -var="zone_id=<appropriate-zone>"
# Carefully review plan, permissions, quotas, and costs before executing:
terraform apply -var="region=<appropriate-region>" -var="zone_id=<appropriate-zone>"
~~~

This example demonstrates dependency structure; it does not yet create ECS/RDS or Security Group rules. In real projects, **pin tested provider versions**, manage credentials securely, choose a state backend with access control and concurrency locking (if supported), review plans, and avoid placing secrets in unprotected code/state.

**Implicit dependencies** arise when one resource references an attribute of another. **Explicit dependencies** (such as Terraform's `depends_on` attribute) should be used only when a real ordering constraint exists that attribute references cannot express. Adding artificial dependencies slows deployments, complicates maintenance, and does not solve application-level readiness such as RDS accepting connections.

### 6.1. Mismatch Between IaC State and Live State

- IaC state stores the mapping between configuration and managed resources. If someone edits a Security Group directly in the Console, **configuration drift** can occur.
- Run plan/refresh periodically to detect drift; check ActionTrail logs or Cloud Config to identify the change and actor.
- Never arbitrarily delete/recreate state to "fix" errors; instead check whether the real resource exists and import or adjust configuration appropriately.
- When changing an attribute that forces resource replacement, prepare a plan to create the new resource, back up/sync, shift traffic, and finally decommission the old resource.

## 7. Designing Lifecycle for a Multi-Service System

Take a requirement: an API service stores orders in RDS and product images in OSS, fronted by a load balancer. A sound sequence can be:

1. **Design:** select region, target zones, VPC and per-vSwitch CIDRs; define how ECS/ALB connect, RDS access ports, object storage model, RPO/RTO targets, and budget.
2. **Establish permissions and identification:** configure least-privilege RAM roles/policies for users and workloads; standardize tags such as environment, application, owner, cost-center on supported resources; organize via Resource Groups.
3. **Create network foundation:** VPC, vSwitches in target zones, Security Groups, ingress/egress rules, and needed routes.
4. **Create data tier:** RDS, accounts/schemas, and backup mechanisms; OSS bucket with private access policies, encryption, and versioning/lifecycle when appropriate.
5. **Create compute tier:** ECS, disks, startup configuration, and service permissions; inject secrets via an appropriate secrets manager rather than hardcoding in images or repositories.
6. **Connect and open traffic:** deploy the app, test RDS/OSS access, create/configure ALB and register backends, verify health checks, then switch DNS/traffic.
7. **Operate:** collect metrics and logs, set alerts, verify backup restorability, monitor quotas and costs.
8. **Controlled changes:** deploy a new version or add capacity, test, shift traffic gradually, watch errors, and roll back if needed.
9. **Decommission:** block writes/drain users, back up data, detach links, release dedicated resources while keeping shared resources; verify billing and inventory.

Distinguish **resource creation order** from **service activation order**. You can pre-create an ALB with no backends to prepare infrastructure, yet never route listener traffic until backends pass health checks.

## 8. Safe Resource Teardown: Practical Scenario

Suppose a lab environment has one ECS, one RDS, one OSS bucket, one ALB, and a VPC network. The team has finished the exercise and wants to avoid ongoing charges.

**Step 1 — Inventory:** collect IDs, regions, Resource Groups, tags, owners, dependent resources, and billing terms. Verify whether any bucket, VPC, key, or log store is shared with another environment.

**Step 2 — Stop usage:** stop accepting new requests, deregister backends from the load balancer after draining active connections, and disable cron/event triggers that could keep writing to RDS/OSS. Handle any DNS or external systems pointing to the service.

**Step 3 — Preserve data:** confirm RDS backups and restorability; save ECS snapshots/images or export disk data worth keeping; decide retention periods for objects, versions, logs, and backups. Backups must be stored independently of resources about to be released when needed.

**Step 4 — Detach and release:** detach backends, disks/EIPs/ENIs, and related associations per service capability; release ECS/RDS and load balancer configs once certain no users remain. Record retained resources: EIPs, snapshots, standalone disks, backups, logs.

**Step 5 — Clean up storage:** when data is genuinely no longer needed, delete OSS objects along with existing versions/multipart upload parts, then delete the bucket. OSS forbids deleting non-empty buckets. Bucket deletion can be irreversible; verify dependent applications and the bucket name beforehand.

**Step 6 — Clean up networking:** release any remaining resources occupying vSwitches, detach routes/network ACLs/shares as appropriate, and delete vSwitches, Security Groups, and finally the VPC. Before deleting the VPC, detach connections to other network services if present.

**Step 7 — Verify:** re-inventory across regions, verify retained data/snapshots/logs per decisions, inspect remaining accruing charges, and review change events in ActionTrail. Document released resources and exceptions to monitor.

Common misconceptions:

| Assumed | Reality to Verify |
|---|---|
| Stopped ECS incurs no charges | Several components may still incur charges depending on billing method and stop mode |
| Releasing ECS cleans up everything | Standalone disks, EIPs, snapshots, or log sources may remain |
| Deleting a bucket is like deleting a folder | Bucket must be empty, including object versions/multipart parts; action can be irreversible |
| Deleting the app lets you delete the VPC | vSwitches, ENIs, routes, network connections, and other resources can still block it |
| Deleting a resource group deletes resources inside | Resource Group is a management grouping; move or handle remaining resources before deleting |

## 9. Troubleshooting from a Dependency Perspective

| Symptom | Causes to Check | Ordered Resolution |
|---|---|---|
| Cannot create ECS | Incompatible zone/instance type, missing vSwitch/SG, quota, permissions | Confirm region/zone, read API error, check quotas and permissions, adjust before retrying |
| ECS Running but API unhealthy | App not ready yet, RDS/OSS unreachable, wrong rule/route/secret | Check app health/logs, DNS and network paths, access permissions, connection config |
| Cannot delete vSwitch/VPC | Resources or associations are still using it | List dependent resources, detach properly, verify, then delete in reverse order |
| Cannot delete OSS bucket | Objects, versions, delete markers, multipart uploads, or related items remain | Inventory, back up if needed, purge all components, retry deletion |
| IaC plans resource replacement | Immutable attribute changed or drift | Review plan and data impact; prepare transition plan before applying |
| Costs keep rising after teardown | EIPs, disks, snapshots, backups, log storage, or shared services still billing | Reconcile billing by service/region/tag; assign owner and decide keep vs. delete |
| Unexpected change with unclear actor | Out-of-band change outside IaC or missing audit trail | Inspect ActionTrail and Cloud Config configuration/relationship history if supported |

A sound troubleshooting workflow prioritizes: **verify ID and region → classify error and dependencies → assess data impact → fix root condition → retry → re-read state**. Never resolve a dependency deletion error by blindly force-deleting unassessed data.

## 10. Observability, Security, and Cost Across the Lifecycle

**Inventory:** use Resource Center/Resource Management and service resource pages to review resource IDs, types, regions, tags, Resource Groups, and owners. Cloud Config can display configurations and relationships for **supported resource types**, track change history, and evaluate compliance.

**Auditing:** ActionTrail records management operations via Console, API, and developer tools; useful when determining who created, modified, or deleted a resource and when. For long-term retention or data event capture, configure an appropriate trail rather than relying solely on default query history.

**Monitoring:** use CloudMonitor, application logs, health checks, and budget/quota alerts. Track resource consumption, connection error counts, and application serving health. A Running resource does not prove users are succeeding.

**Authorization:** avoid using account-admin privileges for daily operations; restrict create/delete actions and data access via RAM roles/policies. For production, enforce change control on stateful resources and enable deletion protection where supported by the service.

**Cost:** apply tags where supported; track costs by service, region, and lifecycle stage. Specifically account for **stopped** resources, **detached yet existing** resources, backups and related storage, as well as data transfer fees. Data retention decisions must specify **duration and accountable owner**.

## 11. Hands-On Exercise: Build and Tear Down a Small Network Graph

**Context:** A test environment creates one VPC, one vSwitch, and one Security Group; do not create ECS/RDS yet to avoid unnecessary compute fees. Execute on an account with appropriate permissions and verify costs/quotas for the selected region.

**Task A — Design**

1. Choose a region and zone supporting vSwitch creation. Plan VPC CIDR `10.20.0.0/16` and vSwitch CIDR `10.20.1.0/24`; confirm no overlap with networks planned for connection.
2. Draw the three nodes: VPC, vSwitch, Security Group. Mark mandatory dependency arrows and note the ID reference fields.
3. Predict what happens if you delete the VPC before the vSwitch.

**Task B — Deploy and Observe**

1. Create the Terraform configuration from Section 6, supply region/zone, and inspect the plan; apply only after understanding the changes and confirming permissions.
2. Record the VPC, vSwitch, and Security Group IDs in the test environment. Read their state via Console/API and cross-check with the IaC state.
3. If the lab uses Cloud Config/ActionTrail, locate the corresponding resource configs and creation events; note actual tracking scope limitations.

**Task C — Teardown**

1. Run Terraform plan in destroy mode to preview proposed deletions and relationships among objects.
2. Verify no new resources were manually attached to the VPC/vSwitch; then execute destroy following approved test procedures.
3. Re-inspect resources in the Console and check costs after teardown. Never delete shared resources or data outside the exercise scope.

~~~bash
terraform plan -destroy -var="region=<appropriate-region>" -var="zone_id=<appropriate-zone>"
# Run only after verifying teardown targets:
terraform destroy -var="region=<appropriate-region>" -var="zone_id=<appropriate-zone>"
~~~

**Completion criteria:** able to explain why both vSwitch and Security Group depend on VPC; verify creation in the right region/zone; state teardown order; re-read state after deletion and identify any leftover resources.

### Paper Extension Exercise

If adding an ECS running an API, an RDS instance, and an OSS bucket, build a table for each object listing: expected ID, region/zone, pre-creation prerequisites, runtime dependencies, data to protect, teardown steps, and resources that might continue billing. Then describe a zero-order-loss procedure to replace the old ECS with a new ECS, including health checks, traffic shifting, rollback, and RDS backups.

## 12. Self-Check Questions

1. Why does a successful ECS create API call not prove the application is ready to receive traffic?
2. In the VPC → vSwitch → ECS chain, how do creation order and deletion order differ? When are extra steps needed before deleting ECS?
3. Why is RDS typically a runtime dependency of an API yet not necessarily a creation dependency of ECS?
4. Why can a Stopped or Released ECS instance still be associated with ongoing costs?
5. How does Terraform know the creation order of VPC and vSwitch in the example? When is `depends_on` actually needed?
6. Why must a shared OSS bucket not be deleted merely because one service stopped?
7. When a resource is modified outside IaC, which sources help identify the change and the actor?
8. What must be verified to conclude a test environment has truly been decommissioned?

**Brief answer hints:** (1) must wait for stable state, verify config and health; (2) create VPC first; delete ECS/dependencies before vSwitch then VPC, and protect data first; (3) application connectivity dependencies do not necessarily constrain provisioning APIs; (4) depends on billing mode and retained resources; (5) ID references create implicit dependencies, `depends_on` is for constraints references cannot express; (6) other apps, data, and owners remain; (7) plan/state, ActionTrail, Cloud Config when supported; (8) regional inventory, retained data, and billing reconciliation.

## 13. Official Reference Documentation

- [Alibaba Cloud VPCs and vSwitches](https://www.alibabacloud.com/help/en/vpc/vpc-and-vswitch) — region/zone scope, creating and deleting networks, Terraform examples.
- [ECS instance overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-52) — instance lifecycle and states.
- [Release an ECS instance](https://www.alibabacloud.com/help/en/ecs/user-guide/release-an-instance) and [Stop an ECS instance](https://www.alibabacloud.com/help/en/ecs/user-guide/stop-an-instance) — stop/release differences and cost/data notes.
- [Release a cloud disk](https://www.alibabacloud.com/help/en/ecs/user-guide/release-a-disk) — disk retention/deletion mechanics.
- [Delete OSS buckets](https://www.alibabacloud.com/help/en/oss/user-guide/delete-buckets) and [OSS lifecycle overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-54/) — bucket deletion and object lifecycle.
- [Terraform Alibaba Cloud provider](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs) — resources, parameters, provider versions.
- [Cloud Config configuration timeline](https://www.alibabacloud.com/help/en/cloud-config/latest/view-the-configuration-timeline-of-a-resource) and [ActionTrail overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail) — tracking configuration/relationship changes and management actions.
- [Delete a resource group](https://www.alibabacloud.com/help/en/resource-management/resource-group/user-guide/delete-a-resource-group) — Resource Group deletion conditions.

Examples in this lesson are for learning methodology. Before practicing in a live environment, always verify documentation, service availability in the chosen region, data impact, and costs at deployment time.
