# NAS, Access Protocols, and Mount Targets on Alibaba Cloud

## 1. Context and Objectives

An Orders application runs on two ECS instances across two Availability Zones (AZs). Either machine may handle requests to upload invoice images or read report files. If images are written only to the system disk of ECS A, a request routed by ALB to ECS B will not find the file. Placing files in a network-shared directory allows both machines to see the same files without manual copying after every write.

Alibaba Cloud **File Storage NAS (Network Attached Storage)** provides managed file storage accessed via NFS or SMB. Applications use familiar file and directory read/write semantics while NAS manages storage capacity and infrastructure. However, proper design also requires choosing the right **file system type, protocol, mount target, VPC network path, and access permissions**.

Within the **Block and File Storage** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson focuses on:

- Choosing NAS compared to ECS cloud disks and Object Storage Service (OSS).
- Distinguishing General-purpose NAS from Extreme NAS; selecting NFSv3, NFSv4.0, or SMB based on clients.
- Understanding the relationship **file system → mount target → VPC/vSwitch → ECS/ACK/client → mount directory**.
- Mounting NAS on Linux/Windows ECS and verifying file visibility across two machines.
- Separating network access controls, permission groups, POSIX/Windows permissions, RAM, and encryption.
- Designing multi-AZ file sharing, estimating performance, backups, monitoring, and costs.
- Troubleshooting mount failures, permission denied errors, stale mounts, missing connectivity, and boot misconfigurations.

**The goal is not building an NFS server on an ECS instance.** NAS is a managed file system service; ECS acts solely as a client accessing it via a mount target.

## 2. When Should You Use NAS Instead of ESSD/Cloud Disks or OSS?

The three storage models serve distinct usage patterns:

| Criterion | Cloud Disk / ESSD (block) | File Storage NAS (file) | OSS (object) |
| --- | --- | --- | --- |
| Primary interface | Block device formatted by OS into a filesystem | NFS/SMB, presented as directory or network drive | Object API, bucket/key |
| Access example | `/dev/vdb`, filesystem on disk | `/mnt/orders-shared/invoice.pdf` | `oss://orders-files/invoices/123.pdf` |
| Multi-machine concurrent reads | Conditional on multi-attach and filesystem/locking; not safe by default | One file system mountable by many clients concurrently | Multiple clients calling object read/write APIs |
| Suitable scenarios | System disks, DBs needing block I/O, local filesystems | Home directories, legacy apps, shared files, container PVs | Images/videos, durable documents, archives, static objects |
| Data granularity | Block | File/directory | Object |
| Data permissions | OS/filesystem and disk resource controls | Permission groups + POSIX UID/GID/ACL or SMB/AD ACLs | RAM, bucket policies, object ACLs, signed requests |
| App accessibility | Typically requires host attach/mount | Client needs network path to mount target and mount | SDK/HTTP API, ideal for cloud-native apps |

If an application can call the OSS SDK directly to store images or export reports, **OSS is usually the natural fit for object data**, avoiding unnecessary NAS overhead. If a legacy application uses `open()`, `fopen()`, shared directories, or tools requiring a POSIX/Windows filesystem, NAS minimizes code rewrites.

**Do not replace database transactions by having multiple ECS instances write DB files onto NAS** unless the engine explicitly supports it. NAS provides file sharing; it does not resolve transactional locks, database consistency, or replication mechanics.

## 3. Components of NAS Architecture

```mermaid
flowchart TD
    subgraph R["One Alibaba Cloud Region"]
      subgraph V["VPC orders-prod: 10.42.0.0/16"]
        A["ECS app-a / AZ A\n10.42.0.20"]
        B["ECS app-b / AZ B\n10.42.1.20"]
        M["NAS Mount Target\nDNS name + permission group\nvSwitch in VPC"]
        A -->|"NFS/SMB"| M
        B -->|"NFS/SMB"| M
      end
      F[("NAS File System\nshared orders files")]
      M --> F
    end
```

Each layer addresses a distinct concern:

| Concept | Nature | Who Configures It? |
| --- | --- | --- |
| **NAS file system** | File/directory namespace holding data and metadata | Select NAS type, storage class, protocol, encryption |
| **Mount target** | Network endpoint for compute to reach the file system, exposed as a NAS domain name | Select VPC, vSwitch, and permission group |
| **Permission group** | Set of IP/CIDR rules and access permissions linked to a mount target | Allow source clients, read-only/read-write, NFS squash rules |
| **ECS/ACK/FC client** | Compute accessing files via supported protocols | Configure network, mount path, user/identity |
| **Client mount point** | Local path such as `/mnt/orders-shared` or `Z:` | Mount command, `fstab`, or drive mapping |
| **NAS access point** | Access mechanism distinct from mount targets supporting app-scoped policies/paths for General-purpose NFS | Use when isolating app-level access via access points |

**Do not confuse "mount target" with "mount directory."** A mount target is a service endpoint such as `<file-system-id>.<region>.nas.aliyuncs.com`. A mount directory is the local path where a client mounts NAS, such as `/mnt/orders-shared`. Multiple ECS instances can share the same mount target while mounting onto different local directories.

### 3.1. Region, VPC, and Availability Zone relationships

The simplest topology places NAS and ECS in the same Region with the mount target in the **same VPC** as ECS. VPC routes, DNS, Security Groups, and permission groups must allow clients to reach the NAS endpoint.

Per Alibaba Cloud documentation, **General-purpose NAS supports cross-AZ client mounting within the same Region**, allowing ECS in AZ A and ECS in AZ B to access the same file system given valid networking and permissions. For **Extreme NAS**, place compute and NAS in the same AZ to avoid performance degradation. This is a placement/latency recommendation, not a promise that all multi-AZ topologies share identical latency.

Connectivity from **another VPC in the same Region** can use an additional mount target in the target VPC (within quota) or supported CEN/PrivateLink designs. Never assume two VPCs automatically route to each other simply because they belong to the same account. On-premises/IDC or cross-Region access requires specialized guidance, routing, DNS, security, and latency evaluation; never treat mounting over the public Internet as a default pattern.

## 4. Choosing Between General-Purpose NAS and Extreme NAS

Alibaba Cloud NAS offers product lines with distinct properties:

| Criterion | General-Purpose NAS | Extreme NAS |
| --- | --- | --- |
| Focus | Multi-purpose file sharing, flexible capacity scaling, Linux/Windows per protocol | Low-latency / high-I/O performance workloads |
| Performance tiers | Capacity, Premium/Performance, or currently supported regional tiers | Standard/Advanced and product-specific specs |
| Protocols | NFSv3/NFSv4.0 or SMB for matching file systems | **NFSv3** only; SMB not supported |
| Common clients | ECS, containers, FC, PAI where mount is supported | Performance-sensitive Linux workloads placed close to data |
| Multi-AZ | General-purpose permits cross-zone mounts | Prefer same AZ to avoid performance loss |
| Capacity billing model | Normally billed by actual used capacity | Typically billed by **provisioned capacity** and duration |
| Examples | Document sharing, home directories, web assets, container volumes | HPC/CI/CD and latency-sensitive workloads per service specs |

**Note:** storage class names, capacity limits, throughput, and encryption/lifecycle features vary by Region and release. Before purchasing, consult the current NAS product catalog to check IOPS, throughput, file count, latency, and cost.

### 4.1. Can one file system use both NFS and SMB?

When creating a General-purpose NAS, you choose the protocol type for the file system. Do not assume an NFS file system can simultaneously be mounted via SMB just by changing ports or commands. If Windows apps need SMB while Linux apps need NFS with different semantics, design accordingly: separate file systems with data sync, or use an **SMB client on Linux** when sharing the same SMB target and supported by features.

### 4.2. Choosing a storage class from real requirements

For instance, an Office document share with light writes may favor General-purpose Capacity NAS. A build cluster or AI pipeline with many clients and heavy I/O may need a higher performance tier. **Never treat 1 TiB of capacity as proof that throughput reaches threshold X**: check tier specs, capacity-based scaling, file-size limits, client concurrency, and benchmark results.

## 5. Protocols: NFSv3, NFSv4.0, and SMB

### 5.1. NFS: filesystem protocol for Linux

Alibaba Cloud General-purpose NAS supports **NFSv3 and NFSv4.0**; Extreme NAS supports only **NFSv3**. Current documentation generally recommends NFSv3 for common performance workloads. When multiple Linux ECS instances must modify the same file concurrently and rely on **file/range locking**, consider NFSv4.0 per NAS guidance and application locking behavior.

| Aspect | NFSv3 | NFSv4.0 |
| --- | --- | --- |
| NAS support scope | General-purpose and Extreme | General-purpose |
| Locking | Separate mechanism, relies on NLM/mount setup | Integrated stateful locking and range locking |
| Use case | Standard Linux file sharing, throughput | Multiple clients editing shared files needing locking semantics |
| Common mount options | `vers=3,nolock` in Alibaba Cloud examples | `vers=4,minorversion=0` |
| Performance notes | Generally recommended by Alibaba Cloud | Must benchmark with real apps and concurrency |

Select mount options matching NFS version, locking needs, and NAS type. **Never use `nolock` for workloads genuinely needing NFSv3 locking** without testing consequences. Nor should you assume NFSv4.0 allows arbitrary concurrent writes to one file without application contention rules.

### 5.2. SMB: file sharing protocol for Windows

**SMB (Server Message Block)** suits Windows ECS and applications expecting shares like `\\server\share`. General-purpose NAS supports SMB **2.1 and above** per NAS docs; Extreme NAS does not support SMB. Windows typically maps drive letters like `Z:` or uses UNC paths.

Key details to verify:

- Access over **TCP 445** from client to mount target.
- Default share path in Alibaba Cloud examples is `\\<mount-target>\myshare`, where `myshare` is the NAS share name.
- File access rights may involve ACLs, Active Directory (AD), and login models per architecture.
- When newer OSes enforce SMB signing or security defaults, verify compatibility with the NAS version; **never casually disable SMB signing or enable insecure guest logon in Production** just to make mounting quick, as doing so lowers system security posture.

**Windows and Linux applications reading the same SMB NAS** can work when Linux uses SMB/CIFS under supported versions/features, yet check case sensitivity, ACLs, filenames, locking, and encoding. Never assume POSIX/NFS and SMB behave identically.

### 5.3. Quick protocol selection table

| Requirement | Initial Recommendation | Additional Checks |
| --- | --- | --- |
| Two Linux ECS instances sharing outputs | General-purpose NAS NFSv3 | UID/GID permissions, latency, and mount options |
| Multiple Linux processes needing file/range locking | General-purpose NAS NFSv4.0 | App concurrency, locking behavior, and benchmarks |
| Windows ECS sharing documents | General-purpose NAS SMB | TCP 445, SMB security/ACL, Windows accounts |
| Linux + Windows sharing the same folder | SMB NAS with compatible clients | Linux/Windows SMB/CIFS compatibility |
| Low-latency Linux workload | Extreme NAS NFSv3 | AZ placement, provisioned capacity/cost |
| App uses object API instead of filesystem | OSS rather than NAS | IAM/OSS policies and object semantics |

## 6. Mount Targets: Endpoints, Network Placement, and Limits

A **mount target** is the access address of a file system inside a network environment. After creating NAS, you use or create a mount target and attach a VPC, vSwitch, and **permission group** to that endpoint.

```text
NAS File System: nas-orders (NFS)
   |
   +-- Mount target #1: VPC orders-prod
   |       vSwitch: vsw-nas-a
   |       DNS: <file-system-id>.<region>.nas.aliyuncs.com
   |       Permission Group: orders-prod-nas-rw
   |       |
   |       +-- ECS A (AZ A) /mnt/orders
   |       +-- ECS B (AZ B) /mnt/orders
   |
   +-- Mount target #2 (if type/quota allows):
           VPC shared-services
           Permission Group: shared-read-only
```

### 6.1. How are mount targets created?

In the NAS Console:

1. Select the Region and File System List, and open the target NAS file system.
2. Open **Mount Targets** and click **Add Mount Target** if no suitable endpoint exists.
3. Choose **VPC Network**, VPC, vSwitch, and permission group.
4. Create the endpoint; copy the exact **mount target address** returned by the console.
5. Verify client ECS instances are in the same VPC (or supported connected network) and can resolve DNS.

Per quick-start docs, General-purpose NAS can auto-create a default mount target when the file system is created; Extreme NAS may require manual creation. Either way, never guess the DNS name from the file system ID: copy the **actual value** from the console/API.

### 6.2. Quotas to remember

**Manage mount targets** docs updated September 2026 state:

- General-purpose NAS: **up to two mount targets** per file system.
- Extreme NAS created before 19/01/2024: **one** mount target.
- Extreme NAS created on or after 19/01/2024: **up to two** mount targets.

Quotas and special capabilities vary by edition/account; if more are needed, follow official support channels or appropriate VPC connectivity designs. Never confuse "two mount targets" with "only two ECS instances can mount": **many clients sharing a single endpoint** is normal.

### 6.3. Mount targets are network and policy boundaries

Each mount target binds **one permission group**; the same permission group can be reused across multiple mount targets. Adding an endpoint to a VPC does not expose files to all clients if blocked by permission groups, routing, or Security Groups. Conversely, the **default VPC permission group can grant broad access across all VPC IPs**, so Production should replace it with a tightly scoped custom group.

**Mount targets do not switch protocols via a flag.** File system protocol, service ports, and client software must match.

## 7. Preparing VPC, Security Groups, and Permission Groups

### 7.1. Networking before mounting

With Linux ECS `10.42.0.20` and a second ECS `10.42.1.20`:

| Check | Valid Condition |
| --- | --- |
| Region | ECS and NAS follow a supported topology, normally the same Region |
| VPC | Endpoint and ECS in the same VPC, or explicitly engineered cross-VPC connectivity |
| DNS | ECS resolves the mount target domain to a reachable IP |
| Route | Forward and return paths valid without overlapping routes |
| Security Group / NACL | Does not block TCP ports needed to reach the mount target |
| NAS permission group | Source CIDRs of both ECS instances allowed with proper RO/RW |
| OS firewall | Does not block client NFS/SMB traffic |
| Local client | Compatible NFS tools or SMB client installed |

### 7.2. Network ports

| Protocol | Common Service Ports | Notes |
| --- | --- | --- |
| NFS | TCP **2049** | NFS data; check auxiliary ports per NAS/protocol |
| NFSv3 RPC | TCP **111** per NAS docs | RPC bind/mount/locking where applicable |
| SMB | TCP **445** | Required for Windows SMB connections |

Never apply an "open all ports" rule across every VPC. Alibaba Cloud NAS documents the exact ports per NAS type; check both Security Groups, permission groups, and routes. Open ports strictly from **approved client IPs/CIDRs** to required endpoints—never expose TCP 445/2049 publicly to the Internet.

### 7.3. NAS authorization via permission groups

In NAS Console → **Permission Groups**, create `orders-prod-nas-rw`, select the VPC, and add IP/CIDR rules:

| Source | Desired Access | Example Policy |
| --- | --- | --- |
| `10.42.0.0/24` (app-a) | Read/Write | ECS instances in app subnet A |
| `10.42.1.0/24` (app-b) | Read/Write | ECS instances in app subnet B |
| `10.42.30.0/24` (analytics) | Read-only if needed | Read-only access to reports |
| All other networks | No allow rule | Cannot mount through endpoint per design |

This is a **design matrix**, not an API config snippet. Scope CIDRs to actual client subnets rather than opening the entire `10.42.0.0/16` unnecessarily.

For **NFS**, permission groups also configure user mapping / root squash options where supported. Enable protection blocking client root from acting as NAS root when appropriate; never broadly set **`no_squash`** merely to work around `chown` errors. For **SMB**, combine permission groups with ACLs/AD per supported guides.

### 7.4. RAM differs from permission groups and OS file permissions

- **RAM** governs NAS control-plane APIs: creating/deleting file systems, editing permission groups, creating mount targets, managing backups.
- **Permission groups** govern which **network clients** NAS accepts and their RO/RW access.
- **POSIX UID/GID, mode bits, ACLs, or Windows ACLs** govern which users/processes read/write files **after** mounting succeeds.
- **Security Groups** govern network traffic at the ECS/ENI; they do not replace file permissions.

An ECS instance holding a `AdministratorAccess` RAM Role **cannot automatically read all NAS files** if blocked at the network layer or lacking filesystem permissions. Conversely, an IP allowed to mount does not grant an app permission to manage NAS via OpenAPI.

## 8. Hands-On NFSv3 on Linux ECS

### 8.1. Preparation

Assume:

```text
NAS type: General-purpose NAS, NFS protocol
Region: same Region as lab ECS
Mount target address: <mount-target>.nas.aliyuncs.com
ECS A: Alibaba Cloud Linux, in target VPC
ECS B: Alibaba Cloud Linux, in same VPC
Local mount directory: /mnt/orders-shared
```

`<mount-target>.nas.aliyuncs.com` is a placeholder only; **always use the exact hostname returned by the NAS Console**, without angle brackets when running commands.

On Alibaba Cloud Linux/CentOS/RHEL ECS:

```bash
sudo yum install -y nfs-utils
sudo mkdir -p /mnt/orders-shared
```

On Ubuntu/Debian ECS:

```bash
sudo apt-get update
sudo apt-get install -y nfs-common
sudo mkdir -p /mnt/orders-shared
```

After verifying TCP/2049, NAS permissions, and networking, mount General-purpose NAS using NFSv3:

```bash
# Replace DNS name in this example with your actual mount target address.
sudo mount -t nfs \
  -o vers=3,nolock,proto=tcp,rsize=1048576,wsize=1048576,hard,timeo=600,retrans=2,noresvport \
  file-system-id.region.nas.aliyuncs.com:/ \
  /mnt/orders-shared
```

This follows Alibaba Cloud's example for **General-purpose NAS NFSv3**. Parameters:

| Option | Meaning |
| --- | --- |
| `vers=3` | Select NFSv3 |
| `nolock` | Disables NFSv3 lock manager in this sample config; check app requirements |
| `proto=tcp` | Use TCP |
| `rsize=1048576,wsize=1048576` | Recommended read/write request/response block size |
| `hard` | Client keeps retrying I/O when server is temporarily unresponsive instead of failing prematurely |
| `timeo=600` | Timeout value in NFS client units (deciseconds), not 600 seconds |
| `retrans=2` | Client retransmission count |
| `noresvport` | Allows non-privileged source ports, aiding connection recovery |

**Important consequence of `hard`:** if NAS or the network becomes unavailable, reading/writing processes can **block waiting on I/O**; this trade-off prevents unsafe silent write/read failures. Implement application-level timeout monitoring and runbooks for mount disruptions. Never switch to `soft` merely to make commands return fast when data integrity matters.

### 8.2. Verifying the mount

```bash
findmnt /mnt/orders-shared
df -hT /mnt/orders-shared
mount | grep orders-shared
stat /mnt/orders-shared
```

Test read/write using a **dedicated lab-only file**:

```bash
# Run only when the dedicated lab directory has write permissions.
echo "from ecs-a" | sudo tee /mnt/orders-shared/nas-lab-check.txt
cat /mnt/orders-shared/nas-lab-check.txt
```

On ECS B, mount the **same file system** and run:

```bash
cat /mnt/orders-shared/nas-lab-check.txt
echo "from ecs-b" | sudo tee -a /mnt/orders-shared/nas-lab-check.txt
```

Return to ECS A and read again to confirm the shared dataset. **Never have two processes concurrently append to the same file to "prove" locking/atomicity**; this lab executes sequential controlled steps only.

### 8.3. NFSv4.0 case

If the application needs NFSv4.0 on General-purpose NAS, update mount options:

```bash
sudo mount -t nfs \
  -o vers=4,minorversion=0,rsize=1048576,wsize=1048576,hard,timeo=600,retrans=2,noresvport \
  file-system-id.region.nas.aliyuncs.com:/ \
  /mnt/orders-shared
```

Do not use `vers=4.1` or `4.2` simply because the OS client supports them: current General-purpose NAS docs specify **NFSv4.0**. Verify app file locks, caching, and retries; NFS locking alone does not resolve all write conflicts.

### 8.4. Extreme NAS uses different syntax

For **Extreme NAS**, only NFSv3 is supported and the sample export path is `:/share`, different from General-purpose NAS's `:/`:

```bash
sudo mount -t nfs \
  -o vers=3,nolock,noacl,proto=tcp,rsize=1048576,wsize=1048576,hard,timeo=600,retrans=2,noresvport \
  file-system-id.region.extreme.nas.aliyuncs.com:/share \
  /mnt/orders-shared
```

All hostnames in these three commands are **format templates**, not live endpoints. If a mount fails with `access denied` or `No such file or directory`, verify NAS type and export path before editing permission groups.

## 9. Automatic and Safe Mounting Across ECS Reboots

Manual mounts do not survive reboots. On Linux, use `/etc/fstab` or the NAS Console's **one-click mount**.

### 9.1. `/etc/fstab` example

After verifying a **successful manual mount**, add this line to `/etc/fstab` for General-purpose NAS NFSv3:

```fstab
file-system-id.region.nas.aliyuncs.com:/ /mnt/orders-shared nfs vers=3,nolock,proto=tcp,rsize=1048576,wsize=1048576,hard,timeo=600,retrans=2,_netdev,noresvport 0 0
```

`_netdev` informs the OS that this filesystem requires networking; `0 0` skips dump/`fsck` unlike local disks. With systemd, check `network-online` dependencies and your organization's boot-failure policy; some setups benefit from automount or retry wrappers so apps don't start before NAS is ready.

**Never reboot right after editing `fstab` without testing first.** Back up the config and test safely in the lab:

```bash
sudo umount /mnt/orders-shared
sudo mount -a -t nfs
findmnt /mnt/orders-shared
```

`umount` requires no active processes holding the directory open. In Production, unmounting can break live apps: schedule maintenance and validate on a test machine first.

### 9.2. One-click mount in the NAS Console

Alibaba Cloud supports **one-click mount for NFS on Linux ECS within the same VPC**; requires ECS `Running` and Cloud Assistant per OS conditions. It can configure automatic remounting on ECS restart. This feature **does not apply to SMB on Windows** and is not the standard path for cross-VPC mounts.

When ECS instances launch via Auto Scaling, ensure User Data/Cloud Assistant or IaC applies mount commands and permissions to **every new instance**, not only the initial instance.

### 9.3. Mounting over a directory containing existing data

Mounting NAS onto a Linux directory that already contains files **temporarily shadows** the local data underneath the mounted filesystem rather than migrating it onto NAS. Unmounting reveals the local files again. This frequently tricks teams into thinking "data disappeared" or causes containers to read stale local copies.

**Safe procedure:** create an empty mount directory, verify `findmnt` before apps write, migrate/copy data deliberately, and only then point applications to the path.

## 10. Mounting SMB on Windows ECS

**Prerequisites:** General-purpose NAS with SMB protocol, Windows ECS in the same VPC/Region per lab setup, actual mount target address, permission group allowing the ECS IP, and working TCP/445 connectivity.

Example using Windows Command Prompt:

```bat
REM Replace hostname with the actual mount target; myshare is the NAS share name.
net use Z: \\file-system-id.region.nas.aliyuncs.com\myshare
net use
```

On modern Windows Server, NAS docs mention `New-SmbGlobalMapping` when mapping drives across multiple users/processes:

```powershell
New-SmbGlobalMapping -LocalPath "Z:" -RemotePath "\\file-system-id.region.nas.aliyuncs.com\myshare" -Persistent $true
Get-SmbGlobalMapping
```

Commands shown here are examples; substitute the real NAS domain and verify PowerShell execution privileges. Never write plaintext passwords in startup scripts, source code, or user data. When SMB uses AD/ACLs, follow organization-approved identity/credential mechanisms and NAS documentation.

**Security warning:** Some newer Windows Server versions enforce defaults like mandatory SMB signing and blocking insecure guest logons. While NAS docs mention compatibility workarounds, **disabling SMB signing or enabling guest access weakens system security**. Only adjust after security review in approved environments; consider AD architecture, protocol versions, or alternative designs when requirements conflict.

Verify mapping status, read/write rights, and actual app behavior. A drive mapped inside an interactive Administrator session is not automatically visible to a separate Windows service; verify under the exact service account context.

## 11. Mount Targets vs. NAS Access Points: Not the Same Thing

An advanced NAS feature is **access points**. They are useful when multiple applications/datasets share one file system and need scoped root directories or identities per application.

| Component | Standard Mount Target | NAS Access Point |
| --- | --- | --- |
| Target | NAS file system via VPC endpoint | Application/namespace-scoped access configuration |
| Support | General-purpose, Extreme per protocol/quota | **General-purpose NAS NFS** |
| Controls | Permission groups, networking, POSIX/ACLs | Adds access point policies/RAM and root access directories |
| Encrypted transport | Per NAS/client config and features | **Mandates NFS encryption in transit** when ECS mounts an access point |
| Mount tool | OS NFS client / SMB client | `alinas` or Alibaba Cloud-supported client tools |
| When to use | Trusted ECS group in VPC with client-IP rules | Multiple apps requiring stricter isolation |

Do not copy ordinary `mount -t nfs` mount-target commands to replace the **access point + RAM policy + TLS** workflow. NAS access points have specific OS, Region, and mount-tool prerequisites; consult current feature docs.

Example **`fstab` line for an access point** from documentation (use only after configuring a real access point and the `alinas` client):

```fstab
access-point:/ /mnt/nas-ap alinas _netdev,tls,vers=3,ram 0 0
```

This line merely illustrates the mechanism; replace `access-point` with the real access point endpoint, ensure valid RAM policies, and never apply to SMB or Extreme NAS.

## 12. Sharing Files Across ECS, Containers, and Other Services

### 12.1. Two ECS instances behind an Application Load Balancer

In the Orders scenario, ALB routes HTTP requests to ECS A or ECS B. When both mount `/mnt/orders-shared`, apps access the same dataset.

However, you still must design:

- **Unique filenames** so concurrent requests do not overwrite each other, e.g., `invoices/<orderId>/<version>.pdf`.
- **Safe write workflow**: write to a temp file, flush/close, then rename per supported semantics so consumers never read partial files.
- **User permissions**: `orders-api` process UID/GID on both ECS instances must match NAS directory ownership/permissions.
- **Network share health monitoring**: a backend that loses its NAS mount must fail readiness checks instead of silently writing to the local directory beneath the missing mount.
- **Evaluate OSS** if the files are truly independent objects like images and PDFs, as OSS offers dedicated durability, lifecycle, and API access.

### 12.2. Kubernetes/ACK

ACK integrates NAS via StorageClass/PersistentVolume/PersistentVolumeClaim and supported CSI drivers. Having a `PersistentVolumeClaim` on a Pod does not automatically guarantee right permissions or AZ placement.

```mermaid
flowchart LR
    P1["Pod A / AZ A node"] --> PVC["PVC / PV via NAS CSI"]
    P2["Pod B / AZ B node"] --> PVC
    PVC --> MT["NAS Mount Target"]
    MT --> F["General-purpose NAS filesystem"]
```

When multiple Pods read/write concurrently, verify PV access modes, POSIX UID/GID, `SecurityContext`, `fsGroup`, locks, and CSI driver version behavior. Never assume any StatefulSet can safely share an RWX directory without application concurrency controls.

### 12.3. Function Compute, PAI, and IDC

NAS can serve FC/PAI and other services per integration features. On-premises/IDC connectivity requires private links via Express Connect/VPN/CEN per NAS guides with bidirectional routing and DNS; never expose public mount targets to the Internet.

**Networking and permissions** must be checked independently per service: FC needs VPC configuration and mount permissions; PAI has its own storage/dataset requirements; IDC introduces different latency and MTU considerations. Never copy an ECS Linux mount command verbatim onto every service.

## 13. POSIX Permissions, SMB ACLs, and Data Security Controls

### 13.1. File permissions differ from mount permissions

A client can successfully mount NFS yet fail to create files inside a folder if UID/GID lacks rights. Example:

```text
NAS permission group:
  10.42.0.0/24 -> RW

NAS file:
  /reports owner uid=1001, gid=1001, mode=0750

ECS process:
  uid=2001, gid=2001

Result:
  Network mount succeeds
  Yet process gets permission denied writing /reports
```

Verify user/process IDs and ACLs with `id`, `ls -ln`, `stat`, and `getfacl` where available. Ownership/permission changes must follow approval to avoid inadvertently opening the whole dataset.

### 13.2. RAM, encryption at rest, and encryption in transit

Alibaba Cloud NAS supports encryption at rest per product options, including NAS-managed keys or KMS/customer-managed keys under specific conditions. **Encryption at rest** protects stored data on the backend; it does not encrypt NFSv3 traffic from ECS over the network.

If network transport encryption is required, check **NFS encryption in transit/access points**, SMB security, and service versions; never tick "encrypt at rest" at creation and assume end-to-end TLS exists. NFS access points specifically require TLS connections per docs.

Disabling or deleting a KMS key can make encrypted data inaccessible; govern key lifecycles, RAM policies, and backups properly.

### 13.3. Least-privilege practices

1. Create separate permission groups per environment; avoid wide defaults in Production.
2. Grant network access strictly to required client CIDRs; track ECS scale-out/in or Auto Scaling IP changes.
3. Scope filesystem permissions by service account and directory; avoid `0777` everywhere without justification.
4. Avoid broad NFS `no_squash` when `root_squash` or proper user mapping suffices.
5. Audit changes to mount targets, permission groups, backups, and keys via RAM/ActionTrail.
6. Protect sensitive data inside NAS; never use NAS as a shared drop-box for secrets across every VPC host.

## 14. Performance, Sharing, and Multi-AZ

### 14.1. Latency and I/O profile

Because NAS travels over the network, latency depends on network paths, AZs, protocol, client kernel, metadata operation counts, file sizes, and load. Workloads with **many tiny files** can spend most time on metadata operations, whereas sequential large-file reads depend on throughput.

| Workload | Metrics to Measure | Optimization Direction |
| --- | --- | --- |
| Many clients reading large files | MB/s, latency, concurrency | Proper NAS tier, NFS mount options, bandwidth |
| Millions of small files | IOPS and metadata latency | Clean directory hierarchy, avoid excessive `list`/`stat` |
| Multiple writers on same file | Lock waits, overwrite errors, retries | NFSv4.0 or app-level locking as needed |
| Multi-AZ web app | p95 I/O, mount errors, read/write success | General-purpose cross-zone, test network faults and readiness |
| Container PV | Pod mount time, permission errors | CSI config, mount target in right VPC, UID/GID |
| Backups/archives | Storage used, cost, restore time | Capacity tier, lifecycle/recycle/backup policies |

Per Alibaba Cloud docs, NFSv3 typically offers better performance for General-purpose NAS when specialized locking isn't needed, and Extreme NAS should sit in the same AZ as compute to prevent latency penalties. Still, **benchmarking your actual workload** determines the right choice.

### 14.2. HA does not mean backups exist

General-purpose NAS allows clients across multiple AZs to share a single dataset. Yet:

- Accidental deletion immediately affects all clients.
- Ransomware or leaked credentials can encrypt or corrupt the share.
- An application bug can write bad files even while NAS hardware is healthy.
- Network links to mount targets and DNS can still suffer local faults.
- Multi-AZ access from ECS does not replace a regional DR strategy when an entire Region fails.

Configure **snapshots/recycle bin/Cloud Backup** per NAS type capabilities, set retention schedules, and test restores. For cross-Region DR, build independent replication/backup workflows and verify RPO/RTO rather than relying on two ECS instances mounting one NAS.

## 15. Billing and Capacity Control

NAS typically bills by **data volume and file system type**, though billing mechanics differ:

| Line Item | When Incurred | How to Control |
| --- | --- | --- |
| General-purpose NAS | Actual used capacity; tiered rates by Region/tier | Track data volume, file versions, retention |
| Extreme NAS | **Provisioned** capacity and duration, billed from creation | Provision only needed capacity/performance; clean up labs |
| IA/Archive storage classes | Lifecycle and retrieval/restore fees if enabled | Check minimum retention, retrieval fees, access patterns |
| Snapshots / recycle bin | Retained data and feature pricing per rate card | Cap retention; avoid keeping temp junk indefinitely |
| Cloud Backup | Backup storage/requests per policy | Schedule and test restores; monitor vault size |
| Network and compute | ECS, cross-zone/VPC, VPN/CEN, routes, logs, monitoring | Calculate total application cost, not NAS alone |

Per 2026 documentation, **General-purpose NAS** generally bills storage only when data is written; **Extreme NAS** bills provisioned capacity from creation time. Resource plans/SCUs can offset charges subject to terms and Region.

Illustrative budget example:

```text
Current shared data:       350 GiB
Projected monthly growth:   30 GiB/month
Recycle/backup retention:  per actual policy

Month 1 storage estimate:
350 + 30 = 380 GiB (excluding copies/backups)

Monthly cost ≈ hourly billable GiB × regional/tier unit rate
             + related backup/snapshot/restore/network charges
```

Do not calculate General-purpose NAS by multiplying **provisioned size** as with Extreme NAS. A nearly empty General-purpose file system does not incur the same storage fee as a full one, though lifecycle and backup settings can shift total charges.

## 16. Troubleshooting Mounts

### 16.1. Layer-by-layer investigation flow

```text
File system exists and is healthy?
  -> Mount target exists in right VPC/vSwitch?
  -> ECS resolves mount target DNS?
  -> Network routes and required TCP ports open?
  -> Permission group permits client IP?
  -> Client uses matching NFS/SMB version and export/share path?
  -> Mount succeeded?
  -> UID/GID/ACLs permit app read/write?
  -> Data actually resides on NAS (not shadowed local folder)?
```

### 16.2. Common errors table

| Symptom | Possible Cause | Checks / Resolution |
| --- | --- | --- |
| `No such file or directory` on mount | Wrong export path, missing NAS subdir, wrong NAS type | General-purpose uses `:/`, Extreme uses `:/share` in sample cmds; create subdir first |
| `access denied by server while mounting` | IP/CIDR missing from permission group, wrong export path | Cross-check ECS IP, RO/RW rules, share name |
| `Connection timed out` | Route, Security Group, NACL, firewall, or unreachable mount target | Test DNS + TCP/2049/111 (NFS), TCP/445 (SMB) |
| `unknown filesystem type nfs` | Missing NFS client utilities | Install `nfs-utils` or `nfs-common` |
| Windows cannot find share | Wrong UNC `myshare`, TCP 445 blocked, mapped under different user | Run `Test-NetConnection`, verify UNC and Windows user context |
| Mounted yet app gets `Permission denied` | POSIX UID/GID/ACLs, SMB AD, or root squash | Check `id`, `stat`, `ls -ln`, and filesystem policies |
| App writes to NAS yet other ECS doesn't see it | Clients mounted different filesystems/subdirs, or one lost its mount | Compare DNS names, `findmnt`, file IDs, and local mount paths |
| Local data vanished after mount | Mount shadowed existing directory files | Check `findmnt` and unmount in lab to inspect local data |
| ECS boot hangs | `fstab` missing `_netdev`, network unready, NAS unreachable | Test manually first; consider systemd automount/retries |
| `ls`/I/O hangs | NFS hard mount during network outage or slow NAS | Check network, metrics, `dmesg`; avoid force unmount while app writes |
| NFSv4.0 reports operation not permitted | Duplicate kernel/hostnames or v4/lock config | Consult NFSv4.0 FAQ, host identity, and mount options |
| Windows SMB signing/guest errors | Modern OS security defaults incompatible with config | Evaluate org-approved fix; never disable security casually |
| NAS costs keep rising after ECS deletion | File system, backups, snapshots, or provisioned capacity remain | Audit NAS/billing, retention, and dependencies before deleting |

### 16.3. Linux diagnostic commands

```bash
# Read-only diagnostics.
getent hosts file-system-id.region.nas.aliyuncs.com
findmnt /mnt/orders-shared
df -hT /mnt/orders-shared
mount | grep nfs
id
ls -ldn /mnt/orders-shared

# Test TCP connectivity if tool is installed.
nc -zv file-system-id.region.nas.aliyuncs.com 2049
```

On Windows:

```powershell
Resolve-DnsName file-system-id.region.nas.aliyuncs.com
Test-NetConnection file-system-id.region.nas.aliyuncs.com -Port 445
Get-SmbGlobalMapping
```

**Note:** `nc` succeeding proves only that the TCP port is open—**it does not prove file permissions or NFS protocol calls work**. Never try `umount -f` or delete a mount target in Production while applications are actively writing without assessing data integrity first.

## 17. Practical Exercise: Shared Invoice Directory for Two ECS Instances

### 17.1. Lab context

A development team has two Linux ECS instances `orders-a` and `orders-b` in two AZs inside the same VPC. They need to share `/mnt/orders-shared` so both machines can read invoice files. Using no real customer data, the lab creates a General-purpose NAS NFS file system and a **mount target with a scoped permission group**.

Illustrative inputs:

```text
VPC:          10.42.0.0/16
ECS A:        10.42.0.20  (AZ A)
ECS B:        10.42.1.20  (AZ B)
Allowed CIDR: 10.42.0.0/24, 10.42.1.0/24
NAS type:     General-purpose
Protocol:     NFSv3 (or NFSv4.0 if lab tests locking)
Mount target: obtained from NAS Console
Mount path:   /mnt/orders-shared
```

### 17.2. Tasks

1. **Justify choice:** explain why NAS suits file sharing across two ECS instances; contrast with when OSS or ESSD is preferred.
2. **Choose NAS type:** General-purpose vs. Extreme, NFS vs. SMB, and why General-purpose NFS fits multi-AZ Linux ECS.
3. **Create NAS:** select Region, tier, protocol, and encryption per lab; create file system and mount target in VPC. Record mount target DNS address.
4. **Network permissions:** create a permission group allowing RW only for `10.42.0.0/24` and `10.42.1.0/24`; avoid overly broad CIDRs. Review SG/NACL and required TCP ports.
5. **Mount ECS A/B:** install NFS client, run official mount commands, inspect `findmnt` and `df -hT`, and perform sequential read/write verification.
6. **Filesystem permissions:** create `/invoices` with app-aligned UID/GID and mode; confirm unauthorized users are denied.
7. **Persistence:** configure `fstab`/`_netdev` on one lab host and test remount after an authorized restart.
8. **Fault injection:** temporarily block TCP in the lab or adjust the permission group to observe failure; restore immediately per runbook. **Never delete a NAS holding real data.**
9. **Performance:** measure reading/writing one large file and a batch of small files; document differences without generalizing to the entire system from one run.
10. **Backup and cost:** propose retention for recycle bin/snapshots/Cloud Backup, measure usage, and build a General-purpose NAS vs. Extreme NAS cost sheet.

### 17.3. Acceptance table

| Test | Action | Expected Result |
| --- | --- | --- |
| T01 | Inspect file system and mount target | Right Region, VPC, NFS type, and permission group |
| T02 | ECS A mounts NAS root | `findmnt` displays real NAS source |
| T03 | ECS B mounts same NAS | Sees file created by ECS A |
| T04 | ECS B writes another file, ECS A reads | Valid contents, not confused with local disk |
| T05 | Client outside CIDR attempts mount in lab | Rejected per policy |
| T06 | User lacking directory perms attempts write | Blocked by POSIX permissions/ACL |
| T07 | ECS restarts and remounts | Mount survives reboot; app starts cleanly |
| T08 | Controlled TCP/2049 block | Error/timeout observed; restored and read/write resumes |
| T09 | Backup/restore test file | Restored via selected NAS mechanism; content matches |
| T10 | Clean up resources | Preserves needed data; no lingering lab charges past retention |

**Deliverables:** NAS/VPC/ECS diagram, file system/mount target specs, permission group table, mount commands and outputs, evidence both ECS instances see the same files, error logs, backup/restore plan, and cost estimate. Without a lab account/quota, submit the design plan, commands, and expected test matrix—**never present simulated results as measured cloud outputs**.

## 18. Production Checklist

- [ ] Confirmed NAS over OSS/ESSD based on data type and access APIs.
- [ ] Verified file system type, storage class, NFS/SMB protocol, Region, and AZ placement.
- [ ] Confirmed real mount target DNS inside right VPC/vSwitch within quota.
- [ ] Security Groups/NACLs/routes allow only required clients to appropriate NAS ports.
- [ ] Permission group restricts IP/CIDR, RO/RW, and root squash proportional to risk.
- [ ] Clients use matching NFS/SMB versions and exact export paths (`:/`, `:/share`, `myshare`).
- [ ] UID/GID/ACLs, process users, and folder ownership align with business needs.
- [ ] Manual mount verified before configuring `fstab`/automatic mount and rebooting.
- [ ] App fails readiness instead of silently writing to a local directory when mount is absent.
- [ ] Tested multi-client access, concurrent read/writes, locking, and data restore.
- [ ] Configured encryption at rest/in transit as required, KMS key lifecycle, and RAM policies.
- [ ] Monitoring covers capacity, IOPS, throughput, client errors, backup status, and cost.
- [ ] Assigned owner, retention/recycle/backup schedules, DR plan, and storage-class rollback plan.
- [ ] Delete mount targets/file systems only after unmounting clients, verifying backups, and clearing dependencies.

## 19. Alibaba Cloud References

The pages below help verify official limits and commands for your Region and NAS type:

- [NAS — Mount scenarios and decision](https://www.alibabacloud.com/help/en/nas/user-guide/usage-notes) — same-VPC rules, protocols, client types, and limits.
- [NAS — Terms and architecture](https://www.alibabacloud.com/help/en/nas/product-overview/terms) — file systems, mount targets, permission groups, access points.
- [NAS — Create a file system](https://www.alibabacloud.com/help/en/nas/user-guide/create-a-file-system) — choosing classes, NFS/SMB, encryption, and recycle bin.
- [NAS — Manage mount targets](https://www.alibabacloud.com/help/en/nas/user-guide/manage-mount-targets) — VPC/vSwitch, endpoints, quotas, and NAS ports.
- [NAS — Mount an NFS file system on Linux ECS](https://www.alibabacloud.com/help/en/nas/user-guide/mount-an-nfs-file-system-on-a-linux-ecs-instance) — NFSv3/v4.0 commands, Extreme NAS, and `fstab`.
- [NAS — Mount SMB on Windows](https://www.alibabacloud.com/help/en/nas/user-guide/mount-smb-protocol-file-system-on-windows-system) — drive mapping, `myshare`, Windows.
- [NAS — One-click mount on Linux ECS](https://www.alibabacloud.com/help/en/nas/user-guide/mount-a-file-system-on-an-ecs-instance-by-using-the-nas-console) — same-VPC and Cloud Assistant requirements.
- [NAS — Manage permission groups](https://www.alibabacloud.com/help/en/nas/security-and-compliance/manage-a-permission-group) — CIDRs, read/write, and NFS rules.
- [NAS — Access point overview](https://www.alibabacloud.com/help/en/nas/user-guide/access-point-overview/) — encrypted NFS access and access point policies.
- [NAS — NAS mount FAQ](https://www.alibabacloud.com/help/en/nas/user-guide/other-issues) — cross-AZ, shadowed files, NFSv4.0 kernel notes.
- [NAS — Troubleshoot mount failures](https://www.alibabacloud.com/help/en/nas/user-guide/fix-mount-issues) — DNS/network/permission groups and export paths.
- [NAS — Billing FAQ](https://www.alibabacloud.com/help/en/nas/product-overview/billing-faq) — General-purpose vs. Extreme billing.
- [NAS — Back up General-purpose NAS](https://www.alibabacloud.com/help/en/nas/user-guide/back-up-files-from-a-general-purpose-nas-file-system) — backup schedules and restores.

**Note:** hostnames, CIDRs, mount targets, paths, and costs in this lesson are illustrative examples. Protocol modes, mount target quotas, tiers, encryption, ports, and pricing can differ by Region and release. Before Production deployment, verify current NAS documentation and test the full application flow in an authorized environment; **a successful mount alone does not guarantee file permissions, fault tolerance, or data safety**.
