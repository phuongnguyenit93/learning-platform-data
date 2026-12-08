# Scaling configuration, launch template, and image version in Alibaba Cloud Auto Scaling

Suppose the **orders-api** system runs on three ECS virtual machines in Singapore. When request volume increases, Alibaba Cloud Auto Scaling needs to create additional machines with the **same application version, operating system, RAM permissions, disk configuration, and network settings**. If the operations team creates machines manually, each machine may use a different image or miss security configurations. However, if you only change the image in the template, already-running machines **do not automatically switch to the new version**. This is why it is essential to properly understand three concepts: **scaling configuration**, **launch template**, and **image version**.

This lesson belongs to the **Compute Scaling and Selection** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The content applies to building and operating applications on Alibaba Cloud, from VPC networking, ECS, RAM, OSS, and databases to containers, serverless, monitoring, and cost management. The focus is on designing a stable machine-creation configuration source, selecting scaling capabilities, updating images safely, and maintaining recovery capability when a deployment fails.

**Scope:** This document focuses on **ECS-type scaling groups** in Alibaba Cloud Auto Scaling and the two configuration sources supported by documentation updated in 2026. Some features also apply to **ECI** groups, but launch templates are only used directly as a source for **ECS-type scaling groups**. Names, IDs, regions, node counts, and costs in examples are illustrative for learning; verify real values before deployment.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **scaling group**, **instance configuration source**, **scaling configuration**, **ECS launch template**, **image ID**, and **launch template version**.
2. Choose the right configuration source type for ECS/ECI, parameter validation requirements, version management, and billing methods.
3. Explain why an **image version** must be pinned to a specific ImageId and why renaming an image or changing the default template version does not automatically upgrade running machines.
4. Design the workflow **image build -> test -> version pinning -> scale-out -> instance refresh/rolling update -> rollback**.
5. Verify VPC, multi-zone vSwitches, security groups, RAM roles, user data, system disks, and limits that can cause scale-out to fail.
6. Coordinate Auto Scaling with health checks, ALB, lifecycle hooks, change auditing, and cost optimization.

## 2. Putting concepts in their proper place

| Component | Primary function | Who uses it? |
| --- | --- | --- |
| **ECS image** | Data set used to create system disks/initialize VMs, including OS and optionally the application | ECS when creating VMs |
| **ImageId** | Identifier of a specific image | Scaling configuration, launch template, ECS creation API |
| **Launch template** | Reusable parameter set for creating ECS instances | ECS RunInstances, Auto Scaling, some provisioning tools |
| **Launch template version** | Immutable parameter snapshot of a launch template | Deployment flows using a specific version |
| **Scaling configuration** | Configuration source for creating ECS/ECI instances belonging to a scaling group | Auto Scaling when creating instances |
| **Scaling group** | Scope managing instance count, VPC/vSwitch, health, scale-in, and related policies | Auto Scaling controller |
| **Scaling rule / scheduled task** | Decides when to increase/decrease the machine count | Auto Scaling controller |
| **ALB / SLB health check** | Selects which backends are ready to receive traffic | Load balancer and Auto Scaling depending on configuration |
| **Instance refresh** | Replaces old instances with new instances according to target configuration/image | Auto Scaling on ECS-type groups |
| **Rolling update** | Updates images or runs scripts/OOS in batches on existing instances | Auto Scaling + OOS |

### Overall diagram

~~~mermaid
flowchart TD
    RULES["Scaling rule / schedule / health replacement"] --> GROUP["ECS scaling group: min / max / expected"]
    GROUP --> SOURCE{"One active instance configuration source"}
    SOURCE -->|Option A| CFG["Scaling configuration"]
    SOURCE -->|Option B| LT["ECS launch template + effective version"]
    CFG --> IMAGE["Specific ImageId"]
    LT --> IMAGE
    IMAGE --> VM["New ECS instance"]
    GROUP --> VM
    VM --> CHECK["Boot / readiness / ALB health"]
    CHECK --> SERVICE["In Service: receiving traffic"]
    REFRESH["Instance refresh"] -->|Replaces old instance batches| VM
~~~

**Key distinction:** a *scaling rule* decides **how many machines to change**, while an *instance configuration source* decides **what configuration new machines have**. The same scaling rule can create different nodes if the configuration source changes across deployments.

## 3. Scaling group and instance configuration source

A **scaling group** defines instance count limits, networking, and multiple management rules. Lab example:

~~~yaml
# PSEUDO-CONFIG: illustrates intent, not YAML for OpenAPI/Terraform.
group_name: orders-api-prod-sg
region: ap-southeast-1
group_type: ECS
vpc_id: "<actual-vpc-id>"
vswitch_ids:
  - "<vswitch-zone-a>"
  - "<vswitch-zone-b>"
minimum_instances: 2
maximum_instances: 8
expected_instances: 3
configuration_source: "scaling-config-orders-v1"
health_check: "ECS and configured load-balancer checks"
~~~

**Expected Number of Instances** is a target count feature enabled/configured according to service documentation. Not every group enables this feature; when enabled, expected must satisfy **minimum <= expected <= maximum**. A group with expected=3 tries to maintain that instance count per supported functionality, though it may still temporarily lack machines due to insufficient inventory, quotas, permissions, or image errors.

### 3.1 Three ways to prepare a configuration source

According to 2026 Auto Scaling documentation, there are three common approaches:

1. **Create from Scratch:** create the group first, then create and activate a scaling configuration.
2. **Select Existing Instance:** the service extracts certain parameters from an existing ECS instance and automatically creates a scaling configuration; **it does not automatically create a new image**. If the original source image is later deleted, subsequent scale-outs may fail.
3. **Launch Template:** select an existing launch template in the ECS console; the group uses the template's configuration and effective version when creating new machines.

A group has only **one active instance configuration source** at a time. Activating a new source can cause the old source to no longer be used for creating new machines. **Only one launch template** can be attached to a scaling group under this mechanism.

### 3.2 Group configuration can override template parameters

Do not treat a launch template as the absolute source determining every field:

- **VPC/vSwitch** and zone selection capabilities for scale-out are constrained by the **scaling group**; group configuration can override network parameters in the template according to supported rules.
- Some parameters in a launch template are **optional**; if essential parameters such as ImageId, instance type, or security group are missing from the final combined configuration, ECS creation requests may fail.
- Scaling configurations perform **required parameter validation at creation time**, helping catch many errors early.
- When multiple instance types are needed to avoid zone stockouts, scaling configurations and **Extend Launch Template** have different configuration mechanisms.

Record the group's **effective configuration**: group ID, source type, scaling configuration ID or LaunchTemplateId + effective version, ImageId, VPC, vSwitch, RAM role, security group, type candidates, and billing method.

## 4. Scaling configuration: creating configurations for Auto Scaling

A **scaling configuration** is a configuration specification used by Auto Scaling to create **ECS or ECI** instances in a group. For an ECS-type group, the configuration typically includes:

| Field group | Example | Why it matters |
| --- | --- | --- |
| Image | `ImageId=<image-id>` | Determines the OS and application on newly created instances |
| Compute | Instance type or list of instance types | CPU/RAM resources, ability to scale when one type runs out of stock |
| Storage | System disk category/size, data disk | Boot performance, temporary data, and cost |
| Security | Security group, key pair, RAM role | Network traffic and API call permissions |
| Network | Public bandwidth/charge type, ENI when supported | Determines connectivity and traffic fees |
| Bootstrap | User data / initialization | Configures services, agents, and system registration |
| Billing | Pay-as-you-go or Spot | Cost and risk of instance reclamation |
| Governance | Tags, resource group, KMS encryption | Traceability, access control, cost allocation |

### 4.1 Lifecycle of a scaling configuration

~~~mermaid
stateDiagram-v2
    [*] --> Created: Create scaling configuration
    Created --> Pending: Not activated yet
    Pending --> Active: Apply / Enable
    Active --> Pending: Another configuration activated
    Pending --> Deleted: Delete when eligible
    Active --> Active: Modify / Edit Image (when supported)
~~~

The diagram illustrates conceptual usage; some interfaces show **Active** or **Pending** states, and edit/delete operations depend on current limits. Auto Scaling allows a group to have **multiple created configurations, but only one Active configuration**. Published management documentation states a limit of **70 scaling configurations/group** at the time of writing.

### 4.2 Scaling configurations can be edited, but do not have immutable versions

Common pitfall: **a scaling configuration is not an immutably versioned launch template**. Auto Scaling may allow **Modify**, **Edit Image**, or **Modify Instance Type** on a configuration, including the image in Active/Pending configurations. These changes **cannot be restored simply by selecting an older version of that same configuration**. For safe rollback, keep **a separate configuration named with a version**, such as `orders-api-sc-2026-11-29-v1`, and create a new configuration `...-v2`.

According to documentation updated in September 2026, there are two ways to update the image of a scaling configuration:

- **Manual image update:** create a new custom image, then change the image on the configuration.
- **Automatic image update task:** Auto Scaling/OOS creates a custom image from a template ECS instance, then replaces the ImageId in the scaling configuration on a schedule or once.

Updating the image on an active configuration causes **the next scale-out to use the new image**, but **VMs created earlier still run the old application image** until there is a process to update them.

### 4.3 When should you choose scaling configuration?

Choose it when the group uses **ECS or ECI**, when you want **full required-parameter validation at creation time**, and when using **Pay-as-you-go/Spot**. Use it for simpler systems or groups that do not yet share a launch template. You can configure **multiple instance types (up to 20 according to docs)** to reduce the risk of scale-out failures when one ECS type is out of stock.

**Do not confuse multiple instance types with multiple images:** a scaling configuration can specify multiple candidate instance types, but each launch must still use an image compatible with the CPU architecture and other constraints of the selected type.

## 5. ECS launch templates and immutable versions

An **ECS launch template** stores reusable ECS launch parameters for `RunInstances`, provisioning, and ECS-type scaling groups. Each template has a **LaunchTemplateId**; its versions are numbered automatically starting from **1**, incrementing sequentially.

~~~text
LaunchTemplateId: lt-orders-api        (this name is illustrative only)
  Version 1 -> ImageId img-orders-20261101
               InstanceType family-A
               RAM role orders-runtime

  Version 2 -> ImageId img-orders-20261120
               InstanceType family-A
               RAM role orders-runtime

  Version 3 -> ImageId img-orders-20261129
               InstanceType family-B
               RAM role orders-runtime

DefaultVersion = 2    # A version marked as default
LatestVersion  = 3    # The most recently created version
Scaling group EffectiveVersion = 2 (pinned example)
~~~

Names such as `lt-orders-api`, `img-orders-...`, and family-A/B are illustrative placeholders, **not Alibaba Cloud IDs**. In practice, retrieve the actual `LaunchTemplateId`, `VersionNumber`, and `ImageId` returned by the ECS API/console.

### 5.1 Version rules

1. **Each version cannot be edited in place.** To change configuration, create a **new version** from an existing version or another launch configuration.
2. **Version numbers increment automatically**, not assigned manually; the first version is **1**.
3. According to ECS documentation updated in September 2026, a launch template supports **up to 30 versions**, and an account supports **up to 30 launch templates/region** per published limits.
4. You can select one version as **default**; **default is not necessarily latest**.
5. When calling `RunInstances` with a template and **not specifying LaunchTemplateVersion**, the service uses the **default version**. In Auto Scaling, check the **actual configured effective version**; do not assume it always runs latest.
6. **You cannot delete the default version** before changing default to another version. Deleting a template also deletes its template versions, but **does not automatically delete ECS instances already created from the template**.
7. **All parameters in a template can be optional**; a template that is valid to create does not guarantee it has sufficient ImageId, type, or SG to scale out successfully.

### 5.2 When should you choose a launch template?

Choose it when an organization:

- Already has shared **ECS launch templates** for provisioning/IaC.
- Wants to trace every change through **immutable versions**, making comparison and reverting to a known-good version easy.
- Needs **subscription billing** cases supported in the launch template source.
- Wants to systematically manage complex, packaged launch configurations.

If **multiple instance types** are needed when using a template, use the **Extend Launch Template** feature per Auto Scaling limits; do not assume a single InstanceType field in a template creates multiple VM types.

## 6. Quick comparison of the two configuration sources

| Criterion | Scaling configuration | ECS launch template |
| --- | --- | --- |
| Which group types can use it? | **ECS and ECI** | **ECS** |
| Standalone use outside Auto Scaling | Primarily a group source | **Yes**, for ECS provisioning/RunInstances |
| Complete parameter validation at source creation | **Yes**, essential fields are validated | **Not mandatory**, many fields optional |
| Immutable versions? | No; must manually name/copy configs | **Yes**, versions 1, 2, 3... |
| Modify an in-use configuration? | Has Modify/Edit Image operations; changes hard to roll back automatically | Create a **new version**, then select effective version |
| Multiple instance types | Up to 20 candidates per docs | Requires **Extend Launch Template** |
| Billing methods | Pay-as-you-go, Spot | Subscription, Pay-as-you-go, Spot |
| VPC/vSwitch | Taken from scaling group | Group can override template values |
| Main risk | Direct edits erase rollback baseline | Missing parameters or wrong effective/default version |
| Suitable governance approach | Create a new configuration for each release | Pin a specific version per environment |

**Practical choice:** a small lab application can use scaling configuration to get field validation from the start. For standardized release pipelines requiring detailed change tracking, **launch template version + verified image ID** usually makes auditing and rollback easier.

## 7. Image version: understanding image IDs and internal applications

An **ECS image** contains the operating system and, for a custom image, may contain the runtime, agents, and application build. Each image is identified by Alibaba Cloud via **ImageId**. ImageName/description/tags are only for lookup; **never use an image name or the string "latest" as a reproducible deployment identifier**.

Example internal release ledger:

| Release | Application build | Actual ImageId | Launch template version | Status |
| --- | --- | --- | --- | --- |
| `orders-api-1.7.0` | Git commit `a1b2c3d` | `<image-id-A>` | `v1` | Tested |
| `orders-api-1.7.1` | Git commit `e4f5a6b` | `<image-id-B>` | `v2` | Candidate |
| `orders-api-1.8.0` | Git commit `c7d8e9f` | `<image-id-C>` | `v3` | Not deployed |

Note: **application version**, **custom image ID**, and **launch template version** are three independent concepts. Changing a commit or building an app does not change an already-created image. Creating a new image does not make a template reference it automatically. Creating a new template version does not automatically update running VMs.

### 7.1 Three version layers and how they link

~~~mermaid
flowchart LR
  SRC["Git commit + build artifact"] --> BUILD["Build / test golden image"]
  BUILD --> IMG["Custom ImageId: image-B"]
  IMG --> TPL["LaunchTemplate version 2"]
  TPL --> SG["Scaling Group: effective version 2"]
  SG --> NEW["New ECS instance"]
  OLD["Existing ECS from version 1"] -.->|"Does not auto-change image"| OLD
  REFRESH["Instance refresh"] -->|"Replaces VMs"| OLD
  REFRESH --> NEW
~~~

For **reproducible deployment**, record the full metadata:

~~~yaml
# Illustrative release manifest; not a mandatory Alibaba Cloud config file.
service: orders-api
environment: production
region: ap-southeast-1
application_version: "1.7.1"
git_commit: "e4f5a6b"
os_base: "supported-linux-image-build-2026-11"
image_id: "<real-image-id-B>"
scaling_group_id: "<real-scaling-group-id>"
source_type: "launch-template"
launch_template_id: "<real-template-id>"
launch_template_version: 2
validated_at_utc: "2026-11-29T00:00:00Z"
~~~

The purpose of the manifest is to audit "why do machine A and machine B differ?". Do not store RAM AccessKeys, passwords, TLS private keys, or tokens in images or manifests.

### 7.2 Golden image vs. bootstrap

There are two strategies:

| Strategy | Benefits | Drawbacks |
| --- | --- | --- |
| **Bake image containing app/runtime** | Fast boot, consistent VM creation, reduced external repository dependency | Requires image build pipeline and version control |
| **Minimal OS image + user data/cloud-init pulling app** | Flexible app changes, reusable image | Slower boot, dependent on network/package registry, prone to drift if pulling "latest" |

In production with Auto Scaling, prefer a **tested image** or **bootstrap pinned by artifact version + checksum**. Avoid bootstrapping from a "latest" URL because two machines created an hour apart could receive two different builds despite sharing the same LaunchTemplateVersion.

### 7.3 Image updates are not equivalent to backups

- Creating a custom image helps rebuild VMs from packaged configurations.
- **System/data disks**, snapshots, and data in RDS/OSS have their own lifecycles; you must define what lives in the image and what is externalized.
- Do not bake sessions, orders, personal data, private keys, or secrets into images distributed across multiple VMs.
- Business data should reside in appropriate storage/DB services (e.g., RDS, OSS, Redis/NAS as required); scaling group ECS nodes should be **replaceable**.
- Check **image permissions** when using shared images, region replication, or cross-account setups; an unauthorized image will cause scale-out to fail.

## 8. Three configuration change points and their impacts

| Change | **Newly created** instances after the change | **Already running** instances |
| --- | --- | --- |
| Activate a new scaling configuration | Uses the new config in scale-out | Still keep the image/config from creation |
| Edit Image on active scaling configuration | Next scale-out uses new ImageId | OS/app does not change automatically |
| Create launch template version 2 | No change for group if still using effective version 1 | Unchanged |
| Switch group's effective version to v2 | Next scale-out uses v2 | Unchanged |
| Change default version of ECS launch template | Commands using **default** may get a different version | Unchanged |
| Run **instance refresh** | Creates new VMs from target config to replace old VMs | Gradually replaced per policy |
| Run **rolling update** | Need to align source if scale-out should also use the new image | Updated in place in batches |

**Key takeaway:** "Updated the template to the new image" only proves that the **source for creating new machines** has changed. To conclude that a production upgrade is complete, verify **all remaining In Service instances**, the actual running application version, and ALB health status.

## 9. Practical deployment workflow with orders-api

### Step 1 — Create network foundation and Auto Scaling group

Prepare a VPC, security group, and **at least two vSwitches across two zones** in the same region `ap-southeast-1`, if high availability is required and the region supports it. Create an ECS-type scaling group and attach ALB/SLB or health check mechanisms per the product in use:

~~~text
Region: ap-southeast-1
Group:  orders-api-prod
VPC:    <vpc-id>
vSwitch A: <vsw-id-zone-a>
vSwitch B: <vsw-id-zone-b>
Min: 2 | Max: 8 | Expected: 3 (if enabled)
Load balancer: orders-api-alb
Scaling policy: choose based on zone/stock/cost
~~~

Two vSwitches reduce the risk of failing to provision instances due to stockout in one zone, but you must select an appropriate **scaling policy** (Priority or another supported policy) and verify that actual machines are distributed as expected. Every ECS instance must be allowed to connect to ALB, RDS, and OSS via configured security groups/routes.

### Step 2 — Create a reproducible custom image

1. From a supported base image, install agents, runtime, and application via a controlled pipeline.
2. Verify boot, disk mounts, readiness `/actuator/health/readiness` or `/readyz`, egress, and instance RAM role permissions.
3. Run security checks, configure systemd/auto-start, and ensure no keys/tokens, build caches, or sample machine data remain in the image.
4. Create a **custom image**, capture the real ImageId, and record it in the release manifest with Git commit, OS patch level, and build artifact.
5. Launch an ECS instance from **that exact new image** in lab to measure boot time, verify app/ALB, and test log shipping; do not treat "image created successfully" as sufficient testing.

**Branch A — Scaling configuration:**

In **Auto Scaling console -> Scaling Groups -> target group -> Scaling Configurations -> Create Scaling Configuration**. Select Pay-as-you-go, the tested image, instance type candidates, security group, RAM role, disks, and user data. Activate the configuration. If using IaC/API, refer to `CreateScalingConfiguration` then `EnableScalingConfiguration` per service parameters.

**Branch B — Launch template:**

In **ECS console -> Launch Templates -> Create Template**, create version 1 with launch parameters. For a new release, choose **New Version** based on v1 and update ImageId/required fields; then in **Auto Scaling -> Scaling Groups -> Scaling Configurations -> Launch Template**, select the **effective version** to use. Note that the group's VPC/vSwitch values may override template values.

### Step 3 — Configure appropriate scaling conditions

Choose a **scaling rule** based on actual load, such as CPU or ALB request rate where supported; set **min/max/expected**, cooldown, and zone/instance type selection policies. Verify scale-out behavior:

~~~text
3 ECS running -> traffic increases -> policy requests 5 ECS
  -> Auto Scaling selects currently active source
  -> ECS instances launch from the exact ImageId
  -> bootstrap and health check
  -> healthy nodes receive requests via ALB
~~~

Choose reasonable **cooldown** and scale-in thresholds to prevent continuous oscillation when CPU/RPS briefly crosses thresholds. Health check and grace periods must be long enough for VM boot/app warm-up.

### Step 4 — Verify first scale-out

Generate a controlled load test in lab and observe:

| Check point | Expected result |
| --- | --- |
| Group enabled | Confirmed one Active source/effective version |
| Scaling activity | ECS created successfully, no quota, stock, or image errors |
| New ECS | Correct ImageId, instance type, vSwitch/zone, security group |
| Bootstrap | Runtime started, no secrets in user data/logs |
| RAM role | SDK has least-privilege permissions, accesses only permitted resources |
| ALB | Backend becomes Healthy before receiving traffic |
| App build | `/version` endpoint returns exact commit/release, discloses no secrets |
| Billing | New CPU/disk/EIP/NAT/traffic tagged properly with cost center |

If an ECS instance is **Running** but ALB reports Unhealthy, do not rush to fix the image by disabling health checks. Inspect cloud-init, application logs, outbound connectivity to DB, security groups, ports, and readiness.

## 10. Updating images for the entire running fleet

### 10.1 Option 1 — Instance refresh (replacing old VMs with new VMs)

Auto Scaling **Instance refresh** on ECS-type groups creates **new instances from the target configuration or image**, then replaces old instances in batches. This aligns with the **immutable infrastructure** philosophy: do not manually patch OS/app on individual servers.

Workflow:

1. Build and test `Image-B`; create a **new scaling configuration** or **new launch template version** and confirm the effective source.
2. Go to **Auto Scaling -> Scaling Group -> Instance Refresh**, and create a task with the target configuration or image.
3. Choose a capacity policy: prefer **Create Before Release** so new instances are created and verified healthy before releasing old instances.
4. Monitor new batch readiness, ALB health, p95 latency, HTTP 5xx, RDS connections, and In Service instance count.
5. If errors occur, **Pause/Roll Back** per supported features; restore the previous baseline and verify application/data integrity.

Limitations to check:

- Only supported for **ECS-type scaling groups** per feature docs.
- **Not supported** on groups using **Economical Mode/Force Economical Mode** instance reclaim mode, or using **vCPU-based capacity accounting** as specified in docs.
- Only **one active instance refresh** per group at a time.
- **Min/Max uptime percentage** in the policy determines the minimum serving nodes and allowed over-capacity; creating before releasing may temporarily increase compute cost.
- Per documentation, **scaling activities continue operating** during instance refresh, unlike rolling update.
- **Cancel** differs from **Roll Back**: canceling a task does not guarantee removal of new nodes already replaced or created earlier.

Example: a 4-node group upgrades to `Image-B` in two batches, each creating 2 new nodes before reclaiming 2 old nodes, provided policies, quotas, and capacity permit. Ensure ALB, RDS, and dependent services can handle the **temporary increase in connections and resources**.

### 10.2 Option 2 — Rolling update (batch updates on existing machines)

**Rolling update** can replace images, run scripts, or install OOS packages on **In Service** instances in batches. According to current documentation:

- Instances are placed into **Standby** in batches; when attached to SLB, the weight of Standby instances is set to **0**.
- Scaling processes are temporarily **suspended** during a rolling update and resumed when the task completes.
- **Image update** may require instance restarts, so consider risks to in-memory sessions/local data.
- If the group uses a **scaling configuration**, the image in the active configuration may be updated by the task; inactive configurations are not updated automatically.
- If the group uses a **launch template**, rolling update **does not automatically update the image in the launch template**: you must create a new version/select an effective version separately if future scale-outs should also use the new image.

Therefore, **rolling update is not equivalent to instance refresh**. Choose based on VM replacement needs, downtime window, task type, application compatibility, OOS permissions, and rollback requirements.

### 10.3 Option 3 — Edit Image/Automatic image update task

With a scaling configuration source, **Edit Image** or an **automatic image update task** changes the ImageId for **future ECS instances**. Automatic updates can create custom images from a template ECS instance and incur **snapshot costs**. After changing the source, if the entire group must be uniform, you still need a mechanism to update or replace old instances as in 10.1/10.2.

## 11. Preserving rollback capability and avoiding drift

### 11.1 Recommended release workflow

~~~mermaid
flowchart TD
    GIT["Approved commit"] --> BUILD["Build artifact + custom image"]
    BUILD --> TEST["Smoke/load/security test"]
    TEST --> MANIFEST["Release manifest: ImageId + config/template version"]
    MANIFEST --> CANARY["Lab / canary scaling group"]
    CANARY --> DECIDE{"Healthy + metrics pass?"}
    DECIDE -->|Yes| PROD["Pin new version for production"]
    PROD --> REF["Instance refresh / rolling update"]
    REF --> OBS["Observe all nodes + ALB + app"]
    OBS --> DONE["Complete; save rollback baseline"]
    DECIDE -->|No| PREV["Keep previous version"]
    OBS -->|Error| PREV
~~~

### 11.2 Pre-deployment checklist

1. **Capture current active source:** scaling configuration ID or LaunchTemplateId + effective version + ImageId.
2. **Preserve baseline:** keep the old usable custom image and template/configuration version; check image lifecycle policies so they are not deleted prematurely.
3. **Externalize state:** do not keep order data, sessions, or critical uploads solely on ECS system/local disks.
4. **Verify parallel capacity:** sufficient ALB backends, stock in both zones, quotas, and budget for temporary over-capacity.
5. **Run canary:** route a portion of traffic or use a test group with the new image; monitor readiness, CPU/RAM, errors, latency, logs, and security.
6. **Restrict operator permissions:** CI principals should only have permissions to create/read images and create versions/refresh on the target group; use RAM roles/STS where appropriate.
7. **Define stop criteria:** e.g., HTTP 5xx exceeding threshold, p95 latency spike, auth/DB failures, or any new node failing health within the deadline.
8. **Prepare rollback:** know the old image/config/template version, how to revert the effective source, and how to refresh newly deployed machines back.

### 11.3 Three common types of drift

| Drift | Symptom | Remediation |
| --- | --- | --- |
| **Image drift** | Nodes are running different application versions | Reconcile each instance's ImageId and app build; perform controlled refresh |
| **Template drift** | Group's default version, latest version, and effective version differ | Pin versions, emit a release manifest, and verify after changes |
| **Runtime drift** | Admin SSHs in and manually modifies packages on one machine | Use golden images/automation; replace the node with a standard build |

**Do not rely on tags or instance names as sole proof of version**: tags can be edited, whereas ImageId/template version combined with application query output provides stronger evidence.

## 12. Security configuration of Auto Scaling-created instances

Automatically creating many VMs can multiply **a single security flaw** very rapidly. Check configuration sources for:

- **Security group:** open only required ports to ALB/health sources; avoid allowing SSH from `0.0.0.0/0` to all nodes.
- **RAM instance role:** applications read OSS or write logs using short-lived credentials; never bake long-lived AccessKeys into images/user data.
- **Metadata access:** prefer token-based metadata security if OS/SDK/agent supports it; prevent unauthorized IMDS access via SSRF.
- **Disk encryption/KMS:** apply when disk/snapshot data protection is needed; ensure the ECS creation role has appropriate KMS permissions.
- **Image provenance:** verify publisher/owner and patches; restrict image sharing permissions with other accounts.
- **User data:** initialization data may be visible on multiple management surfaces; never place passwords, tokens, or certificate private keys there.
- **IAM/RAM audit:** track who modifies sources, default/effective versions, scaling policies, and images via ActionTrail.
- **Network egress:** new nodes may need access to repositories/OSS/DB; NAT/private endpoints and SGs must be accurate so bootstrap does not stall.

## 13. Availability, performance, and cost when choosing a configuration source

### 13.1 Why can scale-out still fail even with a valid image?

| Root cause category | Symptom | What to check |
| --- | --- | --- |
| ECS inventory exhausted | Cannot create required type/zone | Expand instance type candidates or zones per group policy |
| Insufficient quota | Scaling activity rejects adding VMs | ECS quota, EIP, ENI, disk, API rate quota |
| Image missing/unauthorized | Instance creation returns image error | ImageId exists, right region/account/permissions |
| Incompatible image | Fails to boot, different CPU architecture | Image OS, x86/Arm, drivers, disk type |
| Missing template parameter | Template creates fine, but scale-out fails | ImageId/type/SG and required fields in final combined config |
| Misconfigured network | Node Running but cannot reach ALB/RDS | VPC/vSwitch, SG, routes, DNS, NAT, outbound |
| RAM/KMS misconfigured | Disk creation or OSS/bootstrap read fails | ECS/Auto Scaling role and KMS permissions |
| Slow bootstrap | Machine Running but ALB Unhealthy | cloud-init, package registry, app logs, health grace |
| Overly tight capacity policy | Refresh lacks headroom to create before releasing | Min/Max uptime, quotas, stock, ALB capacity |
| Spot reclaimed | Nodes disappear during capacity cuts/reclaims | Spot strategy, on-demand fallback, and reserve headroom |

### 13.2 Illustrative cost estimate

For group `orders-api` with **min=2, expected=3, max=8**, assuming compute price **0.10 USD/hour/VM** and 30 days per month:

~~~text
Compute cost (3 ECS running 720 hours):
  3 × 720 × 0.10 = 216 USD/month

If permanently scaled to 5 ECS:
  5 × 720 × 0.10 = 360 USD/month

If "create before release" instance refresh temporarily adds 2 ECS
overlapping for 2 hours:
  2 × 2 × 0.10 = 0.40 USD additional compute cost (illustrative)
~~~

These figures **are not real Alibaba Cloud prices**. Total cost also includes system/data disks, snapshots/custom images, public egress/EIP, ALB, NAT, CloudMonitor/SLS, OOS, KMS, or other services; Spot pricing fluctuates and carries reclamation risk. When stopping/deleting nodes, costs for disks/snapshots or detached resources may continue depending on configuration.

For bursty workloads, choose **metric-based scaling rules or scheduled tasks** while keeping minimum nodes per SLO. Choosing only the cheapest image/config during inventory shortages can prevent timely scaling and cause higher downtime costs.

## 14. Comprehensive lab exercise

**Context:** the team deploys `orders-api` on Alibaba Cloud Singapore. There is an ECS scaling group with two vSwitches in two zones, **min=2, expected=3, max=8**, a public ALB, and an RDS instance inside the VPC. The current release uses image **A**; the team has prepared image **B** and wants to update all nodes without excessive disruption.

**Part A — Configuration source design**

1. Draw the diagram **scaling rule -> scaling group -> instance configuration source -> ImageId -> ECS instance -> ALB**.
2. State when to choose scaling configuration versus launch template; list at least **three key differences**.
3. Write a release manifest containing **commit**, **ImageId**, **ScalingGroupId**, **source type**, **LaunchTemplateId/version** if applicable, and **region**.
4. Sketch v1/v2/v3 of a launch template: v1 -> Image A; v2 -> Image B; v3 uses Image B with a changed instance type. Show that **default**, **latest**, and **effective** versions are three distinct concepts.

**Part B — Safe image change**

5. Explain why **Edit Image** on an active scaling configuration or changing the **effective template version** only causes newly scaled-out nodes to use B.
6. Propose an **instance refresh** plan to replace the three old nodes; specify the capacity policy and ALB health verification before releasing old machines.
7. Compare with **rolling update**: are machines replaced, are scaling activities temporarily suspended, and is the image in a launch template automatically updated?
8. Write rollback triggers when `/readyz` fails, HTTP 5xx rises, or RDS connection pool saturates; describe how to confirm successful reversion to image A.

**Part C — Limits and cost**

9. Suppose image B only supports Arm while the scaling configuration still selects x86 instance types; explain the failure mode and remediation.
10. Suppose zone A runs out of inventory; propose an instance type/vSwitch strategy so the group still scales out in zone B without dropping RAM/SG controls.
11. Calculate illustrative compute cost for expected 3 and expected 5 at **0.10 USD/hour** for a 720-hour month. Add the 2-VM, 2-hour overlap cost during refresh.
12. Propose a dashboard tracking **source version, image distribution, scaling activity failures, In Service count, ALB health, app errors, p95 latency, and billable items**.

### Suggested answers

- **Scaling configuration** has mandatory validation at creation and can be edited without immutable versions like templates; **launch template** creates new versions for changes and requires pinning an effective version.
- **Changing the configuration source** does not replace old VMs. Instance refresh **creates new VMs then releases old VMs** per capacity policy; rolling update **updates existing VMs in batches**.
- With a template source, **rolling update does not automatically update the image in the launch template**; template versions must be managed independently.
- **Images A/B must match the CPU architecture** and remain authorized for use in the target region.
- Illustrative compute cost is **216 USD/month** for 3 ECS, **360 USD/month** for 5 ECS; plus **0.40 USD** for the 2-hour overlap window, excluding other services.
- How to prove rollout completion: **every In Service instance** runs the approved ImageId/build and ALB/readiness/metrics meet SLO.

## 15. Official Alibaba Cloud documentation

The following documentation was referenced for features as of November 2026; before production deployment, verify limits and pricing by region:

- [Auto Scaling — Instance configuration source overview](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview-9) — comparison of scaling configuration and launch template, parameters, billing.
- [Auto Scaling — Manage scaling configurations](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-scaling-configurations) — Active/Pending, Modify/Enable/Export/Import, and limits.
- [Auto Scaling — Create scaling configurations for ECS](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-scaling-configurations-of-the-ecs-type/) — ECS launch parameters.
- [Auto Scaling — Use launch templates in scaling groups](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-launch-templates) — effective version, one template per group, Extend Launch Template.
- [ECS — Launch template overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-30) — immutable versions, default version, RunInstances usage.
- [ECS — Create a launch template](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-launch-template) and [Manage launch template versions](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-launch-template-version) — create, set default, and delete versions.
- [Auto Scaling — Update images in scaling configurations](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/update-images-in-scaling-configurations) — manual/automatic image update and snapshot costs.
- [Auto Scaling — Instance refresh](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/instance-refresh) — replacement, capacity policy, rollback.
- [Auto Scaling — Rolling update](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/rolling-update) — OOS batch update, standby, effect on source.
- [Auto Scaling — Manage lifecycle hooks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-lifecycle-hooks) — bootstrap before In Service.
- [Auto Scaling — Scaling group policies](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/scaling-policy) and [Expected number of instances](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/expected-number-of-instances) — instance distribution and target capacity.
