# Isolating hosts or subnets during network incident response

## 1. Why is isolation needed during a network incident?

A production server is caught opening connections to an unapproved destination; meanwhile, other machines on the same network show unusual administrative logins. If the response team merely **silences the alert** or **reboots the host**, the attacker can keep using stolen credentials to move elsewhere. If they hastily **sever the entire subnet**, payment services, authentication systems, and monitoring channels may all go down together. This is the core problem of **network containment**: restricting risk paths **effectively, with evidence, minimal collateral impact, and a safe recovery mechanism**.

Belonging to the **Network Incident Response** chapter of the **SECURITY_NETWORK_SECURITY** module, this topic integrates network segmentation, firewalls, VPNs, IDS/IPS, DNS, cloud security, traffic visibility, and threat modeling. A malware-infected laptop, virtual machine, Kubernetes worker node, domain controller, database subnet, and OT/IoT network differ drastically in nature. Therefore, **no single isolation action fits every system**.

### Learning objectives

1. Distinguish **containment, host isolation, subnet quarantine, eradication, and recovery**.
2. Select scoping by **host, port, flow, VLAN/subnet, and security zone** based on risk and blast radius.
3. Understand enforcement via **EDR, NAC/802.1X, switch ACLs, firewalls, cloud SG/NACLs, VPN/ZTNA, hypervisors, and Kubernetes CNI/NetworkPolicy**.
4. Evaluate **east–west, local L2, IPv4/IPv6, NAT, DNS, gateways, VPNs, and alternative interfaces**.
5. Safeguard **forensic evidence, identity/credential revocation, SOC visibility, and business-critical dependencies**.
6. Design runbooks, testable **ALLOW/DENY** lists, rollback mechanisms, and recovery conditions.
7. Practice **offline simulation** and tabletop drills across varied risk scenarios.

## 2. Foundational concepts and boundaries

| Concept | Meaning | Do not confuse with |
| --- | --- | --- |
| **Containment** | Limiting communication paths or access during an incident | Malware/attacker having been eradicated |
| **Host isolation** | Restricting connections to/from one endpoint, server, VM, or workload | Invalidating every credential the host ever held |
| **Subnet quarantine** | Applying restrictions at subnet/prefix/VLAN/VRF/security zone level | All hosts in that subnet being compromised |
| **Microsegmentation** | Controlling flows at granular workload/identity scope | VLANs being the sole segmentation method |
| **Eradication** | Removing persistence, root causes, malware, and vulnerabilities | Merely cutting Internet access |
| **Recovery** | Restoring services from a trusted state with verification | Merely removing a firewall rule |
| **Blast radius** | Set of resources/operations impacted by the incident or containment | Just the number of blocked IPs |
| **Quarantine zone** | Restricted zone, often retaining approved remediation/DFIR paths | A network with unrestricted Internet access |
| **EDR isolation** | Agent capability restricting network connectivity per product design | The agent always remaining trustworthy after root/kernel compromise |
| **NAC** | Network access control using identity/port/session posture | Application object-level authorization |
| **Control plane** | Component deploying rules/routes/policies | Data plane actively dropping packets |
| **Data plane** | Host stack, switch, firewall, virtual network/CNI enforcing traffic | A saved rule instantly applying everywhere |

### 2.1. Network isolation does not replace privilege revocation

If an attacker extracted **API tokens, cloud STS sessions, VPN credentials, mTLS private keys, or database passwords** from a host, copies can be used elsewhere. Where necessary, coordinate **IAM revocation, session invalidation, account disabling, application resource authorization, and credential rotation**. Deleting a VM/Pod or shutting a NIC does not automatically revoke external tokens.

### 2.2. Network reachability differs from application authorization

A firewall permitting TCP/443 to Payments cannot tell whether a request holds **permission to refund another user's order**. Conversely, strongly authenticated APIs still need path restrictions to curb lateral movement. Containment should pair **L3/L4 network controls with L7/workload identity** per the threat model.

## 3. Deciding between isolating a host or a subnet

| Evidenced context | Candidate option to evaluate | Strengths | Trade-offs |
| --- | --- | --- | --- |
| One laptop with credible EDR malware alert | **Host EDR isolation** | Precise target, narrow impact | Agent failure/tampering, Wi-Fi/other NICs, exception paths |
| One cloud VM suspected of compromise | **VM/ENI SG + IAM revoke** | Restricts instance networking | Shared SGs, active flows, cloud control-plane lag |
| One Pod with runtime alert; clean replicas | **Pod-/namespace-level policy** | Preserves service via remaining replicas | CNI enforcement, label/selector drift, node compromise |
| Multiple hosts on same VLAN spreading malware | **Subnet/VLAN zone containment** | Halts intra-zone fan-out | Shared dependencies, L2 traffic, business disruption |
| Unfamiliar device on switch edge | **NAC port quarantine/role change** | Contains before network entry | Mistaking uplink/trunk, alternate Wi-Fi, MAC spoofing |
| Lateral movement in database subnet | **Internal firewall/microsegmentation** | Blocks unauthorized east–west | HA/quorum, backup/replication, rule ordering |
| Domain controller or DNS suspected compromised | **Dedicated plan + IC approval** | Curbs identity propagation risk | Severing control dependencies causes wide outages |
| Telemetry lost from a region | **Increase monitoring/guardrails by risk; do not blindly cut region** | Avoids self-inflicted outage | Visibility gap requires urgent resolution |

Never rely solely on **IP addresses**: DHCP, NAT, cloud IP reuse, Kubernetes Pod churn, and multi-homed endpoints cause misidentification. Use **asset/instance/ENI/Pod UID, authenticated service identity, switch port, EDR agent ID**, and time-anchored mappings.

### 3.1. Operational decision tree

~~~mermaid
flowchart TD
    S["New security evidence"] --> C{"Ongoing compromise/spread with high confidence?"}
    C -- "Uncertain" --> E["Preserve evidence, boost telemetry, narrow flow if appropriate"]
    C -- "Yes" --> I{"Exact host/workload identified?"}
    I -- "Yes" --> H["Isolate host/workload + revoke related credentials"]
    I -- "No" --> Z["Identify affected subnet / zone / paths"]
    Z --> B{"Severe spread across multiple hosts?"}
    B -- "Yes" --> Q["IC approves subnet/zone containment with minimal exceptions"]
    B -- "No" --> F["Block verified peer/protocol/egress and open investigation"]
    H --> V["Verify DENY, necessary ALLOW, audit, reassess"]
    Q --> V
    F --> V
    E --> V
~~~

This diagram is an **analytical framework**, not a requirement to finish every step while malware/worms spread rapidly. Procedural emergency containment may act first and record approvals/evidence as soon as safe.

### 3.2. Staged isolation

You can start by **denying a C2 destination or service protocol**, escalate to host isolation if the risk source persists, and move to subnet quarantine if multiple affected hosts emerge. Conversely, during high-confidence, fast-spreading incidents, a **zone-level emergency deny** may come first, narrowing later as evidence clarifies. Every step requires **scope, TTL/reassessment, owner, and a rollback plan**.

## 4. Network boundaries before and after containment

### 4.1. Reference topology

~~~mermaid
flowchart LR
    U["User VLAN"] --> FW["Segmentation firewall"]
    FW --> A["App subnet / VLAN 30"]
    A --> DB["DB subnet"]
    A --> I["Identity/DNS/NTP/logging"]
    A --> E["Egress gateway/Internet"]
    X["Suspected host"] -. "Same app subnet" .-> A
~~~

If two hosts in the same broadcast domain communicate directly via an **L2 switch**, an ACL solely on the **gateway router** will not see that traffic. Check **VLANs, host firewalls, distributed virtual switches, private VLAN/port isolation, and east–west enforcement**. When an app subnet holds multiple replicas, blocking everything unnecessarily degrades availability.

### 4.2. Desired topology after containment

~~~mermaid
flowchart LR
    X["Suspected host"] --> P["Host/switch/firewall quarantine PEP"]
    P -->|"DENY"| R["Other hosts, DB, unauthorized Internet"]
    P -->|"ALLOW if approved"| M["EDR/SOC/remediation services"]
    C["Clean app replicas"] --> F["Segmentation firewall"]
    F --> D["Production DB"]
~~~

**Diagrams represent policy intent**, not proof of enforcement. Verify traffic at **enforcement points** and **destinations**, covering **IPv4/IPv6, Wi-Fi/other NICs, VPNs/overlays, public IPs/NAT, storage networks, and out-of-band management**.

## 5. Decision authority and response team responsibilities

| Role | Primary responsibilities |
| --- | --- |
| Incident commander | Approves scope, balances security/availability, maintains decisions and status |
| SOC/DFIR | Validates incident, IOCs/TTPs, timeline, evidence preservation |
| Network/firewall team | ACLs, VLAN/VRF, routes, firewalls, NAT, data-plane checks |
| EDR/endpoint team | Agent/device isolation, host evidence, remediation status |
| Cloud/platform team | Cloud IAM/SG/NACLs, VMs, Kubernetes CNI, security zones |
| App/DB owners | Dependencies, HA/quorum, transaction safety, service SLIs |
| IAM/PKI | Disables accounts, revokes tokens/sessions, rotates keys/certs |
| NOC/SRE/observability | Measures outages, network/service SLIs/SLOs, alerting, recovery |
| Data owner/legal/privacy | Sensitive data / regulatory response procedures when applicable |

### 5.1. Containment decision record

~~~text
INCIDENT ID / UTC / SEVERITY:
Source of evidence, confidence, affected asset IDs:
Suspected threat: exfil / ransomware / lateral movement / unknown
Affected subnet/CIDR/VLAN/account/cluster/zone:
Authorized operator / approving incident commander:
Proposed isolation: PEP, direction, source, destination, protocol:
Approved exceptions for DFIR/remediation, including expiry:
Business dependencies, HA/DR and outage expectations:
Expected security DENY and necessary business ALLOW:
Evidence preservation / logs / verification:
Rollback condition, owner, reassessment time:
~~~

### 5.2. Emergency exceptions are not unlimited backdoors

A security engineer authorized to edit firewalls does not automatically hold authority to **cut an entire subnet hosting domain controllers or production databases**. Enforce **JIT permissions, MFA, break-glass auditing, separation of duties**, and emergency change procedures. Even during rapid emergency containment, record **scope, timestamp, and post-action audit**.

## 6. Preflight: inventorying hosts, networks, and dependencies

1. **Host identity:** EDR agent ID, VM/cloud instance/ENI, hostname, IP/MAC, switch port, Pod UID, ServiceAccount, region, owner.
2. **Time:** incident start, DHCP lease/NAT history, UTC log events, IP/Pod assignment validity.
3. **Topology:** L2 broadcast domain, gateway, VLAN/VRF, routes, stateful firewalls, SG/NACL/CNI, tunnels.
4. **Traffic flows:** ingress/egress, east–west, peer services, critical ports, return traffic, protocol versions.
5. **Dependencies:** DNS, DHCP, NTP, IdP/AD/Kerberos, KMS, EDR management, SIEM logs, backups, DB quorum/replication, monitoring.
6. **Availability:** replicas, active DB transactions, VIP failover, cluster quorum, long-lived TCP/gRPC sessions.
7. **Alternates:** IPv6, secondary NICs, Wi-Fi, VPN/split tunnel, storage networks, BMC/out-of-band control.
8. **Control access:** Who can apply and read back rules if IdP or VPN is unavailable?
9. **Evidence:** volatile memory, active sockets, process trees, network flows, system/cloud audits, and chain of custody.
10. **Recovery:** clean images, entitlement/credential rotation, policy rollback, and ALLOW/DENY tests.

### 6.1. Do not verify containment with ping alone

Blocked ICMP does not prove TCP/443, UDP/53, VPN tunnels, or already open connections are severed. Conversely, a **successful ping** might just be an authorized management exception. Verify against **threat-specific flows** at the **exact enforcement points**.

### 6.2. Confirm the right target before blocking

An IP block can hit a **DHCP-reassigned user, shared NAT gateway, load balancer, or multiple Pods on a node**. For subnets, verify **CIDR/masks**, overlapping routes, and address families. Prefer **stable asset IDs** and narrow ACL scopes where supported.

## 7. Preserving evidence before, during, and after isolation

Incident responders must balance **stopping harm immediately** against **retaining fragile evidence**. If an attacker is actively encrypting or exfiltrating data, waiting for a full memory dump can be catastrophic. Conversely, powering off a server unassessed forfeits **RAM, active sockets, process state, decryption keys, and volatile logs**.

### 7.1. Evidence sources to classify

| Source | Examples | Why timing matters |
| --- | --- | --- |
| EDR/host | Process tree, parent-child, signed binaries, process/network events | Processes may exit; agent may lose connectivity post-isolation |
| RAM/volatile state | Running processes, sockets, ephemeral keys, in-memory malware | Lost on reboot/power-off; highly sensitive |
| Network flows | Source/destination, ports, protocols, bytes, NAT state | Flow buffers/translation tables have short retention |
| Packet capture | Headers/payloads depending on capability/authorization | Captures after containment miss prior traffic |
| Firewall/IDS/IPS | Rule actions, connection states, signatures, timestamps | Policy changes alter counters/correlation |
| Cloud control/audit | Instance/ENI, SG changes, assumed roles, object accesses | Resource IDs may be modified or deleted |
| Kubernetes | Pod UID, node, labels, audit, security context, CNI drops | Pod rescheduling and IP reuse cause misattribution |
| App/DB | User/resource/action, failed/successful requests, transaction IDs | Network ALLOW does not prove data access |
| Identity/PKI | Authentication, token issuance, certificate principal | Credentials can be replayed from other devices |

### 7.2. Chain of custody

For evidence supporting formal investigation, record **collector, UTC time, source, scope, tool/version, checksum where applicable, storage location, encryption/access, and all transfers**. Never paste **memory dumps, raw bearer tokens, private keys, decrypted PCAPs, or customer data** into uncontrolled tickets or chats.

### 7.3. Sequencing by urgency

- **High-confidence active ransomware:** Isolate immediately per emergency policy; capture **minimal rapid snapshots/log pointers** if it does not materially delay containment.
- **Suspicious, low-confidence connection:** Gather **EDR telemetry, flow history, and process context** first, then apply narrower rules.
- **Critical DB/identity host:** Coordinate with app owners to prevent **cluster quorum loss or transaction corruption**; sever **malicious paths** rather than arbitrarily powering off.
- **Cloud ephemeral workloads:** Use provider-appropriate **snapshot/quarantine/decommission plans**; never attach a malware-infected clone into Production.

### 7.4. Containment changes evidence

**Host network isolation** can sever C2 sessions and alter malware behavior while cutting collector links. A **firewall ACL** alters NAT/session counters. Document **before/after states, policy revisions, log filters, and precise activation times** so post-change errors are not misattributed to the attacker.

## 8. Host isolation via EDR and host firewalls

EDR isolation is often the fastest way to isolate a **managed endpoint**. Depending on implementation, it restricts inbound/outbound traffic while keeping selective channels to **EDR management/sensors or remediation endpoints**.

### 8.1. What to verify in EDR

1. **Agent online/healthy?** Has the host lost heartbeat, tamper protection, or suffered root/kernel compromise?
2. **Isolation scope?** Does it cover **IPv4/IPv6, Ethernet/Wi-Fi/VPN, local subnets, and host networking**?
3. **Exceptions?** Are vendor management, DHCP/DNS, remediation, or DFIR remote shells permitted?
4. **Applies to active sessions?** Are new connections blocked while existing sockets are reset or left open?
5. **Policy enforcement** layer in the host stack? Are alternate boot paths/OS bypasses possible?
6. **Recovery?** If the agent dies or loses its command channel, is there console/out-of-band access?

**Do not assume all EDR products isolate identically.** Cloud management retention and isolated-host investigation workflows vary by vendor, platform, and version.

### 8.2. Host firewalls as a complementary layer

Host firewalls (Windows Defender Firewall, nftables/iptables, pf, or equivalent) can **deny inbound/outbound flows by interface, process, direction, address, and port** depending on OS capabilities. During IR, deploy via **approved policy/management systems** with backup and rollback; avoid raw ad-hoc commands that **lock out your own active admin session**.

~~~text
HOST QUARANTINE POLICY - conceptual, not executable
subject: incident-host-asset-423
outbound:
  DENY: any new peer not explicitly approved
  ALLOW: EDR management only (verified destinations)
  ALLOW: required SOC evidence channel if approved
inbound:
  DENY: general application and remote admin traffic
  ALLOW: secured DFIR jump endpoint only if necessary
exceptions:
  owner: incident-commander
  expiry: controlled, short-lived
audit:
  log denies and permitted management traffic
~~~

**Beware of default-deny:** endpoints may need DNS/NTP/KMS for remediation, yet opening "allow DNS anywhere" creates an exfiltration channel. Permit **only verified destinations and functions**.

### 8.3. When the host suffers high-privilege compromise

If an attacker gains kernel/root privileges or disables the EDR agent, the host firewall **can be bypassed or turned off**. You must enforce **outside the host**: switch ACL/NAC, hypervisor virtual firewall, cloud ENI SG, upstream firewall, or network segmentation. Never rely solely on a policy hosted on the suspected machine to prove it is isolated.

### 8.4. Multi-homed hosts

Servers often have separate NICs for **application traffic, backup/storage, and management**, while laptops have Wi-Fi and Ethernet. Isolating one NIC leaves others open. Inventory **all interfaces, virtual NICs, tunnels, link-local, IPv6, and cloud public/private ENIs**, exempting only genuinely required management paths per policy.

### 8.5. Power off or keep running?

Powering off halts certain execution and preserves disk state, yet **destroys volatile evidence**, shifts cluster state, and fails to revoke copied credentials. **Power-off/reboot** decisions rest with the incident commander, forensic goals, business impact, and physical safety—never treat "shut down the box" as the sole host isolation option.

## 9. Isolating at switches, NAC, 802.1X, and Wi-Fi

In campus/office networks, **network access control (NAC)** can move devices to a **quarantine VLAN, dynamic ACL/security role**, or disable switch port/SSID access upon posture or incident signals.

### 9.1. NAC flow diagram

~~~mermaid
flowchart LR
    E["Suspected endpoint"] --> SW["Access switch / AP"]
    SW --> NAC["NAC / RADIUS policy"]
    NAC -->|"Incident role"| Q["Quarantine VLAN / ACL"]
    Q -->|"Restricted ALLOW"| REM["Remediation / SOC"]
    Q -->|"DENY"| PROD["Production networks"]
~~~

### 9.2. VLAN and role changes can change IPs

When NAC moves a host from a user VLAN to a quarantine VLAN, **DHCP leases, IP/subnets, DNS, and default gateways** can change. Existing sockets break, and monitoring agents may briefly appear offline. Do not assume the actor vanished merely because the **old IP disappeared from flow logs**. Correlate by **MAC/802.1X identity, switch port/session ID, EDR agent ID, and timestamps**.

### 9.3. Avoid mistaking uplinks or trunks

A switch port may serve a **hypervisor, access point, or downstream switch** rather than a single laptop. Changing VLANs or shutting down a trunk can isolate hundreds of devices. Verify **access port vs trunk, topology/LLDP, port-channels/bonding, and VM virtual interfaces** before acting.

### 9.4. Layer 2 protection

Traffic between two hosts in the same VLAN may never touch a router. Controls such as **private VLANs, port isolation, dynamic ACLs, switch-level microsegmentation, and endpoint firewalls** may be required. **ARP, IPv6 Neighbor Discovery, and multicast** remain essential local mechanisms; overly broad blocks on control packets can break network/routing functionality.

### 9.5. Wi-Fi and mobile devices

A laptop quarantined on the corporate SSID can still switch to a **cellular hotspot or another network**. NAC governs only **the network it manages**; identity/EDR/session revocation restricts access to backends from external networks.

## 10. Isolating at hypervisors, VMs, and cloud instances

In virtualized environments, enforcement sits at the **vSwitch/distributed firewall, virtual NIC, security group, or upstream firewall**, blocking traffic even if the guest OS is attacker-controlled.

### 10.1. Scoping by VM/ENI

| Mechanism | Scope | What to verify |
| --- | --- | --- |
| Hypervisor virtual switch port ACL | VM vNIC/port group | VLAN mapping, migration/vMotion, offload, policy sync |
| Distributed firewall/microsegmentation | Workload/VM identity or security group | Same-host east–west enforcement, rule order, tag source |
| Cloud instance/ENI security group | Interface and SG rules per provider | Shared SGs, multiple ENIs, stateful semantics, existing flows |
| Cloud network ACL | Subnet/boundary, often stateless | Inbound/outbound and return-path ephemeral ports |
| Guest host firewall | Guest network stack | Root compromise can disable it |
| Cloud firewall/egress gateway | VPC/VNet network paths | Routes, NAT, private endpoints, and bypasses |

**A single security group may be shared across dozens of instances.** Editing it directly can cause an outage for every member. Usually you need a **dedicated quarantine group/policy** attached strictly to the target asset after reviewing implicit/default rules and cloud provider semantics. Do not assume SG attach/detach behaves identically across all clouds.

### 10.2. Control-plane and data-plane consistency

An API returning "update succeeded" does not guarantee active flows dropped instantaneously. Measure **config readback, propagation, stateful connection behavior, flow logs, denied attempts, and backend access**. Many cloud security groups are **stateful**, whereas subnet ACLs may be **stateless**; verify exact provider behavior for existing flows, tracking, rule evaluation, and return packets.

### 10.3. VM snapshots and isolated clones

For forensic snapshots, ensure **evidence integrity, encryption/permissions, and approved retention**. Suspect clones must run inside an **isolated investigation network**—never attached to Production VPCs/VNets or granted powerful metadata/IAM roles. Disk-only snapshots do not capture **volatile memory/active network state**, and live snapshots have consistency implications for databases.

### 10.4. Metadata/instance roles

Host isolation blocks network traffic, yet an attacker may have harvested temporary cloud credentials via metadata/STS. Inspect **role/session validity, IAM/resource policies, and audits**; deny/revoke per provider mechanics. Never equate disabling an instance NIC with revoking cloud API permissions.

## 11. Isolating at Layer 3/4 firewalls and segmentation policies

Firewalls between security zones are natural places to restrict **source subnets, destination subnets, ports, and directions**. However, a firewall enforces only traffic **actually passing through it**, and stateful tracking varies.

### 11.1. Choosing the enforcement point

~~~text
Host A and Host B in same VLAN:
  A ---> L2 switch ---> B
  Edge/router ACL may not see this flow.

Host A in VLAN 20, DB in VLAN 40:
  A ---> L3 gateway/internal firewall ---> DB
  Segmentation rule can deny if route traverses firewall.

Multi-region or private link:
  A ---> local route/peering/transit gateway ---> remote
  Identify every policy point; no implicit central firewall guarantee.
~~~

### 11.2. Directional rules

- **Ingress deny:** Prevents external assets/users from reaching the isolated host/subnet.
- **Egress deny:** Stops the suspected host/subnet from reaching unapproved destinations.
- **East–west deny:** Blocks lateral movement within/between security zones.
- **Return traffic:** Stateful firewalls permit responses for established flows via connection tracking; stateless ACLs require explicit return-path rules.

**Blocking only inbound** while leaving outbound open fails to stop exfiltration. **Blocking only Internet egress** while leaving east–west DB access open fails to stop lateral movement. Match rule directions to each threat hypothesis.

### 11.3. Firewall intent template

~~~yaml
# Pseudocode policy intent; NOT a vendor manifest.
incident: IR-EXAMPLE-001
subject:
  asset_id: app-host-423
  environment: prod
  observed_ipv4: 10.30.1.25
network:
  quarantine_zone: incident-apps
defaults:
  inbound: DENY
  outbound: DENY
exceptions:
  - from: incident-apps
    to: edr-management
    protocols: [TCP]
    ports: [443]
    reason: verified-response-channel
  - from: authorized-forensic-jump
    to: incident-apps
    protocols: [TCP]
    ports: [managed-ir-service-port]
    reason: approved-investigation
audit:
  record_rule_revision: true
  record_allow_and_deny_metadata: true
  expiry_requires_review: true
~~~

This is **policy-as-data** for design review, not directly applicable to firewalls or Kubernetes. Production rules require **verified network objects, exact address/port definitions, security zones, route and NAT mappings, and logging** compatible with your product.

### 11.4. Rule order, shadowing, and exception creep

A narrow DENY can be **shadowed by a broader ALLOW above it**, or traffic may traverse a different firewall. An exception to "ALLOW any DNS or HTTPS for investigation" leaves exfiltration open via DoH/proxies. Inspect **effective rule order, hit counters, policy optimizer/zone semantics, NAT placement, network paths, and allowed destination identities**. Exceptions must carry an **owner, scope, rationale, and expiry**—never leave them open permanently.

### 11.5. Are existing connections cut immediately?

Never assume so. Stateful firewalls can preserve **established sessions** until timeout or flush; altering one-way ACLs may miss **asymmetric return paths**. Verify using **authorized new and existing connection tests**, policy readback, state tables (if privileged), and backend request logs. Flush state tables only when authorized and impact-assessed, as wide flushes cause outages.

## 12. Subnet quarantine via VLANs, VRFs, routes, and ACLs

Subnet containment carries higher risk than host isolation because it impacts **clean hosts, shared services, and management networks**. Execution requires understanding **IP prefixes, broadcast domains, routing tables, VRFs, policy routing, and interface ACLs**.

### 12.1. Layer 2 and Layer 3 differ in scope

| Control | What it blocks | Limitations |
| --- | --- | --- |
| **Switchport shutdown** | All traffic on that port | Mistaking an uplink/trunk cuts many devices |
| **Quarantine VLAN** | Changes endpoint/port network domain | DHCP/ARP/ND/routes shift; alternate NICs keep working |
| **Private VLAN/port isolation** | Specific same-Layer-2 host-to-host flows | Must verify topology and uplink exemptions |
| **Interface/router ACL** | Flows crossing the L3 interface/gateway | Misses same-VLAN traffic bypassing the gateway |
| **VRF separation** | Separates routing tables/tenant domains | Route leaks, shared services, and tunnels can bridge VRFs |
| **Internal/virtual firewall** | Blocks between zones/vNICs/workloads | Effective only if traffic crosses the enforcement point |
| **Blackhole route** | Drops traffic to a prefix at routing points | Too broad; misses local/east–west paths |

**Avoid blanket-blocking ARP, IPv6 Neighbor Discovery, or DHCP** when the network must stay up for investigation. Those control-plane packets maintain addressing and reachability; blocking them can sever the entire VLAN and complicate rollback.

### 12.2. Boundary specification for a suspect subnet

~~~text
Zone: incident-vlan-30
CIDR: 10.30.1.0/24           (example private address)
Members: 23 virtual machines (inventory at 10:00 UTC)
Gateway: segment firewall

DENY:
  incident-zone -> internal admin/database networks
  incident-zone -> arbitrary Internet destinations
  other user zones -> incident-zone

ALLOW only if approved:
  incident-zone -> secured EDR management endpoints
  authorized DFIR jump service -> explicitly selected hosts
  DNS/NTP/remediation services needed to preserve investigation

VERIFY:
  intra-VLAN traffic, IPv6, secondary NICs, tunnels, stored credentials
  all firewall/ACL and cloud endpoints on the path
~~~

**Example addresses are private, not Production policy.** Never open an entire subnet to arbitrary Internet hosts just so EDR receives commands; specify the exact **vendor egress endpoints, proxy/NAT, certificate validation, and operator permissions**.

### 12.3. Asymmetric routing and multi-path

In networks with ECMP, peering, or multiple firewalls, **requests may cross firewall A while responses cross firewall B**; stateful controls lacking state will drop or mishandle them. When deploying containment:

1. Map **forward and return paths** from source and destination.
2. Check **pre/post-NAT, policy-based routing, and asymmetric paths**.
3. Do not treat a single traceroute as proof of all routes/ports.
4. Verify traffic on **both sides** and check vendor session enforcement.
5. Test paths across **DR sites/secondary links/IPv6** if present.

### 12.4. Route leaks and shared services

A quarantine VRF may still reach Production via **route import/export, transit hubs, shared DNS proxies, service mesh gateways, private links, or NAT**. Audit **route tables and permitted service-specific exceptions** rather than relying on VRF names. For shared services, check **reverse access** so a remediation server does not become a bridge back into other networks.

### 12.5. Recovery takes more than restoring the old VLAN

Post-quarantine, endpoints may retain stale **DHCP leases, DNS caches, connection pools, or stale routes**. Recovery must check **IP assignment, gateway, DNS, NAC role, L3/L4 policies, service identity, and app health**. Do not leave a host released from NAC quarantine **still stuck in a firewall deny group**, creating a phantom outage.

## 13. Cloud VPC/VNet: security groups, NACLs, and network firewalls

Cloud platforms separate **NIC/instance-attached security policies** from **subnet/network ACLs**, routes, transit/peering, and cloud firewalls. Exact names and behaviors depend on AWS/Azure/GCP/provider specifics.

### 13.1. Typical cloud boundaries

| Tier | Control point | What to verify |
| --- | --- | --- |
| Instance/ENI/VM | Security group/NSG, host firewall | Shared rule objects, multiple interfaces, priority/default policies |
| Subnet | NACL/NSG/subnet policy | Stateful vs stateless, bidirectional return ports |
| VPC/VNet | Network firewall, route tables, peering/transit | Bypasses via private endpoints, NAT, alternate routes |
| Organization/project | Cloud IAM and security policy | Cross-account resource/API permissions |
| Storage/API control plane | Bucket/resource policy, identity grants | Network deny does not invalidate copied tokens |
| DNS/metadata endpoints | Private resolver/identity metadata access | Provider-specific routing and service endpoints |

### 13.2. Stateful security groups vs stateless NACLs (do not overgeneralize across providers)

In **AWS VPC**, security groups are **stateful** while network ACLs are **stateless**. Thus NACLs require **return-path/ephemeral port** rules, whereas SGs track responses per connection rules. However, do not assume **Azure NSGs, GCP VPC firewalls, and other clouds** use identical object semantics, rule ordering, or deny support.

### 13.3. Do not blindly edit shared cloud SGs

If a security group named **app-prod-shared** attaches to 200 instances, switching its outbound to DENY causes an outage across all 200 instances. For one suspect instance, apply a **dedicated quarantine policy/SG** solely to that attachment after checking rules/defaults; audit **all attached ENIs and security groups simultaneously**.

### 13.4. Cloud subnet isolation can disrupt managed services

Database or application subnets may host **managed DBs, load balancer interfaces, node endpoints, private DNS resolvers, and storage interface endpoints**. A subnet-wide NACL can break **quorum/replication/control-plane connections**. Inventory **provider-managed ENIs, dependencies, and failover paths** before applying.

### 13.5. Cloud network containment differs from IAM containment

An EC2/VM/Pod holding temporary cloud credentials can have its network severed while its stolen token keeps working elsewhere. **Revoke/deny account/session roles per provider mechanics, narrow trust policies, and audit CloudTrail/object accesses**. Similarly, removing a public IP does not revoke cloud API permissions.

### 13.6. Multi-account / multi-region

Traffic may cross **transit gateways, peering, service endpoints, inter-region links, or shared egress**. A rule in Region A does not protect routes in Region B. Check **cloud account/project owners, policy replication, and failover tests**, avoiding severing multi-tenant transit hubs when only one subnet is affected.

## 14. Kubernetes: Pod, namespace, node, and CNI isolation

Kubernetes Pods receive individual IPs in many CNI implementations; however, **Pod IPs are ephemeral**, containers within a Pod share a network namespace, nodes host multiple workloads, and **hostNetwork/metadata/sidecar** paths require separate handling.

### 14.1. Choosing the containment unit

| Target | Possible actions | Warnings |
| --- | --- | --- |
| One Pod | Selector/identity-based ingress/egress policy or CNI host-specific action | Mutable labels, IP reuse, proxy bypass, CNI enforcement |
| One Deployment | Scale/quarantine replicas, roll out clean version, tighten service identity | Unnecessarily pulls clean replicas into outage |
| One namespace | Default-deny plus explicit allowed flows | DNS, control sidecars, multi-tenant workloads, ops impact |
| One node | Cordon/taint/drain plus network quarantine per incident plan | **Cordon/drain is not network isolation**; volumes/quorum; node root exposes all Pods |
| Cluster/zone | CNI/cloud firewall/VPC controls | Massive blast radius; requires IC/owner approval |
| Service mesh | Deny inbound peer identity, restrict egress | L7/mTLS policy works only if proxy/datapath is not bypassed |

### 14.2. Illustrative NetworkPolicy for an isolated namespace

An example **Kubernetes NetworkPolicy ingress + egress default deny** for Pods in the **incident-quarantine** namespace; it takes effect only if the **CNI supports NetworkPolicy and the real namespace is scoped appropriately**.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: quarantine-default-deny
  namespace: incident-quarantine
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

**Do not apply this blindly to an existing Production namespace.** It can sever all service traffic, DNS, identity/monitoring, and proxy control planes. Use it only in a lab or a pre-designed quarantine namespace with approved exceptions and test validation. To quarantine **one Pod**, use **stable selectors** and account for labels/Pod replacements; never randomly mutate labels and break asset tracking.

### 14.3. Warning on NetworkPolicy union semantics

In standard Kubernetes NetworkPolicy, multiple policies permitting traffic combine **additively**; a default-deny policy does not override another existing ALLOW rule selecting the same Pods. Never assume adding a deny-intended policy blocks traffic permitted by an existing allow-all. Check **effective allowed flows**, sibling policies, **CNI-specific deny constructs if supported**, and actual enforcement.

### 14.4. DNS and service meshes in quarantine

Pods typically require DNS, service mesh CA/xDS/SDS, observability, or secret brokers. If overly restrictive, Pods may:

- Fail to resolve service names.
- Fail to renew mTLS certificates or fetch proxy configs.
- Stop sending logs/metrics to SIEM.
- Fail readiness probes, triggering continuous Kubernetes replacement.

If those paths are required exceptions, **ALLOW only verified namespaces/pods/ports/destinations** rather than opening unrestricted egress. For **NodeLocal DNSCache, hostNetwork proxies, or CNI-specific datapaths**, selectors and semantics may differ from standard patterns.

### 14.5. Cordon and drain do not replace containment

**`kubectl cordon`** mainly prevents scheduling new Pods; it does not cut networking for running Pods. **`kubectl drain`** evicts/moves workloads, which can cause a compromised workload to **respawn on a clean node** or disrupt stateful services lacking an isolation/admission plan. When **node compromise** is suspected, isolate the node at the **network/hypervisor/cloud layer**, preserve evidence, and then plan rebuilds and workload handling.

### 14.6. Runtime compromise and identities

If an app Pod suffers RCE, the attacker can abuse its **ServiceAccount token, cloud workload identity, or active mTLS session**. NetworkPolicy limits only reachability; IAM/RBAC/mesh authorization still requires audit and revocation. Ensure compromised Pods cannot reach the **Kubernetes API, metadata identity service, runtime socket, or shared volumes** outside their function.

## 15. VPN, ZTNA, remote access, and user networks

A host holding a **VPN tunnel or ZTNA app session** can keep abusing credentials over other network paths even after LAN quarantine. Effective containment requires:

1. Identifying user/device identity and **active VPN/ZTNA sessions**.
2. Revoking/disconnecting sessions via product mechanisms, not just blocking one physical interface.
3. Checking **split tunnels, DNS resolution, remote desktop/bastions, and client proxies**.
4. Restricting access to **specific resources/apps**, avoiding broad default subnet access.
5. Correlating **IdP account status, MFA, device posture, JIT/PAM grants, and cloud logins**.
6. Checking **server-side revocation** when tokens work outside the gateway.

### 15.1. Disconnecting VPN does not always end app sessions

A backend accepting **JWT/self-contained tokens** may honor an already-issued token over another public API even after the VPN drops. Long-lived **SSH/RDP/gRPC/WebSocket** sessions require **active-session disconnect/recheck** at the broker/app/server—do not assume network route changes cancel all privileges.

### 15.2. Do not quarantine an entire remote-user subnet for one suspect account

Behind corporate NAT or carrier-grade NAT sit many users; an external IP cannot identify one account. Isolate by **device identity, user session, credential, and resource access**, treating IP/ASN as secondary signals. If risk is uncertain, monitor further rather than disrupting unrelated users.

### 15.3. Wireless and IoT/OT

Wi-Fi, IoT, or OT gear often cannot run EDR. Use **SSID/VLAN/NAC role/firewall policies** for quarantine, yet for **OT/ICS, medical equipment, or physical-safety networks**, dropping packets or rebooting can cause physical harm. Coordinate with **operators, safety owners, maintenance windows, and vendor guidance**; never run standard IT network commands without approval.

## 16. IPv4, IPv6, DNS, NAT, and bypass paths

### 16.1. IPv6 is part of the containment scope

If a host is blocked on IPv4 yet holds a **global IPv6 address or tunnel**, it can still reach outside over IPv6. Verify:

- IPv6 enablement, address scope, default routes, neighbor discovery.
- Whether firewall/SG/NACL/CNI policies enforce IPv6.
- DNS **A and AAAA** records, application **Happy Eyeballs** fallback behavior.
- IPv6 overlay/transition tunnels if present in topology.

**Do not disable IPv6 network-wide** to solve one incident, as it can break services, discovery, and routing; instead apply **equivalent policy coverage** across all protected IP families.

### 16.2. NAT and proxy attribution

One public egress NAT IP can mask many hosts. To block a single compromised host, correlate **pre-NAT source, source port, destination tuple, session timestamp, and ENI/pod/host identity**. Blocking the **NAT's public egress IP** externally impacts the whole organization and fails to stop **internal lateral traffic**.

### 16.3. DNS is not an access control

Deleting a suspect host's DNS record or sinkholing a domain curbs some connections, yet attackers can call **direct IPs, cached addresses, alternate resolvers, DoH/DoT, or private links**. Pair DNS controls with network denies, application identity, and egress restrictions. Never use "domain no longer resolves" as proof activity ceased.

### 16.4. Loopback, link-local, and metadata

Router subnet blocks do not stop **localhost** traffic and may miss **link-local/metadata services** depending on provider/CNI. If an attacker compromises an app process, it can still exploit permitted **local credentials, Unix sockets, or cloud instance metadata**. Assess **host/process isolation and IAM** separately.

### 16.5. Alternate paths

Paths to inspect by architecture:

| Alternate path | Why rules may miss it | Mitigation |
| --- | --- | --- |
| Secondary Ethernet/Wi-Fi | Interface outside blocked VLAN/ACL | Device/port inventory, multi-interface EDR/NAC |
| VPN/split tunnel | Traffic tunnels out elsewhere | Session revocation, tunnel/egress policy |
| Cloud private endpoint | Bypasses Internet egress firewall | Private endpoint/resource policy and route review |
| Same-subnet L2 | Bypasses router ACLs | Switch/host/distributed firewalls |
| IPv6 | IPv4-only deny rules | Equivalent IPv6 rules + tests |
| Service mesh passthrough | Proxy authZ applies only to proxied traffic | CNI/network enforcement + app auth |
| OOB/storage/backup | Separate NIC/VLAN outside security zone | Owner-reviewed dedicated network policy |
| Public API token reuse elsewhere | Copied credential used off-host | IAM/resource-side revocation |

## 17. Essential services and minimal exceptions during quarantine

An isolated host may require **investigation and recovery channels**, yet every exception creates a **potential abuse path** while the host remains compromised.

### 17.1. Dependencies commonly requiring evaluation

| Service | Why it may be needed | Risk of broad exceptions |
| --- | --- | --- |
| **EDR management** | Receive commands, retain telemetry, gather evidence | Opening arbitrary outbound HTTPS |
| **Secure DFIR collector** | Transfer forensic metadata/triage data | Exfiltration over collector path if uploads are uncontrolled |
| **DNS** | Resolve approved remediation endpoints | DNS tunneling/alternate resolvers |
| **NTP** | Preserve timestamp/crypto validity | Unnecessary if window is brief and clock sync is stable |
| **IdP/AD/Kerberos** | Certain investigative workflows require auth | Compromised host continues credential abuse |
| **KMS/secrets manager** | Apps needing keys to function | Compromised host keeps fetching secrets |
| **Log collector/SIEM** | Maintain operational visibility | Log injection or raw secret leakage |
| **Package/patch repository** | Controlled remediation | Arbitrary downloads/updates from Internet |
| **Database/storage quorum** | Prevent cluster/stateful app corruption | Attacker retains path to sensitive data |
| **Cloud metadata/control API** | Agent/provider operations | Temporary credential issuance may be abused |

### 17.2. Rules for granting exceptions

1. Specify **source asset, destination identity/address, protocol, port, direction, and time window**.
2. Document **business/DFIR rationale**, approver, and receiving-side safeguards.
3. Permit **hardened administrative paths** instead of arbitrary remote shells.
4. Check **DNS/proxy chains**: ALLOW to a proxy must not grant unrestricted Internet access.
5. Log **ALLOW and DENY** appropriately while protecting metadata/PII.
6. **Expire/review** exceptions once evidence is collected or the host enters recovery.

### 17.3. Never use "band-aid" exceptions to preserve dangerous credentials

If a suspected host still needs **Production database secrets**, safer options are **failing over to a clean workload** or using a **read-only/controlled remediation path**—not letting the suspect host retain old privileges. App owners and the incident commander must weigh **data integrity and availability**.

## 18. Policy matrix: defining DENY, ALLOW, and UNKNOWN states

Every containment decision needs a **concrete flow table**, not just "isolate subnet A." This enables network engineers to configure exact enforcement points, app owners to gauge impact, SOC to verify, and ICs to weigh trade-offs.

### 18.1. Payment application example

Suppose an app-subnet host is suspected compromised while clean replicas are verified and running. Illustrative table:

| Source | Destination | Protocol / port | Desired verdict | Rationale |
| --- | --- | --- | --- | --- |
| Suspected host | Production DB | Appropriate TCP/DB port | **DENY** | Restrict path to sensitive data |
| Suspected host | Internal app/admin subnets | Any outside exceptions | **DENY** | Stop lateral movement |
| Suspected host | Unapproved Internet destinations | Any | **DENY** | Curb exfiltration |
| Suspected host | Approved EDR management | TLS/verified endpoint | **Conditional ALLOW** | Keep investigation channel if needed |
| Authorized IR jump host | Suspected host DFIR service | Specific secured port | **Conditional ALLOW** | Audited investigation |
| Clean app replica | Production DB | Approved service port | **ALLOW** | Preserve legitimate service |
| Dev subnet | Production DB | Any | **DENY** | Maintain normal segmentation |
| Unknown source | Quarantined host | Any | **DENY** | Reduce new inbound paths |
| Suspected host | Cloud identity/metadata | Per policy | **REVIEW/DENY if unneeded** | Prevent temporary credential theft |
| Any | Unmapped alternate path | Unknown | **UNKNOWN** | Gather evidence; never assume DENY |

**Do not substitute specific ports/vendors for labels like "DB port," "EDR TLS," or "IR service"** without verification. Even an exact port number fails if the **target is a shared proxy** forwarding elsewhere.

### 18.2. Identity-based vs address-based rules

For workstations with dynamic IPs, **EDR device IDs or 802.1X identities** are more reliable than IP snapshots. In Kubernetes, use **workload namespace/ServiceAccount/Pod identity** when CNI-supported. In the cloud, use **instance/ENI SGs**. Even with identity-based rules, verify **scope and enforcement**: an attacker able to alter workload labels can evade label-based policies.

### 18.3. Deny intent is not an outcome

A firewall change ticket may state **DENY**, yet the rule may be shadowed, bypassed by routing, unsupported by the CNI, or leave established flows intact. Track separately:

~~~text
CONTROL INTENT:       DENY host-423 -> Prod DB
CONTROL APPROVED:     10:01:00Z
CONTROL PUBLISHED:    10:01:05Z
PEP EFFECTIVE STATE:  confirmed at 10:01:08Z
NEW FLOW TEST:        denied at 10:01:10Z
EXISTING SESSION:     terminated/denied/unknown (with evidence)
ALTERNATE PATH TEST:  IPv6/NAT/other NIC, if applicable
BUSINESS ALLOW:       clean-app -> DB verified
~~~

Timestamps are **illustrative**, not standard SLAs.

## 19. Verifying containment on the data plane

### 19.1. Four verification layers

1. **Control plane:** Rule/role accepted by the system with right object/identity/scope/version.
2. **Data plane:** Packets/connections crossing the enforcement point are DENIED per semantics, matching counters/logs.
3. **Destination/server:** Target receives no unauthorized requests/operations; logs show zero successes post-cutoff.
4. **Business:** Clean assets/essential flows remain within SLO without unapproved collateral damage.

~~~mermaid
flowchart LR
    A["Approved containment policy"] --> B["PEP readback"]
    B --> C["Network ALLOW/DENY test"]
    C --> D["Destination/application audit"]
    D --> E["Business SLI and alerts"]
    E --> F["Evidence + confidence + remaining gaps"]
~~~

### 19.2. Connectivity test table

| Test | Expected | Where to capture evidence |
| --- | --- | --- |
| New TCP connection from suspected host to DB | DENY | SG/firewall/CNI/endpoint logs, DB access audit |
| Pre-change established DB session | Terminated/restricted per incident policy | Stateful connection table, DB logs, session metrics |
| East–west to same-VLAN host | DENY | Switch/distributed firewall/host sensor |
| External HTTPS to unapproved destination | DENY | Egress firewall/NAT/flow logs |
| IPv6 peer/Internet path | Equivalent DENY if IPv6 enabled | IPv6 firewall/flow records |
| EDR management from isolated host | ALLOW if exception approved | Agent heartbeat + verified endpoint connection |
| Authorized forensic jump access | ALLOW for right source/method/time | Bastion/PEP/audit logs |
| Clean app replica to DB | ALLOW | App SLI and DB authenticated access |
| Unsupported/unknown protocol/route | UNKNOWN needing check or policy DENY | Coverage inventory and logs |

Run tests **only in authorized environments** using **synthetic/harmless transactions**. Never send exfil payloads or scan networks without permission to "prove" DENY. To test an existing session, use a **dedicated harmless test session** rather than disrupting customer transactions.

### 19.3. Measuring effective containment latency

Time from decision to enforcement can consist of:

\[
T_{\text{effective}} =
T_{\text{approval}} +
T_{\text{control-publish}} +
T_{\text{data-plane-converge}} +
T_{\text{active-session-disconnect}}
\]

This is a **simplified model**; steps can overlap or lack automatic session termination. If active sessions remain uncut, **effective latency for those flows is unbounded** by the API success timestamp. Measure **decision/submit/ACK/readback/observed-deny** separately.

### 19.4. Never claim "100% isolated" without full visibility

If a subnet/IPv6 path lacks sensors or a backplane is unmonitored, report **PARTIALLY_VERIFIED/UNKNOWN** alongside a list of blind spots. Never treat missing flow logs as proof of DENY, especially if collectors are failing.

## 20. Forensic visibility after cutting network access

### 20.1. Common post-isolation observations

- The EDR agent may lose **heartbeat** if exceptions were omitted, or still show online via vendor cloud even though user traffic is blocked.
- Firewall **DENY counters** rise; do not assume malware is active if clean apps keep retrying a severed dependency.
- NetFlow/VPC flow logs still emit **delayed flow records** even after containment takes effect.
- C2 connections vanish, yet **DNS caches, scheduled tasks, and dropped packets** persist.
- Apps log elevated **HTTP 5xx, timeouts, or gRPC UNAVAILABLE** due to legitimate egress denies.
- Cloud audits still show API calls from **stolen credentials off-host**, bypassing the host network entirely.

### 20.2. Combining telemetry sources

| Source | What it tells you | What it cannot guarantee |
| --- | --- | --- |
| Firewall/SG/NACL/CNI | Enforcement action, matched flow/policy | That backend rejected object-level action |
| EDR | Agent-reported host/process/network isolation | That host kernel is free of attacker control |
| VPC/NetFlow/IPFIX | IP/port/bytes/flow metadata at capture point | Packet payloads or full user identity |
| IDS/IPS | Detection hits, anomaly signatures, block status | Confirmed intrusion from a single alert |
| DNS/Proxy | Domain/query metadata, destination handling | Direct IP/DoH/alternate resolver paths |
| Application/DB | Authenticated API actions, business resources, DB sessions | Whether traffic was blocked before reaching app |
| IAM/STS/IdP | Sessions, token usage, privilege/resource changes | Whether host is physically isolated |
| NAC/Switch | Port state, VLAN/role, packets, MAC/802.1X session | Absence of cellular/secondary NICs |

### 20.3. Do not mix observed time with received time

Flow logs batch at intervals and land in log sinks with lag. A record whose `event_end` occurred before 10:00 yet ingested after 10:02 containment **does not prove traffic bypassed DENY at 10:02**. Use **event start/end times, ingestion delay, source semantics, and clock quality**.

### 20.4. Investigation must not expose more secrets

Memory dumps/PCAPs often hold **access tokens, private keys, session cookies, passwords, or personal data**. Collect only when authorized, limit scope/retention, enforce **evidence vaults and RBAC**, and never paste raw secrets into tickets or public chats. Never enable proxy/TLS keylogging in Production solely for extra plaintext unless governed by an extraordinarily controlled security exception.

## 21. Pairing network isolation with identity, endpoint, and application actions

An incident can cross multiple trust boundaries: **host RCE → copied ServiceAccount token → cloud IAM permission → object storage access**, or **stolen VPN credentials → API access from another host**. Isolating one host addresses only part of the chain.

### 21.1. Multi-layer containment matrix

| Risk | Network action | Identity/endpoint/app action |
| --- | --- | --- |
| Host generating C2 traffic | Deny C2 / host isolation | EDR triage, process evidence, credential inventory |
| Stolen VPN credential | Block session/target route as needed | IdP disable/revoke, MFA/device binding, server-side session invalidation |
| Exposed cloud STS token | Restrict VM egress/private endpoints | IAM deny/revoke per provider, audit object access |
| Exposed Kubernetes SA token | Quarantine Pod/namespace | RBAC/service identity review, token-bound lifecycle, backend deny |
| Exposed workload mTLS private key | Block compromised workload path | Rotate leaf credentials, deny peer principal, active session review |
| Ransomware lateral movement | Segment host/subnet, disable SMB/admin paths | Host rebuild, restore backups, IAM/AD privilege review |
| Exfil from DB service | Block unauthorized egress | App authorization, DB accounts, storage audit, data owner incident |

### 21.2. Why IP addresses alone cannot prove an attacker

A public IP may belong to **corporate NAT, a VPN concentrator, CDN, proxy, or shared mobile carrier**. A Pod IP can recycle within minutes. Credential revocation must target the exact **issuer/subject/session/resource**, not just an observed source IP. Also verify **data-plane DENY**, since auth revocation does not protect unauthenticated endpoints.

### 21.3. Managing credentials used on the host

Inventory **SSH private keys, service passwords, API tokens, kubeconfigs, cloud session credentials, certificate keys, and database accounts** per policy and evidence. Revoke/rotate based on **scope, dependencies, and priority**; exclude raw secrets from reports. **Leaf key compromise** differs from **CA signing key compromise**, so never rotate an entire CA over one leaked workload key.

### 21.4. Preventing reuse of compromised images

A network-isolated host should not return to Production merely after a reboot and a "clean" scan. Verify **persistence, firmware/boot integrity where relevant, root-cause patching, image provenance, secret rotation, and trust attestation**; restore from a **known-good image** when warranted. In Kubernetes, prevent deployment controllers from recreating a compromised Pod on another node using the **same image/config/secrets** before remediation.

## 22. Safe guardrails for automated containment

SOAR/EDR/NAC/cloud controllers can ingest alerts and trigger quarantine automatically. However, **automated subnet-wide quarantine** is a high-impact action; a false positive, parser bug, or malicious alert injection can trigger a sweeping outage.

### 22.1. Automation tiers

| Tier | Example actions | Control level |
| --- | --- | --- |
| **Observe** | Collect evidence, boost sampling/telemetry, open case | Automatable with narrow read privileges |
| **Soft contain** | Narrowly block a verified malicious destination/identity | High-quality rules, TTL, auditing |
| **Host quarantine** | EDR isolate a verified device | High-confidence trigger, exact asset ID, revert path |
| **Zone containment** | Firewall/ACL restricting subnet or security zone | IC/dual approval per business impact, dry-run |
| **Emergency broad deny** | Isolate wide zone during fast worm spread | Emergency authority, continuous review, safe restoration |

### 22.2. Automation guardrails

1. **Never trust self-reported alert payloads:** Validate source, signature/auth, event schema, timing/sequence, and asset identity.
2. **Blast-radius estimator:** Before blocking, count impacted resources/critical dependencies against a verified inventory.
3. **Allow/deny protected objects:** Never auto-block **control planes, DNS/IdP, payment DBs, or SOC management** outside emergency policy.
4. **Rate limits:** Do not let a detector firing 10,000 events trigger 10,000 firewall updates.
5. **Idempotency:** Repeated actions for an incident/device must converge to one desired state without stacking duplicate ACLs.
6. **Dry-run/canary:** Preview and test policies before widening rollout.
7. **Time-boxed exceptions:** Assign owner-backed TTLs; never auto-expire quarantine on a compromised host without approval/recovery.
8. **Readback/effective verification:** An API ACK does not substitute for enforcement evidence.
9. **Kill switch and rollback:** On-call staff must be able to halt automation if parser/identity mapping fails.
10. **Full audit:** Log who/what triggered the decision, rule version, approvals, effect, and risk gaps.

### 22.3. False positives carry higher risk than routine bad alerts

If a detector mistakes a **shared NAT IP** for an attacker and automation isolates a subnet holding domain controllers, the fallout exceeds an initial port scan. Test **precision, verified asset binding, and impact budgets**; never let a standalone anomaly score rewrite Production routing or firewalls broadly.

### 22.4. Do not open unbounded bypasses to "recover"

During containment-induced outages, critical services may need exceptions. Yet opening **ANY/ANY Internet egress, wildcard IAM, or mesh-wide permissive mTLS** hands back the exact path you closed. Every exception must be **single-function, owned, expiring, and logged**, reviewed by IC/security approvers.

## 23. Quantifying impact and quarantine exit criteria

### 23.1. Operational metrics

| Metric | Meaning |
| --- | --- |
| Time to contain | From high-confidence trigger to effective blocking of target flows |
| Policy propagation lag | From approved change to full data-plane enforcement across relevant points |
| Unauthorized flow success after cutoff | Indicator of incomplete containment or bypass |
| Business SLI impact | HTTP success/p95/p99, DB connectivity, queue lag, DNS/IdP health |
| Collateral-denied flows | Legitimate flows blocked by overly broad policy |
| SOC visibility continuity | EDR heartbeat, log ingestion, missingness, and sampling |
| Active sessions remaining | Existing SSH/DB/VPN/gRPC sessions still unterminated/unrechecked |
| Credential revocation coverage | Scope of disabled credentials relative to inventory |
| Time to safe recovery | From containment to restored business access post-attestation |
| Quarantine exception lifetime | How long exceptions persist, with owners/approvals |

### 23.2. Business continuity before altering subnets

Check **replication, DB quorum, auto-failover, storage connectivity, queue backlogs, autoscalers, and load balancer endpoints**. Subnet quarantine often causes **partial failures** harder to spot than full outages—such as workers staying Ready while losing message-broker access, stalling transactions. Run authorized **synthetic business checks**.

### 23.3. Do not lift quarantine just because traffic drops

Falling flow DENY rates can mean **the attacker paused, the host went offline, the agent stopped logging, or the blocking rule worked**; they do not prove malware is gone. Release criteria require **forensic assessment, clean build/patching, credential resets, entitlement reviews, policy validation, and approver sign-off**.

### 23.4. Preparing for long-duration isolation

A host awaiting DFIR/legal review may stay quarantined for days. Maintain **adequate patch/log retention, credential expiry monitoring, protected backup data, and periodic exception reviews**; never let a quarantine network degrade into a "new trusted zone" with broad Internet and default admin access.

## 24. Complete runbook: isolating a host or subnet

A strong runbook defines **inputs, authorities, decision points, enforcement mechanisms, effectiveness checks, fallbacks, and exit criteria**. Never turn it into a one-size-fits-all shell script: network architecture, OS, CNI, cloud, and investigative goals vary.

### 24.1. Lifecycle flowchart

~~~mermaid
flowchart TD
    A["Detection/alert/incident intake"] --> B["Validate evidence, asset identity, scope"]
    B --> C{"Urgent active compromise?"}
    C -- "Yes" --> D["Emergency containment authorization"]
    C -- "Uncertain" --> E["Targeted evidence and risk assessment"]
    D --> F["Choose minimal effective PEP / quarantine tier"]
    E --> F
    F --> G["Preserve evidence and record change"]
    G --> H["Apply host/zone/network/identity controls"]
    H --> I["Read back policy + test DENY/ALLOW"]
    I --> J{"Effective and business SLI acceptable?"}
    J -- "No" --> K["Escalate, narrow/fix policy, safe rollback"]
    K --> I
    J -- "Yes" --> L["Monitor, investigate, eradicate, rebuild"]
    L --> M{"Recovery criteria and approval satisfied?"}
    M -- "Not yet" --> L
    M -- "Yes" --> N["Canary restore + validate access and DENY baseline"]
    N --> O["Close incident + postmortem + rule cleanup"]
~~~

### 24.2. Phase 0 — Intake and signal validation

**Minimum fields:** incident ID, reporter, current business impact, affected asset IDs, observed flows, UTC timestamps, source confidence, telemetry quality/coverage, criticality. Avoid changing subnet routing over a raw "suspicious IP" alert lacking identity/time mapping or urgent proof.

**Signals warranting rapid containment:** verified ransomware worm lateral movement, active exfiltration from sensitive assets, compromised privileged management endpoints, confirmed malware capable of remote propagation, or ongoing unauthorized admin sessions. Emergency policy may authorize acting before full forensic collection finishes.

### 24.3. Phase 1 — Choose scope and enforcement

Pick the **smallest scope that severs the dangerous path**:

1. A specific **destination/protocol** when the malicious path is precisely known and the host must stay live for investigation.
2. A **host/VM/Pod** when the compromised asset is identified.
3. A **security group/segment/subnet** when multiple hosts are affected or source attribution cannot keep pace.
4. **Cross-zone emergency deny** when worm/compromise is spreading widely and the IC accepts the business impact.

Specify exact **host ID, interface/port, source/destination, direction, IPv4/IPv6, route, NAT, and allowed DFIR/management paths**. Bind every scope to a **reassessment window and accountable owner**.

### 24.4. Phase 2 — Preserve evidence

Prioritize **EDR timelines, process/network metadata, active sessions, memory if appropriate and safe, firewall/flow logs, and identity/cloud audits**. For high-confidence compromises, **do not delay containment to collect more evidence if harm is escalating**. Capture pre/post-change states and secure evidence storage.

### 24.5. Phase 3 — Deploy controlled changes

- **Host:** EDR isolation, host firewall, or external switch/hypervisor/cloud policy if the host is untrusted.
- **Subnet:** firewall/ACL/VRF/VLAN quarantine, checking intra-subnet L2 and multi-point routing.
- **Cloud:** SG/NSG/NACL/routes after reviewing stateful semantics, shared objects, and attachments.
- **Containers:** CNI/NetworkPolicy/mesh policies; never use cordon/drain as isolation.
- **Remote access:** ZTNA/VPN session revocation, IdP/credentials, server-side token enforcement.

Always keep an **independent rollback path** when a change could sever management access: console/OOB management or pre-approved JIT break-glass, depending on the asset.

### 24.6. Phase 4 — Verify effectiveness

1. Read back **effective policy and status** at the PEP.
2. Attempt a **new harmless connection** from the target source to a forbidden destination (only where authorized).
3. Check **existing sessions** per requirements and vendor state semantics.
4. Confirm via **destination/application audits** that zero unauthorized successes occurred post-cutoff.
5. Check **sibling routes, same-VLAN, IPv6, VPN/overlays, and private endpoints** per inventory.
6. Confirm **authorized DFIR/remediation and clean app flows** remain ALLOWED.
7. Monitor **business SLIs** and collateral-deny logs; ticket any unknown paths.

### 24.7. Phase 5 — Investigate, eradicate, and recover

1. Establish **root cause/initial access, persistence, compromised accounts/tokens, and data impact** from evidence.
2. **Rebuild/patch** affected hosts/workloads from trusted sources commensurate with risk.
3. **Revoke/rotate credentials** and tighten IAM/RBAC/resource policies if needed.
4. Verify **vulnerability fixes, EDR health, service owner approvals**, dependencies, and HA.
5. Recover incrementally via **canary/limited scope**, validating both business ALLOW and unauthorized DENY first.
6. **Retire temporary investigation exceptions** on schedule; record rollback hashes/changes.
7. Document **timeline, detection gaps, containment effectiveness, false positives, remaining risks, and postmortem**.

### 24.8. Shift handoff template

~~~text
CASE ID / IC / TIME UTC:
Threat hypothesis + confidence:
Affected identities / host IDs / subnet CIDRs:
Active containment: EDR, NAC, SG, firewall, NetworkPolicy, IAM:
Policy version, attachment points, IPv4/IPv6, bypass review:
Observed unauthorized DENY and business ALLOW evidence:
Active sessions and credentials still pending revocation:
Essential exceptions and expiry:
App/service SLO, user impact, data/forensic status:
Pending investigation, owner, next review, escalation path:
Recovery criteria and named approvers:
~~~

### 24.9. Responding when containment causes an outage

If a critical app fails after a change, do not open **ANY/ANY** for an "instant fix." Pinpoint the **DENY point**, fix the **exact destination/protocol** or fail over to clean replicas, and weigh business urgency with the IC. If a rollback is unavoidable, ensure the **attacker path is blocked via an alternate control** or a time-boxed risk acceptance exists. Audit every exception.

## 25. Case study A — Endpoint with ransomware suspected of spreading over SMB

**Hypothetical scenario:** An enterprise laptop triggers EDR detection for encrypting malware opening multiple connections to Windows file servers over file-sharing protocols. Several machines on the same VLAN record bursts of failed access; SOC has not yet confirmed data modification. Never execute real malware for testing.

### 25.1. Threat and scope

~~~mermaid
flowchart LR
    X["Compromised laptop"] --> L["User VLAN / local switching"]
    L --> F["Shared file server"]
    L --> A["AD/identity infrastructure"]
    L --> U["Other endpoints"]
    SOC["SOC/EDR"] -. "Contain command" .-> X
    NAC["NAC/switch policy"] -. "Quarantine access port" .-> L
~~~

**Hypothesis:** Lateral movement / unauthorized file activity. **Unverified:** whether every host on the VLAN is infected, malware succeeded over SMB, or user credentials were stolen.

### 25.2. Initial decisions

1. Verify **agent ID, endpoint, switch port/SSID, IP/MAC + DHCP history, and affected shares**.
2. If the EDR alert is credible, apply **host isolation** and check management telemetry.
3. If host kernel/EDR tampering is suspected, add **NAC/switch/host-external firewall** enforcement.
4. If multiple endpoints are spreading, the IC weighs **temporary east–west SMB deny** or user-VLAN quarantine after dependency review.
5. Concurrently inspect **AD credentials, endpoint processes, and file-server access audits**, scaling incident severity to actual harm.

### 25.3. Verification data

| Question | Evidence |
| --- | --- |
| Is the laptop still opening new SMB connections? | Switch/firewall/EDR flow logs, controlled harmless probes |
| Are unauthorized file-server actions continuing? | Server object access/SMB logs, data owner confirmation |
| Do other devices show matching signs? | EDR fleet search, NAC telemetry, network flows |
| Was the user's credential used off-host? | AD/IdP/Kerberos/VPN logs, privileged session audits |
| Did quarantine block the log collector? | EDR heartbeat, SOC evidence ingestion |
| Are clean services experiencing collateral denies? | File server SLIs, authorized client tests |

### 25.4. Recovery

Never return the laptop to the VLAN merely because the **malware process stopped**. Require **forensic review, approved rebuild/patching, credential resets, clean EDR posture, user access audits, and network allow/deny regression tests**. If files were encrypted, coordinate with backup/data owners to restore and verify integrity.

**Lesson learned:** When the source is identified, **host isolation is the first lever**; if multi-host spread is evidenced, expand containment along the threat path without blindly blocking the whole enterprise on one alert.

## 26. Case study B — Cloud web VM suspected of exfil, but sharing a security group

**Hypothetical scenario:** An EC2-like web VM is suspected of sending large data volumes to an unapproved external destination. The VM belongs to **security group `app-prod-shared`** alongside 40 servers, plus a second ENI attached to a storage network.

### 26.1. Risk of editing the shared SG

Removing outbound ALLOW from the shared SG **cuts 40 servers** from DBs/KMS/updates simultaneously. Blocking only a public IP at the Internet gateway still leaves the VM able to hit storage/private endpoints and ignores stolen IAM credentials. You need a **targeted instance/ENI policy**.

### 26.2. Evidence-based plan

1. Verify **instance/ENI IDs, all attached SGs, private/public IPs, instance profile/IAM role, subnets, region, and owner**.
2. Inspect **VPC flow semantics, NAT mappings, app/DB/object storage audits, and out-of-band console access**.
3. Attach a **dedicated quarantine policy** to the exact asset using provider-supported semantics, or enforce via external network firewall/instance isolation if SG changes do not guarantee DENY.
4. Inspect **existing connections**, temporary IAM sessions, multi-ENI/storage paths, and private endpoints.
5. Keep approved **forensic/EDR egress** if safe, logged and time-boxed.
6. Verify **all 40 clean servers** remain ALLOWED, the suspect VM is DENIED toward data/Internet, and app capacity suffices.

### 26.3. Sample runbook outcome

~~~text
Affected: web-vm-07 / ENI-a / ENI-b
Unchanged: 40 other instances sharing original SG
Unauthorized destinations: blocked at verified enforcement point
External API credential use: separately disabled/reviewed by IAM owner
Forensic evidence: snapshots/logs protected in separate account/zone
Business: load balancer reroutes to clean web replicas
Remaining: private endpoint and active-session checks
~~~

**Lesson learned:** In the cloud, **SG attachment and identity scope** matter more than rule names. Isolating the exact instance/ENI and revoking credentials limits blast radius without breaking shared groups blindly.

## 27. Case study C — Multiple Pods in one namespace suspected of lateral movement

**Hypothetical scenario:** Kubernetes namespace **`orders-prod`** hosts several microservices. A Pod in the Orders Deployment triggers a runtime alert and connects to services outside the expected service graph. Pod traffic uses CNI and service mesh mTLS; several Pods use **`hostNetwork`** and DNS uses **NodeLocal DNSCache**.

### 27.1. What to determine

- Is the alert bound to **Pod UID, namespace, node, ServiceAccount, and image digest**, or only Pod IP?
- Do sibling Pods/replicas show the same behavior?
- Do existing NetworkPolicies already contain **ALLOW all** or CNI-specific rules?
- Is there **mesh peer authorization** blocking unauthorized RPCs, or only mTLS authentication?
- Are **`hostNetwork`, metadata, runtime sockets, or shared volumes** acting as bypasses?
- Did Pod compromise expose a **ServiceAccount token or cloud credential**?

### 27.2. Narrow-scope plan

1. Inspect **effective CNI policies and existing NetworkPolicies** matching selected Pod labels/identities.
2. Consider **targeted Pod quarantine** if only one Pod is affected and selectors can be stabilized.
3. If multiple Pods or the namespace are compromised, prepare **namespace isolation** with approved DNS/EDR/mesh exceptions or narrower CNI rules.
4. Deny **unauthorized peer identities** in mesh/server-side policies and inspect active connections.
5. Account for **controller auto-recreation** and image/config integrity before deleting/evicting Pods.
6. Check for **node-level compromise**; if present, isolate the node at the network/host layer beyond NetworkPolicy.

### 27.3. Catching the "created default-deny only" mistake

An admin creates a **default-deny** policy for Pods, while an **`allow-all-egress`** policy still selects the same Pods. In standard NetworkPolicy, ALLOW rules combine additively, so traffic keeps flowing. Remediation requires **reviewing all effective policies and running data-plane tests** rather than assuming default-deny wins.

### 27.4. Expected test results

| Test | Expected |
| --- | --- |
| Suspected Pod → unauthorized internal service | DENY |
| Suspected Pod → metadata/STS outside approved path | DENY or restricted per incident policy |
| Suspected Pod → authorized DFIR agent | ALLOW if exception approved |
| Clean Orders replica → Payments API | ALLOW with proper mTLS and app authZ |
| Dev namespace → Production service admin RPC | DENY |
| IPv6/hostNetwork/NodeLocal paths | No undocumented out-of-scope bypass |

**Lesson learned:** Kubernetes isolation requires understanding **Pod lifecycle, CNI semantics, and workload identity**. NetworkPolicy, cordon/drain, mTLS, and IAM each serve distinct roles; no single control closes every path alone.

## 28. Case study D — Database subnet and the risk of breaking quorum

**Hypothetical scenario:** Three production database nodes form a consensus cluster alongside storage replication and a backup network. SOC spots a credential-theft alert on one node; the firewall team proposes **DENYing the entire DB subnet** to be safe.

### 28.1. Potential impact

Isolating the whole subnet risks:

- Loss of DB replication/cluster membership; **quorum** may fail depending on topology requirements.
- Payments/orders apps losing both reads and writes, causing timeouts and queue backlogs.
- Severing backup/storage/monitoring traffic, blinding recovery and evidence.
- Failing nodes reconnecting or self-electing leaders, causing availability faults or split-brain depending on the DB engine.
- Leaving attack surface open outside the DB subnet if **stolen credentials** were already exfiltrated.

### 28.2. How to narrow the scope

1. **IC + DBA/SRE + IAM + Network** identify the suspected node, credential, and operation.
2. Preserve **forensic evidence** and evaluate **failover to clean nodes** per product architecture.
3. If one node is affected, prioritize **narrow node/ENI isolation** paired with role/credential rotation—**do not shut down every node**.
4. If the entire cluster is compromised, invoke an owned **business continuity/DR decision**, assessing data integrity and recovery points.
5. Never let a compromised node retain **database admin/session credentials** merely to make the cluster look healthy.
6. Test **clean app connectivity, quorum state, replication lag, read/write SLIs**, and unauthorized DENYs.

### 28.3. Lesson learned

**Mis-scoped containment can trigger an availability crisis worse than the initial risk.** Yet fear of downtime must never leave an attacker accessing a Prod database: take **authorized decisions, narrow controls, or DR actions** backed by clear evidence.

## 29. Offline Python lab: simulating host isolation vs subnet quarantine

The lab below uses **Python 3.10+ with synthetic in-memory topology and connections**. It **reads no files, opens no sockets, makes no cloud/Kubernetes calls, touches no firewalls, scans no networks, and affects no live systems**. Its purpose is to compare **scope, unauthorized DENYs, and collateral business impact** so learners see why an incident may favor host-level over subnet-level isolation.

### 29.1. Model

There are four groups:

- **app-07**: suspected compromised host in the Production app subnet.
- **app-08**: clean replica in the same subnet; still needs DB connectivity.
- **prod-db**: sensitive database service in another zone.
- **edr-hub** and **ir-jump**: approved endpoints communicating with the isolated host.

Assumptions:

1. **Host quarantine:** Blocks new flows touching **app-07**, except the exact two approved IR channels.
2. **Subnet quarantine:** Blocks new flows touching **any host** in `app-prod`, except the IR exceptions for `app-07`.
3. Distinguishes **blocked threat paths** from **blocked legitimate dependencies**.
4. **Does not simulate existing connection state, asymmetric routing, IPv6, NAT, protocol parsing, or policy unions.**

### 29.2. Simulation Python code

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Asset:
    asset_id: str
    zone: str
    suspected_compromise: bool


@dataclass(frozen=True)
class Connection:
    source: str
    destination: str
    channel: str
    business_required: bool
    threat_relevant: bool


ASSETS = {
    "app-07": Asset("app-07", "app-prod", True),
    "app-08": Asset("app-08", "app-prod", False),
    "prod-db": Asset("prod-db", "data-prod", False),
    "edr-hub": Asset("edr-hub", "soc", False),
    "ir-jump": Asset("ir-jump", "soc", False),
    "internet": Asset("internet", "external", False),
}

FLOWS = [
    Connection("app-07", "prod-db", "DB", False, True),
    Connection("app-07", "internet", "HTTPS", False, True),
    Connection("app-07", "edr-hub", "EDR_MGMT", False, False),
    Connection("ir-jump", "app-07", "IR_MGMT", False, False),
    Connection("app-08", "prod-db", "DB", True, False),
]


@dataclass(frozen=True)
class ContainmentPlan:
    name: str
    scope: str  # "host" or "zone"
    target: str
    allow_ir_exceptions: bool


def affected_assets(plan: ContainmentPlan) -> frozenset[str]:
    if plan.scope == "host":
        if plan.target not in ASSETS:
            raise ValueError("Unknown host")
        return frozenset({plan.target})
    if plan.scope == "zone":
        result = frozenset(
            a.asset_id for a in ASSETS.values()
            if a.zone == plan.target
        )
        if not result:
            raise ValueError("Unknown or empty zone")
        return result
    raise ValueError("Unsupported scope")


APPROVED_EXCEPTION_PAIRS = frozenset({
    ("app-07", "edr-hub", "EDR_MGMT"),
    ("ir-jump", "app-07", "IR_MGMT"),
})


def outcome(plan: ContainmentPlan, flow: Connection) -> str:
    affected = affected_assets(plan)
    touches_isolated_asset = (
        flow.source in affected
        or flow.destination in affected
    )
    if not touches_isolated_asset:
        return "ALLOW_UNCHANGED"

    key = (flow.source, flow.destination, flow.channel)
    if plan.allow_ir_exceptions and key in APPROVED_EXCEPTION_PAIRS:
        return "ALLOW_IR_EXCEPTION"
    return "DENY"


def summarize(plan: ContainmentPlan) -> dict:
    denied = [f for f in FLOWS if outcome(plan, f) == "DENY"]
    denied_required = [f for f in denied if f.business_required]
    denied_threat = [f for f in denied if f.threat_relevant]
    return {
        "scope": sorted(affected_assets(plan)),
        "denied_threat_flows": len(denied_threat),
        "denied_business_flows": len(denied_required),
        "approved_ir_flows": sum(
            outcome(plan, f) == "ALLOW_IR_EXCEPTION"
            for f in FLOWS
        ),
    }


host_plan = ContainmentPlan(
    name="isolate-one-host",
    scope="host",
    target="app-07",
    allow_ir_exceptions=True,
)
subnet_plan = ContainmentPlan(
    name="isolate-app-zone",
    scope="zone",
    target="app-prod",
    allow_ir_exceptions=True,
)

for plan in (host_plan, subnet_plan):
    print(plan.name, summarize(plan))

assert summarize(host_plan)["denied_threat_flows"] == 2
assert summarize(host_plan)["denied_business_flows"] == 0
assert summarize(host_plan)["approved_ir_flows"] == 2
assert summarize(subnet_plan)["denied_threat_flows"] == 2
assert summarize(subnet_plan)["denied_business_flows"] == 1
assert outcome(host_plan, FLOWS[-1]) == "ALLOW_UNCHANGED"
assert outcome(subnet_plan, FLOWS[-1]) == "DENY"
~~~

Expected output:

~~~text
isolate-one-host {'scope': ['app-07'], 'denied_threat_flows': 2, 'denied_business_flows': 0, 'approved_ir_flows': 2}
isolate-app-zone {'scope': ['app-07', 'app-08'], 'denied_threat_flows': 2, 'denied_business_flows': 1, 'approved_ir_flows': 2}
~~~

### 29.3. Interpreting the results

Both plans block the **two threat-relevant paths** from `app-07` in the model. However, the subnet plan also blocks **`app-08 → prod-db`**, a legitimate flow marked `business_required`. Thus, when evidence implicates only **`app-07`**, the host plan minimizes blast radius in this hypothetical topology.

**This result does not prove subnet quarantine is always wrong**: if the attacker already spread to `app-08` or disabled host-level enforcement, zone containment may be essential. Decisions depend on **threat urgency, host identity trust, hidden paths, technical enforcement coverage, and IC authority**.

### 29.4. Mandatory caveats when moving from lab to reality

1. **Static assets:** No DHCP/IP reuse, Pod rescheduling, cloud ENI lifecycles, or MAC spoofing.
2. **Simple flow set:** No return packets, session tracking, ACKs, NAT/conntrack, local L2, or multicast/ARP.
3. **No IPv6/VPN/alternate NICs:** Full coverage cannot be claimed when real topologies have multiple paths.
4. **No service dependency graph:** Real apps can have hundreds of dependencies beyond DBs.
5. **No IAM or secret state:** Network DENYs do not neutralize copied tokens.
6. **No timestamps/detection quality:** Code does not model threat certainty, stale telemetry, or flow sampling.
7. **No rule interactions:** Production involves SG allow unions, firewall rule ordering, NetworkPolicy additive semantics, and vendor quirks.
8. **No automation:** Does not push SGs, isolation ACLs, or touch live devices.
9. **No forensic preservation:** Lab data omits RAM/packet evidence and chain of custody.
10. **No business transaction semantics:** A permitted DB flow does not guarantee payments succeed.

### 29.5. Extension exercises

1. Add **criticality and `user_count`** to assets and compute a blast-radius score without treating it as an automatic decision.
2. Add **IPv4/IPv6 paths** and verify plans block both when required.
3. Simulate **existing connections** vs new connections under stateful vs stateless policies.
4. Add a **shared SG** across multiple instances and flag risky edits to shared policy objects.
5. Add an **alternate ENI/storage network** to expose host-plan bypasses.
6. Add **time-aware identity mappings** instead of static IPs.
7. Add **policy propagation timestamps** and effective DENY checks.
8. Add **approved expiring exceptions** ensuring exceptions cannot leak to other services.
9. Add **quorum nodes** and check DB availability impact before subnet-level isolation.
10. Add **evidence confidence** and `NO_DATA`, requiring human confirmation when coverage lags.
11. Separate **APPROVED vs APPLIED vs VERIFIED** rather than a single boolean flag.
12. Simulate **safe recovery** gated on clean image, credential rotation, and sign-off.

**Never feed offline model output directly into Production automation.** It exists to train responders on which questions to ask before isolating.

## 30. Containment and recovery test matrix

Test only on **lab/staging or authorized assets/systems** using harmless synthetic traffic. Disruption-prone actions such as **host isolation, subnet NACLs, VLAN/VRF switches, node quarantine, or connection-table flushes** require **approval, canarying, windows, and rollbacks**. Never run live port scans, malware traffic, or real exfiltration to prove a network is safe.

| Test ID | Scenario | Expected outcome / evidence |
| --- | --- | --- |
| IR-01 | Single host with high-confidence compromise | Choose host-level containment first if enforcement point suffices |
| IR-02 | Multiple subnet hosts showing rapid spread | IC evaluates zone containment and business dependencies |
| IR-03 | Asset with changing DHCP IP | Enforcement binds to device/asset, not reassigned IP |
| IR-04 | Public NAT IP shared across endpoints | Do not block all users over an unattributed actor |
| IR-05 | Host has both Wi-Fi and Ethernet | Isolation scope covers both interfaces as required |
| IR-06 | Host uses global IPv6 route | Equivalent IPv6 DENY, not IPv4-only |
| IR-07 | Host uses VPN split tunnel | VPN session/routes and backend tokens controlled separately |
| IR-08 | Host has cloud metadata/STS access | IAM/resource policies and metadata path evaluated |
| IR-09 | Console reports host EDR isolation succeeded | External network/data-plane DENY independently verified |
| IR-10 | EDR agent offline/tampered | External enforcement alternative and forensic plan ready |
| IR-11 | Isolation keeps EDR management channel | ALLOWs only verified endpoints, not arbitrary HTTPS |
| IR-12 | Wrong endpoint/agent ID selected | Preflight identity guard blocks wrong isolation |
| IR-13 | NAC moves laptop to quarantine role/VLAN | Reachability updates properly; DHCP/DNS/identity verified |
| IR-14 | Switch port is an uplink/trunk | Blast-radius guard prevents dropping hundreds of devices |
| IR-15 | Same-VLAN lateral connection | Switch/host/distributed control DENYs; router ACL alone insufficient |
| IR-16 | ARP/IPv6 ND/DHCP needed for quarantine net | Essential control-plane flows work within tight bounds |
| IR-17 | VM uses a shared security group | Shared object is not edited to break clean instances |
| IR-18 | VM has multiple ENIs | All paths attached to isolated host evaluated/tested |
| IR-19 | Stateful cloud SG with existing sessions | Provider semantics checked; actual session termination/deny verified |
| IR-20 | Stateless subnet NACL | Return-path/ephemeral ports handled without breaking management |
| IR-21 | Cloud private endpoint bypasses Internet FW | Resource/private network policies enforce properly |
| IR-22 | DR/secondary region uses alternate route | Equivalent coverage across regions; no bypasses left |
| IR-23 | L3 ACL blocks inter-VLAN but not L2 | Test documents same-subnet limit and supplemental control |
| IR-24 | Route leak between quarantine VRF and Prod | DENY at right L3/firewall point; no unauthorized route leaks |
| IR-25 | Asymmetric return path crosses another firewall | Rule/state/path audit conducted; no one-way assumptions |
| IR-26 | DENY rule shadowed by higher-priority ALLOW | Effective rule review detects shadowing |
| IR-27 | New TCP connection to DB from compromised host | DENY evidenced in firewall/DB logs |
| IR-28 | Pre-containment established DB session | Termination/restriction per incident policy evidenced |
| IR-29 | Clean same-subnet replica accesses DB | ALLOW preserves business under host-level containment |
| IR-30 | Full subnet quarantine blocks clean replica | Collateral impact predicted/approved or scope narrowed |
| IR-31 | Host cannot resolve DNS after quarantine | Controlled exception checked; never open DNS any/any |
| IR-32 | EDR/DFIR collector loses heartbeat | Visibility loss distinguished from host safety |
| IR-33 | Suspected root/kernel compromise on host | Do not rely solely on host firewall/EDR status |
| IR-34 | Targeted Kubernetes Pod quarantine | Exact Pod identity/labels/UID and CNI data-plane DENY |
| IR-35 | Kubernetes default-deny plus allow-all policy | Test exposes NetworkPolicy additive ALLOW behavior |
| IR-36 | Kubernetes node merely cordoned | Never marked "isolated" while Pod networking remains open |
| IR-37 | Pod rescheduled with new identity | CNI/mesh policy still blocks compromised scope |
| IR-38 | `hostNetwork`/NodeLocal path in cluster | Do not assume standard NetworkPolicy covers every path |
| IR-39 | mTLS peer identity revoked | New peer requests DENIED; existing sessions assessed |
| IR-40 | VPN user disabled while API JWT stays valid | Resource-server revocation and direct origin bypass checked |
| IR-41 | Stolen cloud STS credential | Host isolation never treated as credential revocation |
| IR-42 | Quarantined VM still holds grants via shared SG | Effective attachment and all SG rules audited |
| IR-43 | BMC/out-of-band management | Only approved incident access; host admin paths not overlooked |
| IR-44 | Separate storage/backup network | Evaluated for bypasses or data loss |
| IR-45 | DNS record deleted while direct IP works | Detection does not treat DNS absence as proof of containment |
| IR-46 | Flow log arrives post-isolation | Event time vs ingestion time separated before claiming bypass |
| IR-47 | Collector loses IAM/KMS write permissions | Treated as data-quality incident, not zero traffic |
| IR-48 | Cloud/VM snapshot cloned in unsafe network | Forensic clone kept strictly in isolated evidence environment |
| IR-49 | Memory dump holds tokens/private keys | Evidence vault/RBAC/retention enforced; raw secrets kept out of tickets |
| IR-50 | User/shared NAT carries legitimate traffic | Security deny stays narrow, avoiding broad false outage |
| IR-51 | High-confidence malware actively exfiltrating | Fast emergency path with properly logged evidence/approvals |
| IR-52 | Low-confidence anomaly unconfirmed as compromise | Do not auto-block subnet; triage and collect targeted evidence |
| IR-53 | SOAR receives spoofed or duplicate alert | Source verification and idempotency prevent stacked ACLs |
| IR-54 | Automation targets core DNS/IdP subnet | Protected-object/approval guard prevents collateral outage |
| IR-55 | Changes ACKed while packets still pass | Effective data-plane validation catches missing enforcement |
| IR-56 | App healthy pre-change, gRPC fails post-containment | Business SLI/connection-dependency triage and safe fix |
| IR-57 | DB quorum threatened by subnet block | DBA/IC approves failover or narrow scope instead of blind cut |
| IR-58 | Compromise resolved | Clean rebuild, secret rotation, sign-off before restoration |
| IR-59 | Host scans "clean" while leaked account stays valid | Backend/IAM revocation remains mandatory |
| IR-60 | Network restored while exception ACL stays active | Exceptions retired; unauthorized DENY and desired ALLOW verified |
| IR-61 | Multi-day incident | Exception TTLs/reviews, EDR evidence health, and ownership sustained |
| IR-62 | Recovery occurs at cross-region DR site | Effective policies and restored security posture match |
| IR-63 | Firewall rule updated while app uses direct peering | Alternate-path test catches unaddressed bypass |
| IR-64 | Wi-Fi/4G/cellular active after NAC quarantine | Device/session revocation enforced; NAC not treated as global lock |
| IR-65 | Mesh mTLS cert still usable after Pod isolation | Peer deny/credential rotation/active session checks performed |
| IR-66 | Detection alert auto-resolves after network drop | Does not mean malware eradicated; incident remains open |
| IR-67 | IC requests early restore due to SLO | Audited risk acceptance/compensating control; no unbounded ANY/ANY |
| IR-68 | Subnet mixes production and tenant data | Inventory, classification, and blast-radius review prior to quarantine |
| IR-69 | Host runs critical workloads/hypervisor | Shared uplink/host never isolated without impact approval |
| IR-70 | Authorized DFIR channel traverses shared proxy | Verified free of unauthorized proxy tunneling/egress paths |

### 30.1. Standard test record

~~~text
TEST ID / INCIDENT ID / CHANGE ID:
ENV / ACCOUNT / REGION / VPC / VLAN / SUBNET / HOST ID:
DETECTION SOURCE, CONFIDENCE, TIME UTC:
APPROVER / OPERATOR / TEST OWNER:
PEP (EDR/NAC/FIREWALL/SG/NACL/CNI/APP) AND POLICY VERSION:
SOURCE/DESTINATION / IP FAMILY / PROTOCOL / DIRECTION:
THREAT-RELEVANT EXPECTED DENY:
BUSINESS-REQUIRED EXPECTED ALLOW:
NEW CONNECTION RESULT / EXISTING SESSION RESULT:
PEP RULE READBACK / NETWORK FLOW LOG / DESTINATION AUDIT:
CONTROL-PLANE ACK TIME / DATA-PLANE ENFORCEMENT TIME:
ALTERNATE NETWORK PATH TESTS / UNVERIFIED PATHS:
EDR/SIEM AVAILABILITY / DATA QUALITY:
SERVICE SLO / COLLATERAL IMPACT:
ROLLBACK/TRUSTED RECOVERY/EXCEPTION EXPIRY:
RESULT: PASS / FAIL / PARTIALLY_VERIFIED / NOT_TESTED:
REMAINING RISK / OWNER / NEXT REVIEW:
~~~

### 30.2. Three-way verification

**At a minimum, prove all three:** (1) unauthorized traffic from the affected asset to sensitive targets is **DENIED**, (2) essential traffic from clean services or secure DFIR channels is **ALLOWED**, and (3) alternate paths are **tested or recorded as UNKNOWN**. Simply reading a firewall rule in config is insufficient.

### 30.3. Testing must never create a new incident

Do not flood networks, scan third-party assets, deploy real malware, or ship customer data to prove denies. Use **test services, synthetic tokens, harmless connection probes, and labs**. In Production, every active test requires **scope/approval**, an emergency rollback ready, and application SLI monitoring.

## 31. Common misconceptions about network containment

| Misconception | Accurate understanding |
| --- | --- |
| "Isolating a host removes the malware." | Containment limits connectivity; eradication and recovery are separate phases. |
| "Deleting a Pod/VM revokes all tokens." | Credentials and cloud sessions may remain accepted by backends. |
| "Cannot ping means fully isolated." | ICMP differs from TCP/UDP, local routes, existing sessions, and IPv6. |
| "Cutting Internet stops all lateral movement." | East–west traffic inside VLANs/clusters/private nets keeps flowing. |
| "Blocking inbound stops exfiltration." | Egress or existing connections may still remain open. |
| "Blocking outbound stops lateral movement." | Remote ingress paths, permitted proxies, and local L2 still matter. |
| "Router ACL blocks all traffic in the same VLAN." | Same-L2 switched traffic can bypass the router entirely. |
| "A subnet contains only suspect hosts." | It often holds shared services and clean workloads. |
| "One public IP equals one attacker machine." | NAT/VPN/CDN/shared addresses aggregate multiple identities. |
| "Current Pod IP tells who used it yesterday." | IPs recycle; check historical Pod UID/asset mappings. |
| "One security group attaches to one VM." | Shared groups can cover many instances/ENIs. |
| "Editing a security group kills active sessions instantly." | Stateful tracking and enforcement timing depend on the provider. |
| "Stateless Network ACLs auto-allow return packets." | Return paths and ephemeral ports must obey stateless semantics. |
| "Changing VLAN blocks all host NICs." | Wi-Fi/secondary NICs/VPNs/cellular paths may remain active. |
| "A VRF named quarantine cannot reach Prod." | Route leaks, shared services, and transit/peering can bridge VRFs. |
| "Blocking IPv4 suffices since clients prefer IPv4." | IPv6/dual-stack routes and AAAA records can bypass IPv4 rules. |
| "Deleting DNS records makes a host unreachable." | Direct IPs, cached DNS, DoH, and alternate resolvers still work. |
| "Kubernetes cordon is network isolation." | Cordon stops new scheduling; running Pod traffic continues. |
| "Draining a node neutralizes compromised workloads." | It may reschedule the Pod/image/secrets onto a clean node. |
| "Default-deny NetworkPolicy always beats allow-all." | Standard ALLOW NetworkPolicies combine additively. |
| "Service mesh mTLS guarantees all traffic hits the proxy." | Excluded paths, `hostNetwork`, ambient/no-sidecar, or CNI bypasses exist. |
| "Valid mTLS cert means Pod is uncompromised." | A compromised process can abuse its valid identity. |
| "EDR isolation stays safe under attacker kernel root." | Agent/host controls can be tampered with; external enforcement is needed. |
| "EDR offline proves the attacker killed it." | Could also be network policy, agent bug, or telemetry gap. |
| "EDR isolation ACK proves flows stopped." | Effective data-plane/server-side validation is still required. |
| "Rising firewall DENY hits mean malware is still running." | Clean app retries or health probes also generate hits. |
| "Flow log arriving post-change means rule bypass." | Event time and ingestion time can diverge. |
| "All port 443 traffic is safe HTTPS." | Port does not prove protocol/identity; proxy tunneling can occur. |
| "Allowing ANY DNS/HTTPS for EDR is a minor exception." | Leaves wide exfiltration paths open; restrict to verified endpoints. |
| "Blocking API IP equals revoking IAM." | Attacker can replay tokens from other IPs/hosts. |
| "Powering off is the best way to keep evidence." | Forfeits RAM/sockets/volatile state; weigh severity and forensics. |
| "Memory dumps can go in ordinary tickets." | Often contain keys, tokens, and PII; use encrypted vault/RBAC. |
| "Disk snapshots capture memory state." | Disk snapshots omit volatile memory and have consistency limits. |
| "Collect all evidence before isolating." | High-confidence active harm may demand immediate containment. |
| "Blocking the whole subnet is safer than blocking one host." | Collateral outages or quorum loss can worsen the crisis. |
| "Business-critical systems can never be isolated." | Emergency actions/DR may be needed under proper approval and scope. |
| "One firewall-blocked connection proves the app is safe." | Alternate paths, cached tokens, and app authorization remain. |
| "An IP allowlist proves user identity." | NAT/IP reuse is no substitute for cryptographic session/workload identity. |
| "Missing SIEM alerts mean containment succeeded." | Lost collectors or revoked permissions create blind spots. |
| "High anomaly scores can auto-cut any subnet." | Needs confidence, blast-radius guards, approval, scope, and rollback. |
| "To fix an outage, leave ANY/ANY open long-term." | Exceptions must be time-boxed, owned, and preserve threat denies. |
| "Host traffic dropped to zero means safe to restore." | Host could be offline or collector broken; fix root cause/credentials first. |
| "Restoring the network finishes the incident." | Recovery includes clean state, entitlements, data integrity, SLOs, and postmortem. |

## 32. Review questions and scenario exercises

1. **How does containment differ from eradication?** Containment curbs ongoing risk; eradication removes root causes and persistence.
2. **When choose host isolation?** When the compromised source is identified and host/external enforcement cleanly blocks threat paths.
3. **When consider subnet containment?** When multiple hosts in a zone are affected or a fast-spreading threat outpaces host-level scoping.
4. **Why require IC approval?** Subnet/zone actions affect safety, business continuity, identity, and logging.
5. **Why is ping insufficient for verification?** It tests only one protocol/path, missing existing TCP, UDP, and IPv6.
6. **What are EDR isolation's limits?** Agent health/tampering, interface coverage, exceptions, and active-session semantics.
7. **Why does external enforcement matter under kernel compromise?** Attackers can tamper with host firewalls or agents.
8. **What can NAC isolation change?** VLAN, role, DHCP lease, IP, route, and network reachability.
9. **How do trunk ports differ from access ports during response?** Blocking a trunk disconnects many downstream devices, creating a huge blast radius.
10. **Why do gateway ACLs miss same-VLAN hosts?** Local L2 traffic traverses switches directly without crossing the gateway.
11. **Why are shared SGs dangerous?** Editing a shared SG impacts unrelated instances outside scope.
12. **What must stateless NACLs account for?** Return traffic, ephemeral ports, both directions, and routes.
13. **If a cloud instance is network-isolated, do copied STS tokens expire?** Not automatically.
14. **Does a default-deny NetworkPolicy override other ALLOWs?** Not under standard additive semantics.
15. **Do cordon/drain replace node isolation?** No; drain can even reschedule a compromised workload onto a clean node.
16. **Why verify IPv6?** Alternate address families bypass IPv4-only policies.
17. **Does a missing DNS record mean a host is unreachable?** No; cached IPs, direct IPs, and private links remain.
18. **Which exceptions belong in a quarantine network?** Only approved, essential remediation/EDR/forensic/control paths.
19. **Why is a lost EDR heartbeat not certain proof of compromise?** Isolation itself or telemetry failures can stop heartbeats.
20. **Why keep event time separate from ingested time?** Prevents falsely diagnosing delayed log records as policy bypasses.
21. **Can an active TLS session survive a firewall change?** Yes, depending on stateful tracking and enforcement behavior.
22. **Why avoid blocking broad DNS/IdP/AD subnets unanalyzed?** It can break authentication, name resolution, and recovery itself.
23. **Why check database quorum?** Dropping nodes or subnets threatens cluster consistency and availability.
24. **How verify clean app flows?** Harmless synthetic app requests, DB/app logs, and business SLIs.
25. **Does one firewall DENY prove exfiltration stopped?** Only on that tested path/flow; check alternate paths and data logs.
26. **Should a ransomware-hit endpoint be rebooted immediately?** Weigh active harm, volatile evidence, business impact, and the incident plan.
27. **Who is affected by blocking a VPN proxy IP?** Many users/devices sharing that NAT/egress IP.
28. **Why must SOPs distinguish new vs existing connections?** Rule updates may leave already-established sockets running.
29. **Do missing logs mean DENY or UNKNOWN?** Usually UNKNOWN / coverage gap when data-plane evidence is absent.
30. **When may quarantine be lifted?** After forensic review, remediation, credential resets, validation, and policy-compliant approval.
31. **What is the role of an automated blast-radius guard?** Prevents a faulty alert or config from blocking excessive assets.
32. **If containment causes a business outage, what should you do?** Identify the essential flow, narrow scope or fail over to DR, keep unauthorized DENYs, and audit any exception.

### End-of-chapter capstone exercise

An enterprise operates **user networks, VPN/ZTNA, two app subnets, a Kubernetes cluster, a database subnet, DNS/AD, cloud private endpoints, and an Internet egress gateway**. The SOC receives three signals: a laptop triggers a verified malware alert, a Production Pod connects to an unfamiliar peer, and the DB subnet emits unexplained outbound flows.

Draft a **network incident containment plan** covering:

1. Asset inventory IDs, VLAN/subnet/VRF, IP families, NAT/ENI/Pod UIDs, and user/workload identities.
2. **Data flow and trust boundary** diagrams before and after containment for each target.
3. Selection of **host vs subnet/zone containment** based on confidence, severity, and business impact.
4. Exact **PEPs**: EDR/NAC/switches/firewalls/cloud SG/NACL/CNI/service mesh/VPN.
5. List of **denied flows and approved exceptions**, covering forward and return paths.
6. Checks for **same-subnet L2, alternate interfaces, IPv6, cloud private endpoints, and split tunnels**.
7. Protection for **DNS, IdP, SIEM, EDR management, and database quorum** per threat model without over-opening.
8. A **forensic evidence plan** and chain of custody, including volatile-data decisions where needed.
9. A **credential/session revocation plan**, covering cloud STS, VPN/ZTNA, Kubernetes ServiceAccounts, and mTLS.
10. A **test matrix** covering ALLOW/DENY, new vs existing flows, CNI/SG propagation, and app business SLIs.
11. Runbooks for **change approval, emergency containment, rollback, restoration, and postmortem**.
12. Proposed dashboard metrics for **effective containment latency, bypass risk, collateral denies, app SLOs, and telemetry coverage**.

**Grading criteria:** The design must protect **critical resources from potentially compromised actors** without collapsing the entire environment over one affected host. Decisions require **clear scoping, data-plane evidence, verification criteria, and signed-off recovery plans**. Never treat updating a firewall rule as the finish line.

## 33. Safe host or subnet isolation checklist

- [ ] Does the incident have an **ID, severity, evidence source, confidence, UTC timeline, and owner**?
- [ ] Have you distinguished **confirmed host compromise** from a single anomalous behavior signal?
- [ ] Is there an **incident commander/security approver** for containment scope and risk?
- [ ] Are assets identified via **EDR agent ID, instance/ENI, Pod UID, switch port, or ServiceAccount**, not just IP?
- [ ] Are **historical DHCP/NAT/Pod-IP mappings**, subnet CIDRs, and owners verified?
- [ ] Are **ingress/egress/east–west paths**, same-VLAN L2, and routing/peering mapped?
- [ ] Are **IPv4/IPv6, VPN/tunnels, Wi-Fi/alternate NICs, and metadata/private endpoints** inventoried?
- [ ] Is the chosen scope the **smallest effective boundary**, or backed by broad emergency approval?
- [ ] Are a **pre-change config snapshot**, rollback path, and emergency access policy ready?
- [ ] Have **volatile memory/processes/sockets, PCAPs, EDR, cloud/K8s/audit logs** been weighed?
- [ ] Does forensic evidence have **RBAC, encryption, retention, and checksums/chain of custody** where needed?
- [ ] Are **DNS/DHCP/NTP, IdP/AD, EDR/IR/SIEM, KMS, and storage/quorum** protected per use case?
- [ ] Does every exception specify **source/destination/port/protocol/window/owner/approval**?
- [ ] Are there zero overly broad **ANY/ANY, wildcard proxy, or arbitrary DNS/HTTPS** exceptions outside approved policy?
- [ ] Is EDR/host firewall coverage backed by an **external PEP** when the host cannot be trusted?
- [ ] If using NAC, have **switch access ports vs uplinks/trunks** and DHCP/VLAN effects been verified?
- [ ] If using firewalls, have **rule order, shadowing, state tables, NAT, and forward/return paths** been checked?
- [ ] If using VRFs/VLANs, have **route leaks, local L2 traffic, and shared services** been checked?
- [ ] If in cloud, have **shared SGs/NSGs, multi-ENI setups, NACL statefulness, and private endpoints** been verified?
- [ ] If in Kubernetes, have **CNI enforcement, additive policies, `hostNetwork`/NodeLocal, and Pod/controller lifecycles** been checked?
- [ ] If using VPN/ZTNA, have **active sessions, end-user/resource authorization, and copied bearer tokens** been addressed?
- [ ] Have related **IAM/STS, API keys, kubeconfig/ServiceAccounts, mTLS/PKI, and DB credentials** been evaluated?
- [ ] Is it clear that a **network DENY** does not revoke cloud/session/identity grants?
- [ ] Are **policy intent vs effective PEP readback** cleanly separated?
- [ ] Have **new denied connections and existing sessions** been tested with the right protocols?
- [ ] Have unauthorized flows across **IPv6/alternate interfaces/DR regions** been verified or marked UNKNOWN?
- [ ] Have **destination app/DB audits** confirmed zero unauthorized successes post-change?
- [ ] Are **clean workloads and approved IR/remediation channels** operating within SLO?
- [ ] Are **collector/EDR/SIEM heartbeats** healthy rather than mistaking NO_DATA for "safe"?
- [ ] Are **policy propagation and effective containment times** logged, not just API ACKs?
- [ ] Does automated containment enforce **source integrity, idempotency, blast-radius guards, kill switch, and approvals**?
- [ ] Are **quarantine exceptions/expiries** tracked and reviewed across multi-day incidents?
- [ ] Is there a plan for **forensic investigation, root cause, trusted rebuild/patching, and credential rotation**?
- [ ] Does recovery verify **app/data integrity, identity posture, and approvals** before returning hosts to normal zones?
- [ ] Are **canary restores**, legitimate ALLOW tests, and unauthorized DENY tests executed post-change?
- [ ] Have **obsolete exception/routing rules** been retired, and inventories and detection coverage updated?
- [ ] Does the postmortem record **collateral impact, blind spots, false positives, remaining risks, owners, and deadlines**?

**Conclusion:** **Isolating a host or subnet** is the discipline of severing risk propagation paths without blindly breaking clean systems. A sound response starts by **identifying the exact asset and threat path**, choosing proportional **host- or zone-level enforcement**, preserving **evidence and vital operational dependencies**, and **revoking potentially exposed credentials/sessions**. Always verify **L2/L3, ingress/egress, return paths, cloud/Kubernetes, IPv4/IPv6, and bypass channels**, distinguishing **applied configuration** from **unauthorized traffic actually being denied**. Restore normal access only after **root causes are fixed, privileges re-verified, legitimate flows confirmed working, and unauthorized paths confirmed blocked**.
