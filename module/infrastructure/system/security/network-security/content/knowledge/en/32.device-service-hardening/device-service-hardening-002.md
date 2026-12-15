# Disabling Unnecessary Services and Ports

## 1. Why Is Disabling Redundant Services and Ports an Important Hardening Measure?

A server, router, switch, firewall, Wi-Fi appliance, VPN gateway, or cloud workload may run many services beyond its primary mission. Every service capable of accepting network connections creates another point that can be scanned, exploited via vulnerabilities, targeted with weak passwords, or abused through misconfigurations. **Reducing unnecessary services and accessible ports** narrows the *attack surface*, simplifies firewall policies, and makes anomaly monitoring clearer.

For example, an application server providing only HTTPS on TCP/443 might still be running Telnet (23), FTP (21), SMB file sharing (445), a default web admin interface on 8080, or a test agent on 9090. If these services do not serve an approved function, leaving them active introduces risk disproportionate to their value.

However, **not every open port is unnecessary**, and services must not be disabled wholesale just because a port is unfamiliar. DNS, DHCP, NTP, VPN, SSH, SNMP, BGP, RADIUS, authentication services, monitoring, or backups may be mandatory components depending on device role. Hardening must be grounded in business purpose, dependency mapping, management points, and recoverability.

Within the **SECURITY_NETWORK_SECURITY** module, this topic connects directly to network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS protection, wireless networks, and cloud: devices expose only role-appropriate services; network layers permit only necessary flows; monitoring systems detect when the attack surface changes.

After this lesson, learners can:

- Distinguish between running services, listening sockets, firewall-permitted ports, and ports visible from a specific network vantage point.
- Inventory services and determine consumers, dependencies, and necessity before making changes.
- Disable redundant services or restrict reachability of necessary services on Linux, Windows, network devices, and cloud environments.
- Check TCP, UDP, IPv4, IPv6, interfaces, network zones, and auto-restart mechanisms.
- Execute changes with configuration backups, monitoring, rollback plans, and verification evidence.

## 2. Distinguishing Services, Ports, and Network Access Permissions

A **service** is a program or feature providing a function: web server, DNS resolver, SSH daemon, management API, VPN server. A **TCP/UDP port** is a transport-layer endpoint number within a protocol; a single port can be used by different applications across different IPs, protocols, or times. In this lesson, “port” means a **logical transport-layer port**, not a physical Ethernet port on a switch.

A service may run without opening a network port (using only IPC/Unix sockets); it may listen on `127.0.0.1` but not on the LAN address; or a port may be listening yet blocked by a firewall from a given network zone. A port that is “closed” by a firewall to Internet users is not necessarily closed to the management VLAN or a workload on the same subnet.

| State | Meaning | What Must Be Verified |
|---|---|---|
| Service installed | Package/feature exists on the system | Is it running, auto-starting, or triggerable on demand? |
| Service running | Process/feature is active | Does it bind TCP/UDP, a Unix socket, or open outbound connections? |
| TCP **LISTEN** | A process awaits connections at an address and port | Bound to loopback, private IP, all interfaces, or IPv6? |
| UDP socket bind | An application receives datagrams on an address/port | UDP has no LISTEN state like TCP; inspect applications and actual flows |
| Firewall **allow** | A rule may permit traffic matching conditions | Are there other rules, rule ordering, denies, NAT, zones, or ACLs? |
| Port **open** in scan results | Expected response received from scanner location at scan time | Is it the expected service and accessible only to authorized subjects? |
| Port **filtered / open\|filtered** | Filtered or inconclusive from responses | Does not mean the service is stopped; UDP is harder to conclude than TCP |
| Port unseen from Internet | Internet cannot reach it during the test | Separately verify east-west, VPN, management network, IPv6, and cloud paths |

### Three Questions to Answer Separately

1. **Does the service need to exist?** If not, prioritize stopping, disabling startup, or uninstalling the feature per process.
2. **If needed, does it need network accessibility?** If not, configure it to listen only on loopback or a Unix socket.
3. **If network access is required, who is permitted to connect?** Restrict by source, zone, identity, device, protocol, port, and time as appropriate.

An inbound-blocking firewall policy only reduces reachability; it **does not eliminate** exploitable code, background tasks, misconfigurations, or risks once an attacker is inside. Conversely, stopping a service without tightening an overly broad allow rule can leave the port exposed again if the service is reinstalled or launched by another mechanism.

## 3. Determining Which Ports and Services Are Truly Needed

Rather than applying a static “bad ports” list across every system, build a **role-based baseline**.

| Asset Type | Potentially Needed Services | Services to Consider Removing / Restricting If Function Is Unused |
|---|---|---|
| Reverse proxy / web frontend | TCP/443 from clients; TCP/80 only for redirects or required HTTP; internal health checks | Telnet, FTP, SSH open to the entire Internet, debug/public dashboards, database ports |
| Application server | Inbound connections from proxy to app port; outbound connections to approved backends | RDP/SMB/debug consoles open to all subnets; test agents |
| Database | DB port from approved application tier/replicas/backups | DB port from Internet or user VLANs; default web admin |
| Internal DNS resolver | TCP/UDP 53 from permitted clients and required upstreams | Recursive DNS for the public Internet if not designed for public service |
| VPN gateway | Product VPN protocols/ports, authentication flows, and protected management | Telnet/HTTP admin, test services, unrestricted external management SSH |
| Router/switch/firewall | Routing protocols, NTP, AAA, SSH/HTTPS management or SNMPv3 by design | Telnet, unencrypted HTTP, SNMPv1/v2c when unneeded, unauthorized FTP/TFTP servers |
| User workstation | Outbound clients; selected management agents per policy | Unneeded RDP/SMB servers or sharing services; auto-discovery in untrusted zones |
| Workload/container | Defined application ports; health/metrics only in monitoring zone | Runtime API, Docker daemon API, debug/profiler, public metrics or kubelet endpoints |

The table above is illustrative; exact ports and actual dependencies vary by product, architecture, and policy. **Do not disable TCP/53 simply because DNS usually uses UDP**: DNS may need TCP for large responses, authorized zone transfers, and protocol mechanisms. Likewise, NTP/123, DHCP/67–68, Kerberos/88, LDAP/636, BGP/179, or VPN ports may be vital on the right devices.

### Per-Service Decision Table

For each service/socket, document at minimum:

| Field | Question to Answer |
|---|---|
| Host, role, environment | Which machine, dev/staging/prod, and who owns it? |
| Service and process name | Which package/feature creates the socket? |
| Protocol, local address, local port | TCP or UDP, IPv4/IPv6, loopback or all interfaces? |
| Valid clients/sources | Who calls it, from which subnet/VPN/jump host/cloud workload? |
| Dependencies and egress | Where does the service connect outbound, and do other apps depend on it? |
| Necessity level | Mandatory, needed but narrowable, or unused? |
| Launch mechanism | systemd, socket activation, Windows Service, scheduled task, container, orchestrator? |
| Change option | Stop/disable/uninstall, change bind address, or narrow firewall/ACL? |
| Verification/rollback | Which test proves primary services still work, and how to restore? |
| Owner and approved change | Who decides and monitors post-deployment? |

Do not conclude “unused” simply because no connections appear over a few minutes. A service may only be called during backups, certificate rollovers, failovers, reboots, DR drills, monthly schedules, or emergencies.

## 4. Surveying the Attack Surface Before Disabling

### 4.1. Surveying on Linux

The following commands are **observational**, used on hosts with legitimate administrative access:

~~~bash
# TCP listening and UDP sockets; sudo may be needed depending on system to view process/PID.
sudo ss -lntup

# List running units and systemd sockets that can activate services.
systemctl list-units --type=service --state=running
systemctl list-sockets --all

# Inspect a specific service before making changes.
systemctl status avahi-daemon.service
systemctl is-enabled avahi-daemon.service
systemctl cat avahi-daemon.service

# Effective firewall configuration (depends on OS/tool).
sudo nft list ruleset
~~~

Interpreting `ss`:

- `0.0.0.0:PORT` generally means listening on all local IPv4 addresses; `[::]:PORT` may cover IPv6 and in some configurations also relate to IPv4. **Verify each address family separately**.
- `127.0.0.1:PORT` or `[::1]:PORT` listens only on the respective loopback; still check whether any proxy or tunnel exposes the service to another network.
- A `udp` socket does not show `LISTEN` like TCP; use `ss -lnup` combined with logs/flows rather than concluding UDP is inactive.
- Use `systemctl list-sockets` to identify **socket activation**: a service may not be running yet but activates upon connection.
- A container or pod may create its own sockets inside a network namespace; inspecting the host alone may not reflect all workloads.

You can also inspect `systemd`, `cron`, `inetd/xinetd`, process supervisors, or container runtimes if a service restarts automatically.

### 4.2. Surveying on Windows

Use PowerShell with appropriate privileges:

~~~powershell
# TCP listening endpoints and owning processes.
Get-NetTCPConnection -State Listen |
  Sort-Object LocalAddress, LocalPort |
  Select-Object LocalAddress, LocalPort, OwningProcess

# UDP endpoints have no TCP Listen state.
Get-NetUDPEndpoint |
  Sort-Object LocalAddress, LocalPort |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Resolve a verified PID to a process name.
Get-Process -Id 1234

# Check status and startup type of a service.
Get-Service -Name RemoteRegistry

# View effective firewall rules.
Get-NetFirewallRule -PolicyStore ActiveStore |
  Where-Object Enabled -eq 'True' |
  Select-Object DisplayName, Direction, Action, Profile
~~~

Output from `Get-NetFirewallRule` **does not show every port and source IP**: also inspect `Get-NetFirewallPortFilter`, `Get-NetFirewallAddressFilter`, profiles, and GPO/MDM rule sources. `Get-Process` gives a PID but does not determine whether a service has a valid role; cross-check `Win32_Service`, service executable path, and owner.

**Windows relies on RPC and dynamic ports for many services**. Do not mechanically block high ports without identifying the application or access mechanism, as this can break AD, management, backups, and enterprise applications.

### 4.3. Checking from the Right Network Vantage Points

From an authorized test machine, run a narrowly scoped scan to verify results from user locations, management VLANs, and unauthorized subnets. Example using documentation-reserved addresses:

~~~bash
# Perform only against authorized hosts and scope.
nmap -sT -sV -p 21,22,23,53,80,443,445,3389,5985,5986 192.0.2.20

# For UDP, missing responses may yield open|filtered.
nmap -sU -p 53,123,161 192.0.2.20
~~~

Scan results depend on scanner location, ACLs/NAT, firewall state, service detection techniques, and timing. To verify port closure, compare **before-and-after snapshots** from the same vantage point while also inspecting sockets on the host itself. Do not treat `filtered` as equivalent to `closed`.

### 4.4. Network Devices, Wi-Fi, and Cloud

- **Routers/switches/firewalls:** inventory management services, paths into the *management plane*, ACLs applied to management interfaces, local users/AAA, SNMP, NETCONF/RESTCONF, HTTP/HTTPS, SSH/Telnet. Inspect routing protocols and *control plane* traffic protection separately from application services.
- **Wi-Fi/APs/controllers:** identify controller/management APIs, captive portals, discovery services, SSH, web admin, and management reachability from wireless clients or guest VLANs; verify features still needed for provisioning/roaming.
- **Cloud:** inspect listeners inside VMs/containers, host firewalls, security groups/NSGs, subnet ACLs/NACLs, private endpoints, ingress/load balancers, public IP configs, and management APIs. Each layer answers a different question.
- **Kubernetes:** `containerPort` is container metadata and **does not** open ports or act as a firewall rule; check process binds, Services, Ingress/Gateways, NetworkPolicies, NodePorts, hostNetwork, and API server permissions. NetworkPolicies are enforced only if supported by the CNI.
- **Appliances/IoT:** may not support stopping individual daemons arbitrarily; prioritize firmware updates, disabling features in supported management interfaces, and isolating via firewalls/ACLs.

## 5. Priority Order for Removing Attack Surface

A generally sound sequence:

1. **Remove unneeded features:** uninstall roles/packages/plugins or disable daemons after system owner approval; this is the most fundamental risk reduction step.
2. **Prevent auto-respawn mechanisms:** disable auto-start/services, socket activation, scheduled tasks, container restart/deployment templates, or central configuration management if they manage the service being removed.
3. **Narrow listening endpoints:** for host-internal functions, bind to loopback or Unix sockets; for management services, bind to the management interface/VLAN where the platform supports it.
4. **Restrict reachability:** apply firewalls/ACLs, security groups, segmentation, VPNs, jump hosts, and strong authentication based on allowed source/destination lists.
5. **Maintain verification and drift detection:** record the baseline; alert when new ports appear, rules widen, or services restart.

**Do not use a firewall as the sole substitute** if a daemon is genuinely unnecessary. Equally, never remove a service still supporting an essential function just to “lower port counts”; in that case, restrict its access paths.

### Situational Remediation Examples

| Finding | Priority Action | Verification Evidence |
|---|---|---|
| Unused Telnet server | Disable/uninstall Telnet server; use SSH with proper auth if admin is needed | No TCP/23 listener; unreachable from network zones; SSH admin still works |
| Switch HTTP admin on LAN | Disable unencrypted HTTP when HTTPS/SSH alternatives exist; allow admin only from management zone | TCP/80 closed; HTTPS/SSH access succeeds from permitted sources |
| DB port open to user VLAN | Restrict firewall/security group to application tier; if DB is needed, **do not stop daemon** | App connections succeed; unauthorized sources denied |
| Metrics/debug port listening on all interfaces | Rebind to loopback/monitoring interface, or place behind authenticated proxy and ACL | Collector still scrapes metrics; user networks have no direct access |
| Unused mDNS/SSDP/UPnP on servers | Disable confirmed redundant discovery daemon/feature | No related listeners/broadcasts; primary apps unaffected |
| RDP on management jump host | Keep if needed for operations, but restrict via bastion/VPN and account policies | Bastion connects; regular user VLANs cannot connect |

## 6. Controlled Linux Hardening Example

Suppose a Linux VM runs an internal API and previously had an mDNS broadcast service installed by mistake. Operations confirms that `avahi-daemon` serves no discovery or configuration workflow in this environment.

### Step A — Record Pre-Change State

~~~bash
# Record outputs into the change record/evidence repository per internal policy.
systemctl status avahi-daemon.service
systemctl is-enabled avahi-daemon.service
systemctl list-sockets --all
sudo ss -lntup
~~~

Identify associated sockets: `avahi-daemon` typically binds to multicast DNS UDP/5353. However, if UDP/5353 is used by another application, investigate first; **do not infer service names solely from port numbers**.

### Step B — Disable the Service After Approval

~~~bash
# Conditional example: perform only when avahi-daemon is confirmed unnecessary.
sudo systemctl disable --now avahi-daemon.service

# If a related socket unit could re-activate the service,
# inspect the unit name and actual status before deciding to disable the socket.
systemctl list-sockets --all
~~~

`disable --now` stops the current service and removes its auto-start unit links; it is **not a permanent guarantee** that every activation mechanism is blocked. If the service is triggered by a socket unit, dependency, configuration management task, or orchestrator, address that mechanism directly. `mask` is stronger than `disable` but can break dependencies; do not use it by default without impact assessment.

### Step C — Verify and Rollback If Dependencies Surface

~~~bash
systemctl is-active avahi-daemon.service
systemctl is-enabled avahi-daemon.service
sudo ss -lnup

# Rollback only per saved plan: restore the service.
sudo systemctl enable --now avahi-daemon.service
~~~

The rollback line is a **plan template**, not to be run together with the disable step in a real script. If the unit was originally `disabled` before the change, rollback must restore the **exact original state**, without arbitrarily enabling auto-start. If the system does not use systemd or uses a different unit name, apply the corresponding mechanism.

### Why Not Simply Block UDP/5353 on the Firewall?

If the service is unneeded, stopping the daemon removes code that receives and parses traffic. A firewall remains useful for limiting multicast across segments, but blocking on one interface does not guarantee a listener cannot be reached via loopback, another interface, or special container configurations.

## 7. Windows Example: Disabling an Unneeded Service and Inspecting Firewall Rules

Suppose server policy prohibits **Remote Registry** and the system owner confirms no management or backup tool depends on it. This is a service hardening example; **do not automatically equate Remote Registry with a single fixed TCP port** since access may involve RPC/SMB mechanisms.

~~~powershell
# Inspect the service and record pre-change state.
Get-Service -Name RemoteRegistry |
  Select-Object Name, Status, StartType

# After dependency assessment and approval:
Stop-Service -Name RemoteRegistry
Set-Service -Name RemoteRegistry -StartupType Disabled

# Verify final state.
Get-Service -Name RemoteRegistry |
  Select-Object Name, Status, StartType
~~~

If the service is not running, `Stop-Service` may be unnecessary. If a legitimate workflow depends on it, cancel or revise the plan. During rollback, restore the **original startup type** (Automatic/Manual/Disabled) and restart it only if it was running previously.

For services still needed, such as WinRM/RDP on a jump host, inspect **allowing firewall rules**. On Windows, multiple rules apply concurrently and Group Policy can override local settings. Adding a single Allow rule with a restricted `RemoteAddress` **does not guarantee** other broad Allow rules are negated; review the entire rule set, profiles, and centrally managed policies.

Example rule inspection commands:

~~~powershell
# Further inspect port/address filters and effective policy.
Get-NetFirewallRule -PolicyStore ActiveStore |
  Where-Object { $_.Enabled -eq 'True' -and $_.Direction -eq 'Inbound' } |
  Select-Object DisplayName, Action, Profile

Get-NetFirewallRule -DisplayGroup "Windows Remote Management" |
  Get-NetFirewallPortFilter

Get-NetFirewallRule -DisplayGroup "Windows Remote Management" |
  Get-NetFirewallAddressFilter
~~~

The `DisplayGroup` name depends on the Windows edition and system language. If the commands return no rules, search by specific name/ID in the active configuration; never assume it is already secure.

## 8. Hardening the Management Plane on Network Devices

Administrative services capable of modifying configurations should be reviewed ahead of standard services. The same router or switch may need routing protocols and monitoring while also running legacy web UIs or Telnet that nobody uses.

| Service/Feature | Decision If Unused | If Still Needed |
|---|---|---|
| **Telnet / HTTP admin** | Disable when a tested alternative exists | Prefer SSH and HTTPS with secure protocol versions, ciphers, certificates, and authentication |
| **SNMP v1/v2c** | Disable when unused | Prefer SNMPv3 with authentication and privacy, restrict manager IP/VRF and permissions |
| **TFTP / FTP server** | Disable if outside current backup/config workflows | Use suitably protected transfer mechanisms, restrict source, permissions, and time window |
| **Discovery (LLDP, CDP, mDNS, UPnP...)** | Reduce or disable per interface/zone design | Restrict to trusted links; LLDP/CDP may be needed for operations and IP telephony |
| **API/NETCONF/RESTCONF/SSH** | Disable unused management protocols | Enable AAA, RBAC, MFA where supported, management ACLs, audit logs |
| **Routing protocols** | Disable on non-participating interfaces | Restrict peers, authenticate where supported, apply route policies and control-plane protection |
| **DNS/DHCP/NTP/RADIUS/TACACS+** | Disable only unneeded server/client roles | Preserve necessary flows, enforce trusted servers and proper redundancy |

Some protocols like OSPF do not operate like typical TCP/UDP “open ports”; for instance, OSPF uses IP protocol number 89. Therefore, hardening cannot rely solely on TCP/UDP port scans and must **inventory features, interfaces, and control protocols**.

Before disabling web admin or changing management-plane ACLs, ensure an **alternative management path** (console/OOB or a tested SSH session) is ready. Saving configurations, commit/rollback, and command syntax vary by vendor; never copy commands blindly from one device to another. For HA devices, account for config sync, failover, and standby planes prior to deployment.

### Example Management Flow Design

~~~mermaid
flowchart LR
    U["User workstation"] -->|"TCP/443 application"| W["Web / API"]
    J["Jump host in management VLAN"] -->|"SSH/HTTPS admin"| N["Router / Switch / Firewall"]
    S["Monitoring system"] -->|"SNMPv3 per policy"| N
    U -.->|"Not permitted: Telnet, admin SSH"| N
    G["Internet"] -.->|"Not permitted: web admin"| N
~~~

This diagram illustrates the **intended policy**, not actual test results. Enforcement must be verified at firewalls/ACLs, management interfaces, and alternative paths like IPv6, VPNs, and cloud peering.

## 9. Firewalls, Segmentation, and Cloud Policies: Permitting Only Necessary Connections

Once you decide which services may run, translate the decisions into a **flow matrix**, for example:

| Source | Destination | Protocol/Port | Purpose | Decision |
|---|---|---|---|---|
| Internet | Reverse proxy | TCP/443 | Application access | Allow per design |
| Internet | Web/app server: TCP/22 | TCP/22 | Direct management | Deny |
| Jump host | Linux app server | TCP/22 | Authenticated management | Allow source-restricted |
| Reverse proxy | Application tier | TCP/8443 | Backend HTTPS | Allow |
| Application tier | Database tier | TCP/5432 | PostgreSQL | Allow from app sources |
| User VLAN | Database tier | TCP/5432 | Direct DB access | Deny |
| Monitoring subnet | Metrics endpoint | TCP/9090 | Metrics scraping | Allow if genuinely needed |
| User VLAN/Internet | Metrics endpoint | TCP/9090 | No valid need | Deny |

The matrix must cover both **inbound** and **outbound** flows, inter-subnet connections, and management traffic. With stateful firewalls, replies to permitted connections are normally handled by state tracking; do not open wide inbound ephemeral port ranges just because clients use ephemeral source ports. For stateless protocols or devices, specify return paths accurately according to the protocol and actual ACLs.

### Common Pitfalls in Cloud/Container Environments

- **Security groups/NSGs**: rules may attach to NICs, VMs, or workloads; verify inheritance and rule precedence. A narrow Allow rule does not secure access if a broader Allow rule exists elsewhere.
- **Load balancers / reverse proxies**: backend ports may not be public yet remain reachable from unexpected sources within the VPC/VNet; inspect backends as well.
- **Kubernetes Services/Ingress**: removing `containerPort` from a manifest does not stop the listening process. Deleting an Ingress may block external access while a Service/NodePort or hostNetwork remains exposed; verify the entire path.
- **Serverless/managed services**: not every listener can be disabled at the OS level; use the control plane, network policies, private connectivity, and product-specific IAM.
- **IPv6**: destination reachability may exist over IPv6 even when IPv4 policies are locked down. Inspect listeners, rules, and routes for both families.

## 10. Safe Change Process: Survey → Approve → Disable → Verify

~~~mermaid
flowchart TD
    A["Inventory sockets, services, rules, and active flows"] --> B["Identify role, owner, dependencies, and baseline"]
    B --> C{"Service still needed?"}
    C -->|"No"| D["Plan stop/disable/uninstall and control auto-start"]
    C -->|"Yes"| E{"Needs network access?"}
    E -->|"No"| F["Bind to loopback/local socket"]
    E -->|"Yes"| G["Restrict source, zone, identity, and protocol"]
    D --> H["Assess impact, backup config, prepare rollback"]
    F --> H
    G --> H
    H --> I["Apply change within approved scope"]
    I --> J["Test functionality + listeners + access from multiple zones"]
    J --> K{"Meets success criteria?"}
    K -->|"No"| L["Rollback to original state; investigate impact"]
    K -->|"Yes"| M["Record new baseline, monitor, and alert on drift"]
~~~

**Step 1 — Inventory.** Collect lists of services, IPv4/IPv6 listeners, TCP/UDP sockets, container port mappings, firewall rules, network devices, and application flows over a representative timeframe. Record owners and environments.

**Step 2 — Discover dependencies.** Consult system owners, review change history, flow logs, dependency maps, DR/backup scripts, scheduled jobs, and standby assets. Be especially careful with DNS, DHCP, VPN, NTP, PKI, AD, cluster heartbeats, orchestration, and monitoring channels.

**Step 3 — Select targets.** For redundant services, propose stop/disable/uninstall. For needed services that are overly exposed, propose bind-address constraints, firewalls/ACLs, management VLANs, IAM, TLS, and appropriate authentication.

**Step 4 — Prepare rollback.** Save pre-change configurations, console/OOB access details, original `StartType` or `is-enabled` states, original rules/ACLs, port mappings, system-specific restore commands, and rollback triggers.

**Step 5 — Deploy with controlled scope.** Test on staging or a canary node before broad rollout. For HA clusters, verify standby systems and failover; for routing devices, avoid cutting off your own management session.

**Step 6 — Verify across dimensions.** Check that the service actually stopped or rebound, ports are unreachable from unauthorized zones, and core services still pass health checks, authentication, backups, monitoring, and legitimate management paths.

**Step 7 — Post-change monitoring.** Watch deny logs, application errors, dependencies, latency, availability alerts, and listener reappearance. Automatically compare against the baseline and open change tickets if adjustments are needed.

### Pass Criteria and Rollback Conditions (Example)

| Condition | Pass When | Action If Failed |
|---|---|---|
| Redundant service | Not running and does not auto-start after reboot/rolling restart | Check socket activation, supervisor, policy automation; fix via change |
| Unneeded port | No listener remains, or unreachable from unauthorized zones per target | Check bind address, IPv6, firewall, proxy/NAT, container mappings |
| Primary service | API/DNS/VPN/routing/application passes defined functional tests | Rollback to saved state, investigate dependencies |
| Legitimate management | Jump host/OOB, SSH/HTTPS, AAA, and audit remain operational | Use OOB/console channel and rollback before losing control |
| Monitoring | Collectors receive data, logs still arrive, dashboards show no new errors | Check monitoring flows and adjust rules with proper scope |

## 11. Typical Scenarios and Decision-Making

### Scenario A — Telnet Open on a Network Device

A scan from the user VLAN detects TCP/23 on a switch. The system owner confirms only SSH over the management VLAN is used.

- **Conclusion:** Telnet server is a redundant feature; exposure from the user VLAN increases risk.
- **Action:** confirm SSH/OOB works, export/backup config, disable Telnet per device documentation, apply appropriate management ACLs, and test from both the user VLAN and management VLAN.
- **Caution:** never cut off management paths simultaneously before verifying alternative access.

### Scenario B — Database Listening on All Interfaces

PostgreSQL listens on `0.0.0.0:5432` and the security group allows access from the entire VPC. The application only needs connections from two servers in the application tier.

- **Conclusion:** The database **is still needed**, but its reachability scope exceeds what is permitted.
- **Action:** assess HA/replication, backups, monitoring, and DBA access; narrow the bind address if architecture permits, tighten firewall/security group rules, and enforce authentication to exact sources.
- **Verification:** connections from the two valid servers and replication/backups continue; all other sources are denied.

### Scenario C — Service Reopens After Reboot

Operations stops a debug service on Linux and confirms the port is closed. After a reboot, the service runs again and opens TCP/8080.

- **Possible causes:** unit still `enabled`, socket activation, container restart policy, config management, or deployment template restoring state.
- **Action:** inspect the actual launch mechanism, fix the authoritative configuration source, and verify via a controlled restart/redeploy.
- **Lesson:** temporarily closing a port does not equal durable hardening.

### Scenario D — Blocking SMB Breaks Administrative Workflows

A blanket deny TCP/445 rule is deployed across all servers. GPOs, file administration, backups, or internal tasks break.

- **Cause:** conflating “SMB is risky” with “SMB is never needed”.
- **Action:** rollback per saved change; identify sources/destinations requiring SMB, allow only valid pairs, and record owner-backed exceptions.
- **Lesson:** the goal is **least functionality and least access**, not minimizing port numbers at any cost.

### Scenario E — Metrics Endpoint on Cloud

An application exports Prometheus metrics on TCP/9090. The endpoint becomes public via a load balancer rule, even though only the monitoring subnet needs it.

- **Conclusion:** metrics functionality is useful; making the endpoint public is a scoping error.
- **Action:** restrict listener/ingress to the monitoring network or place behind an authenticated proxy; review related Services/Ingress/NodePorts or security groups.
- **Verification:** authorized collectors still scrape successfully; Internet and user VLANs cannot reach it.

### Scenario F — Wi-Fi Device Exposes Admin Page

An access point allows web admin from the same guest SSID. HTTP/HTTPS ports remain open even though policy mandates controller-only management.

- **Action:** verify provisioning and failover workflows, disable unnecessary local interfaces or restrict to the management VLAN, and check guest isolation, logging, and firmware.
- **Constraint:** some products require local services for recovery; maintain rescue paths according to device documentation.

## 12. Monitoring to Detect Reappearing Services or Ports

Hardening has lasting value only when **configuration drift** and deployments that inadvertently widen the attack surface are detected.

Signals to monitor:

- New listeners on `0.0.0.0` or `[::]`, especially on management or debug ports.
- Services switched from `disabled` to `enabled`; newly installed unapproved roles/packages.
- Firewalls/security groups gaining new Allow rules from `0.0.0.0/0` or `::/0`, unless explicitly designed to be public.
- New containers publishing host ports or new Ingress/NodePort entries appearing.
- IPs/ports allowed across segments drifting from baseline; management paths bypassing jump hosts.
- Disabled daemons reappearing after reboots, patches, automated config runs, or redeploys.

One way to structure comparison data is to store a normalized tuple:

~~~text
(asset_id, network_namespace, ip_family, protocol,
 local_address, local_port, process_or_service, exposed_zone,
 approved_clients, configuration_owner)
~~~

Run comparisons on a schedule or after major changes; link each difference to a change ticket, owner, and classification: **approved**, **needs verification**, or **out of baseline**. Do not automatically terminate every new listener before ruling out emergencies or essential services; prioritize alerts and approval workflows.

### Linking Monitoring and Defense in Depth

- **Firewalls/IDS/IPS:** detect connections to prohibited ports, east-west anomalies, and attempts to exploit legacy management services.
- **DNS and authentication:** identify new names/devices, anomalous admin logins, and service changes outside maintenance windows.
- **Network configuration:** detect changes to ACLs, VPN policies, NAT, port forwarding, public endpoints, and control-plane access.
- **CMDB/IaC/config management:** maintain the source of truth on which ports are permitted to exist and why.

## 13. Common Mistakes

| Mistake | Why It Is Dangerous | How to Fix |
|---|---|---|
| Blocking a port via firewall and assuming the service is gone | The daemon still exists and may be reached via another path or reopened | Stop/disable/uninstall if truly unneeded, then verify both firewall and listeners |
| Scanning only from the Internet | Misses VPNs, user VLANs, east-west traffic, IPv6, and cloud peering | Test intentionally from multiple zones |
| Ignoring UDP | DNS, NTP, SNMP, discovery, and many protocols use UDP | Collect sockets/flows and run protocol-appropriate checks |
| Removing every unrecognized port | Breaks AD, DNS, clusters, backups, monitoring | Identify owners and dependencies before changing |
| Assuming `disable` guarantees a service stays off | Socket activation, container restarts, or automation may re-enable it | Inspect activation mechanisms, test reboot/redeploy, and check baseline |
| Adding a narrow Allow rule while keeping a broad Allow rule | Broad access permissions may still remain active | Audit all applicable rules and verify from prohibited zones |
| Forgetting IPv6 or `0.0.0.0` | Listeners on other interfaces remain exposed | Check IPv4, IPv6, loopback, interfaces, and namespaces |
| Disabling SSH/HTTPS admin without OOB | Risks losing remote control of the device | Test alternative channels and use proper rollback/commit-confirm |
| Skipping checks after reboot/deploy | Hardening gets overwritten by stale configurations | Monitor drift and verify after change events |
| Treating `filtered` as `closed` | Confuses network filtering state with service state | Cross-check local listeners, firewalls, and test from proper vantage points |

## 14. Operational Checklist and Practice Questions

### Checklist

- [ ] Identified device role and service owner before intervening.
- [ ] Inventoried TCP/UDP, IPv4/IPv6, bind addresses, processes, and service/socket activation.
- [ ] Documented traffic baseline, change ticket, application dependencies, and critical operating schedules.
- [ ] Separated **unnecessary** services from services that are **needed but overly exposed**.
- [ ] Selected stop/disable/uninstall or narrowed binds/ACLs/firewalls appropriately.
- [ ] Verified alternative management channels and saved restoration state/configurations.
- [ ] Tested application functionality, authentication, DNS/VPN, monitoring, backups, and relevant failovers.
- [ ] Verified from the host and from permitted/prohibited network zones, including IPv6.
- [ ] Verified persistence across restarts/redeploys if within plan scope.
- [ ] Updated baseline and alerting mechanisms for port/service changes.

### Self-Check Questions

1. What is the difference between `ss` showing `0.0.0.0:8080`, a firewall blocking 8080 from the Internet, and completely disabling service 8080?
2. Why is a scan showing TCP/445 as `filtered` insufficient proof that the SMB server has been disabled?
3. A database requires TCP/5432 from exactly two application servers. Would you disable the service or restrict access, and how would you prove the outcome?
4. Why must you check systemd socket activation, container restart policies, and IaC after stopping a daemon?
5. When hardening switches/routers, what distinctions between the management plane and control plane require attention?
6. Does merely deleting `containerPort` from a Kubernetes manifest guarantee the port is no longer open? Why or why not?
7. Build a minimal flow matrix for a web frontend, application tier, database, and jump host; describe two block tests and two allow tests.

**Key takeaway:** “Disabling unnecessary services and ports” is an exercise in **identifying required functions and restricting access by role**. Acceptable hardening is achieved when redundant services no longer run, required services are exposed only to authorized parties, operational system behavior remains intact, and verifications are repeatable.
