# Choosing Public, Custom, and Shared Images in Alibaba Cloud ECS

## 1. Problem Statement and Learning Objectives

A development team needs to deploy the Orders application on Alibaba Cloud. In a test environment, an ECS machine initialized with the latest Ubuntu may be enough. When moving to Production, the organization wants dozens of machines with the same operating system, monitoring agents, security configuration, runtime version, and recoverability. Another team needs to use the exact system configuration approved by the Platform team while deploying inside a **separate Alibaba Cloud account**.

These three needs lead to three common types of **ECS images**:

- **Public image:** an operating system image provided by Alibaba Cloud, suitable when you need a trusted OS to begin configuration.
- **Custom image:** an image created or imported by the organization, used to reproduce a standardized environment.
- **Shared image:** a custom image from another Alibaba Cloud account shared with your account; suited for distributing standard images across accounts.

In the **ECS Virtual Machines** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, image selection is the foundation for operating ECS alongside VPC, OSS, RAM, databases, containers, serverless, and event systems. A suitable image enables fast, consistent provisioning and reduces configuration drift, yet still requires managing OS updates, access permissions, data protection, monitoring, and costs.

After this lesson, learners can:

1. Distinguish the origin, ownership, support responsibility, limits, and costs of public, custom, and shared images.
2. Select an image based on operating system, support lifecycle, CPU architecture, boot mode, drivers, Region, disk, licensing, and security requirements.
3. Build a process to create a **golden image** from a standard ECS, scrub sensitive information, validate, and manage versions.
4. Share images securely between accounts, understanding the relationship between share permissions and copying to another Region.
5. Test images using a fresh ECS before introducing them into Auto Scaling or Production systems.
6. Design update, deprecation, rollback, and image/snapshot cost tracking processes across multiple environments.

## 2. What Is an ECS Image, What Does It Contain, and What Does It Exclude?

An **image** is a template for initializing the operating system and disk state of an ECS. When creating an ECS, the service uses the selected image to build the system disk and any data disks included in the image under supported configurations. An image can contain the OS, packages, libraries, applications, configurations, and data on the source disks.

```text
Selected Image
  |
  +-- Operating system / kernel / drivers
  +-- System disk contents
  +-- Data disk snapshots (if included in the image)
  +-- Pre-installed runtime / packages / agents
  +-- Configurations and files present in the disk image
  |
  v
Create a New ECS in a Region
  |
  +-- New Instance ID
  +-- VPC / vSwitch / private IP per the new creation
  +-- Security Group / RAM Role / key pair per ECS creation config
  +-- System disk / data disks from the image
```

An image **is not a complete copy of the cloud resources surrounding an ECS**. Creating an ECS from an image does not automatically copy the VPC, vSwitch, security group, public IP/EIP, RAM Role, DNS records, ALB targets, Auto Scaling rules, or RDS/OSS configurations. The new machine typically receives a new instance ID, network interface, and IP address. Secrets, tokens, or fixed hostnames sitting inside the image filesystem **may be copied** if not cleaned beforehand.

### 2.1. How Does an Image Differ from a Snapshot and a Backup?

| Concept | Role | When to Use |
| --- | --- | --- |
| **ECS image** | Boot template for creating new ECS instances, containing OS information and associated snapshots | Cloning environments or provisioning standardized machines |
| **Disk snapshot** | Point-in-time capture of disk data | Restoring a disk or serving as the source to create an image |
| **Application/database backup** | Business data, transaction logs, consistent backups | Recovering accurate data and meeting RPO/RTO targets |
| **Infrastructure as Code** | Declarative definition of cloud resources, networking, permissions, ECS, ALB | Recreating the infrastructure surrounding the image |
| **User data/cloud-init** | Customizing a machine at boot time per environment | Injecting parameters, registering agents, configuring hostnames or services |

An image stores snapshots of associated disks, but **does not replace a backup of a running database**. Capturing an image from an ECS with an actively writing DB may only achieve point-in-time disk-level consistency and does not guarantee application-level transaction recovery. For stateful workloads, separate quiesce/stop, backup, and recovery mechanisms must be defined.

## 3. Comparing the Three Main Image Types

| Criterion | Public Image | Custom Image | Shared Image |
| --- | --- | --- | --- |
| Origin | Official OS distributions released by Alibaba Cloud | Created by your own account from an ECS/snapshot, imported externally, or built via an image pipeline | A custom image shared by another Alibaba Cloud account |
| Purpose | Initialize a clean OS to install applications | Standardize OS, software, configurations, and reuse | Share a common baseline across accounts/units |
| Content management rights | Users do not modify the original public image | Owner manages versions, sharing, copying, and deletion per permissions | Recipients cannot modify/delete the owner's original image |
| Regional distribution | Choose an available public image in the Region | Created in one Region; must be copied to use elsewhere | Shared directly to accounts in the same Region; cross-Region requires a copy step |
| Updates | Alibaba Cloud may release new public OS image versions | Owner builds and releases new versions | Owner updates and distributes; recipients must track which version they use |
| Security | Official public source with OS checks, though server owners must still patch the OS | Depends on build process, hardening, scanning, and secret scrubbing | Must vet the source, contents, and sharer |
| Support | Depends on OS/vendor/support lifecycle; Alibaba Cloud Linux has direct support | Depends on OS source and installed software; custom images do not expand default support scope | Alibaba Cloud does not guarantee the integrity/security of shared images; recipients coordinate with the image owner |
| Cost | ECS, disk, network, and possible OS license fees | Snapshot storage, inherited license fees if based on commercial OS, and build host costs | Sharing itself usually incurs no fee, though ECS instances using paid images still incur image/license fees |
| Typical use case | Labs, proof of concept, simply configured servers | Production golden images, Auto Scaling, uniform environments | Platform account providing standard images to Dev and Prod accounts |

**Do not confuse with two other types:** ECS also offers **Marketplace images** published by Alibaba Cloud or software vendors with bundled apps/licenses, and **Community images** published by the community. Those two have distinct supply chains, usage rights, terms, and risks; they are not the three primary choices in this lesson. Official ECS **Public** images also differ from broadly published *Community* images.

## 4. When to Choose a Public Image?

### 4.1. Characteristics and Examples

Public images are published by Alibaba Cloud for ECS, including **Alibaba Cloud Linux**, popular Linux distributions, and Windows Server; the available catalog depends on the Region, instance architecture, and OS lifecycle. Public images are appropriate when you need a fresh operating system, install software during provisioning, or want to follow the closest upstream baseline.

Examples:

- A Java team selects a supported **Alibaba Cloud Linux** public image, then installs the JDK, monitoring agents, and the application via automation.
- A .NET Framework team on Windows chooses a Windows Server public image matching their application and licensing.
- A Linux testing team needing a supported Ubuntu or Debian release picks an available version in the Region instead of starting from an outdated custom image.

**Public images are not free by default.** Under ECS billing rules, some commercial operating systems such as Windows Server, Red Hat Enterprise Linux, and SUSE Linux Enterprise Server carry license fees depending on the Region and edition. Total ECS cost also depends on instance type, EBS/cloud disk, Internet traffic, and surrounding resources.

### 4.2. Things to Verify

1. **Operating system lifecycle:** Does the OS still receive security patches, kernel updates, and supported drivers? Avoid **End of Life (EOL)** releases without a risk mitigation plan.
2. **Application compatibility:** JDK/.NET, libc, package manager, backup/monitoring agents, kernel requirements, and libraries.
3. **Virtual hardware compatibility:** x86_64 vs. ARM/YiTian, AMD/Intel, instance generation, UEFI/BIOS, and instance type NVMe requirements.
4. **Operational characteristics:** cloud-init, init/service manager, guest agents, SSH/RDP, timezone configuration, and system certificates.
5. **Licensing and support:** How commercial OS licensing and support channels work, and which images remain vendor-maintained.
6. **Image version:** public images may be updated by Alibaba Cloud; pin a tested Image ID/version in Production to prevent unintended OS changes when recreating instances.

Do not pick an OS by name alone. For instance, a public image suitable for x86 instances may not boot on ARM instances; a machine requiring UEFI/NVMe may hide older images lacking the required boot mode/drivers. If an image does not appear during ECS creation, check the **Region and instance type** before assuming the image was deleted.

### 4.3. User Responsibility for Updates

Alibaba Cloud releasing a new public image **does not automatically update** running ECS instances created from an older image. Operators must establish patch management, configuration control, RAM permissions, Security Groups, logging, and backup workflows. A public image is a trusted starting point; Production systems still require hardening and monitoring.

## 5. When to Choose a Custom Image?

A **Custom image** is appropriate when multiple ECS instances need identical OS and software state, faster boot-time setup, or strict control over the operational baseline.

Example configuration layers of a golden image:

```text
Public Image (OS baseline)
          |
          v
Temporary Build ECS
  ├── Update packages, security patches
  ├── Install runtime JDK / agent monitoring
  ├── Apply OS hardening, configure audit
  ├── Verify cloud-init / boot / network behavior
  ├── Security scan, remove secrets, generalize machine
          |
          v
Custom Image: orders-base-v2026-11-29
          |
          +-- ECS Dev / QA
          +-- ECS Prod / Auto Scaling
          +-- Cross-region copy when needed
```

### 5.1. Ways to Create a Custom Image

Alibaba Cloud ECS supports common creation methods:

| Source | Creation Method | Suitable For | Risks to Watch |
| --- | --- | --- | --- |
| Existing ECS instance | **Create Custom Image** from the instance; the system snapshots associated cloud disks | Cloning a standard server or configured environment | Machine may retain private data/tokens/hostnames; impact of unflushed data |
| System disk snapshot | Create an image from a system disk snapshot, optionally including data disk snapshots as supported | Restoring a baseline or building an image from a point in time | Snapshot must be valid, from the right source and Region; app consistency |
| Imported image | Import from on-premises/other clouds per ECS format and requirements | Lift-and-shift, specialized internal OS | Drivers/boot mode, cloud-init, licensing, networking, and bootability |
| Image build pipeline | Use **Image Builder**, **OOS**, or Packer with versioned configuration steps | Repeatable golden images, auditing, and automated releases | Pipeline and build permissions must be secured like a software supply chain |

When creating an image directly from an ECS, Alibaba Cloud creates snapshots for the system disk and associated cloud disks. You can **stop the instance before creation** to improve data consistency; if stopping is not possible, design quiesce/backup steps and understand the limits. Do not start/stop/reboot the source machine while the image is being created, as this may cause the task to fail. Some instance types using local SSDs/local disks have restrictions and do not support these image/snapshot operations.

**Do not capture a Production machine containing customer data as a golden image for sharing.** Spin up a dedicated build machine from a public image, install only software and configurations free of business data; fetch dynamic data from other services at startup using an appropriate RAM Role.

### 5.2. "Immutable" Images and the Role of User Data

In an **immutable infrastructure** model, each image version is a traceable input artifact. When updating the Java runtime or security packages, the pipeline builds a new image, tests it, and replaces ECS instances via rolling/blue-green deployment instead of manually patching each machine.

Information that varies by environment should stay outside the image:

- RDS/OSS endpoints, API URLs, and Dev/Prod environment names.
- Credentials and secrets; retrieve them via KMS/secrets manager/approved mechanisms at runtime startup.
- VPC, vSwitch, IP, hostname, and DNS records.
- RAM Role, Security Group, and cross-service access permissions.
- Configuration variables specific to a Region/AZ or account.

For systems requiring fast startup, stable runtimes and packages can be baked into the image, while final configuration is supplied via **cloud-init/user data**, configuration management, or application deployment mechanisms. Never treat an image with baked-in AccessKeys as a startup optimization.

## 6. Safe Golden Image Creation Workflow

### Step 1: Define the Standard Specification

Create an image specification sheet containing at least:

| Attribute | Illustrative Example | Verification Criterion |
| --- | --- | --- |
| Version name | `orders-java-base-2026.11.29-r1` | Traceable back to build and config commit |
| OS | Supported Alibaba Cloud Linux release | Kernel and packages within support lifecycle |
| CPU architecture | x86_64 (if using x86 instances) | Matches target deployment instance family |
| Runtime | Enterprise-approved JDK version | `java -version` and smoke test pass |
| Agent | CloudMonitor/logging agents per org policy | Sends logs/metrics on a fresh ECS |
| Hardening | SSH, audit, services, host firewall | Complies with OS baseline |
| Security | No statically stored keys/credentials | Scan and filesystem inspection |
| Owner | Platform team | Designated lifecycle and incident owner |
| Lifecycle | Build, test, approve, publish, deprecate | Documented policy and review schedule |

Before creating the image, choose the test Region and instance type. Ensure the build host uses a valid OS image, sufficient system disk capacity, access to package repositories, and contains no real business data.

### Step 2: Launch a Temporary Build ECS

Create an ECS from a pinned public image inside a lab VPC, restrictive Security Group, and least-privilege RAM Role. Configure the environment via IaC/automation—such as updating the OS, installing the runtime, syncing agents, and applying hardening.

Do not open SSH/RDP to `0.0.0.0/0` just for build convenience. Use Workbench, Bastionhost, or an approved operational access method. Record package changes and patches; avoid manual steps because they are hard to reproduce.

### Step 3: Verify Software and Scrub Machine-Specific Data

Before capturing the image, inspect and remove items according to an approved procedure:

- AccessKeys, passwords, private keys, tokens, and certificate private keys not meant for distribution.
- Unnecessary SSH `authorized_keys`, default passwords, shell history, and temporary files.
- Secret-bearing files such as `.env`, deployment credentials, kubeconfig, or cloud CLI configs.
- Non-clonable machine identities such as static hostnames, machine-id, DHCP leases, monitoring identifiers, or host keys when required by generalization procedures.
- Customer data, uploaded files, logs containing PII, database dumps, and secrets on data disks.
- Static network configurations that prevent new machines from obtaining IPs/VPC settings via cloud-init/cloud services.

Do not blindly delete arbitrary system files with a generic script: some files are used by cloud-init or the OS during boot, and mistakes can render the image unbootable. Follow the appropriate Linux/Windows generalize/sysprep procedure and test with a fresh machine before release.

Some **read-only inspection commands** before capturing a Linux image:

```bash
# Run on the build ECS with appropriate permissions.
cat /etc/os-release
uname -r
systemctl is-enabled cloud-init-local.service
find /home /root -name '*.pem' -o -name '*.key'
df -h
```

These find commands only assist review and may require privileges; they do not prove the entire system is free of secrets. Combine with scanning, build script review, and inspection of application paths. On Windows, run **Sysprep** according to ECS/Windows guidance before capture to strip machine-specific identity when appropriate.

### Step 4: Create and Verify the Custom Image

In the ECS Console, select the Region and build instance, choose **Create Custom Image**, enter a versioned name, and enable **Check After Creation** if supported. Wait for the image status to become **Available** and inspect the check results. Alternatively, call the `CreateImage` API with the `InstanceId` or appropriate snapshot source.

**Example workflow model (pseudo workflow, not valid API YAML):**

```yaml
pipeline: build-golden-image
steps:
  - create_ephemeral_ecs_from_pinned_public_image
  - install_approved_os_updates_and_runtime
  - apply_hardening_and_agents
  - run_unit_smoke_and_security_checks
  - remove_credentials_and_machine_specific_state
  - stop_or_quiesce_source_for_consistency
  - create_custom_image
  - wait_until_image_available
  - launch_fresh_ecs_and_validate
  - publish_approved_image_id
  - remove_temporary_build_resources
```

Adapt the sequence for OOS/Image Builder/Packer and your target OS. Only mark an image "approved" after launching a fresh ECS and verifying boot, networking, packages, agents, and access permissions; `CreateImage` returning success is not enough to conclude the application runs.

### Step 5: Publish and Test Deployment

Record the `ImageId`, Region, OS version, build revision, checksum/manifest of generated artifacts (if used by your process), scan results, owner, and list of authorized accounts. Test launching a new ECS in a test VPC with a different RAM Role from the build host and verify:

1. The machine boots cleanly with the expected kernel/boot mode and drivers.
2. It receives the proper IP/VPC/vSwitch, hostname, DNS, and time synchronization for the new deployment.
3. Logins succeed using **newly provisioned credentials**, not reused keys from the source host.
4. JDK/runtime/agents work; logs/metrics arrive in the right account and environment.
5. No secrets or customer data remain from the build host.
6. The app accesses RDS/OSS only when its role and network policies permit; unauthorized actions are denied.
7. Boot time and smoke test targets are met, with a pass/fail record.

## 7. Shared Images: Sharing Images Across Accounts

### 7.1. When Is It Needed?

Suppose a company separates `Platform`, `Dev`, and `Production` accounts. The Platform team builds and approves a golden image, then shares it with application accounts. Dev and Production share a unified OS/software baseline while maintaining isolated VPCs, Security Groups, RAM Roles, and data.

```text
Alibaba Cloud Account: platform-images
  |
  +-- Custom image: orders-base-v3 (Region R)
       |
       +-- Share -> Account: orders-dev (Region R)
       |              |
       |              +-- Dev ECS from Shared Image
       |
       +-- Share -> Account: orders-prod (Region R)
                      |
                      +-- Prod ECS from Shared Image
```

Sharing only grants **permission to use the image via ECS mechanisms**; it does not grant access to running ECS instances, accounts, secrets, or VPCs belonging to the owner. Recipients independently choose instance types, disks, RAM Roles, vSwitches, and Security Groups, and pay charges incurred in their own accounts.

### 7.2. Two Common Sharing Methods

Per current ECS documentation, the owner can:

1. **Share to specific account IDs:** suitable when a small number of known recipient accounts exist. The image owner uses the share action in the **Custom Images** tab or the `ModifyImageSharePermission` API.
2. **Share via Resource Directory/Resource Sharing:** suitable for enterprises with many accounts or Folder groups. Requires eligible Resource Directory/Resource Sharing setup and permissions; share policies update as membership changes per supported features.

Avoid overlapping per-account and organization-level sharing for the same target when documentation warns of potential permission inconsistencies. Track the recipient list, approvers, intended usage, and sharing duration.

### 7.3. Commonly Misunderstood Limitations

| Situation | Rule to Remember |
| --- | --- |
| Owner in Region A, recipient in Region B | Images cannot be shared directly across Regions; **copy** the custom image to the target Region first, then share to the target account |
| Two accounts in the same Region | Owner can share the custom image within current permissions and quotas |
| Recipient wants to edit, delete, or update the original shared image | No modification rights on the original image; must copy it into **your own custom image** to manage independently |
| Recipient wants to re-share a shared image | Cannot directly **re-share** a shared image. Must copy it as an owned custom image first, then follow approved sharing workflows |
| Encrypted shared image | Additional requirements apply for KMS/CMK, sharing roles, key permissions, and supported Regions; verify official rules |
| Custom image from Marketplace or licensed OS | May have sharing restrictions based on image source/Alibaba Cloud site, and still incurs license fees when launching ECS |
| Owner deletes image or revokes sharing | Can affect the ability to recreate instances or reinitialize system disks from the image; plan dependencies and copies accordingly |

**Note on encrypted shared images:** requirements may change over time. ECS documentation describes using customer-managed keys (CMKs), KMS permissions, and dedicated roles such as `AliyunECSShareEncryptImageDefaultRole`; verify current Region support and conditions before deployment. Do not assume every encrypted image shares identically to an unencrypted one.

### 7.4. Evaluating the Trustworthiness of a Received Image

Alibaba Cloud does not guarantee the integrity or security of images shared from other accounts. Recipients must verify:

- **Account owner:** Does the source account ID belong to an approved organization/partner?
- **Build provenance:** Which public image and pipeline produced it, and where was it tested and scanned?
- **Contents:** No secrets, default passwords, SSH keys, unfamiliar agents, unnecessary users, or risky software.
- **Lifecycle:** Who patches the OS, when are new versions shared, and when are old versions deprecated/revoked?
- **Dependent permissions:** If encrypted, which CMK is used and how long do KMS grants remain valid?
- **Autonomy plan:** Should it be copied into a recipient-owned custom image for DR/rollback and to avoid dependency on the sharer?

For Production, require provenance and test evidence from the Platform team and re-test on a temporary ECS in the receiving account. Even an image shared from an internal account can contain forgotten secrets or unpatched software.

## 8. Cross-Region: Copying vs. Sharing

**Sharing** handles permissions between **accounts** in the same Region. **Copying** handles getting an image into **another Region** or changing encryption status per ECS capabilities. The two operations serve different purposes.

```text
Account Platform / Region A
  Custom Image orders-v3
        |
        | CopyImage (cross-region)
        v
Account Platform / Region B
  Custom Image orders-v3-copy
        |
        | Share
        v
Account Production / Region B
  Shared Image -> Launch new ECS
```

Points to verify:

- The copied image in the destination Region has its **own Image ID**; IaC must reference the correct Image ID per Region.
- Wait for the `Available` state before launching a new ECS; copying takes time depending on image size and state.
- A recipient account that only has a shared image in the source Region can **copy the shared image into an owned custom image in the same Region**, and then copy that custom image to the target Region if processes and permissions allow.
- Copying a custom image can be used to encrypt or change CMKs according to supported features. Do not assume copying decrypts an encrypted image into an unencrypted one.
- For multi-Region DR models, beyond images you must also prepare VPCs, subnets, data replication, secrets, load balancers, and DNS; copying an image alone does not guarantee RPO/RTO.

### 8.1. Example Multi-Region Release Table

| Environment | Region | Account | Image Type at Target | Version Governance |
| --- | --- | --- | --- | --- |
| Golden image build | Region A | Platform | Custom | `orders-base-v3`, original Image ID |
| Dev ECS | Region A | Dev | Shared | Uses Image ID received from Platform |
| Production ECS | Region A | Prod | Shared or copied custom image | Pin tested version |
| Standby ECS | Region B | Prod | Shared copy in Region B or Prod-owned custom image | Distinct ID in Region B; verify boot/drivers |

Do not hardcode a single Image ID into deployment templates across all Regions. Use a versioned mapping table and corresponding tests.

## 9. Image Compatibility with ECS Instances and Operating Systems

Even an `Available` image may be incompatible with a specific instance type:

| Aspect | Common Issue | How to Verify |
| --- | --- | --- |
| CPU architecture | x86_64 image on ARM/YiTian instance or vice versa | Match OS/instance family architecture |
| Boot mode | UEFI-only instance while image supports only BIOS | Check image boot mode attributes |
| Storage interface | Instance requires NVMe while image lacks NVMe drivers or attributes | Check drivers/attributes and instance support |
| OS version/EOL | Old kernel lacks patches or does not support newer instance generations | Check OS lifecycle/compatibility and run a boot test |
| Windows | Version, license, CPU/RAM, and activation rule requirements | Check Windows image guides and instance specs |
| System disk | Image requires a larger system disk than specified during ECS creation | Select a disk large enough for the image |
| Data disk | Image includes data disks or `fstab` points to mismatched UUIDs | Inspect mounts/fstab and generated data |
| Region | Image does not appear in target Region | Copy custom image or pick a public image in the target Region |
| Encryption | Recipient lacks CMK/KMS permissions or disk encryption is misconfigured | Verify policy and key availability |
| Software license | OS/Marketplace license incompatible or unentitled | Review image terms and billing |

**The symptom of not seeing an image in the console** usually relates to Region, instance type, architecture, boot mode, drivers, image status, or sharing permissions. Do not work around it by picking a random similar image to "try" in Production.

## 10. Image Families and Versioning Policies

A Golden Image needs a clear versioning strategy:

- Image names include version and build date, e.g., `orders-base-2026.11.29-r1`.
- Tags include `Owner`, `Purpose`, `OSVersion`, `BuildCommit`, `SecurityBaseline`, `Approved`.
- Record the Image ID per Region/account, boot test results, scan reports, and expected EOL date.
- Release only after approval; never "silently" overwrite a version already used in Production.
- Keep at least one previously tested version available for rollback if the new version fails.

### 10.1. How Does Image Family Work?

Alibaba Cloud ECS provides **Image Family** to group related custom images. With ECS creation APIs supporting `ImageFamily`, ECS can select the **newest Available image in the family in the target Region**. Deprecating a newer version can cause subsequent instance launches to select an older version according to family rules.

Benefit: helps scaling pipelines adopt newly standardized images without manually updating Image IDs everywhere.

Risk: if a pipeline launches Production ECS instances using "latest in family," publishing a new image changes the input for **subsequently created instances** while older ECS instances still run the previous image. Therefore, establish an explicit approval/rollout gate, or pin `ImageId` per Production release; also test Auto Scaling new-instance behavior.

**Deprecating an image does not automatically update or roll back running ECS instances.** Changing live servers requires a dedicated rollout or instance replacement process.

### 10.2. Updating Images Across Their Lifecycle

```text
New public/base image
        |
Build image version N+1
        |
Security / configuration checks
        |
Fresh ECS boot + application smoke tests
        |
Dev -> Staging -> Production canary
        |
Approve + publish / pin Image ID
        |
Keep N for rollback, deprecate per policy
```

This can be automated with Image Builder, OOS, or Packer. Updating packages in an image does not mean existing ECS instances have received the patches: either patch in place if policy allows, or perform rolling replacement with the new image.

## 11. Image, Snapshot, and Licensing Costs

Total cost when using images goes beyond the ECS rental fee.

| Cost Item | When Incurred | What to Measure |
| --- | --- | --- |
| ECS compute | While running or using ECS per billing model | Instance type, count, duration |
| Cloud disk | System/data disks created from the image | Disk category, capacity, and performance level |
| Snapshot storage | Custom images contain snapshots of cloud disks, even after the build host is deleted | Billable snapshot capacity, version count, and retention |
| OS/software license | Public/custom/shared images derived from commercial OS or paid images | License per image/Region/instance; not free by default |
| Cross-region copy | Copy/transfer operations and destination snapshot storage per pricing schedule | Number of images, data volume, and Regions |
| Image build pipeline | Temporary ECS, network, OSS/logs, and scanning tools | Build frequency and lifetime of temporary resources |
| Running services | Public EIP, RAM/KMS, CloudMonitor/SLS, and related services per config | Overall operational cost |

**Sharing an image** itself is normally free; the recipient still pays ECS and license fees when launching instances from a shared image sourced from a paid image. Custom images have associated snapshots that can keep incurring storage charges **after the source ECS is released**. Do not arbitrarily delete snapshots referenced by an image; manage image and snapshot lifecycles through ECS mechanisms.

Good FinOps practice requires image quotas, version retention, per-image ownership, unused-image reports, and deletion approvals. Before deleting an image, check dependent recipient accounts, Auto Scaling launch configurations, IaC, DR, and system disk reinitialization needs.

## 12. Choosing an Image Type by Scenario

| Scenario | Initial Recommendation | Rationale |
| --- | --- | --- |
| Creating a Linux ECS to learn services | Supported public image | Simple, official source, easy to configure |
| Deploying dozens of ECS instances with identical JDK/agent/security baseline | Custom image from a golden image pipeline | Consistent, testable, shortens bootstrap time |
| Platform team supplying an OS baseline to multiple accounts | Shared image from an approved custom image | Cross-account distribution, separation of duties |
| Multiple accounts inside a Resource Directory | Share custom image via Resource Sharing or specific accounts | Organization-wide entitlement governance |
| DR in another Region | Copy custom image to target Region, then share if needed | Images are Region-scoped |
| Partner sends an image of unknown origin | Do not deploy to Production; require provenance and testing | Shared images may contain credentials/malware |
| Application uses commercial Windows Server license | Public/custom/shared with compliant licensing | Licensing and support affect costs |
| Workload requires UEFI/NVMe/ARM boot | Choose an image verified compatible with the instance | Avoids boot failures or missing images in list |
| OS/app changes weekly | Versioned image build and release pipeline | Auditable tracking and rollback with evidence |

**Decision tree:**

```mermaid
flowchart TD
    A["Need to create ECS"] --> B{"Need a reusable custom OS/software baseline?"}
    B -->|No| P["Choose a supported public image"]
    B -->|Yes| C{"Does the baseline belong to the ECS-creating account?"}
    C -->|Yes| U["Choose an approved custom image"]
    C -->|No| S["Choose a shared image from a trusted owner"]
    P --> V["Verify Region, CPU, boot mode, disk, and license"]
    U --> V
    S --> V
    V --> R{"Is image available in target Region?"}
    R -->|No| X["Copy custom image to Region / share to right account"]
    R -->|Yes| T["Launch lab ECS, boot test, security scan, smoke test"]
    X --> T
    T --> D{"Tests pass?"}
    D -->|Yes| E["Approve version and deploy per workflow"]
    D -->|No| F["Fix image source, rebuild, and retest"]
```

This tree is a guide for choosing image sources and does not replace specific audit and licensing conditions.

## 13. Real-World Workflow for Launching ECS from an Image

### Step 1: Finalize Requirements

Record Dev/Production environment, account, Region, AZ, VPC, vSwitch, ECS instance family, CPU architecture, OS and license, disk sizes, HA, and reproducibility. For business apps, define RDS/OSS endpoints, IAM, and secret retrieval independent of the image.

### Step 2: Select the Right Image Tab

In the ECS Console during instance creation, select **Public Images**, **Custom Images**, or **Shared Images**. For custom/shared, verify image ID, owner, Region, `Available` status, origin, and version; for public, select a supported OS matching requirements.

### Step 3: Verify Compatibility

Cross-check instance type, processor, boot mode, NVMe drivers, system disk, data disks, and license billing. If an image does not appear, inspect these constraints and share permissions before modifying other resources.

### Step 4: Assign Permissions and Launch

Choose the appropriate vSwitch and Security Group, application RAM Role, new SSH key pair/password, and required disks; configure user data if environment parameters are needed. Avoid placing secrets and unnecessary public endpoints inside the image or boot parameters.

### Step 5: Verify and Admit to the Pool

Verify OS, cloud-init/agents, services, logging, RAM Role, proper connectivity to RDS/OSS, health checks, test data, and denied-access checks. Only add the machine to ALB/Auto Scaling once smoke tests finish. Record the image ID in the pool inventory.

### Step 6: Monitor Lifecycle

Track CVE patches, OS EOL, image versions running on old/new ECS instances, snapshot capacity, licenses, and ownership. When publishing image N+1, prepare rollout/rollback instead of expecting running ECS instances to mutate automatically to the new image.

## 14. Common Troubleshooting

| Symptom | Possible Cause | Verification / Resolution |
| --- | --- | --- |
| Custom image missing when creating ECS | Wrong Region, image not `Available`, incompatible instance type/arch, insufficient RAM permissions | Check Region, image status, UEFI/NVMe/CPU, and policies |
| Shared image not visible | Not shared to the exact account, wrong Region, share permission revoked | Check owner/recipient, share status, and Region |
| ECS from custom image fails to boot | Wrong driver/boot mode, cloud-init or disk/`fstab` error | Boot test on compatible instance type, inspect serial console/logs |
| New ECS uses source machine's hostname/IP or SSH keys | Image retained machine-specific configs/credentials | Generalize, remove keys/secrets per procedure, and rebuild |
| Shared image stops working after working previously | Owner deleted/unshared image, encryption key invalid, or source gone | Check share status/KMS and plans to copy an independent image |
| Cannot re-share a shared image | Not a custom image owned by your account | Copy to your own custom image, then evaluate sharing rights |
| Cross-Region image copy fails | Image not `Available`, Marketplace/CMK/Region/quota restrictions | Check status, KMS permissions, and image source constraints |
| ECS created, but app cannot connect to RDS/OSS | Images do not carry VPC, roles, security policies, or old endpoints fail | Configure environment-specific networking/IAM/runtime |
| Image charges continue after deleting build ECS | Custom image snapshots and licenses not yet released | Check remaining images/snapshots and billing charges |
| New ECS from Image Family differs from previous version | Family automatically selects newest `Available` image in Region | Pin Image ID or govern promote/deprecate with approvals |
| Image works, but OS is EOL | Selection policy ignored lifecycle or pipeline wasn't updated | Pick a supported OS, build migration and patching plans |

When troubleshooting, record the **Account ID, Region, Image ID, image type, instance type, OS/arch, API action, request ID, and encryption key status**. Do not fix permission issues by granting broad `AdministratorAccess` to the pipeline without identifying the missing permission.

## 15. Practice Exercise: Distributing a Golden Image to Dev and Production

### 15.1. Context

An enterprise has two accounts, `platform-build` and `orders-dev`, both deploying ECS in the same Region. The Platform team wants to create a Linux baseline with JDK and monitoring agents, then share it with Dev for test machines. In the scaling phase, the enterprise needs the image in a second Region and the Production account.

If you lack permission to create multiple accounts or funding, complete a simulated design/process instead; do not share real data.

### 15.2. Exercise Requirements

1. **Choose base image:** document supported OS/version, Region, architecture, boot mode, license, and rationale for choosing the public image.
2. **Design build:** describe the temporary build ECS, packages and hardening, list of secrets to scrub, machine identity checks, JDK version, and agents.
3. **Create custom image:** in the lab or on paper per workflow, create the image from the instance/snapshot, wait for `Available`, and run **Image Check** if supported.
4. **Test image:** launch a new ECS from the custom image in a lab VPC; verify boot, new SSH key, network, agents, runtime, and absence of source secrets.
5. **Share to Dev:** use account ID or Resource Sharing if the lab allows; confirm the shared image appears in the right Region/account and can launch an ECS.
6. **Cross-Region:** describe the `copy custom image → share to target Region account` sequence, noting distinct Image IDs across Regions.
7. **Cost control:** tabulate build ECS, system/data disks, snapshots, licenses, copy operations, and retention duration; describe how to stop charges after the lab.
8. **Versioning and rollback:** suppose baseline N+1 breaks the JDK; propose how to revert to image N for new ECS launches and replace running machines.
9. **Security:** demonstrate that the shared image holds only generic configuration; environment-specific parameters/secrets are injected at ECS startup via an authorized role.

### 15.3. Test Matrix

| Test | Action | Expected Result and Evidence |
| --- | --- | --- |
| T01 | Inspect custom image details | Correct owner/Region, `Available`, registered OS/arch/version |
| T02 | Launch ECS from image in source Region | Boots cleanly, expected software and agent versions |
| T03 | Log in to new ECS with new key pair | Succeeds, no preset credentials from build host |
| T04 | Search for old secrets/SSH keys in new ECS | No unauthorized sensitive data found |
| T05 | Share to `orders-dev` | Image appears under Shared Images tab and launches ECS |
| T06 | Attempt to launch image in another Region without copying | Image unavailable or denied due to Region scope |
| T07 | Copy image and deploy in Region B | New Image ID, ECS launches and smoke test passes |
| T08 | Revoke share permission in lab | Cannot launch new ECS from revoked permission; assess impact on existing instances |
| T09 | Switch to faulty image version N+1 in lab | Can re-select N for new launches and roll out/roll back safely |
| T10 | Check costs after releasing build ECS | Verify whether snapshots/images remain or were deleted per retention and billing |

**Required deliverables:** public/custom/shared decision matrix, create–copy–share flow diagram, image scrubbing checklist, Image ID/Region/account mapping, test log, cost report, and rollback runbook. Before real rollout acceptance, verify T03/T04 pass prior to expanding sharing.

## 16. Pre-Production Image Checklist

- [ ] Image type and owner identified; shared images come from an approved source.
- [ ] Region, CPU architecture, boot mode, NVMe drivers, disks, and licenses match the instance family.
- [ ] OS is within its support lifecycle; security patches and runtime versions are recorded.
- [ ] No AccessKeys, default passwords, SSH private keys, tokens, secrets, customer data, or non-clonable machine identities remain.
- [ ] Golden image has build logs, scan reports, Image ID, and an approved version tag.
- [ ] At least one fresh ECS launched to validate boot, networking, RAM Role, monitoring, services, and access permissions.
- [ ] Shared images are granted only to approved accounts/organizations; Region scope and KMS encryption limits are understood.
- [ ] Cross-Region copies have verified Image IDs, key permissions, smoke test results, and mapping documentation.
- [ ] Image Family/latest vs. pinned version policy defined for Auto Scaling/Production.
- [ ] Fallback image N, rollout/rollback runbooks, and change control approvals are in place.
- [ ] Owner, OS patching schedule, expected EOL date, and image/snapshot retention are defined.
- [ ] ECS, snapshot, OS license, and multi-Region distribution costs have been estimated.

## 17. Official Alibaba Cloud Documentation for Practical Implementation

The following official guides are useful when checking Region-, instance-type-, and account-specific constraints:

- [ECS Image overview](https://www.alibabacloud.com/help/en/ecs/user-guide/image-overview) — image types, origins, selection requirements, and support.
- [Public images](https://www.alibabacloud.com/help/en/ecs/user-guide/public-mirroring-overview) — public OS releases, lifecycles, and licensing.
- [Custom images overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-36) — creation sources, image automation, limits, and management operations.
- [Create a custom image from an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-custom-image-from-an-instance) — snapshots, image checks, and data consistency notes.
- [Create a custom image from a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-custom-image-from-a-snapshot) — system disk snapshot requirements.
- [Share a custom image](https://www.alibabacloud.com/help/en/ecs/user-guide/share-a-custom-image/) — same-Region sharing, account sharing, and Resource Directory.
- [Use shared images](https://www.alibabacloud.com/help/en/ecs/user-guide/use-shared-images) — using/copying shared images and limitations.
- [Copy a custom image](https://www.alibabacloud.com/help/en/ecs/user-guide/copy-an-image) — multi-Region deployment, copying/encryption.
- [Create ECS from custom or shared image](https://www.alibabacloud.com/help/en/ecs/user-guide/create-an-ecs-instance-by-using-a-custom-image) — Image ID/Region requirements and instance type notes.
- [Avoid preset credentials in custom images](https://www.alibabacloud.com/help/en/ecs/user-guide/avoid-using-default-login-credentials-in-images) — protecting login keys.
- [Image family overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-37) — latest versions and rollback.
- [Image billing](https://www.alibabacloud.com/help/en/ecs/images) — OS licenses and snapshots.

**Implementation note:** Account names, Image IDs, build timestamps, operating systems, diagrams, and figures in this lesson are examples only. Encrypted image sharing capabilities, quotas, licensing, OS support status, and image catalogs vary by Region, edition, and time. Before releasing to Production, always consult current ECS documentation for your target environment and validate with a fresh ECS using appropriate permissions, networking, and simulated data.
