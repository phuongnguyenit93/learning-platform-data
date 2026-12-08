# Operating System Configuration, Time Synchronization, and Patching on Alibaba Cloud ECS

## Learning Objectives

After this lesson, learners can:

1. Distinguish Alibaba Cloud's responsibilities from the administrator's responsibilities for the guest operating system on Elastic Compute Service (ECS).
2. Choose supported Linux/Windows images and initialize configurations via cloud-init, Vminit, and User Data.
3. Inspect hostnames, accounts, SSH/RDP, firewalls, networking, disks, and operational services.
4. Distinguish system clock, RTC, timezone, and NTP; configure chrony on Linux and Windows Time (W32Time) on Windows Server.
5. Manage patches using baselines, maintenance windows, snapshots/backups, canaries, reboots, and rollbacks.
6. Use Cloud Assistant and CloudOps Orchestration Service (OOS) Patch Management to manage multiple ECS instances safely, monitor, and control costs.

## 1. ECS Running Does Not Equal Production-Ready

In the **CLOUD_PROVIDERS_ALIBABA** module, a Spring Boot API may run on ECS, connect to ApsaraDB RDS, store files in OSS, and receive requests through an ALB. Alibaba Cloud provides the virtual machine and underlying infrastructure, while the operator remains responsible for choosing images, hardening the guest OS, updating packages, and verifying application behavior.

For example, an ECS in the Running state may still contain:

- An unpatched kernel or OpenSSL with security vulnerabilities.
- Clock skew breaking JWTs, TLS certificates, and STS tokens.
- Public SSH/RDP with overly broad administrative permissions.
- Application services failing to auto-start after a reboot.
- Missing snapshots, monitoring, rollback plans, and update schedules.

**Shared responsibility model:** Alibaba Cloud operates physical infrastructure, hypervisors, and the ECS service within committed SLAs. Customers manage the guest OS, packages, users, firewall rules, access permissions, applications, data, and recovery strategies. Automation does not remove the responsibility to review and approve patches.

~~~mermaid
flowchart TB
    A["ECS instance / VPC / disk / image"] --> B["Guest OS Linux or Windows"]
    B --> C["Initialization: cloud-init / Vminit / User Data"]
    C --> D["Accounts, SSH/RDP, OS firewall, services"]
    D --> E["NTP: chrony / W32Time"]
    E --> F["Package/kernel/Windows updates"]
    F --> G["Cloud Assistant / OOS Patch Management"]
    G --> H["Logs, snapshots, monitoring, rollback"]
~~~

| Tool | Used For | Not For |
| --- | --- | --- |
| **Public/custom image** | Providing the initial operating system | Automatic ongoing OS updates over time |
| **cloud-init** | Initializing Linux from metadata/User Data | Periodic patch management |
| **Vminit** | Initializing Windows via plugins | Windows Update |
| **Cloud Assistant** | Running Shell/PowerShell/Bat commands via ECS console/API | Guaranteeing every command is safe |
| **OOS Patch Management** | Scanning, approving/installing patches by baseline and schedule | Guaranteeing applications won't break post-update |
| **Security Center** | Detecting vulnerabilities and risks | Automatically fixing all security flaws |
| **CloudMonitor/SLS/ActionTrail** | Metrics, logs, auditing | Backing up business data |

## 2. Selecting an Image and Operating System Version

Alibaba Cloud ECS provides image families depending on Region/instance type support: Alibaba Cloud Linux, Ubuntu, Debian, RHEL, Anolis OS, Rocky/AlmaLinux, SUSE, Windows Server, and custom images. Before creating an ECS, verify:

1. The OS still receives vendor security patches and has working update repositories.
2. CPU architecture, disk/network drivers, and instance family compatibility match.
3. Java/JDK, native libraries, Security Center agents, Cloud Assistant, and backup agents are supported.
4. cloud-init or Vminit is present and compatible with the image.
5. Licensing and costs for Windows/commercial OSes.
6. Golden image governance: owner, build date, version, patch state, and rebuild process.

**Old images do not update themselves with new patches.** Running an EOL Linux on new workloads may leave the system without security updates. If an OS reaches end of support, plan a migration to a supported release/distro instead of merely running a single update command.

### 2.1. Patching vs. Upgrading the Operating System

| Type | Examples | Impacts to Watch |
| --- | --- | --- |
| Security patch | OpenSSL/OpenSSH CVEs | Service restarts, compatibility |
| Package upgrade | Software packages within current release | Dependencies |
| Kernel upgrade | New kernel and booting into it | Drivers/bootloader, reboot |
| Windows cumulative update | Windows Server patches | Services, install/restart duration |
| Major OS migration | Old Ubuntu LTS to newer LTS | Application testing/migration |
| Replace OS/system disk | Choosing a new OS image on an existing ECS | Risk of losing data on the system disk |

**Do not use Replace Operating System as a routine patching operation.** ECS documentation describes replacing the OS by replacing the system disk, which requires stopping/rebooting and carries data risks that must be evaluated.

## 3. Initializing and Verifying Operating System Configuration

### 3.1. Linux: cloud-init and User Data

Alibaba Cloud public Linux images include cloud-init by default. It reads instance metadata/User Data to set hostnames, configure networking, create users, install packages, or run scripts per each module's execution frequency. For custom images migrated from on-premises, verify datasource and cloud-init compatibility before provisioning many ECS instances automatically.

Read-only inspection commands:

~~~bash
cat /etc/os-release
uname -r
hostnamectl
cloud-init --version
cloud-init status --long
systemctl status cloud-init --no-pager
~~~

Example cloud-config for an **Ubuntu ECS lab**:

~~~yaml
#cloud-config
hostname: shop-dev-api-01
manage_etc_hosts: true
packages:
  - curl
  - jq
  - chrony
runcmd:
  - [ sh, -c, "echo 'initialized=yes' > /var/tmp/bootstrap-status" ]
~~~

- cloud-init has modules that run at instance initialization, once per instance, or on every boot; never assume all User Data runs on every reboot.
- Never write AccessKeys, database passwords, SSH private keys, or tokens into User Data or shared images.
- Write idempotent scripts with logging and verify on the target image.
- Do not automatically run full OS upgrades on every production boot: version control and boot times become unpredictable.
- Some hostname/network settings are managed by cloud-init and may overwrite manual edits.

### 3.2. Windows: Vminit and Group Policy

Windows ECS uses Vminit for initialization, including image-specific system configuration plugins. If joined to Active Directory, domain policies may govern users, firewalls, NTP, and Windows Update. Do not remove Vminit or override GPOs without assessing impact.

~~~powershell
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber
Get-ComputerInfo | Select-Object CsName, TimeZone
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
Get-Service W32Time, wuauserv
~~~

### 3.3. Post-Boot ECS Verification Checklist

| Area | Linux | Windows |
| --- | --- | --- |
| OS/kernel/build | `/etc/os-release`, `uname -r` | `Get-ComputerInfo` |
| Hostname | `hostnamectl` | `hostname`/`ComputerInfo` |
| Clock | `timedatectl`, `chronyc` | `w32tm`, `Get-TimeZone` |
| Accounts | `ecs-user`, `sudo`, SSH keys | `Administrator`, AD/RDP |
| Network | `ip addr`/`route`, DNS | `Get-NetIPAddress`, `NetRoute` |
| Disk | `lsblk`, `df`, `blkid` | `Get-Disk`, `Get-Volume` |
| Services | `systemctl`, `journalctl` | `Get-Service`, Event Viewer |
| Agents | `cloud-init`, Cloud Assistant | `Vminit`, Cloud Assistant |
| Backup | System/data disk snapshots | System/data disk snapshots |

### 3.4. Accounts and Access Protection

On Linux, prefer SSH keys and standard accounts such as `ecs-user` when supported by the image; use `sudo` for administrative tasks. Allow TCP/22 only from VPN/Bastionhost/trusted IPs, and avoid enabling widespread root/password logins. Before modifying `sshd`, keep an active session open, run **`sshd -t`**, test a new connection, and only then close the old session.

On Windows, enforce strong passwords, manage privileged groups, and allow RDP/TCP 3389 only from trusted sources. Never disable Windows Firewall to troubleshoot errors. For calling Alibaba Cloud APIs from ECS, prefer an **instance RAM role** and temporary credentials instead of hardcoded AccessKeys.

**Security groups** at the ECS/VPC layer and **OS firewalls** are separate layers; a port allowed by an SG does not guarantee an application is listening. Verify:

~~~bash
ss -lntup
ip -brief addr
ip route
df -h
sudo systemctl --failed
sudo journalctl -p err -b --no-pager
~~~

### 3.5. UTC and Timezone Are Not Time Synchronization

Store log timestamps and transaction data in UTC across multi-Region systems. If an organization needs to display Vietnam local time:

~~~bash
timedatectl status
timedatectl list-timezones | grep Ho_Chi_Minh

# Change only per policy, after checking scheduled tasks:
# sudo timedatectl set-timezone Asia/Ho_Chi_Minh
~~~

Changing the timezone only changes how local time is displayed; **it does not fix clock skew**. Cron jobs, systemd timers, Windows Task Scheduler, and Java jobs relying on local time may shift execution schedules after a change.

## 4. Time Synchronization for ECS

Operating systems maintain an RTC (real-time clock), a kernel-maintained system clock, and a timezone for displaying time. **NTP (Network Time Protocol)** corrects drift against a reference time source. When measuring durations/timeouts in code, use a **monotonic clock** rather than subtracting two wall-clock timestamps, since wall clocks can jump.

Consequences of clock skew:

- TLS certificates may appear not yet valid or prematurely expired.
- JWT/OAuth/STS temporary credentials fail validation on `nbf`/`exp` claims.
- Timestamps across ECS/ALB/RDS/OSS/SLS become hard to correlate during investigations.
- Cron jobs, backups, distributed jobs, and patch schedules run at the wrong times.

NTP reduces clock drift, though it does not guarantee absolute event ordering in distributed systems; use transaction IDs, sequence numbers, or application-level ordering when required.

### 4.1. Alibaba Cloud NTP Endpoints

Per ECS documentation updated **May 15, 2026**, internal VPC IPv4 domains include:

~~~text
ntp.cloud.aliyuncs.com
ntp7.cloud.aliyuncs.com
ntp8.cloud.aliyuncs.com
ntp9.cloud.aliyuncs.com
ntp10.cloud.aliyuncs.com
ntp11.cloud.aliyuncs.com
ntp12.cloud.aliyuncs.com
~~~

Machines outside Alibaba Cloud can use public endpoints such as **ntp.aliyun.com** and **ntp1.aliyun.com** through **ntp7.aliyun.com**. ECS instances inside a VPC should prefer internal domains and configure **multiple sources** for redundancy. NTP typically uses UDP/123; check DNS, outbound ACLs/firewalls, and routes if synchronization fails. Alibaba Cloud's NTP service is documented as free of charge, and public images usually preconfigure it, yet verification is still mandatory.

### 4.2. Linux: chrony, ntpd, and Checking Status

Modern public Linux images typically use **chrony**, while older images may use **ntpd**. Run only one clock-management daemon:

~~~bash
ps -C chronyd,ntpd -o comm=
timedatectl status
systemctl is-active chronyd 2>/dev/null || true
systemctl is-active chrony 2>/dev/null || true
systemctl is-active ntpd 2>/dev/null || true

chronyc tracking
chronyc sources -v
chronyc sourcestats -v
~~~

| `chronyc` Field | Meaning |
| --- | --- |
| Reference ID/Ref time | Time source and last reference timestamp |
| System time | Current offset relative to NTP |
| Last offset/RMS offset | Recent measured drift |
| Root delay/dispersion | Network delay and reference error bound |
| Leap status | `Normal` indicates healthy synchronization |

**An active daemon does not prove the clock is synchronized.** Sources must be reachable, selected, and the offset within application tolerances. If using `ntpd`, inspect with **`ntpq -p`** instead of only `chronyc`.

### 4.3. Linux: Configuring chrony

| OS | Config File | Common Service Name |
| --- | --- | --- |
| Alibaba Cloud Linux, RHEL, CentOS, Anolis | `/etc/chrony.conf` | `chronyd` |
| Ubuntu, Debian | `/etc/chrony/chrony.conf` | `chrony` |

Illustrative server lines:

~~~text
server ntp.cloud.aliyuncs.com minpoll 4 maxpoll 10 iburst
server ntp10.cloud.aliyuncs.com minpoll 4 maxpoll 10 iburst
server ntp11.cloud.aliyuncs.com minpoll 4 maxpoll 10 iburst
server ntp12.cloud.aliyuncs.com minpoll 4 maxpoll 10 iburst
~~~

**Procedure:** back up the config file, verify endpoints/UDP 123, add properly formatted sources, preserve OS defaults like `driftfile`/`makestep`, restart the **correct service**, wait for sync, and verify tracking/sources. Never overwrite the entire file with only four server lines.

~~~bash
ls -l /etc/chrony.conf /etc/chrony/chrony.conf 2>/dev/null

# After editing the right file on a lab host, run ONE command:
# sudo systemctl restart chronyd     # Alibaba Cloud Linux/RHEL
# sudo systemctl restart chrony      # Ubuntu/Debian

chronyc tracking
chronyc sources -v
~~~

Never force large multi-minute or multi-hour clock jumps in production with `date -s` or `chronyc makestep` without assessing impact. Time jumps can disrupt tokens, schedulers, logs, and transactions; use a maintenance window and runbook.

### 4.4. Windows Server: W32Time

~~~powershell
Get-Service W32Time
w32tm /query /status
w32tm /query /source
w32tm /query /peers
Get-TimeZone
~~~

If the source is **Local CMOS Clock** or synchronization fails, check GPOs, DNS/network, and NTP. Example for a **standalone Windows Server** not joined to an AD domain, run when authorized:

~~~powershell
w32tm /config /manualpeerlist:"ntp.cloud.aliyuncs.com ntp7.cloud.aliyuncs.com ntp8.cloud.aliyuncs.com ntp11.cloud.aliyuncs.com" /syncfromflags:manual /update
Restart-Service W32Time
w32tm /resync
w32tm /query /status
w32tm /query /source
~~~

**Domain-joined** machines normally follow the Active Directory time hierarchy and must not have `manualpeerlist`/GPOs manually overridden. Changing a Domain Controller's time source can impact Kerberos; follow dedicated AD procedures.

### 4.5. PTP as a High-Precision Option

Alibaba Cloud supports **Precision Time Protocol (PTP)** on eligible instance types, images, and Regions for workloads requiring higher precision than software NTP. PTP must be enabled at the ECS layer and configured with drivers/`chrony` inside the guest OS; sometimes an instance restart is needed to migrate onto supporting hardware. Ordinary web applications do not need PTP just to manage timezones.

## 5. Patch Management: Controlling Risk Instead of Blindly Updating

**Patch management** encompasses inventorying, detecting missing patches, prioritizing risk, selecting baselines, deploying, verifying, and handling errors. The goal is minimizing vulnerability exposure windows while preserving service continuity.

~~~mermaid
flowchart LR
    A["Inventory OS, packages"] --> B["Scan CVEs / missing patches"]
    B --> C["Risk review + patch baseline"]
    C --> D["Backup + canary"]
    D --> E["Install + reboot if needed"]
    E --> F{"OS/app/NTP OK?"}
    F -- "Yes" --> G["Roll out in batches"]
    F -- "No" --> H["Stop, investigate, and roll back"]
    G --> A
    H --> C
~~~

### 5.1. Patch Types and Prioritization

| Update Type | Examples | What to Evaluate |
| --- | --- | --- |
| **Security/CVE** | OpenSSL, OpenSSH, Windows components | Active exploitation in the wild, Internet exposure |
| **Kernel** | Privilege escalation fixes, crashes, drivers | Kernel module compatibility and reboot |
| **Runtime/library** | Java/JDK, Nginx, system libraries | API testing, dependencies, and service restarts |
| **Windows cumulative update** | Windows Server fixes | Impact on IIS/.NET, pending reboot |
| **OS major upgrade** | Switching distros/major releases | Separate migration project, not a weekly patch |

Do not prioritize by CVSS score alone: an actively exploited CVE on a public-IP ECS usually takes priority over a flaw unreachable in your configuration. Production, development, staging, and bastion hosts may follow different cadences, yet all need clear owners and SLAs.

### 5.2. What Is a Patch Baseline?

A **patch baseline** defines approved patches by OS, classification, severity, and approval delay. Alibaba Cloud OOS Patch Management supports default and custom baselines. **Being baseline-compliant does not guarantee zero vulnerabilities**, especially if the OS is EOL, repositories lack advisories, or newly disclosed patches aren't in the baseline yet.

| Machine Group | Sample Convention | Operational Approach |
| --- | --- | --- |
| **dev** | Apply security updates early | Catch application and library regressions |
| **staging** | Mirrors production baseline | Canary, regression, and reboot testing |
| **prod** | Only vetted patches | Maintenance windows, rolling by AZ |
| **bastion** | Critical CVEs prioritized | Risk-driven emergency changes |
| **ephemeral lab** | Fresh image, current patches | Release resources when no longer needed |

These are **organizational conventions**, not default Alibaba Cloud SLAs. Actively exploited zero-days may require emergency patching outside fixed schedules.

## 6. Updating Linux with the Proper Package Manager

### 6.1. Identifying the Distro and Repositories

| Distro | Common Tool | Notes |
| --- | --- | --- |
| Ubuntu / Debian | **APT** | Check dependencies and `reboot-required` |
| Alibaba Cloud Linux 3/4, RHEL 8+, Anolis OS 8, Rocky/AlmaLinux 8+ | **DNF** | Security metadata depends on repositories |
| Alibaba Cloud Linux 2, RHEL 7, CentOS 7 | **YUM** | Older releases may be EOL |
| SUSE/openSUSE | **Zypper** | Use appropriate patch sources |

Never run DNF on Ubuntu or APT on Alibaba Cloud Linux just because you saw them in another example. Always verify **/etc/os-release**, package sources, repository policies, and networking before updating.

### 6.2. Ubuntu/Debian: Scanning and Preparation

Example inspection commands on an authorized lab machine:

~~~bash
cat /etc/os-release
uname -r
dpkg -l | grep -E 'linux-image|openssl|openssh-server' | head

# Refresh repository metadata without upgrading all packages yet:
sudo apt update

# List upgradable packages:
apt list --upgradable
~~~

After reviewing packages, dependencies, and backups, run **sudo apt upgrade** per your maintenance plan. **sudo apt full-upgrade** can install or remove packages to resolve dependencies and must be reviewed carefully. **do-release-upgrade** performs a major OS release upgrade, not routine patching.

After updating:

~~~bash
if [ -f /var/run/reboot-required ]; then
  echo "OS reports reboot required"
fi
uname -r
systemctl --failed
~~~

The file **/var/run/reboot-required** is standard on Ubuntu/Debian systems; it is not universal across all Linux distributions.

### 6.3. Alibaba Cloud Linux/RHEL: DNF/YUM

~~~bash
cat /etc/os-release
uname -r
sudo dnf check-update
sudo dnf updateinfo list security
sudo dnf updateinfo info --security
~~~

Note: **`dnf check-update` can return exit code 100 when updates are available**, which is not an error. Security advisory commands only provide full data when repositories include advisory metadata. After reviewing against your baseline, consider **sudo dnf upgrade --security** or **sudo dnf upgrade** per application requirements. On YUM-based systems, use the equivalent version-matched commands.

~~~bash
# After installing and rebooting per plan:
uname -r
rpm -q openssl openssh-server
systemctl --failed
journalctl -b -p err --no-pager
~~~

Avoid running auto-confirm (`-y`) blindly across production without reviewing the package list or preparing snapshots/rollbacks.

### 6.4. A New Kernel Isn't Necessarily Running Yet

When a kernel package is updated, the new kernel files are written to disk while the running kernel remains the previous version. **`uname -r`** shows the active kernel; a reboot is normally required to boot into the new version. If booting fails, recover from a snapshot or a distro-supported kernel rollback option.

Alibaba Cloud Linux **Kernel Live Patching (KLP)** applies **certain** critical kernel security fixes without a reboot, though it does not cover every CVE. It is a temporary disruption-reduction measure, **not a substitute for periodic kernel upgrades and reboots**. Verify compatibility with your active kernel and patch state.

## 7. Windows Server: Windows Update, WSUS, and Reboots

Per ECS documentation updated **June 24, 2026**, Alibaba Cloud Windows public images may use **Alibaba Cloud Windows Server Update Services (WSUS)** as the default update source. For Windows ECS inside a VPC, example endpoints are:

~~~text
Update server:      http://update.cloud.aliyuncs.com
Statistics server:  http://update.cloud.aliyuncs.com
~~~

This is the **Windows update server**, not NTP. To inspect policies, open:

**Computer Configuration → Administrative Templates → Windows Components → Windows Update**

and review **Configure Automatic Updates**, **Specify intranet Microsoft Update service location**, install behavior, and reboot behavior. Some defaults **notify admins to download/install** rather than auto-applying every patch. On AD-joined servers, domain policies may override local settings.

~~~powershell
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber
Get-Service wuauserv
Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 20
gpresult /r
w32tm /query /status
~~~

**`Get-HotFix` does not list all update or driver types**; cross-check Windows Update history, Event Viewer, build numbers, and OOS scan results.

Workflow: Scan → review Windows cumulative/security updates → snapshot/backup → schedule maintenance window → drain backend from ALB if present → install → reboot if needed → verify Windows Services/IIS/.NET/application → restore backend to pool. Never reboot all production Windows ECS instances simultaneously.

## 8. Cloud Assistant and OOS Patch Management

### 8.1. What Is Cloud Assistant?

**Cloud Assistant** executes Shell, PowerShell, and Bat commands and operational tasks on ECS from the console/API without logging into each machine over SSH/RDP. Per documentation updated **September 21, 2026**, it supports batch operations, command templates, file transfers, process checks, software installation, and patching.

Prerequisites:

1. **Cloud Assistant agent** is running, online, and OS-compatible. Public images usually preinstall it; custom images must verify it.
2. The operator holds RAM permissions for the specific action on the target instance/Region/resource group.
3. Scripts are peer-reviewed because they often run with elevated privileges and modify the OS.
4. Batch sizes and concurrency are bounded; inspect **per-ECS execution results** rather than assuming success from an aggregate status.

Read-only inventory examples:

~~~bash
# Cloud Assistant Linux command
cat /etc/os-release
uname -r
chronyc tracking
systemctl --failed
~~~

~~~powershell
# Cloud Assistant Windows PowerShell command
Get-ComputerInfo | Select-Object WindowsProductName, OsBuildNumber
w32tm /query /status
Get-Service W32Time, wuauserv
~~~

### 8.2. OOS Patch Management: Scan, Install, Scheduled Fix

**CloudOps Orchestration Service (OOS) Patch Management** supports default and custom patch baselines to scan/install patches on supported Linux/Windows distributions. Check the latest supported OS versions and Regions before enabling policies.

| Mode | Effect | Risks / Things to Verify |
| --- | --- | --- |
| **Scan** | Lists missing patches and compliance | Are repositories and baselines complete? |
| **Install without reboot** | Installs patches without auto-rebooting | Do the kernel or services still need a restart afterward? |
| **Install and reboot if needed** | Automatically reboots when patches require it | Maintenance window and remaining Healthy backends? |
| **Fix Now** | Executes immediately on targets | Emergency changes or prepared labs |
| **Scheduled Fix / Quick Setup** | Scheduled, optionally recurring execution | Cron/timezone, targets, and batch scope |

**Warning:** In OOS guides, choosing **RebootIfNeed** can automatically reboot instances when patches require it. Creating a **system disk snapshot** in some Quick Setup flows may be **disabled by default**. Explicitly enable backup policies rather than assuming snapshots are taken automatically.

### 8.3. Controlled OOS Deployment Process

1. Open the OOS console: **Server Management → Patch Management** or **Quick Setup → Patch Management**.
2. Select account, Region, Resource Group/tags, and ECS targets; verify Cloud Assistant is online.
3. Choose a baseline matching the distro and security policy.
4. Run **Scan-only**, inspect the report, and classify patches by risk/exploitability.
5. Select canary/staging servers and run application regression and reboot tests.
6. Create snapshots/backups and verify restore capability.
7. Schedule outside peak hours; group batches by AZ/application so not all backends go down together.
8. Set an explicit reboot policy and limit concurrent patching.
9. Monitor per-instance execution output and handle failed instances.
10. Re-verify OS/kernel/build, NTP, app, networking, ALB health, and compliance; document exceptions.

**Automation does not remove engineering responsibility.** Patches can still cause driver/kernel conflicts, repositories can fail transiently, snapshots might omit unflushed transactions, and rebooting hundreds of servers at once can cause an outage.

## 9. Snapshots, Backups, and Safe Rollback

Alibaba Cloud ECS supports system disk and data disk snapshots. Per documentation updated **October 29, 2026**, default snapshots are typically **crash-consistent**: they capture data already flushed to disk at snapshot creation time, without guaranteeing in-memory state or in-flight application transactions are synchronized.

| Mechanism | Protection Scope | Do Not Assume |
| --- | --- | --- |
| **System disk snapshot** | OS and data on the system disk | Does not back up data disks or RDS |
| **Data disk snapshot** | Flushed data on the data disk | Not inherently transaction-consistent |
| **Application-consistent backup** | Data flushed/quiesced by the app | Requires workload coordination and restore testing |
| **RDS backup** | Database per RDS features and policies | Does not replace OS snapshots |
| **Golden image** | OS/package baseline for launching new ECS | Does not back up continuously generated data |
| **IaC/configuration repo** | Recreates infrastructure/configs | Contains no transactional data without separate backups |

### 9.1. Before Major Changes

- Confirm backups/snapshots completed; verify system disks, data disks, and RDS are all covered within scope.
- Record instance ID, image, OS version/kernel/build, package list, app release ID, NTP source, and service configs.
- Test restore capability, console/serial console access, and expected recovery time.
- Define stop-rollout criteria: backend fails to boot, 5xx spikes, health checks fail, or network/time sync anomalies.
- Keep application rollback **separate** from kernel/system disk rollback and protect newly written data.

### 9.2. When Patching Fails

1. Halt patching on subsequent instances.
2. Isolate whether the fault lies in the application, package, kernel, network, agent, or data layer.
3. If an application/package bug, consider rolling back the package version or configuration per procedure.
4. If the instance fails to boot, use ECS recovery tools/snapshots/OS rollback as supported.
5. Before rolling back a disk, evaluate data written after the snapshot: **restoring an older snapshot will discard subsequent changes**.
6. Post-rollback, verify OS, NTP, agents, networking, mounts, ALB health, and data integrity.

Never automatically roll back a disk storing actively written business data without aligning with the data owner. Snapshots and backups incur storage costs; set retention limits and periodically test restores.

## 10. Real-World Scenario: Rolling Patch of Two Spring Boot ECS Instances

Suppose:

- VPC **10.64.0.0/16** with two vSwitches in two AZs.
- **ECS-A 10.64.16.10:8080** and **ECS-B 10.64.17.10:8080**.
- HTTPS 443 ALB distributes requests across a server group with both ECS instances.
- RDS stores data, OSS stores files, and CloudMonitor/SLS handle monitoring.

~~~mermaid
flowchart TB
    CLIENT["Clients"] --> ALB["ALB HTTPS"]
    ALB --> A["ECS-A: Java + chrony + baseline"]
    ALB --> B["ECS-B: Java + chrony + baseline"]
    A --> DB["ApsaraDB RDS"]
    B --> DB
    A --> OSS["OSS"]
    B --> OSS
    OOS["OOS Patch Management"] -. "Patch in batches" .-> A
    OOS -. "Patch in batches" .-> B
    MON["CloudMonitor / SLS"] -. "Metrics/logs" .-> A
    MON -. "Metrics/logs" .-> B
~~~

### 10.1. Deployment Flow

~~~mermaid
flowchart LR
    START["Scan + canary PASS"] --> BACKUP["Snapshot/backup"]
    BACKUP --> DRAINA["Drain ECS-A from ALB"]
    DRAINA --> PATCHA["Patch + reboot ECS-A"]
    PATCHA --> CHECKA{"ECS-A Healthy?"}
    CHECKA -- "No" --> STOP["Halt rollout + roll back"]
    CHECKA -- "Yes" --> ADDA["Return ECS-A to traffic"]
    ADDA --> DRAINB["Drain ECS-B"]
    DRAINB --> PATCHB["Patch + reboot ECS-B"]
    PATCHB --> CHECKB{"App/NTP/metrics OK?"}
    CHECKB -- "No" --> STOP
    CHECKB -- "Yes" --> DONE["Patch compliance complete"]
~~~

**Critical condition:** the remaining ECS must have sufficient capacity to handle all traffic while the other is under maintenance. ALB health checks and connection draining must be tested beforehand. If a shared dependency like RDS fails, rolling patches will not fix that point of failure.

### 10.2. Post-Patch Verification Checklist

| Item | How to Verify |
| --- | --- |
| **New OS/kernel** | `uname -r`, package versions, or Windows build |
| **Time sync** | `chronyc tracking`, `w32tm /query /status` |
| **Application startup** | `systemctl`/`Get-Service`, HTTP readiness |
| **ALB backend** | Healthy after restart, real requests succeed |
| **Dependent resources** | Connectivity to RDS, OSS, SLS, and private network |
| **Performance** | 5xx rate, p95/p99 latency, CPU/RAM/disk, network |
| **Security** | SG/firewall, SSH/RDP, agents, auditing |
| **Compliance** | Re-run OOS scan and archive execution results |

## 11. Monitoring, Compliance Reporting, and Cost

| Data | Source | Goal |
| --- | --- | --- |
| OS/kernel/build, image date | Cloud Assistant, ECS inventory | Detect EOL OSes and version drift |
| Clock offset/time source | `chronyc`, `w32tm` | Alert on clock drift |
| CVEs/missing patches | OOS, Security Center | Prioritize remediation |
| Pending reboots | OS tools, Windows Update history | Schedule maintenance windows |
| Agent status | Cloud Assistant | Find instances unreachable by automation |
| Patch execution output | OOS/Cloud Assistant | Investigate batch failures |
| Disk available | CloudMonitor/OS | Prevent update failures from disk full |
| Snapshot age / restore | ECS snapshots, RDS backups | Ensure recoverability |
| App 5xx/latency | ALB, SLS, CloudMonitor | Prove the system serves live users |
| Change audit | ActionTrail, tickets, OS logs | Maintain change accountability |

Suppose 100 ECS instances are in baseline scope and 92 are compliant:

\[
\text{Patch compliance}=\frac{92}{100}\times100\%=92\%
\]

A 92% score alone cannot confirm safety: you must know whether the 8 non-compliant instances have public exposure, sensitive data, or actively exploited CVEs. Also track EOL host counts, time sync pass rates, critical CVE remediation time, patch/reboot failure counts, and update-induced incidents.

Use tags **`project`, `environment`, `owner`, `costcenter`** to classify ECS instances, backups, and costs. Snapshot storage, extra canary machines, log retention, and ECS Running hours all incur fees; retain only resources required by policy.

## 12. Common Troubleshooting

| Symptom | Possible Cause | Initial Check |
| --- | --- | --- |
| JWT/TLS unexpectedly rejected | Clock skew | `chronyc tracking`, `w32tm /query /status` |
| `chronyd` active but unsynchronized | NTP unreachable | `chronyc sources -v`, DNS/UDP 123 |
| W32Time Source = Local CMOS Clock | Broken time source/GPO | `w32tm /query /peers`, network |
| Cron runs at wrong hour after timezone change | Job relies on local time | `timedatectl`, crontab/timers |
| Cloud-init skips User Data | Custom image lacks agent/datasource | `cloud-init` status/logs |
| APT fails to update | Repository/EOL, DNS, proxy | `apt update` output |
| DNF returns exit code 100 | Updates are available | `dnf check-update` output |
| OOS cannot scan ECS | Agent offline / insufficient RAM permissions | Cloud Assistant/OOS execution result |
| New kernel installed, `uname -r` still old | Not rebooted or booting old kernel | Boot config, reboot plan |
| Windows fails to fetch patches | WSUS/GPO/service/network | Windows Update, `wuauserv` |
| ECS fails to boot post-patch | Broken kernel/driver/module | Console logs, snapshot/recovery |
| App fails to start after reboot | Service not enabled or dependency failed | `systemctl`, Event Viewer |
| Both ECS instances down during patching | Simultaneous reboots | OOS schedule, ALB health |
| Rollback loses newly written files | Snapshot predates writes | Data disk/RDS backups |
| OS patched, SSH/RDP still exposed | SG/firewall/accounts unhardened | Exposure/port and identity audits |

Troubleshooting rule: **gather data before making fixes**, compare a failing instance against a healthy instance with the same image/baseline, inspect logs/repos/routes/agents, and apply fixes with a clear rollback path. Never disable firewalls or run broad permission changes just to suppress errors temporarily.

## 13. Practice Exercise: Standardizing OS and Patching an ECS Fleet

**Context:** The Commerce team runs two ECS instances serving a Spring Boot application behind an ALB. One uses Alibaba Cloud Linux 3 and one uses Ubuntu LTS in a lab environment. The team must check time sync, inspect missing patches, and design zero-downtime maintenance.

### Task A – Inventory and Time Synchronization

On authorized Linux lab ECS instances:

~~~bash
cat /etc/os-release
uname -r
hostnamectl
timedatectl status
chronyc tracking
chronyc sources -v
ss -lntup
df -h
systemctl --failed
~~~

On Windows lab ECS if present:

~~~powershell
Get-ComputerInfo | Select-Object WindowsProductName, OsBuildNumber, TimeZone
Get-Service W32Time, wuauserv
w32tm /query /status
w32tm /query /source
Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 10
~~~

Build a table:

| Field | Values to Record |
| --- | --- |
| ECS ID/Region/AZ/owner | From ECS console and tags |
| OS/version/kernel/build | From guest OS |
| Clock source/offset/timezone | `chronyc` or `w32tm` |
| Cloud Assistant status | Online/offline |
| Missing patches | OOS Scan report |
| Backup/snapshot | ID and timestamp |
| App health | ALB Healthy, HTTP readiness |

### Task B – Verifying NTP

1. Identify the distro, `chrony` or `ntpd`, and current NTP sources.
2. Check offset and source state, not merely whether the service is active.
3. If the lab host is misconfigured, add multiple internal Alibaba Cloud NTP domains and restart the correct service.
4. Compare offset and Leap status before and after. On standalone Windows, check W32Time.
5. Explain why changing the timezone to `Asia/Ho_Chi_Minh` does not fix clock skew.

**Never intentionally induce large clock skew in production.** To test JWT expiration errors, use simulated test data or an isolated lab.

### Task C – Scanning and Scheduling Patches

1. Check the Cloud Assistant agent in the ECS console.
2. Open OOS Patch Management and run **Scan-only** on the lab ECS instances.
3. Record patch baseline, missing packages, severities, and reboot requirements.
4. Prepare system/data disk snapshots and application/data backups per scenario.
5. Design the rollout order: **lab → staging → canary → ECS-A → ECS-B**.
6. If authorized to install patches, run them in the lab, then verify OS/kernel, NTP, services, and ALB health post-reboot.
7. Record execution ID, per-machine status, and rollback steps on failure.

### Task D – Scenario Analysis

| Scenario | Key Question | Expected Finding |
| --- | --- | --- |
| `chronyd` active but 5 minutes skewed | Is there a valid NTP source? | Check sources, routes, UDP 123 |
| Custom image ignores User Data | Are cloud-init/datasource compatible? | Check version, logs, and config |
| Windows Update won't download patches | Are GPO/WSUS properly set? | Check update service and endpoint |
| App fails to start after kernel upgrade | Driver, service, or network failure? | Halt rollout, recover/roll back |
| OOS enables RebootIfNeed on both ECS instances | Are any backends left to serve traffic? | Batch updates, use ALB draining |
| OS snapshot exists, files live on data disk | Does that backup cover the data? | Back up data disks separately |
| Switching UTC to UTC+7 | Does system clock offset change? | No, only display and local schedules |

**Completion criteria:** inventory, proof of time synchronization, baseline patch list, snapshot/rollback plan, rolling deployment plan, monitoring, and owners. No real outage or cloud spend is required if permissions or sandbox access are unavailable.

## 14. Self-Check Questions

**1. Does Alibaba Cloud automatically update every package inside ECS?** No. Customers manage the guest OS or configure automated tooling per policy.

**2. How does cloud-init differ from Cloud Assistant?** cloud-init initializes Linux from metadata/User Data; Cloud Assistant executes operational commands on ECS from the console/API.

**3. Does changing timezone fix NTP offset?** No. Timezone only alters local time display.

**4. How many NTP sources should be configured?** Configure multiple reliable sources, preferring Alibaba Cloud internal endpoints inside VPC ECS.

**5. Should `chronyd` and `ntpd` run simultaneously?** No, avoid having two daemons adjust the clock at the same time.

**6. Kernel was updated, yet `uname -r` shows the old version?** The new kernel is not booted yet; a reboot is normally required.

**7. Can Kernel Live Patching replace every reboot?** No; it covers only supported patches and kernels.

**8. Can OOS reboot an ECS automatically?** Yes, if `RebootIfNeed` is enabled and a patch requires a restart.

**9. Does a system disk snapshot protect RDS or data disks?** No; each data source requires its own backup.

**10. Why patch ECS instances behind an ALB one by one?** So healthy backends retain enough capacity to serve requests while another reboots.

**11. Does OOS compliance mean zero remaining CVEs?** No; compliance reflects the baseline/repository—also check OS EOL and broader scans.

**12. Is a Windows ECS pulling patches from WSUS instead of Microsoft a bug?** Not necessarily; Alibaba Cloud configures internal WSUS by default on many Windows public images.

## 15. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **ECS** | Elastic Compute Service, Alibaba Cloud virtual server |
| **Guest OS** | Operating system running inside the instance |
| **Public/custom/golden image** | Public / self-created / standardized image |
| **cloud-init** | Tool initializing Linux from metadata/User Data |
| **Vminit** | Windows ECS initialization tool |
| **Cloud Assistant** | Agent and service managing ECS via commands |
| **OOS** | CloudOps Orchestration Service |
| **Patch baseline** | Rules approving/selecting patches |
| **NTP** | Network Time Protocol |
| **Chrony** | Linux time synchronization service |
| **W32Time** | Windows time synchronization service |
| **PTP** | Precision Time Protocol |
| **UTC / timezone** | Coordinated Universal Time / local time display |
| **Clock skew** | Difference between system clock and reference time |
| **KLP** | Kernel Live Patching |
| **Snapshot** | Point-in-time copy of a disk |
| **Crash-consistent** | Snapshot of disk-flushed data, not necessarily transaction-consistent |
| **Canary/rolling update** | Trial deployment on a small subset / phased updates |
| **EOL** | End of Life, end of vendor support lifecycle |

## Official References

The Alibaba Cloud sources below match documentation updated **in 2026**. Verify Region, distro/image versions, instance types, and current limits during practice:

1. [ECS – Best practices for ECS instance security](https://www.alibabacloud.com/help/en/ecs/user-guide/best-security-practices).
2. [ECS – Initialization tools: cloud-init and Vminit](https://www.alibabacloud.com/help/en/ecs/user-guide/manage-the-instance-initialization-configuration).
3. [ECS – Initialize an instance using User Data](https://www.alibabacloud.com/help/en/ecs/user-guide/customize-the-initialization-configuration-for-an-instance).
4. [ECS – Install cloud-init](https://www.alibabacloud.com/help/en/ecs/user-guide/install-cloud-init).
5. [ECS – NTP servers and clock synchronization](https://www.alibabacloud.com/help/en/ecs/user-guide/alibaba-cloud-ntp-server).
6. [ECS – Linux time and time zones](https://www.alibabacloud.com/help/en/ecs/linux-time-and-time-zones).
7. [ECS – Enable PTP clock synchronization](https://www.alibabacloud.com/help/en/ecs/user-guide/ptp-clock-synchronization).
8. [ECS – Cloud Assistant overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-10).
9. [ECS – Install Cloud Assistant agent](https://www.alibabacloud.com/help/en/ecs/user-guide/install-the-cloud-assistant-agent).
10. [ECS – Update patches to improve security](https://www.alibabacloud.com/help/en/ecs/user-guide/update-patches-to-improve-ecs-system-security).
11. [OOS – Patch Management overview](https://www.alibabacloud.com/help/en/oos/getting-started/patch-manager/).
12. [OOS – How Patch Manager works](https://www.alibabacloud.com/help/en/oos/getting-started/how-a-patch-manager-works).
13. [OOS – Scheduled Fix](https://www.alibabacloud.com/help/en/oos/getting-started/scheduled-fix).
14. [OOS – Quick Setup Patch Management](https://www.alibabacloud.com/help/en/oos/getting-started/patch-management).
15. [ECS – Windows automatic updates / WSUS](https://www.alibabacloud.com/help/en/ecs/user-guide/parameters-for-automatic-update-for-windows-instances).
16. [ECS – Upgrade Linux kernel](https://www.alibabacloud.com/help/en/ecs/user-guide/upgrade-the-linux-instance-kernel).
17. [Alibaba Cloud Linux – Kernel Live Patching](https://www.alibabacloud.com/help/en/alinux/user-guide/overview-of-the-kernel-live-patching-feature).
18. [ECS – Create a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-snapshot).
19. [ECS – Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview).
20. [ECS – Replace operating system](https://www.alibabacloud.com/help/en/ecs/user-guide/replace-the-operating-system-of-an-instance).

**Key takeaway:** ECS Running alone does not prove production readiness. Standardize **images and guest OSes**, protect accounts and networks, **verify NTP is truly synchronized**, roll out **security patches by baseline in controlled batches**, prepare **backups/rollbacks**, and continuously monitor application health, logs, and costs throughout the lifecycle.
