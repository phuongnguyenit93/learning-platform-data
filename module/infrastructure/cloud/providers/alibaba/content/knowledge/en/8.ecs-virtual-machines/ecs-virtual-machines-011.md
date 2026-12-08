# Creating a Golden Image and Redeploying ECS Servers on Alibaba Cloud

## 1. The Problem: How Do You Recreate Servers Without Manual Steps?

An enterprise operates the Orders application across multiple ECS instances on Alibaba Cloud. Initially, servers were set up manually with the JDK, monitoring agents, and security settings. Over time, each machine drifts to different package versions; operations can no longer tell which machines received security patches. When an ECS fails or a new runtime version is needed, rebuilding from scratch is slow, error-prone, and prolongs recovery.

The solution is a versioned, tested, and controlled **golden image**. From that image, the system can **launch new ECS instances** and shift traffic from old nodes to new ones. This is the *immutable infrastructure* model: replacing instances by version rather than patching live servers by hand.

In the **ECS Virtual Machines** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson covers the practical workflow:

1. Standardizing source configurations and image build methods.
2. Creating custom images from an ECS or using **Image Builder / CloudOps Orchestration Service (OOS)**.
3. Scrubbing machine-specific state and verifying boot, security, and the application.
4. Publishing a versioned image and using it to launch new ECS instances.
5. Replacing servers in a running system via **ALB, Auto Scaling**, or blue/green deployments.
6. Monitoring errors, preserving data, and rolling back when criteria fail.

This is more than clicking **Create Custom Image**: the critical goal is proving **a different instance can serve real business traffic from the released image**, using the new environment's networking, permissions, and data.

### 1.1. Learning Outcomes

After this lesson, learners can:

- Describe which components belong inside a custom image and which must be configured outside it.
- Design an automated, repeatable build pipeline that keeps AccessKeys and personal data out of images.
- Produce an image in `Available` status, validate with Image Check, and run smoke tests on a fresh ECS.
- Redeploy a single server, a manual server group, or an **ECS-type Auto Scaling group** using the right method.
- Distinguish **Instance Refresh** (launching new machines and gradually replacing old ones) from **Rolling Update** (updating images in place with restarts).
- Plan state/volume retention, health checks, open connections, and rollback criteria.
- Plan snapshot/image costs, Availability Zone capacity buffers, and least-privilege RAM permissions.

## 2. What Is a Golden Image? Scope of an ECS Copy

A **custom image** is an ECS image created by an account from an instance, snapshot, or valid image source. It captures disk data and OS metadata to initialize new servers with a consistent software baseline.

```text
Pinned Public OS Image
             |
             v
    Temporary Build ECS in Lab VPC
       + OS updates / hardening
       + JDK / runtime / agents
       + secret-free configs
             |
      Clean + Validate
             |
             v
  Custom Image "orders-base-v3"
             |
      Release / Approve
             |
       +-----+---------+
       |               |
       v               v
   New ECS A       New ECS B
  vSwitch AZ-A    vSwitch AZ-B
       |               |
       +-------+-------+
               |
          ALB server group
```

### 2.1. What Can an Image Contain?

| Component | Can Reside in Image? | Design Action |
| --- | --- | --- |
| Operating system, kernel, drivers | Yes | Pin a tested version |
| Packages, JDK, app, agents | Yes if installed on source machine | Record versions and checksums/build provenance |
| System disk | Yes, via associated snapshot | Ensure bootability and adequate disk size |
| Source ECS data disks | Can be captured alongside depending on creation method | Strictly audit for PII, databases, and secret files |
| Hostname, machine-id, SSH host keys, log files | May be cloned from source | Generalize and clean per OS guidelines, then boot test |
| AccessKeys, tokens, passwords in files | May be copied unintentionally | **Never bake into images; scan before release** |
| VPC, vSwitch, private IP, public EIP | Not cloned as live cloud network resources | Configure when launching the new ECS |
| Security Group, RAM Role, new key pair | Not automatically granted via image | Specify explicitly in launch template / launch request |
| ALB, DNS, Auto Scaling group, RDS/OSS | Not created from an image | Provision via IaC and separate service configs |

Per ECS documentation, creating a custom image from an instance snapshots its **system disk and associated cloud data disks**. Consequently, **capturing an image from a server holding customer data risks data leakage**, especially if shared across accounts. Images do not replace database-level consistent backups.

### 2.2. Images and Launch Configuration Are Separate Layers

To keep images reusable, separate:

- **Inside the image:** OS baseline, binaries/agents, runtime versions, common security settings, stable dependencies.
- **At ECS launch:** instance type, Region/AZ, VPC/vSwitch, Security Group, RAM Role, system/data disks, new hostname/credentials, User Data.
- **At runtime:** secrets, RDS/OSS endpoints, environment names, feature flags, dynamic config, and business data.

Baking `orders-prod-db.internal`, Production AccessKeys, or hardcoded source IPs into an image makes it unsafe to reuse across Dev, Staging, and Production.

## 3. Example Architecture: Orders App Across Two Availability Zones

Suppose an enterprise runs:

| Component | Illustrative Setup | Role |
| --- | --- | --- |
| Region | A Region with two suitable AZs | Deployment scope |
| VPC | `10.42.0.0/16` | Application network |
| vSwitch AZ A | `10.42.0.0/24` | Application ECS in AZ A |
| vSwitch AZ B | `10.42.1.0/24` | Application ECS in AZ B |
| ALB | HTTPS `443` listener, server group `orders-api` | Traffic entry point |
| ECS | 4 initial machines (2 per AZ), running `orders-api` | Stateless backend |
| RDS | HA setup per supported product/Region | Transactional data |
| OSS | Business file storage via endpoint and RAM Role | Object storage |
| SLS/CloudMonitor | Logs, metrics, alerts | Rollout observability |
| Auto Scaling | ECS-type scaling group (if used) | Provisions and replaces ECS from configs/versions |

```mermaid
flowchart TD
    C["Clients"] --> D["orders.example.com / DNS"]
    D --> LB["ALB HTTPS 443"]
    subgraph VPC["Orders VPC"]
      subgraph A["AZ A"]
        A1["ECS old-A / new-A"]
      end
      subgraph B["AZ B"]
        B1["ECS old-B / new-B"]
      end
      SG["Server group + health checks"]
      LB --> SG
      SG --> A1
      SG --> B1
    end
    A1 --> DB["RDS / OSS / shared services"]
    B1 --> DB
```

This diagram shows a **controlled version transition target**. RDS and OSS have separate deployments, endpoints, and HA; do not assume data replicates automatically simply because ECS spans two AZs.

**Critical condition:** old and new backends must process orders consistently while running side by side. If a new image applies a backward-incompatible database schema change, rolling back to old ECS instances may fail.

## 4. Defining Golden Image Standards Before Building

A sound image requires **provenance**, **reproducibility**, **acceptance criteria**, and an **owner**.

### 4.1. Image Specification Sheet

| Attribute | Example Value | Verification |
| --- | --- | --- |
| Name | `orders-java-base-2026.11.29-r1` | Versioned, never silently overwritten |
| OS | Supported Alibaba Cloud Linux | OS release/kernel/patch level |
| CPU architecture | x86_64 | Matches ECS instance family |
| Boot mode / drivers | Matched to target instances | UEFI/NVMe checks and boot test |
| Runtime | Team-approved JDK version | `java -version` |
| Agents | Monitoring, logging, security agents | Reports online to right account post-boot |
| Hardening | SSH, audit, time sync, package baselines | Security scan and checklist |
| Application | Specific build artifact (if baked in) | Git revision and smoke test |
| Sensitive data | None | Credential/secret scan and review |
| Image ID | Regional `m-...` ID | Recorded in release manifest |
| Owner | Platform team | Approver and maintenance schedule |
| TTL/version policy | Release schedule, EOL, and retention | Replacement, rollback, and deletion plan |

Never rely on a `latest` tag as version proof. In Production, record a **Region-specific immutable Image ID**, baseline version, and test record for every rollout.

### 4.2. Compatibility Requirements

Before capturing an image, verify CPU architecture, boot mode, OS support, cloud-init, drivers, and disks. An `x86_64` custom image will not automatically run on ARM ECS instances; older images may lack NVMe drivers or boot support for newer instance generations.

On Linux, check `fstab`, partitions, and boot services; on Windows, follow Sysprep/generalization guides from Alibaba Cloud and Microsoft when creating distributable images. Boot-test the image on the **actual target ECS type**, not only on the initial build host.

## 5. Preparing a Dedicated Build ECS

Create a temporary ECS in an authorized build account/environment. Avoid using a live Production server handling real transactions as an image source whenever possible.

### 5.1. Source Build Steps

1. Pick an official, supported public OS image; pin an approved image/version.
2. Pick a tight instance type, VPC/vSwitch, and Security Group; allow only required admin access.
3. Attach a RAM Role with just enough permissions for packages, artifacts, and test tools; never grant full account access.
4. Apply OS updates, runtime, agents, and audit configs via versioned scripts/IaC.
5. Verify services, app readiness, and connectivity to lab resources.
6. Archive package manifests, scan results, build timestamp, and config commit/release ID.

Example **read-only** verification commands on a Linux build host:

```bash
cat /etc/os-release
uname -r
java -version
lsblk -f
df -h
systemctl is-system-running
```

If `java` is missing, `java -version` failing signals an issue to fix before imaging. If an optional service isn't installed on the OS, that shouldn't fail the build; the pipeline must know which software is mandatory.

### 5.2. Keeping Source Machine Data Out of Published Images

Before capturing:

- Remove AccessKeys, private keys, tokens, CI/CD credentials, and test accounts from filesystems and logs.
- Check `.env` files, cloud CLI configs, kubeconfigs, SSH keys, shell history, and package caches per policy.
- Never bake default passwords, Production credentials, or customer data into system/data disks.
- Generalize machine identities, hostnames, SSH host keys, cloud-init state, and network leases per OS guidelines.
- Inspect `/etc/fstab` and device UUIDs so fresh ECS instances don't hang booting if data disk layouts differ.
- Stop active writers or ensure consistency before snapshotting if the source machine is changing.

**Never run generic OS-file deletion scripts blindly without knowing their effects.** Bad generalization commands can break booting. Prefer OS/vendor-supported workflows and verify with a fresh instance. Credential scanning is one verification layer, not a substitute for reviewing everything included in the image.

## 6. Creating a Custom Image from ECS

### 6.1. Console Workflow

Per ECS documentation **Create a custom image from an instance**:

1. Open **ECS Console → Instances**, choose the build host's Region/resource group.
2. Select the source instance, then **All Operations → Create Custom Image**.
3. Enter a versioned image name and concise build description; apply tags per policy.
4. Enable **Check After Creation** if supported; current documentation notes this option is checked by default.
5. Start creation; avoid stopping/starting/restarting the source instance while imaging is in progress, as that can fail the task.
6. Open **ECS → Images → Custom Images**, wait for **Available** status, and review Image Check results.
7. Only promote the version as a release candidate after it reaches `Available` and passes Image Check/boot tests.

Alibaba Cloud snapshots the source ECS's system disk and associated cloud data disks to build the image. For better consistency, you can **stop the source machine before capturing** when the workload permits; a temporary build host is ideal for this.

**Limitation to remember:** certain ECS types with local SSDs (such as i-series families per docs) do not support creating images from instances this way. Do not assume every disk/device can be captured into an image.

### 6.2. Creating an Image via Alibaba Cloud CLI

Example from ECS CLI documentation:

```bash
# Run in a lab environment with configured Alibaba Cloud CLI and proper RAM permissions.
# Replace placeholder IDs with an actual authorized ECS instance.
aliyun ecs CreateImage \
  --RegionId cn-hangzhou \
  --InstanceId i-bp1EXAMPLE \
  --ImageName orders-java-base-v3 \
  --Description "Golden image for Orders Java baseline"
```

The CLI returns `ImageId` and `RequestId` upon accepting the request, **which does not mean the image is Available yet**. Poll image status and Image Check results via console/API, then launch a test ECS. Region, InstanceId, and ImageName above are placeholders; never copy them into Production.

The build identity needs RAM permissions for `ecs:CreateImage`, snapshots, and resource Describe calls; if tags are enforced by policy, include valid tags on creation. Manage permissions via custom RAM policies rather than running pipelines with root AccessKeys.

### 6.3. Image Builder and OOS for Repeatable Pipelines

Manual builds work for labs but scale poorly. For Production, consider:

- **ECS Image Builder:** defines image templates with source images, build/validation components, and regional distribution, using dedicated service-linked roles and permissions.
- **CloudOps Orchestration Service (OOS):** automates image creation/updates using templates, temporary hosts, and lifecycle tasks such as OS/package refreshes per policy.
- **Packer + IaC/CI:** builds versioned images integrated with your existing test pipelines.

**Descriptive** pipeline model—not JSON/YAML to submit directly to the ECS API:

```yaml
pipeline: orders-golden-image
source: pinned-public-image-id
stages:
  - provision-temporary-build-ecs
  - patch-os-and-install-runtime
  - apply-hardening-and-observability-agents
  - run-functional-and-security-scans
  - scrub-secrets-and-generalize-machine-identity
  - stop-or-quiesce-build-host
  - create-custom-image
  - wait-for-image-available-and-check-result
  - launch-fresh-ecs-from-image
  - run-boot-smoke-network-and-deny-tests
  - approve-and-publish-image-id
  - release-temporary-build-resources
```

Automated pipelines must **fail closed**: if scans, boot tests, or smoke tests fail, never publish the image or replace Production instances.

## 7. Verifying the Image with a Brand-New ECS

A successful `CreateImage` task only proves an artifact was created; the real test is booting **a brand-new ECS from that artifact**.

### 7.1. Technical Acceptance Checks

| Step | Verification Method | Required Outcome |
| --- | --- | --- |
| Image status | Console/`DescribeImages` API | `Available`, expected Image ID and Region |
| Image Check | Inspect automated check results if enabled | Zero errors blocking boot/ECS creation |
| Launch new host | Select specific Custom Image ID, lab VPC, and vSwitch | Fresh ECS creates/starts cleanly |
| Boot | Inspect system logs, serial console, cloud-init | OS boots cleanly without waiting on missing disks |
| Identity | Check hostname, machine-id, SSH keys/credentials | Does not inherit build host identity/secrets |
| Network | Private IP, DNS, routes, Security Group | Matches the new ECS launch settings |
| IAM | RAM Role/STS and app permissions | Calls only permitted OSS/RDS APIs |
| Application | `/ready`, business smoke tests | HTTP/logic accurate; service auto-starts on reboot |
| Observability | Logs, agents, metrics, and tags | Telemetry arrives in the right account/environment |
| Cost/security | File/port/OS baseline scan | No secrets or unintended public ports |

Sample verification commands on the **new** ECS:

```bash
cat /etc/os-release
hostnamectl
ip -br address
lsblk -f
systemctl is-active orders-api
curl -fsS http://127.0.0.1:8080/ready
```

Service name `orders-api` and port `8080` are examples; substitute your real service. If the ECS uses cloud-init, you can run `cloud-init status --wait` when supported, yet avoid treating a cloud-init "done" state as a substitute for application smoke tests.

### 7.2. Separating "Machine Boots" from "Ready for Traffic"

A machine may boot cleanly while the app fails to read secrets or reach the DB. Never register into server groups or open traffic merely because ECS hits `Running`. Wait through:

```text
ECS Running
  -> User Data / cloud-init completes
  -> agents register and app starts
  -> /ready succeeds
  -> ALB health check Healthy
  -> only then admit to pool / ramp traffic
```

If Image Check flags boot or system issues, fix the image source, rebuild, and retest. OOS provides repair templates for some issues, though you must still validate a fresh ECS before publishing.

## 8. Server Redeployment Options

Not every "change image" operation behaves the same. Distinguish impacts on instance IDs, disks, IPs, and downtime:

| Option | New or Existing Machine? | Use Case | Things to Be Careful With |
| --- | --- | --- | --- |
| **Create new ECS from custom image** | New ECS, new instance ID | Labs, blue/green, manual replacement | Must configure VPC, SG, RAM Role, LB, disks |
| **Replace ECS via Auto Scaling Instance Refresh** | Launches new ECS and replaces old ones gradually | ECS-type scaling group version rollouts | Desired capacity, health checks, AZs, rollback, and cost |
| **Auto Scaling Rolling Update — Update Image** | Updates image on running instances in batches with restarts | When in-place updates via OOS are acceptable | Check disk/state and downtime; active template may need separate update |
| **Replace system disk / Reinitialize disk** | Operates on existing instance/disk per supported features | In-place OS recovery in specific cases | Can wipe system disk data; needs backups and downtime |
| **Run scripts/config management in place** | Keeps ECS, edits filesystem/runtime | Minor patches, emergency maintenance | Configuration drift, hard to roll back uniformly |

**Recommendation for stateless apps:** create new ECS instances from a golden image and replace old nodes in batches after health checks. Never treat replacing a system disk as a "zero-data-loss image swap" without explicitly confirming impacts on disks, applications, and dependencies.

## 9. Manual Blue/Green Deployment with ALB

Used when Auto Scaling is not active or to demonstrate an explicit rollout flow. **Blue** runs image N; **Green** runs image N+1.

### 9.1. Rollout Sequence

1. **Lock restore points:** business data, ALB config, image N, current server group, listeners, certificates, and Blue ECS list.
2. **Create Green:** from Image ID N+1, launch ECS instances across AZ A/B with environment-specific VPC/vSwitches, SGs, RAM Role, and user data.
3. **Bootstrap and accept:** check boot, app readiness, dependencies, TLS/HTTP, and permissions; keep traffic closed.
4. **Register Green:** add to a new or shared server group per strategy; wait for `Healthy` under controlled weights/routes.
5. **Canary:** send a small slice of requests to Green if weighted forwarding is supported; watch real HTTP metrics, not just instance status.
6. **Ramp:** increase Green traffic in stages, ensuring each AZ retains capacity and Blue stays ready for rollback.
7. **Drain Blue:** stop sending new requests, allow active connections to drain per policy, and release Blue ECS instances only after a soak/approval window.
8. **Close rollout:** archive image/version mapping, post-rollout metrics, final config, and cleanup schedule.

```mermaid
flowchart TD
    A["Build & approve Image N+1"] --> B["Create Green ECS (AZ A + AZ B)"]
    B --> C["Boot and smoke tests"]
    C --> D{"All tests pass?"}
    D -->|No| E["Discard Green; keep Blue serving"]
    D -->|Yes| F["ALB health check then canary"]
    F --> G{"Error/latency within thresholds?"}
    G -->|No| H["Route back to Blue; investigate"]
    G -->|Yes| I["Increase Green traffic"]
    I --> J["Drain Blue and retain rollback window"]
    J --> K["Approve release and decommission Blue"]
```

### 9.2. Keeping the Hostname Unchanged When Replacing Servers

With an ALB, `orders.example.com` normally resolves to the **ALB's DNS name**, while ECS instances sit behind it in a server group. Swapping ECS/server groups behind ALB requires no public CNAME change, avoiding DNS TTL/cache delays during version cutovers behind the same entry point.

Do not tie clients directly to an old ECS's static public IP when an ALB fits: new ECS instances receive different private/public IPs and instance IDs. Services requiring fixed addresses need dedicated EIP/ENI/DNS/connection draining designs checked for compatibility beforehand.

### 9.3. Data Consistency While Blue and Green Run Together

Both versions may write to RDS, consume queues, and emit events concurrently. Therefore:

- Keep database migrations **backward-compatible** during overlap windows.
- Ensure idempotency, retries, and event ordering to prevent duplicate orders or payments.
- Never store unique sessions or uploads solely on Blue's disk; move them to shared storage with proper permissions.
- If cronjobs/workers run in both colors, enforce single-leader coordination or queue/lock mechanisms.
- Rolling back the application does not roll back data already written while Green was active.

## 10. Auto Scaling Instance Refresh for ECS Groups

For an **ECS-type scaling group** managing multiple instances, Alibaba Cloud supports **Instance Refresh**: launching instances from the target configuration/image and progressively replacing old ones. Per 2026 documentation, this is an **instance-replacement** mechanism, distinct from **Rolling Update** which updates images in place.

### 10.1. Preparing the Target Configuration

Suppose the scaling group has:

```text
Scaling Group: orders-prod-asg
Desired Capacity: 6
Minimum Capacity: 4
AZ A / AZ B: configured via corresponding vSwitches
Current Image: orders-base-v3 (ImageId A)
Target Image:  orders-base-v4 (ImageId B)
ALB server group: orders-api
```

**Before starting refresh:**

1. Verify Image B is `Available` and passed boot, security, and app readiness checks.
2. If using a **scaling configuration**, create a new config referencing Image B; avoid overwriting the old config directly so you can compare/roll back.
3. If using a **launch template**, create a new version with Image B and updated settings; verify the scaling group points to the target version.
4. Check vSwitch setup across at least two AZs, free IP capacity, ECS quotas, and scale-out capability.
5. Verify ALB/server group integration and health checks; never route traffic to new machines before app readiness.
6. Define minimum healthy capacity, min/max percentages during refresh, and temporary surge cost limits.

### 10.2. Running Refresh

In the Auto Scaling Console, open the scaling group, go to **Instance Refresh**, select the target image/scaling configuration or launch template version, choose the execution strategy, verify policies, and click **Start Refresh**.

Per documentation, Instance Refresh may temporarily push instance counts above or below desired capacity depending on settings; as new instances pass readiness, old ones are released gradually. Scaling activities can still interact during refresh. **This does not guarantee zero-downtime rollouts** unless health checks, databases, capacity buffers, and draining are properly engineered.

Example discussion parameters:

| Attribute | Illustrative Value | Risk to Evaluate |
| --- | --- | --- |
| Desired capacity | 6 ECS | Can the surviving AZ absorb load if one AZ fails? |
| Max capacity | 9 ECS | Quotas/IPs and surge cost during replacement |
| Min capacity / healthy policy | Maintain at least load-handling floor | Avoid releasing too many ECS instances per batch |
| Target image | `orders-base-v4` | Exact Image ID and Region? |
| Instance warmup / health | Long enough for app/agents to start | ECS Running precedes app Ready |
| Rollback condition | Approved error, latency, timeout thresholds | Measurable telemetry and designated approver |

These figures are hypothetical, not API fields or Auto Scaling defaults; Min/Max settings in the refresh UI must follow current product documentation.

### 10.3. Pause, Cancel, and Roll Back Are Not the Same

Per **Auto Scaling: Instance refresh** documentation:

- **Pause:** suspends orchestration of the refresh; an instance already launching may finish its current step.
- **Resume:** continues a paused refresh.
- **Cancel:** stops the task; **does not undo** instances already replaced during refresh or scale-out.
- **Roll Back:** triggers reverting to the prior config/image per supported features; still verify final state and data compatibility.

**Never equate Cancel with Roll Back.** A scaling group canceled mid-refresh may run **mixed image versions**; inventory `Instance ID → Image ID` before closing the incident.

### 10.4. Instance Refresh vs. Rolling Update

| Feature | Instance Refresh | Rolling Update — Update Image |
| --- | --- | --- |
| Mechanism | Launches new ECS instances and replaces old ones sequentially | Updates image on in-service ECS instances in batches with restarts |
| Instance identity | New Instance IDs upon replacement | Modifies existing instances |
| Disk/state impact | Requires migrating/externalizing state before replacement | Carefully check system disk replacement and existing data |
| Best fit | Immutable infrastructure, stateless apps | Cases needing in-place updates via OOS/Auto Scaling |
| Rollback | Via refresh controls and previous image/config | Via supported rollback/upgrade mechanisms with own downtime |
| Launch template note | Creates new version and applies to scaling group | Per docs, rolling image updates do **not** auto-update launch templates; update manually |

Avoid Rolling Update on systems keeping sole copies of data on the system disk without backups/recovery. In Production, confirm exact task semantics at execution time and test on an equivalent lab group first.

## 11. Single-ECS Redeployment

An application without ALB/Auto Scaling is harder to replace with zero downtime. Use this sequence:

1. Back up required data/disks and document current DNS/EIP setup.
2. Launch a new ECS from Image B in the same VPC/network; leave the old ECS untouched.
3. Configure Security Group, RAM Role, app endpoints, new hostname, and SSH credentials.
4. Test HTTP(S), DB connectivity, logs, permissions, and data.
5. Shift ingress from old ECS to new ECS via **ALB** if available, or reassign EIP/DNS per supported rules with TTL/rollback planning.
6. Retain the old ECS briefly for rollback, then clean it up after confirming stability.

Choosing an in-place OS update via system disk replacement or reinitialization is a **different operation**: evaluate downtime, backups, and exactly what gets overwritten. Never assume swapping an image preserves old system disk contents.

For self-managed databases on ECS, plan data migration or replication via database-native tools rather than simply snapshotting a live writing DB as a custom image and treating it as complete DR.

## 12. Versioning, Releasing, and Rolling Back Images

A reliable release process maintains an **image release manifest**. Example:

```yaml
# Illustrative metadata only, stored in a release tracking system.
release: orders-api-2026.11.29
region: cn-hangzhou
image:
  id: m-example-image-v4
  version: orders-base-v4
  source_os: Alibaba-Cloud-Linux
  build_revision: git-commit-example
  security_scan: passed
  boot_test: passed
deployment:
  strategy: instance-refresh
  previous_image_id: m-example-image-v3
  target_scaling_group: orders-prod-asg
  rollback_owner: platform-oncall
  application_smoke_test: passed
```

The `ImageId` values here are placeholders, not real resource IDs, and this YAML is not an API schema.

### 12.1. Versioning and Image Family

ECS offers **Image Family** to group related custom images; some launch commands can pick the newest `Available` image in the family. That is convenient for Dev, yet risky if Auto Scaling launches Production nodes immediately after an unapproved image appears. In Production, pin Image IDs or govern version promotion and image selection with strict approval gates.

**Deprecating an image does not alter the OS of already-running ECS instances.** Upgrading live machines requires rollout/refresh, and rolling back requires restoring the prior Image ID in launch configs or replacing instances accordingly.

### 12.2. Rollback Principles

Safe rollback requires:

- Keeping Image N and manifest/launch template/scaling configuration N usable.
- Retaining backups/snapshots and image access permissions within retention rules.
- Separating app rollback from DB rollback and rejecting backward-incompatible schema migrations without a plan.
- Tracking which ECS instances were replaced, are initializing, or still run the new version.
- Defining failure thresholds, approvers, decision deadlines, and runbooks tested under load.

**Do not immediately delete Image N** upon releasing N+1; equally, do not retain every snapshot forever with zero recovery value. Tune retention around SLOs, DR, audits, and storage costs.

## 13. Security and Permissions Across the Entire Lifecycle

| Activity | Related Permissions / Resources | Risks to Prevent |
|---|---|---|
| Launch build ECS | ECS, VPC, disks, SGs | Unneeded public instances, misconfigurations |
| Install software | OSS/artifact repo, package mirrors | Supply-chain tampering and unvetted packages |
| Create custom image | `ecs:CreateImage`, snapshots, Describe APIs | Images containing secrets; untagged untraceable images |
| Testing | Lab ECS launches, RAM Roles, networking | Testing in Production or overly broad permissions |
| Share image | ECS image sharing / Resource Sharing | Distributing images containing credentials or PII |
| Deployment | ECS `RunInstances`/launch template, Auto Scaling, ALB | Scaling the wrong Image ID or widening network rules |
| Rollback | Modifying rollouts, routes, scaling configs | Swapping wrong server group or rolling back to vulnerable images |
| Cleanup | ECS/images/snapshots | Deleting actively referenced images or keeping costly orphan snapshots |

Separate **builder role**, **image approver**, **deployer role**, and **security auditor**. Use RAM Roles with STS for pipelines where supported, avoiding hardcoded long-term AccessKeys. Restrict who can call `CreateImage`, `ModifyImageSharePermission`, or modify Production launch templates.

Treat snapshots and images containing filesystems as **sensitive artifacts**, equivalent to copied system data. Enable disk/image encryption using approved ECS/KMS capabilities, manage keys and key permissions, and do not assume encrypted images can be shared and copied across every Region automatically.

## 14. Monitoring and Cost Control During Server Replacement

### 14.1. Signals to Watch

| Metric Group | What to Observe | Meaning |
| --- | --- | --- |
| Build pipeline | ECS/image build time, task failure rate | Measures repeatability |
| Image | `Available` status, Image Check, snapshot size | Prevents publishing broken artifacts |
| Fresh ECS | Boot time, cloud-init, service startup | Application readiness |
| ALB | Healthy backend count, 5xx, p95/p99 latency, request rate | Detects faulty rollouts |
| Auto Scaling | Refresh state, instance count per Image ID, healthy capacity | Prevents unintended mixed versions |
| Database | Connection errors, latency, locks, failover | Confirms business data stability |
| Application | Successful orders, payment errors, queue lag | End-to-end quality |
| Security | CVEs, secret scans, key misuse, audit logs | Image risk governance |
| Cost | Build ECS, parallel old/new nodes, disks, snapshots | Prevents avoidable spend |

Define measurable **go/no-go** criteria, e.g., "5xx rate stays below the service-approved threshold across an observation window," "at least N healthy backends per AZ," and "synthetic order transaction succeeds." `N` is not an Alibaba Cloud default; determine it from load testing and business demand.

### 14.2. Easily Overlooked Costs

- Unreleased **temporary build ECS instances** and disks.
- Snapshots created alongside custom images; storage continues billing **even after the build host is deleted**.
- **Parallel old and new ECS instances** running during blue/green or Instance Refresh (temporarily exceeding desired capacity).
- Large data disks/images inflating snapshot, cross-Region copy, and bootstrap costs.
- Commercial OS licenses inherited from source images, network/EIP fees, ALB, SLS/CloudMonitor, or security services.

Per ECS documentation, snapshots referenced by an image cannot be deleted directly while the image still references them. To clean up, evaluate dependencies and delete the image per policy; never bulk-delete images without checking Auto Scaling, launch templates, and DR needs.

## 15. Common Errors and Investigation

| Symptom | Common Causes | Resolution |
| --- | --- | --- |
| `CreateImage` fails | Unsupported local SSD ECS, missing snapshot/tag permissions, disk error, instance mutated mid-capture | Inspect request ID/logs, instance type, and RAM permissions |
| Image `Available` yet new ECS fails to boot | Bad `fstab`, wrong boot mode/driver, broken generalization | Run Image Check/boot test, inspect serial logs, rebuild |
| New ECS shares source hostname/SSH keys | Machine identity not scrubbed | Generalize per OS guidelines; do not publish broken version |
| New ECS runs, fails to join ALB | Unregistered target, failed readiness, SG blocking probes | Inspect server group, health checks, security controls |
| New servers cannot reach OSS/RDS | Role/network/endpoints omitted at ECS creation | Verify RAM Role, policies, and target environment routes |
| Auto Scaling launches new machines with old image | Active scaling config/launch template version not updated | Verify target config and Image ID on new nodes |
| Instance Refresh running, app failing | Boots cleanly yet not ready, short warmup, low AZ capacity | Pause/roll back per workflow, inspect app + LB metrics |
| Canceled refresh leaves two versions in group | Cancel does not undo already-replaced servers | Audit inventory and restore uniform desired config |
| Rolling Update causes service outage | In-place image updates restart live instances | Prefer instance replacement for stateless workloads |
| Image rollback doesn't fix orders | Schema/data already mutated or out-of-sync transactions | Execute coordinated app+data rollback, not Image ID swap alone |
| Snapshot cost keeps rising after deleting build ECS | Custom images and their snapshots still exist | Check retention and dependencies before deleting |
| Machines launched in wrong AZ | Scaling group/vSwitch/capacity settings misaligned | Check placement, quotas, IPs, and Auto Scaling strategy |

### 15.1. Diagnostic Chain from Image to Request

```text
Image Source / Build Artifact
   -> Custom Image Available?
   -> Fresh ECS boots cleanly?
   -> User Data / cloud-init succeeds?
   -> App /ready returns healthy?
   -> ALB target Healthy?
   -> Real request succeeds?
   -> DB/OSS/queue authorized and consistent?
```

Collect `Account ID`, `Region`, `Image ID`, `Instance ID`, `Scaling Group ID`, task/Request ID, ALB status, and timestamps. Never lump quota, DNS, RAM, network, or app bugs into "the image is broken" without isolating the failing layer.

## 16. Practice Exercise: From Golden Machine to New Image Rollout

### 16.1. Context

The Orders app runs behind an ALB across an ECS group in two AZs, backed by RDS for transactional data. The team wants to upgrade from `orders-base-v3` to `orders-base-v4` with an updated Java runtime and agents, without changing public hostnames or losing data.

All ECS creation/deletion or refresh actions must run in an **authorized lab**. If lacking quotas or budget, use simulated configurations, build runbooks, and mocked logs/metrics, explicitly noting that live empirical testing was not performed.

### 16.2. Tasks

1. **Survey:** inventory ECS instances, AZs, VPC/vSwitches, ALB/server groups, RDS, Image IDs, RAM Roles, and data currently on local/system disks.
2. **Define image:** specify supported OS, architecture, JDK version, agents, and security baselines. Explicitly list data/secrets banned from the image.
3. **Build:** launch a lab build ECS from a public/base image, install configurations, run checks, scrub machine identity, and create a new custom image.
4. **Verify artifact:** wait for `Available`, review Image Check results, and archive the manifest and scan results.
5. **Boot test:** launch another ECS from the new image with fresh SSH credentials/RAM Role; verify boot/network, `/ready`, logs, and permitted OSS/RDS calls.
6. **Manual replacement:** create Blue/Green server groups or an appropriate target swap plan, shift traffic in stages, and monitor errors/latency.
7. **Auto Scaling:** design or test Instance Refresh on an ECS-type scaling group with the new image/config version; define minimum healthy capacity and rollback triggers.
8. **Failure drill:** break readiness on one new lab ECS and observe ALB keeping new traffic off the unhealthy target; test pause/rollback per lab capabilities.
9. **Data:** describe how old and new versions share RDS and how to keep data migrations backward-compatible.
10. **Cost:** calculate build host, snapshots, parallel Blue/Green ECS, disks, and ancillary fees; plan resource cleanup.

### 16.3. Acceptance Matrix

| Test | Action | Pass Criterion |
| --- | --- | --- |
| T01 | Create image from lab build ECS | Custom image `Available` with Image ID and build manifest |
| T02 | Image Check + ECS boot test | Fresh host boots cleanly with zero disk/driver/boot errors |
| T03 | Inspect secrets and machine identity | No keys/secrets/fixed hostname carried over from build host |
| T04 | Verify `orders-api` and `/ready` | Returns healthy with expected Java/runtime version |
| T05 | Register Green in ALB | Only Healthy backends receive requests per policy |
| T06 | Phased traffic shift Blue→Green | HTTP and business metrics within SLO thresholds |
| T07 | Break one Green backend (lab) | Unhealthy target drained/excluded; healthy Blue/Green nodes keep serving |
| T08 | Trial Instance Refresh | New ECS uses Image B; AZ/targets/counts match policy |
| T09 | Trial stop/cancel then rollback | Confirm Cancel is not confused with Roll Back; image inventory uniform afterward |
| T10 | Clean up temporary images/hosts | Recovery version preserved; no orphaned snapshots/compute beyond retention |

### 16.4. Short Runbook Template

| Phase | Action | Owner | Exit Gate |
| --- | --- | --- | --- |
| Preflight | Lock Image A, Image B, data, quotas, dashboards | Platform + SRE | Approvals and rollback plan ready |
| Build & Validate | Image Builder/OOS, Image Check, fresh ECS smoke test | Platform | Artifact + tests PASS |
| Staging | Update Staging ECS with Image B | App team | API, DB, auth, latency PASS |
| Canary | Shift small traffic slice to Green | SRE | Error thresholds not breached |
| Rollout | Ramp traffic or run Instance Refresh | SRE/Platform | Sufficient healthy capacity per AZ |
| Decision | Observe metrics, decide keep or roll back | Incident lead | Recorded go/no-go evidence |
| Cleanup | Drain old nodes, manage snapshots, release temp resources | Platform/FinOps | No dependencies outside rollback window |

**Deliverables:** build/redeployment diagram, source/target Image ID mapping, manifest, secret-scrub checklist, Image Check logs, boot/smoke test logs, ALB/Auto Scaling configs, SLO and cost report, and rollback record.

## 17. Pre-Production Checklist

- [ ] Image built from a supported OS matching Region, architecture, boot mode, and instance family.
- [ ] Build pipeline has versioning, ownership, manifest, reproducible config, and security scans.
- [ ] Zero AccessKeys, secrets, SSH private keys, customer data, or stale machine identities remain.
- [ ] Image is `Available`, passes Image Check, and passes boot/smoke tests on a **fresh** ECS.
- [ ] Application fetches secrets and environment configs via RAM Role/STS or equivalent secure mechanisms, never baked in.
- [ ] VPC/vSwitch, Security Group, ALB, RDS, OSS, and deployment permissions are configured outside the image.
- [ ] At least two AZs for HA workloads; surviving capacity handles load during rollouts and AZ loss.
- [ ] Blue/green, draining, timeouts, and request/state handling have been tested.
- [ ] Auto Scaling references the right Image ID or launch template/scaling config version; differences between Instance Refresh and Rolling Update are understood.
- [ ] Image/config N kept for rollback alongside DB compatibility plans and old-ECS retention schedule.
- [ ] Metrics, logs, alerts, and business rollback thresholds exist rather than relying only on ECS `Running`.
- [ ] Plans exist to clean up build ECS, unused snapshots/images, and control license/network fees.

## 18. Official Alibaba Cloud References

Cross-check official documentation against your Region, version, and account permissions:

- [ECS — Create a custom image from an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-custom-image-from-an-instance) — capturing cloud disks, Image Check, `Available` state, data consistency, and snapshot billing.
- [ECS — Create an instance from a custom or shared image](https://www.alibabacloud.com/help/en/ecs/user-guide/create-an-ecs-instance-by-using-a-custom-image) — launching fresh ECS, `ImageId`, and Region limits.
- [ECS — Create an image template and run an image building task](https://www.alibabacloud.com/help/en/ecs/user-guide/create-an-image-template) — Image Builder, components, and version distribution.
- [ECS — Use OOS to update a custom image](https://www.alibabacloud.com/help/en/ecs/user-guide/update-a-custom-image) — temporary build hosts and refreshing custom images.
- [ECS — Custom images overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-36) — creation sources, copying, sharing, and lifecycle.
- [ECS — Manage instances via Alibaba Cloud CLI](https://www.alibabacloud.com/help/en/ecs/developer-reference/create-and-manage-an-ecs-instance-by-using-cli-commands/) — `CreateImage`/`RunInstances` examples.
- [Auto Scaling — Instance refresh](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/instance-refresh) — batch replacement, pause, cancel, and rollback.
- [Auto Scaling — Rolling update](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/rolling-update) — in-place image updates and scaling/launch template effects.
- [ECS — Use a custom image to replicate ECS across regions](https://www.alibabacloud.com/help/en/ecs/user-guide/use-the-snapshot-and-image-features-to-migrate-instance-data) — copying images to new Regions and launching ECS.

**Implementation note:** ECS names, Regions, Image IDs, application versions, capacity tables, and commands here are examples only. Image Builder/OOS features, Instance Refresh, supported image/disk types, quotas, and pricing vary by Region and edition. Before live rollout, verify current Alibaba Cloud documentation and test in an authorized account; **completing image creation alone does not guarantee safe application redeployment**.
