# Server Migration Center and Migrating Servers to ECS on Alibaba Cloud

## 1. Context and Objectives

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud spanning accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, event integration, security, observability, and cost control. When systems run on physical machines, VMware virtual machines, or another cloud, migrating to **Elastic Compute Service (ECS)** is often the first step toward modernizing infrastructure.

For example, an enterprise has a Linux VM running Nginx and a Spring Boot API, an upload folder, cron schedules, and a local MySQL instance. The business needs to move the application to Alibaba Cloud while preserving access rights, data, TLS certificates, payment connectivity, order integrity, and a fallback path if the new ECS fails to meet SLOs.

**Server Migration Center (SMC)** supports migrating physical servers, on-premises virtual machines, and servers from certain other clouds to supported targets, including **ECS custom images** and **ECS instances**. SMC migrates system/data disks, executes full migration, and, in applicable scenarios, performs incremental synchronization to cut down data transferred at cutover.

Lesson objectives:

1. Distinguish rehost/lift-and-shift from replatform, separate database migration, and containerization.
2. Inventory source machines, dependencies, OS, partitions, networking, data, and licenses.
3. Understand the two targets—**ECS Image** and **ECS Instance**—especially the risk of overwriting target data.
4. Import migration sources using the SMC client, CLI activation command, or supported console methods.
5. Run migration tests, full/incremental sync, final cutover, verification, and rollback.
6. Safeguard data consistency, RAM permissions, snapshots/images, backups, and cost control.

**Scope of responsibility:** SMC migrates data at the server level; it does not automatically migrate network topologies, guarantee transactional consistency for every database, transfer software licenses, fix hardcoded IPs, or verify business correctness post-migration. Those steps belong to the overall migration plan.

## 2. Choosing the Right Migration Strategy

### 2.1. Rehost / Lift-and-Shift

**Lift-and-shift** moves a machine or workload relatively as-is to cloud infrastructure. With SMC, a source machine can be converted into a custom image used to launch ECS, or migrated directly into an existing ECS under eligible conditions.

Benefits: reduces pre-migration code edits, simplifies source/target configuration comparison, enables phased multi-wave planning, and preserves most familiar administrative workflows.

Trade-offs: legacy OS, drivers, security settings, disk layouts, old scripts, and technical debt remain intact. An ECS instance created from an old VM **does not automatically gain high availability**, auto scaling, backup/PITR, application security, or cost optimization.

### 2.2. Do Not Use SMC to Replace Every Data Solution

| Need | Solution to Consider | Explanation |
| --- | --- | --- |
| Migrate OS, applications, and disks | SMC → ECS Image/Instance | Server-level migration |
| Migrate only MySQL/PostgreSQL with transaction guarantees | **Data Transmission Service (DTS)** or DB-aware tools | Migrates schema/data/logs under supported conditions |
| Point-in-time RDS recovery | RDS backup/PITR or supported backup service | Restores data per retention |
| Move user files to object storage | OSS sync/migration as needed | Decouples app data from VMs |
| Move app to containers | Replatform/ACK/ACR | Changes packaging/deployment |
| Replace monolith with managed services | Refactor/modernization | Requires architecture and data evaluation |

Alibaba Cloud SMC documentation recommends using **DTS if only database migration is needed**. When MySQL is actively writing on a VM, copying disks does not by default guarantee a transaction-consistent backup; you must design a quiesce point or synchronize data using an appropriate tool.

### 2.3. Decision Table

| Source System | Goal | Recommended Direction |
| --- | --- | --- |
| Linux VM running static web | Acceptable downtime, minimal data churn | SMC → custom image → ECS → smoke test |
| Transactional API with co-located MySQL | Very low RPO, short downtime | SMC for OS/app; separate replication/DTS or quiesce plan for DB |
| Windows VM with hardware-bound license | Keep software licensed after hardware change | Evaluate licenses and OS/region SMC support first |
| Multiple web/app/worker/DB VMs | Cross-dependencies, multi-wave move needed | Dependency map + service/data orchestration |
| Outdated VM, packageable app | Reduce long-term OS ops | Consider parallel or post-migration replatforming |

**Rule:** strategy depends on SLO, RPO, RTO, data, and application state—not merely whether a server migration tool is available.

## 3. Architecture and How SMC Works

SMC consists of a **client** running on the source to detect and transfer data, plus a **console/control plane** to manage migration sources, migration tasks, and results.

~~~mermaid
flowchart TD
    A["Source server: physical / VM / other cloud"] --> B["SMC client or supported import"]
    B --> C["Migration source in SMC console"]
    C --> D["Migration preflight / test"]
    D --> E["Full migration"]
    E --> F["Optional incremental sync"]
    F --> G{"Destination Type"}
    G -->|ECS Image| H["Custom ECS image"]
    H --> I["Create new ECS from image"]
    G -->|ECS Instance| J["Migrate to compatible target ECS"]
    I --> K["Verify app and data"]
    J --> K
    K --> L["Cutover and monitoring"]
~~~

Per official docs, in many scenarios SMC uses a **temporary intermediate ECS/disk** that receives data from the source and creates snapshots and images. When selecting a destination instance, that instance itself may act as the intermediate target and its disks are altered during the process.

### 3.1. Two Target Options

| Attribute | ECS Image | ECS Instance |
| --- | --- | --- |
| Output | Custom image; launch new ECS afterward | Overwrites source machine onto an existing ECS |
| Need target ECS ready beforehand? | Not mandatory | Yes |
| Pre-cutover testability | Launch test ECS in an isolated network | Can impact the target instance |
| Risk to existing target data | Does not overwrite existing production ECS | **Existing target ECS data is wiped/overwritten** |
| Configuration constraints | Create ECS from compatible image/config | Source and destination OS/disks must be compatible |
| Recommendation | **Preferred for labs and most migrations needing rehearsal** | Use only after full review and backups |

**Warning:** Alibaba Cloud documentation states that migrating to an **ECS destination instance** erases existing data on that instance. Never select a target machine holding critical data. During an instance-mode migration test, the machine may become unavailable and data written during the test window can be lost upon snapshot rollback.

### 3.2. Full, Incremental, and Final Synchronization

**Full migration** transfers the initial dataset. **Incremental migration** transfers subsequent changes over sync cycles; the final sync should run once the workload has paused writes per plan.

~~~mermaid
sequenceDiagram
    participant U as Users
    participant S as Source VM
    participant M as SMC
    participant D as ECS image/target
    U->>S: Normal reads and writes
    S->>M: Full copy
    M->>D: Transfer source data
    U->>S: Ongoing changes
    S->>M: Incremental copy
    M->>D: Sync deltas
    Note over U,D: Approved cutover window
    U-->>S: Stop new write requests
    S->>M: Final incremental after quiesce
    M->>D: Final image/data
    D->>D: Boot and verify
    U->>D: Switch traffic
~~~

**SMC can copy while the source is running**, but that does not mean every app can cut over with **zero downtime**. Quiesce/final sync/boot/verify/DNS windows must still be counted in realistic RTO.

### 3.3. Tool Scope Limitations

- SMC does not automatically create multi-zone HA architectures or load balancing.
- SMC does not guarantee data consistency for concurrent database transactions.
- SMC does not automatically update VPC routes, security groups, DNS, TLS, or partner IP allowlists.
- SMC does not automatically resolve hardware-bound licenses, custom kernels/drivers, or EOL software.
- SMC does not make a system cloud-native, containerized, or free of technical debt.
- SMC does not prove backups and rollbacks work unless rehearsed.

## 4. Source Inventory: Preparing Before Import

Operations must create a **migration inventory** and identify dependencies, because moving a server changes the deployment location of multiple components.

### 4.1. Fields to Record

| Group | Data to Collect |
| --- | --- |
| Identification | Hostname, owner, application ID, environment, business criticality |
| Source type | Physical, VMware/Hyper-V/KVM, server from another provider |
| OS | Linux/Windows version, kernel, x86/ARM architecture, boot mode, EOL |
| Compute | vCPU, memory, CPU usage, peak load, GPU or special drivers |
| Disks | System/data disks, allocated/used bytes, partitions, mountpoints, LVM, filesystem |
| Network | Private/public IP, NICs, routes, firewalls, DNS, proxies, ports, and allowlists |
| Application | Nginx/IIS, JDK/runtime, services, cron, Windows Services, configs |
| Database/data | Engine, version, transaction rate, upload directories, backups, and logs |
| Dependencies | Payment, email, identity, DB, shared filesystems, APIs, queues |
| Security | Secrets, keys, certificates, OS users, EDR, disk encryption |
| Operations | RPO/RTO, monitoring, on-call, maintenance window, recovery runbook |
| Cost | Data transfer, cloud disks, VM bills, licensing, replication overhead |

### 4.2. OS and Disk Issues That Cause Failures

A source machine that boots on an old hypervisor may fail on ECS. Common constraints:

1. Bootloader/kernel incompatible with target virtualization devices.
2. Network interfaces bound to old MAC addresses or device names.
3. EFI/BIOS partitions, LVM, RAID, encrypted disks, special filesystems.
4. Outdated drivers, kernel modules, or vendor guest tools.
5. OS, CPU architecture, or license unsupported in the chosen region.
6. Target disk too small for partition layout, even if actual data usage is low.
7. Unmounted data disks, dynamic mounts, or folders outside copy scope.

Per SMC guidance, **data disks without a mount target may not be migrated by default**. Before starting, verify all disks/mountpoints and supported partition adjustment settings.

### 4.3. Separating Live Data from Reproducible Data

Linux example:

~~~text
/                   OS and application dependencies
/opt/shop-api       Binaries, configuration, scripts
/var/lib/mysql      Continuously changing database files
/srv/uploads        Customer-uploaded files
/var/log            Logs
/tmp                Temporary files
~~~

Ask: Do all logs need to move? Can temp files be excluded? At what checkpoint are MySQL backups/logs taken? Are uploads still written during full copy? Are directories externally mounted?

For active mutable data, use **database-aware backups** and a final write freeze. Do not hash live database files being written and expect exact matches.

### 4.4. Dependency Map and Migration Order

~~~mermaid
flowchart TD
    W["Nginx / Web"] --> A["Spring Boot API"]
    A --> DB["MySQL / Database"]
    A --> F["Upload directory / OSS"]
    A --> P["Payment & email providers"]
    A --> Q["Queue / background workers"]
    M["Monitoring / backup / identity"] -.-> A
    M -.-> DB
~~~

For multiple VMs, you may have to move the database or establish hybrid connectivity before moving the application. **There is no single fixed wave order** for every system; ordering must follow data flows and source-of-truth constraints.

## 5. Designing Target ECS and Networking

### 5.1. Reference Architecture

~~~mermaid
flowchart TD
    U["Users"] --> DNS["DNS / optional WAF"]
    DNS --> ALB["ALB / public entry"]
    subgraph V["Alibaba Cloud VPC"]
        ALB --> ECS["ECS migrated application"]
        ECS --> RDS["Private RDS / database"]
        ECS --> OSS["OSS / file storage"]
        ECS --> MON["CloudMonitor / SLS"]
    end
    OPS["Bastion / VPN / approved management"] --> ECS
~~~

SMC migrates a server, while the target architecture still needs **VPC, vSwitch, security groups, routes, load balancer, DNS, TLS, IAM, monitoring, and backups**. For Internet-facing apps, separate user ingress from management ports using ALB/WAF as needed. Never open SSH/RDP to all IPs.

### 5.2. Selecting Region, Zone, and ECS Class

1. Pick a region meeting data residency, latency, and dependent-service requirements.
2. Pick a zone offering the needed ECS instance types and disk categories.
3. Measure source CPU/memory peaks, disk IOPS, and network throughput to right-size.
4. Verify OS architecture and image launch support on the planned instance class.
5. Check quotas and capacity to create **intermediate/target instances, disks, snapshots, and images**.
6. Size VPC/subnets with enough IPs and private paths to databases, OSS endpoints, and needed services.
7. Design multi-ECS/multi-zone HA if RTO/availability targets demand it.

Moving a VM onto a beefier ECS does not automatically fix an app bottlenecked on a database or dependent service at the source.

### 5.3. Security Groups and Networking

| Source | Target | Example Port | Policy |
| --- | --- | --- | --- |
| ALB | ECS Spring Boot | TCP 8080 | Allow only approved entrypoints |
| ECS | RDS MySQL | TCP 3306 | Private path, proper allowlist/SG |
| ECS | OSS | HTTPS 443 | RAM Role and environment-appropriate endpoint |
| Bastion/VPN | ECS | SSH 22 / RDP 3389 | Trusted admin sources only |
| Monitoring | ECS agent/exporter | Per agent | Least required access |
| Source SMC client | SMC endpoints/intermediate | Per SMC docs | During migration phase only |

Per SMC technical descriptions, data transfer via an intermediate instance in certain scenarios uses ports **8080 and 8703**. This is **not an instruction to open ports unconditionally to the whole Internet**. Verify endpoints and rules for the **exact method in use**, permit only authorized sources, and revoke rules upon completion.

### 5.4. Public vs. Private Migration

If the source has Internet egress:

- Verify DNS, proxies, TLS, firewalls, and bandwidth to SMC endpoints.
- Protect activation codes and access credentials.
- Avoid running import commands from untrusted URLs.

If the source has no Internet access or has strict private-data rules, evaluate Alibaba Cloud's supported **private network migration**, checking VPC connectivity, bandwidth, and routes. Never give RDS a public IP or loosen firewalls broadly just to test server migration.

## 6. RAM, Security, and Data Protection

### 6.1. Separation of Duties

| Role | Responsibility |
| --- | --- |
| Migration planner | Inventory, RPO/RTO, dependency map, schedule, and criteria |
| Source admin | Manages OS and SMC client on source machine |
| SMC operator | Creates migration sources/tasks, tracks progress |
| ECS/network admin | Prepares ECS, VPC, vSwitch, SG, IAM, snapshots |
| DB/app owner | Quiesce, consistency, transaction and API verification |
| Change approver | Approves downtime, target overwrites, rollback |
| Security/auditor | Reviews logs, image/snapshot rights, secrets, and licenses |

Use **least-privilege RAM permissions** instead of the root account AccessKey. Activation codes for importing must also restrict sharing, validity period, and scope.

### 6.2. Before Migration

- Back up OS/data and test restoration via authorized drills.
- Inventory private keys, TLS certificates, passwords, secrets, license files.
- Verify link, encryption, and host read permissions for the SMC client.
- Ensure the source machine is not compromised or carrying malware before putting its image in the cloud.
- Record change tickets and approvers.
- Protect data dumps or snapshots from out-of-scope access.

### 6.3. After Migration

- Confirm SGs and host firewalls do not expose management ports.
- Review local users, SSH keys, RDP, certificates, and credentials that may need rotation.
- Confirm packages/runtimes are not EOL and have patching schedules.
- Use an **ECS RAM Role** when apps access OSS or Alibaba Cloud APIs.
- Enable monitoring, auditing, backups, and DR plans.
- Prevent both source and target ECS from running workers/cron/payment jobs when only one writer is valid.

**Custom images/snapshots are copies of the source machine and may contain secrets**, so tightly restrict share/copy/delete rights even when the target is just a lab.

## 7. Step 1 — Importing a Migration Source into SMC

### 7.1. Pre-Operation Checklist

Complete these prerequisites:

- Alibaba Cloud account authorized for SMC/ECS/snapshots and billing.
- Source OS/version/architecture within the supported list.
- Connectivity from source to SMC endpoints or a private migration plan.
- Accurate disk/partition/mountpoint inventory.
- Region, target type, and RAM permissions prepared.
- Backups and change approver in place.

### 7.2. Import Methods

Per SMC docs, sources can be imported via:

1. **CLI command generated by console:** The SMC console generates an activation command. An operator logs into the source machine and runs it with appropriate OS privileges.
2. **SMC client:** download the exact Linux/Windows/architecture client and activate with a valid code or credential per guide.
3. **Console import:** available for certain source types/scenarios depending on cloud and agent features.
4. **Agentless VMware:** dedicated scenario using Server Migration Connector/vCenter, avoiding installing clients on every guest VM when supported.

Never fabricate shell commands claiming real tokens; activation commands must come from the **official console**, be reviewed before running, and never be committed to Git or public docs.

### 7.3. General Console Workflow

1. Log into **Server Migration Center** with an appropriate account/RAM identity.
2. Open **Migrate to Cloud → Server Migration** or the equivalent console menu.
3. Click **Import Source Servers**.
4. Select source type: physical/VM/other cloud or supported type.
5. Select import method; if using CLI, **Generate activation code**.
6. On the authorized source, run the console-provided command with appropriate OS privileges.
7. Verify on the SMC console that the source status turns **online**.
8. Record the source ID and verify OS, disks, sizes, and mountpoints.

### 7.4. Post-Import Checks

| Item | What to Confirm |
| --- | --- |
| Source ID/hostname | Matches intended source machine |
| Operating system | Correct version/architecture |
| Source status | Client online, not disconnecting |
| System disk | Accurate size/partitions |
| Data disks | No missing mounted disks |
| Network | Stable link |
| Workgroup/wave | Correct group and owner |
| Client logs | No critical errors |

If it fails, check client logs, activation code, OS permissions, firewalls, egress, proxies, TLS, DNS, and product limits. Per SMC guides, client/log folders may reside at **/smc** on Linux or **C:\smc** on Windows depending on import method; do not assume this path is universal across every version.

## 8. Step 2 — Creating Tasks, Choosing Targets, and Running Migration Tests

### 8.1. Task Parameters

In the SMC console, select the migration source and click **Start Migration**. Review displayed parameters:

- **Destination Type:** ECS Image or ECS Instance.
- **Destination Region:** valid region with sufficient resources.
- **Image name** or exact **destination ECS ID**.
- **Disk/partition layout:** system disk, data disks, mountpoints, LVM, sizes.
- **Data transmission:** bandwidth/transfer throttle, compression, checksum options where supported.
- **Execution method:** test-only migration check or test followed by auto-migration.
- **Incremental synchronization:** whether multiple sync cycles are needed before cutover.
- **Cost/impact warnings:** target machine, snapshots, and intermediate resources.

Do not size target disks solely from used data bytes: partition structure and OS/SMC constraints still matter.

### 8.2. Migration Test/Drill

Alibaba Cloud's **Configure a migration test** doc (updated Oct 2026) describes migration testing for certain **Linux server → ECS image/instance** scenarios.

Options:

- **Test Only:** runs evaluation only; the operator decides and manually triggers the actual migration.
- **Test and Migrate:** can automatically start migration once checks pass conditions.

**Warning:** Testing against a destination ECS instance can create snapshots, rendering the target machine **temporarily unavailable** and losing data written to it during the test upon rollback. Never use a production ECS holding critical data as a test machine.

### 8.3. Reviewing Test Results

| Failure Category | Symptom | Resolution |
| --- | --- | --- |
| OS/boot | Fails compatibility check | Verify kernel, bootloader, drivers, and support list |
| Disk | Partition/size error | Review mounts/LVM/filesystem/capacity |
| Network | Client offline or transfer failure | DNS, egress, proxy, firewall, bandwidth |
| IAM | Forbidden/unauthorized | RAM permissions, identity, and resource scope |
| Quota | Cannot create intermediate/target | Check ECS class, region, snapshot/disk quotas |
| License | OS/app fails activation | Check license terms and vendor |
| Data | App/DB consistency unclear | Plan final sync and DB-aware backups |

Never ignore **Critical findings** just to hit a migration date. When the test feature does not support a given OS/scenario, substitute a suitable rehearsal and document what remains unverified.

## 9. Step 3 — Full Migration and Incremental Migration

### 9.1. Full Data Transfer

While full migration runs:

1. Monitor SMC task status and source online state.
2. Measure CPU, memory, disk I/O, and network on the source.
3. Record throughput, duration, and errors to update ETA.
4. Never stop/reboot or delete the intermediate instance.
5. Never alter partitions abruptly or kill the client mid-transfer.
6. Monitor data disks and error logs to catch skipped data.

Background copying adds load to the source; if the app nears CPU/disk saturation, throttle bandwidth or shift to a low-traffic window. Transfer speed depends on many factors beyond task settings.

### 9.2. Incremental Synchronization

The **Incremental server migration** doc (updated 2026) describes syncing deltas after full migration at a configurable interval. In the documented scenario:

- Automatic sync intervals can range from **1 hour to 7 days**.
- Each incremental run can produce a complete ECS custom image reflecting post-sync data state.
- Image retention counts and cleanup policies affect cost.
- Each cycle includes a **comparison phase** (dependent on data size/disk I/O) and delta transfer (dependent on network).

These are feature conditions in the documentation, not guarantees that every migration type/region shares identical parameters. Check options in the live SMC console.

### 9.3. Final Sync

To prevent data loss at cutover:

1. Announce the maintenance window.
2. Block **new write** requests to the source and drain in-flight requests.
3. Pause cron, queue consumers, event workers, and tasks with side effects.
4. For DBs running on the source, use engine-appropriate quiesce/flush/checkpoint procedures.
5. Record the UTC timestamp and last committed transaction/event checkpoint.
6. Run the final incremental sync once the source is in a consistent state.
7. Wait for completion; verify image/data and task results.
8. Select **Complete Incremental Synchronization** when approved.
9. Never re-enable the source as a writer once the target begins accepting writes.

Per SMC guidance, selecting **Complete Incremental Synchronization** **finalizes** the job so no further syncs can run on that job. Further updates may require creating a new migration job. Do not finalize prematurely.

### 9.4. Estimating Bandwidth and Downtime

~~~text
transfer_seconds ~= bytes_to_transfer * 8 / effective_bits_per_second

total_migration =
    comparison_time
  + transfer_time
  + snapshot_image_creation
  + checks_and_validation

cutover_downtime =
    stop_new_writes
  + final_incremental
  + ECS_boot_and_configuration
  + application_validation
  + traffic_switch
~~~

Example: **200 GiB** of data over an effective **200 Mbit/s** uplink:

~~~text
200 GiB = 200 * 1,073,741,824 bytes
Bits    = 200 * 1,073,741,824 * 8 = 1.718 * 10^12 bits
Time    = 1.718 * 10^12 / 200,000,000 = 8,590 seconds
        = about 2.4 hours for theoretical transfer alone
~~~

This excludes disk comparison, I/O, packet overhead, compression, retransmissions, image creation, and testing. In practice, use **migration tests** and **measured transfer speeds** rather than hard commitments from formulas.

## 10. Ensuring Data and Business Consistency

### 10.1. When a Database Runs on the VM

If MySQL is actively writing while SMC copies disks, data files and transaction logs may be captured at different instants. The target VM booting and MySQL running automatic crash recovery does not prove all business transactions survived intact.

Recommended safeguards:

- Identify DB engine and transaction/backup/log semantics.
- Design application and database **quiesce** before the final sync.
- Or use **DTS/native replication/DB-aware backups** to migrate data at transaction level.
- Verify schemas, row counts, constraints, transaction IDs, and data written after the backup mark.
- Plan reconciliation with payment providers, queues, email, and OSS.
- Designate **one valid writer** after cutover.

### 10.2. Separating the App VM from the Database

~~~mermaid
flowchart LR
    OLD["Old VM: Nginx + Spring Boot"] --> ODB["Old MySQL"]
    NEW["ECS: Nginx + Spring Boot"] --> RDS["Alibaba Cloud RDS"]
    OLD -. "SMC rehost" .-> NEW
    ODB -. "DTS or DB-aware sync" .-> RDS
~~~

When migrating the DB separately, check engine/version, charset, collation, time zone, migration scripts, users/privileges, application connection pools, TLS, and network paths. During dual-running, applications must not write independently to both DBs without a proven consistency/sync mechanism.

### 10.3. External Side Effects

| Component | Risk When Both Environments Run | Safeguard |
| --- | --- | --- |
| Cron job | Job runs twice | Single active scheduler, idempotency |
| Message consumer | Duplicate event processing | Event IDs, deduplication, checkpoints |
| Payment | Double charging | Provider transaction IDs, idempotency, reconciliation |
| Email | Duplicate confirmation emails | Outbox and send logs |
| Upload | New files still written to old VM | Stop writes/cut over upload endpoint |
| License | Target VM fails activation | Verify with vendor beforehand |

If the source is retained for rollback, block side-effect tasks once ECS begins serving. Rollback must account for data generated at the target, not merely flipping DNS.

## 11. Verifying ECS and Applications Post-Migration

### 11.1. Operating System Checks

When launching an ECS from a custom image or finishing direct migration:

1. Verify ECS status, boot console, and management connectivity.
2. Verify kernel, disk mounts, filesystems, disk usage, and partitions.
3. Check network interfaces/IPs/routes/DNS resolvers.
4. Check service startup, timezone, NTP, and OS logs.
5. Confirm licenses and compatible agents/drivers.
6. Ensure firewalls/SELinux/Windows security were not unintentionally weakened.

**Read-only** Linux commands run on an authorized lab machine:

~~~bash
uname -a
lsblk -f
df -hT
ip addr show
ip route show
systemctl --failed
journalctl -b -p warning --no-pager
~~~

Not every distribution uses systemd; use the matching command. Never edit production bootloaders/networking without backups.

### 11.2. Application Checks

Spring Boot example with properly configured Actuator:

~~~bash
# Service/endpoint names are illustrative.
systemctl status shop-api --no-pager
curl --fail --silent --show-error http://127.0.0.1:8080/actuator/health
~~~

Command success proves only part of the system. Verify next:

- Login, sessions/tokens/cookies, and user permissions.
- Product reads, creating a reversible test transaction.
- Database connectivity, timeouts, TLS, pooling, and key queries.
- Reading/writing uploads/OSS, shared drives, and external APIs.
- Email, queue/event consumers, and scheduled jobs.
- Load testing, p95 latency, error rate, CPU, disk IOPS.
- HTTPS/TLS certificates, Host headers, and callback allowlists.

### 11.3. Reconciling Data Before and After

| Component | Measure at Source | Measure at ECS | Condition |
| --- | --- | --- | --- |
| OS/disk mounts | Mountpoint list | Matching mountpoints | No missing volumes |
| Static files | Hash/size | Hash/size | Matches frozen set |
| Configs | Config version | Approved version | No stale IPs/secrets |
| Database | Committed checkpoint/record counts | Checkpoint/records | Consistent per policy |
| Uploads | Object/file list at freeze point | Object/file list | No missing files |
| Background jobs | Checkpoint/active owner | Checkpoint/active owner | No duplicate processing |
| Business metrics | Baseline SLO | Post-cutover SLO | Within allowed thresholds |

**Never use hashes of live database files being written** as sole consistency proof. Dynamic data requires checkpoints and business validation.

### 11.4. Network Checks After Switching Machines

SMC notes that IP addresses may change. Verify:

- DNS A/CNAME and TTL, ALB backends/target groups.
- Security groups, WAF, inbound/outbound firewalls, NAT gateway.
- TLS certificates, SNI, hostnames, reverse proxies.
- IP allowlists at partners or payment/email providers.
- Database private endpoints and routes over VPN/Express Connect/CEN if applicable.
- Monitoring agents, backups, OS management, CMDB.
- Domain/ICP filing regulations where region and real-world scope apply.

Changing DNS does not switch every client immediately due to DNS caching and long-lived connections. Monitor actual traffic hitting both environments.

## 12. Controlled Cutover

### 12.1. Go/No-Go

| Condition | Go | No-Go |
| --- | --- | --- |
| Backup | Backups exist and restore was tested | No recovery path |
| SMC | Full/final sync completed with verified output | Client disconnected, sync errors |
| ECS | Boot, disks, app, network pass | Target machine unreachable |
| Database | Checkpoint and business checks pass | Unresolved missing/duplicate transactions |
| Dependencies | Payment, SMTP, queue, OSS work | Critical integration failure |
| Capacity | ECS/DB/network handle projected load | SLO unmet |
| Security | SG, IAM, TLS, secrets, and logging reviewed | Public exposure/secret issue |
| Operations | Owners, incident channel, rollback plan ready | No decision-maker assigned |

SMC status **Completed** alone is insufficient for Go. The decision must rest on **end-to-end** results.

### 12.2. Example Timeline

~~~text
T-7 days   Inventory, backup test, compatibility check
T-3 days   Full migration and boot ECS from test image
T-1 day    Incremental sync, rehearsal, change freeze
T-60 min   Go/No-Go, baseline SLO, maintenance announcement
T0         Stop new writes on source, drain inflight requests
T+10 min   Stop cron/workers, final incremental, record checkpoint
T+25 min   Boot/configure ECS, database and business checks
T+40 min   DNS/ALB traffic switch
T+55 min   Synthetic tests and monitoring
T+90 min   Evaluate closing maintenance upon approval
~~~

These milestones are examples. Total duration depends on full/incremental data, CPU/disk, bandwidth, external services, DNS, and test time.

### 12.3. Shifting Traffic

1. Keep the source for potential rollback, but **stop accepting writes**.
2. Confirm the target holds the expected data checkpoint.
3. When architecture supports it and consistency is safe, test a slice of traffic/canary.
4. Monitor 5xx, p95, queue depth, database connections, and test transactions.
5. Expand traffic according to approved decisions.
6. Monitor whether the source still receives requests; handle stale connections.
7. Retain the source during the defined rollback window.

Never run two active writers simultaneously without multi-writer support. Two machines with separate filesystems diverge the moment a new write lands.

## 13. Rollback and Resource Cleanup

### 13.1. Rollback Triggers

Pre-agreed thresholds:

- ECS fails to boot or filesystem errors occur.
- Application fails to run, latency/error rate breaches SLO.
- Cannot reach database/OSS/partners.
- Missing data, ledger mismatch, duplicate transactions.
- Critical security failure.
- Load exceeds capacity with no scaling path within RTO.

### 13.2. Rollback Procedure

1. Incident commander logs the decision and UTC timestamp.
2. Block writes on target ECS, stop workers/cron, and drain traffic.
3. Capture transactions, uploads, messages, and payment events created after cutover.
4. Classify which data needs reverse sync/reconciliation; never blindly overwrite source.
5. Verify source is in a consistent state to resume serving.
6. Shift DNS/ALB/traffic back to source under control.
7. Confirm business SLO and zero dual writers.
8. Preserve logs/backups/images and write a postmortem.

If source data cannot safely accept new transactions back, a **forward-fix** on ECS may be required instead of a full rollback. Never treat rollback as a simple DNS flip.

### 13.3. Resource Cleanup After Success or Failure

- Update CMDB/new ownership, backups, and monitoring on ECS.
- Revoke activation codes, firewall exceptions, and temporary migration permissions.
- Check intermediate ECS/disks/images/snapshots from the task.
- Reconcile ECS, disk, image, snapshot, and network billing.
- Retain source/backups through retention and complete decommission after approval.

SMC usually releases intermediate resources automatically upon successful migration, but **failed tasks can leave intermediate ECS instances or disks behind continuing to accrue charges**. Never delete resources while a task is still running, and never delete critical backups/targets without verifying IDs and getting approval.

## 14. Special Cases

### 14.1. Windows Migration Restriction Outside Mainland China

Per the **Migrate servers to ECS** doc updated **2026-10-28**, SMC no longer supports migrating **Windows servers directly to destination ECS instances in regions outside Mainland China** after **23:59 (UTC+8) on 2025-11-30**.

Therefore:

- Do not follow outdated tutorials for Windows direct-to-instance in these regions.
- Review **ECS custom image** options or alternative migration paths where the OS/region remains supported.
- Check current SMC announcements, Windows licensing, and third-party licenses.
- Do not generalize this as "SMC no longer supports any Windows scenario."

### 14.2. Linux Filesystems and Hardware Binding

Scenarios needing thorough testing:

- Bootloader, kernel drivers, EFI/BIOS, and filesystems.
- LVM, encrypted disks, RAID, shared disks, special mountpoints.
- Filesystem entries in **fstab**, NIC naming, or old IPs.
- SELinux, firewalls, and OS hardening.
- Software tied to CPU/hardware fingerprints, MAC addresses, or USB devices.
- Boot-time scripts and jobs carrying side effects.

For complex workloads, prioritize migration tests + boot rehearsals and verify vendor licenses before cutover day.

### 14.3. Batch Migration

For many servers, organize into **waves**:

~~~mermaid
flowchart LR
    W0["Wave 0: Network, IAM, monitoring"] --> W1["Wave 1: Stateless app test"]
    W1 --> W2["Wave 2: DB/data readiness"]
    W2 --> W3["Wave 3: Workers and cutover"]
    W3 --> W4["Wave 4: Verify and decommission"]
~~~

This is only one illustrative sequence; in some architectures DBs must be prepared before apps. SMC supports **workgroup/batch migration** under supported conditions, yet an overarching runbook is still needed to coordinate application and data tiers.

## 15. Cost and Progress Monitoring

### 15.1. Commonly Forgotten Charges

SMC is described in Alibaba Cloud docs as a **free service in itself**, while resources created or consumed during migration can incur charges.

| Item | Charge Source | Control |
| --- | --- | --- |
| Intermediate ECS/disks | Migration tasks and temporary storage | Track jobs, clean up on failure |
| Target ECS | Instance hours, system/data disks | Right-size, billing mode |
| Snapshots/custom images | Storage and number of retained copies | Appropriate retention |
| Network | Internet/private/cross-region traffic | Measure bandwidth and pricing |
| ALB/EIP/NAT | Post-cutover app connectivity | Provision only needed resources |
| Backup/DR | Snapshots/logs/retention | Match RPO/RTO |
| Staffing and downtime | Testing, change windows, recovery | Rehearsals and runbooks |

Do not hardcode prices in templates; costs depend on region, data size, timing, and resource type. When a task fails, check for lingering intermediate resources to avoid ongoing charges.

### 15.2. Metrics and Logs to Watch

- Migration source online/offline status and task state.
- Progress, throughput, estimated remaining time, errors/retries.
- Disk comparison duration and source CPU/disk/network load.
- Quotas, intermediate/target ECS, snapshot/image usage.
- ECS boot, OS errors, disk mounts, service health.
- Application p95/p99, request errors, queue backlogs.
- Database consistency/checkpoints and business validation.
- Traffic hitting source vs. target after DNS switch.

Combine SMC console, ECS, CloudMonitor, SLS, and deployed app monitoring. Do not assume all metrics are enabled automatically.

## 16. Lab Exercise: Migrating a Lab Linux VM to an ECS Image

### 16.1. Scope

A test Linux VM running web/API with one mounted data disk and a few non-sensitive files. Goal: use SMC to create a **custom image**, launch a new ECS from that image, verify the application, and simulate cutover/rollback.

**Do not execute on production and never select an ECS holding critical data as the target instance.** Use only authorized accounts, VMs, and regions.

### 16.2. Preparing the Inventory

| Field | Descriptive Value |
| --- | --- |
| OS | Linux distro/architecture on the supported list |
| Source | Lab VM, zero sensitive data |
| App | Web/API on TCP 8080 |
| Disks | System disk + mounted data disk |
| Destination | ECS Image |
| Network | VPC, private vSwitch, SG, admin path |
| RPO/RTO | Self-defined targets and measurement method |
| Backup | Source backup and restore test results |

Read-only commands on the Linux lab:

~~~bash
cat /etc/os-release
uname -m
uname -r
lsblk -f
df -hT
ip addr show
ip route show
~~~

### 16.3. Preparing Alibaba Cloud

1. Select a region/zone supporting SMC, images, and the ECS type.
2. Create a VPC, vSwitch, and security group without opening admin ports to the whole Internet.
3. Check RAM permissions, quotas, and snapshot/ECS billing.
4. Prepare a secure admin path once ECS boots.
5. Create a list of health checks and data items to reconcile.

### 16.4. Importing the Migration Source

In the SMC console, select **Import Source Servers** and the appropriate CLI or client method. Run the console-generated activation command on the authorized VM; do not save the activation code in reports. Confirm source online status and accurate OS/disk detection.

### 16.5. Migration Test and Full Copy

If supported for the Linux lab VM, select **Test Only** for ECS Image, inspect Critical/Warning findings, and fix issues. Once test results pass, create a full migration task. Record duration, progress, transferred data, throughput, and image ID.

### 16.6. Testing Incremental Sync

Create a file with content in the **configured migrated data directory**, for example:

~~~bash
# Replace /srv/migration-lab with an authorized directory.
date -u > /srv/migration-lab/change-marker.txt
sha256sum /srv/migration-lab/change-marker.txt
~~~

If this directory does not exist, create/place it on a valid mount beforehand (per lab VM admin rights). Avoid relying on `/tmp` if SMC skips temp folders or the OS cleans files. Run incremental sync per the enabled feature, freeze source writes, and run final sync.

### 16.7. Launching ECS and Testing

- Launch a new ECS from the custom image with suitable network/disks and instance type.
- Verify boot, services, logs, mounts, IP/routes, and data.
- Compare the marker file's hash between the frozen source and ECS.
- Test health endpoints, login, data, permissions, and backups.
- Run a lab load test and measure latency/error rates.

### 16.8. Lab Cutover/Rollback

Switch the test hostname/entrypoint to ECS per authorized guide. Confirm source and target do not both accept writes. Simulate target app unresponsiveness and roll back to the lab VM per runbook. If ECS received new writes, reconcile data before reopening source.

### 16.9. Completion Evidence

| Item | Evidence |
| --- | --- |
| Inventory | OS, disks, mounts, dependency map |
| Backup | Source backup and restore test |
| Security | IAM, firewall, protected activation code |
| SMC source | Source ID/online status and accurate specs |
| Test | Report and remediations |
| Migration | Full/incremental task status, image ID, duration |
| ECS | Boot, network, disk, service health |
| Data | Checksums and business checks |
| Cutover | Timeline, traffic, and SLO |
| Rollback | Triggers, execution, and reconciliation |
| Cost | ECS/image/snapshot/network and cleanup |

## 17. Common Mistakes and How to Prevent Them

1. **Starting migration without inventory:** missing disks, mounts, licenses, or API dependencies.
2. **Choosing an ECS instance holding critical data:** target data can be overwritten.
3. **Believing SMC Completed means the app is finished:** boot, data, network, and SLO still unchecked.
4. **Ignoring Windows regional restrictions:** direct-to-instance has ended support in some regions.
5. **Skipping migration tests when supported:** boot failures emerge on cutover day.
6. **Unmounted data disks:** omitted from migration.
7. **Stopping the SMC client or modifying the running intermediate ECS:** migration fails.
8. **Not measuring disk I/O and throughput:** full/final sync overruns the window.
9. **Letting MySQL keep writing without a checkpoint:** inconsistent transactions.
10. **Clicking complete incremental too early:** job can no longer sync deltas.
11. **Not updating DNS/IP/SG/allowlists:** machine runs but clients cannot connect.
12. **Running cron/consumers on both source and target:** duplicate side effects.
13. **Rolling back via DNS alone:** new target data may be lost.
14. **Not protecting images/snapshots:** leaks source credentials and data.
15. **Forgetting licenses/drivers:** app fails due to hardware fingerprint change.
16. **Not cleaning up intermediate resources after failed jobs:** ongoing charges accrue.
17. **Skipping backups, monitoring, and IAM on ECS:** migration succeeds but operations are unreliable.

## 18. Pre-Production Deployment Checklist

- [ ] Business goals, RPO/RTO, downtime, and owners approved.
- [ ] SMC chosen for the right scenario; DTS/DB tools considered if migrating only DB.
- [ ] OS/architecture/disk/partition/mountpoint inventory and dependency map complete.
- [ ] Region, client version, Windows/Linux restrictions, and licenses checked.
- [ ] Source backup restore-tested and rollback runbook ready.
- [ ] ECS class, VPC, vSwitch, SG, routes, RAM, quotas, and billing verified.
- [ ] ECS Image chosen when safe testing is required; never overwrite an ECS holding data.
- [ ] Activation codes, SMC client, IAM, and network managed securely.
- [ ] Migration source online and critical disks detected accurately.
- [ ] Migration test executed if supported; Critical findings resolved.
- [ ] Full/incremental and final sync have checkpoints and evidence.
- [ ] Databases, uploads, queues, cron, and external side effects have consistency plans.
- [ ] ECS boot, mounts, services, logs, TLS, network, and health meet criteria.
- [ ] Go/No-Go, rollback triggers, and cutover approver defined.
- [ ] No unintended dual writers/workers running simultaneously.
- [ ] Monitoring, backups, security hardening, and costs verified.
- [ ] Intermediate ECS/disks/images/snapshots managed by task state.
- [ ] CMDB, ownership, and source decommissioning completed per policy.

**Conclusion:** SMC is well suited for many **rehost server to Alibaba Cloud ECS** tasks, yet success takes more than copying 100% of disk bytes. Reliable migration requires **accurate inventory, compatible targets, data protection, pre-testing, full/incremental sync with write-frozen cutover, business verification, a rollback plan, and post-cutover operations**. The practical flow is **inventory → target design → import → migration test → full/incremental → quiesce/final sync → verify → cutover → monitor → decommission**.

## 19. References

- [Alibaba Cloud SMC — Server migration guide](https://www.alibabacloud.com/help/en/smc/user-guide/server-migration-guidelines) — Workflow, sources/targets, and principles.
- [Alibaba Cloud SMC — Migrate servers to ECS](https://www.alibabacloud.com/help/en/smc/user-guide/migrate-the-source-server-to-the-ecs-instance) — Import, configuration, overwrite risk, and Windows restrictions.
- [Alibaba Cloud SMC — Incremental server migration](https://www.alibabacloud.com/help/en/smc/use-cases/migrate-incremental-data-from-a-source-server) — Incremental/final sync and image verification.
- [Alibaba Cloud SMC — Configure a migration test](https://www.alibabacloud.com/help/en/smc/user-guide/configuration-migration-walkthrough) — Test Only, Test and Migrate, and limitations.
- [Alibaba Cloud SMC — Quick Start](https://www.alibabacloud.com/help/en/smc/user-guide/quick-start) — SMC scenarios and agentless VMware.
- [Alibaba Cloud SMC — Estimate migration time](https://www.alibabacloud.com/help/en/smc/use-cases/estimate-the-time-required-for-migration-and-test-the-data-transfer-speed) — Time, bandwidth, and transfer speed testing.
- [Alibaba Cloud ECS](https://www.alibabacloud.com/help/en/ecs/) — Images, disks, regions, security.
- [Alibaba Cloud Data Transmission Service](https://www.alibabacloud.com/help/en/dts/) — Database migration.
- [Alibaba Cloud Resource Access Management](https://www.alibabacloud.com/help/en/ram/) — Permissions and identity.

**Verification Baseline:** Key SMC procedures in this lesson were checked against Alibaba Cloud documentation updated through **October 2026**. Before production execution, re-verify current client versions, OS support, regions, quotas, and supported features. Illustrative figures, machine names, and timings do not represent default Alibaba Cloud configurations or commitments.
