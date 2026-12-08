# ECS Architecture and Instance Lifecycle on Alibaba Cloud

**Elastic Compute Service (ECS)** provides virtual servers with CPU, memory, operating system, disks, and network interfaces for deploying applications on Alibaba Cloud. An ECS instance can run a Spring Boot API, a web server, background jobs, operational tools, or software requiring operating system control. However, creating a virtual machine is only the first step: operators must also understand which resources compose it, how its state transitions, what happens to data when it is stopped or deleted, and when charges continue to accrue.

This lesson belongs to the **ECS Virtual Machines** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Knowledge of instances, RAM, VPC, EIP, OSS, RDS, containers, serverless, monitoring, and cost connects together into a secure, scalable application architecture. The exercises use the **orders-api** service scenario in the Singapore region.

> **Scope:** This lesson describes ECS and lifecycle behaviors published in Alibaba Cloud documentation up to November 2026. Console button names, features, instance families, availability, and billing mechanisms depend on the region, billing method, image, instance type, and actual configuration. The IDs, CIDRs, and application names in the examples are hypothetical data for learning purposes.

## 1. Learning Objectives

After this lesson, learners can:

1. Identify the four core components of an ECS instance: **instance type, image, storage, and network**.
2. Explain the relationship between **region/zone, VPC, vSwitch, ENI, security group, system disk, data disk, image**, and **instance ID**.
3. Distinguish ECS **lifecycle state** from **operating system health** and **application readiness**.
4. Describe the **Create → Start → Run → Stop/Restart → Start → Release** sequence, along with its impact on connections, IP addresses, data, and charges.
5. Distinguish **Stop Standard Mode**, **Stop Economical Mode**, **Release**, and the **Subscription, Pay-as-you-go, and Spot** billing models.
6. Design a secure initialization configuration, observe instances, and prepare backup, cloning, or replacement plans when failures occur.

## 2. Architecture of an ECS Instance

Alibaba Cloud describes the basic configuration of an ECS instance as consisting of **four components**:

| Component | Nature | Example for orders-api | Decisions to Make |
| --- | --- | --- | --- |
| **Instance type** | Compute resource and performance specification | 2 vCPU, 4 GiB RAM, appropriate instance family | CPU/memory, network bandwidth, PPS, disk IOPS, CPU architecture, region/zone limits |
| **Image** | Operating system and initialization data | Ubuntu LTS or Alibaba Cloud Linux | Operating system, CPU architecture, patches, agents, image license, trusted source |
| **Storage** | System disk and optional data disks | 40 GiB system disk; data disk if needed | Capacity, ESSD/cloud disk or local disk, IOPS/throughput, backup, encryption |
| **Network** | IP connectivity and inbound/outbound routing through VPC | VPC 10.40.0.0/16, vSwitch 10.40.1.0/24 | Region/zone, private IP, ENI, security group, EIP/public access, route |

Extended configurations such as **instance RAM role**, tags, resource group, key pair, cloud-init/user data, metadata access mode, and monitoring do not replace the four basic components, but they directly affect operability.

~~~mermaid
flowchart TB
    CP["Console / OpenAPI / Terraform (control plane)"]
    CP --> ECS["ECS instance: orders-api-01"]
    subgraph Location["Alibaba Cloud: Region ap-southeast-1"]
        subgraph AZ["Selected Availability Zone"]
            subgraph VPC["VPC: 10.40.0.0/16"]
                SW["vSwitch: 10.40.1.0/24"]
                ENI["Primary ENI + private IP"]
                SG["Security Group"]
                SW --- ENI
                SG -.-> ENI
                ENI --- ECS
            end
            IMG["Image: Linux/Windows"] --> SYS["System Disk"]
            SYS --> ECS
            DATA["Data Disk (if any)"] --> ECS
        end
        ROLE["Instance RAM Role + STS"]
        ROLE -. "API call permissions" .-> ECS
    end
    USER["Client / ALB"] -->|"Valid network path"| ENI
    ECS -->|"Private connection"| RDS["RDS / OSS internal endpoint"]
~~~

The diagram illustrates **logical relationships**: Alibaba Cloud manages the underlying infrastructure; the user administers the operating system, in-guest accounts, software, data, and application security configuration under the shared responsibility model.

### 2.1 Compute: Instance Family and Instance Type

An **instance family** groups specification types by performance target, such as general-purpose, compute-optimized, memory-optimized, GPU, burstable, or certain families with local storage. An **instance type** is a specific specification within a family.

Do not choose a type based solely on vCPU/RAM:

- **CPU:** x86/Arm architecture, performance level, ability to run binaries and images/containers.
- **Memory:** JVM heap, native memory, cache, database connection pool, and OS requirements.
- **Network:** baseline/burst bandwidth, packet forwarding rate (PPS), number of ENIs, connection limits.
- **Block storage:** number of supported disks, IOPS/throughput, and attachment limits per instance type.
- **Availability:** not every type is available for purchase in every zone; requesting an out-of-stock type can cause creation or startup to fail.
- **Billing:** the same vCPU/RAM capacity across different instance families and billing methods has different costs.

The Spring Boot example using 2 vCPU/4 GiB for learning is an **initial assumption**, which must be validated against CPU usage, heap, p95 latency, traffic, and scalability before production.

### 2.2 Image: Template for the System Disk

An **image** contains the operating system and data used for initialization. Common image categories include:

- **Public image:** Linux/Windows provided by Alibaba Cloud; use supported versions with security updates.
- **Custom image:** self-created from an ECS or imported for configuration consistency; secrets and residual accounts in the image must be controlled.
- **Shared image:** an image shared by another account; its source must be verified.
- **Marketplace image:** an image with prepackaged software; check licensing and costs.

When an instance is created, the image is deployed onto the **system disk** for booting. An image is not a program that automatically synchronizes all subsequent changes: when the OS is updated or the application is redeployed, an image version and configuration management strategy is required.

### 2.3 Storage: System Disk, Data Disk, and Local Disk

| Type | Function | Lifecycle / Risks |
| --- | --- | --- |
| **System disk (cloud disk)** | OS, boot configuration, and typically default data on the OS partition | Bound to the instance; retention/deletion policy upon release must be verified |
| **Data disk (cloud disk)** | Database files, job data, application directories requiring separate storage | Can be attached/detached under supported conditions; the **Release Disk with Instance** attribute determines whether it is kept or deleted upon release |
| **Local disk** | Physical storage close to the host, providing high performance/low latency for certain instance families | Dependent on the physical host; **do not treat as the sole data store**, and cloud disk snapshots cannot be taken directly for local disks |
| **Snapshot** | Point-in-time copy of cloud disk data | Used for backup/rollback; typically incurs separate storage fees and retention policies |
| **Custom image** | Template for recreating instances | Used for configuration standardization; does not replace transaction/application backups |

**Cloud disks use distributed storage with multiple replicas** to reduce the risk of hardware failure. This mechanism **does not replace backups** against accidental file deletion, ransomware, software writing corrupted data, or accidental disk release. ECS **does not automatically enable backups for every cloud disk**: an appropriate snapshot policy or backup solution must be configured.

### 2.4 Network: VPC, vSwitch, ENI, and Security Group

Each ECS instance in a VPC has a **primary elastic network interface (ENI)** with a private IP. A VPC is a logical network boundary within a **region**; a vSwitch belongs to **one availability zone**. An instance is placed in a vSwitch for internal connectivity, and a security group controls ingress/egress traffic.

- **Private IP:** used for communication such as ECS ↔ RDS, OSS internal endpoints, internal ALB, and resources within routed networks. Proper security group/ACL rules are still required.
- **System-assigned public IP:** can be assigned when public bandwidth is enabled. This address may change after stopping in Economical Mode.
- **Elastic IP Address (EIP):** a standalone public address resource that can be bound to an ECS in supported cases; typically retained independently when the ECS is stopped/deleted and billed separately.
- **Secondary ENI/private IP:** used only when supported by the instance type and use case; do not attach multiple ENIs by default to solve every HA requirement.
- **Security group:** a logical firewall controlling ports, protocols, and source/destination addresses. Having a public IP **does not mean** SSH/HTTP is allowed from the Internet.

**Region and zone are not decorative attributes.** An ECS belongs to a zone at creation time; RDS, vSwitch, cloud disk, or ENI may have zone constraints. A multi-zone model helps reduce certain failure domains but requires deploying multiple instances/entry points and handling data appropriately.

### 2.5 Operational Identity and Application Identity

Distinguish **two access layers**:

1. **Operators calling ECS OpenAPI/console:** controlled by RAM through users/roles and actions such as DescribeInstances, StartInstance, StopInstance, and DeleteInstance.
2. **Applications running *inside* ECS calling OSS/RDS or other OpenAPIs:** should use an **instance RAM role + STS temporary credentials**; do not hardcode long-term AccessKeys into images, configuration files, or initialization scripts.

An ECS instance can only have **one instance RAM role** attached at a time; that role can be granted the least-privilege permission policies required by the application. When using the instance metadata service, prefer **Security Hardening Mode** requiring a token (IMDSv2) and ensure the SDK/cloud-init supports it; this configuration helps reduce the risk of unauthorized metadata reading via SSRF.

## 3. How Does ECS Differ from Containers, Serverless, and Managed Databases?

| Service | What the Operator Must Manage | When to Use |
| --- | --- | --- |
| **ECS** | OS, runtime, patches, application, most agents, and in-guest data | Applications needing SSH/admin access, specialized software, custom configurations |
| **ACK (Kubernetes)** | Cluster/workloads, containers, node configuration depending on mode | Many containerized applications needing systematic scheduling and rollouts |
| **Function Compute** | Code/functions, event bindings, and resource configuration | Event-driven processing, short-lived or on-demand execution without direct VM administration |
| **ApsaraDB RDS/PolarDB** | Schema, data, queries, and user-managed policies | Databases needing managed engine/backup/HA operations according to the service tier |

**ECS is a server with its own state.** Placing multiple ECS instances built from the same image behind an ALB and Auto Scaling can increase availability, but a single ECS in the Running state does not constitute an HA architecture. If sessions or data are stored in one machine's RAM or local disk, replacing the instance can lose that state.

## 4. Planning Before Creating an Instance

Designing a typical instance requires finalizing the parameters in the following table:

| Decision | Lab Example | Pre-Creation Checks |
| --- | --- | --- |
| Account and region | Lab account; **ap-southeast-1** (Singapore) | RAM permissions, quotas, pricing, and data residency |
| Availability zone | A zone with valid instance type availability | vSwitch, instance inventory, disk/ENI constraints |
| Image | Ubuntu LTS public image | CPU architecture, security updates, image availability |
| Instance type | 2 vCPU/4 GiB (assumed) | JVM capacity, network/IOPS, hourly pricing |
| Network | VPC **10.40.0.0/16**, vSwitch **10.40.1.0/24** | Non-overlapping CIDR, routes, and security group permissions |
| Security group | SSH only from admin IP; 8080 only from ALB/lab source | Do not open 0.0.0.0/0 for SSH/RDP unless necessary |
| Disk | Cloud system disk, optional data disk | Capacity, encryption, mount, and release policy |
| Access | SSH key or Session Manager | Protect private key; do not store passwords in repositories |
| RAM role | **OrdersOssReadOnlyRole** | Grant only read permissions for the strictly required bucket/prefix |
| Metadata | Token-required if compatible | SDK/agent supports IMDSv2 |
| Tags | **environment=lab**, **project=orders**, **owner_team=platform** | Tagging standard for filtering cost and inventory |
| Billing | Pay-as-you-go for short labs | Quotas, spending limits, stop/release schedule |

A created ECS resource receives a system-assigned **InstanceId**, typically starting with **i-**. The user-defined **InstanceName** is only for identification. When calling management APIs, use the exact InstanceId and RegionId; do not guess the ID from the machine name.

## 5. Instance Lifecycle: What Does Each State Mean?

According to ECS documentation updated on **October 29, 2026**, **API-based** and **console-based** states may not map one-to-one. Certain expiration or lock warnings appear as separate states in the console while the API still returns **Running** or **Stopped**.

### 5.1 Common States

| Console State | API State | Transitional or Stable? | Operational Meaning |
| --- | --- | --- | --- |
| **Pending** | Pending | Transitional | Instance has been created in the control plane but is not ready to run |
| **Starting** | Starting | Transitional | Instance is initializing or powering back on |
| **Running** | Running | Stable | Compute is active; **OS/app health still needs verification** |
| **Stopping** | Stopping | Transitional | Shutting down or transitioning the instance to stopped state |
| **Stopped** | Stopped | Stable | Instance has stopped serving; can be restarted if eligible |
| **Expiring** | Running | Stable with warning | Subscription is about to expire while still running |
| **Expired** | Stopped | Stable with warning | Subscription expired or pay-as-you-go stopped due to overdue payment |
| **Locked** | Stopped | Stable with warning | Locked due to policy/security, requiring an unlock procedure |
| **To Be Released** | Stopped | Stable with warning | Subscription instance has a refund request or is awaiting release |

**Released/Deleted** means the resource has been removed from the manageable list; it is **not an existing Running/Stopped instance that can be started with StartInstance**. Historical or event records may remain for auditing; do not treat them as the ability to recover a released instance.

### 5.2 Basic Lifecycle Diagram

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Create / RunInstances
    Pending --> Starting: Startup
    Starting --> Running: Boot completed at ECS layer
    Running --> Stopping: StopInstance
    Stopping --> Stopped: Stop completed
    Stopped --> Starting: StartInstance
    Running --> Stopping: RebootInstance
    Stopping --> Starting: Reboot continues
    Running --> Released: Release / Delete
    Stopped --> Released: Release / Delete
    Released --> [*]
~~~

This diagram is **simplified** for learning. **Reboot** operations are documented as transitioning through **Stopping → Starting → Running**, while exact state transition details and release conditions depend on the API and billing method. A released resource cannot be recovered as the original instance.

### 5.3 Running vs. Healthy vs. Ready

~~~text
ECS Lifecycle Status = Running
    |
    v
Instance Health Status = OK?   <-- OS, host, network/storage indicators
    |
    v
App readiness = 200?           <-- Java runtime, DB, dependencies
    |
    v
ALB health check = healthy?    <-- Backend is receiving traffic properly
    |
    v
Synthetic transaction OK?      <-- Real users can complete work
~~~

Do not use **Running** as the sole indicator to add an instance to a load balancer. The API may return Running as soon as the cloud VM starts, while cloud-init is still installing packages, the Java process has not started yet, or the database is not reachable.

ECS has a **health status** separate from lifecycle: for example, **Initializing**, **Impaired**, **OK**, and **InsufficientData**. A Running instance with **Impaired** health may have OS, host, storage, or network issues. The application may also return HTTP 500 even when instance health is **OK**, so all layers must be monitored.

## 6. Instance Creation and Initialization Sequence

### 6.1 Procedure from Console or OpenAPI

1. Choose the **region, zone**, VPC/vSwitch, and verify instance type inventory/quota.
2. Choose the **billing method** and an appropriate instance type.
3. Choose the image, **system disk** size/type, and data disks if needed.
4. Assign the security group, network mode, EIP/public bandwidth if genuinely needed, SSH key, and RAM role.
5. Attach tags, choose the metadata security mode, configure user data/cloud-init, and review the cost estimate.
6. Create the instance; the system assigns an InstanceId and provisions the associated resources.
7. Monitor **Pending → Starting → Running** and then check **instance health + application**, not just status.
8. Access via **Session Manager/SSH/RDP** according to OS and network policy; update the operating system and verify initialization logs.

**RunInstances** (batch creation API) typically creates and **automatically starts** instances; **CreateInstance** may initially create an instance in the **Stopped** state and require a StartInstance call depending on the API/workflow. Creation through the console usually auto-starts as well. Creation operations are **asynchronous**: receiving an InstanceId in the API response does not mean the VM is already Running; you must poll the status with reasonable intervals, set a timeout, and handle creation failure events.

### 6.2 Boot Process Inside the VM

~~~mermaid
flowchart LR
    A["API accepts request"] --> B["Provision instance type, disk, ENI"]
    B --> C["Image on system disk"]
    C --> D["Firmware / kernel / OS boot"]
    D --> E["cloud-init / user data"]
    E --> F["systemd / service startup"]
    F --> G["Readiness, ALB health OK"]
~~~

These layers may complete at different times. For automation, check the **API lifecycle state**, then use a **dedicated health check** or configuration management tool to confirm the application is ready.

### 6.3 Cloud-init Example for an Ubuntu Lab

The following snippet is a **user data configuration example** using cloud-init syntax. The image must support cloud-init and have the apt package manager; in practice, repository access and egress policies must also be considered. Do not embed credentials.

~~~yaml
#cloud-config
package_update: true
packages:
  - nginx
runcmd:
  - [ systemctl, enable, --now, nginx ]
final_message: "nginx installation requested by cloud-init"
~~~

After the instance is Running, verify via console/SSH into the lab:

~~~bash
sudo systemctl status nginx --no-pager
curl -I http://127.0.0.1/
sudo cloud-init status --long
~~~

If Nginx is running locally but external clients cannot connect, check the security group, VPC routes, public ingress, and OS firewall; do not disable the firewall as a quick workaround. For a Spring Boot application, replace Nginx with installing Java, deploying the artifact, creating a systemd service, and checking **/actuator/health/readiness** according to the application's configuration mechanism.

## 7. Common Lifecycle Operations

| Operation | Appropriate Prior State | Expected State Transition | Impacts to Note |
| --- | --- | --- | --- |
| **CreateInstance / RunInstances** | No instance yet | Pending → Starting → Running, or Pending/Stopped depending on API | Creates VM, disk, ENI; billed according to billing method |
| **StartInstance** | Stopped, or a state eligible for reactivation | Starting → Running | Starts OS/app; system-assigned public IP may change after Economical Mode |
| **StopInstance** | Running | Stopping → Stopped | Interrupts service; Standard/Economical differ in resource retention and charges |
| **RebootInstance** | Running | Stopping → Starting → Running | Stops then restarts OS; may interrupt connections |
| **Change instance type** | Depends on type/billing conditions; usually requires stopping | Stopped → configuration operation → Starting | Must check compatibility, stock, and new pricing |
| **Reset password / Reinitialize disk** | Depends on task | May require restart/stop | Understand impact on users, OS, and data; reinitialize can wipe OS data |
| **Release / DeleteInstance** | Subject to billing conditions and release protection | Resource no longer exists | Old instance cannot be recovered; disks/EIP may be kept or deleted depending on attributes |

### 7.1 Control-Plane Restart vs. Guest OS Reboot

- **RebootInstance** via the ECS console/API is an instance management operation; appropriate when applying infrastructure/configuration changes that require a restart at the ECS layer.
- **sudo reboot** inside Linux only restarts the OS; certain changes such as instance type or related ECS-layer configurations may require an **ECS console/API restart**.
- **Force reboot/force stop** is equivalent to a power outage for the guest: data not yet flushed to disk can be lost, and the filesystem/database risks corruption.

Before restarting production, put the ALB backend into drain/quiesce state if applicable, complete in-flight requests, back up as needed, and verify that services auto-start after reboot. In a multi-instance group, update sequentially to preserve serving capacity.

### 7.2 Stop Standard Mode

In **Standard Mode**, compute resources and network resources are **retained** when stopped. The instance typically starts faster and avoids the risk of re-requesting vCPU/RAM caused by releasing resources in Economical Mode.

**Charges may still continue:**

- Subscription: paid subscription fees are not refunded simply because of Stop.
- Pay-as-you-go Standard Mode: compute/instance type fees and attached resources continue until release or switching to a valid alternative.
- Cloud disks, EIPs, snapshots, and related services may continue incurring fees according to their own configurations.

Standard Mode is better suited when **fast restart** is needed, keeping existing resources and maintaining capacity planning in lab/production.

### 7.3 Stop Economical Mode

**Economical Mode** (formerly called *No Fees for Stopped Instances*) is supported for **eligible pay-as-you-go/spot instances**, inside a **VPC**, without unsupported local disks or persistent memory. This mode must be selected via the **ECS console/API**; running a shutdown command inside Linux/Windows **does not automatically trigger Economical Mode**.

| Component | Upon Economical Mode Stop | Impact |
| --- | --- | --- |
| vCPU, memory, and corresponding compute resources | Released | Stops compute charges within supported scope |
| System-assigned public IP | Released | A different IP may be assigned upon Start |
| ENI private IP | Retained | Private network configuration stays bound to the instance |
| System disk and cloud data disks | Retained | Data remains; **disk charges continue** |
| Attached EIP | Exists independently | EIP address can be retained; **EIP charges still apply** |
| Snapshots | Retained under their own lifecycle | Snapshot charges still apply per policy |
| Compute capacity at Start | Must be reallocated | May **fail to start due to insufficient stock**, especially in busy regions/zones |

For production workloads that must always be available, **do not treat Economical Mode as a free way to keep a warm standby machine**. Once an instance has released its compute resources, there is no guarantee of sufficient inventory when starting again. Use Economical Mode for labs, dev/test, or tasks that can wait; if used for critical workloads, have a fallback plan.

Example API call (illustrative code, **do not run against a real account without selecting a lab instance**):

~~~text
API: StopInstance
RegionId    = ap-southeast-1
InstanceId  = <instance-id-lab>
StoppedMode = StopCharging   # Economical Mode, if eligible
ForceStop   = false          # Graceful stop

API: StartInstance
RegionId   = ap-southeast-1
InstanceId = <instance-id-lab>
~~~

Note: requesting **StopCharging** for an ineligible instance may result in **Standard Mode** without throwing a corresponding error. After the operation, verify the **actual mode** and billing line items rather than concluding solely from the submitted request.

## 8. Billing Models Directly Related to Lifecycle

| Billing Method | Characteristics | Stop | Release/Expiry |
| --- | --- | --- | --- |
| **Subscription** | Paid upfront per term | Not automatically refunded when stopped | Must renew/cancel per rules; expiration has a retention grace period and release date per policy |
| **Pay-as-you-go** | Pay per resource usage | Standard still charges compute; Economical reduces compute fees if eligible | Release stops compute/type fees, while detached resources may continue accruing charges |
| **Spot Instance** | Variable pricing, risk of reclamation | Economical eligibility depends on type; start success is not guaranteed | Can be reclaimed under spot policy; avoid storing unbacked-up data |

**There is no rule stating "Stopped = zero cost."** To estimate accurately, separate instance type, system/data disk, snapshot, EIP/public bandwidth, image license, network traffic, and products such as ALB, NAT, and CloudMonitor/SLS if present.

### Hypothetical Cost Calculation Example

Suppose a **pay-as-you-go** dev machine runs only 8 hours/day, 20 days/month:

~~~text
Running hours:             8 × 20 = 160 hours/month
Stopped hours:             24 × 30 - 160 = 560 hours/month
Hypothetical compute rate  = 0.08 USD/hour
Hypothetical disk price    = 10 USD/month

If stopped in Standard Mode:
  Compute: 720 × 0.08 = 57.60 USD
  Disk:                 10.00 USD
  Illustrative total:   67.60 USD

If stopped in eligible Economical Mode:
  Compute: 160 × 0.08 = 12.80 USD
  Disk:                 10.00 USD
  Illustrative total:   22.80 USD

Hypothetical difference: 44.80 USD/month
~~~

This is a **hypothetical calculation**, omitting image licenses, snapshots, network, EIP, actual billable hours, and taxes/discounts. Obtain real prices from **ECS Pricing/Cost Management** in the chosen region. Beyond cost savings, also factor in the **risk of failing to start due to stock shortage**, boot time, and application warm-up time.

## 9. Release: Distinguishing Deleting a VM from Keeping/Deleting Data

**Release/DeleteInstance is a resource-destroying operation**, completely different from Stop. Alibaba Cloud does not support directly recovering a released instance solely by its old InstanceId. You must proactively back up and have a plan to rebuild the instance.

| Resource | Upon Releasing ECS | What Must Be Verified |
| --- | --- | --- |
| **Instance ID and VM compute** | Released | Cannot call StartInstance with the old ID |
| **System-assigned public IP** | Released | Do not rely on this address permanently |
| **System disk** | Typically released with the instance; configuration option exists to retain as a disk | Check the **Release Disk with Instance** attribute |
| **Cloud data disk** | Deleted if **Release Disk with Instance** is enabled; detached/retained if disabled | Check each disk, mount, encryption, snapshot, and billing |
| **Local disk** | Data is no longer safe when the instance/host is lost | Must have prior backup/replication |
| **EIP** | Typically automatically detached from the instance and **retained** | Check whether to rebind or proactively release the EIP to avoid charges |
| **Snapshot** | Has its own lifecycle/retention | Check snapshot policy, retention, and billing |
| **Custom image** | Has its own lifecycle; does not automatically disappear with the source VM | Check snapshot/image costs and sharing permissions |
| **Other services** | ALB, NAT, OSS, and RDS are not deleted solely by releasing ECS | Inventory dependent resources by tags/cost center |

**Release protection** helps reduce the risk of accidental instance deletion, but it does not replace backups, RAM least privilege, or approval workflows. For production, release only after completing the traffic cutover plan, saving backups, checking related resources, and verifying rollback capability with new infrastructure.

### Differences Between Stop, Reboot, Reinitialize, and Replace

- **Stop:** keeps the instance existing but temporarily not running.
- **Reboot:** keeps the instance, restarting the OS/processes.
- **Reinitialize system disk:** reinstalls the operating system from an image or equivalent operation; data on the system disk risks **being deleted**.
- **Replace instance:** creates a new VM from an image/template to replace a faulty VM or deploy a new version; it will have a **new InstanceId**.
- **Release:** destroys the old instance; another resource can only be built from prepared images/snapshots/backups.

## 10. Monitoring and Safely Managing ECS

### 10.1 Observability Layers Needed

| Source | Observation | Meaning |
| --- | --- | --- |
| **ECS DescribeInstances / Console** | InstanceId, region/zone, status, type, disk, IP, billing method | Identify the exact target and state |
| **ECS Health Status** | Initializing, OK, Impaired, InsufficientData | Detect OS/infrastructure issues |
| **CloudMonitor** | CPU%, network in/out, disk IOPS, disk utilization, and supported metrics | Find resource exhaustion and error trends |
| **Cloud Assistant / Session Manager** | Administrative commands and permission-based connectivity | Troubleshoot without opening public SSH when appropriate |
| **ActionTrail** | Who modified instance, security group, disk, EIP, or start/stop/release | Audit control-plane changes |
| **OS logs** | systemd/journal, kernel log, disk mount, cloud-init | Diagnose boot and in-guest services |
| **ALB health + app metrics** | Readiness, RPS, p95/p99 latency, error rate | Determine whether the app is serving real requests |
| **Cost Management** | Compute, disk, EIP, snapshot costs by tags/project | Control budgets and unused instances |

Use consistent tags such as **project=orders**, **environment=prod**, **owner_team=platform**, **managed_by=terraform** to filter inventory and costs. Do not use instance name as the sole key in a CMDB; store **account, region, and InstanceId**.

### 10.2 Fundamental Security Practices

1. Choose trusted images and update the OS, runtime, and agents according to change management processes.
2. Use **SSH keys/Session Manager** for operations; do not leave RDP/SSH broadly open to the Internet unless necessary.
3. Restrict security groups by source, port, and purpose; the ALB frontend can be publicly open when required by the app, while backend ECS should only allow traffic from appropriate sources.
4. Attach a least-privilege **instance RAM role** so the app calls OSS/Alibaba APIs; do not place AccessKeys in user data, images, AMI-like templates, or public environment variables.
5. Prefer **token-required metadata access**; verify SDK/cloud-init compatibility before enforcing hardened-only mode.
6. Encrypt cloud disks/snapshots when security requires it; manage KMS keys, backups, and restore permissions.
7. Enable release protection on critical machines and maintain periodic snapshot/backup policies; **test restores** rather than relying solely on backup success reports.
8. Set alerts for CPU, RAM (if agent is present), nearly full filesystems, disk I/O, Impaired health, network errors, and unexpected state changes.

## 11. High-Availability ECS Architecture

A single ECS instance **does not automatically become HA** just because it runs on a cloud provider. If the instance fails, the zone experiences an outage, or it must be stopped for upgrades, an application on a single machine will experience downtime. A minimal architecture for web/API workloads can use:

~~~mermaid
flowchart TB
    USER["Clients"] --> ALB["Public ALB"]
    subgraph VPC["VPC within one region"]
      ALB --> A["ECS-A: Zone 1"]
      ALB --> B["ECS-B: Zone 2"]
      A --> DATA["RDS managed HA / data service"]
      B --> DATA
    end
    AS["Auto Scaling + image / launch template"] -.-> A
    AS -.-> B
    MON["CloudMonitor + ALB health"] -.-> ALB
~~~

Points to verify:

- **Two zones:** reduces risk when one zone fails, though still within the same region.
- **ALB:** routes only to healthy backends; application health checks must reflect readiness.
- **Auto Scaling:** creates/terminates instances based on templates, metrics, and policies; does not automatically protect data if the application stores it on local disks.
- **Externalized state:** sessions, uploaded files, and business data should be stored on RDS/Redis/OSS/NAS or an appropriate service according to consistency requirements.
- **Image / launch template:** should enable rapid node recreation with consistent configuration, while requiring an OS and application version update strategy.
- **Backup/DR:** snapshots or backups and restore testing for data; multiple instances do not replace a disaster recovery plan.

When combined with ACK containers, ECS can serve as compute nodes of a cluster; however, node management procedures must follow ACK's tools and permissions rather than treating nodes as manual unowned VMs.

## 12. Hands-on Example: Building and Operating the orders-api Lab

**Requirement:** Create an Ubuntu ECS in the Singapore VPC to run a test application and verify its lifecycle without exposing credentials or accidentally losing data.

### 12.1 Configuration Plan and Criteria

~~~yaml
# Lab design specification, NOT an official API payload.
module: CLOUD_PROVIDERS_ALIBABA
region: ap-southeast-1
environment: lab
instance_name: orders-api-lab-01
instance_type: "2 vCPU / 4 GiB (choose an available type)"
image: "Ubuntu LTS official image matching CPU architecture"
network:
  vpc_cidr: 10.40.0.0/16
  vswitch_cidr: 10.40.1.0/24
  security_group:
    inbound:
      - "SSH/22 only from approved admin IP, or use Session Manager"
      - "HTTP/80 only from approved test source or ALB"
storage:
  system_disk: "40 GiB cloud disk; size illustrative"
  data_disk: "optional; snapshot policy if used"
identity:
  ram_role: "least-privilege, only if app needs cloud API"
  instance_metadata_access_mode: "security hardening"
billing: "pay-as-you-go, with cost alert"
tags:
  environment: lab
  project: orders
  managed_by: manual-lab
~~~

**This is a design document**; learners must select an actual available instance type, image ID, zone, and resources in the console. No type name is guaranteed to always be in stock in every zone.

### 12.2 Practice Steps

1. Create/select a VPC, vSwitch, and security group; check public routing if external access is needed.
2. Create a pay-as-you-go ECS using **Custom Launch**, selecting the described configuration; restrict public SSH to the admin source IP.
3. Record the **InstanceId**, region, zone, **Pending/Starting/Running** transitions, private/public IP, system disk ID, and billing method.
4. Wait for **Running**, verify **OK** health, then log in securely, inspect cloud-init logs, and run a test Nginx or lab application.
5. Perform a **graceful Reboot** and verify services auto-start; measure how long the app takes to become ready after lifecycle returns to Running.
6. Perform **Stop Standard Mode** when permitted; verify Stopping → Stopped, that disk/private IP remain intact, and that compute charges continue.
7. If the instance is eligible, try **Stop Economical Mode**; verify which components are released, public IP changes, then try Start and verify the application.
8. Create a snapshot/backup, verify the data disk release policy and recovery capability in the lab environment before cleanup.
9. Perform release only in an **authorized lab environment**, and check detached resources that still incur charges such as EIPs, snapshots, and disks.

You do not need to enable a public IP if Session Manager or an appropriate internal connection path is available. If a port must be opened for a demo, restrict the source and remove the rule afterward.

### 12.3 Sample Observation Data

| Milestone | Expected Result | Evidence |
| --- | --- | --- |
| Create instance | InstanceId assigned | Console/API response |
| Start instance | Pending/Starting → Running | ECS status/Activity |
| OS ready | Health OK | ECS health status |
| App ready | HTTP readiness succeeds | Curl or ALB health |
| Reboot | Brief interruption then Running, app auto-starts | OS log + synthetic check |
| Stop Standard | Stopped, cloud disk data intact | ECS state, disk attachment |
| Stop Economical | Stopped, compute released if eligible | Stop mode, IP/billing status |
| Restart (Start again) | Running, application reinitializes | Status + readiness |
| Release lab | Instance is no longer manageable | Console and billing resource inventory |

## 13. Typical Errors and Troubleshooting

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Unable to create ECS | Out of stock/quota, image incompatible with type/zone, missing RAM permissions | Check region/zone, type inventory, quotas, and API error codes |
| Create/Run API returns InstanceId but Running not seen | Asynchronous provisioning or creation failure event | Poll DescribeInstances, view instance history events |
| Status Running but unable to SSH | OS still booting, security group/ACL/route, wrong private key | ECS health, VNC/Session Manager, public/private IP, and security group |
| Running and SSH works, but app returns 502/503 | App not ready, wrong port/listener, ALB backend unhealthy | systemd/journal, app logs, curl localhost, ALB health |
| Instance Health Impaired | OS hang/OOM or host/network/storage degradation | Health details, screenshots, OS metrics, support if needed |
| Still charged after Stop | Subscription/Standard Mode, remaining disk/EIP/snapshot fees | Inspect Stop Mode and billable items in Cost Management |
| Start after Economical Mode fails with NoStock | Compute released, zone lacks instance type capacity | Check quotas/inventory and alternative type options |
| Public IP changes after stop/start | System-assigned IP released during Economical Mode | Check whether EIP or static instance public IP is used; update DNS |
| Data on disk disappears after reboot | Data disk not mounted via fstab or wrong app path | Check lsblk, df, /etc/fstab, and disk ID; do not format before verifying |
| Instance rebooted but new type not effective | Rebooted inside OS instead of ECS console/API | Follow the restart procedure in the specific operation guide |
| VM not found after release | Resource has been deleted | Rebuild from existing image/snapshot/backup; do not try to Start the old ID |
| Bill still increases after release | EIP, retained disks, snapshots, ALB/NAT, or other services not cleaned up | Inventory by resource group/tags and billable items |

**Short diagnostic sequence:** identify **account/region/InstanceId** → **lifecycle status** → **ECS health status** → **OS boot/cloud-init** → **ENI/route/security group** → **application and dependencies** → **billing / remaining resources**. Many "instance Running but unusable" errors belong to OS, networking, or application layers; do not resolve them by deleting and recreating the machine without a backup.

## 14. Self-Assessment Exercises

**Scenario A — Lab Operations:** A training team needs 10 learning ECS machines used only from 9:00 to 18:00, Monday–Friday. Cost savings are required, waiting for startup is acceptable, and no critical data is stored on local disks.

1. Choose Standard or Economical Mode when stopping outside working hours? State the **conditions** for Economical Mode to work.
2. Calculate scheduled compute hours in a hypothetical 4-week month (5 days/week, 9 hours/day). Which charges still apply when instances are stopped in Economical Mode?
3. Describe the risk when starting 10 instances simultaneously and how to reduce the risk of insufficient inventory.
4. Design a tag set so OOS selects only **lab** instead of accidentally stopping **production**.
5. Explain why shutting down from inside Ubuntu is not the same as StopInstance with StoppedMode=StopCharging.

**Scenario B — Production Application:** A Spring Boot API runs on a single ECS in Singapore, with a 40 GiB system disk, a 100 GiB data disk, and a system-assigned public IP. The team wants to upgrade the instance type, update the OS, avoid data loss, and tolerate a single-zone failure.

1. Draw the ECS components: instance type, image, system/data disk, primary ENI, private/public IP, vSwitch, security group, RAM role.
2. Propose a backup/snapshot procedure and a restore test before changing the instance type or operating system.
3. Explain why simply Stopping and Starting **does not solve** a single point of failure.
4. Propose an architecture with at least **two ECS instances across different zones + ALB**, decoupling sessions/data from the machine and using application health checks.
5. If releasing the old instance is mandatory, build a table predicting what happens to the **InstanceId, IP, system disk, data disk, EIP (if any)**, and snapshots.
6. State how to confirm all traffic has shifted to the new cluster before releasing.

### Reference Hints

- Scenario A has **20 days × 9 hours/day = 180 compute hours per machine**, assuming every start succeeds and the remaining time is in Economical Mode. Disks/EIPs/snapshots still incur charges depending on resources.
- In Economical Mode, compute capacity is not guaranteed to be available on start; system-assigned public IPs may change.
- Scenario B requires evaluating **data/OS, application, routes/network, and dependent resources** as a unified whole. Snapshots only protect cloud disks at a point in time and do not automatically turn a single VM into multi-zone HA.
- For a single ECS, lifecycle **Running** does not guarantee application health **OK**. Production requires application-level health checks and fault tolerance at the data layer.

## 15. Official Alibaba Cloud Documentation

The links below are cross-checked against content published up to **November 2026**. When practicing, refer to documentation matching your actual region, billing method, and API version:

- [ECS — Instance overview and lifecycle](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-52) — four configuration components, API/console states, and lifecycle transitions.
- [ECS — Create an instance by using the wizard](https://www.alibabacloud.com/help/en/ecs/user-guide/create-an-instance-by-using-the-wizard) — selection order for image/type/VPC/SG/disk.
- [ECS API — RunInstances](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runinstances) — asynchronous VM creation and status tracking.
- [ECS — Start an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/start-an-instance) — startup conditions and Starting → Running states.
- [ECS — Stop an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/stop-an-instance) — graceful/force stop, Standard and Economical Mode.
- [ECS — Restart an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/restart-instances) — ECS restart versus in-OS reboot, application handling.
- [ECS — Economical mode](https://www.alibabacloud.com/help/en/ecs/user-guide/economical-mode) — eligibility, benefits, retained resources, and NoStock risk.
- [ECS — Release an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/release-an-instance) — data loss and retaining EIP/cloud disks according to attributes.
- [ECS — View instance health status](https://www.alibabacloud.com/help/en/ecs/user-guide/view-the-health-status-of-an-instance) — distinguishing Running from OK/Impaired.
- [ECS — Instance RAM roles](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance) and [Instance metadata security hardening](https://www.alibabacloud.com/help/en/ecs/user-guide/access-instance-metadata-using-hardened-only-mode) — temporary credentials and IMDS tokens.
- [ECS — Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview) and [Backup and restore ECS data](https://www.alibabacloud.com/help/en/ecs/user-guide/disaster-recovery-solutions) — backup/restore policies.
- [ECS — Local disks](https://www.alibabacloud.com/help/en/ecs/user-guide/local-disks) — characteristics and host storage risks.
