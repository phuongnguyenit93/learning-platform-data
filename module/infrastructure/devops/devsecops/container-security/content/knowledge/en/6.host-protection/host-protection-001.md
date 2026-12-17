# Choosing the Host Operating System and Reducing Unnecessary Services

> **Learning Context:** This lesson belongs to the **Host Protection** chapter in the **DEVSECOPS_CONTAINER_SECURITY** module. The module builds a container security mindset across image design and build, vulnerability scanning, SBOM generation, registry protection, running workloads with least Linux privileges, secret management, Pod/Kubernetes policies, runtime monitoring, and incident response. In this lesson, the protected target is **the operating system of the container host machine and the services that can affect it**.

Containers share the kernel with the host. Therefore, even if an image is signed, scanned for vulnerabilities, and run as non-root, an unpatched node, an administrative daemon exposed to external networks, or overly broad access to the runtime socket still creates major risk for multiple workloads at once. **Choosing the host OS** and **reducing unnecessary services** are two foundational decisions to reduce the attack surface, limit an attacker's paths, and simplify operations.

There is no single "most secure" operating system for every environment. A minimal Linux distribution does not guarantee security on its own if it lacks update capability or driver support; a general-purpose Linux distribution can still meet high standards when properly configured, patched, and monitored. The goal is to **choose a platform that can be maintained securely**, rather than merely picking the one with the lowest package count.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish the host OS from the container image filesystem and explain risks arising because workloads share the node's kernel, daemons, and resources.
2. Build an evaluation criteria set for the host OS: support lifecycle, updates, Kubernetes/OCI compatibility, kernel, access protection, immutability, observability, and recovery.
3. Compare hardened general-purpose Linux, container-specific operating systems, and managed Kubernetes platform nodes based on **practical trade-offs**.
4. Inventory services, sockets, timers, listening ports, daemons, and configuration management units; classify them by business need and technical dependencies.
5. Propose a controlled service reduction approach: discovery, assessment, testing, gradual rollout, effectiveness measurement, and rollback.
6. Connect host hardening with IAM, networking, runtime, Kubernetes admission, monitoring, patching, and incident response.

## 2. Where Does the Host Sit in the Container Security Model?

A container does not have an independent Linux kernel. Container processes use the **host's kernel**, while namespaces, cgroups, Linux capabilities, seccomp, AppArmor/SELinux, and the runtime establish isolation boundaries.

~~~mermaid
flowchart TB
    A["Source + Dockerfile + dependencies"] --> B["CI build / image scan / SBOM"]
    B --> C["Registry + signatures / provenance"]
    C --> D["Kubernetes admission / Deployment"]
    D --> E["Container runtime on node"]
    E --> F["Pod A: application"]
    E --> G["Pod B: application"]
    F --> H["Shared Linux kernel"]
    G --> H
    H --> I["Host OS: kernel, services, network, storage, identity, audit"]
    J["Host administration / management API / SSH"] --> I
    K["CNI / CSI / kubelet / node agents"] --> I
~~~

**Three layers to distinguish:**

| Component | Function | Risk if Misunderstood |
|---|---|---|
| **Container image / filesystem** | Provides application executables, libraries, and files | Fewer packages in an image does not make the host kernel or daemons patched automatically |
| **Container runtime** (e.g., containerd, CRI-O, Docker Engine in applicable environments) | Creates/manages containers, interacts with the kernel and images | An exposed runtime socket can allow container operations beyond application privileges |
| **Host OS / node** | Contains the kernel, drivers, system services, resources, networking, logging, and administrative privileges | A kernel/host incident can affect multiple Pods on the same node, even with clean images |

In Kubernetes, **control plane nodes** and **worker nodes** have different responsibilities. Self-managed control plane nodes typically run components such as the API server, controller-manager, scheduler, and possibly etcd depending on the architecture. Worker nodes typically run kubelet, container runtime, CNI/CSI, and node agents. Managed Kubernetes models may abstract the control plane away from users. Do not apply a single generic "disable services" list across all roles.

### Opening Scenario

A team operates three worker nodes for `orders-api`. The image has been scanned with no critical CVEs, Pods have restricted privileges, and `hostPath` is not mounted. However, one node still has an **experimental administrative web dashboard** listening on all network interfaces, using an old password, and left unpatched. If that service is compromised, an attacker can gain a foothold directly on the host without needing to exploit the application inside the Pod.

The core issue here is the **node attack surface**, not an attribute of the image. This lesson answers: how do we choose a host OS that is maintainable and reduce entry points that do not serve workload execution?

## 3. Threat Model for Container Hosts

Before selecting an operating system, identify the assets, trust boundaries, and impact paths.

| Asset to Protect | Possible Attack Path | Potential Consequence | Key Controls |
|---|---|---|---|
| Kernel, kernel modules, drivers | Unpatched CVEs, unnecessary modules/drivers, or overly broad kernel privileges | Container isolation escape, loss of node integrity | Supported OS, kernel patching, restricting modules and privileges |
| Kubelet and container runtime | Unauthorized API/Unix socket access, misconfigured services | Manipulating containers, reading metadata, or unauthorized workload access | File/socket permission restrictions, TLS/auth, firewall, audit |
| SSH, administrative accounts, and remote services | Leaked credentials, brute force, unpatched daemons | Host compromise or administrative account takeover | Appropriate IAM/MFA, bastion, keys, logging, and network restrictions |
| Network stack, firewall, CNI | Unnecessary open ports, inconsistent rules, network misconfiguration | Access to internal services or unauthorized data transfer | Network segmentation, host firewall, and cluster policies |
| Storage, CSI, mounts, and secrets | Unnecessary storage services, sensitive host path mounts, misconfigured permissions | Reading/modifying Pod data, secrets, and host resources | Volume management, DAC/LSM, restricting `hostPath` |
| Update system, package repositories | Untrusted repositories, end of support, unapplied patches | Persisting vulnerabilities or compromised software supply | Trusted update sources, versioning, and deployment evidence |
| Audit, EDR/eBPF, and log collectors | Missing logs, lost logs, or disabled agents | Delayed detection and investigations lacking evidence | Centralized audit, access control, health monitoring |
| Provisioning platform and cloud accounts | Broad cloud/management API permissions, swapped node images | Replacing nodes, stealing disks/metadata, impacting multiple hosts | IAM, Secure Boot if supported, node image provenance |

**Scope limit:** Host hardening does not replace image/SBOM scanning, Kubernetes authorization, and runtime detection. It reduces entry points at the platform layer and limits blast radius when a workload is compromised.

## 4. Criteria for Selecting a Host Operating System

A good host OS choice is **an operational and verifiable decision**, with priority criteria varying by use case.

### 4.1. Product Lifecycle and Patching

Check:

- Do the distribution, kernel, and node image have a clear **support window**?
- Does the vendor publish security advisories and CVE fixes promptly? Is there an SLA or emergency patch path?
- Is there a process for node version upgrades and Kubernetes/CRI/CNI/CSI compatibility?
- Is there an ability to roll back or replace nodes when an update breaks? Clearly distinguish **image/OS** rollback from **data** rollback.
- Who owns patching: the organization, the managed Kubernetes service, the node OS vendor, or separate layers?

An **end-of-life (EOL)** OS should not be used for new workloads. That an OS still boots and runs containers normally does not prove it still receives patches. Do not pick a distro solely out of familiarity without a patching plan across its operational lifecycle.

### 4.2. Kernel, Runtime, and Ecosystem Compatibility

Technical requirements must be verified against the **actual versions**, not just the distro name:

| Capability Area | What to Confirm |
|---|---|
| CPU architecture | AMD64, ARM64, or specific architecture supported by nodes and container images |
| Kernel and OCI runtime | Supported runtime, kernel version, namespaces, capabilities, and required syscalls |
| Cgroups | Cgroup v2 or proper configuration for kubelet/runtime, accounting, and resource limits |
| Filesystem/overlay | OverlayFS or filesystem suitable for the image snapshotter, mount options, inode/disk capacity, and storage encryption |
| LSM | AppArmor or SELinux supported in enforcing mode aligned with policies and platform |
| Seccomp | Kernel/runtime support for appropriate configuration, default profiles, and custom profiles if needed |
| Networking | CNI plugins, eBPF/BPF, IPVS/iptables/nftables when used, kernel modules, IPv4/IPv6, and DNS configuration |
| Storage | CSI drivers, NVMe/NFS/iSCSI if needed, encryption, multipath, filesystem supporting `fsGroup` |
| Kubelet/CRI | OS/node image compatible with Kubernetes version, plugins, and provider requirements |
| Observability | Audit/journald, logs, metrics, tracing, and investigation tools aligned with host policy |

**Example:** A minimal OS removes shells, package managers, or certain drivers. That can be an advantage for stable workloads, but if a CNI or CSI driver requires a module that is not provided, the deployment will fail requirements. Do not skip integration testing just because an OS has fewer packages.

### 4.3. Minimalism and Immutability

A container-oriented host OS may apply **image-based updates**, a read-only system filesystem, or mechanisms preventing direct modification. Benefits:

- Reduces exploitable software and limits configuration drift.
- Produces uniform nodes that are easy to replace and reconcile against desired state.
- Easier to manage by a single version/image rather than fragmented package changes.

Trade-offs:

- On-node debugging can differ from general-purpose Linux; lacking a shell or package manager can challenge operations teams unprepared with tooling.
- Drivers, modules, security agents, and custom tooling must be **officially supported**.
- Configuration changes typically go through APIs/manifests or node rebuild pipelines rather than editing files directly.
- Updates/rollbacks have specific constraints and require careful compatibility testing.

**Minimalism is only one factor.** An unpatched minimal distro can be more dangerous than a tightly managed general-purpose one.

### 4.4. Investigation and Monitoring Capability

Ask: when anomalous behavior is detected, can operations collect **audit records, node logs, process states, network events, and image metadata** through an approved workflow? An OS with fewer local tools can still be a great fit if the organization has centralized telemetry, separated debugging tools, and clear recovery playbooks.

Do not open SSH or install administrative utilities broadly across every node just for "debugging convenience"; use audited console/break-glass access or platform-approved node debugging workflows.

### 4.5. Host OS Provenance and Integrity

Evaluate:

1. Who builds and distributes the node image? Are checksums, signatures, or appropriate attestations verified?
2. Does the boot chain support Secure Boot, measured boot, TPM/integrity checks, or equivalent controls?
3. Is there a process to detect node images modified away from approved builds?
4. Does the OS choice allow kernel/microcode security updates when needed and node replacement by failure domain?
5. Is there a policy governing repository/module/driver sources?

Secure Boot or image signatures help **verify integrity at specific stages**; they do not prove the OS is vulnerability-free or immune to runtime compromise.

### 4.6. Operational Impact

Beyond paper security, measure:

- Time to provision a new node into the cluster and replace a failed node.
- Time to deploy emergency patches and total percentage of patched nodes.
- Ability to drain nodes, honor PodDisruptionBudgets, and maintain sufficient capacity during rolling updates.
- Administrative overhead, training, vendor support, tooling, and break-glass processes.
- Recovery capability during node loss, registry outage, or control plane disruption.

## 5. Comparing Host OS Approaches

| Option Group | Characteristics | Best Fit When | Key Trade-Offs |
|---|---|---|---|
| **Hardened general-purpose Linux** (e.g., Ubuntu Server LTS, RHEL, or enterprise-supported distros) | Broad ecosystem of packages, drivers, and ops tools; host-level configuration control | Self-managed infrastructure, specialized drivers/agents needed, team capable of patching and hardening | Requires disciplined management of packages, services, drift, and reboots |
| **Container-optimized OS** (e.g., Bottlerocket, Talos Linux, Flatcar Container Linux, Fedora CoreOS) | Oriented toward declarative config, small package surface, or atomic/image-based updates depending on platform | Standard container workload nodes prioritizing uniformity and node replacement | Must verify kernel/CNI/CSI support, debugging, and specialized operational workflows |
| **Managed Kubernetes node OS** (e.g., dedicated node images for GKE/AKS/EKS) | Provider integrates the image with cluster lifecycle and security configuration | Organization wants to reduce node management overhead and follows cloud platform conventions | Customization rights and responsibilities follow the shared responsibility model |
| **Specialized edge/on-prem OS** | May require hardware drivers, offline networking, or long-term maintenance | Edge, factory floors, intermittent connectivity | Patch/rollback, centralized logging, and fleet management can be complex |

Product names are **architectural category examples**, not rankings or claims that every version is supported in every environment. Check current vendor/cloud documentation and compatibility matrices before deciding.

### 5.1. Illustrative Scoring Matrix

Teams can use weights to structure discussions instead of choosing by brand:

| Criterion | Example Weight | OS A: Managed General-Purpose Linux | OS B: Container-Optimized | OS C: Managed Node |
|---|---:|---|---|---|
| Patching and support lifecycle | 25% | Evaluated via internal process | Evaluated via image update/rollback | Evaluated via SLA and node upgrades |
| CNI/CSI/runtime compatibility | 20% | Broad driver/agent availability | Requires proof of concept | Per vendor compatibility matrix |
| Kernel protection, LSM, and integrity | 20% | Self-configured and verified | May be deeply integrated | Per platform features |
| Attack surface / services | 15% | Requires thorough hardening | Typically more minimal | Depends on node image |
| Operations and recovery | 10% | Self-managed by team | Requires dedicated workflow | Partially vendor-supported |
| Observability and auditing | 10% | Easy to customize | Requires compatible tooling | Service-dependent |

**How to score:** Replace these qualitative notes with 1–5 scores **backed by test evidence** on real nodes and multiply by weights. Do not award high scores just because an OS has "hardened" in its name, and do not assume managed nodes can be customized arbitrarily.

## 6. Role-Based Minimal Host Architecture

The goal is not "a host running literally one process" but **running only the components needed for the node to perform its role**.

### 6.1. Components Typically Needed for a Kubernetes Worker

Depending on the distro and architecture, a node may need:

- **System init / service manager** and essential base services for boot, cgroups, hostname, and time sync.
- **Kubelet** to manage Pods and node status.
- **CRI-compatible container runtime** to create containers and manage images.
- **Network services** along with CNI agents/kernel modules/routes/firewall rules required for Pod networking.
- **Storage/CSI agents** when the cluster uses volumes and corresponding drivers.
- **Approved log/monitoring/audit/EDR agents** to maintain observability.
- **Node provisioning/update/identity** services per cloud or on-prem platform.

Do not assume systemd unit names are always `kubelet.service`, `containerd.service`, or `crio.service`. Some OSes use different service managers or packaging models. CNI/CSI services may run as **DaemonSets**, not appearing as explicit systemd services.

### 6.2. The Control Plane Has a Different Service Set

In a self-managed cluster, the control plane needs the API server and control components, and may use local or external etcd. Accidentally disabling etcd, certificate management, or API networking services will disrupt the entire cluster. On managed Kubernetes, operators may not have access to or need to touch the control plane OS.

**Decision principle:** Design baselines by **role + environment + deployment technology**, rather than using one generic hardening script that deletes/disables units en masse.

## 7. Reducing Unnecessary Services: Understanding the Attack Surface

A service can increase risk because it accepts network connections, runs with high privileges, processes untrusted data, or provides remote management capabilities. However, **not every background service listens on the network**, nor is every open port directly managed by a systemd service.

### 7.1. What to Inventory

| Item | Example | Why It Matters |
|---|---|---|
| Systemd **service** | `sshd`, kubelet, runtime, agents | Background daemon, execution privileges, and dependencies |
| Systemd **socket** | `*.socket` opening TCP/Unix sockets and activating services on demand | The service may not be running while the socket still accepts connections |
| Systemd **timer** | `*.timer` triggering periodic jobs | Scheduled jobs still run without a persistent daemon process |
| Cron/job schedulers | Cron, system maintenance scripts | Use credentials and privileges periodically |
| Network listeners | TCP/UDP/Unix sockets | Entry points or internal APIs actively accepting connections |
| Kernel/modules | Network, filesystem, bridge, BPF drivers | Expand kernel attack surface or serve as container dependencies |
| Privileged DaemonSets/Pods | CNI, CSI, logging, security agents | May interact with host filesystem, processes, and APIs |
| Cloud guest agents | Metadata/identity/update/VM guest tools | May be required for provisioning, certificates, networking, and recovery |
| Local accounts and sudo rights | Administrators, automation, break-glass | Hold privileges to modify host config or control the runtime |

Services like mDNS, demo web servers, printer daemons, file sharing, or FTP servers **may** be redundant on dedicated container nodes. However, do not disable by name before confirming dependencies; for example, NFS/iSCSI may be required for CSI storage, DNS resolver/time sync may be essential, and SSH may be a controlled break-glass channel.

### 7.2. Classification by Need and Exposure

Recommended four categories:

1. **Required for node role:** Do not disable; harden, monitor, and patch.
2. **Conditionally required:** Enable only on node pools/scopes with the requirement, such as NFS client, storage plugins, or GPU services.
3. **Replaceable with a safer alternative:** For example, managing via SSM/bastion/console instead of opening SSH on every node, depending on platform and recovery plan.
4. **Unused with no dependencies:** Can be **disabled/removed** following a change process after testing and with rollback.

**Service reduction** also includes reducing privileges, restricting bind interfaces, firewalling, authentication, account scoping, resource limits, and run frequency. Sometimes a critical service cannot be turned off, but access can be restricted solely to the management subnet.

## 8. Inventorying a Linux Host Using systemd (Read-Only)

These examples target **authorized lab Linux hosts** with `systemd` and common GNU utilities. Run inventory commands only; **do not arbitrarily disable services in production**. Minimal distros or immutable OSes may use different tools/APIs.

### 8.1. Identifying OS/Kernel and Basic State

~~~bash
cat /etc/os-release
uname -r
uname -m
hostnamectl
timedatectl status
~~~

Record the OS name, version, architecture, kernel, timestamp, and node role. `/etc/os-release` describes the OS image; from there, still verify **support end dates and update schedules** with the vendor.

### 8.2. Listing Running and Enabled Services

~~~bash
# Status of currently running services.
systemctl list-units --type=service --state=running --no-pager

# Unit files that are enabled.
systemctl list-unit-files --type=service --state=enabled --no-pager

# Find failed units at inspection time.
systemctl --failed --no-pager
~~~

**Note the differences:**

- **Running**: currently active at inspection time.
- **Enabled**: configured to start automatically via unit relationships; does not guarantee the service is currently running.
- **Disabled**: does not auto-start via normal enablement, **yet can still be started by dependencies, sockets, timers, or direct invocation**.
- **Static**: lacks a standard direct `[Install]` enable mechanism, but can be activated by another unit.
- **Masked**: symlinked to `/dev/null` to prevent starting through normal systemd paths; use cautiously as it can break dependencies.

Do not conclude "the service does not exist" simply because it is absent from the `running` list. Also inspect sockets/timers, containers, processes, cron, and network listeners.

### 8.3. Checking Sockets, Timers, and Listening Ports

~~~bash
systemctl list-sockets --all --no-pager
systemctl list-timers --all --no-pager

# TCP/UDP listeners and processes; appropriate privileges may be needed to view PIDs.
sudo ss -lntup

# Unix domain sockets; useful when inspecting runtime sockets.
sudo ss -xlpn
~~~

Interpreting `ss` output:

| Observed Field | Meaning | Follow-Up Question |
|---|---|---|
| `127.0.0.1:PORT` | Listening on IPv4 loopback | Who on the host/container network can reach it? Is there a proxy or forwarding? |
| `0.0.0.0:PORT` | Listening on all available IPv4 interfaces per socket | Do host firewalls, management networks, and cloud security groups block external access? |
| `[::]:PORT` | Listening on IPv6 all-address; dual-stack depends on socket options | Are appropriate IPv6 rules configured or overlooked? |
| Unix socket `/run/...` | Filesystem-based API socket | What are the owner, group, mode, and Pod mount permissions? |
| No TCP listener | No listening TCP socket within observed scope | UDP, Unix sockets, timers, outbound agents, and host-network Pods still need inspection |

Do not assume a firewall blocks all `0.0.0.0` ports by default; nor assume a port is exposed to the Internet simply because it binds all addresses. Evaluate alongside routing, ACLs, NAT, and cloud security controls.

### 8.4. Inspecting Unit Configuration and Dependencies

Example for a confirmed unit named `<unit>.service`:

~~~bash
systemctl status <unit>.service --no-pager
systemctl cat <unit>.service
systemctl show <unit>.service -p User -p Group -p ExecStart -p FragmentPath
systemctl list-dependencies <unit>.service --all --no-pager
systemctl list-dependencies --reverse <unit>.service --all --no-pager
~~~

**Do not paste `<unit>` placeholders directly into a shell**; replace with an actual verified unit name. `systemctl cat` displays the unit and drop-ins if present. When on-disk configuration differs from the active process state, check systemd status and pending reload/restart changes.

### 8.5. Checking Packages and Non-systemd Processes

On distros with corresponding tools:

~~~bash
ps -eo pid,ppid,user,group,comm,args --sort=pid

# Debian/Ubuntu:
dpkg-query -W

# RHEL/Fedora and RPM-based systems:
rpm -qa
~~~

**Do not run both package queries and treat a missing tool error as an incident.** Minimal OSes may lack `dpkg`/`rpm`; some packages are managed via image-based updates. Choose inventory tools appropriate for the platform.

In addition to host packages, review privileged/hostNetwork/hostPath Pods within your granted Kubernetes permissions. A daemon running inside a Pod with `hostNetwork: true` can open ports **on the node** that systemd inventories will miss.

## 9. Identifying Services to Keep, Restrict, or Consider Removing

There is no universal "unnecessary services" list applicable verbatim to every host. This table provides **analytical guidance for worker nodes** and must be verified against your cluster design.

| Service/Group | Usually Desired State | Why |
|---|---|---|
| Kubelet, CRI/runtime, essential network/CNI | **Keep and harden** | Controls Pods, networking, lifecycle management |
| Time sync (e.g., `chronyd`/`systemd-timesyncd`) | **Keep one suitable solution** | Clock drift breaks TLS, certificates, logs, and forensics |
| Approved log/audit/security agents | **Keep and monitor** | Required for detection, traceability, and response |
| Node OS DNS/network manager | **Keep when a dependency** | Breaking resolver/networking can disconnect the node from the cluster |
| CSI/NFS/iSCSI/multipath/GPU agents | **Conditional** | Needed only on node pools with matching workloads/storage |
| SSH daemon | **Per management policy** | Can be disabled if an equivalent emergency path exists; if kept, restrict users/networks/privileges |
| CUPS/printer service | **Consider removing** on nodes not printing | Avoids unneeded listeners, packages, and privileges |
| mDNS/Avahi discovery | **Consider removing** if discovery is unneeded | Reduces unnecessary device discovery daemons/protocols |
| FTP/telnet/experimental web dashboards | **Prioritize removing or replacing with secure mechanisms** if unused | Eliminates legacy services and open management endpoints |
| SMB/Samba/NFS server | **Keep only when the node actively serves this role** | Do not confuse an NFS **client** used by CSI with an unneeded NFS **server** |
| Cron/timer jobs | **Inspect each job** | A forgotten job may run with high privileges or stale credentials |
| Cloud guest agent/provisioner | **Platform-dependent** | May be needed to attach networking/disks, receive management commands, or recover |

**Two misconceptions:**

- Disabling `sshd` does not secure the host by itself if the container runtime socket or cloud management API remains accessible without authorization.
- Disabling `auditd`/log collectors just to reduce service count can **degrade detection capability** and is a poor hardening choice when auditing is required.

## 10. Connecting Services to Firewalls and Kubernetes Ports

### 10.1. Do Not Handle Ports by Disabling Essential Components

Kubernetes nodes may expose ports for kubelet, API server, etcd, kube-proxy, CNI, and applications/NodePorts. Common ports like `10250` for the kubelet API or `6443` for the Kubernetes API server depend on **cluster role and architecture**; using them does not mean allowing access from arbitrary networks.

For your specific platform, obtain the **official port matrix for the version and CNI**. Then establish rules:

- Only required management/control-plane sources may connect to the kubelet API or administrative services.
- Do not expose runtime APIs/sockets to external networks without an approved design and strong authentication.
- Restrict both inbound and outbound traffic per node function; account for both IPv4 and IPv6.
- Do not delete/disable CNI, kube-proxy, or cloud networking rules simply because they generate many firewall lines.

### 10.2. Host Firewalls, Cloud Security Groups, and NetworkPolicy

| Layer | Scope | Question |
|---|---|---|
| Cloud network ACL / security group | Traffic to NIC/instance per cloud capabilities | Can connections reach the node from the Internet or specific subnets? |
| Host firewall (`nftables`/`iptables`/`firewalld`/`ufw` per environment) | Inbound/outbound/forwarded traffic on the Linux host | Is it compatible with the CNI, proxy, and runtime in use? |
| CNI/Kubernetes NetworkPolicy | Pod traffic per plugin capabilities | Which workloads may connect to which workloads/destinations? |
| Application/service authentication | Users/identities allowed to call APIs | Are APIs protected even when packets pass valid firewall rules? |

For example, Docker Engine may manage `iptables`/`nftables` rules itself to support NAT and published ports; specific Docker versions and host firewall configurations interact in specific ways. Do not disable Docker's `iptables` option or flush runtime/CNI-managed chains as a "hardening shortcut." Use **firewall mechanisms supported by the runtime vendor** and test inbound/outbound traffic after changes.

### 10.3. Distinguishing Listeners from Actual Reachability

A port listening on `0.0.0.0` warrants close review, but risk decisions must be based on **actual network paths**: routes, NAT, host firewalls, cloud ACLs, authentication, and who can connect. Conversely, a Unix socket with weak file permissions is still an attack surface even though it does not appear in a TCP port scan.

## 11. A Safe, Reversible Service Reduction Workflow

~~~mermaid
flowchart LR
    A["Inventory OS / units / sockets / ports"] --> B["Confirm owners and dependencies"]
    B --> C["Classify: required / conditional / unnecessary"]
    C --> D["Design change + rollback"]
    D --> E["Test in lab / canary node"]
    E --> F["Verify network, Pods, storage, logs"]
    F --> G{"Criteria met?"}
    G -->|"Yes"| H["Roll out by node pool"]
    G -->|"No"| I["Rollback / root-cause analysis"]
    I --> D
    H --> J["Monitor drift and re-inventory periodically"]
~~~

### Step 1 — Record the Baseline State

For each node/node group, record:

~~~yaml
# Example inventory schema for storage in a configuration management system,
# not mandatory syntax for systemd or Kubernetes.
node_role: worker
host_os: "<verified-name-and-version>"
kernel: "<actual-kernel>"
container_runtime: "<runtime-and-version>"
kubernetes_version: "<actual-version>"
network_plugin: "<cni-name-version>"
storage_drivers: ["<verified-driver>"]
service:
  unit: "<actual-unit-name>"
  process_owner: "<uid-gid-if-applicable>"
  listener: "<protocol-address-port-if-applicable>"
  dependency_owner: "<responsible-team>"
  business_justification: "<reason-needed-or-not>"
  decision: "retain|restrict|disable|remove"
  validation: "<evidence-path>"
~~~

Do not use placeholders as real input data. Always record the inspection date and data source, since services and Pods can change after a scan.

### Step 2 — Identify Ownership and Dependencies

Before proposing removal:

1. Was the unit/service installed by a **package, cloud provider, CNI, CSI, runtime, or application team**?
2. Does the service have network listeners, timers, socket activation, local APIs, or cron jobs?
3. Do kubelet, CRI, CNI, storage, DNS, logging, health checks, or security agents depend on it?
4. When the service stops, does the node remain in the cluster? Can Pods pull images, mount volumes, resolve DNS, and ship logs?
5. Is the service optional or required only on specialized node pools?
6. Is there a rollback path and recovery access if SSH/networking is lost?

**Do not treat a `disabled` unit as completely safe** if its socket remains open; examine services, sockets, timers, and dependencies together.

### Step 3 — Choose the Smallest Measure That Meets the Goal

| Measure | When Appropriate | Risks / Issues to Test |
|---|---|---|
| Omit package/service from the start | New nodes do not need the feature | Verify dependencies and node bootstrap |
| Restrict bind/listener address | Service must run but only for local/management networks | Application config, IPv6, forwarding |
| Firewall/ACL + auth | API must exist but only for authorized sources and identities | Control-plane outage if rules are wrong |
| `disable` or do not enable unit | Service no longer needs auto-start | Sockets/timers/dependencies can still start it |
| `stop` | Halt an active session in lab/canary | Immediate impact on dependent services |
| `mask` | Enforce blocking startup via systemd for clear policy reasons | Can block recovery/dependencies; avoid blanket use |
| Remove package | Service is unused and code should be removed from host | May remove shared libraries/drivers; harder to roll back on immutable OS |
| Replace node image | Image-based, immutable, or managed lifecycle OS | Requires drain, boot testing, rollout, and ability to revert to prior image |

### Step 4 — Test in Lab or Canary Node

Syntax illustration using a lab-only test unit `demo-discovery.service` that you created and manage in a **lab**. Do not run verbatim if the unit does not exist or on a production node:

~~~bash
# Observe before making changes.
systemctl status demo-discovery.service --no-pager
systemctl list-dependencies --reverse demo-discovery.service --all --no-pager

# Only after confirming no remaining dependencies, in lab/canary.
sudo systemctl disable --now demo-discovery.service

# Verify both unit state and listeners.
systemctl is-enabled demo-discovery.service
systemctl is-active demo-discovery.service
sudo ss -lntup

# Roll back in lab if functionality is affected.
sudo systemctl enable --now demo-discovery.service
~~~

`disable --now` affects both enablement state and the running process. **That command does not uninstall the package**, nor does it guarantee that a socket or another dependency will not start the unit. If the unit uses socket activation, check the associated `.socket` unit as well; every change must have an owner and a verified rollback.

For immutable OSes or managed nodes, **do not attempt to use `systemctl`/`chroot` as the primary administration path** when the vendor provides a node image/update configuration mechanism. Apply changes to the managed image/manifest, test in a separate node pool, and replace nodes per procedure.

### Step 5 — Post-Change Functional Verification

At minimum:

- Kubelet reports the node as `Ready` with no abnormal node conditions.
- Application Pods start, restart, resolve DNS, reach backends, and update readiness normally.
- Container runtime can pull images by digest; garbage collection works without breaking.
- CNI supports expected connectivity and network policies; test IPv4/IPv6 if used.
- CSI/PVCs can attach/mount/unmount, and volume permissions work.
- Audit, log collectors, metrics, and security agents continue sending data accurately.
- Administrative and emergency recovery paths still work as designed.
- Targeted unnecessary listeners, packages, or privileges are no longer present.

### Step 6 — Roll Out Node by Node

In an HA cluster with sufficient capacity, typically:

1. Confirm PodDisruptionBudgets, capacity, stateful workloads, and local storage dependencies.
2. Cordon/drain the node per Kubernetes playbook, accounting for DaemonSets, mirror Pods, Pods using local storage, and non-drainable Pods.
3. Apply the tested image/config or replace the node; wait for `Ready` and health checks.
4. Return the node to serving workloads per procedure, monitor errors, and roll out gradually across the node group.
5. If checks fail, roll back per tested playbook; do not continue rollout merely because "the node booted."

The `kubectl drain` command has flags that affect Pods and data; this lesson does **not** provide a one-size-fits-all drain command because behavior depends on workloads. Execute only per specific operational procedures with approved permissions.

## 12. Identity Management and Host Administration Paths

Service reduction must go hand in hand with reducing **host control privileges**.

### 12.1. SSH and Break-Glass

If using SSH:

- Restrict source access via management network/bastion and enforce IAM controls.
- Prefer key/certificate authentication per policy; eliminate weak passwords and unused accounts.
- Separate human and automation accounts; log access and `sudo` privilege escalation.
- Manage sessions, key copying permissions, and revocation on staff changes or credential exposure.
- Keep the SSH daemon patched and test recovery before changing configuration.

If choosing a no-SSH model, maintain a **trusted recovery path** such as an audited console/host management API, node reprovisioning capability, centralized logging, and an offline/network-loss playbook.

### 12.2. The Docker Group and Runtime Sockets

On rootful Docker Engine, anyone allowed to control the Docker daemon generally holds capabilities roughly equivalent to host administration. **Members of the `docker` group should not be treated as low-privilege users** simply because they do not type `sudo` to run Docker. Inspect the mode/owner of the Docker socket and prohibit mounting the socket into standard Pods.

In Kubernetes, container runtimes may use Unix sockets for kubelet communication. If a Pod is granted `hostPath` access to a runtime socket or its parent directory, it can drastically expand its ability to control containers and the node; therefore, restrict socket permissions on the host and block unapproved mounts at admission.

`Rootless Docker` can reduce daemon and container privileges via user namespaces where supported, but **does not replace compatibility checks, host hardening, and IAM**. On Kubernetes, the runtime and OS must be chosen according to official cluster support—do not switch production nodes to rootless without thorough evaluation.

### 12.3. Service Accounts and Cloud Identity

Inventory:

- Local accounts with shell/`sudo`, `sudoers`/`polkit`, and SSH authorized keys.
- Automation and agent accounts able to run commands on the node.
- What cloud API permissions the node identity or cloud instance role holds.
- Kubelet credentials/client certificates, bootstrap/rotation tokens, and secrets on disk.
- Read permissions on logs, certificates, kubeconfig, runtime sockets, image cache, and storage.

**Least privilege** applies to both host identities and cloud identities. Do not grant a node role broad permissions to create/delete cloud resources if kubelet/CNI/CSI only needs a narrow set of operations.

## 13. Protecting the Kernel and Platform Configuration

OS selection cannot be separated from the actual running kernel configuration.

### 13.1. Kernel Patching and Reboots

Patching user-space packages does not automatically fix CVEs in the running kernel. After deploying a new kernel, verify the **active running kernel** via `uname -r` and a valid reboot or livepatch policy. Do not treat "the package manager reported an update" as proof that the kernel received the patch.

For image-based nodes, maintain a process to update image versions, reboot/replace nodes, and verify kernel versions afterward. With live patching, check vulnerability coverage and vendor patch status rather than assuming it completely replaces reboots or version upgrades.

### 13.2. LSM, Seccomp, and Capabilities

- **SELinux/AppArmor**: enforce MAC policies when supported by distro/runtime; verify enforcing mode and actual profiles/labels.
- **Seccomp**: restrict container syscalls; apply `RuntimeDefault` or tested profiles, and do not conflate seccomp with a host firewall.
- **Linux capabilities**: avoid granting `privileged`/`CAP_SYS_ADMIN` broadly to applications; control privileged node agents.
- **Namespaces/cgroups**: ensure kubelet/CRI compatibility; do not toggle kernel options from a generic checklist alone.

The host OS and runtime determine whether these capabilities **are available**. However, Pod `securityContext` and admission policies determine how workloads use them; verify both ends.

### 13.3. Kernel Modules and sysctl

Kernel modules add functionality but also expand the code surface executing in kernel space. You can enforce module signing/allowlist policies or disable unused modules **after** understanding CNI/CSI, overlayfs, bridge/netfilter, storage/GPU driver, and environmental requirements.

`sysctl` configuration keys for the network stack, hardening, and kernel behavior vary widely. A value "recommended by CIS" may require adjustment when running eBPF, IPv6, routing, kube-proxy, or a specific CNI. Do not copy a `sysctl.conf` from the Internet onto cluster hosts. Use a baseline supported by your vendor/cluster and test workloads, networking, DNS, and storage per change.

### 13.4. Firmware and Secure Boot

Where infrastructure supports it:

- Update firmware/microcode and control boot configuration.
- Use Secure/measured boot, TPM, or platform integrity mechanisms.
- Restrict who can change node images, boot configurations, and disks.
- Log boot/integrity status in an auditable manner.

These controls strengthen boot-chain trust; **they are not a shield against all kernel or application vulnerabilities**.

## 14. Host OS Lifecycle and Update Models

### 14.1. Mutable Hosts vs. Immutable/Image-Based Hosts

| Attribute | Package-Managed Host | Image-Based / Immutable Host |
|---|---|---|
| Update path | Package manager + config management + reboot | OS/image version deployed via platform strategy |
| Drift | Easy to introduce via manual edits or unmanaged packages | Generally easier to limit system-layer drift; runtime/state still exists |
| Debugging | May include familiar shell, package manager, and tools | May require dedicated APIs/tools/debug nodes |
| Recovery | Package rollback or image-based reprovision | Usually replaces/rolls back boot image or node version if supported |
| Risks | Scattered one-off changes hard to track | Depends on update pipeline, image provenance, and rollback support |
| Best fit | Heavily customized environments, specialized agents/drivers | Standardized cluster environments prioritizing uniformity |

**Immutability does not mean uncompromisable.** Attackers can still exploit the kernel or abuse runtimes/credentials. Immutability helps reduce drift and support recovery when deployed properly.

### 14.2. Desired Update Workflow

~~~mermaid
flowchart LR
    A["Security advisory / CVE / new version"] --> B["Identify affected node image + kernel"]
    B --> C["Build/obtain trusted image and verify"]
    C --> D["Test CNI/CSI/CRI, security, and apps"]
    D --> E["Canary node pool"]
    E --> F["Rolling update + node replacement"]
    F --> G["Verify running version + telemetry"]
    G --> H["Record evidence / monitor drift"]
    E -. "Failed" .-> I["Controlled rollback"]
~~~

Record the **node image ID**, running kernel, runtime version, test results, and rollout date to prove the patch was actually deployed. With managed Kubernetes, distinguish **control plane version**, **node OS image**, and **kubelet/runtime version**; these layers do not necessarily update simultaneously.

### 14.3. Managing Exceptions When Immediate Patching Is Not Possible

If patching is blocked by driver/CNI/CSI incompatibility:

1. Confirm CVE applicability and impact per the **vendor advisory** for your OS (including backports).
2. Assess node/workload exposure and real-world exploitability.
3. Isolate management networks, reduce unnecessary privileges/mounts/agents, and restrict ingress/egress as appropriate.
4. Record the owner, node scope, expiration date, compensating controls, and exception exit criteria.
5. Plan upgrade/node replacement testing rather than deferring indefinitely.

**A green application image scan report does not prove the host OS is patched.** Application image scanning and host CVE management are two separate sets of evidence.

## 15. Drift Detection, Baseline Assessment, and Continuous Auditing

### 15.1. A Baseline Is an Approved, Versioned State

A baseline should define:

- Approved OS image/version, kernel, runtime, and kubelet versions.
- List of **allowed services/units/sockets/timers per node role**.
- Approved ports/protocols and management network paths.
- Approved kernel modules, LSMs, seccomp profiles, sysctl settings, and firewall rules.
- Administrative/automation accounts, access methods, and credential lifetimes.
- Audit/monitoring agents, log retention, and evidence preservation mechanisms.
- Update/rollback procedures and exception detection events.

### 15.2. When to Re-Verify

- After creating new nodes or auto-scaling events.
- After upgrading OS/kernel, kubelet/runtime/CNI/CSI.
- After changing network/firewall rules, storage drivers, management agents, or IAM policies.
- On audit cycles and upon new security advisories.
- When runtime monitoring alerts on new ports/processes, unit changes, anomalous authentication, or signs of host compromise.

### 15.3. What to Detect

| Signal | Initial Interpretation | Verification Action |
|---|---|---|
| New listener on all interfaces | Possible new exposed entry point | Identify process, owner, config, auth, and firewall rules |
| New systemd unit enabled | Daemon lifecycle change | Identify package/actor, ticket, and dependencies |
| Kubelet/CRI/SSH running off-baseline version | Missing patch or configuration drift | Check against node image, vendor advisory, and update plan |
| Audit/log agent stops sending data | Loss of visibility or infrastructure failure | Check service, storage/log pipeline, and compromise indicators |
| Unexpected firewall/route change | Possible impact on node/Pod isolation | Check CNI, valid updates, cloud ACLs, and network flows |
| Runtime socket permissions or `docker` group changed | Expanded ability to control containers | Verify actor, group membership, and `hostPath` mounts |
| Non-allowlisted kernel module loaded | Changed attack surface or new driver | Check against workloads, hardware, image updates, and module signatures |

**Beware of false positives:** Automated node updates, CNI reconciliation, or agent upgrades can legitimately change listeners or rules. Alerts should correlate with **authorized changes** and actor identities rather than declaring an incident from a single indicator.

### 15.4. Benchmark Tools Do Not Replace Operational Evidence

CIS Benchmarks, NIST guidance, vendor/cloud guides, and host configuration scanners are useful references. Some hardening checks may not apply to immutable OSes, managed services, or specialized CNIs. Therefore:

1. Choose benchmarks and profiles matching the **OS/cluster version and node role**.
2. Check which controls fall under cloud/provider responsibility.
3. Document justified exceptions with compensating controls and owners.
4. Reconcile scanner findings against live state: processes, units, ports, kernel, audit, and access rights.
5. Test changes; a high benchmark score on an unstable cluster **fails operational security objectives**.

## 16. Hands-On Practice: Inventorying and Selecting a Service for Removal in a Lab

The lab assumes a Linux environment with systemd, Docker, or a Kubernetes lab node **owned by or authorized for the learner**. Initial actions are **read-only**. Stopping a service is performed only on a self-created test unit with rollback and zero impact on real workloads.

### Lab A — Building a Service and Port Table

Run:

~~~bash
cat /etc/os-release
uname -r
systemctl list-units --type=service --state=running --no-pager
systemctl list-unit-files --type=service --state=enabled --no-pager
systemctl list-sockets --all --no-pager
systemctl list-timers --all --no-pager
sudo ss -lntup
sudo ss -xlpn
~~~

Build the table:

| Unit/Process | PID/UID | Protocol & Bind Address | Role | Owner | Decision and Evidence |
|---|---|---|---|---|---|
| `<service-A>` | `<PID/UID>` | `<TCP/UDP/Unix socket>` | `<why needed>` | `<team>` | Keep/Restrict/Remove; rationale |
| `<service-B>` | `<PID/UID>` | `<...>` | `<...>` | `<...>` | Keep/Restrict/Remove; rationale |

Highlight: how the `running` and `enabled` lists differ, which sockets own which listeners, whether any DaemonSet/Pod creates listeners, and whether log sources monitor them.

### Lab B — Dependency Analysis Without Disabling the Service

Suppose you discover `avahi-daemon.service` on a test worker, but **do not yet know whether mDNS is needed**. Perform:

1. Inspect the service's package/unit, process, listeners, and logs.
2. Ask the network/application team whether mDNS discovery is used.
3. Inspect forward and reverse dependencies and related services/sockets.
4. Predict the impact of disabling it on a node running sensitive workloads.
5. Draft a canary plan, pass/fail criteria, and rollback steps.

**Hint:** If the node has zero mDNS usage and no dependencies, it may be a candidate for controlled disable/removal. If an edge environment genuinely relies on discovery, do not apply this conclusion blindly.

### Lab C — Comparing Two Hypothetical Node OSes

| Attribute | Node A | Node B |
|---|---|---|
| OS | Supported general-purpose Linux | Minimal container-optimized OS |
| Kernel | Patched on schedule with reboot window | Updated via automated image/reboot |
| CNI/CSI | All required drivers supported | One critical CSI driver unverified |
| Services | Many units, inventoried with listeners restricted | Few default services |
| Logging | Full audit and EDR | Centralized audit available, limited host debug tools |
| Node replacement | Rolling update within 1 group | A/B image updates and node replacement |

**Questions:**

1. Should Node B be chosen solely because it has fewer services? Why or why not?
2. What CNI/CSI, rollback, and telemetry tests are needed before deciding?
3. If Node A has unused daemons disabled while Node B lacks required storage support, which priority aligns with operational requirements?
4. Under what conditions would Node B become the better choice in the future?

**Hint:** Workload support, patching, and recovery are prerequisites. Never score security solely by service count. Node B needs CSI verification or a storage architecture change; Node A needs ongoing service, patch, and consistency controls.

### Lab D — Tabletop Exercise: Off-Baseline Administrative Port

Simulated timeline:

~~~text
09:00 node-2: listener list contains only approved ports
09:25 node-2: TCP listener appears on 0.0.0.0:9099
09:27 node-2: dashboard-test.service started by an admin account
09:30 kubelet and workloads still report Healthy
09:35 log collector records failed login attempts to dashboard-test
~~~

Answer:

1. Which facts are **observed**, and what is merely an intrusion hypothesis?
2. What service ownership, deployment tickets, listener details, and network paths must be checked?
3. If this turns out to be a forgotten test dashboard, what short-term and long-term actions are needed?
4. Why does the node remaining `Ready` not prove the host is safe?
5. Which logs must be preserved before stopping the service or replacing the node?

**Hint:** A new listener and failed logins are investigation signals, not automatic proof of compromise. You need process/unit hashes, login logs, firewall rules, cloud security groups, IAM records, and change history. Isolate access paths per playbook, then remove/disable via tested baseline controls while preserving forensic evidence.

### Lab E — Designing a Post-Change Verification Checklist

Design 10 checks covering at least:

- OS/kernel version, patch level, and reboot status.
- Node role and kubelet/runtime readiness.
- DNS/CNI and Pod-to-Pod network connectivity.
- CSI mount/unmount behavior.
- Audit/log forwarding and EDR health.
- Old/new listeners and subnet reachability.
- SSH/runtime socket/node credential permissions.
- Pod Security Admission and non-privileged enforcement.
- Node rollback/replacement capability.
- Alert monitoring and approved exceptions.

For each check, document the measurement method, expected result, owner, and rollback action on failure.

## 17. Common Pitfalls

| Misconception | Accurate Understanding |
|---|---|
| "Containers have their own filesystem so the host OS matters little." | Workloads share the kernel and rely on runtime/drivers/node; a compromised host can affect multiple Pods. |
| "The distro with the fewest packages is always safest." | Must evaluate patching, compatibility, provenance, auditing, recovery, and operations. |
| "Scanning application image CVEs is enough." | Host kernel/OS/runtime have independent lifecycles and risks requiring separate evaluation. |
| "Hardening means disabling every unfamiliar service." | You could disable kubelet/CNI/CSI/time sync/audit or essential cloud agents, causing outages. |
| "A non-running service has no attack surface." | Sockets/timers/dependencies can activate it; containers may also open listeners. |
| "`Disabled` means it can never run." | Units may still be started manually or via dependencies/sockets depending on configuration. |
| "No open TCP ports means the host has no management entry points." | Unix sockets, UDP, outbound agents, cloud APIs, and local privileges can still be significant. |
| "`0.0.0.0` is definitely reachable from the Internet." | Must verify routing, firewalls, NAT, ACLs, authentication, and security groups. |
| "Enabling ufw/firewalld automatically controls all Docker/Pod ports properly." | Runtimes/CNIs may manage iptables/nftables directly; verify actual traffic paths. |
| "Adding a user to the `docker` group is safe non-root access." | Rootful Docker daemon control carries powerful host-level capabilities. |
| "Managed Kubernetes secures all node configurations for us." | Responsibility is shared per service; you still manage node pools, workloads, IAM, updates, and policies. |
| "An immutable OS needs no monitoring because files cannot be modified." | Credentials, runtimes, kernels, volumes, and networks can still be abused. |
| "Updating the kernel package means the new kernel is running." | Must verify active kernel, reboot/livepatch status, and actual node state. |
| "A high CIS score proves the node is completely secure." | Benchmarks cover scoped controls; compatibility and operational evidence are still required. |

## 18. Secure Host Selection and Operations Checklist

- [ ] Host OS/kernel is within its support lifecycle with a patching, upgrade, and node replacement plan.
- [ ] Node image provenance evidence, repository/package policies, and appropriate firmware/boot integrity controls exist.
- [ ] Runtime/CRI, kubelet, cgroups, CNI, CSI, filesystem, CPU architecture, and hardware are verified compatible.
- [ ] Required AppArmor/SELinux, seccomp, capabilities, and kernel hardening mechanisms are supported and verified.
- [ ] Separate baselines exist for workers, control plane, edge, and specialized node pools.
- [ ] Services, sockets, timers, cron jobs, network listeners, kernel modules, and host-privileged Pods/DaemonSets are inventoried.
- [ ] Every service has an owner, business justification, and exposure assessment; unnecessary services are disabled/removed per process.
- [ ] Kubelet, runtime, CNI/CSI, DNS, time sync, audit, or cloud agents are not disabled without verifying dependencies.
- [ ] SSH/console/management APIs and local/`sudo`/cloud IAM rights are restricted, with break-glass and auditing.
- [ ] Runtime sockets/daemon APIs are protected; unauthorized `hostPath` and privileged Pod mounts are blocked.
- [ ] Firewalls/cloud ACLs/NetworkPolicies segment traffic properly; published ports and IPv6 are checked.
- [ ] Node image update/rollback has been tested with real workloads, PodDisruptionBudgets, and capacity headroom.
- [ ] New or auto-scaled nodes do not serve traffic until configuration and health checks pass.
- [ ] Monitoring detects service/port/config drift, missing logs, anomalous credentials, and off-baseline node OS versions.
- [ ] Hardening exceptions have owners, justifications, compensating controls, and review dates.
- [ ] Playbooks exist to isolate nodes, preserve evidence, rotate credentials, and rebuild clean nodes after incidents.

## 19. Summary

**Choosing a host OS** means selecting a platform whose integrity, compatibility, and updates can be sustained across its entire operational lifecycle. **Reducing unnecessary services** means removing or restricting components that do not serve the node's role after understanding kubelet, runtime, network, storage, logging, and recovery dependencies.

Within **DEVSECOPS_CONTAINER_SECURITY**, these choices connect directly to image security, SBOM/registry controls, UID/GID/capability limits, Pod/Kubernetes policies, secrets, runtime monitoring, and incident response. Regardless of how well images are secured or Pod privileges reduced, organizations still require **patched host OSes, consistent configurations, restricted administrative privileges, and runtime verification evidence**. Host security is a continuous discipline, especially as nodes are replaced, upgraded, and auto-scaled.

## Reference Documentation for Implementation

1. [Kubernetes — Securing a Cluster](https://kubernetes.io/docs/tasks/administer-cluster/securing-a-cluster/): node controls, workload privileges, auditing, and cluster security.
2. [Kubernetes — API Server Bypass Risks](https://kubernetes.io/docs/concepts/security/api-server-bypass-risks/): runtime socket risks, `hostPath`, and API bypass paths.
3. [Kubernetes — Node](https://kubernetes.io/docs/concepts/architecture/nodes/): node roles, kubelet, and state management.
4. [Docker Engine — Security](https://docs.docker.com/engine/security/): daemon attack surface, host privileges, and protective controls.
5. [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/): user namespaces, non-root daemon, and support requirements.
6. [Docker — Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): runtime interactions with iptables/nftables and published ports.
7. [CISA/NSA — Kubernetes Hardening Guidance (PDF)](https://media.defense.gov/2022/Aug/29/2003066362/-1/-1/0/CTR_KUBERNETES_HARDENING_GUIDANCE_1.2_20220829.PDF): host, Pod, network, and cluster governance controls. Prioritize newer platform vendor technical guidance when implementing.
8. [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks): platform- and version-specific hardening standards.
9. [K3s — CIS Hardening Guide](https://docs.k3s.io/security/hardening-guide): example dividing responsibility between host hardening and Kubernetes components.
10. [systemd — systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html): unit, socket, and timer states and service management operations.
11. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): managing host, image, registry, and runtime risks.

> **Scope Limitation:** The `systemctl`/`ss` commands and policy examples here describe common Linux hosts. Unit names, kernel versions, update models, firewalls, runtimes, and control-plane/worker responsibilities vary across distros, clouds, and container-optimized OSes. Deploy changes only after verifying your specific environment configuration, with appropriate administrative authority and tested rollbacks.