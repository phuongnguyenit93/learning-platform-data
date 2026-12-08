# Cloud Disk Lifecycle and Data Retention Policies When Deleting ECS

## 1. Problem: Deleting a Server Without Accidentally Deleting Data

In an e-commerce system running on **Alibaba Cloud**, an Elastic Compute Service (ECS) instance may be created to run a Spring Boot application, process product images, or execute queue jobs. When deploying a new release, scaling out/in with Auto Scaling, or tearing down a test environment, operations must **release the ECS instance** to stop compute charges. The question is: **is data on the disks attached to ECS automatically lost with the machine?**

There is no single blanket answer. The outcome depends on the disk type, how the disk was created, its attachment state, the **Release Disk with Instance** attribute, and the **Delete Automatic Snapshots While Releasing Disk** attribute. Deleting a machine without inspecting these attributes can cause two opposite problems:

- **Loss of data that should be kept:** the system disk, data disks, and some automatic snapshots are deleted together with the ECS instance.
- **Continued billing:** the ECS instance has been released, yet data disks, snapshots, or independent resources remain retained and continue generating bills.

This lesson belongs to the **Block and File Storage** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Within building and operating Alibaba Cloud applications from RAM, VPC, ECS, OSS, and databases to containers, serverless, event processing, security, scaling, monitoring, and cost control, you must understand storage lifecycles so you can replace ECS instances without losing business data.

### Learning Objectives

After this lesson, you can:

1. Distinguish **system** cloud disks, **data** cloud disks, local disks, OSS, and NAS by lifecycle and purpose.
2. Explain **Stop**, **Detach**, **Release Disk**, **Release Instance**, **Replace System Disk**, and **Re-initialize**.
3. Predict the fate of each disk/snapshot when deleting ECS from actual attributes rather than guessing defaults.
4. Design data **retention** policies based on data classification and **RPO/RTO** requirements.
5. Safely use manual snapshots, automatic snapshot policies, copies, and recovery procedures.
6. Build pre-/post-release runbooks for ECS, controlling RAM permissions, encryption, and orphaned resource costs.
7. Practice detaching/attaching a data disk, creating a copy from a snapshot, and validating the workflow in a sandbox environment.

**Core principle:** *retaining a disk*, *retaining a snapshot*, and *keeping the application running* are three distinct outcomes. Never declare data safe merely because a checkbox was toggled in the console.

## 2. Distinguishing Storage Types Before Examining Lifecycles

| Storage Type | How Is It Attached to ECS? | ECS-Related Lifecycle | Suitable Scenarios |
| --- | --- | --- | --- |
| **Cloud disk – system disk** | Created with ECS; contains OS, boot, and config | Released with ECS by default; can be configured to be retained as a data disk | OS, runtime, system files |
| **Cloud disk – data disk** | Created with ECS or created separately then attached | Has its own release/retain attribute; can be detached and attached to another ECS under conditions | Application data, persistent files, business volumes |
| **Local disk / local storage** | Part of supported ECS/instance family hardware | Not an independently detachable cloud disk; risks data loss when ECS is released | Cache, temporary data, workloads designed to tolerate loss |
| **Elastic ephemeral disk** | Temporary block storage per supported product/instance | Not used as persistent cloud disks; does not support ECS disk snapshots per docs | Scratch space, temporary processing |
| **OSS** | Object storage via API/SDK, not a block device attached like a cloud disk | Not automatically lost simply because an ECS using it is released; lifecycle managed by separate bucket/policies | Images, documents, backup files, static assets |
| **Apsara File Storage NAS** | File system over shared protocols, mountable from multiple ECS per config | File system lifecycle is independent of any single ECS instance | Shared files, shared directories, POSIX workloads |

**Cloud disks are block storage**, not default shared directories. An empty disk must be attached, partitioned/formatted when appropriate, and mounted in the OS. NAS is managed file storage; OSS is object storage with its own APIs and security/lifecycle models. Moving persistent data off the system disk reduces risk when ECS is replaced, yet **a data disk can also be released with ECS** if its attribute is enabled.

### 2.1. System disks and data disks differ in allowed operations

- Every ECS instance has one **system disk** for booting; it is created and attached automatically. Under the standard ECS model, a system disk **cannot be released independently** like a data disk.
- **Data disks** are created with ECS or created separately; they can be detached when state/billing conditions are met, and released independently once **Unattached**.
- Cloud disks support snapshot operations depending on disk type; **local disks** and **elastic ephemeral disks** do not support cloud disk snapshots per ECS documentation.
- Standard cloud disks can only be attached to an ECS instance in the **same Availability Zone**, except for zone-redundant types allowed by the product. Being in the same Region is not enough to attach any cloud disk to any ECS.

## 3. From Creation to Deletion: States and Operations

~~~mermaid
flowchart TD
    C["Create ECS + system disk"] --> A["Running / Stopped"]
    D["Create data disk separately or with ECS"] --> AT["Attached / In Use"]
    A --> RE["Reboot: ECS keeps resources"]
    A --> ST["Stop: ECS still exists"]
    A --> RI["Re-initialize / Replace OS: disk data loss risk"]
    A --> RELEASE["Release ECS"]
    AT --> U["OS Unmount + Detach → Unattached"]
    U --> NEW["Attach to another ECS (meeting conditions)"]
    U --> DEL["Release data disk → data deleted"]
    RELEASE --> SYS{"System disk: Release with instance?"}
    SYS -->|Enabled| SYSDEL["System disk is released"]
    SYS -->|Disabled| SYSKEEP["System disk retained as data disk"]
    RELEASE --> DATA{"Attached data disk: Release with instance?"}
    DATA -->|Enabled| DATADEL["Data disk is released"]
    DATA -->|Disabled| DATAKEEP["Data disk retained, detached from ECS"]
~~~

This diagram shows the normal path for an ECS instance and cloud disks; it **does not** apply verbatim to multi-attach, unconverted subscriptions, or specialized disk types. Snapshots are a separate resource layer covered in Section 5.

| Operation | Does ECS Still Exist? | Cloud Disk Data | When to Use? |
| --- | --- | --- | --- |
| **Reboot** | Yes | Preserved under normal conditions | Restart OS/app |
| **Stop** | Yes, can be started again | Cloud disks remain attached; not a deletion operation | Maintenance/temporarily pausing machine |
| **Detach data disk** | Yes | Disk exists, transitions to **Unattached**, data preserved if safely detached | Move volume to another ECS |
| **Re-initialize disk** | Yes | Reverts disk to initial state; **erases changes since creation** | Reset after backups exist and approved |
| **Replace system disk/OS** | Yes | Old system disk is released; data on it is lost without backup | Reinstall/switch OS per procedure |
| **Release data disk** | ECS may still exist | **Permanently deletes data on data disk** | Clean up unneeded volumes |
| **Release ECS** | **No** | System/data disks released or retained per flags | Permanently delete machine |

**Stop is not Release.** A stopped ECS instance still exists and must not be considered sanitized of sensitive data. Post-stop charges also depend on billing method, stop mode, cloud disks, EIPs, and related services; never assume stopping waives all fees.

## 4. Attributes Determining Disk Fate on ECS Release

Under **ECS Console → Block Storage → Disks/Cloud Disks**, each cloud disk has critical attributes. Display names may vary slightly by UI version:

- **Release Disk with Instance**: whether the disk is released when the **ECS instance attached to it** is released.
- **Delete Automatic Snapshots While Releasing Disk**: when **that disk itself** is released, whether its automatic snapshots are deleted with it.

These two options are **independent**: disabling release-disk-with-instance keeps the disk, whereas disabling delete-auto-snapshots keeps automatic snapshots after **the disk has actually** been released, subject to retention/quotas.

### 4.1. Defaults by disk type and creation method

| Disk / Creation Method | Default **Release Disk with Instance** | On ECS Release if Unchanged |
| --- | --- | --- |
| **System disk** created with ECS | **Enabled** | System disk is released |
| **Data disk** created **with ECS** | **Enabled** | Attached data disk is released with ECS |
| **Pay-as-you-go data disk** created **separately** then attached | **Disabled** | Data disk is retained and continues billing |
| **Other data disk cases** | Product default often enabled; inspect actual disk | Do not guess from volume name; check attributes before release |

Source: Alibaba Cloud **Release a cloud disk**, updated 22/10/2026. Defaults are only a starting point, **not proof of live configuration**: operators may have changed attributes after creation, or IaC/automation may have set them differently.

### 4.2. Toggling the flag on a system disk

- **Enabled:** when releasing ECS, the system disk is released; OS data, files in `/root`, `/home`, local logs, source code, and configs stored on that disk can be lost.
- **Disabled:** when releasing ECS, the system disk is **detached and retained as a data disk**; data disk charges apply on a **pay-as-you-go** basis, and the deleted ECS instance cannot be restarted from the old instance ID.
- To recover applications from the old OS disk, you may need to create a new ECS instance and attach the retained disk to **read/copy data**, or use an image/backup to launch a new machine. Do not assume a retained disk immediately boots as another ECS's OS disk.

**Little-noticed edge case:** if a system disk was detached and re-attached as a data disk to another ECS instance, its release-with-instance attribute may still reference the **original ECS**. If the original ECS is released while the flag remains enabled, the disk could be released even while attached to another machine. Always verify the **disk's origin and real attributes**, not just the currently attached ECS. Consult **Attach a data disk** documentation before acting.

### 4.3. Toggling the flag on a data disk

- **Enabled** and data disk **is attached**: releasing ECS releases the data disk. Suitable for **ephemeral/replaceable** data disks, dangerous for unique data.
- **Disabled** and data disk **is attached**: when ECS is released, the disk remains, normally transitioning to **Unattached**, and can attach to another ECS under product rules.
- If a data disk is already **Unattached** before ECS release, releasing ECS does not automatically release that disk, even if the flag was previously enabled.
- When retaining a **subscription** data disk, documentation notes the disk converts to **pay-as-you-go** upon instance release; a retained pay-as-you-go data disk stays pay-as-you-go. Check pricing and billing rules for your Region/account.
- Disks with **multi-attach** enabled cannot configure release-with-instance through standard mechanics; verify disk type and multi-host relationships before removal.

**Do not use the retain-disk flag as a substitute for backups**: if files were accidentally deleted before releasing ECS, the retained data disk will also contain that deleted state.

## 5. How Do Automatic and Manual Snapshots Survive?

A snapshot is a point-in-time record of disk data managed **independently of ECS**. There are two categories:

1. **Manual snapshot:** intentionally created by an operator or API; per ECS documentation, **disk release does not automatically delete manual snapshots**. However, manual snapshots can still be deleted via **configured retention** or explicit deletion.
2. **Automatic snapshot:** created by an **automatic snapshot policy** with schedules, retention, and quotas. When a disk is released, automatic snapshots can be deleted **immediately** if **Delete Automatic Snapshots While Releasing Disk** is enabled, even before their retention period expires.

### 5.1. Decision matrix for the two attributes

Assume the data disk is attached to ECS with no multi-attach exceptions:

| Release Disk with Instance | Delete Automatic Snapshots While Releasing Disk | Outcome on ECS Release |
| --- | --- | --- |
| **Enabled** | **Enabled** | Disk is released; **automatic snapshots** are deleted with the disk; **manual snapshots** are not auto-deleted by this action |
| **Enabled** | **Disabled** | Disk is released; automatic snapshots remain per retention/quota; manual snapshots are not auto-deleted |
| **Disabled** | **Enabled** | Disk is retained → **no disk release event occurs**, so the snapshot deletion flag does not trigger; still check retention/quota |
| **Disabled** | **Disabled** | Disk is retained; snapshots are retained per retention/quota policy |

**Crucial note:** having **Delete Automatic Snapshots While Releasing Disk = Disabled** does not mean snapshots live forever. Automatic snapshots can still expire, be deleted manually, or be evicted early when disk snapshot quotas fill; even "permanent" policy retention must account for snapshot count limits.

### 5.2. Visualizing the two lifecycle layers

~~~mermaid
flowchart TD
    E["Release ECS"] --> D{"Is the disk released?"}
    D -->|No| KEEP["Disk remains: data + charges"]
    D -->|Yes| DELETE["Disk data lost"]
    DELETE --> F{"Delete Automatic Snapshots While Releasing Disk?"}
    F -->|Enabled| AUTO_DEL["Automatic snapshots deleted with disk"]
    F -->|Disabled| AUTO_KEEP["Automatic snapshots follow retention/quota"]
    DELETE --> MANUAL["Manual snapshots not auto-deleted by disk release"]
    KEEP --> RET["Snapshots still have their own expiration/quotas"]
    MANUAL --> EXP["Manual snapshots can still expire if retention set"]
~~~

### 5.3. Analysis examples

**Example 1 – Stateless web ECS storing no business data:** system disk has release-with-instance enabled; cache data disk has release-with-instance enabled; automatic snapshots may not be needed for cache. ECS is replaced → both disks are deleted; the app retrieves state from Redis/OSS/RDS.

**Example 2 – ECS holding documents not yet migrated to OSS:** a separately created pay-as-you-go data disk has release-with-instance **disabled**; deleting ECS → disk remains and incurs charges. If a valid manual snapshot was taken, an extra recovery point exists if the disk is later deleted by mistake.

**Example 3 – Backup thought to survive yet disappears:** a data disk has both release-with-instance and delete-automatic-snapshots enabled; the automatic snapshot policy specifies 30-day retention. Releasing ECS → the disk **and its associated automatic snapshots** are deleted immediately, **without waiting 30 days**. You must disable the snapshot deletion option before releasing the disk, or create an appropriate manual snapshot and verify availability.

**Example 4 – Retaining a system disk for forensics:** disable release-with-instance on the system disk before releasing ECS; the disk remains as a billed data disk. Security attaches the disk to an investigation ECS in the appropriate AZ, prioritizing read-only mounts or snapshots/clones to preserve evidence.

## 6. Differences Between Snapshots, Application Backups, and Images

| Mechanism | What Does It Contain? | Strengths | Limitations |
| --- | --- | --- | --- |
| **Disk snapshot** | Point-in-time block-level state of a disk | Fast recovery/cloning of a disk | Does not guarantee application consistency or cross-Region recovery |
| **Automatic snapshot policy** | Schedule for creating and retaining snapshots | Reduces manual reliance | Subject to quotas, retention, and deletion with disk if flag is enabled |
| **Snapshot-consistent group** | Consistent point across multiple supported cloud disks | Avoids timestamp skew across volumes | Requires supported disk types/conditions; does not guarantee app consistency |
| **Application backup** | Database/app-aware dump or physical/logical backup | Suitable for point-in-time recovery, transactions, and consistency | Requires separate workflows and restore testing |
| **Custom image** | OS image / template to launch new ECS instances | Rebuilds standardized runtimes | Does not replace database backups, OSS, or volume retention |
| **Cross-region snapshot copy** | Snapshot copied to another Region | Improves resilience against whole-Region outages | Copy + storage costs and encryption/recovery rules |

Cloud disk snapshots are typically **crash-consistent**, capturing only blocks written to disk; data still in application memory or unflushed buffers may be absent. For self-managed databases on ECS, perform proper quiesce/flush or use business-consistent backups and verify restorability.

**RDS is not protected by taking ECS cloud disk snapshots.** RDS is a database service with its own backup/retention model; the backend ECS only holds application code and connection configs. OSS and NAS also require independent service-level policies.

## 7. Designing Retention from Business Data Classification

Before choosing release flags, classify the data:

| Classification | Examples | Data Placement | Policy to Evaluate |
| --- | --- | --- | --- |
| **Ephemeral / regenerable** | Build cache, temp unzips, re-downloadable artifacts | System disk or temporary disk | Release with ECS; snapshots not strictly needed |
| **Application runtime** | OS, JDK, agents, configs deployed from IaC | System disk / custom image | Immutable images, backup before OS changes if needed |
| **User data** | Uploads, documents, contracts | OSS/NAS or data disk with clear retention | Backup policies, permissions, encryption, data retention |
| **Transactional data** | Orders, payments, transaction state | Suitable RDS/HA database; never solely on ECS | Application backups + recovery aligned to RPO/RTO |
| **Audit logs** | Audit logs, access logs, security events | Centralized SLS/OSS destination | Independent of ECS lifecycle; compliant retention |
| **Legal/evidence data** | Forensic captures | Managed snapshots/backups with access control | Duration, immutability, deletion approval, and chain of custody |

**RPO** (*Recovery Point Objective*) is the maximum acceptable data loss measured in time; **RTO** (*Recovery Time Objective*) is the target recovery time. For example, a snapshot every 24 hours cannot satisfy a requirement to lose at most 15 minutes of data, even if the disk is retained after ECS release.

### 7.1. An illustrative policy

~~~yaml
# Internal policy example; NOT an Alibaba Cloud API configuration file.
workloads:
  - name: shop-web
    data_class: ephemeral
    system_disk: release_with_instance
    data_disk: none
    backup: versioned_image_and_external_logs
    retention_owner: platform-team
  - name: shop-report-generator
    data_class: recoverable
    system_disk: release_with_instance
    data_disk: retain_after_instance
    backup: daily_snapshot_plus_oss_export
    snapshot_retention_days: 14
    retention_owner: analytics-team
  - name: shop-db-on-ecs-legacy
    data_class: critical
    system_disk: release_with_instance_after_review
    data_disk: retain_and_backup
    backup: application_consistent_plus_offsite_copy
    rpo_minutes: 15
    rto_minutes: 60
    retention_owner: database-team
~~~

The entries above only illustrate design thinking. Never commit to a 15-minute RPO with "daily snapshots"; a legacy database must have sufficiently frequent backups/log shipping/PITR and **restore tests** proving RPO/RTO.

## 8. Runbook Before Releasing an ECS Instance With Data

**Never use "Release ECS" as the first step.** For production, require an approved change ticket and an appropriate maintenance window.

### Phase A – Survey and Change Freeze

1. **Exact identification**: Region, account, instance ID, resource group, environment, owner, and reason for deletion. Machine names can collide; use IDs.
2. **Inventory every disk**: system/data/local; disk ID, category, billing, size, AZ, mountpoint, filesystem, encryption status; record *Release Disk with Instance* and *Delete Automatic Snapshots While Releasing Disk* flags.
3. **Classify data**: identify directories with unique data; audit DBs, uploads, logs, secrets, queue state, cron outputs. Confirm with data owners when in doubt.
4. **Check dependencies**: ALB server groups, Auto Scaling, RAM roles, EIPs, DNS, ApsaraDB/RDS, OSS, NAS, backup jobs. Releasing one node may trigger Auto Scaling to launch a replacement.
5. **Confirm RPO/RTO and retention**: snapshot access permissions, retention duration, quotas, storage regions, and cross-Region copies if required.

### Phase B – Create Recoverable Proof

6. **Appropriate backups**: create manual snapshots for disks to keep; for multiple disks/databases, ensure application consistency and choose snapshot groups/app backups as needed.
7. **Verify snapshots**: **Accomplished/Completed** status (per UI/API), snapshot ID, source disk ID, timestamp, encryption/key, retention; do not stop at a "submitted successfully" toast.
8. **Restore testing** for critical data: create a **new data disk from the snapshot** in a sandbox, mount to read, and verify checksums/sample data; for DBs, verify backup + replay and access rights.
9. **Adjust disk flags**: disable Release Disk with Instance only for disks to retain; if automatic snapshots must outlive disk release, disable Delete Automatic Snapshots While Releasing Disk and check retention/quota. Capture screenshots/diffs of attributes.
10. **Stop new writes**: for transactional apps, drain the node from ALB, stop workers/cron, flush data, and confirm steady state before detaching/releasing.

### Phase C – Controlled Release

11. **Impact review**: current config snapshot and expected outcome for **every disk ID**; two-person review for sensitive production data.
12. **Execute ECS release** on the exact instance (immediate/scheduled per requirement and billing). Do not blindly retry if the API returns a network error before checking final state.
13. **Post-release checks**: instance is gone, disks meant to be retained remain in proper state, expected snapshots exist, and pay-as-you-go fees / orphaned resources are logged.
14. **Deliver data to target**: attach retained disks in the matching AZ or restore from snapshot; verify permissions, checksums, mounts, and reading services; then release intermediate disks once unneeded.
15. **Close change**: update asset inventory, dependency diagrams, retention owners, final deletion schedule, and billing alerts.

If any critical snapshot/backup is not ready, or the owner of a disk holding data is unknown, **halt the release and raise an operational BLOCKER**; never bypass safety to hit cost-reduction targets.

## 9. Safe OS-Level Operations With Data Disks

When **detaching** a disk, the cloud operation is only the second half. Before that, flush writes and **unmount** inside the operating system to avoid filesystem corruption.

### 9.1. Linux: non-destructive inspection

The following commands are strictly **observational** on an authorized ECS instance and perform no formatting or releasing:

~~~bash
# Inspect existing disks and filesystems; /dev/vd* names are examples only.
lsblk -o NAME,SIZE,FSTYPE,UUID,MOUNTPOINTS,TYPE
df -hT
findmnt
sudo blkid

# Check processes using an example mountpoint:
sudo fuser -vm /mnt/data
~~~

Once the exact disk ID ↔ OS device ↔ mountpoint mapping is confirmed, stop writes from related applications and services. For an **approved** detach, the typical Linux steps are:

~~~bash
# Apply only after confirming /mnt/data is the exact data to detach.
sudo sync
sudo umount /mnt/data

# Confirm mountpoint is gone before clicking Detach in the console.
findmnt /mnt/data
~~~

**Never run `mkfs`, `fdisk` partition deletion, `wipefs`, `dd`, or re-initialize** on a disk containing data you want to keep. In particular, a data disk created from a snapshot **already has a filesystem**: reformatting it destroys the restored data.

On **Windows**, quiesce applications, set the disk **Offline** in Disk Management where applicable, and then detach in the ECS Console. Subscription disks may need conversion to pay-as-you-go before detaching; local disks cannot follow cloud disk detach workflows.

### 9.2. Detach, Attached, and Unattached

- `Attached/In Use`: disk is still bound to an ECS instance; inspect the ECS/volume relationship in the OS.
- `Unattached`: disk is detached, **still incurs charges** if pay-as-you-go; can be attached to another ECS instance subject to product rules.
- `Release Disk` in the console usually applies only to **Unattached data disks**. Releasing permanently deletes data; never execute on a disk with an unverified owner.
- The ECS console may tag detached disks with `acs:ecs:lastAttachedInstance` to trace the prior ECS. Do not rely on that tag in place of formal owner/billing records.

Detaching a disk does not "move it across Regions." To use data in another AZ/Region, evaluate zone-redundant disks, creating a disk from snapshot in the target AZ, or cross-Region snapshot copies supported by the product.

## 10. Snapshots: Creating, Retaining, Deleting, and Data Consistency

### 10.1. Manual snapshots before major changes

In **ECS Console → Block Storage → Disks → Create Snapshot**, select the **exact disk ID**, choose a meaningful name (e.g., `pre-release-shop-report-2026-11`), set retention, resource group/tags, and create the snapshot. Wait for completion.

Common moments requiring a manual snapshot:

- Before **releasing an ECS instance** holding non-regenerable data.
- Before **replacing the OS/system disk**.
- Before risky re-initialization or filesystem/partition modifications.
- Before migrating a self-managed database/app on an owned volume.

**A snapshot of an old system disk cannot directly roll back a new system disk** after replacing the OS, because the disk ID changes. In that scenario, create a new data disk from the snapshot to extract data, or build an appropriate image/backup.

### 10.2. Automatic snapshot policies

An automatic policy defines:

- **Schedule**: days of the week and hours of the day; avoid peak load hours where appropriate.
- **Retention**: number of days or continuous retention per product option; subject to quotas.
- **Disk association**: bound per disk or attached to ECS/tags per supported mechanisms to avoid missing new disks.
- **Cross-region replication** (optional): copy snapshots to another Region; check limits, transfer fees, and storage costs.
- **Consistency**: snapshots are normally crash-consistent; snapshot-consistent groups can be used for supported ESSDs, though application consistency still requires review.

An automatic policy **does not exist by default for every ECS**. Per documentation, ECS does not automatically back up cloud disks upon instance creation. Verify the policy is applied, the latest run succeeded, and actual retention is configured.

### 10.3. When snapshots can disappear

| Event | Manual Snapshot | Automatic Snapshot |
| --- | --- | --- |
| Release disk | **Not auto-deleted by disk release** | Deleted if *Delete Automatic Snapshots While Releasing Disk* is enabled |
| Own retention expires | Can auto-expire based on chosen retention | Auto-deleted per retention policy |
| Disk snapshot quota full | Manual snapshots are not auto-evicted by oldest-auto eviction | System may purge the oldest automatic snapshot |
| Manual deletion via API/console | Can be deleted per permissions/resource rules | Can be deleted; policy may continue creating future ones |
| Replace system disk | Old manual snapshots remain, but cannot roll back new disk ID | May be deleted per flag when old disk is released |

For **cross-region snapshot copies**, verify the **copy actually finished** and has proper retention in the target Region; never assume checking a replication box guarantees a ready recovery copy.

## 11. Recovering After a Disk or ECS Instance Has Been Released

### 11.1. If the disk still exists

1. Filter by **Region, Resource Group, Disk ID** in ECS → Block Storage → Disks.
2. Confirm the disk is **Unattached** and has no ongoing snapshot/attach tasks.
3. Choose a target ECS instance in the **same AZ** as the disk (unless supported zone-redundant); verify instance family, quota, RAM, and SG.
4. Attach **as a data disk**, not confusing it with the current system disk.
5. On ECS, use `lsblk`, `blkid`, `findmnt`, or Disk Management to identify the right volume; **never initialize/format** a disk containing data.
6. Mount for reading—or read-only in critical forensics—and verify data and application behavior; update `fstab` by UUID if needed and test rebooting.

If the disk is encrypted with a **KMS key**, key access permissions and valid key status must remain intact. Retaining ciphertext while losing the key/decryption rights can make data unrecoverable.

### 11.2. If the disk was released but a snapshot remains

You cannot "undelete" a released disk ID. Common recovery flow:

~~~mermaid
flowchart LR
    SNAP["Valid remaining snapshot"] --> NEWDISK["Create data disk from snapshot"]
    NEWDISK --> ECS["Attach to supported ECS in matching AZ"]
    ECS --> VERIFY["Mount safely + verify checksum/app"]
    VERIFY --> RESTORE["Restore data into new service / app"]
~~~

For a data disk snapshot, create a **new disk from the snapshot**, attach, and inspect. A snapshot from an **old system disk** can also serve for file recovery by creating a new disk and attaching it as a data disk; verify rules for each snapshot and copy type. Keep the source snapshot intact until recovery is verified.

**Distinguish rollback from creating a new disk:**

- **Rolling back a disk from a snapshot** applies only to the **original disk** from which the snapshot was taken, requires specific states, and overwrites post-snapshot changes.
- **Create disk from snapshot** creates **a new disk ID**, suitable when the original disk was released or when cloning into a test environment.
- Copied or shared snapshots have restrictions for rolling back source disks; per ECS docs, shared snapshots and snapshot copies cannot be used directly for rollback.

### 11.3. If both disk and all backups are lost

ECS release is **irreversible** for the instance itself. If the disk is released and all usable snapshots/backups are also gone, never promise recovery by creating an ECS instance with the old name. Check for copies in OSS, RDS backups, images, NAS, standby regions, upstream data sources, or off-cloud backups. If none exist, declare a data-loss incident and assess impact.

## 12. Strategies for Auto Scaling and Frequently Replaced ECS Instances

In **ESS/Auto Scaling**, instances can be released during scale-in or instance refresh. If ECS instances in the group store data solely on local disks, replacing an instance causes data loss without any manual "Delete" action by an operator.

Recommended design:

1. **Immutable system disks**: run OS and apps from images with versioned releases; never treat system disks as durable business data stores.
2. **Externalize session/shared data**: Redis/session stores, RDS, OSS, or NAS depending on data type and required consistency.
3. **Independent data disks** only when clear attach/detach workflows and owner/retention tracking exist. Never automatically let every ECS in a scaling group retain disks indefinitely upon replacement.
4. **Logs off-instance**: ship to SLS/OSS before nodes leave the pool; never rely on `/var/log` for audit evidence.
5. **Scale-in lifecycle hooks**: if a workload writes important data, stop accepting new jobs, flush/checkpoint, and confirm before ECS release.
6. **Track orphan disks/snapshots**: active weekly scaling groups can leave behind many retained disks and unowned snapshots.

If a workload genuinely requires per-node persistent volumes, build a disk ID ↔ logical workload mapping, safe attachment, and data reconciliation workflow. Do not assume ESS automatically re-attaches an old retained disk to a new ECS as intended without configuring the workflow.

## 13. Security and Data Deletion Controls

| Layer | Recommended Measure |
| --- | --- |
| **RAM least privilege** | Separate roles for viewing disks, creating snapshots, editing attributes, releasing ECS, and releasing disks; avoid root AccessKeys |
| **Approval** | Two-person approval for production, especially when enabling release-with-instance or delete-auto-snapshots |
| **Release protection** | Enable release protection on ECS instances needing safeguards against accidental deletion; understand its limits and change process |
| **MFA / Control Policy** | Require MFA or guardrails blocking deletion of specific resources via Resource Directory/RAM |
| **Encryption** | Use cloud disk/snapshot encryption; control KMS keys and audit key usage permissions |
| **Audit** | ActionTrail/CloudMonitor alerts for risky operations: `DeleteInstance`, `DeleteDisk`, `ModifyDiskAttribute`, `DeleteSnapshot` per event coverage |
| **Data retention** | Tags for owner, data-class, expiration; retention policies neither too short nor pointlessly infinite |
| **Incident response** | Procedures to preserve forensic snapshots, verify checksums, and avoid altering source data during investigation |
| **Billing hygiene** | Reports of Unattached cloud disks, orphaned snapshots, and chargeable EIPs by account/Region |

**Encryption does not replace backups.** If a KMS key is disabled/deleted or access revoked, encrypted disks/snapshots can become unreadable. Protect keys in line with retention and recovery obligations.

**Compliance deletion:** for personal/contractual data, decisions to retain or destroy data must follow retention policies, laws, and data owners. "Release ECS" does not guarantee all snapshots, OSS backups, logs, and cross-Region copies are deleted. Conversely, deleting snapshots prematurely can violate retention requirements.

## 14. Resources Still Incurring Charges After ECS Disappears

Releasing ECS stops compute charges, yet independent resources continue billing.

| Resource | Why Does It Still Bill? | How to Handle |
| --- | --- | --- |
| **Retained data disk** | Disk persists as pay-as-you-go even when Unattached | Assign owner, attach/backup plan, or approved release |
| **Retained system disk** | Converted into a pay-as-you-go data disk after ECS release | Evaluate forensic/restore need, set deletion deadline |
| **Manual snapshot** | Retained per retention/explicit lifecycle | Track fees and expire per policy |
| **Automatic snapshot** | If not deleted with disk, persists until retention/quota expires | Review policies and snapshot storage cost |
| **Cross-region snapshot copy** | Target Region copy incurs storage and potentially replication fees | Audit both source and destination |
| **EIP, OSS, NAS, RDS, logs** | Resources independent of a single ECS | Audit owners, dependencies, and policies; do not delete blindly |

Reference TCO model—**not an official billing formula**:

~~~text
monthly_cost_after_instance_release ≈
    sum(retained_cloud_disk_capacity_cost)
  + sum(snapshot_storage_cost_by_region_and_retention)
  + snapshot_replication_and_archive_related_costs
  + independent_EIP_OSS_NAS_RDS_log_resources
~~~

**Example:** an ECS is released, leaving behind a 500 GiB data disk, manual snapshots holding 200 GiB of effective data, and 14 days of automatic snapshots. The company continues paying for all retained resources (actual snapshot billing may depend on unique data blocks and snapshot type); exact cost cannot be calculated by simply summing file sizes.

For rarely accessed retained cloud disks, consider snapshots/backups or suitable archival storage and then release the disk, **after testing restores** and checking recovery times. Never optimize costs by deleting the sole recovery copy.

## 15. Lab 1 – Inspecting Attributes Before Deleting ECS (Non-Destructive)

**Environment:** sandbox account with read permissions on ECS/Disks/Snapshots. Do not release any production resources in this exercise.

### 15.1. Console investigation

1. Open **ECS Console → Instances**, select the proper Region/Resource Group, and record the instance ID.
2. Open the **Block Storage** tab to list system and data disks; open the detail page for each disk ID.
3. For each disk, record: role, category, size, AZ, disk state, billing, owner tag, and the two attributes **Release Disk with Instance** / **Delete Automatic Snapshots While Releasing Disk**.
4. Open **Snapshots** and filter by disk ID; record snapshot ID, manual/automatic, timestamp, status, retention, and Region.
5. Inspect automatic snapshot policies applied to the disk; record whether the latest job succeeded.
6. Build a prediction table of resources **deleted / retained / continuing to bill** upon ECS release.

### 15.2. Read-only CLI command examples

~~~bash
# Query commands only when Alibaba Cloud CLI is configured with proper permissions.
# Replace examples with real Region and instance/disk IDs in your sandbox.
aliyun ecs DescribeDisks --RegionId ap-southeast-1 --InstanceId i-example123
aliyun ecs DescribeSnapshots --RegionId ap-southeast-1 --DiskId d-example123
~~~

When running real CLI commands, verify the **RAM principal/account** in your profile, returned payloads, and API version docs. Never print AccessKey Secrets/STS tokens to logs or shared analysis tools. The commands above are non-destructive examples; no live cloud output is assumed.

### 15.3. Inventory report template

| Disk ID | Type/Creation | Attached? | Release with ECS | Delete automatic snapshot with disk | Expected Outcome |
| --- | --- | --- | --- | --- | --- |
| `d-os-example` | System | Yes | Enabled | Disabled | Disk released; snapshots remain per retention |
| `d-temp-example` | Data created with ECS | Yes | Enabled | Enabled | Disk + automatic snapshots released |
| `d-data-example` | Payg data created separately | Yes | Disabled | Disabled | Disk retained, billed; snapshots follow policy |
| `d-archive-example` | Previously attached data | No | Enabled | Enabled | ECS release **does not affect** already Unattached disk |

These outcomes assume each disk carries the flags listed in the table. If a data disk was created via another mechanism, verify its actual state rather than applying assumptions mechanically.

## 16. Lab 2 – Restoring a Copy Without Deleting ECS

To prove recoverability without risk:

1. In the sandbox, create a small new data disk and attach it to a test ECS instance; **format only a positively identified new empty disk**.
2. Create a harmless file such as `/mnt/lab/retention-test.txt` with content version `v1`; record its checksum.
3. Quiesce data appropriately, **create a manual snapshot**, and wait for completion.
4. Modify the test file to `v2` on the original disk.
5. Create a **new data disk from the snapshot**; attach it to a test ECS in a supported AZ. **Do not format the disk created from the snapshot.**
6. Mount the clone read-only if possible, verify the file is `v1`, and compare checksums; confirm the original disk still holds `v2`.
7. Safely unmount, detach the cloned disk, and clean up lab resources after recording results and following approval procedures.

Example read verification commands after mounting:

~~~bash
# Do not write/format; mount path is an example already mounted by the operator.
cat /mnt/restore/retention-test.txt
sha256sum /mnt/restore/retention-test.txt
findmnt /mnt/restore
~~~

**Pass criteria:** prove the snapshot restores content from capture time, confirm the new disk ID differs from the source disk, and observe disk/snapshot charges accrued during the lab.

## 17. Case Study: Replacing an Application ECS in an E-Commerce Platform

**Hypothetical scenario:** an online store runs a Spring Boot API on ECS. Product image uploads are stored in OSS; orders live in RDS. The ECS instance has an 80 GiB system disk and a 200 GiB data disk holding daily CSV report exports. DevOps wants to release the old ECS after launching a new ECS.

### 17.1. Risk scenarios

- **System disk**: release-with-instance is enabled; OS data is lost after release. Acceptable if app/image/version, secrets, and logs are managed off-ECS.
- **Reports data disk**: if created alongside ECS, release-with-instance may default to enabled. Deleting ECS without toggling the flag loses the day's reports.
- **Automatic snapshots**: if the data disk has delete-automatic-snapshots-with-disk enabled, snapshots can be deleted immediately even if the retention policy says 14 days.
- **OSS/RDS**: not deleted by releasing this single ECS, yet you must verify data was truly stored there rather than sitting only in `/tmp` or a local disk.

### 17.2. Implementation plan

1. Stop report writes on the old ECS; wait for running jobs to finish or drain jobs to the new ECS.
2. Push CSV reports to **OSS** under an approved prefix and permissions; verify checksums/completeness and bucket lifecycle/retention.
3. Create a **manual snapshot** of the data disk and wait for completion; apply retention matching recovery needs.
4. If the data disk must still be kept for reconciliation, **disable release-with-instance** on the data disk; ensure automatic snapshots are not unexpectedly deleted and assign a cost owner.
5. Safely remove the old ECS from ALB/worker groups; confirm the new ECS operates properly with no dependency on the old disk.
6. Release the old ECS per change plan; verify remaining disks/snapshots, confirm RDS/OSS continue serving, and track which resources keep billing.
7. Once reconciliation finishes, use a separate change request to release the retained data disk. Never delete both manual snapshots and OSS copies before an approved backup exists.

### 17.3. Acceptance matrix

| Case | Expectation |
| --- | --- |
| Old ECS released | Old instance ID gone; user traffic served by new ECS |
| System disk with release-with-instance enabled | Disk gone; image/backup remains if required |
| Old data disk with release-with-instance disabled | Disk remains as Unattached, with owner and tracked cost |
| Manual snapshot | Present with valid status/retention |
| Automatic snapshot with delete flag disabled | Retained per retention/quota, not lost on disk release |
| Reports on OSS | File count, checksums, and access verified from new ECS |
| RDS | Order data accessible normally via new endpoint/credentials |
| Finance | Cost estimate for retained disk/snapshots and deletion review date recorded |

## 18. Common Errors and Investigation Guide

| Symptom | Possible Cause | Action Required |
| --- | --- | --- |
| Data disk missing after ECS release | Release-with-instance attribute was enabled | Search for remaining snapshots/backups, inspect audit logs; do not assume disk recovery |
| ECS deleted yet disk charges remain | Disk retained as Unattached or system disk kept as data disk | Filter by disk ID/owner, verify, and decide retain vs. release |
| Automatic snapshots missing after release | `delete-auto-snapshots-with-disk` enabled or retention/quota expired | Inspect flags, policy, audit events, and snapshot list |
| Manual snapshot exists but cannot roll back | Snapshot belongs to a **released original disk** or disk ID changed | Create a new disk from the snapshot instead of rolling back |
| Attaching retained disk rejected | Different AZ, incompatible disk/instance type, billing/quota | Cross-check Region/AZ, category, status, and permissions |
| Attached successfully yet data looks empty | Wrong disk formatted/re-initialized or wrong volume mounted | Stop writes, verify UUID/partition, check snapshots |
| Filesystem corrupted after detach | Not unmounted/quiesced, active process still writing | Recover from snapshot; fix detach procedure |
| Snapshot missing latest transactions | Crash-consistent snapshot, data still in buffers | Use app-consistent backups, quiesce, and restore tests |
| Delete-auto-snapshots disabled yet snapshots still lost | Retention expired, quota evicted, manual deletion | Check all three causes |
| Encrypted disk exists yet unreadable | KMS key disabled/deleted, missing permissions | Check key state/permissions; restore from valid backup |
| Release blocked | Release protection, active subscription term, or RAM permissions | Check policies and approvals; never bypass guardrails |
| Auto Scaling releases ECS unexpectedly | Scale-in or instance refresh | Externalize state off nodes; add lifecycle hooks/backups |
| EIP/log/snapshot charges persist after ECS deletion | Independently billed resources | Audit inventory and billing by Region/account |

### 18.1. Note on incidents that have already occurred

When accidental data deletion is suspected, **do not immediately create new disks, format, or roll back**. Collect evidence: disk ID, snapshot ID, account, Region, UTC timestamp, Change ID, and operation history. Identify whether an unoverwritten backup source exists; restore into an **isolated environment** before connecting applications. If sensitive data or forensics are involved, coordinate with security and data owners.

## 19. Decision Checklist Before Clicking Release ECS

- [ ] Correct Region, account, resource group, and ECS instance ID.
- [ ] Change approval and identified data owner obtained.
- [ ] System/data/local disks, mountpoints, and data on each disk inventoried.
- [ ] Captured current `Release Disk with Instance` state for **every disk**.
- [ ] Captured `Delete Automatic Snapshots While Releasing Disk` state.
- [ ] Verified manual/automatic snapshots, retention, quotas, and copy Regions.
- [ ] Critical backups/snapshots **completed** and **restore-tested** to RPO/RTO levels.
- [ ] Confirmed data does not exist solely on the system disk or local disks.
- [ ] Applications drained/quiesced; sync/logs/cron/queues handled safely.
- [ ] Disabled release-with-instance on disks to retain; billing/expiration plan in place.
- [ ] Verified KMS keys and permissions to read encrypted recovery copies.
- [ ] Checked Auto Scaling, ALB, DNS, OSS, RDS, NAS, EIPs, and related logs.
- [ ] Post-release checks planned for remaining disks/snapshots, costs, and new app health.
- [ ] Valid rollback/recovery plan ready; never rely on "undeleting" ECS.

## 20. Self-Check Questions

**1. Does deleting an ECS instance always delete its data disks?** No. It depends on the **Release Disk with Instance** flag, attachment status, and disk type. Separately created pay-as-you-go data disks do not release with ECS by default.

**2. What happens to the system disk by default?** Released with ECS. Disabling release-with-instance beforehand allows the system disk to be retained as a **pay-as-you-go data disk**.

**3. Does disabling Release Disk with Instance preserve snapshots forever?** No. The disk stays, yet snapshots still have independent retention, quotas, and deletion permissions.

**4. If a disk is released but a manual snapshot remains, how do you recover?** Create a **new disk from the snapshot**, attach/mount under valid conditions, and copy/recover data; you cannot roll back a deleted disk ID.

**5. If an automatic snapshot policy specifies 30 days, are snapshots guaranteed to stay 30 days after disk release?** No. If **Delete Automatic Snapshots While Releasing Disk** is enabled on the disk, snapshots are deleted with the disk before expiration.

**6. Why is stopping ECS not equivalent to releasing it?** Stopping preserves the ECS/disks to restart later; releasing permanently deletes the ECS and disks configured to release with it.

**7. Why might snapshots fail to protect every database transaction?** Snapshots are typically crash-consistent; unflushed data or multi-disk state may be inconsistent at the application level.

**8. Can Unattached cloud disks continue accruing charges?** Yes, especially pay-as-you-go data disks. Audit billing and release only once retention needs end.

**9. Can a snapshot of an old system disk roll back a new system disk after an OS replacement?** Not directly. Create a new disk from the snapshot to extract files or use a compatible backup/image approach.

**10. Is an ECS instance inside an Auto Scaling group suitable for storing sole copies of order data?** No. Nodes can be released; store order data in RDS/business backups and treat ECS as replaceable compute.

## 21. Alibaba Cloud References

The official sources below form the basis for cloud disk behavior, release attributes, and snapshots. **Always verify documentation for your current Region, billing method, and disk category** before production changes.

1. [ECS – Release a cloud disk](https://www.alibabacloud.com/help/en/ecs/user-guide/release-a-disk) – defaults, operations, and effects of Release Disk with Instance; updated 22/10/2026.
2. [ECS – Release an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/release-an-instance) – data risks on ECS release, Stop vs. Release, remaining costs; updated 16/09/2026.
3. [ECS – Create and use cloud disks](https://www.alibabacloud.com/help/en/ecs/user-guide/quickly-create-and-use-disks/) – system/data disk lifecycle.
4. [ECS – Detach a data disk](https://www.alibabacloud.com/help/en/ecs/user-guide/detach-a-data-disk/) – safe quiesce, unmount, and detach.
5. [ECS – Attach a data disk](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-a-data-disk) – AZ conditions, release-with-instance attributes, and source disks.
6. [ECS – Automatic snapshot policy](https://www.alibabacloud.com/help/en/ecs/user-guide/automatically-create-snapshots/) – schedules, retention, quotas, deleting automatic snapshots.
7. [ECS – Create automatic snapshot policy](https://www.alibabacloud.com/help/en/ecs/user-guide/create-an-automatic-snapshot-policy-1) – policy configuration, cross-Region copy, and costs.
8. [ECS – Configure automatic snapshots for a disk](https://www.alibabacloud.com/help/en/ecs/user-guide/configure-multiple-automatic-snapshot-policies-for-a-cloud-disk-whitelist) – deletion behavior of automatic snapshots on disk release.
9. [ECS – Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview/) – limits, crash consistency, and recovery scenarios.
10. [ECS – Create a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-snapshot) – manual snapshots, retention.
11. [ECS – Create a data disk from a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-cloud-disk-using-a-snapshot) – cloning/recovering a disk from snapshot.
12. [ECS – Roll back a disk from a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/roll-back-a-disk-by-using-a-snapshot) – rolling back only the source disk vs. creating a new disk.
13. [ECS – Replace system disk (OS)](https://www.alibabacloud.com/help/en/ecs/user-guide/replace-the-operating-system-of-an-instance-1) – disk ID changes and old OS data deletion.
14. [ECS – Data protection and recovery FAQ](https://www.alibabacloud.com/help/en/ecs/data-protection-and-recovery-faqs) – manual/automatic snapshots and disk release risks.
15. [ECS – Disk encryption](https://www.alibabacloud.com/help/en/ecs/user-guide/encryption-overview) – KMS keys, disk/snapshot encryption, and key loss impact.
16. [ECS – Disk attachment, initialization and release FAQ](https://www.alibabacloud.com/help/en/ecs/disk-attachment-initialization-and-release-faqs) – billing/attach limits and post-deletion retention.

**Summary:** **Releasing ECS deletes a machine; it is not a data backup policy.** Before any action, build a mapping table: **ECS ID → Disk ID → Release-with-instance → Delete-auto-snapshots-with-disk → Retention → Owner → Cost → Restore plan**. Only when you know precisely which data will be lost, which will be retained, and have verified recovery can deleting an ECS instance be considered a controlled operational change.
