# Separating the Management Plane from User Traffic

## 1. Objective of Separating the Management Network

Within the **Network Device and Service Hardening** chapter of the **SECURITY_NETWORK_SECURITY** module, a foundational requirement is separating device management traffic from user-facing traffic. This reduces the attack surface for switches, routers, firewalls, wireless controllers, VPN appliances, load balancers, and infrastructure services. This topic connects directly to network segmentation, firewall policy, connection authentication, IDS/IPS, intrusion monitoring, DNS protection, wireless networks, and secure network architecture across both on-premises and cloud environments.

The **management plane** comprises the interfaces, protocols, and services used to configure, monitor, check status, back up, and maintain systems. Examples include SSH, administrative HTTPS, SNMPv3, NETCONF, RESTCONF, gNMI, controller APIs, consoles, BMC/iLO/iDRAC access, and connections to AAA, logging, NTP, or backup systems.

**User traffic** is business or user-access traffic traversing devices toward applications, the Internet, servers, and services. Separation aims to limit who, from where, and over which protocols anyone can reach the management surface—even if a user workstation or network segment has been compromised.

After this lesson, learners can:

1. Distinguish the management plane, control plane, and data/forwarding plane.
2. Compare **out-of-band (OOB)** management, **segmented in-band** management using VLANs/VRFs, and management mixed with user traffic.
3. Design trust zones, addressing, routing paths, and least-privilege policies for management flows.
4. Apply bastions/jump hosts, management VPNs, MFA, AAA, PKI, role-based access control, and audit logging.
5. Harden management interfaces across switches, routers, firewalls, Wi-Fi systems, and cloud workloads.
6. Build a migration workflow with testable **allowed flows** and **must-deny flows**, plus an access recovery plan for misconfigurations.
7. Read logs and network evidence to detect unauthorized access to the management plane.

**Key point:** separating with VLANs, VRFs, or dedicated cabling addresses only part of the boundary. A complete control set requires controlled routing, firewalls/ACLs, identity authentication, monitoring, secure configuration, and change management.

## 2. Three Planes in a Network Device

A router or switch is typically described through three functional planes:

| Plane | Responsibility | Examples | Risk If Uncontrolled |
|---|---|---|---|
| **Data plane / forwarding plane** | Forwards traffic per forwarding tables and policy | Packet forwarding, frame switching, NAT/ACL execution, app traffic delivery | User flows might unexpectedly reach management services |
| **Control plane** | Builds and maintains network control state | Routing protocols like OSPF/BGP, ARP/ND, STP, and certain heartbeats | Malformed packets can impact CPU, routing adjacencies, or network stability |
| **Management plane** | Operates, configures, monitors, and administers state | SSH/HTTPS/API, SNMP, telemetry, device config, AAA | Management takeover, ACL/routing tampering, config theft, or disabled monitoring |

These planes are **functional concepts**, not necessarily three separate CPUs or hardware units. A device may forward packets via ASICs while processing SSH, BGP, and logs on the same control CPU. Thus, separating management access paths does not remove the need for **control-plane policing (CoPP/CPPr)**, connection rate limits, and CPU protection.

~~~mermaid
flowchart TB
    U["Users / Applications"] --> D["Data plane<br/>traffic forwarding"]
    P["Neighboring routing devices"] --> C["Control plane<br/>routing, adjacency"]
    A["Administrators / Automation"] --> M["Management plane<br/>SSH, HTTPS, API, SNMP"]
    M -. "configuration and state" .-> D
    C -. "routing information" .-> D
~~~

Example: a user browsing a website through a firewall is **user traffic**. An administrator using SSH to modify a firewall rule is **management traffic**. Two flows sharing the same WAN link do not imply they should share access rights or routing paths to the firewall's management address.

## 3. Why Separate the Management Plane?

### 3.1. Common Attack Paths

- A compromised user workstation on a user VLAN connects directly to switch, router, or firewall admin pages.
- Telnet, unencrypted HTTP, SNMPv1/v2c, or overly broad management APIs are exposed on interfaces serving many clients.
- Network devices share passwords or high-privilege accounts, allowing credential theft to enable widespread configuration changes.
- Management access occurs over the Internet or a general-purpose user VPN without source allowlists.
- Guest Wi-Fi or IoT networks can route to subnets hosting device management interfaces.
- An ACL filters only IPv4 while overlooking IPv6; or protects only the primary management interface while another SVI/loopback still accepts admin services.
- Routing between VRFs suffers an unintended **route leak**, overly broad NAT/firewall policy, or dynamic routing mistakenly advertising management subnets.
- In the cloud, security groups or public IPs expose virtual appliance management APIs externally.

The threat extends beyond successful login. Merely reaching the management surface allows an attacker to test credentials, fingerprint service versions, exhaust connection resources, or probe for misconfigurations. If administrators use daily-driver workstations to connect directly to critical gear, browsers, email, and local software on those machines introduce extra pathways to privileged credentials.

### 3.2. Verifiable Objectives

A well-separated design must answer:

1. **Who may administer?** Individual identities, roles, approvals, source devices, and MFA methods.
2. **From where?** Management VPN or hardened jump host; not the entire office LAN.
3. **To which devices?** Specific management IP ranges and corresponding privilege tiers.
4. **Over which services?** Only SSH, HTTPS/API, SNMPv3, or genuinely needed management tools.
5. **Along which path?** Defined OOB, management VLAN, VRF, firewalls, and return paths.
6. **How is it audited?** AAA command accounting, logs, SIEM, and session recording where appropriate.
7. **How is access recovered?** Console/OOB, protected emergency accounts, and approved rollbacks.

The measure of effectiveness is not “created VLAN 90”, but that **unauthorized users cannot touch management services**, while legitimate administrators connect through controlled, logged paths.

## 4. Separation Architectures and Assurance Levels

### 4.1. Out-of-Band (OOB) Management

**OOB management** uses administrative connectivity separated from production traffic paths, typically via dedicated management ports, OOB switches, console servers, and an isolated remote access link if required.

~~~mermaid
flowchart LR
    ADMIN["Admin VPN + MFA"] --> BASTION["Bastion / PAM"]
    BASTION --> OOBFW["Management Firewall"]
    OOBFW --> OOBSW["Dedicated OOB switch"]
    OOBSW --> MG1["mgmt0: Router"]
    OOBSW --> MG2["mgmt0: Firewall"]
    OOBSW --> MG3["Console server"]
    USERS["User VLAN"] --> PROD["Production switch / router"]
    PROD --> APPS["Applications / Internet"]
~~~

**Pros:** devices remain manageable even when production forwarding/routing fails; reduces reliance on user VLANs and production routes. **Limits:** OOB is still a network requiring firewalls, AAA, logging, and security updates. If OOB and production share uplinks, power, firewalls, or WAN links, document those remaining dependencies. “Having an mgmt0 port” does not automatically prove OOB independence.

**Best suited for:** core infrastructure, edge firewalls, core routers, critical switches, hypervisors, and environments requiring recovery during production network outages.

### 4.2. In-Band Management via Dedicated VLAN

A **Management VLAN** separates broadcast domains from user VLANs on the same switching infrastructure. Management addresses can be placed on an SVI or logical interface if supported by the device.

**Pros:** convenient deployment with minimal extra hardware. **Limits:** if a router or L3 switch freely routes between the two subnets, users can still reach the management IP. VLAN separation **is not an L3 control policy**. Proper ACLs/firewalls and trunk/port lockdown are still needed.

**Best suited for:** small networks, labs, access layers, or systems without dedicated management ports. Never treat a VLAN as the sole security boundary.

### 4.3. Dedicated Management VRF / Routing Instance

**VRF (Virtual Routing and Forwarding)** creates an isolated routing table on the device. A management interface placed in the management VRF uses that VRF's routes when handling matching traffic, provided the device OS genuinely supports VRF-aware service binding.

**Pros:** reduces risk of user routes leading directly into management subnets; enables cleaner complex in-band architectures. **Limits:** VRFs share physical hardware and usually share control/management CPUs. Errors in route leaking, firewall policies, tunnels, NAT, or service bindings can still open paths from user networks.

When deploying VRFs, verify all of the following:

- Which VRF the management interface actually belongs to.
- Where the management VRF's default route points.
- Which interfaces SSH/HTTPS/SNMP/API listen on and whether VRF selection is supported.
- Which **source interface/VRF** DNS, NTP, syslog, AAA, backup, and automation use.
- Whether any route leaking exists between `MGMT` and `PROD`, and which firewall rules allow traversal.
- Whether return traffic from shared services or jump hosts has valid reverse routes.

### 4.4. Comparing the Three Options

| Criterion | Independent OOB | Management VLAN | Management VRF |
|---|---|---|---|
| Primary isolation | Separate cabling/ports/management infrastructure | Separate broadcast domain | Separate L3 routing table/path |
| Operability when production routing fails | Usually high if dependencies are truly independent | Usually low if sharing production paths | Depends on physical hardware and routing |
| Misconfiguration risks | Shared OOB uplink, ACL, AAA, shared infra | Trunks, inter-VLAN ACLs, SVIs | Route leaks, service binding, NAT, return paths |
| Operational cost | Higher due to extra gear/links | Lower | Medium, requires L3 operational skill |
| Recommended additions | Bastion, MFA, ACLs, logs, console | L3 firewall/ACL, bastion, logs | Firewall at VRF boundary, bastion, logs |

These can be **combined**: use OOB for critical infrastructure, and management VRFs/VLANs for access devices. Select designs based on criticality, fault isolation requirements, and existing constraints.

## 5. Lab Model: User VLAN, Bastion, and Management VRF

All addresses below are **private lab addresses**, not a real organization's configuration.

| Zone | Subnet/Address | Role |
|---|---|---|
| USER | `10.20.10.0/24` | Workstations and business traffic |
| ADMIN-VPN | `10.20.50.0/24` | Authenticated management VPN sessions |
| ADMIN-SERVICES | `10.20.91.0/24` | Bastion `10.20.91.10` |
| MANAGEMENT | `10.20.90.0/24` | Management VRF `MGMT` |
| MGMT-SERVICES | `10.20.92.0/24` | AAA, logs, NTP, DNS, monitoring |
| MANAGEMENT gateway | `10.20.90.1` | Management zone firewall/gateway |
| Switch management | `10.20.90.11` | Switch SSH/HTTPS management |
| Router management | `10.20.90.21` | Router SSH/telemetry management |
| Wi-Fi controller management | `10.20.90.31` | Controller HTTPS/API |

~~~mermaid
flowchart LR
    U["USER VLAN<br/>10.20.10.0/24"] --> F["Firewall / L3 policy"]
    V["ADMIN VPN<br/>10.20.50.0/24<br/>MFA"] --> B["Bastion<br/>10.20.91.10"]
    B --> F
    S["Management services<br/>10.20.92.0/24"] --> F
    F --> G["MGMT VRF / VLAN<br/>10.20.90.0/24"]
    G --> SW["Switch mgmt<br/>.11"]
    G --> RT["Router mgmt<br/>.21"]
    G --> WC["WLAN controller<br/>.31"]
    U --> APP["User applications"]
~~~

Links in the diagram represent **physical/logical reachability potential**, not that all flows are permitted. The firewall must enforce explicit policies before traffic crosses boundaries. The bastion is an authorized entry point from the management VPN, not an open proxy for the whole network.

This design models **partitioned in-band management**, because subnets may still share switches and uplinks. If access is required during production outages, add OOB switches, console servers, and an independent remote access link.

### 5.1. Trust Zone Table

| Zone | Trust Level and Privileges | What Must Not Be Assumed |
|---|---|---|
| USER | Access only approved business services | Must not reach management SSH, HTTPS, SNMP, or APIs |
| Guest Wi-Fi / IoT | Restricted to Internet or dedicated apps | Must not route into the management network |
| ADMIN-VPN | Only sessions with identity, MFA, and compliant device posture | Does not automatically grant direct access to all management IPs |
| Bastion | Audited and role-restricted management entry point | Does not automatically permit all ports/devices |
| MANAGEMENT | Management addresses and services of network devices | Not a transit network for user traffic |
| MGMT-SERVICES | AAA, DNS, NTP, syslog, monitoring, backup | Does not automatically hold privileged login rights on devices |

In large networks, divide **management zones by criticality**: firewall/core, access switches, Wi-Fi, virtualization, BMC, cloud control. Lumping every management interface into one flat subnet can create an overly wide lateral-movement radius.

## 6. Least-Privilege Access Matrix

Enforce **default deny** between USER and MANAGEMENT; create rules specifying exact source, destination, protocol, direction, and purpose. The table below is an **educational example**; actual ports depend on products and service configurations.

| Source | Destination | Protocol/Port | Decision | Rationale |
|---|---|---|---|---|
| USER `10.20.10.0/24` | MGMT `10.20.90.0/24` | Any service | **DENY** | Users do not administer devices |
| Guest/IoT | MGMT | Any service | **DENY** | No trust relationship |
| Approved ADMIN-VPN users | Bastion `10.20.91.10` | HTTPS/TCP 443 or approved bastion admin protocol | **ALLOW with MFA** | Identity-verified access |
| Bastion `10.20.91.10/32` | Specific MGMT IPs | SSH/TCP 22 | **Conditional ALLOW** | CLI management via control point |
| Bastion `10.20.91.10/32` | Devices needing Web UI | HTTPS/TCP 443 | **Conditional ALLOW** | Only devices requiring Web UI |
| Monitoring `10.20.92.10/32` | MGMT devices | SNMPv3/UDP 161 | **Restricted ALLOW** | Monitoring with read-scoped privileges |
| MGMT devices | AAA `10.20.92.11/32` | TACACS+/TCP 49 if used | **ALLOW** | Authentication/authorization/command accounting |
| MGMT devices | Syslog `10.20.92.12/32` | Syslog over TLS/TCP 6514 if supported | **ALLOW** | Transport-protected log shipping |
| MGMT devices | NTP `10.20.92.13/32` | NTP/UDP 123 | **ALLOW** | Time sync for auditing |
| MGMT devices | DNS `10.20.92.15/32` | DNS/UDP,TCP 53 if needed | **ALLOW** | Resolve internal/approved targets |
| Backup `10.20.92.14/32` | Managed MGMT IPs | SSH or dedicated API | **ALLOW per service account** | Audited configuration backups |
| MGMT | Direct Internet | Any service | **Default DENY** | Updates should use approved proxy/repository |

**Connection direction matters:** SNMP polling usually originates from monitoring to devices, whereas syslog is typically pushed from devices to collectors. SNMP traps may require the reverse direction (UDP 162); gNMI/streaming telemetry can be device-initiated or collector-initiated depending on the system. Only open protocols actually deployed.

Reply packets for valid sessions are normally permitted by stateful firewalls via `ESTABLISHED,RELATED`; stateless firewalls require explicit return-path rules. Blocking user traffic to MGMT does not replace admin RBAC once access is established.

## 7. Protecting Management Access Paths

### 7.1. Management VPN and Jump Host

An ideal login flow might look like:

~~~mermaid
sequenceDiagram
    participant A as Admin
    participant I as VPN / IdP
    participant B as Bastion / PAM
    participant F as MGMT Firewall
    participant D as Network Device
    participant L as AAA / Audit
    A->>I: Authenticate + MFA
    I-->>A: Policy-compliant admin VPN session
    A->>B: Access bastion with personal identity
    B->>L: Check role and record audit
    B->>F: SSH/HTTPS to permitted device
    F->>D: Forward only on specific allow rule
    D->>L: Authentication, authorization, accounting
    D-->>A: Session output via bastion
~~~

Required controls:

- Administrators use **individual accounts**, MFA at VPN/bastion, and formal provisioning/revocation workflows.
- The bastion is hardened, patched, and monitored; only necessary targets and protocols are allowed onward.
- Operational privileges are granted by role and time window; prefer least-privilege service accounts for monitoring, backups, and automation.
- If using privileged access management (PAM), consider just-in-time elevation, key management, and session recording per data policies.
- Encrypt SSH/TLS sessions; verify host keys and CA certificates. Avoid bypassing host-key or TLS checks in daily operations.
- Maintain emergency procedures when VPN, IdP, or bastion fails: console/OOB and **break-glass** accounts stored, monitored, and controlled independently.

MFA at the bastion adds protection but **does not automatically authorize every downstream device**. Target devices must still authenticate and authorize commands via AAA or equivalent mechanisms.

### 7.2. AAA, RBAC, and Logging

- **Authentication:** verify identity via TACACS+, RADIUS, SSH keys, certificates, or device-supported methods.
- **Authorization:** define which users may read configs, edit interfaces, alter firewall policies, or only view telemetry.
- **Accounting:** log timestamps, login outcomes, executed commands/changes, identities, and source addresses.

TACACS+ is commonly used for device management when granular command authorization and accounting are needed; RADIUS is widespread for network access and can also support device administration depending on vendor capabilities. Choose solutions with **appropriate transport encryption, strong shared secrets, role separation, and logging**, rather than assuming every vendor implements the same feature set.

When AAA is unreachable, devices may need an emergency local account. That account must have strong credentials, defined privileges and usage conditions, vault storage, periodic verification, and post-use review. Never use one permanent shared admin account for all technicians.

## 8. Hardening Management Services and Interfaces

### 8.1. Priority Services to Control

| Service | Recommended Configuration | What to Verify |
|---|---|---|
| SSH | Enable secure version, vendor-supported modern keys/ciphers, timeouts, and retry limits | Listens only on management interface/VRF; ACL permits bastion only |
| HTTPS / Web UI | Disable plaintext HTTP, enforce valid TLS/certificates, RBAC, and timeouts | No Web UI exposed on user-facing IPs |
| SNMP | Prefer SNMPv3 with authentication + privacy, restrict views and polling sources | No default/v1/v2c communities outside approved exceptions |
| NETCONF / RESTCONF / gNMI | Enable only when needed; use SSH/TLS and clear machine identities | APIs not public or open to user networks |
| Legacy Telnet / HTTP | Disable unless an approved exception requires it | Probes from user VLAN and admin subnet detect no legacy services |
| Console / BMC | Place on OOB or dedicated ACL-protected admin zone; audit high privileges | iLO/iDRAC/console servers not exposed to the Internet |
| Syslog / telemetry | Bind management source if supported; ship to approved collectors | Accurate timestamps; login and config logs present |
| Backup / firmware management | Scoped service accounts, protected repositories, integrity checks, maintenance windows | Avoid granting direct Internet access to every device |

Inspect **all listening interfaces** on the device. Some products expose SSH/HTTPS on multiple SVIs, loopbacks, or data-plane interfaces even when `mgmt0` exists. Bind services to the management interface where supported; otherwise, apply ACLs filtering traffic **destined to the device's control/management CPU** on relevant interfaces alongside perimeter firewalls.

### 8.2. IPv6 Is Part of the Policy

If IPv6 is enabled on the device, inspect:

- IPv6 link-local and global addresses on both management and production interfaces.
- Whether management services listen on `::` (all IPv6 addresses).
- Whether IPv6 firewall/ACL policies and IPv6 routes/VRFs match IPv4 controls.
- Whether IPv6 neighbor discovery, router advertisements, and internal management paths are unintentionally exposed.

A device blocking SSH via an IPv4 ACL while still accepting SSH over IPv6 has **incomplete separation**. Do not mechanically disable IPv6 if the organization uses it; configure equivalent security controls instead.

### 8.3. Preventing Management Access from Data-Plane Interfaces

Combine three control layers:

1. **Service binding:** bind management services exclusively to the management interface/VRF if the OS supports it.
2. **Network admission:** firewalls or ACLs permit only bastion/monitoring addresses to exact destination ports.
3. **Identity and authorization:** AAA/RBAC restricts individual actions after connection.

On some devices, traffic addressed to the device's own IP enters the CPU via a **local input** path, bypassing standard forwarding rules. Therefore, inter-subnet ACLs alone are insufficient; check management access classes, control-plane ACLs/host-inbound policies, or vendor equivalents. **CoPP** rate-limits CPU-bound traffic, but does not replace an allowlist of authorized management sources.

## 9. Safe Migration Workflow from a Shared Management Network

Establishing boundaries before altering production is critical: changing SSH, VRFs, or default routes can drop your active management session.

### Step 1 — Inventory the Management Surface

Build a per-device table listing: name/serial, location, owner, software, current management IP, dedicated mgmt ports/interfaces, SSH/HTTPS/SNMP/API services, AAA, console/OOB, access paths, logging, and backup config. Flag devices whose management IPs sit on user VLANs or WANs.

### Step 2 — Design and Review Dependencies

Map the path from admin VPN → bastion → firewall → management interface; map the return path separately. List AAA, DNS, NTP, syslog, monitoring, backups, firmware repositories, controllers, and automation. Verify whether the device supports **management VRFs**, VRF-aware routing, and VRF-scoped service bindings.

### Step 3 — Prepare Recovery Access

- Confirm console/OOB actually works, has been tested, and has an operator available.
- Back up running and startup configurations; verify restoration capability.
- Schedule a maintenance window, obtain approvals, and coordinate with NOC and service owners.
- Define automatic rollback triggers or console intervention procedures if sessions drop.
- Test a secondary account/login path over the new management network before removing the old one.

### Step 4 — Build the Management Network and Policy Rules

Create the management VLAN/VRF or OOB link, management addressing, planned static/default routes, and firewall zones. Apply default deny from user zones. Permit flows to required infrastructure services per the **access matrix**.

### Step 5 — Migrate Services and Authentication

Bind SSH/HTTPS/API/SNMP to the management interface where supported; configure AAA, logging, source-interfaces, and VRFs for DNS/NTP/syslog/telemetry/backups. Test login from the bastion using both least-privilege and approved admin accounts. Do not remove the old management IP until the new path is verified per the change plan.

### Step 6 — Lock Down Legacy Paths and Run Negative Tests

Disable unneeded services on user-facing interfaces; update local input ACLs and firewalls. From the **USER VLAN** and unauthorized zones, test connections to management ports within approved test scope; they must fail per policy. Test both IPv4 and IPv6 where present.

### Step 7 — Monitor and Close the Change

Observe DENY/ALLOW logs, AAA logins, impact on SNMP/telemetry monitoring, NTP, syslog, automation, business applications, and CPU health. Record before/after evidence, owner sign-off, and change closure.

## 10. Pseudoconfig: Expressing Policy Vendor-Neutrally

The block below is **pseudocode illustrating configuration intent**, not syntax to paste directly into Cisco, Junos, FortiOS, RouterOS, or any specific NOS. Always consult device documentation and test in a lab.

~~~yaml
device: sw-access-01
management:
  interface: mgmt0
  vrf: MGMT
  address: 10.20.90.11/24
  gateway_in_mgmt_vrf: 10.20.90.1
  services:
    ssh:
      enabled: true
      bind: mgmt0
      allowed_sources:
        - 10.20.91.10/32
      authentication: aaa_and_approved_ssh_keys
    https:
      enabled: false  # enable only if Web UI is genuinely required
    telnet:
      enabled: false
    http:
      enabled: false
    snmp:
      version: v3
      allowed_sources:
        - 10.20.92.10/32
      access: read_only
  dependencies:
    aaa_server: 10.20.92.11
    syslog_server: 10.20.92.12
    ntp_server: 10.20.92.13
    dns_server: 10.20.92.15
  emergency_access:
    via_console: true
    local_break_glass: controlled_vault
~~~

**Verification point:** if the device cannot bind SSH solely to `mgmt0`, apply a local input ACL so data-plane sources cannot reach SSH. If SNMP polling uses an IP other than `10.20.92.10`, update both the device ACL and firewall rules.

Logical boundary firewall rule example:

~~~text
POLICY MGMT-SEGMENT
  DENY  USER                -> MANAGEMENT          any
  DENY  GUEST / IOT         -> MANAGEMENT          any
  ALLOW AUTHORIZED-ADMINVPN -> BASTION             tcp/443
  ALLOW BASTION             -> SW-ACCESS-01        tcp/22
  ALLOW BASTION             -> ROUTER-MGMT         tcp/22
  ALLOW MONITORING          -> MGMT-DEVICES        udp/161
  ALLOW MGMT-DEVICES        -> AAA                 tcp/49
  ALLOW MGMT-DEVICES        -> SYSLOG              tcp/6514
  ALLOW MGMT-DEVICES        -> NTP                 udp/123
  ALLOW MGMT-DEVICES        -> MGMT-DNS            udp/53,tcp/53
  DENY  MANAGEMENT          -> INTERNET           any
  DENY  ANY                 -> MANAGEMENT          any
  LOG   deny events at boundary, with rate limit
~~~

This is a **target matrix**: on real firewalls, account for rule ordering, zones, post-NAT addresses, security policies, session tracking, IPv6, return traffic, and logging limits. Never translate pseudocode into production commands without verifying syntax, scope, change control, and rollback mechanisms.

### 10.1. Source-Interface and Return Paths

A device might accept inbound SSH via the management VRF yet send outbound syslog or TACACS+ via the production routing table because the service's source VRF was not set. Result: admin login succeeds while AAA times out, logs drop, or reply packets take the wrong path.

For each service, check simultaneously:

- Source IP and VRF when the device **initiates** sessions to servers.
- Forward and return routes for clients, bastions, AAA, DNS, NTP, and collectors.
- Bidirectional ACLs/firewalls, session state, and NAT.
- DNS resolution and timezone/NTP; DNS failure can prevent resolving AAA/syslog hostnames.
- Behavior when an uplink or an AAA server fails.

In an OOB model, if `mgmt0` uses dedicated cabling, **do not** assume device data-plane/routing will automatically fail over traffic onto OOB during an uplink outage. Failover behavior depends on design and hardware/OS support.

## 11. Connectivity Testing and Proving Separation

### 11.1. Positive Tests and Negative Tests

The test suite must confirm both that permitted paths **work** and prohibited paths **are actually blocked**.

| ID | Source → Destination | Expected | Evidence |
|---|---|---|---|
| T01 | Authorized admin via VPN → bastion | MFA and role grant succeed | IdP/VPN logs, bastion audit |
| T02 | Bastion → switch `10.20.90.11:22` | SSH succeeds with right role | Firewall ALLOW, AAA log, SSH session |
| T03 | USER `10.20.10.25` → `10.20.90.11:22` | Connection denied/blocked per policy | Firewall DENY or ACL counter |
| T04 | USER → `10.20.90.11:443` | No Web UI accessible | Local input ACL and connection test |
| T05 | Guest Wi-Fi/IoT → MGMT subnet | No access to management services | Zone policy and logs |
| T06 | Monitoring `10.20.92.10` → SNMPv3 | Polls right device with right scope | Monitoring dashboard and audit |
| T07 | Device → AAA/syslog/NTP | Normal comms over management VRF | AAA auth, log receipt, NTP offset |
| T08 | USER → valid app network | Still operational | Business health checks |
| T09 | Under-privileged admin → config change | Denied and audited | AAA authorization/accounting |
| T10 | Access from unauthorized net via IPv6 | Blocked equivalently to IPv4 | IPv6 ACL/firewall logs |
| T11 | Lab rollback/console procedure | Admin access successfully recovered | Recovery test record |

**Do not treat ping failure as sufficient proof**. ICMP may be blocked while SSH/HTTPS remains open. Conversely, ping may be allowed for diagnostics while management ports remain protected.

### 11.2. Passive Checks and Limited Lab Connectivity Tests

On a Linux machine in the target test zone:

~~~bash
# Check which path the OS selects toward the management IP
ip route get 10.20.90.11

# View addresses and routes on the test machine
ip -brief address
ip route show

# Probe only a single authorized lab test port
nc -vz -w 3 10.20.90.11 22
~~~

On Windows PowerShell:

~~~powershell
Test-NetConnection -ComputerName 10.20.90.11 -Port 22
Get-NetRoute -AddressFamily IPv4
~~~

Result **T03** from the USER VLAN should show connection failure corroborated by firewall/ACL policy logs. Seeing a route on the source host **does not prove** traffic is allowed through to the destination; corroborate with boundary enforcement state.

If SSH login succeeds from the bastion, verify host keys, identity, and account privileges per operational workflow. Perform configuration changes only within approved maintenance windows.

### 11.3. Testing the Actual Path

A path from the bastion to a management IP must satisfy:

1. Traverses the intended management zone interface/gateway.
2. Does not bypass the firewall via a shortcut route, bridge, NAT, or misconfigured trunk.
3. Has a valid return path without falling back to the production VRF.
4. No other device interface exposes the same service to USER/WAN zones.
5. Functions during planned VLAN/VRF/route failover; loss of redundancy raises alerts.

When monitoring with flow logs, distinguish **DENY flows** from successful sessions; packet and byte counts in metadata do not prove an SSH session authenticated.

## 12. Common Design Errors

| Error | Consequence | How to Verify and Fix |
|---|---|---|
| Management VLAN exists but routes any-any | User traffic reaches SSH/Web UI directly | Check inter-VLAN ACLs/firewalls, run negative tests |
| Management VRF has broad route leaks | User networks can still route into MGMT | Audit VRF route tables, import/export route-targets, policies |
| Missing local input ACL | Device accepts SSH on data-interface IPs | Verify service binding and CPU-bound ACLs |
| Filtering only IPv4 | IPv6 leaves management open | Check listening sockets, IPv6 rules, and test |
| Bastion can reach entire subnet on all ports | If bastion is compromised, impact is hard to contain | Restrict per host, port, admin group, and RBAC |
| AAA routes only over production | When switching VRFs, admins cannot log in | Test source VRF, DNS, and return path prior to cutover |
| Syslog/NTP/SNMP blocked post-change | Loss of visibility and skewed forensic timestamps | Test all dependencies and alert pipelines |
| OOB shares a single risky production uplink | Production outage takes down OOB too | Audit physical links, uplinks, power, and DR tests |
| Management IPs remain exposed on WAN | Scanned, brute-forced, services leaked | Audit all interfaces/listeners and edge firewalls |
| Default SNMPv2c kept active | Community exposed or overly privileged | Switch to SNMPv3 authPriv, allowlist sources, read-only |
| Legacy management path removed too early | Lockout requiring onsite recovery | Keep console/OOB, second test session, and rollback ready |
| NAT hides management source IPs | Audits cannot attribute who connected | Preserve identity at bastion/VPN, log NAT mappings |
| Too many firewall exceptions | Slowly reverts toward any-any access | Enforce owners/expirations, periodic reviews, regression tests |

A useful design check is to pick any random device and ask: **what paths reach its management IP, who can use each path, what privileges do they hold, and what evidence proves all other paths are blocked?**

## 13. Coordinating with Security Monitoring and Incident Response

Separating the management plane creates clearer boundaries for monitoring, yet reliable telemetry is needed to detect unauthorized access.

### 13.1. Log Sources and Alerts

| Source | Events to Monitor | Investigative Value |
|---|---|---|
| VPN/IdP | Failed logins, MFA anomalies, unusual geo/device sources, new grants | Identifies who initiated management sessions |
| Bastion/PAM | Session opens, target devices, durations, approved commands, session closes | Traces privileged access paths |
| Device AAA | Logins, command authorization, privilege changes, break-glass use | Verifies actions on the device |
| Firewall/ACL | USER → MGMT DENY hits, new sources, port-scan spikes | Detects access attempts from unauthorized zones |
| Switch/NAC | Changes to VLANs, trunks, switchports, 802.1X mappings | Uncovers unintended segmentation alterations |
| Routing/VRF | Route leaks, default route changes, dynamic routing adjacencies | Detects unintended management paths |
| Device config audit | Changes to SSH, SNMP, API, ACL, AAA, or firmware | Detects hardening degradation |
| Syslog/telemetry pipeline | Devices going silent, rising latency, collector errors | Distinguishes “no events” from lost visibility |

**Example high-value alert:** “An IP from USER VLAN triggered 30 blocked connections to `10.20.90.11:22` within 2 minutes while the device also recorded an ACL change.” This does not prove a breach, but warrants immediate inspection of firewalls, source endpoint, configuration logs, and the actor behind the change.

### 13.2. Process When Detecting a Shortcut into MGMT

1. Confirm the sensor/ACL reported a real event; capture timestamps and source/destination IPs.
2. Check DHCP/NAC/VPN/NAT to identify the asset and user at that timestamp.
3. Inspect recent firewall, route, VRF, and device service changes around the event time.
4. Assess whether a management session was established or merely denied.
5. Restrict the violating path using an approved narrow rule; preserve evidence and keep valid admin access working.
6. Identify the root cause—misconfiguration or abused account—remediate, and re-verify with T01–T11.
7. Add regression tests, an owner, and a remediation deadline for the root cause.

For every finding, separate **fact**, **hypothesis**, and **unknown**. For instance, “Firewall logged DENY on an SSH attempt” is a fact; “the source host is compromised” is a hypothesis requiring endpoint/EDR evidence.

## 14. Special Cases: Wi-Fi, VPN, Cloud, and Controllers

### 14.1. Wi-Fi and Controllers

Access points handle user SSID traffic while AP and controller management needs a separate network. Distinguish **client SSIDs/VLANs** from the **AP management VLAN** and controller CAPWAP/control paths per design. Guest SSIDs must never reach AP/controller admin pages. Verify trunk native VLANs, tagging, DHCP, NAC, and controller–AP traffic; mistakes can disconnect APs from their controller.

### 14.2. VPN Appliances and Remote Access

User VPNs may terminate on the same firewall as admin VPNs. Separate them via authentication policies, user groups, IP pools, routes/policies, and security zones. Grant bastion access only to **admin groups**, after MFA and device posture checks if applicable. Never allow all VPN sessions direct access to firewall management interfaces.

### 14.3. Cloud Networks and Virtual Appliances

In the cloud, management-plane separation can use dedicated VPCs/VNets or subnets, route tables, security groups/NSGs, network firewalls, private endpoints, and identity policies. For network virtual appliances, inspect both management NICs and data NICs, security groups attached to each interface, public IPs, route tables, and whether the appliance exposes admin services on data interfaces.

The **cloud provider control plane** (APIs managing cloud resources) differs from the management plane of a network appliance inside a workload. Protecting the cloud control plane also requires IAM, MFA, API auditing, and organizational policies. Creating a dedicated management subnet for an appliance does not automatically lock down permissions to modify cloud routes or security groups.

### 14.4. Shared Infrastructure and Automation

Automation platforms, configuration management, backups, and observability may need cross-zone connectivity. Give each system its own machine identity/service account, least privilege, logging, and key rotation. Do not grant every tool SSH admin access across entire subnets. If a firmware update repository is needed, use a controlled path rather than opening unrestricted Internet access from the management zone.

## 15. Configuration Changes, Rollback, and Recoverability

### 15.1. Minimum Change Record

Every change separating the management plane should document:

- **Change ID**, schedule, approvers, device scope, and business dependencies.
- Before/after diagrams: management IPs, interfaces, VLANs/VRFs, firewall zones, and routes.
- Permitted and denied traffic matrix, covering IPv4/IPv6.
- Config backups, recovery method, and console/OOB verification.
- Exact vendor/version deployment commands and execution sequence.
- Test suite T01–T11, test sources, expected results, and evidence.
- Rollback conditions: lost admin access, AAA/SNMP/syslog failure, or business impact exceeding thresholds.
- Execution outcome, any exceptions, follow-up owner, and review date.

### 15.2. Sample Rollback Scenario

**Scenario:** after placing the management interface into VRF `MGMT`, operations loses SSH to the switch because the VRF default route lacks a path back to the bastion.

Handling workflow:

1. Freeze the change scope, notify the Incident/Change Commander, and trigger the rollback milestone.
2. Use the previously tested console/OOB session to inspect the `MGMT` table, routes, gateway, and SSH bindings.
3. Restore the intended routes/policies or revert the changed configuration per the approved plan.
4. Verify bastion access, AAA logs, NTP/syslog, and negative tests from USER.
5. Document the root cause and diagnostics, and update the playbook before retrying.

In this situation, **do not temporarily open SSH from the entire user network** just to bypass a lockout. The fix must preserve the intended boundaries while relying on console/OOB recovery paths.

## 16. Lab Exercise: Designing Separation for a Small Office

### 16.1. Prompt

An office has:

- 120 laptops on `10.20.10.0/24` and 40 IoT devices on `10.20.30.0/24`.
- Two access switches, one edge router, and one wireless controller.
- Management addresses currently share the user VLAN; SSH and HTTPS are reachable from any laptop.
- A user VPN exists, but there is no admin VPN group or bastion.
- Monitoring and syslog must continue collecting from devices after network separation.

Design a target model using `10.20.90.0/24` for devices, bastion `10.20.91.10`, and management services `10.20.92.0/24`. Deliverables: network diagram, firewall matrix, list of services to bind, authentication plan, log sources, test scenarios, and rollback plan.

### 16.2. Solution Hints

1. Use OOB if dedicated infrastructure/ports exist for critical routers or firewalls. For access switches, use a management VLAN and VRF if supported, paired with L3 policies.
2. Separate the admin VPN group from the user VPN, requiring MFA and traversing the bastion.
3. Allow the bastion to management IPs via SSH/HTTPS per host and role; allow SNMPv3, syslog/NTP/AAA in exact directions.
4. Configure local input ACLs; disable Telnet, plaintext HTTP, and legacy SNMP unless an exception exists.
5. Check DHCP/NAC and trunks so IoT devices cannot enter the management VLAN.
6. Prove laptops/IoT cannot SSH/HTTPS to devices; confirm backups, syslog, SNMP, NTP, and AAA continue working.
7. Set rollback criteria and verify console/OOB before removing legacy management IPs.

### 16.3. Sample 100-Point Rubric

| Criterion | Max Points | Evidence |
|---|---:|---|
| Plane distinction, separation method choice | 15 | Diagram and rationale for OOB/VLAN/VRF |
| Zoning and routing | 20 | Addressing, VRF/VLAN, forward/return routes, no route leaks |
| Least-privilege policy | 20 | Source/destination/port matrix and default deny |
| Identity and service hardening | 15 | VPN/MFA, bastion, AAA/RBAC, SSH/HTTPS/SNMPv3 |
| Testing and monitoring | 20 | Positive/negative tests, IPv6, AAA/firewall/syslog logs |
| Recovery and operations | 10 | Backups, console/OOB, rollback, change log |
| **Total** | **100** | Do not award completion for “VLAN created” if users can still SSH |

## 17. Self-Assessment Questions

**Question 1.** If the management VLAN differs from the user VLAN, yet the core switch routes between both VLANs, is the management network sufficiently isolated?

*Hint:* No. L3 routing and ACLs/firewalls still permit or block traffic; inspect actual policies and device listening ports.

**Question 2.** Does a Management VRF replace firewalls and AAA?

*Hint:* No. VRFs isolate routing tables, but route leaking, service binding, NAT, and misconfigurations can still expose management; AAA/RBAC limits what valid identities can do.

**Question 3.** Why test DNS, NTP, syslog, SNMP, and TACACS+ after migrating management paths?

*Hint:* They may use different source-interfaces/VRFs or routes than SSH. Successful login does not prove monitoring, auth/authz, and auditing are working.

**Question 4.** On a system with a dedicated `mgmt0` port where the OOB switch shares the exact same production uplink, can you conclude management is unaffected during a production outage?

*Hint:* No. Inventory and test physical, upstream, power, firewall, and WAN dependencies of the management path.

**Question 5.** If an SSH attempt from the USER VLAN fails, does that prove the entire management plane is unreachable from the user network?

*Hint:* No. HTTPS/API/SNMP, other interfaces/SVIs/loopbacks, NAT bypasses, IPv6, shortcut routes, and paths from other zones may remain open; test the full matrix.

**Question 6.** Should an admin account authenticated at the bastion automatically have privileges to configure every device?

*Hint:* No. Allowed targets and device privileges must still be restricted via RBAC/AAA and job need, with auditing and provisioning workflows.

**Question 7.** The firewall logs many DENY lines from the IoT VLAN to a management IP. Can we conclude the IoT device is compromised?

*Hint:* No. Distinguish misconfiguration, health probes, operator testing, or malware; gather DHCP/NAC, firewall logs, and EDR/asset telemetry to test hypotheses.

## 18. Completion Checklist

- [ ] Inventoried management addresses, admin protocols, owners, interfaces, and dependency paths for every device.
- [ ] Accurately identified management, control, and data planes in the design.
- [ ] Selected OOB, management VLAN/VRF, or a combination suited to criticality.
- [ ] Management traffic has clear IP zoning, routing, firewall/ACL rules, and local input policies.
- [ ] USER, Guest/IoT, and user VPNs have no direct access to management services.
- [ ] Administrators enter via approved VPN/bastion; MFA, individual identities, and RBAC/AAA operate properly.
- [ ] SSH/HTTPS/API/SNMP run only when needed, bound and source-filtered; legacy services disabled or under exception.
- [ ] Both IPv4 and IPv6 inspected; no SVIs/loopbacks/data interfaces unexpectedly expose management.
- [ ] DNS, NTP, syslog, SNMP/telemetry, backups, and AAA use appropriate source routes/VRFs.
- [ ] Positive and negative tests executed, with results and firewall/AAA logs saved.
- [ ] Config backups, tested console/OOB paths, and rollback procedures in place.
- [ ] Monitoring covers route leaks, policy changes, failed logins, and missing telemetry.
- [ ] Exceptions have owners, expiration dates, justifications, and review schedules.

**Completion criterion:** separating the management plane from user traffic is satisfactory only when you can **prove privileged access paths are finite, authenticated, and audited**, while all unauthorized paths are blocked by controls fitting the real architecture. Practice must tie segmentation to firewalls, AAA, operations, safe testing, and fault recovery.
