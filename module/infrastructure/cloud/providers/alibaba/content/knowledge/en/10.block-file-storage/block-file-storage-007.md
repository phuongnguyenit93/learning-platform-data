# Cloud Disk Encryption and Key Usage Permissions on Alibaba Cloud

## 1. Context and Learning Objectives

A Spring Boot application on **Elastic Compute Service (ECS)** may store logs, temporary files, configuration data, or business data on a **cloud disk**. Such data persists after HTTP requests finish and is routinely captured in **snapshots, custom images, or recovery copies**. Without proper permission controls and encryption, risk lies not only in the running ECS instance, but also in data stored and copied across the infrastructure lifecycle.

**Cloud disk encryption (disk encryption)** on Alibaba Cloud encrypts data at the block storage layer using keys managed by **Key Management Service (KMS)**. Integrated with ECS, this mechanism reduces data-exposure risks from incidents at the physical storage layer or underlying hardware operations. However, **encryption at rest does not replace OS permissions, API security, private networking, TLS, backups, or monitoring**.

This lesson belongs to the **Block and File Storage** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. This knowledge supports building and operating applications across ECS, VPC, RAM, OSS, databases, containers, serverless, and other services with **security, scalability, observability, and cost control**.

After this lesson, learners can:

1. Explain **encryption at rest** and the **envelope encryption** model with KMS keys and data keys.
2. Distinguish an Alibaba Cloud-managed **service key** from a customer-managed **customer master key (CMK)**.
3. Understand who is permitted to **create encrypted disks, use keys, administer keys, and read data inside the guest OS**.
4. Design RAM permissions, ECS service roles, KMS key lifecycle governance, and guardrails blocking unencrypted disk creation.
5. Encrypt system disks and data disks at the right time; convert legacy disks via snapshots/custom images instead of looking for an in-place toggle.
6. Verify encryption inheritance on snapshots, cross-region copies, cross-account sharing, and recovery workflows.
7. Establish auditing, testing, alerting, and cost estimation; avoid disabling or deleting actively used keys.

## 2. Protection Scope: What Encryption Can and Cannot Do

### 2.1. Threat model

Cloud disk encryption is designed to protect **data stored on block storage resources**. It mitigates risks at the storage device layer, physical drives, hypervisors, or uncontrolled hardware lifecycle operations.

**Inside a running ECS instance**, an authorized application still reads plaintext from the filesystem. Consequently, if an attacker obtains root privileges inside the host or steals credentials of a service permitted to read data, disk encryption **does not prevent** guest-OS-level reads.

| Area to Protect | Does Disk Encryption Directly Solve It? | Additional Controls Required |
| --- | --- | --- |
| Data blocks stored on cloud disk | Yes, when the disk is created with encryption | KMS keys and key management policies |
| Snapshots created from encrypted disks | Snapshots inherit encryption per ECS behavior | Snapshot read/share permissions, key governance, backups |
| Data moving between ECS and cloud disk | Alibaba Cloud documents encryption on the disk transport path | Infrastructure access limits, app-layer encryption if needed |
| Files read by Spring Boot inside the OS | Does not stop legitimate processes from seeing plaintext | OS permissions, hardening, application authorization |
| ECS → RDS/OSS/API connections | Does not replace TLS/VPN/private connectivity | TLS, VPC, Security Groups, IAM/RAM |
| Contents in logs, core dumps, or memory | No | Log redaction, RAM/process protection, admin access controls |
| Accidental deletion or ransomware inside OS | Does not replace backups/DR | Snapshots/backups, versioning, delete restrictions, recovery |
| AccessKeys, secrets, or tokens in apps | Does not replace credential management | RAM roles, STS, Secrets Manager, MFA, auditing |

**Principle:** disk encryption addresses **one layer** in a data-protection strategy; it does not mean the application achieves Zero Trust or satisfies all compliance controls on its own.

### 2.2. System disk, data disk, and local disk

- **System disk** holds the OS, packages, boot configuration, and potentially logs or temp files. Its lifecycle ties to the instance per creation/management policies.
- **Data disk** stores application data, working files, or databases if required by architecture; it can be attached/detached under supported conditions.
- **Local disks** on certain ECS families are tied to the physical host and differ from cloud disks. Never assume ECS cloud disk encryption applies to local disks.

According to ECS documentation updated **October 2026**, disk encryption in the primary guide covers **compatible ESSD types**, including ESSD, ESSD Entry, ESSD AutoPL, and regional ESSD. Support varies by instance family, region, disk category, and product; verify the actual support list in your deployment region.

### 2.3. Differences from application encryption and filesystem encryption

| Encryption Type | Where It Happens | Who Manages Keys | When Needed |
| --- | --- | --- | --- |
| Cloud disk encryption | Block storage/ECS layer | KMS service key or CMK | Protecting ECS data at rest |
| LUKS/dm-crypt, BitLocker | Guest OS | Customer via OS, KMS/secret store by design | Extra OS/filesystem protection under specific mandates |
| Application/field encryption | Spring Boot or data layer | Application/KMS/HSM per design | Isolating sensitive records, fields, or tenants |
| TLS | Network stream | Endpoint certificates and private keys | Protecting data in transit between systems |
| OSS server-side encryption | Object storage service | OSS/KMS per configuration | Protecting objects, not ECS block devices |

Do not confuse **KMS used to protect cloud disks** with granting every program on ECS permission to call **`kms:Decrypt`**. Their roles and access paths are completely distinct.

## 3. Envelope Encryption Mechanism: KMS Keys and Data Keys

### 3.1. Two key layers

Alibaba Cloud ECS uses **envelope encryption**:

1. **Data key (DK):** data encryption key used to encrypt/decrypt blocks on the cloud disk.
2. **KMS key:** key in KMS used to **encrypt/decrypt the data key**, rather than encrypting every block via individual KMS API calls.

When creating an encrypted disk, the platform generates or fetches an appropriate data key and stores the **encrypted data key** in the disk metadata. On boot or disk access, ECS uses its KMS integration to decrypt the data key via service mechanisms; the plaintext data key lives only in managed memory for I/O processing and is never saved as a plaintext key file on disk.

~~~mermaid
sequenceDiagram
    participant Admin as Admin / ECS Console
    participant ECS as ECS & Block Storage
    participant KMS as Alibaba Cloud KMS
    participant Disk as Encrypted Cloud Disk
    Admin->>ECS: Create disk with Encryption + key
    ECS->>KMS: Request data key via integration
    KMS-->>ECS: Data key and ciphertext data key
    ECS->>Disk: Store metadata containing ciphertext DK
    ECS->>Disk: Write encrypted data
    Note over ECS,Disk: Guest OS uses filesystem normally
    ECS->>KMS: Decrypt ciphertext DK when needed
    KMS-->>ECS: Valid authorization / data key
    Disk-->>ECS: Decrypted blocks on authorized read
~~~

This is a **conceptual model**, not the exact API protocol of every read/write: ECS does not send every single block to KMS for encryption.

### 3.2. Why not call KMS on every file write?

- Block I/O requires low latency and high throughput.
- Local data keys enable efficient encryption/decryption at the storage layer.
- KMS centralizes protection of **wrapping keys** and their usage permissions.
- Modifying KMS key permissions or lifecycle can affect **future decryption of the data key**, thereby impacting disk attachment, boot, restores, and I/O operations.

**Key insight:** KMS permissions matter not only at disk creation, but throughout the lifecycle of **disks, images, snapshots, and copies**.

### 3.3. Is encryption "transparent" to the application?

Once an encrypted disk is properly attached to ECS, Linux/Windows and Spring Boot generally use the filesystem as usual. Applications do not rewrite file-read calls into KMS API calls.

Example:

~~~text
Spring Boot writes temp file /data/work/export-001.csv
        |
        v
Guest OS / filesystem
        |
        v
ECS cloud disk encryption
        |
        v
Ciphertext blocks on cloud disk
~~~

Yet this "transparency" **does not mean key management is unimportant**: if a CMK becomes unavailable or unauthorized, an encrypted disk can fail access, boot, or recovery.

## 4. Choosing a Key: Service Key vs. Customer Master Key

### 4.1. ECS service key

Alibaba Cloud ECS provides an automatically managed **service key** with the alias:

~~~text
alias/acs/ecs
~~~

Characteristics:

- Managed by Alibaba Cloud; users do not manually create it or configure KMS permissions when using it.
- Suitable for baseline encryption-at-rest requirements.
- Does not offer full custom lifecycle controls like a CMK.
- Per documentation, users cannot manually disable or delete the ECS service key.
- Does not require purchasing a dedicated KMS instance solely to use the default service key.

Never use the **`alias/acs/`** prefix for custom aliases: this namespace is reserved for Alibaba Cloud-managed service keys.

### 4.2. Customer master key (CMK)

A **CMK** is a key created or imported by the customer into KMS under supported key types. With a CMK, organizations gain tighter control over:

- Separating keys by environment, system, or security boundary.
- RAM/key authorization governing who can use the key.
- Rotation policies and key lifecycle.
- Disabling or scheduling deletion under strict change control.
- Specific audit and regulatory requirements.

In return, the customer is responsible for ensuring the **CMK exists, remains active, is usable, and is not accidentally revoked**. When using a CMK for ECS disk encryption for the first time, you must **authorize the ECS service RAM role** so ECS can access KMS on the account's behalf.

### 4.3. Decision table

| Criterion | ECS Service Key | CMK |
| --- | --- | --- |
| Lifecycle management | Alibaba Cloud | Customer |
| Typical alias | `alias/acs/ecs` | Customer-defined alias, e.g. `alias/learning-prod-disk` |
| ECS service role setup | No manual setup needed in default flow | Must confirm role/authorization for ECS to use KMS |
| Can be manually disabled/deleted | No, per service-key rules | Yes, carrying risk of losing decryption capability |
| Per-system management isolation | Less lifecycle control | More flexible by key/owner |
| Key cost | ECS service key has no separate key fee | KMS instance, CMK, and certain operations may incur fees |
| Best suited for | General at-rest protection | Compliance, separation of duties, custom audits/lifecycle |

A CMK **does not automatically make data safer in every respect** if administrators hold excessive permissions or a key is disabled by mistake. A CMK's value comes from **governance and separation of permissions**.

### 4.4. Region, algorithms, and limits

KMS keys are scoped by account, region, and service rules; never assume a CMK in region A can be assigned to a disk in region B.

ECS docs list compatible algorithms/key specs for customer-created CMKs, such as **`Aliyun_AES_256`** or **`Aliyun_SM4`** per product capabilities. Do not pick an arbitrary key type assuming ECS supports it.

Also verify current regional constraints: ECS documentation from October 2026 notes **South Korea (Seoul)** does not yet support creating encrypted disks, and **Thailand (Bangkok)** has limitations on CMK usage for this feature. Regional/instance-family restrictions evolve; confirm in the console and limits page before production design.

## 5. Permission Model: Who Creates Disks and Who Uses Keys?

### 5.1. Four roles never to conflate

| Principal | Example | Actual Permissions Needed |
| --- | --- | --- |
| ECS platform operator | Infrastructure ops team | Create/manage ECS disks, snapshots, images within assigned scope |
| ECS encryption service role | `AliyunECSDiskEncryptDefaultRole` | Allows ECS to access authorized KMS resources to encrypt disks using CMKs |
| KMS key administrator | Security or KMS team | Manage key lifecycle/policies under change control |
| Application instance RAM role | Role of Spring Boot running on ECS | Only call OSS, Secrets Manager, or required app APIs; should not hold disk CMK admin rights by default |

**Filesystem read permissions** are enforced by the OS and application; merely holding `kms:Decrypt` does not let someone read `/data/private` inside another ECS instance.

### 5.2. Service role for ECS using CMKs

Per Alibaba Cloud's **Grant encryption permissions for ECS resources** guide:

1. An authorized user creates a disk and selects a **CMK**.
2. If not yet authorized, the console prompts to confirm **Authorize**.
3. Alibaba Cloud creates/manages the system RAM role **`AliyunECSDiskEncryptDefaultRole`** with corresponding KMS access permissions.
4. ECS uses this role to access the CMK for encrypting disks, snapshots, or images.

**Do not confuse this role with the instance RAM role** assigned to the Spring Boot application. One is an ECS–KMS service integration identity; the other is the workload identity running inside the VM.

### 5.3. Typical KMS permissions

Common KMS API permissions encountered when designing CMK access:

- **`kms:DescribeKey`:** read key metadata and state.
- **`kms:GenerateDataKey`:** generate data keys via KMS.
- **`kms:Encrypt` / `kms:Decrypt`:** cryptographic operations with the key per authorization.
- **`kms:List*`:** listing operations required by platform workflows.
- **`kms:TagResource` / `kms:UntagResource`:** attach/manage metadata if workflows require.

Not every ECS operator needs all actions above. In particular, **key lifecycle administration**—disabling, deleting, changing key policies—must be separated from key usage and application deployment.

Example **illustrative permission policy outline** to help learners recognize Action/Resource structure; not a complete production policy:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "kms:DescribeKey",
        "kms:GenerateDataKey",
        "kms:Decrypt"
      ],
      "Resource": "acs:kms:<region-id>:<account-id>:key/<cmk-id>"
    }
  ]
}
~~~

Placeholders in angle brackets must be replaced with real region, account ID, and CMK ID, and aligned with **ECS service-role integration, key policies, RAM conditions, KMS instance type, and official documentation**. Never copy this snippet onto arbitrary users or instance roles.

### 5.4. Administrative separation under least privilege

One responsibility model:

- **Security/KMS team:** create CMKs, assign owners, configure rotation, key backups/DR, and enforce change reviews.
- **Infrastructure team:** create encrypted ECS disks using approved keys; no permission to delete CMKs.
- **Application team:** deploy apps and attach data disks; no plaintext key access or KMS admin privileges.
- **Audit/Compliance:** view configs, action history, and Cloud Config reports; no key modification rights.
- **Incident commander:** coordinate incident response and assess impact before revoking keys/permissions.

When one key protects dozens of production disks, **a single `kms:DisableKey` permission carries vastly higher blast radius than stopping one ECS instance**. Require approvals, strong account protection, and auditing for sensitive key operations.

## 6. Creating Encrypted System Disks and Data Disks

### 6.1. Enabling encryption at ECS creation

When creating ECS in the console, under **System Disk** and **Data Disk** (if supported by disk category/region):

1. Select a compatible cloud disk category (e.g., a supported ESSD).
2. Enable **Encryption/Encrypt** for each disk to protect.
3. Select **service key `alias/acs/ecs`** or an approved CMK.
4. When using a CMK for the first time, complete **Authorize** so the ECS service role can access KMS.
5. Verify VPC/vSwitch, Security Group, workload RAM role, image, backup policy, and cost.
6. Launch the instance, then verify **Encryption Status** and **KMS Key ID** in disk details.

Never rely solely on disk or image names like `"encrypted-prod"` as proof of encryption: verify actual **Encrypted status and key association**.

### 6.2. Creating a standalone encrypted data disk and attaching to ECS

Typical workflow:

1. Open ECS console → **Disks → Create Disk**, choose the target region and zone.
2. Choose disk category, size, performance level, and enable **Encryption**.
3. Pick a valid service key or CMK, verifying authorization.
4. Create the disk and attach it to a compatible ECS instance in the matching zone.
5. For an empty Linux disk, identify the exact device, partition/format/mount, and persist mount via UUID.
6. Write/read a test file and confirm Encrypted status in the ECS console.
7. Verify snapshot/backup policies and key permissions before storing live data.

**Crucial:** never run `mkfs`, `parted`, or write commands on a device containing existing data. Creating a filesystem wipes data immediately. In labs, use **brand-new empty disks after verifying the exact device**.

### 6.3. Read-only inspection on Linux

The commands below only observe disks and mounts; they do not enable encryption:

~~~bash
# List devices, filesystems, UUIDs, and mount points.
lsblk -o NAME,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS

# Check capacity and mounted filesystems.
df -hT

# Read-only inspection of filesystem/block devices; no formatting or writes.
blkid
~~~

Guest OS output **cannot prove** a disk uses KMS encryption: Linux sees the decrypted block device ready for normal use. Always cross-check **disk metadata** in the ECS console/API and Cloud Config.

### 6.4. APIs for creating encrypted disks

ECS docs list:

- **`RunInstances`**: includes encryption parameters for system and data disks at instance launch.
- **`CreateDisk`**: includes **`Encrypted`** and **`KMSKeyId`** parameters when creating a data disk.

Example **illustrative request intent**, not a complete CLI payload:

~~~yaml
# Logical description, not an API payload ready for direct execution.
createDisk:
  region: "region-id"
  zone: "zone-id"
  category: "ESSD-supported-category"
  sizeGiB: 80
  encrypted: true
  kmsKeyId: "key-id-allowed-by-security-team"
  owner: "learning-platform"
  environment: "production"
~~~

Verify exact parameter syntax, disk category names, dimensions, and API versions in current documentation. With Infrastructure as Code, declare encryption properties explicitly so changes can be peer-reviewed and monitored for drift.

### 6.5. Account-level default encryption option

Alibaba Cloud supports **default encryption for Elastic Block Storage at the account/region level** under current rules. When enabled, new disks can default to a specified key while still letting creators choose another permitted key.

Verify:

- Have the region and account enabled default encryption?
- Is the default key a service key or a CMK?
- Does policy mandate all project teams use dedicated CMKs?
- If a fixed key is mandated, does IAM/RAM prevent creators from overriding to another key?
- Do resources created by Auto Scaling/ACK/automation comply with the policy?

Default encryption reduces the chance of forgetting to click the checkbox in the console, yet **does not replace guardrails and auditing**.

## 7. Preventing Unencrypted Cloud Disk Creation With RAM Policies

### 7.1. Why operational guidelines alone are not enough

An engineer can forget to enable Encryption during manual disk creation. An old launch template can keep spawning unencrypted disks. Prevention uses two layers:

1. **Preventive control:** a RAM policy that explicitly **Denies** creating disks that fail encryption conditions.
2. **Detective control:** Cloud Config evaluates existing disks and flags non-compliance.

Alibaba Cloud provides policy condition keys **`ecs:IsDiskEncrypted`** and **`ecs:IsSystemDiskEncrypted`** for supported disk/instance creation paths.

### 7.2. Example Deny for standalone disks

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": "ecs:CreateDisk",
      "Resource": "*",
      "Condition": {
        "StringLike": {
          "ecs:IsDiskEncrypted": "*false*"
        }
      }
    }
  ]
}
~~~

This is an **abbreviated example** of a `CreateDisk` guardrail. It **does not cover** all disk-creation paths, such as disks created together with ECS. To mandate encryption for both system and data disks, add matching conditions on **`ecs:RunInstances`** and **`ecs:CreateInstance`**, as shown in the complete policy in Alibaba Cloud docs.

If the enterprise mandates **CMKs** rather than just any disk encryption, evaluate condition keys such as **`ecs:IsDiskByokEncrypted`** and **`ecs:IsSystemDiskByokEncrypted`** per official docs—never assume they behave identically to `ecs:IsDiskEncrypted`.

### 7.3. Testing policies safely

| Test Case | Operator | Expected |
| --- | --- | --- |
| Create ESSD with Encryption enabled | Authorized RAM user | Succeeds if all other perms suffice |
| Create ESSD without Encryption | Same RAM user | Denied by guardrail |
| Create ECS with unencrypted system disk | RAM user under system disk rule | Denied |
| Create ECS with encrypted system + data disks | Properly authorized RAM user | Succeeds |
| RAM user tries to disable CMK | User who is not key administrator | Denied |
| User inspects key/disk state | Read-only/audit user | Succeeds, cannot modify |

Run tests using a **test account, capped budget, and zero real data**. Because **explicit Deny** overrides Allow statements, rollouts must assess impact on automated pipelines.

### 7.4. Cloud Config as the detective layer

In Cloud Config, the rule:

~~~text
ecs-disk-all-encrypted-by-kms
~~~

evaluates ECS disks, covering both system disks and data disks. Any unencrypted disk is flagged **Non-compliant**. This is a **configuration check**—it does not convert an unencrypted disk into an encrypted one; documentation notes this rule **has no automatic remediation**.

Another rule checks **data disks** only. Select the rule matching your scope; never report "data disks compliant" and assume every ECS system disk is encrypted too.

## 8. Encrypting Existing Disks: Why Copy/Replace Is Required

### 8.1. No direct in-place encryption toggle for existing disks

ECS documentation updated **23/10/2026** confirms **an existing unencrypted cloud disk cannot be encrypted directly**. Instead, create an encrypted copy via an **encrypted snapshot copy or encrypted custom image**, then replace the disk or launch a new instance.

Similarly, an encrypted disk **cannot be directly converted into an unencrypted disk**. Do not search for a "turn off Encryption" switch on live disks.

### 8.2. Converting an unencrypted data disk

~~~mermaid
flowchart LR
    OLD["Old data disk<br/>Unencrypted"] --> SNAP["Create consistent snapshot"]
    SNAP --> COPY["Copy Snapshot<br/>Copy and Encrypt + KMS key"]
    COPY --> NEW["Create new data disk<br/>from encrypted snapshot"]
    NEW --> MOUNT["Attach to ECS<br/>mount and verify"]
    MOUNT --> SWITCH["Switch workload to new disk"]
    SWITCH --> ARCHIVE["Retain old disk per rollback policy<br/>then release under control"]
~~~

Procedure:

1. Inventory filesystem, mount point, application owner, backups, capacity, and target key.
2. Ensure an **application-consistent snapshot**: pause writes, flush filesystems, or use app/DB snapshot-aware tools where needed. A bare snapshot does not guarantee consistency for open database transactions.
3. Snapshot the unencrypted data disk.
4. **Copy Snapshot → Copy and Encrypt**, selecting the approved service key or CMK.
5. Wait for the snapshot copy to reach `Available` and confirm **Encrypted** status and key ID.
6. Create a new disk from the encrypted snapshot and attach it to a test or target ECS.
7. Verify filesystem, sample file checksums, permissions, mount path, and app behavior.
8. Schedule cutover, halt writes to the old disk, move the app to the new disk, update `fstab`/UUID, and monitor.
9. Release old resources only after verifying data, backups, rollback readiness, and compliance.

**UUID or device-path changes** can break mounts at boot if old configs are not updated. Never run formatting commands on a disk created from a data-bearing snapshot.

### 8.3. Converting an unencrypted system disk

1. Prepare backups and a recovery runbook for the source ECS.
2. Create a **custom image** from the source instance.
3. **Copy custom image** and enable encryption on the copy.
4. Use the encrypted image to launch a **new ECS** or execute **Replace OS** where supported.
5. Verify encrypted disk, hostname/IP, service discovery, Security Group, workload RAM instance role, data disks, bootstrap, and app permissions.
6. Test Spring Boot, OSS/RDS connectivity, logs, health checks, TLS, and rollback before shifting traffic.

**Replacing OS or migrating instances can cause downtime** and data constraints. Prefer blue/green cutovers whenever possible instead of modifying a live production instance in place.

## 9. Snapshots, Images, Recovery, and Cross-Account Sharing

### 9.1. Snapshots of encrypted disks

**Snapshots created from an encrypted cloud disk are automatically encrypted.** When using the snapshot to create a disk or restore, account for KMS key access and the target disk's key configuration.

A critical mistake is **deleting a production disk's CMK while assuming the encrypted snapshot will still save the data**. Encrypted snapshots also depend on the proper key; if the key is permanently deleted, associated copies can become undecryptable.

### 9.2. Copying snapshots to rotate keys or cross regions

Alibaba Cloud supports **Copy and Encrypt** for snapshots under product rules:

- Create an encrypted copy from an unencrypted snapshot.
- Copy an encrypted snapshot into a new copy using a **different KMS key**.
- Create a cross-region encrypted copy for backup/DR.
- Change the KMS key during a cross-region snapshot copy.

This lets you **re-key a copy**, though it does not change the key of the currently active source disk.

~~~mermaid
flowchart TB
    D1["Encrypted disk - CMK A"] --> S1["Encrypted snapshot - CMK A"]
    S1 -->|"Copy and Encrypt"| S2["Encrypted snapshot copy - CMK B"]
    S2 --> D2["New disk - CMK B"]
    D2 --> TEST["Mount / Verify / Cutover"]
    TEST --> DECOM["Decommission CMK A resources<br/>only once dependencies are gone"]
~~~

Changing keys or regions can trigger a **full copy**, incurring snapshot storage, data transfer, and KMS charges. The snapshot copy receives a new ID and separate retention/tag rules; do not assume all metadata carries over automatically.

### 9.3. Sharing encrypted snapshots/images with another account

To share an encrypted snapshot or image, beyond ECS resource permissions you must **grant the recipient account permission to use the KMS key**.

ECS documentation lists dedicated RAM roles for sharing:

- **`AliyunECSShareEncryptSnapshotDefaultRole`:** for sharing encrypted snapshots.
- **`AliyunECSShareEncryptImageDefaultRole`:** for sharing encrypted images.

The sharing account configures a trust policy for the recipient account or resource directory scope and attaches the needed KMS permissions. Never use a wildcard principal covering the entire Internet/cloud when sharing with a single partner.

For **encrypted images using the service key**, make a copy encrypted with a **CMK** per supported procedures before sharing where required by docs; service keys do not support full cross-account sharing like CMKs.

### 9.4. Cross-region recovery must include key usability

A successful DR exercise satisfies **two** conditions:

1. Snapshots/images/data have been copied to and exist in the standby region.
2. The target region/account can **use the required KMS key** and launch/start ECS with encrypted resources.

Copying snapshots while forgetting key permissions causes recovery to fail during an actual outage. Likewise, RPO/RTO cannot be judged from snapshot schedules alone: drill restoring filesystems, app dependencies, and IAM/KMS together.

## 10. CMK Lifecycle: Rotation, Disabling, and Deleting

### 10.1. Distinguishing key rotation from re-encrypting disks

**KMS key rotation** rotates key material or key versions per key type and KMS service features. It **does not mean** all existing encrypted cloud disks or snapshots are instantly rewritten under a different key ID.

**Re-encryption/re-keying of a disk copy** can be performed via snapshot copy/image copy with the new CMK per ECS procedures. To migrate all resources from CMK A to CMK B, build an **inventory** of disks/snapshots/images and execute a cutover; do not merely move an alias or enable rotation and delete CMK A.

An **alias** is just a pointer to a key in KMS. Pointing an alias to a new key does not alter ciphertext data keys already bound to older disks.

### 10.2. Why disabling or deleting a CMK is dangerous

A CMK may be needed to decrypt data keys for:

- System disks: needed for boot or accessing OS data.
- Data disks: needed for I/O and application operation.
- Encrypted snapshots: needed for restoring or creating new disks.
- Encrypted custom images: needed for launching/starting ECS from the image.

**Disabling an active key can break I/O or prevent booting; deleting a key can cause irreversible data loss.** Alibaba Cloud explicitly warns that customers bear responsibility for data loss caused by disabling/deleting keys.

Never "test disabling a production CMK to verify disks are encrypted." For routine checks, use **console/API metadata, Cloud Config, and audits**. If an organization runs key-failure chaos drills, run them strictly on **completely isolated test ECS instances and test keys**, with disposable data and an approved rollback plan.

### 10.3. Inventory runbook before retiring a key

1. Identify **CMK ID, region, owner, aliases**, and usage scope.
2. List all **encrypted disks, snapshots, custom images, and related copies**, including shared resources.
3. Identify which resources are production, dormant, standby, or DR.
4. Check deployment templates, autoscaling configurations, automation, and default encryption settings referencing the key.
5. Create/copy **replacements using the new key** per product workflows; ensure independent snapshot/restore per policy.
6. Test launching ECS/disks from replacements and verify data, apps, permissions, and networking.
7. Cut over traffic, stop all workflows creating new resources with the old CMK, and monitor audits.
8. Confirm zero remaining needed resources or data depend on the old CMK.
9. Proceed with disable/scheduled deletion only under multi-person approval and retention rules.

**Key deletion is a data-recoverability decision**, not routine resource cleanup.

### 10.4. When a key is disabled by mistake

- Identify timestamp of change, key ID, and affected resources; open an incident.
- Halt further disk/restore changes that could complicate investigation.
- If the key still exists and policy permits, authorized personnel evaluate **re-enabling the key** to restore access.
- Verify disk/OS health once the key is back, especially on ECS instances that hit boot/I/O failures.
- If the key was permanently deleted with no supported recovery path, fall back to **independent backups under another key or upstream data sources**; never promise old snapshots will restore.
- Conduct a postmortem; tighten admin permissions, alerts, and change approvals.

## 11. Practical Lab: Spring Boot on ECS With an Encrypted Data Disk

### 11.1. Scenario and safety boundaries

A **learning-report** service on ECS stores temporary CSV report files before pushing results to OSS. Data may include student details, so the cloud disk requires encryption at rest.

Lab environment:

- A **test** Linux ECS instance with zero production data.
- A **new ESSD data disk**, e.g. 40–80 GiB per region/quota limits.
- An approved **service key** or **test CMK**.
- Minimal VPC/vSwitch, Security Group, and IAM setup.
- Spring Boot app capable of writing a test file to the mount point.
- A RAM instance role scoped strictly to required OSS permissions if the exercise includes object uploads.
- Cloud Config or metadata queries to confirm Encrypted status.

**Never run format, delete, detach, or disable-key commands on resources outside the test environment.**

### 11.2. Architecture

~~~mermaid
flowchart LR
    USER["Tester"] -->|"HTTPS via LB / allowed path"| APP["Spring Boot on ECS"]
    subgraph STORAGE["ECS block storage"]
       APP --> FS["Filesystem /data/reports"]
       FS --> DISK["Encrypted ESSD data disk"]
       DISK -. "Encrypted DK metadata" .-> KMS["KMS service key or CMK"]
    end
    APP -->|"STS from instance role"| OSS["OSS reports/*"]
    AUDIT["Cloud Config / ActionTrail / Metrics"] -. "Evaluate and audit" .-> DISK
    AUDIT -. "Key operations" .-> KMS
~~~

**Note:** the app's role for reading/writing OSS is independent of ECS's **`AliyunECSDiskEncryptDefaultRole`** used with CMKs to encrypt the disk.

### 11.3. Step-by-step workflow

**Step 1 — Prepare KMS and permissions.** If baseline encryption at rest suffices, use the service key. If custom lifecycle control is needed, create a valid test CMK in the same region per product rules, assign an owner, and authorize the ECS service role when prompted.

**Step 2 — Create the data disk.** Open ECS console → Disks → Create Disk. Pick the matching region/zone, a supported ESSD category, and enable Encryption. Select the approved key and create the disk.

**Step 3 — Verify metadata before use.** Check disk details for `Encrypted` status and key ID/alias. Record the disk ID (never store plaintext cryptographic keys in docs).

**Step 4 — Attach to test ECS.** Attach to a compatible instance. On Linux use read-only **`lsblk`** and **`blkid`** to identify the device. Format a filesystem only after confirming it is a brand-new empty disk per your OS admin runbook.

**Step 5 — Mount and test writes.** Create a secure mount point, grant OS ownership/permissions to the Spring Boot process user, and write a dummy file. Never confuse cloud disk encryption with Linux read/write permissions.

**Step 6 — Verify the application.** Read back the file, compute its checksum, and restart Spring Boot to confirm data persists properly. Use TLS and authentication if exposing HTTP endpoints.

**Step 7 — Create a snapshot.** Pause writes or capture a consistent snapshot per app capabilities. Verify the snapshot inherits Encryption and the key.

**Step 8 — Test restore.** Create a **second test disk from the encrypted snapshot**, attach to a test host, and verify file/checksum. Avoid attaching duplicate filesystems concurrently in ways that risk corruption.

**Step 9 — Verify permissions.** Confirm the RAM user can create encrypted disks yet is blocked from creating unencrypted disks when guardrails apply; operational users cannot disable/delete CMKs.

**Step 10 — Clean up.** After archiving lab logs/evidence and checking dependencies, destroy test disks/snapshots per procedure. **Never delete the test CMK until confirming zero resources still require it for decryption.**

### 11.4. Test matrix

| Test Case | Action | Expected Result |
| --- | --- | --- |
| New disk is encrypted | Inspect ECS disk metadata | `Encrypted = true`; correct key |
| Guest OS works normally | Read/write test files | File and checksums accurate |
| Snapshot inherits encryption | Snapshot the encrypted disk | Snapshot encrypted and recoverable |
| Restore from snapshot | Create new disk, mount on test ECS | File reads cleanly |
| RAM guardrail | Restricted RAM user tries unencrypted disk | Denied |
| Separation of duties | Application role tries `kms:DisableKey` | Denied |
| KMS key availability | Check key status via KMS metadata | Key `Enabled`/usable per design |
| Audit | Create disk, change perms, call KMS | Trace recorded in enabled logs |
| Spring Boot → OSS | Use instance role with granted OSS perms | Test object upload/read succeeds |
| DR readiness | Test snapshot/copy restore with key in target region | Succeeds with valid perms and support |

Do not include **disabling a real CMK** in basic labs; doing so can trigger I/O errors and data loss even if the operator plans to "re-enable it afterward."

### 11.5. Lab evidence record

~~~yaml
labResult:
  project: "learning-report-test"
  disk:
    diskId: "d-example-only"
    category: "ESSD-supported"
    encrypted: true
    keyType: "service-key-or-cmk"
    keyIdRecordedSecurely: true
  roleSeparation:
    ecsKmsServiceRole: "authorized-if-cmk"
    springBootInstanceRole: "oss-scoped-only"
  verified:
    - "filesystem-write-and-read"
    - "encrypted-snapshot-metadata"
    - "restore-from-snapshot"
    - "unauthorized-create-disk-denied"
    - "kms-key-admin-denied-for-app"
  cleanup:
    backupChecked: true
    keyDependenciesChecked: true
~~~

This record is strictly a report template, **not an executable configuration file**, and contains no real student data or secrets.

## 12. Troubleshooting Encryption and Key Usage Issues

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Encryption option not visible | Disk category/instance type/region unsupported | Check feature matrix for ECS family, ESSD, region |
| Cannot select CMK | Wrong region, invalid key state/algorithm, missing permissions | KMS key state, key type, role authorization |
| Permission error creating disk with CMK | `AliyunECSDiskEncryptDefaultRole` not authorized or policy insufficient | ECS console Authorize, RAM role, and KMS access |
| RAM user cannot create disk | Guardrail Deny on unencrypted disks, missing ECS perms | Inspect RAM policy and condition keys |
| Linux does not see new data disk | Not attached, wrong zone, OS device rescan needed | ECS disk state, ENI/instance, `lsblk` |
| Disk visible in Linux yet unmounted | Not partitioned/formatted or wrong `fstab` | Inspect read-only before making edits |
| Snapshot fails to restore | CMK disabled/deleted, missing perms, snapshot/copy unready | Key state, IAM, snapshot status |
| ECS system disk fails to boot | Key unusable, image/disk config, OS error | KMS & ECS audits, console, backup/DR |
| Cross-region snapshot copy fails | Incompatible region/key/perms, fees/quotas, snapshot state | Copy requirements, KMS region, billing |
| Disk created from snapshot has unexpected key | Inheritance or re-key rules during create/copy | Disk encryption details and snapshot lineage |
| Spring Boot gets Permission denied reading file | OS file ownership/mount permissions | Linux UID/GID, mode; do not confuse with KMS |
| Spring Boot gets OSS AccessDenied | RAM instance role/bucket policy missing perms | STS principal, OSS Actions/Resources |
| Cloud Config flags non-compliant | Existing disk is unencrypted | Plan migration; cannot toggle directly |
| High KMS/snapshot costs | CMK/KMS instance or copy/re-key created full copies | KMS billing, snapshot copies, retention |

### 12.1. Diagnostic sequence

1. **Identify resources:** ECS instance ID, disk ID, snapshot/image ID, region, account, CMK ID.
2. **Check configuration:** is the disk Encrypted, which key, key status, and KMS instance type.
3. **Check permissions:** RAM user/operator, ECS service role, share roles, and key access for each operation.
4. **Check resource states:** disk Available/In Use, ECS Running/Stopped, snapshot Available.
5. **Separate KMS errors from OS errors:** key/ciphertext issues differ from ext4/xfs mounts or Linux permissions.
6. **Gather audit trails:** Cloud Config, ActionTrail, and configured logs; scrub sensitive data.
7. **Avoid destructive troubleshooting steps:** never format, delete snapshots, or disable/delete keys.
8. **Recover via verified copies** if necessary, document impact, and update runbooks.

## 13. Monitoring, Compliance, and Cost

### 13.1. What to observe

| Layer | Signal | Suggested Source |
| --- | --- | --- |
| ECS cloud disk | Encrypted flag, key ID, disk category, attach state | ECS console/API |
| Compliance | Whether system/data disks are encrypted | Cloud Config |
| Key management | Enabled/Disabled, policy changes, lifecycle actions | KMS console and enabled audits |
| Identity | Who created disks, changed key perms, shared snapshots | RAM and ActionTrail |
| Availability | ECS boot success, disk I/O errors, failed restarts | CloudMonitor, ECS/OS logs |
| Backup | Snapshot success, copy/restore state, retention | ECS Snapshots and DR reports |
| Billing | Disk, KMS instance, KMS operations, snapshot copies, cross-region traffic | Billing/Cost Center |

Alerts should identify **key ID, owner, and dependent resource list**, not just "KMS error." When one key backs many applications, any key state change has broad blast radius.

### 13.2. Costs to distinguish

Per ECS documentation as of October 2026:

- **Disk encryption** carries no extra surcharge over unencrypted disks of the same category/capacity.
- The **ECS service key** used for disk encryption requires no separate key fee.
- **CMKs/KMS instances and billed KMS features** can incur charges depending on key management setup.
- **Snapshot storage** is billed; **snapshot copies**—especially **cross-region** or re-keyed copies—can trigger full copy storage, KMS charges, and data transfer.
- **Migrating legacy disks to encrypted disks** may require temporary parallel disks/snapshots, briefly increasing migration costs.

Estimation template:

~~~text
Total monthly cost
  = ECS instance + encrypted disk capacity/IO performance
  + CMK / KMS instance or operations (if used)
  + snapshot storage and retention
  + snapshot copy / cross-region data transfer
  + temporary disks used for migration
  + logging/monitoring/audit
~~~

Never read "Key fees are free" in the ECS service-key guide and conclude **every CMK, KMS instance, and snapshot copy is free**. Check current pricing for your account's region, plan, and billing model.

### 13.3. Recommended operational policies

- Enable default encryption in supported accounts/regions per organizational policy.
- Enforce RAM guardrails blocking unencrypted disk creation and review Cloud Config periodically.
- Separate **KMS key administrator** rights from **ECS operator** and application roles.
- Track keys lacking clear owners, keys nearing retirement, and resources still bound to old keys.
- Audit image/snapshot sharing permissions, especially cross-account.
- Practice restoring from encrypted snapshots using real usable keys.
- Maintain retention/backup policies keeping independent copies aligned with RPO/RTO.
- Retain audit logs covering key policy edits, disabling, scheduled deletion, and resource sharing per regulations.
- Schedule migrations proactively whenever non-compliance is detected on live systems.

## 14. Common Misconceptions

**"If the disk is encrypted, an attacker with root cannot read files."** False. Disk encryption is transparent to the guest OS; authorized processes inside the host receive decrypted data.

**"CMK and data key are the same thing."** False. The data key encrypts blocks; the KMS key wraps/protects the data key under envelope encryption.

**"Just attaching a RAM instance role with `kms:Decrypt` encrypts the cloud disk."** False. Encryption must be enabled at disk creation; ECS uses its own service-role integration for CMKs.

**"You can toggle encryption directly on any old disk without replacing it."** False. ECS documentation requires snapshot/image copies and creating replacement disks/instances.

**"Snapshots of encrypted disks are plaintext."** False. Snapshots inherit encrypted status.

**"Key rotation and changing the CMK of running disks are the same operation."** False. KMS rotation does not automatically re-encrypt all existing disks/snapshots bound to an old key under a new key ID.

**"As long as snapshots exist, you can delete the CMK."** False. Encrypted snapshots still require a valid key for decryption.

**"Disabling a key only blocks creating new disks."** False. It can break existing data/system disks or render them unrecoverable.

**"Service keys have the same lifecycle controls as CMKs."** False. Service keys are Alibaba Cloud-managed and cannot be disabled/deleted at will by customers.

**"Cloud disk encryption alone secures HTTPS traffic."** False. Inter-service and app connections require separate transport security.

**"Cloud Config will automatically encrypt old disks."** False. The rule detects compliance; conversion requires a migration plan.

**"Creating an encrypted snapshot in region A automatically provides DR in region B."** False. You must copy/restore resources and verify KMS permissions in the target region.

**"Free encryption means zero KMS or backup charges."** False. Free service keys and zero disk-encryption surcharge are separate from CMK/KMS instance fees, snapshot copies, and data transfer.

## 15. Implementation Checklist and Review Questions

### 15.1. Checklist

- [ ] Classified data across system disks, data disks, local disks, and object storage.
- [ ] Confirmed disk category, ECS family, region, and KMS key type support encryption.
- [ ] Decided between ECS service key and CMK per governance/compliance needs.
- [ ] Enabled Encryption at disk creation; verified Encrypted flag and key association afterward.
- [ ] For CMKs, completed ECS service role authorization and confirmed key is Enabled.
- [ ] Separated ECS operator, KMS admin, audit, and app RAM instance roles.
- [ ] Configured RAM Deny guardrails blocking unencrypted disk creation if required by policy.
- [ ] Cloud Config evaluates both system and data disks, with owners assigned for non-compliance.
- [ ] Zero destructive formatting or disk-swap steps run on live resources.
- [ ] When migrating old disks, tested encrypted snapshot/image copies and restores.
- [ ] Verified snapshots of encrypted disks preserve encryption and key association.
- [ ] When sharing encrypted images/snapshots, restricted accounts and corresponding key permissions.
- [ ] Maintained inventory of disks, snapshots, images, autoscaling templates, and DR copies per CMK.
- [ ] Never disable/delete keys while resources still require decryption.
- [ ] Two-person approval workflow enforced for sensitive KMS key lifecycle operations.
- [ ] Auditing and alerts enabled for key policy/state changes, ECS disk creation, and cross-account sharing.
- [ ] Restore tests executed from encrypted snapshots using real target key permissions.
- [ ] Cost budgeted for disks, KMS/CMK, snapshots, cross-region copies, and migrations.
- [ ] OS file permissions, app credentials, TLS, and backends secured alongside encryption at rest.

### 15.2. Self-assessment questions

1. Which key types make up envelope encryption? How do data keys and KMS keys differ in role?
2. Does cloud disk encryption stop a root process inside a running ECS from reading files? Why or why not?
3. When should you choose a service key versus a CMK?
4. Does **`AliyunECSDiskEncryptDefaultRole`** differ from a Spring Boot workload's instance RAM role?
5. Why should an ECS operator not hold `kms:DisableKey` or key-deletion permissions by default?
6. Can `Encrypted` be toggled directly on an existing unencrypted data disk in use?
7. To migrate an old data disk to a new CMK, what snapshot workflow is required?
8. Do snapshots created from encrypted disks require KMS keys during restoration?
9. Does pointing a key alias to a new target automatically re-encrypt all old ciphertext under the new key?
10. When sharing an encrypted snapshot with another account, beyond ECS permissions what other permissions matter?
11. Which RAM guardrail blocks creating unencrypted disks? Does it automatically fix old disks?
12. Which Cloud Config rule checks both system disks and data disks?
13. What can happen if a system disk's CMK is disabled?
14. Why is having encrypted snapshot backups without usable keys insufficient to guarantee DR?
15. What additional costs must be considered when re-keying snapshots across regions?

**Hints:** (1) DK encrypts data; KMS key encrypts/protects DK. (2) No; guest OS receives decrypted data on legitimate access. (3) Service key for baseline needs; CMK when custom lifecycle/permissions/audits are needed. (4) Yes; the system role handles ECS–KMS integration, unlike the workload role calling OSS. (5) One key mistake can render many disks/snapshots undecryptable. (6) No; requires an encrypted copy and new disk. (7) Snapshot → Copy and Encrypt → new disk → test/cutover. (8) Yes. (9) No. (10) KMS key permissions/trust role for the recipient account. (11) Conditions like `ecs:IsDiskEncrypted` and system disk equivalents; does not modify existing resources. (12) `ecs-disk-all-encrypted-by-kms`. (13) Boot/I/O failures; requires incident response. (14) Recovery requires both data and decryption capability. (15) Snapshot storage, full copies, KMS, and data transfer.

## 16. Alibaba Cloud References

Capabilities, limits, and pricing can vary by region and release. Official documents used as the basis for this lesson:

- [ECS: Disk Encryption](https://www.alibabacloud.com/help/en/ecs/user-guide/encryption-overview) — envelope encryption, key types, disk lifecycle, and converting legacy disks (updated 23/10/2026).
- [ECS: Grant encryption permissions for ECS resources](https://www.alibabacloud.com/help/en/ecs/user-guide/encryption-related-permissions) — service keys, `AliyunECSDiskEncryptDefaultRole`, and sharing encrypted resources (updated 17/08/2026).
- [ECS: Use encrypted disks](https://www.alibabacloud.com/help/en/ecs/user-guide/use-encrypted-cloud-disks) — selecting cloud disk encryption and CMKs.
- [ECS: Encrypt ECS data](https://www.alibabacloud.com/help/en/ecs/user-guide/encrypt-data-stored-on-ecs-resources) — system disks, data disks, snapshots, images, and limitations.
- [ECS: Copy a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/copy-a-snapshot) — Copy and Encrypt, changing KMS keys, cross-region copies, and fees (updated 23/10/2026).
- [ECS: Enforce disk encryption with a custom RAM policy](https://www.alibabacloud.com/help/en/ecs/user-guide/prohibit-ram-users-from-creating-unencrypted-cloud-disks) — Deny policies based on `ecs:IsDiskEncrypted`.
- [Cloud Config: KMS encryption is enabled for ECS disks](https://www.alibabacloud.com/help/en/cloud-config/latest/enable-kms-encryption-for-ecs-disks) — rule auditing system and data disks, with no automatic remediation.
- [KMS: Cloud services integrated with KMS](https://www.alibabacloud.com/help/en/kms/key-management-service/alibaba-cloud-services-that-can-be-integrated-with-kms) — ECS and KMS integration model.
- [KMS: Manage a key alias](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-a-key-alias) — aliases point to keys without modifying ciphertext.
- [RAM documentation](https://www.alibabacloud.com/help/en/ram/) — identity management, access permissions, and auditing.

**Cloud disk encryption is only reliable when both data and keys are managed across the entire lifecycle.** A secure ECS setup enables encryption from disk creation, scopes ECS–KMS authorization appropriately, separates admin duties from usage, tests snapshot restores, governs key lifecycles with approvals, and monitors both cost and recoverability. Under these controls, Spring Boot applications and learning workloads on Alibaba Cloud can scale while protecting stored data verifiably.
