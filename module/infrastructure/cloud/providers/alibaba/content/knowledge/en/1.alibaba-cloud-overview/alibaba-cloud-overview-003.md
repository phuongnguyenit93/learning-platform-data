# Regions, Availability Zones, and Resource Scope on Alibaba Cloud

In the **CLOUD_PROVIDERS_ALIBABA** learning path, learners will build and operate applications on Alibaba Cloud using services such as VPC, ECS, OSS, databases, containers, and serverless. Before creating resources or deploying a system, three questions must be answered: **Where are the resources located? What scope of failure can affect them? Which resources can connect or be shared?** Regions, Availability Zones, and resource scope form the foundation for answering these questions.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **Region** (deployment area) and **Availability Zone / Zone** by geographic location and fault domain.
- Classify resources by **global**, **Regional**, or **Zonal** scope instead of assuming every service follows the same rule.
- Explain why a VPC can contain multiple vSwitches across different Zones, whereas an ECS instance and standard disks are bound to a specific Zone.
- Draft initial single-Zone, multi-Zone, and multi-Region designs based on latency, availability, disaster recovery, and cost requirements.
- Verify Region/Zone details before creating services, configuring networking, or planning data migration.

## 2. What Are Regions and Availability Zones?

### 2.1. Region: Regional Geographic Location

A **Region** is a geographic area where Alibaba Cloud provides compute resources and services. Each Region has a **Region ID** used in APIs, SDKs, and infrastructure-as-code tools, such as `cn-hangzhou` (China — Hangzhou) or `ap-southeast-1` (Singapore).

Choosing a Region directly affects:

1. **Latency to users**: proximity to users often reduces latency, though actual results also depend on network routes and ISPs.
2. **Data storage location**: data residency regulations, contracts, and compliance requirements must be considered from the start.
3. **Service availability**: not every product, ECS instance family, or feature is available in every Region.
4. **Internal connectivity**: resources in different Regions are not automatically in the same private network.
5. **Cost**: resource pricing, bandwidth, data transfer, and cross-region services can vary by Region.

For most resources where a Region is selected at creation time, there is no simple in-place operation to change the Region attribute. Moving to another Region typically requires **creating target resources, copying/syncing data, updating configurations, and switching traffic**. Specific approaches depend on the service.

### 2.2. Availability Zone: Fault Domain Inside a Region

An **Availability Zone** (commonly written **AZ**, and also called **Zone** in Alibaba Cloud documentation) is an infrastructure area with independent power and networking within a Region. A Region can have multiple Zones, each with its own Zone ID; the number of Zones and supported features must be checked per Region and per product.

Zones within the same Region are connected by a low-latency internal network. However, they are designed as **isolated fault domains**: a localized infrastructure failure in one Zone does not necessarily affect another Zone. Therefore, placing two application replicas in two different Zones reduces single-point-of-failure risk.

**Important limitation:** multi-Zone deployment is not equivalent to multi-Region deployment. If an incident affects an entire Region, components placed across Zones within that Region can still go down.

```mermaid
flowchart TB
    Account["Alibaba Cloud Account"]
    Account --> R1["Region R1"]
    Account --> R2["Region R2"]
    R1 --> A1["Zone A"]
    R1 --> B1["Zone B"]
    R2 --> A2["Zone A"]
    R2 --> B2["Zone B"]
    A1 --> ECS1["App ECS 1"]
    B1 --> ECS2["App ECS 2"]
    A2 --> ECS3["Standby ECS"]
    classDef zone fill:#edf4ff,stroke:#5980b9,color:#172333
    class A1,B1,A2,B2 zone
```

The diagram above illustrates **location relationships only**. An ECS instance in Region R2 does not automatically receive source code, data, configuration, or traffic from Region R1; synchronization and failover mechanisms must be designed separately.

### 2.3. Quick Comparison

| Criterion | Region | Availability Zone |
| --- | --- | --- |
| Meaning | Geographic scope for deploying services | Infrastructure and fault domain inside a Region |
| Relationship | One Region can contain multiple Zones | Each Zone belongs to a specific Region |
| Selection objective | Proximity to users, compliance, service catalog, cost | Risk distribution, machine/disk placement, and intra-region latency |
| Connectivity | Two Regions require appropriate network configuration to use private networking | Multiple Zones in the same VPC can communicate privately, subject to network rules |
| Fault tolerance | Requires at least one other Region for Region-wide outage recovery | Multiple Zones reduce the impact of a single-Zone failure |

## 3. Resource Scope: Global, Regional, and Zonal

**Resource scope** indicates the level at which a resource is created, managed, routed, or used. This is a property of **each service and each resource type**; do not infer it solely from the service name.

- **Global**: administrative objects effective across Regions according to product rules, such as RAM identities and policies. “Global” does not mean every resource authorized by RAM also becomes global.
- **Regional**: resources bound to a single Region; when operating in the console/API you usually must select the exact Region. Examples include VPCs, security groups, or OSS buckets.
- **Zonal**: resources located in a specific Zone. Examples include ECS instances, vSwitches, and standard block disks.

### 3.1. Scope Map of Common Resources

| Service / Resource | Primary Scope | Practical Implication |
| --- | --- | --- |
| **RAM**: users, roles, policies | Global | Identities and policies can grant access to services across Regions; specific permissions must still match ARNs, actions, and policy conditions. |
| **VPC** | Region | One VPC contains vSwitches across multiple Zones **of the same Region**; the VPC itself cannot span to another Region. |
| **vSwitch** (subnet inside VPC) | Zone | Each vSwitch belongs to exactly one Zone; to deploy ECS in another Zone, select/create a vSwitch in that Zone. |
| **ECS instance** | Zone | The VM is placed in the chosen Zone; available instance types and capacity may differ across Zones. |
| **Standard Cloud Disk / EBS** | Zone | Disks and the attached ECS must be Zone-compatible; you cannot casually attach a Zone A disk directly to an ECS in Zone B. |
| **Security group** | Region and VPC | Can be applied to eligible ECS instances in the same VPC/Region, even across Zones; cannot be used directly across Regions. |
| **Custom ECS image** | Region | To use in another Region, copy the image to the target Region using ECS mechanisms. |
| **ECS Snapshot** | Region | Snapshots are Regional; cross-Region backup or restore requires checking the corresponding replication feature/mechanism. |
| **OSS bucket** | Region | The Region is selected upon bucket creation and cannot be changed directly; all objects in the bucket belong to the bucket's Region. OSS does not require users to select a Zone per object. |
| **ApsaraDB RDS instance** | Region; Zone-placed | Region is fixed at creation; the service/edition supports single-zone, multi-zone, or Zone migration options under specific conditions. |

> **Distinguishing placement from administrative scope:** a resource may be managed at the Region level while still deploying processing components across multiple Zones. For example, an RDS instance belongs to a Region; its multi-Zone configuration can place primary and standby nodes in different Zones. Do not conclude that every regional service is multi-Zone fault-tolerant by default.

### 3.2. Relationships Between VPC, vSwitch, ECS, and Security

Suppose an application runs in Region R1 with VPC `10.20.0.0/16`:

```text
Region R1
└── VPC app-vpc (10.20.0.0/16)                 [regional]
    ├── vSwitch app-a (10.20.1.0/24) — Zone A  [zonal]
    │   └── ECS app-1                           [zonal]
    ├── vSwitch app-b (10.20.2.0/24) — Zone B  [zonal]
    │   └── ECS app-2                           [zonal]
    └── Security group app-sg                  [regional, within VPC]

Region R2
└── VPC dr-vpc (non-overlapping CIDR)          [separate regional]
    └── vSwitch dr-a — Zone A                  [separate zonal]
```

`app-1` and `app-2` can communicate via private IP addresses if routes, security groups, network ACLs, and security rules allow it. **Being in the same Region does not mean automatic network reachability**: two separate VPCs still need a mechanism such as VPC Peering Connection or Cloud Enterprise Network (CEN), depending on the model. Cross-Region connectivity also requires proper network setup; never assume a private link exists simply because resources share an account.

Regarding permissions, **RAM** controls which user or service can call APIs; **security groups** and other network components control traffic to/from ECS. The two layers solve different problems and both must be configured.

### 3.3. Easy-to-Mistake Case: OSS and Same-Region Connectivity

OSS buckets are Regional and accessed via an **endpoint**. For example, in Region `cn-hangzhou`:

- Internet endpoint: `oss-cn-hangzhou.aliyuncs.com`.
- Internal endpoint: `oss-cn-hangzhou-internal.aliyuncs.com`.

If the ECS instance and bucket are in the **same Region**, using the appropriate internal endpoint typically routes communication over Alibaba Cloud's internal network rather than the public Internet; check actual pricing tables and DNS configuration. A bucket in another Region will not magically become local to the ECS simply by changing the endpoint address.

When objects need to be replicated to a second Region, **OSS Cross-Region Replication (CRR)** can be configured between two buckets. CRR is an **asynchronous** replication mechanism with lag and limitations; it cannot be treated as instantaneous synchronization, nor does it automatically replace backup/restore and application recovery plans. Bucket-level configurations such as bucket policies or lifecycle rules must be evaluated separately because CRR does not synchronize every setting.

## 4. Where to Place Resources for Speed and Fault Tolerance?

### 4.1. Single Zone: Simple, Yet Concentrates Failure Risk

In a learning or testing environment, placing an ECS, vSwitch, and database in one Zone minimizes the number of components to configure. In return, a failure in that Zone can take down the entire application. Creating multiple ECS instances **in the same Zone** still does not eliminate Zone-level risk.

### 4.2. Multiple Zones in One Region: Baseline for High-Availability Applications

A web application design may include:

```mermaid
flowchart TB
    Client["Users"] --> LB["Multi-Zone Load Balancer"]
    subgraph REG["Region R1 — One VPC"]
      subgraph AZA["Zone A"]
        A["vSwitch A + ECS app-1"]
        DB1["RDS: primary node (illustrative)"]
      end
      subgraph AZB["Zone B"]
        B["vSwitch B + ECS app-2"]
        DB2["RDS: standby node (illustrative)"]
      end
      DB1 -. "Replication per RDS configuration" .-> DB2
    end
    LB --> A
    LB --> B
    A --> DB1
    B --> DB1
```

**Conditions for an architecture to truly tolerate faults:**

1. The application has at least two independently operating instances; session state is not kept solely in one instance's memory, or a shared session storage solution is used.
2. The load balancer must be deployed and configured for the exact product's multi-zone capability, with health checks configured to stop sending requests to unhealthy instances.
3. The database must have genuine HA/multi-zone support; **two ECS instances in different Zones do not automatically make a single-zone RDS fault-tolerant**.
4. Other dependencies such as caches, message queues, NAT, application config, secrets, and monitoring must also be evaluated against their fault domains.
5. Failover and data recovery must be tested, rather than merely checking the `Running` status in the console.

### 4.3. Multiple Regions: Broad Geographic Coverage or Major Disaster Recovery

When the goal is recovering from a Region-wide outage or meeting multi-region data storage requirements, a **multi-region** approach is needed: a primary region handles everyday traffic, while a secondary region provides recovery capacity or runs concurrently.

| Architecture | Tolerates Single-Instance Failure | Tolerates Single-Zone Failure | Tolerates Region-Wide Failure | Cost / Operations |
| --- | --- | --- | --- | --- |
| Single instance, single Zone | No | No | No | Lowest, simplest |
| Multiple instances, single Zone | Possibly, with load balancing | No | No | Increases with instance count |
| Multiple Zones, single Region | Yes, if distributed properly | Possibly, if **all critical dependencies** have HA | No | Higher, requires failover mechanisms |
| Multiple Regions | Yes | Yes | Possibly, **if** data, routing, and region-switch procedures are designed/tested | Significantly higher and more complex |

Concepts to define before choosing a model:

- **RTO (Recovery Time Objective)**: maximum acceptable downtime during recovery.
- **RPO (Recovery Point Objective)**: maximum amount of data that can be lost, expressed as the time interval between the last retained data and the time of the incident.
- **Failover**: switching processing to another instance, Zone, or Region. Automation level depends on the specific service and application configuration.

For example, a **near-zero RPO** requirement cannot be guaranteed solely by asynchronous OSS CRR; data consistency mechanisms, backup frequency, and replication lag must be evaluated. Likewise, having a standby Region does not ensure a **short RTO** if DNS, configurations, data, and traffic-switching steps have not been prepared.

## 5. How to Choose Regions and Zones for Real-World Needs

Suppose an e-commerce platform serves customers in Vietnam and Southeast Asian countries, using ECS, OSS, and RDS. The deployment team is evaluating Regions close to users and then choosing Zones for production.

| Step | What to Verify | Decision or Output |
| --- | --- | --- |
| 1. Identify users | Where are users located? Are there requirements for data to remain in a specific country/region? | List of candidate Regions after checking legal and data requirements. |
| 2. Check services | Does the Region offer the required ECS types, RDS engines/versions, OSS features, ALB, and other needed services? | Eliminate Regions that do not meet feature needs. |
| 3. Measure connectivity | Actual latency from user locations, partner systems, and data sources; network paths between components. | Primary Region with acceptable latency based on measured data. |
| 4. Map networking | VPC CIDR, per-Zone vSwitch CIDRs, partner connections, and existing VPCs. | Non-overlapping IP ranges; peering/CEN plan if needed. |
| 5. Inspect Zones | Are there at least two Zones supporting the planned ECS type and RDS configuration? Sufficient capacity and quotas? | Select Zones A/B based on actual availability. |
| 6. Define fault tolerance | Internal SLA/SLO, RTO, RPO, data placement, and dependencies. | Justified selection of single-zone, multi-zone, or multi-region. |
| 7. Estimate costs | Pricing per Region, replica counts, inter-zone/inter-region traffic, Internet egress, backups. | Budget forecast before creating billable resources. |

Do not pick a Zone merely because of its alphabetical letter. Check **ECS instance type inventory**, **Zones actually supported by RDS and load balancers**, and the `zone_id` list from the API/console. Planning must also account for quotas and availability changing over time.

## 6. Hands-On: Provisioning a Two-Zone VPC Skeleton with Terraform

The exercise below creates only the **base network layout**: one VPC in one Region and two vSwitches in two Zones. No ECS/RDS/ALB is deployed yet, so application HA cannot be concluded. The example uses the Alibaba Cloud Terraform Provider; the executing account needs appropriate permissions and secure authentication configured via environment variables or a provider-supported mechanism.

```hcl
terraform {
  required_providers {
    alicloud = {
      source  = "aliyun/alicloud"
      version = "~> 1.0"
    }
  }
}

variable "region" {
  type    = string
  default = "ap-southeast-1" # Example: Singapore; verify before running.
}

provider "alicloud" {
  region = var.region
}

# List Zones where a vSwitch can be created in the selected Region.
data "alicloud_zones" "available" {
  available_resource_creation = "VSwitch"
}

resource "alicloud_vpc" "app" {
  vpc_name   = "learning-app-vpc"
  cidr_block = "10.20.0.0/16"
}

# Prerequisite: the Region must return at least 2 suitable Zones.
resource "alicloud_vswitch" "app_a" {
  vpc_id     = alicloud_vpc.app.id
  zone_id    = data.alicloud_zones.available.zones[0].id
  cidr_block = "10.20.1.0/24"
  vswitch_name = "learning-app-a"
}

resource "alicloud_vswitch" "app_b" {
  vpc_id     = alicloud_vpc.app.id
  zone_id    = data.alicloud_zones.available.zones[1].id
  cidr_block = "10.20.2.0/24"
  vswitch_name = "learning-app-b"
}

output "region_id" {
  value = var.region
}

output "selected_zones" {
  value = [
    alicloud_vswitch.app_a.zone_id,
    alicloud_vswitch.app_b.zone_id
  ]
}
```

**Meaning of the example:** `alicloud_vpc.app` is a Regional resource; the two `alicloud_vswitch` resources share the same `vpc_id` but have two different `zone_id` values. Each subnet CIDR (`10.20.1.0/24`, `10.20.2.0/24`) falls inside the VPC CIDR and does not overlap.

Execute in a controlled manner in a lab environment:

1. Check Region, Zones, permissions, and Terraform Provider configuration. Look up Zones supporting the planned ECS/RDS types, because the data source above only filters for **vSwitch** creation capability.
2. Save the configuration as `main.tf`, run `terraform init` then `terraform plan`; verify the planned resources and Region before applying.
3. Only after checking budget and account scope, run `terraform apply`. Verify that the VPC appears in the right Region and the two vSwitches reside in two different Zones.
4. Record `region_id`, `selected_zones`, `vpc_id`, and CIDRs. If continuing the lab, deploy two ECS instances into the two vSwitches; check private IPs, security groups, and network paths using appropriate tests.
5. When wrapping up the temporary environment, run `terraform plan -destroy` to inspect and `terraform destroy` once certain there is no data/resources that need to be retained.

> **Example limitation:** indexing `zones[0]` and `zones[1]` assumes at least two Zones exist and the returned list is suitable at runtime. For production, confirm each Zone by instance type, availability, and HA requirements; do not treat list order as a fixed architectural guarantee.

## 7. Common Mistakes and How to Fix Them

| Misconception | Correct Understanding |
| --- | --- |
| “In the same account, an ECS in Region A can reach the private IP of an ECS in Region B.” | An account is an administrative boundary; cross-Region network connectivity requires proper routing/connectivity and access controls. |
| “Two ECS instances in the same Region already provide HA.” | If in the same Zone, a Zone outage can still take down both; if in different Zones, shared dependencies can still be single points of failure. |
| “A VPC spans multiple Zones, so a vSwitch also spans multiple Zones.” | A VPC is Regional, but **each vSwitch resides in a single Zone**. |
| “ECS, RDS, or OSS can be moved to another Region by editing the Region field.” | Usually requires service-specific migration/replication/restore procedures; an OSS bucket cannot change its Region directly. |
| “RDS is Regional, so it is multi-Zone fault-tolerant by default.” | Multi-zone capability depends on edition, deployment configuration, and Region; you must select and verify the appropriate HA mode. |
| “A granting RAM policy means the network is reachable.” | RAM allows or denies API actions; application connectivity still depends on VPC, routes, security groups, and allowlists. |
| “OSS data replicated via CRR appears immediately in the backup Region.” | CRR is asynchronous; replication lag, sync scope, and how to switch the system to the secondary Region must be defined. |
| “Using the Internet endpoint and the internal endpoint have the same cost/path.” | Network path, stability, and billing differ; ECS/OSS in the same Region should consider the internal endpoint and check current pricing docs. |

## 8. Scenario Exercise and Completion Criteria

**Context:** An API system has two ECS instances handling requests, one RDS MySQL instance, and one OSS bucket storing uploaded files. The customer wants the system to keep operating when **one Zone** goes down, while also needing a plan to expand to a second Region as the business grows.

Propose a diagram including Region, VPC, at least two vSwitches, ECS, load balancing, RDS, and OSS. Then clearly describe:

1. What is the scope of each resource? Identify which components must be in the same Region or same Zone to operate as proposed.
2. How do requests travel from users to ECS in Zone A/B? What mechanism stops sending requests to an unhealthy ECS?
3. What HA/multi-zone modes does RDS offer in the planned Region? If only single-zone RDS is used, where is the remaining single point of failure?
4. In which Region is the OSS bucket located, which endpoint does ECS use, and how will data be replicated to another Region?
5. If the entire primary Region experiences an outage, what steps must be taken to redirect requests, restore data, and verify the system is operational again?

**Meets requirements when:** the diagram properly distinguishes Region/Zone scopes, does not use a vSwitch spanning Zones, identifies all single points of failure, defines at least one failover approach, and states the RTO/RPO to be tested. A diagram with two ECS instances in different Zones is **not enough** if the database or access layer still depends on a single Zone.

## 9. Takeaways to Apply in Later Lessons

**Region determines geographic location and major service boundaries; Zone determines infrastructure placement and a fault domain within a Region; scope determines where a resource can be created, managed, and used.** When building on Alibaba Cloud with ECS, VPC, OSS, RDS, and container/serverless services, identify every resource's scope before writing IaC or designing HA. Verifying actual product support and testing recovery are essential before concluding that an architecture meets reliability requirements.

### Official Reference Documentation

- [Alibaba Cloud — Regions and zones (selection guide)](https://www.alibabacloud.com/help/en/cloud-migration-guide-for-beginners/latest/regions-and-zones)
- [ECS — Regions and zones](https://www.alibabacloud.com/help/en/ecs/user-guide/regions-and-zones)
- [ECS — Resource locations](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-47)
- [VPC — VPCs and vSwitches](https://www.alibabacloud.com/help/en/vpc/vpc-and-vswitch)
- [RDS — FAQ about regions and zones](https://www.alibabacloud.com/help/en/rds/support/faq-about-regions-and-zones)
- [OSS — Regions and endpoints](https://www.alibabacloud.com/help/en/oss/user-guide/regions-and-endpoints)
- [OSS — Cross-region replication overview](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/)
- [RAM — Resilience in RAM](https://www.alibabacloud.com/help/en/ram/support/resilience-in-ram)
