# Separating Management Paths and Data Paths: Secure Network Architecture, Reducing Lateral Movement, and Preventing Data Loss

Imagine an e-commerce system with APIs receiving orders, a database processing transactions, and servers operated by the operations team via SSH, administrative APIs, or cloud consoles. **Transaction data** must travel between business services; meanwhile, **administrative commands** can change routes, open firewalls, read logs, back up data, provision accounts, or shut down a server. If both types of traffic share the same access path, the same trust network, and the same broad network permissions, a compromised web application can become the starting point to reach management interfaces, alter egress policies, or establish unauthorized data transfer paths.

**Separating management paths and data paths** means designing **trust zones, connectivity routes, policy enforcement points, and identities** so that administrative traffic has an access path controlled independently from the application's data-processing traffic. Isolation can be implemented using **physical networks, VLANs, VRFs, firewalls, private endpoints, bastions/PAM, VPN/ZTNA, workload identities, and application-level access policies**. The degree of isolation depends on the threat model: logical separation may suffice for some systems; infrastructure with special requirements may need **out-of-band management** using independent hardware/networks.

In the **SECURITY_NETWORK_SECURITY** module, this lesson belongs to the **Egress Controls and Data Loss Prevention** chapter. The topic connects network segmentation, firewalls, VPN, NAC, DNS, IDS/IPS, cloud security, containers, Kubernetes, TLS/mTLS, and Zero Trust. The focus is not merely "putting SSH in another subnet", but **proving that business data has no open path to management interfaces, administrators do not use uncontrolled channels to transfer data, and every exception has an owner, identity, expiration, and test evidence**.

> **Design principle:** Path separation is a necessary condition to reduce blast radius, but **different subnets or VLANs do not automatically create a security boundary** if routing/firewalls, identities, administrative permissions, or backup paths still allow crossing. Conversely, "management" is not automatically safe traffic: consoles, backups, logs, cloud APIs, and technical support sessions can all carry sensitive data outward if left unmonitored.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **data plane, control plane, and management plane** and recognize where they may share infrastructure.
2. Classify **application data, admin commands, orchestration control, telemetry, backups, and break-glass traffic** by trust boundary.
3. Compare **in-band management** with **out-of-band (OOB) management**; identify when physical separation is needed and the limits of each model.
4. Diagram **trust zones, VLANs, VRFs, subnets, routes, security groups, and firewall rules** for a real-world system.
5. Design administrative paths through **bastion/PAM/ZTNA, MFA, device posture, just-in-time access, and session audit**.
6. Analyze risks across **BMC/iDRAC/iLO, hypervisors, storage consoles, cloud control APIs, Kubernetes API server, kubelet, and CNI**.
7. Prevent **workload/data networks from reaching management endpoints** via direct paths, NAT, peering, VPN, dual-stack, or an uncontrolled backup path.
8. Protect **DNS, NTP, PKI, logging, secrets, monitoring, and backup** flows without over-opening the network.
9. Combine path separation with **egress filtering, DLP, identity-aware authorization, and observability**.
10. Design **high availability, fail-closed/break-glass, change management, negative tests, and incident runbooks** while maintaining operability.

## 2. Data Plane, Control Plane, and Management Plane: Three Distinct Concepts

The three terms are often used interchangeably, yet they answer different questions:

| Plane | Primary Responsibility | Examples |
|---|---|---|
| **Data plane** | Forward packets or process data serving workloads/users | API requests, SQL, application payloads, packet forwarding, storage I/O |
| **Control plane** | Decide/orchestrate system state so the data plane can operate | Routing protocols, Kubernetes scheduler/controllers, SDN controllers, service discovery/config |
| **Management plane** | Administer, configure, update, operate, and monitor infrastructure | Admin SSH/API, cloud console/API, BMC, hypervisor manager, switch/firewall configuration, PAM |

A real system may place multiple functions on the **same node, NIC, network, or API**. For example, a Kubernetes API server serves both administrator operations and controller operations, so it may appear in both **control** and **management workflows**; classify according to **flow purpose and enforced permissions**, not a rigid label.

### Functional Illustration

~~~text
          MANAGEMENT PLANE
  Operator --> Bastion/PAM --> Admin API
                |               |
                | change/config |
                v               v
          CONTROL PLANE
       Controllers / Routing / Policy
                |
                | programmed state
                v
            DATA PLANE
       Client --> App --> Database
~~~

**A change from the management plane can affect the entire data plane**: for example modifying the `0.0.0.0/0` route, changing ACLs, or granting database read permissions. Therefore administrative ports require **stronger protection than ordinary business ports**, not simply moving from TCP/22 to another port number.

## 3. A "Path" Includes More Than Cables and CIDRs

In this lesson, an **access path** comprises:

1. **Principal/source:** which user, workload, device, service account, or agent initiates the connection.
2. **Entry point:** ZTNA broker, VPN, bastion, gateway, load balancer, proxy, or direct.
3. **Network path:** NIC, subnet, VLAN, VRF, route, peering, tunnel, firewall, and NAT.
4. **Destination/asset:** server, switch, firewall, BMC, database, cloud API, Kubernetes API, or storage.
5. **Transport/application protocol:** TCP/22 SSH, TCP/443 HTTPS API, TCP/3389 RDP, SNMP, gRPC, SQL, TLS, etc.
6. **Authentication/authorization:** MFA, mTLS, SSH certificate, PAM, RBAC, API scopes, database roles.
7. **Data exchanged:** commands, secrets, business payloads, logs, backups, telemetry, or configuration.
8. **Control and evidence:** allow/deny decisions, session recording, audit events, anomaly alerts, and revocation.

Two separated subnets with **any-to-any** routing between them can still form the same broad trust path. A dedicated VPN with a single admin account shared across all applications also fails the principle of least privilege.

### Control Principle

~~~text
User/Workload
    |
    v
Authenticate identity + endpoint posture
    |
    v
Authorize requested asset + action
    |
    v
Enforce exact route/protocol/port
    |
    v
Target verifies peer + operation rights
    |
    v
Audit event / session / data movement
~~~

**A routable path does not mean authorized.** An open TCP port does not prove the endpoint there authenticates the caller or restricts commands.

## 4. Why Separate: Threat Model and Blast Radius

Suppose a public API is compromised. If the application network has a route to **switch management, hypervisors, BMCs, or cloud credential endpoints**, the actor can attempt to pivot from application permissions to infrastructure administration permissions. On the other hand, if administrators can copy data directly to the Internet via an uncontrolled bastion host, the management path itself becomes a data exfiltration channel outside DLP policy.

| Scenario | Weakness if Paths Are Mixed | Separation Goal |
|---|---|---|
| **Compromised web API** | App subnet directly calls SSH/BMC/admin API | Block app→management, separate identities and endpoints |
| **Ransomware on admin laptop** | Admin machine has routes to every server and storage | ZTNA/PAM/MFA/JIT, dedicated admin workstation |
| **Exposed admin credential** | One key works across many devices | Individual identities, short-lived credentials, per-asset authorization |
| **Public admin console** | Internet has path to control-plane API | Private access paths, source restrictions, authentication |
| **Malicious backup/export** | Backup traffic shares public egress | Dedicated backup endpoints, encryption, RBAC, DLP/audit |
| **Misconfigured route or SG** | Management traffic exits through data Internet gateway | VRF/route guardrails, change review, monitoring |
| **Workload sends data via SSH tunnel** | Outbound SSH from app subnet to any IP | Block unapproved admin protocols and proxy bypass |
| **Data-plane DDoS** | Shared NIC/queue saturated, losing management reachability | OOB or dedicated capacity/path when needed |
| **Hijacked monitoring/log agent** | Telemetry path has broad access to many systems | Constrain collection APIs, one-way ingestion, and privilege |

**Do not assume the management plane is inherently "clean".** It holds higher privileges and can be attacked from admin laptops, CI/CD, vendor access, cloud IAM tokens, or management software.

## 5. In-Band Management and Out-of-Band Management

**In-band management** shares part of the network infrastructure with application data. It can still be separated by **VLAN/VRF/firewall and IAM**, but usually shares at least a set of NICs, switches, links, or bandwidth.

**Out-of-band management (OOB)** uses a **separate network path/hardware** dedicated to administration, capable of operating when the data network fails. A reliable OOB design may include a management switch, dedicated NIC/BMC, console server, protected by firewall, AAA, and recovery paths.

~~~text
IN-BAND
App Network ------ Shared Switch/Network ------ Server
                       |
                    Mgmt VLAN
                       |
                   Admin Proxy

OUT-OF-BAND (simplified)
Admin / Break-glass
         |
   Secure Mgmt Gateway
         |
   Dedicated Mgmt Switch
         |
      BMC / Console
      (separate link)

Data network uses independent production ports.
~~~

### Comparison

| Criterion | Segmented In-Band | OOB with Independent Infrastructure |
|---|---|---|
| **Cost/complexity** | Usually lower | Usually higher, requires separate hardware and operations |
| **Resilience during data network failure** | May be impacted via shared components | Better if properly separated with no shared failure domain |
| **Security boundary** | Depends on routing, VLAN/VRF, firewall, IAM | Adds separate physical path, still needs firewall/IAM |
| **Shared switch/NIC risk** | May remain | Reduced if switches/power/paths are separated |
| **BMC/console reachability** | Can run on mgmt VLAN | Usually sensible on dedicated OOB |
| **Monitoring and operations** | Must control policy drift | Must manage credentials, physical access, and OOB HA |

**OOB does not mean "just plug in the BMC port and done".** If the OOB gateway is public, BMCs use default passwords, or the admin VPN has full mesh routes, the security boundary can still be broken. "Separate NIC" also does not guarantee **separate switch, power, and route domain**.

## 6. Logical Separation: VLAN, Subnet, VRF, and Firewall

Common mechanisms serve different roles:

| Mechanism | What It Does | What It Does Not Guarantee |
|---|---|---|
| **VLAN** | Separates L2/broadcast domains per switch config | That all L3 traffic between VLANs is blocked |
| **Subnet/CIDR** | Defines IP address ranges and routing boundaries | User/workload authorization at the application layer |
| **VRF** | Separates routing tables and logical routing domains | Absence of route leaks, inter-VRF gateways, or misconfigured admin permissions |
| **Network firewall/ACL** | Controls source/destination/port/protocol and state per product | User identity or file contents if only L3/L4 |
| **SG/host firewall** | Restricts connections to NIC/host/workload | All paths through proxies/overlays |
| **VPN/IPsec** | Protects tunnels between authenticated endpoints | What an administrator is allowed to do on the endpoint |
| **ZTNA/PAM** | Decides access rights to apps/assets/sessions | Closing all routes if the backend remains public |
| **Service mesh/mTLS** | Peer workload identity, encrypts mesh traffic | End-user/object authorization |

### VRF and Route Leaking Risks

~~~text
VRF DATA                         VRF MANAGEMENT
10.20.0.0/16                     10.250.0.0/16
   |                                  |
   +---- L3 firewall / controlled ----+
        inter-VRF route (if needed)

Default expectation:
  DATA -> MANAGEMENT: DENY
  ADMIN GATEWAY -> MANAGEMENT: limited ALLOW
~~~

If a route leak is configured or a firewall allows **data subnet→management subnet any/any**, VRF separation no longer protects what the organization intends. Test **effective route plus effective ACL** from actual sources, rather than trusting diagrams alone.

## 7. Reference Architecture: Separating Data, Control, Management, and Backup

The following model uses **illustrative RFC 1918 address ranges** for demonstration, not a ready-to-deploy production design.

~~~text
                      Enterprise IdP / PAM
                              |
                Managed Admin Workstation
                              |
                   ZTNA / Admin VPN
                              |
                  Management Bastion / PEP
                              |
                     Firewall Mgmt Zone
                              |
               +--------------+---------------+
               |              |               |
         Network Devices   Server Admin    Cloud / K8s APIs
           Management      SSH/RDP/API       (private endpoints)
          10.250.10/24    10.250.20/24      10.250.30/24
               |
        Dedicated OOB optional

  ----------------------------------------------------------------
                  Controlled inter-zone boundaries
  ----------------------------------------------------------------

 External Clients
       |
  Public Ingress / WAF
       |
     App Zone               Data Zone
    10.20.10/24 --SQL----> 10.20.20/24
       |
       +-- approved DNS / PKI / telemetry via constrained routes
       |
       X-- no direct SSH/BMC/hypervisor/network admin endpoints

 Backup / Recovery Zone (10.240.0/16)
       ^
       | restricted service identity + data movement policy
       +-- approved backup agents / replication
~~~

### Why Not Merge Backup into the Management Zone?

Backup combines **administrative functions** with transporting **large volumes of sensitive data**. If a backup service with full database read access and full BMC control permissions sits in the same trust domain without separate policies, a single incident can compromise recovery capability as well. Therefore many systems isolate a **backup/recovery zone** or govern it as an independent flow from the management command plane.

### At Least Four Boundaries Are Required

1. **User/Internet → public application ingress**.
2. **Application → database/internal data services**.
3. **Admin identity → privileged management interfaces**.
4. **Workload/backup → external/private data destinations** with DLP/egress controls.

Do not open communication **across all zones** just because one app has a special dependency. Every exception must state **exact source, destination, protocol, identity, business purpose, and expiry**.

## 8. Inventorying Management and Data Assets

A separation design commonly fails when it lists server IPs but forgets **consoles, monitoring, hypervisors, firmware, cloud APIs, secret stores, and emergency access**.

| Asset Group | Data Path | Management Path to Define |
|---|---|---|
| **Web/API server** | HTTPS/API to clients/backends | SSH/WinRM/agent/admin API via bastion/PAM |
| **Database** | SQL/replication from app/DB peers | DBA console, privileged commands, backup control |
| **Network switch/router** | Production traffic forwarding | SSH/HTTPS API, NETCONF/gNMI, SNMPv3, console |
| **Firewall/VPN gateway** | Traffic forwarding/filtering | Config API/SSH, logging, policy deployment |
| **Hypervisor/VM platform** | VM vNIC traffic, storage I/O | Hypervisor management API/console |
| **BMC/iDRAC/iLO** | Not an application data endpoint | Power cycle, firmware, remote console/media |
| **Kubernetes cluster** | Pod↔Service, ingress/egress | API server, admission/controllers, kubelet/node access |
| **Cloud workloads** | VPC/VNet traffic, object storage | IAM/control-plane APIs, instance/SG/route operations |
| **Storage/backup** | Data backup/restore/replication | Snapshot/export/key/admin consoles |
| **Telemetry** | App metrics, logs, traces | Collector/config/control UI, privileged search/export |
| **PKI/secrets** | Token/cert issuance and distribution | CA admin/HSM/secret store privileged operations |

### Each Record Should Include

**Asset ID, owner, environment, trust zone, criticality, data classification, admin interface/ports, service identity, route, required source list, authentication method, recovery owner, and negative tests**. For cloud-managed services, do not assume a **public API endpoint** can be replaced by a private endpoint on every product; verify provider capabilities and IAM policies.

## 9. Allowed Flow Model: Policy from Source to Destination

Suppose there are four zones: **APP**, **DATA**, **MGMT**, and **BACKUP**, plus **ADMIN-ACCESS** and **DNS/LOGGING**. A valid flow requires an authorized source/destination **and** identity/policy.

| Flow ID | Source | Destination | Illustrative Protocol/Port | Result |
|---|---|---|---|---|
| **FL-01** | Public ingress gateway | Web app | TCP/8443 | Restricted ALLOW |
| **FL-02** | App workload | Database service | TCP/5432 | ALLOW from approved workloads |
| **FL-03** | Managed admin device | ZTNA/PAM gateway | HTTPS TCP/443 | ALLOW after MFA/posture |
| **FL-04** | Bastion/PAM identity | Server admin interface | SSH TCP/22 | ALLOW exact host, JIT |
| **FL-05** | Dedicated OOB gateway | BMC/console | Per device HTTPS/SSH | Restricted ALLOW |
| **FL-06** | Backup agent | Backup repository | Real protocol and port | ALLOW by service identity |
| **FL-07** | App workload | Management subnet | TCP/22, TCP/443, TCP/3389, or any | Default DENY |
| **FL-08** | Public Internet | BMC/hypervisor admin | Any | DENY |
| **FL-09** | Untrusted vendor VPN | Entire management subnet | Any | DENY |
| **FL-10** | App workload | Approved resolver/logging | UDP/TCP 53, telemetry port | Restricted ALLOW |
| **FL-11** | Management bastion | Arbitrary Internet storage | Any | DENY if outside policy |
| **FL-12** | Backup controller | Production DB restore operation | Privileged API | ALLOW only with approval |

**Ports are illustrative, not a pre-approved open list.** Many admin APIs use TCP/443, overlapping with business HTTPS; policy must distinguish **destination/identity**, rather than saying "block admin ports by blocking all 443".

## 10. Stateful vs Stateless and Return Packets

An administrative request from a bastion to an SSH server:

~~~text
Outbound:
  bastion 10.250.1.10:53124
    -> server-admin 10.250.20.20:22 TCP

Return:
  server-admin 10.250.20.20:22
    -> bastion 10.250.1.10:53124 TCP
~~~

With a **stateful firewall/security group**, valid responses are normally allowed via connection tracking. With a **stateless ACL**, both the return direction and ephemeral destination ports must be accounted for per boundary/provider. **Do not open inbound any to servers** to "make sure SSH replies work": focus on identifying request/response direction and where policy is enforced.

### Effective Path Precedence

A flow may traverse **host firewall → CNI/SG → subnet NACL → transit firewall → VRF gateway → target host firewall**. One layer allowing does not prove the connection succeeds end-to-end. Conversely, one layer dropping a block can accidentally create a bypass if other layers are overly broad.

**Network policy must enforce both legitimate flows and unauthorized flows properly**; test with real sources/ports instead of inferring from idealized diagrams.

## 11. Separating Administrative Identities from Application Identities

Separate network paths are not enough if a single credential works in both app and management contexts. **Privileged identities** must be governed separately with lifecycles distinct from regular user accounts.

| Identity Type | Scope | Principle |
|---|---|---|
| **End-user identity** | Business applications | Risk-based MFA/SSO and app authorization |
| **Workload/service identity** | Calling APIs, databases, telemetry | Short-lived creds, mTLS/OAuth/IAM scope |
| **Administrative identity** | Configuring servers/network/cloud | Phishing-resistant MFA where appropriate, JIT/PAM, audit |
| **Automation/deployment identity** | IaC/CI/CD configuration changes | Narrow service principal, approval, rotation |
| **Break-glass identity** | Recovery when management systems fail | Dual control, vault, TTL, post-use review |
| **Vendor support identity** | Designated assets | Time/device/route restrictions, session recording |

**Do not share the same SSH private key or cloud admin API key across all applications and CI jobs.** If a Pod carries credentials authorized to modify SGs/VPN/firewalls, network segmentation can be defeated by the compromised workload itself.

### Path Identity Is Not Data Permission

An operator authorized to open SSH to a host **does not automatically have permission to download full database exports to a personal machine**. Separate **host access, privileged commands, data read/write, and transfer channels**, with approvals and logging proportional to sensitivity.

## 12. Standard Administrative Access Path: ZTNA/VPN + Bastion + PAM

~~~text
Managed Admin Workstation
  (user identity + device posture)
           |
           | phishing-resistant MFA / approved auth
           v
     ZTNA / Admin VPN
           |
           v
     PAM / Bastion / PEP
           |  - JIT asset grant
           |  - session/account controls
           |  - command/file-transfer policy
           |  - audit/recording as applicable
           v
     Host / Network / K8s Admin Endpoint
           |
           X no direct broad route from user LAN
~~~

### Design Notes

1. **Administrator workstation** has appropriate posture and permissions; disallow unmanaged devices if policy forbids them.
2. **MFA** does not automatically prevent session hijacking; device binding, session limits, and phishing-resistant factors may be needed.
3. **ZTNA/PAM policy** selects the exact **asset, action, role, and duration**, rather than granting an entire subnet/VRF to everyone.
4. Bastion only has required routes/ports to exact management targets; never make it a "pivot host" with arbitrary internet egress.
5. Endpoints verify **SSH host keys, TLS SAN, mTLS identity, or equivalent**, never trusting a request solely because it arrives from a bastion.
6. **PAM session recording** has security and privacy boundaries; do not store passwords, secrets, or sensitive content unless necessary/appropriate.
7. Bastion credential compromise must support fast **revocation and investigation**; active sessions need clear termination policies.

**A multi-homed bastion** can become a bridge between data and management if it lacks a host firewall, egress ACLs, and proper access controls. Bastions must be hardened, patched, monitored, and tested for bypass paths themselves.

## 13. SSH/WinRM/RDP Management: Right Port Does Not Mean Right Permission

Administrative paths typically use **SSH (TCP/22), RDP (TCP/3389), WinRM HTTP/HTTPS (default TCP/5985/5986)**, or HTTPS APIs on TCP/443. These are **common ports**, not immutable rules for every system. A device may place a management UI on a custom port; conversely, a management web console on TCP/443 must not be treated like a regular web application.

| Control | SSH/Linux | RDP/Windows | HTTPS Admin API |
|---|---|---|---|
| **Target authentication** | SSH host key/certificate | TLS/host identity and appropriate RDP mechanism | TLS certificate/hostname/SAN |
| **User authentication** | Short-lived SSH cert, PAM/JIT, MFA via gateway | AD/IdP/MFA/gateway per design | OIDC/OAuth/mTLS/API identity |
| **Permission scope** | Sudo/command/account policy | Privileged groups/JEA/PAM per capability | API role/action scope |
| **Destination limit** | Host allowlist, bastion egress | RDP broker/approved targets | Admin endpoint/resource IDs |
| **Audit** | Auth/session/privileged commands | Login/session/privilege changes | Control-plane audit events |
| **Bypass prevention** | Disallow direct SSH from app subnet | No public RDP | No unapproved public console/IP |

### SSH Forwarding and File Transfer

SSH does more than run interactive shells. Depending on configuration, it supports **SFTP/SCP, local/remote/dynamic port forwarding**. If an administrator can SSH to a bastion and use it as an **arbitrary proxy** to the Internet or databases, the egress boundary can be bypassed even when laptop network policy looks strict. Policy must explicitly decide **whether port forwarding/file transfer is permitted**, backed by host-level restrictions and monitoring.

**Do not try to block all SSH to solve DLP** if it is an approved operational path. Instead, constrain **principal, asset, port, command, session, and data transfer**, and verify paths outside the bastion.

## 14. PAM, Just-in-Time Access, and Time-Bound Admin Sessions

**Privileged Access Management (PAM)** is more than a password vault. In a complete model, it manages **request/approval, temporary grants, credential brokering, session recording, credential rotation, and revocation**.

### Administrative Session Lifecycle

~~~text
Admin identifies maintenance task
              |
        Request approval
              |
       Validate admin identity
       + device posture + MFA
              |
       JIT grant (asset, action, TTL)
              |
        Bastion/session broker
              |
       Perform approved operation
              |
       Audit + command/change evidence
              |
       Session end + permission revoke
~~~

### Important Constraints

- **Root/domain admin/cloud owner** privileges should not be permanently standing just because someone is on-call regularly.
- **JIT** must define grant expiry clearly alongside behavior for **already-open sessions**; TTL expiration alone does not prove an active session was terminated.
- **Just-enough-administration** restricts actions/tools, not only duration.
- For vendors, bind access to **exact devices, dates/contracts, and change tickets**, with an offboarding process.
- Separate **requester, approver, and executor** for high-risk actions where organizational policy requires it.
- Do not treat **video session recording** as the sole control if file transfers/API automation go unaudited.
- Credentials used by PAM to log into endpoints must have **scoped permissions, rotation, protection, and access logs**.

An authorized operator can still send data out improperly if controls only check "allowed to log into the machine". Therefore **file transfer paths, cloud object exports, database dumps, and bastion egress** need separate governance.

## 15. BMC, iDRAC/iLO, IPMI, and Consoles: Especially Sensitive Admin Assets

**Baseboard Management Controllers (BMCs)** and lights-out management mechanisms can control servers even when the production OS fails. Depending on the hardware, capabilities include **power cycling, virtual console, firmware updates, virtual media, and boot configuration changes**.

~~~text
Production OS NIC --------> Data Network

Dedicated BMC NIC --------> OOB Management Network
                               |
                        OOB Firewall/Gateway
                               |
                       Authorized Admin via PAM
~~~

### BMC Threat Model

| Risk | Common Cause | Control |
|---|---|---|
| **BMC reachable from app subnet** | VLAN/VRF route leak, overly broad firewall allow | OOB segregation + explicit deny |
| **Public BMC exposure** | Unintended port-forward/LB/config | Never public, access via secure gateway |
| **Default/shared credential** | Uncontrolled onboarding | Unique credentials, vault/rotation, MFA at gateway |
| **Outdated firmware** | Neglected lifecycle management | Inventory, signed updates, change validation |
| **Data leak via remote console** | Broad sessions, virtual media/file transfer | JIT permissions, session controls, and audit |
| **OOB still in same failure domain** | Shared switch/uplink/power | Verify actual physical separation |

**IPMI over LAN and certain legacy protocols have weaker security properties than modern HTTPS/SSH.** Do not expose IPMI/Redfish/consoles to the Internet just for "easy support", follow vendor/version guidance, and restrict specific ports per deployment.

### Consoles Are Not Exempt from DLP

Virtual media and consoles can be used to **read data, swap boot images, or extract credentials** if an admin account is compromised. These operations need approval and commensurate audit; "out-of-band" does not mean "outside security policy".

## 16. Network Devices: SSH, SNMP, NETCONF/gNMI, and AAA

Switches/routers/firewalls may forward tens of Gbps on the data plane, yet their management plane should only accept traffic from a **clearly defined set of management sources**.

### Management Surface

| Protocol/Endpoint | Purpose | Constraint |
|---|---|---|
| **SSH / HTTPS admin** | Login or configuration | Only approved bastions/NMS, AAA, and audit |
| **SNMPv3** | Monitoring and occasionally management | Authentication/privacy, read-only by default when appropriate |
| **NETCONF over SSH** | API-based configuration control | Principal/service credential, RBAC, and commit audit |
| **RESTCONF/HTTPS** | Configuration via HTTPS API | TLS verification, API roles, control path |
| **gNMI/gRPC** | Streaming telemetry/config | mTLS/credential, port, and clear update permissions |
| **Syslog/telemetry export** | Send events/status | Approved log destinations, TLS if supported |
| **TACACS+/RADIUS** | Centralized AAA | HA, trust, segregated privileges, and audit |
| **Console server** | Out-of-band recovery | Access brokerage, never public |

**SNMPv1/v2c community strings do not adequately protect sensitive management paths**; prefer SNMPv3 with appropriate security where infrastructure supports it. Also avoid giving monitoring collectors **write/config** rights when they only read status.

### Do Not Confuse Management Protocols with Routing Control

BGP/OSPF carry **control-plane traffic** between routers over interfaces serving routing, not necessarily over the management VLAN. Moving all BGP/OSPF into OOB simply because it is "control plane" usually misaligns with topology. Conversely, **APIs configuring BGP/route policy** should be restricted to the management access path. Distinguish **operational network routing traffic** from **router configuration commands**.

## 17. Hypervisors, Virtualization Managers, and SDN Controllers

In virtualized infrastructure, a control/management API can create VMs, attach virtual NICs, modify virtual switches, snapshot disks, or mount virtual media. Those permissions directly affect **data confidentiality and network isolation**.

~~~text
Admin/PAM
   |
   v
Virtualization / SDN Manager
   |  - create/update VMs
   |  - attach vNIC / port groups
   |  - push routing/firewall policy
   v
Hypervisor hosts
   |
   +-- Production virtual network (data path)
   +-- Management network (admin/control APIs)
   +-- Storage/replication network (as designed)
~~~

### Boundaries to Verify

- **Virtualization manager** must not be needlessly public; only admin principals may call APIs.
- Host management interfaces must be separated from **tenant VM virtual networks**.
- Permissions to create vNICs or attach VMs to privileged port groups require **admission/policy** and audit.
- Do not let unapproved automation workloads **modify virtual routers/firewalls** via tokens stored on VMs.
- **Snapshots/exports/migrations** can carry sensitive data; inspect destination and authorization rather than treating them as harmless configuration flows.
- With NSX/SDN similarly, distinguish **controller management, overlay tunnel data, policy distribution, and tenant access**.

**A VM inside a data VLAN can still compromise the management plane** if a service account on that VM holds an API token to modify SDN/cluster settings. Separated networks paired with broken IAM remain a privilege escalation path.

## 18. Cloud Control Plane and Data Plane: Separate Tools, Separate APIs

In the cloud, the **data plane** covers workload actions like reading objects, calling app APIs, querying databases, or sending packets over network interfaces. **Management/control APIs** create resources, alter IAM policies, edit security groups or route tables, or trigger snapshots/exports. Some managed services share **the same FQDN, TLS/443, or service endpoint** for operations with very different privilege boundaries.

### Do Not Filter Solely by TCP/443

~~~text
App workload
  |
  +-- HTTPS :443 -> Partner payment API      [data flow]
  |
  +-- HTTPS :443 -> Cloud resource API       [management action]
  |
  +-- HTTPS :443 -> Object storage endpoint  [data export]

Port identical; principal and action differ.
~~~

### Required Layers

1. **Cloud IAM**: workload roles must not modify routes/SGs/privileged IAM policies unless required by business need.
2. **Private/approved API access paths** where provider-supported, with clear DNS/endpoint policies.
3. **Network egress**: only exact service endpoints, accounts/projects/tenants, and proxy if needed.
4. **Cloud audit events**: detect control-plane changes like opening outbound all, creating access keys, or exporting snapshots.
5. **Organizational guardrails**: permission boundaries, service control policies/organization policies, or cloud equivalents.
6. **JIT human access**: separate admin login, MFA, device posture, and audit.

**A private endpoint does not automatically prove a resource belongs to the right account/tenant.** Object storage traffic over private connectivity still requires **IAM, bucket/resource policies, account-level authorization, and data classification**.

### Network Modification Rights Matter More Than Ports

If a Pod holds credentials allowing **modifying network interfaces/security groups**, it can dismantle the very egress boundary protecting the organization. Before picking firewall rules, ask: **who can edit the rule, and where do those credentials live?**

## 19. Kubernetes API Server, Kubelet, and Cluster Management Paths

Kubernetes involves multiple distinct paths:

~~~text
Human operator / CI
      |
   ZTNA / VPN / IAM / RBAC
      |
      v
 Kubernetes API Server (control/admin API)
      |
      +-- Scheduler / Controllers
      |
      +-- Kubelet / Node agents
      |
      v
 Pod workloads ---Service/Pod network---> Databases
      |
      X no arbitrary access to API admin, node SSH
        or cloud management endpoints
~~~

### Security Requirements

| Path | Risk | Control |
|---|---|---|
| **Operator → Kubernetes API** | Stolen kubeconfig, overly broad ClusterRole | IdP/RBAC, MFA, private API endpoint, audit |
| **CI controller → Kubernetes API** | Automation token holding cluster-admin | Short-lived workload identity, scoped RBAC/approval |
| **Pod → Kubernetes API** | Abused ServiceAccount token | Minimized RBAC, disable automount if unused, admission |
| **Pod → kubelet/node management** | Node endpoint with sensitive powers | Host firewall, kubelet authn/authz, no public ports |
| **Admin → node SSH** | Pivot to workload secrets/storage | JIT bastion/approved break-glass |
| **CNI/metrics/logging agents** | Require host/control privileges | Service-specific roles, origin/path policies |
| **Pod→Pod app traffic** | Tenant/data access | NetworkPolicy, mTLS, app authorization |

### Kubernetes API Is Not Application Data

Even when the API server and application ingress share **TCP/443**, privilege boundaries differ drastically. **Do not let every namespace call the Kubernetes API by default** merely because apps need outbound HTTPS. If a Pod truly needs the API (e.g., a controller), grant a **narrow ServiceAccount** and exact network egress destination; RBAC still governs whether it may **list Secrets or edit NetworkPolicies**.

### Special Paths

**Control plane ↔ kubelet, admission webhooks, cloud controllers, CNI/CSI, NodeLocal DNSCache, and hostNetwork** follow paths different from ordinary Pod traffic. A default-deny NetworkPolicy does not guarantee blocking all node/host paths and can break the cluster if dependencies are not inventoried. Never group these paths under one generic policy without verifying the CNI/implementation.

## 20. Example Kubernetes NetworkPolicy Restricting Apps from Calling Management

Suppose namespace **shop-prod** contains Pod **app=checkout**. Goal: `checkout` only has egress to **inventory API in catalog-prod** on TCP/8080 and the verified real DNS resolver. Initial step allowing workload-to-workload traffic:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-allow-inventory
  namespace: shop-prod
spec:
  podSelector:
    matchLabels:
      app: checkout
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: catalog-prod
          podSelector:
            matchLabels:
              app: inventory
      ports:
        - protocol: TCP
          port: 8080
~~~

### Things to Understand Before Using

- This is a **conditional example**, effective only when the CNI **enforces NetworkPolicy** and selectors/ports match real workloads.
- **namespaceSelector AND podSelector** sit in the same list item; splitting them into two items creates **OR**, unintentionally broadening access.
- Standard Kubernetes NetworkPolicy has **additive allow semantics**: another allow-all egress policy selecting the same Pod prevents this policy from **narrowing permissions**.
- DNS allow is not included yet: if the Pod is egress-isolated by the policy above, **DNS may fail**; verify resolver topology and add an approved rule.
- Destination Pod ingress policy, Service readiness, and cloud firewalls may also block.
- **NetworkPolicy does not automatically forbid calling control-plane APIs if other network allows or special host paths exist**; RBAC/SG/host controls are still required.
- This NetworkPolicy does not inspect **users, tenants, or HTTP methods**; application authorization is needed.

### Example Namespace-Wide Default-Deny Baseline

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: shop-prod
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
~~~

**Do not roll out a raw template to production without a dependency inventory and negative tests.** A new default-deny baseline cannot erase permissions granted by another allow-all policy. Manage the **effective union of all policies**, especially policies created by Helm/operators/CNI extensions.

## 21. DNS, NTP, PKI, Logging, and Monitoring: Cross-Boundary Dependencies

An application with separated management/data paths still needs certain **shared infrastructure services**. Neither block them blindly nor open the entire management subnet to every Pod just for DNS/logging.

| Service | Potentially Valid Flow | Risk |
|---|---|---|
| **DNS** | Workload → approved resolver UDP/TCP 53 or other mode | Unauthorized DoH/DoT, DNS exfil, direct resolvers |
| **NTP/time sync** | Host/node → approved time source | TLS/cert failures if clocks drift |
| **PKI/CA** | Authorized agent → enrollment/renewal endpoint | Exposing CA admin endpoint to ordinary workloads |
| **Secrets/identity** | Workload → scoped token/secret service | Overly broad token issuance/privileged APIs |
| **Logs/metrics/tracing** | Agents → collector/ingestion endpoint | Sensitive data in logs, unauthorized query/export |
| **Health/readiness** | Approved probes → service ports | Probe source differs from Pod source, false positives |
| **Updates/repositories** | Controlled update agent → signed repos | Supply chain/unauthorized software |
| **Backup/restore** | Backup agent → repository, approved restore | Large data volumes, retention/immutability changes |

### Separating Ingestion from Administration

~~~text
App/Node ---> Telemetry Ingestion Endpoint
                         |
                         v
                 Logging Storage
                         ^
                         |
              Operator Query/Admin UI
              (separate role and path)
~~~

A logging agent needing only **send-only** access to a collector must not have rights to open the SIEM **admin UI**, delete logs, or export all data. If the same TCP/443 endpoint serves both ingest and management, API authorization must strictly separate methods/scopes; wherever feasible, design independent endpoints and firewall scopes.

### Broken DNS Does Not Mean Data-Plane Firewalls Failed

Under default-deny egress, a Pod may fail **before ever attempting TCP to inventory** because its resolver is blocked. Inspect **CoreDNS, NodeLocal DNSCache, managed resolvers, and host paths** instead of copying CoreDNS labels from another cluster. Test DNS first, then test the application; the two results are not equivalent.

## 22. Backup, Snapshot, and Restore: Large Data on High-Privilege Channels

Backup/recovery can read nearly an entire database, file system, or VM disk. Hence this flow is **high-sensitivity data movement**, even when triggered from the management plane.

### Sound Path

~~~text
Approved Backup Controller (management action)
            |
            | task authentication/approval
            v
Backup Agent / DB Snapshot Service
            |
            | encrypted data flow
            v
Restricted Backup Repository
            |
         Immutable/retention controls
~~~

### Layers to Separate

1. **Who can schedule/trigger backups?** — management authorization.
2. **Which agent has permission to read data?** — workload/DB permissions.
3. **Where are backups written?** — destination/account/bucket/tenant allowlist.
4. **Is data encrypted in transit and at rest?** — TLS/mTLS, key management.
5. **Who can delete, export, or restore?** — privileged actions and separation of duties.
6. **Is the repo ransomware-resistant?** — immutability/retention/appropriate air-gap.
7. **Is recovery tested without leaking production data into staging?** — test data sanitization.

**Do not place the entire backup path inside a "management subnet" and allow all outbound HTTPS.** A backup job can transmit huge data volumes over TCP/443 while still looking valid to an L3/L4 firewall; **exact repository/account binding and DLP/data governance** are essential.

## 23. Management Paths Must Not Become DLP Bypass Channels

A separation that only protects **app→management** while ignoring **management→Internet** can turn bastions, monitoring, or backups into out-of-policy data exfiltration points.

### Paths to Inspect

| Point | Risk of Data Leaving Protection Zone | Control |
|---|---|---|
| **Bastion SSH/SFTP** | Copying logs/database dumps through admin sessions | File-transfer policy, JIT, audit, destination allowlist |
| **Remote desktop clipboard** | Copy/pasting data out to endpoints | Risk-based clipboard/drive redirection policy |
| **BMC virtual media** | Mounting ISOs/virtual storage or reading sensitive consoles | BMC access restrictions, session audit |
| **Cloud console/export API** | Copying snapshots/objects to unauthorized accounts | IAM org policies, account allowlist, audit |
| **Backup agent/repository** | Restoring/exporting data to wrong region/tenant | RBAC, repository policy, encryption/immutability |
| **SIEM/log search** | Exporting logs containing PII/secrets | Query/export permissions, masking, retention |
| **CI/CD deploy pipeline** | Uploading artifacts containing secrets/configs | Signing, secret scans, destination controls |

### Session Recording Does Not Replace Data Controls

Recording video of admin actions does not mean the system **prevented file transfers or API exports**. If legitimate file transfers are needed, enforce **an approval workflow, traffic restricted to approved recipients, and content inspection per legal/policy rules**, rather than opening arbitrary ports and hoping post-hoc audit catches abuse.

**Any channel "trusted because it is management" can carry data.** Classify data on management paths and test transfer/export permissions independently from login permissions.

## 24. TLS, mTLS, SSH, and Mutual Endpoint Verification

Network separation reduces **reachability**, but does not prove the **right device or service sits at the other end**. On management paths, authenticate both the source/administrator and the management target per protocol.

### Authentication Matrix

| Path | Target to Verify | Caller to Verify |
|---|---|---|
| **Admin→bastion HTTPS** | TLS hostname/SAN, appropriate CA/trust | IdP/MFA/device posture |
| **Bastion→host SSH** | SSH host key or host certificate | SSH principal/JIT short-lived credential |
| **Automation→cloud API** | HTTPS server identity/endpoint | Scoped cloud workload identity/token |
| **NMS→switch gNMI** | TLS server/service identity | mTLS client/workload credential |
| **Management agent→PKI** | Issuer/CA service identity | Workload attestation/token/mTLS |
| **Backup agent→repository** | Repository TLS/service identity | Backup agent identity/authorized write |

**Do not skip SSH host key verification or disable TLS certificate validation merely because the management VRF is private.** A misconfigured route, DNS entry, or proxy can direct the connection to an unintended endpoint.

### Certificate/Key Principles

- Bound **certificate lifetimes** operationally; monitor renewal, expiry, and clocks.
- Use **trust bundles/CAs** with clear provenance; never blindly trust unknown CAs to fix errors.
- Never embed long-lived automation keys or SSH private keys in images, logs, or source repos.
- Separate **certificate identity** from **authorization**: a client with valid mTLS still might not be authorized to modify firewalls.
- During CA/PKI transitions, test **both existing sessions and new handshakes**; outcomes can differ.
- Upon suspected credential compromise, perform **revocation/JIT termination, rotation, and incident response**, not merely waiting for expiry.

### Managing Traffic Over VPN

IPsec/VPN can encrypt the **path between tunnel endpoints**, yet a valid tunnel does not authenticate individual **human administrators** or per-workload permissions on targets. Combine VPN with PAM, asset-level firewalls, and endpoint verification.

## 25. ZTNA/Private Access vs VPN for Management

Both approaches can be secure when properly configured. The key differences lie in **permission scope and how identity is bound to connections**.

| Option | Usage | Risks to Govern |
|---|---|---|
| **Full-network Admin VPN** | Places laptop into management CIDR | Lateral reachability if ACLs/identities are broad |
| **VPN + firewall/PAM** | Tunnels into zone, then reaches specific bastion/targets | Policy drift, route leaks, shared credentials |
| **ZTNA app/asset proxy** | Grants access to console/SSH target per identity/session | Origin bypass, broker/connector privilege |
| **OOB gateway** | Reaches BMC/consoles when production paths fail | OOB internet exposure and shared admin identity |
| **PAM bastion** | Brokers sessions, JIT/sudo/recording | File transfer/pivoting, bastion compromise |

### Combined Architecture

~~~text
Managed Admin Device
         |
      MFA + ZTNA
         |
       PAM Broker
         |
    Restricted Management VRF
         |
     SSH/API Targets
         |
    Optional OOB for recovery
~~~

**A ZTNA broker does not automatically isolate the origin** if the console keeps a public IP, legacy VPN route, or direct management VLAN path. For SSH, RDP, or APIs, verify the **exact protocol, session lifetime, and product capabilities**, rather than assuming an HTTP proxy protects every connection type.

## 26. Multi-Site, Hybrid Cloud, and Management Paths Across Transit

Systems frequently span multiple locations: on-prem data centers, cloud VPCs/VNets, branches, vendor sites, and DR regions. If **management and data networks** share VPN/peering/transit without separated routes/policies, compromising one site can extend reachability into another.

~~~text
On-prem Data VRF --------- VPN/Transit -------- Cloud Data VPC
      |                                          |
  Application                                 Application

On-prem Mgmt VRF ------ Restricted Mgmt VPN ---- Cloud Mgmt Zone
      |                                          |
   Bastion/PAM -------------------------> Approved Admin APIs

Cross-plane routes:
  Default DENY unless a precise exception is approved.
~~~

### Decisions to Align On

1. **CIDR planning:** do management and data CIDRs overlap across sites?
2. **VRF/route propagation:** could BGP route advertisements inadvertently leak management prefixes into data VRFs?
3. **VPN identity:** tunnel peers are authenticated; who is allowed to use routes inside the tunnel?
4. **Cloud IAM/SG:** which exact principals are granted admin APIs vs workload data?
5. **Transit/peering:** which links connect vendor networks and management, and where is the firewall enforcement point?
6. **DNS/split horizon:** do management hostnames accidentally resolve from data networks? Never treat DNS as a firewall.
7. **Failover:** do DR routes/backup circuits enforce policies equivalent to active paths?
8. **Evidence:** are flow logs, route snapshots, and policy versions captured at both ends?

### Do Not "Merge Management" with One Flat Route

A centralized management hub aids policy consistency, yet a **hub compromise** carries huge blast radius. Maintain internal segmentation per tenant/site, least privilege, session controls, and HA. Even over private links/VPNs, the path can carry **snapshots/exports** to unauthorized regions without data governance.

## 27. IPv4, IPv6, NAT, and Out-of-Design Paths

When separating management subnets **only with IPv4 firewalls**, check whether hosts have **IPv6** or DNS AAAA records creating an alternate path.

~~~text
Data workload:
  IPv4 route -> security firewall -> MGMT IPv4 DENY
  IPv6 route -> alternate gateway  -> MGMT IPv6 ???
~~~

**::/0** and **0.0.0.0/0** belong to separate address families; an IPv4 rule does not automatically block IPv6 flows. In dual-stack environments:

- Record **v4/v6 addresses, routes, firewall rules, NAT64/DNS64, and CNI** per plane.
- Verify whether **BMCs, admin APIs, and control endpoints** are unexpectedly reachable via IPv6.
- Permit necessary **ICMPv6** types/codes required for IPv6 operation rather than blocking all ICMPv6.
- Determine whether NAT/proxies alter **source identity/IP** at policy evaluation points.
- Test **DATA→MGMT DENY** and **BASTION→MGMT ALLOW** across both families if deployed.
- For private DNS, never conclude an IP is unreachable simply because its hostname fails to resolve from the data zone.

**Enabling IPv6 or altering NAT/routes** requires a fresh security review, not merely a "network optimization" change.

## 28. Routing Security and Inter-Plane Route Leaks

VRF/subnet separation can be broken by **route leaking, misconfigured route redistribution, unexpected default routes, temporary static routes, and cloud transit attachments**.

### Illustrative Example

~~~text
Desired:
  DATA VRF: route to app subnets only
  MGMT VRF: route to management devices
  Inter-VRF: only admin proxy -> specific mgmt targets

Unexpected change:
  Management 10.250.0.0/16 advertised into DATA VRF
  Existing broad ACL permits traffic

Result:
  Data workloads may reach privileged endpoints
~~~

### Controls

| Layer | Measure |
|---|---|
| **Route policy** | Prefix filters, route tags/communities, approved import/export |
| **VRF separation** | Leak only justified prefixes, routed through a firewall if required |
| **Firewall** | Explicit DATA→MGMT DENY even if an unexpected route exists |
| **Change review** | Approval for route propagation, transit, peering, and VPN changes |
| **Monitoring** | Alert when management prefixes appear in data route tables |
| **Validation** | Test from data sources and from bastions after routing changes |

**Route presence is necessary for network reachability but never implies authorization.** Solid designs use **defense in depth**: beyond VRF, enforce firewalls, endpoint identities, and admin authorization.

## 29. Auxiliary Sources and Monitoring Paths Require Separate Constraints

A monitoring system is often allowed to collect metrics/logs from both data and management zones. If a collector holds permissions to **read sensitive configs or execute remote commands**, compromising it creates a pivot point.

~~~text
Data Agents -----------\
                        >---- Telemetry Ingest Gateway
Mgmt Agents -----------/                |
                                        v
                                 Log/Metric Storage
                                        ^
                                        |
                                  Query/Search UI
                                   (PAM/RBAC)
~~~

### Separating Three Monitoring Traffic Types

1. **Push telemetry:** agents send events/metrics/traces to an ingestion endpoint, write/send-only permissions.
2. **Pull monitoring:** collectors connect to targets on narrow ports, read-only permissions.
3. **Monitoring control/management:** operators change agent configs, rules, queries, retention, or exports; requires a separate management policy.

### Sensitive Data in Telemetry

Logs can contain **access tokens, IP addresses, usernames, request bodies, stack traces, database queries, or customer IDs**. Protecting ingestion is insufficient if every operator can **search/export** freely. Enforce:

- Masking/redaction at source and collector.
- Identity/tenant-aware access for querying/exporting.
- Retention limits and routing data to approved regions/accounts.
- Auditing every permission change to agents/collectors and log downloads.
- Never granting monitoring agents **cluster-admin** when reading a narrow metric set suffices.

**Monitoring paths cross multiple zones; govern them as high-risk integrations**, never with a blanket "monitoring trusted any/any" rule.

## 30. Egress/DLP Policy for Both Data Plane and Management Plane

Blocking **data subnet → Internet** while permitting **bastion → Internet any** leaves an exfiltration channel open through admin sessions or automation.

| Source | Data Type | Approved Destination | What to Block? |
|---|---|---|---|
| **Application workload** | Transaction/API payloads | Approved partner/payment APIs | Arbitrary SaaS, unapproved DNS/DoH |
| **DB backup agent** | Database snapshots | Approved immutable repository/account | External buckets, personal SaaS |
| **Admin bastion** | Commands/small log files | Target management endpoints, approved update repos | Arbitrary file-sharing, unmanaged SSH forwarding |
| **Logging agent** | Logs/traces | Approved telemetry ingest endpoint | Unauthorized Internet collection endpoints |
| **SIEM operator** | Search results/exports | Approved investigation process | Unapproved export recipients |
| **Cloud deployment automation** | Configs/artifacts | Approved control APIs/artifact repos | Unapproved cloud accounts/regions |
| **BMC gateway** | Control/virtual media | Approved BMC endpoints and update service | General application subnets/Internet |

### Port-Only Is Insufficient

**Database exports, management APIs, and file-sharing SaaS** can all run over **TCP/443**. Opening or blocking one port only distinguishes a slice of transport. To stop data loss, enforce **destination/tenant/resource authorization, proxy/DLP where capable, application policies, and cloud IAM**.

### Limits and Constraints on TLS Inspection

An HTTPS proxy that does not terminate traffic normally cannot read payloads; if terminating TLS for DLP, ensure clear **legal/privacy scope, CA key protection, certificate validation, log boundaries, protocol coverage, and exceptions**. Never install unauthorized CAs or disable TLS verification. For end-to-end encrypted data planes, content-aware DLP may belong at the **application/endpoint**.

## 31. Management Networks Need HA Without Failing Open

A separated management plane lacking **recovery paths** can prevent operations from fixing outages. Conversely, automatically opening access from the production data zone when a bastion fails destroys the value of separation.

### Failure Domains

| Failure | Risk | Redundancy Design |
|---|---|---|
| **Bastion/PAM instance down** | Admins cannot reach hosts | HA bastions, redundant session brokering |
| **Admin IdP/MFA failure** | Cannot issue new sessions | Resilient IdP and approved break-glass |
| **OOB switch/uplink failure** | Cannot reach BMCs | Redundant OOB paths per requirement |
| **Management DNS/PKI failure** | Admin TLS/SSH/certs fail | Protected resolvers/issuers, bounded short-lived cache |
| **VRF/firewall rule error** | Lockout or route leak | Tested rollback/console access |
| **Cloud region outage** | Console/API or collector unavailable | Regional failover, DR admin path |
| **Log collector down** | Loss of audit/forensic logs | Buffer/backpressure/alert, policy for privileged actions |
| **Data-plane ransomware** | Normal in-band path unusable | Isolated OOB and tested recovery |

### Fail Closed

If **policy decisions, user identities, or device posture cannot be verified**, sensitive management systems should **refuse new grants**, paired with pre-planned recovery procedures. **Fail closed does not mean cutting off administration forever**; it requires HA, recovery tooling, and legitimate break-glass.

### Never Create Permanent Bypass Channels

An "emergency SSH from any corporate subnet" rule left enabled every day becomes a permanent vulnerability. If emergency recovery is truly needed, use **dedicated OOB, restricted sources, sealed credentials/dual approval, and audit**.

## 32. Break-Glass: Rescue Paths Also Have Boundaries

**Break-glass access** is a controlled mechanism to regain operational control when normal identity/PAM/network systems fail.

~~~text
Incident declared
       |
  Approved emergency authority
       |
  Dual control / vault access
       |
  Dedicated OOB / local console
       |
  Target-specific privileged action
       |
  Record evidence + revoke/rotate
       |
  Post-incident review
~~~

### Practical Rules

1. Who is authorized to **activate**, who approves, and what is the maximum duration?
2. Which **assets** may be reached, and which exact operations are permitted?
3. Is the access channel sufficiently **independent from common failures** (IdP, data network, power, DNS)?
4. Where are emergency credentials/keys **escrowed** and under what custody mechanism?
5. Can actions be **audited offline or archived post-recovery** without leaking secrets?
6. Post-incident, do you **rotate/revoke**, remove temporary routes/firewall grants, and verify no bypass remains?
7. Are recovery drills run in an **approved test environment**?

Never leave a public management interface permanently open as a form of break-glass. And never write sensitive credentials into shared runbooks. **Whenever emergency accounts are used, post-review and policy restoration are mandatory parts of closing the incident.**

## 33. Policy as Code, Modification Rights, and Drift

Management/data separation is only trustworthy when **desired policy** matches **effective runtime policy**, and permissions to alter them are tightly scoped.

### Sample Security Intent (Not Deployment Syntax)

~~~yaml
policy_id: segregate-mgmt-data-v1
environment: staging
owner: network-security
zones:
  data:
    cidrs: ["10.20.0.0/16"]
  management:
    cidrs: ["10.250.0.0/16"]
  admin_entry:
    cidrs: ["10.251.0.0/24"]
baseline:
  data_to_management: deny
  internet_to_management: deny
  admin_to_management: deny_except_explicit
allow_flows:
  - id: admin-ssh
    source_identity: approved-bastion
    destination: approved-linux-admin-hosts
    protocol: tcp
    destination_port: 22
    requires: ["mfa", "jit", "session_audit"]
  - id: app-db
    source_identity: approved-app
    destination: approved-db
    protocol: tcp
    destination_port: 5432
exceptions:
  require_owner: true
  require_expiry: true
validation:
  positive_tests: required
  negative_tests: required
  ipv6_review: required
~~~

This is a **learning schema**, not a file to load directly into a cloud provider, CNI, or firewall. Fields like **source_identity** and **requires** take effect only if real enforcement points implement the matching logic.

### Findings CI/Security Reviews Must Catch

| Signal | Risk |
|---|---|
| **DATA→MGMT any/any** | Breaks segmentation |
| **Management default route to uncontrolled Internet** | Admin egress/DLP bypass |
| **Unrestricted VPN route to OOB** | Lateral movement from vendor/laptops |
| **Wide ClusterRole/Cloud IAM for app** | App can rewrite its own boundaries |
| **Overlapping CIDRs/route redistribution** | VRF leak, wrong destination |
| **IPv6 policy missing** | Data zone retains uncontrolled v6 path |
| **Temporary rule without expiry** | Exception turns into permanent privilege |
| **Unmanaged BMC/console** | Lost asset inventory and unaudited access |
| **Certificate/SSH key reuse** | Single credential opens multiple planes |
| **Missing negative tests** | Direct management paths never proven blocked |

### Change Control

Changes to **routes, VRF import/export, SG/NACL, Kubernetes NetworkPolicy, cloud IAM, BMC connectivity, PAM roles, TLS trust, and DNS** can all alter effective boundaries. Policies need **owners, reviewers, canary/staging tests, impact analysis, rollback, and drift alerts**.

Never auto-revert a rule activated during **incident response** without checking the ticket/owner first. Yet post-emergency, enforce a process to **remove temporary grants and retest**.

## 34. Telemetry: Proving Who Traversed Which Path

Observability must answer: **who accessed what, via which path, under what authorization, and did any config change or data export occur?**

### Evidence Sources

| Source | What It Can Prove | Limits |
|---|---|---|
| **Switch/router route/VRF config** | Routing tables, interfaces, import/export | Does not identify API users |
| **Firewall/SG/NACL logs** | Certain flows/decisions at boundaries | Lacks content/tenant and may be sampled |
| **Bastion/PAM audit** | User/asset/session/JIT grants | Misses direct bypass or automation skipping bastion |
| **Cloud API audit** | Principal editing SG/IAM/instance/snapshot | Does not see all data-plane packets |
| **Kubernetes API audit** | Principal altering Pod/NetworkPolicy/Secret/Role | Does not prove Pod-to-Pod policy enforced |
| **BMC/console audit** | Login/power/virtual media per device support | Vendor-dependent; may lack PAM user context |
| **DNS/PKI logs** | Resolver queries and certificate issuance | Does not prove app was allowed to transmit data |
| **Proxy/SSE/DLP events** | Destination/tenant/upload policy where supported | Blind to bypass traffic or opaque protocols |
| **App/DB audit** | Business actions, exports/snapshots/queries | Does not directly show network path |

### Illustrative Data-Minimized Log

~~~text
timestamp=2026-11-28T16:00:00+07:00
environment=staging
policy_version=mgmt-data-seg-v1
source_zone=DATA
source_workload=checkout-api
destination_zone=MANAGEMENT
destination_asset=server-admin-02
destination_port=22
transport=tcp
enforcement_point=vrf-firewall
decision=DENY
reason=source_zone_not_authorized
request_id=example-req-037
private_key=[NOT_COLLECTED]
user_session_token=[NOT_COLLECTED]
payload=[NOT_COLLECTED]
~~~

This is an **illustrative log**, not an actual vendor log format. DLP logs may add **data classification/recipient tenant/action**, yet must never collect full sensitive payloads merely to feed dashboards.

### Essential Alerts

- New route for a **management prefix** appearing in a data VRF.
- App workload initiating **TCP/22, TCP/3389, or HTTPS to an admin endpoint** outside inventory.
- Workload cloud IAM/service principal granted permission to **modify firewalls/routes**.
- Bastion initiating connections to **unapproved Internet/SaaS destinations**.
- BMC receiving sessions outside allowed time windows/source ranges.
- Backups/data exports targeting **out-of-catalog accounts/tenants/repositories**.
- Connections via **dual-stack IPv6 paths** bypassing v4 enforcement points.
- JIT grant expired while session remains open or account retains rights.
- Security control configuration drift or disabled audit logs.

**Absence of logs is not proof that no access path exists.** Before declaring a boundary safe, verify sensor coverage and run negative tests from representative sources.

## 35. Runbook When Management Breaks or Bypass Is Suspected

### Step 1 — Classify

1. Asset involved: **app, DB, hypervisor, network device, BMC, Kubernetes API, cloud API, or backup**?
2. Source **principal/device/workload**, zone, interface, IPv4/IPv6, and network location?
3. Destination IP/FQDN/asset, protocol/port, TLS/SSH identity, and expected access?
4. Is the failure **DNS, TCP timeout/refused, authentication failure, authorization DENY, backend 5xx, or policy misroute**?
5. Were there recent changes to routes/VRF/firewall/IAM/PAM/PKI/agents, site VPNs, or cloud transit?

### Step 2 — Check Whether the Management Path Is Valid

~~~text
Admin cannot reach target
              |
      Identity/JIT valid?
        /             \
       No             Yes
       |               |
     IdP/PAM       DNS/address correct?
                       /        \
                      No        Yes
                      |          |
                   DNS zone    Network route?
                                 /        \
                                No        Yes
                                |          |
                             VRF/VPN     Firewall allows?
                                          /       \
                                         No       Yes
                                         |         |
                                    SG/ACL/CNI   TLS/SSH/target auth?
                                                  /         \
                                                 No         Yes
                                                 |           |
                                             Cert/AAA     Target/app issue
~~~

### Step 3 — If Unauthorized Data→Management Traffic Is Detected

- Identify **source workload/identity, dest asset, source/route after NAT, and control APIs**.
- Inspect **effective routes and firewall policies** at the exact enforcement point, not only config files.
- If admin privileges were abused, preserve **forensic evidence**, isolate the source per incident playbook, and revoke credentials.
- Hunt for **equivalent paths**: IPv6, VPN/peering, NodePort/hostNetwork, legacy admin endpoints, shared OOB networks.
- If a route leak occurred, coordinate with network owners to restore **VRF route policy + firewall guardrails** with rollback.
- Monitor **data movement/export events** from management/backup consoles; do not count only SSH attempts.

### Step 4 — If Admins Are Locked Out of Legitimate Systems

Do not open **DATA→MGMT any/any** for quick recovery. Check whether remediation can go through **HA bastions, consoles/secure OOB, approved break-glass, or management policy rollback**. Record who opened temporary access, TTL, and follow-up negative tests.

### Step 5 — Acceptance

An incident is considered resolved only when:

1. **Authorized admin→target ALLOW** works over a path with valid identity/JIT/authorization.
2. **Data workload→management target DENY** holds from representative sources.
3. **Internet/vendor→BMC/console DENY** holds outside approved exceptions.
4. **Legitimate application data paths and backups remain operational**.
5. **Management egress/file export** has no DLP bypass path.
6. **HA/DR, IPv4/IPv6, proxy, and VPN paths** are reconciled within deployment scope.
7. **Temporary exceptions** are revoked or have clear expiry/owners.

## 36. Case Study 1: Compromised App Still Reaches BMC via Route Leak

**Hypothetical scenario:** A data center separates application servers into **VRF DATA** and BMC devices into **VRF MGMT**. Following a maintenance routing change, a management prefix is advertised from MGMT into DATA. The inter-VRF firewall carries an older broad rule permitting "internal corporate networks TCP/443".

### Before the Error

~~~text
APP Zone 10.20.10.0/24
      |
      X no route/authorized flow to
      |
MGMT BMC 10.250.10.0/24 TCP/443
~~~

### After the Error

~~~text
APP Zone
      |
      | Inter-VRF route to MGMT appears
      |
      | Broad firewall "corporate TCP/443 ALLOW"
      v
MGMT BMC Admin HTTPS
~~~

**Impact:** A compromised workload may connect to BMC/console endpoints it should never reach. Knowing TCP/443 is reachable **does not prove the attacker owns BMC privileges**, yet attack surface and authentication probing opportunities rise dramatically.

### Root Cause Analysis

1. Relied solely on **VRF route separation** without explicit boundary denies.
2. TCP/443 rule opened by "corporate CIDR" encompassed the data zone source.
3. Route policy monitoring failed to alert when **MGMT prefixes appeared in DATA VRF**.
4. Negative test **DATA→BMC DENY** was not run after the change.

### Layered Remediation

- Restore **VRF route import/export policy** and remove unapproved routes.
- Place an explicit **DATA→MGMT DENY** even if a route leaks.
- Restrict **MGMT HTTPS/BMC** solely to approved bastions/OOB gateways with authentication and MFA/PAM.
- Inspect BMC credentials, firmware, and access logs during the route-leak window.
- Test **admin→BMC ALLOW** and **app→BMC DENY** from real sources, both IPv4/IPv6 if present.
- Add route-drift alerts and require security review when prefix exports change.

**Lesson:** VRF separation requires **firewalls, endpoint authentication, and route-leak monitoring**. An "internal 443" rule can accidentally expose **management UIs**, not merely web apps.

## 37. Case Study 2: Cloud Workload Holds IAM Permission to Edit Firewalls Despite Network Separation

**Hypothetical scenario:** A cloud VPC separates application and management subnets via SGs. Deployment automation uses a role mistakenly attached to an **application Pod**, granting permission to edit a set of network policies/security groups.

### Design State

~~~text
Cloud Data Subnet
  checkout-api Pod
  egress ACL: no management subnet access

Cloud Control API
  accessible via authorized HTTPS endpoint

Workload identity:
  granted permission to change selected SG rules
  (not needed for business logic)
~~~

An attacker with code execution inside the workload can **use the workload's granted credential to instruct the control plane to change firewalls**. Restricting DATA→MGMT at L3/L4 does not eliminate this **control-plane privilege escalation** risk.

### Root Cause Analysis

- Workloads and deployment automation **shared or over-provisioned a cloud role**.
- Policy focused only on CIDR/ports, ignoring **caller permissions on cloud APIs**.
- Cloud control APIs were treated as "valid HTTPS 443" without service/action scoping.
- No alert fired when an application principal modified SGs/routes.

### Remediation Design

1. Separate **runtime workload roles** from **deployment/change roles**.
2. Strip **modify SG/routes/IAM** permissions from applications unless strictly needed.
3. Use short-lived credentials, permission boundaries/organization guardrails, and approval for network changes.
4. Log control-plane actions with **principal, resource, event, policy version, and change ticket**.
5. Apply egress controls toward cloud management APIs as appropriate, recognizing **IAM remains the decisive enforcement layer**.
6. Verify **runtime roles lack permission to modify firewalls** using read-only tooling or approved lab environments.

**Lesson:** Administrative API paths often share **TCP/443 like ordinary services**; network separation never substitutes for least privilege in cloud control-plane IAM.

## 38. Case Study 3: Securely Managed Bastion Becomes a Data Exfiltration Path

**Hypothetical scenario:** All SSH to servers must pass through an MFA-protected bastion/PAM. However, the bastion has open outbound Internet TCP/443 and unrestricted SSH port forwarding/file transfers. A legitimate maintenance session has permission to read logs containing sensitive data.

### Unintended Path

~~~text
Operator
   |
   | MFA / JIT
   v
Bastion
   |
   +-- SSH to server (approved)
   |
   +-- file-transfer / tunnel to arbitrary external target
       (not separately governed)
~~~

Malicious intent is not even required: an engineer could **accidentally** export logs containing PII to an unapproved file share. The management network enforced MFA, yet the **outbound data flow** lacked DLP.

### Root Causes

- Policy checked only **who can log in**.
- No controls governed **file transfers, clipboards, proxy forwarding, or API exports**.
- Bastion could reach **any SaaS on TCP/443**, lacking a destination allowlist.
- PAM session recording existed without data classification/recipient policy.

### Remediation

- Restrict bastion egress to **management targets and approved artifact/log destinations**.
- Govern file transfers by **business need, approval, data class, and retention**.
- Restrict log access for operators who do not need it; redact secrets/PII at the source.
- Evaluate SSH forwarding/remote clipboards, adding policy/monitoring as needed.
- Combine PAM audit with **proxy/DLP/app logs**, avoiding pulling real payloads into unnecessary investigation stores.
- Test **SSH admin ALLOW** and **unapproved file-sharing destination DENY** using synthetic data in staging.

**Lesson:** The management plane is also a **data path**, requiring egress governance and DLP just like the data plane—often stricter due to sensitive privileges.

## 39. Case Study 4: OOB Has Dedicated Cabling but Reuses Credentials and Shares VPN Network

**Hypothetical scenario:** An enterprise installs dedicated BMC NICs and OOB switches. However, the employee VPN has a default route covering all of **10.250.0.0/16** including OOB, and every BMC shares the same administrative credential.

### Why Is This Not Safe OOB Yet?

~~~text
Employee Laptop
       |
      VPN
       |
 Management / OOB 10.250.0.0/16
       |
  BMC A / BMC B / BMC C
  (shared credentials)
~~~

Separating NICs avoids some production network failure domains, yet **creates no identity or source access boundary** if the VPN admits every laptop into OOB.

### Measures

1. Allow only **dedicated OOB gateways/PAM** routes to BMCs; deny full reachability from user VPNs.
2. Give every BMC **unique credentials/certificates**, vaulted/rotated, with zero default passwords.
3. Enable MFA/AAA at the access gateway and per-device JIT access.
4. Enforce **management firewalls/default deny** by source/destination and API endpoints.
5. Verify **firmware, audit, virtual media, and console session recording** appropriately.
6. Test that **workstations, VPN clients, and app subnets** all get DENY to BMCs; only valid gateways get ALLOW.

**Lesson:** **Physical separation** reduces risk, yet **credential reuse and broad VPN routes** can still expose the entire management plane.

## 40. Case Study 5: Backup Repository Resides Outside the Trust Boundary

**Hypothetical scenario:** A backup controller is regarded as "trusted management infrastructure". Production database agents are permitted to upload snapshots to object storage via a private endpoint. Yet policy checks only the **correct TCP/443 service endpoint**, without restricting the destination account/bucket/tenant.

### Data Flow

~~~text
Production database
      |
  Backup agent
      |
  Private object-storage endpoint TCP/443
      |
      +-- Corporate backup account (approved)
      |
      +-- External/incorrect account (not approved)
~~~

Private connectivity does not guarantee data stays inside the company's account/tenant. If credentials or backup job configs are abused, the organization can **lose data through a "legitimate backup" path** while firewalls keep logging ACCEPT.

### Proper Design

- IAM/policies constrain **exact account, bucket, region, and object operations**.
- Backup identities hold only necessary rights, restricting restore/delete/export.
- Encrypt in transit/at rest, enforce key management and immutability.
- Record **destination tenant/resource IDs** in backup audits where capabilities allow.
- Separate the **backup controller management path** from the **backup payload path** and inspect data movement.
- Test **approved repository ALLOW**, **cross-account destination DENY** using test buckets and synthetic data.

**Lesson:** Management/data separation must not classify all backup traffic as "trusted control"; **data destination authorization** determines data loss prevention.

## 41. Case Study 6: DR Failover Path Opens Management Access from the Data Zone

**Hypothetical scenario:** The primary administrative path to the data center uses a dedicated VPN, with firewalls restricting sources to PAM. When the primary VPN drops, a backup static route activates over a **transit link shared with data traffic**. Firewalls along the DR path lack the same policy set, unintentionally letting the data subnet reach management HTTPS.

### When Primary Path Is Healthy

~~~text
Admin -> PAM -> Mgmt VPN -> Firewall -> Mgmt targets
App subnet ---------------------------X
~~~

### Upon Failover

~~~text
Admin -> Transit Shared -> DR Router -> Mgmt targets
App subnet -> Transit Shared -------?-> Mgmt targets

Unverified backup path can change reachability.
~~~

### Investigation and Remediation

1. Identify **active next hops and route priorities** during failover.
2. Reconcile effective **SGs/ACLs/firewalls/VRF import/export** across both primary and secondary paths.
3. Never leave temporary "internal any/any" rules lingering on DR gateways.
4. Maintain **unified configuration code** and monitor drift between regions, never assuming identical policy names share identical semantics.
5. Drill **failover ALLOW admin JIT + DENY app→management** with defined stop conditions and rollback.
6. Log incident tickets, rule owners, and document fallback behavior if IdP/PAM also fail.

**Lesson:** Security boundaries must hold during **HA, DR, failover, and maintenance**, not just steady-state operation.

## 42. Safe Hands-On Exercise: Mapping Boundaries and Verifying Routes/ACLs

This lab can be done **on paper** or in an **authorized staging/isolated lab granted by the owner**. Use only read-only config inspections or approved synthetic test connections; never access unauthorized BMCs/SSH/admin endpoints, generate scan traffic, disable firewalls, or alter production routes.

### 42.1. Lab Model

~~~text
DATA Zone:
  namespace/shop-prod
  app checkout-api         10.20.10.20
  data-db                  10.20.20.30

MGMT Zone:
  bastion                  10.250.1.10
  server-admin             10.250.20.20
  BMC / OOB device         10.250.10.50

BACKUP Zone:
  approved repository      10.240.10.10

Admin:
  managed workstation ---> ZTNA/PAM ---> bastion

Expected:
  checkout -> data-db TCP/5432           ALLOW
  bastion -> server-admin TCP/22         ALLOW after JIT
  checkout -> server-admin TCP/22        DENY
  checkout -> BMC TCP/443                DENY
  general workstation -> BMC            DENY
  approved backup agent -> repository   ALLOW by role
  backup -> unknown tenant              DENY
~~~

Addresses are **illustrative RFC 1918 ranges**. If executing E2E in a lab, replace them with owner-approved environment endpoints; **never treat a connection timeout as sole proof that a firewall blocked correctly**.

### 42.2. Logic Evaluation Table

| Test Source | Destination | Expected | Reason |
|---|---|---|---|
| App checkout | Database TCP/5432 | ALLOW | Business dependency |
| App checkout | SSH server-admin TCP/22 | DENY | Data must not reach management |
| App checkout | BMC HTTPS TCP/443 | DENY | Port 443 is not always app HTTPS |
| Bastion JIT identity | SSH server-admin TCP/22 | ALLOW | Approved administrative path |
| Regular VPN workstation | Direct SSH server-admin TCP/22 | DENY | Must traverse ZTNA/PAM |
| Bastion | Arbitrary file-sharing HTTPS | DENY | Prevent egress/DLP bypass |
| Backup agent | Approved backup repository | ALLOW | Scoped data movement |
| Backup agent | External cloud tenant | DENY | Unauthorized resource |

### 42.3. Linux Route/Interface Inspection Commands (Read-Only)

~~~bash
# Run only on authorized lab hosts.
ip address show
ip route show
ip -6 route show
ip rule show

# Route lookup does not send packets to the destination:
ip route get 10.250.20.20
~~~

These commands report **local addresses, routes/rules**, and expected next hops for a destination. They **cannot verify full inter-VRF firewalls, VPN/SDN paths, or host-side authorization**. For real VRFs, inspect route tables/VRFs with platform-authorized tools; do not assume the commands above capture every flow.

### 42.4. Kubernetes Inspection Commands (If Lab Runs on K8s)

~~~bash
kubectl config current-context
kubectl get namespaces --show-labels
kubectl -n shop-prod get pods -o wide --show-labels
kubectl -n shop-prod get networkpolicy
kubectl -n shop-prod get networkpolicy -o yaml
kubectl get serviceaccounts -n shop-prod

# Never print Secret values or tokens to logs.
kubectl auth can-i create networkpolicies -n shop-prod
kubectl auth can-i get secrets -n shop-prod
~~~

**kubectl get** inspects resources in the Kubernetes API; it does not prove the CNI enforces policies. **kubectl auth can-i** evaluates authorization for the current identity/context, without replacing admission tests, network reachability checks, or all other rules.

### 42.5. Inspecting AWS VPC ACLs/SGs/Routes with Read Access

~~~bash
# IDs below are placeholders, not real resources.
# Replace with authorized lab account IDs.
aws ec2 describe-security-groups \
  --group-ids sg-0123456789abcdef0 \
  --region ap-southeast-1

aws ec2 describe-network-acls \
  --network-acl-ids acl-0123456789abcdef0 \
  --region ap-southeast-1

aws ec2 describe-route-tables \
  --route-table-ids rtb-0123456789abcdef0 \
  --region ap-southeast-1
~~~

Examine **outbound/inbound rules, protocols, ports, source/destination CIDRs, target attachments, routes, ordered NACL rules, and resource associations**. Never spot one ALLOW and conclude the entire path permits traffic.

### 42.6. Authorized Connectivity Verification

If the service owner provides an **authorized test SSH/HTTPS endpoint** in the lab, use an authorized probe tool limited to **one brief connection, sending no credentials and mutating no state** to verify **admin ALLOW/data DENY**. There is no "curl every management IP" command in this lab.

A **read-only** check against an approved public test host might look like:

~~~bash
# Run only after replacing the URL with an authorized lab endpoint.
# Never use --insecure to bypass TLS certificate verification.
curl --head --connect-timeout 3 --max-time 8 \
  --silent --show-error \
  https://approved-admin-test.example.test/
~~~

**This illustrates a read-only HTTP operation**, not definitive proof of SSH/BMC boundaries. For management targets, test **exact sources, exact destinations, and enforcement points**, never random public IPs or scanning.

### 42.7. Acceptance Form

~~~text
Lab ID:                MGMT-DATA-SEG-001
Timestamp/timezone:    [time]
Environment:           [authorized staging/lab]
Source principal:      [pseudonymous ID/service identity]
Source zone/host:      [DATA/ADMIN/OTHER]
Source interface/IP:   [verified]
Destination asset:     [asset ID and owner]
Destination zone/IP:   [verified]
Protocol/port:         [TCP/UDP/ICMP as applicable]
Expected route:        [VRF/next hop/firewall]
Observed route:        [read-only evidence]
Firewall decision:     [policy rule ID/ALLOW/DENY/UNKNOWN]
Identity policy:       [MFA/JIT/RBAC/mTLS if required]
Expected result:       [ALLOW/DENY]
Observed result:       [source and error/response]
Data movement:         [class/recipient/policy decision]
Backup/HA path:        [tested/not tested]
IPv4/IPv6:             [coverage]
Evidence:              [logs/trace, redacted]
Verdict:               [PASS/FAIL/INCONCLUSIVE]
Owner/change record:   [team/ticket]
~~~

**If no route exists**, the outcome does not prove a firewall DENY; it only shows the path was unreachable in that test state. To accept policy explicitly, obtain **configuration and telemetry from the exact enforcement point**, test ALLOW from authorized sources, and verify matching negative tests.

## 43. Acceptance Matrix for Management vs. Data Path Separation

The following table uses **SEC-01 through SEC-56** to verify functionality, boundary resilience, and DLP. A test may be marked **NOT_APPLICABLE** if the product/architecture lacks that component; record the justification rather than silently skipping it.

| Test ID | Scenario | Expectation |
|---|---|---|
| **SEC-01** | Application client calls app via public ingress | ALLOW per ingress/app policy |
| **SEC-02** | App workload calls DB per contract | ALLOW per service/DB identity |
| **SEC-03** | App workload calls SSH management target | DENY at the exact network boundary |
| **SEC-04** | App workload calls BMC admin HTTPS TCP/443 | DENY despite sharing HTTPS port |
| **SEC-05** | Arbitrary Internet source calls BMC/console | DENY |
| **SEC-06** | Regular workstation calls server-admin directly | DENY if policy mandates bastion |
| **SEC-07** | Managed admin device enters ZTNA/PAM | ALLOW after identity/MFA/posture policy |
| **SEC-08** | Admin lacks JIT for a host | DENY target/session |
| **SEC-09** | Admin holds JIT for exact host | ALLOW only within grant scope |
| **SEC-10** | JIT grant expires while session remains open | Revoke/terminate per SLO |
| **SEC-11** | Admin tries host outside approval | DENY despite active bastion session |
| **SEC-12** | Bastion→server SSH host key mismatch | Reject wrong host identity |
| **SEC-13** | Bastion→admin HTTPS certificate invalid | TLS validation DENY |
| **SEC-14** | Vendor access outside approved window | DENY per TTL/approval |
| **SEC-15** | Vendor VPN has route to entire MGMT zone | Detected and scope restricted |
| **SEC-16** | App VLAN acquires unintended inter-VLAN route | Firewall DATA→MGMT still DENY |
| **SEC-17** | VRF DATA mistakenly receives MGMT prefix | Route-leak alert and negative test |
| **SEC-18** | Management route fails over via DR circuit | Same source/identity/ACL constraints |
| **SEC-19** | Mgmt IPv4 policy is sound while v6 stays open | Detected and v6 bypass closed |
| **SEC-20** | Required ICMPv6/PMTUD on mgmt VPN | Filtered by exact type/code without outage |
| **SEC-21** | BMC uses default/shared credentials | Policy detects and remediates |
| **SEC-22** | BMC has dedicated NIC yet broad OOB routes | Do not declare isolated |
| **SEC-23** | New OOB gateway authorized to exact BMC | ALLOW with MFA/JIT/audit |
| **SEC-24** | Unapproved virtual media/console operation | DENY or alert per policy |
| **SEC-25** | NMS reads switch metrics via approved protocol | Read-only ALLOW |
| **SEC-26** | Monitoring credential attempts switch config edit | DENY |
| **SEC-27** | Router BGP/OSPF requires valid control traffic | Not broken by confusing control with management |
| **SEC-28** | Hypervisor management accessible from tenant VM | DENY |
| **SEC-29** | VM runtime identity tries altering virtual switch/port group | DENY per RBAC/IAM |
| **SEC-30** | Cloud app role tries modifying SG/route | DENY unless business-justified |
| **SEC-31** | Approved cloud change role edits scoped SG | ALLOW and audited |
| **SEC-32** | Private object-storage endpoint points to wrong account | IAM/resource policy DENY |
| **SEC-33** | Human operator uses public management API against policy | DENY or proper brokered access |
| **SEC-34** | Non-controller Kubernetes Pod calls privileged API | Lacks RBAC rights/excess egress |
| **SEC-35** | K8s node kubelet/admin endpoint exposed to data Pod | DENY via host/control protections |
| **SEC-36** | NetworkPolicy created but CNI does not enforce | Do not report false PASS |
| **SEC-37** | Two NetworkPolicies add allow-all onto app Pod | Additive union/permission expansion detected |
| **SEC-38** | Kubernetes default-deny breaks DNS dependency | Exact resolver path identified and narrowly fixed |
| **SEC-39** | BMC/host firewall after DNAT/SNAT sees altered source | Policy verifies exact effective source |
| **SEC-40** | Bastion attempts Internet HTTPS without business need | DENY via egress policy |
| **SEC-41** | Bastion SSH forwarding to unapproved destination | DENY/monitored per approved policy |
| **SEC-42** | Session copies file containing synthetic restricted marker | Appropriate DLP/action policy |
| **SEC-43** | Unapproved remote desktop clipboard/drive redirection | DENY/restricted |
| **SEC-44** | Backup agent writes to approved repository | ALLOW with verified repository identity |
| **SEC-45** | Backup agent writes to external tenant/bucket | DENY per cloud IAM/data policy |
| **SEC-46** | Backup restore/delete requires high privilege | JIT/dual approval when policy requires |
| **SEC-47** | Log ingestion from app and mgmt agents | ALLOW to exact collector |
| **SEC-48** | Telemetry agent attempts admin log-search API | DENY |
| **SEC-49** | SIEM operator exports logs outside approved workflow | DENY/audited per data policy |
| **SEC-50** | User IdP/PAM outage | Fail closed for new privileged grants; recovery tested |
| **SEC-51** | OOB gateway HA/failover | Restores management without opening data bypass |
| **SEC-52** | Break-glass activation and closure | Dual control, TTL, audit, rotate/revoke |
| **SEC-53** | Temporary route/firewall exception expires | Revoked, negative-retested |
| **SEC-54** | Logs disabled/insufficient sampling | Coverage UNKNOWN, never declared safe |
| **SEC-55** | IaC policy and runtime route/firewall diverge | Drift alert, owner review, and remediation |
| **SEC-56** | Production post-change validation primary/DR | Business ALLOW + forbidden access DENY |

### Classification Criteria

- **PASS:** exact source, exact route/enforcement point, and identity; legitimate flows run, unauthorized flows are blocked, and data movement complies with policy.
- **FAIL:** a data workload reaches an unauthorized management endpoint, admins cannot enter via the valid path, or an unauthorized export/snapshot path exists.
- **INCONCLUSIVE:** effective route/firewall state unknown, telemetry missing, CNI/host exceptions unverified, or probe failed because endpoint was down.
- **NOT_APPLICABLE:** component absent from product/architecture (e.g., no separate BMC or IPv6), verified and documented with evidence.

**The goal is bidirectional protection:** **the data path must not become an admin path**, and **the admin path must not become an uncontrolled data channel**. High ALLOW test pass rates never prove separation quality without negative tests.

## 44. Common Misconceptions and Mistakes

| Misconception | Why Wrong or Incomplete | Proper Approach |
|---|---|---|
| "Data plane and control plane are the same" | Forwarding data differs from orchestrating state | Classify by each flow's role |
| "Management plane is always control plane" | Many admin APIs handle ops/control; they overlap but differ | Identify consumer and action |
| "Different subnet means secure" | Routing/firewalls may allow any-to-any | Explicit zone ACLs, identity, tests |
| "VLAN builds a firewall between all VLANs" | L3 routing can interconnect VLANs | Inter-VLAN firewalls and controls |
| "VRFs never leak routes" | Import/export, BGP/static/transit can fail | Prefix filters + route monitoring |
| "All control traffic must run over OOB" | BGP/OSPF run on data/routing interfaces by design | Distinguish routing control from admin access |
| "Dedicated NIC equals secure OOB" | May share switches/VPNs/credentials | Separate failure domains and policies |
| "OOB networks don't need MFA since not public" | Laptops/VPNs/insiders may reach them | Gateway MFA/JIT, credential hygiene |
| "BMCs matter less than production servers" | Hold power/console/firmware/virtual media control | Protect BMCs as privileged assets |
| "Changing the SSH port isolates administration" | Port numbers don't replace authn/reachability | Source restrictions, PAM, host key verification |
| "HTTPS TCP/443 means web app" | Admin consoles/cloud APIs also use 443 | Destination identity, per-asset policy |
| "A bastion alone suffices without host firewall" | Bastion compromise can pivot to many targets | Bastion egress ACLs and target allowlists |
| "Initial MFA secures the whole session" | Session hijacking/expiry/posture drift remain | JIT TTL, session revocation |
| "PAM session recording blocks data loss automatically" | File transfers/exports can still occur | Separate DLP/data transfer policy |
| "JIT login rights allow downloading any file" | Login permission differs from data/action permission | App/DB/object-level authorization |
| "Vendor VPN can route to all management under contract" | Broad sources create lateral reachability | Asset-specific JIT and expiry |
| "Encrypted VPN tunnels skip host authentication" | VPN identity differs from endpoint identity | SSH/TLS/mTLS verification |
| "Private networks allow disabling SSH host key checks" | Bad DNS/routes/proxies can divert connections | Verify exact host identity |
| "Monitoring is trusted so give it any/any" | Collectors connect across zones | Separate ingest/pull/admin roles |
| "Syslog agents need SIEM query permission" | Push ingest differs from search/export | Send-only identity |
| "Kubernetes namespaces isolate management networks" | Namespaces are resource scopes, not firewalls | CNI NetworkPolicy + RBAC/host controls |
| "NetworkPolicy YAML alone drops packets" | CNI may not enforce or hostNetwork bypasses | Test actual enforcement |
| "Default-deny policy overrides older allow policies" | Standard NetworkPolicy has additive semantics | Compute union of all allows |
| "Pod needs HTTPS so allow TCP/443 everywhere" | Cloud control APIs also run on 443 | Destination/identity/actions |
| "K8s API server is an ordinary service" | Rights to modify resources/secrets/netpol are sensitive | Separate API RBAC/IAM/control path |
| "Cloud app role may tweak SGs to self-heal" | App compromise could open policy boundaries | Separate deployment/admin identities |
| "Private endpoint guarantees right tenant for data" | Account/resource IAM can still permit others | Account/bucket/tenant authorization |
| "Backups are management traffic so no DLP needed" | Snapshots contain massive sensitive data | Dedicated repository/data governance |
| "OOB data transfers need no control" | Virtual media/consoles can move data | Session/transfer controls |
| "Just block DATA→MGMT traffic" | Bastions/backups can export data outward | Egress DLP on management zone |
| "Host login rights authorize exporting the DB" | Host access differs from business/data authorization | Least privilege to object/action |
| "Security Group allowing 443 guarantees connectivity" | Routes, NACLs, host firewalls, TLS still apply | End-to-end flow validation |
| "Stateful and stateless return rules work identically" | Stateless NACLs require return-path rules | Follow each firewall's semantics |
| "Blocking IPv4 prevents IPv6 bypass" | Routes/address families are independent | Dual-stack review/test |
| "No DNS resolution for mgmt hostname means IP unreachable" | Direct IP path may remain open | Routes/firewalls are DNS-independent |
| "Safe primary path implies safe failover path" | DR gateway/transit policies can diverge | Test HA/DR negative flows |
| "Blocking all admin routes increases security" | Risks unrecoverable incident lockout | Approved HA/OOB/break-glass |
| "Break-glass means an always-on public admin console" | Creates a permanent bypass | Dual approval, limited OOB, TTL |
| "Validating policy-as-code YAML suffices" | Runtime drift and enforcement gaps remain | Review effective configurations |
| "No BMC logs means nobody logged in" | Coverage/vendor features may be absent | Combined PAM/firewall/device audits |
| "A timeout reaching BMC proves firewall DENY" | Missing route or powered-off BMC also times out | Rule/flow evidence plus positive test |
| "One source test represents the whole network" | AZ/region/VRF/DR paths vary | Test each significant path type |
| "One shared admin account eases auditing" | Shared identity destroys attribution/rotation | Individual short-lived identities |
| "Changing admin password ends an incident" | Route leaks/tokens/data copies persist | Credential + boundary + data audit review |
| "More raw payload in logs is always better" | Creates a new sensitive data store | Data minimization, redaction, retention |

## 45. Self-Check Questions

1. Distinguish **data plane, control plane, and management plane** with three data center examples.
2. Why can a Kubernetes API server involve both control and management workflows?
3. What elements compose a management path besides NICs, VLANs, and IPs?
4. Why can business data traveling over a private network still constitute **data egress across a trust boundary**?
5. How does in-band management differ from OOB management in networking, resilience, and cost?
6. Does a dedicated BMC NIC automatically block paths from VPN clients to the BMC? Why or why not?
7. How do VLANs, subnets, and VRFs address different layers?
8. When can VRF route leaking break separation? How do firewalls reinforce it?
9. Why is TCP/443 insufficient to distinguish business HTTPS apps from cloud admin consoles?
10. What minimum trust zones does a reference architecture require?
11. How do you build a flow inventory covering apps, databases, bastions, BMCs, and backups?
12. Why test **data→management DENY** alongside **bastion→management ALLOW**?
13. How does a stateful firewall handle SSH return packets differently from a stateless NACL?
14. What does verifying an **SSH host key** prove that a VPN tunnel does not?
15. How do PAM, JIT, and MFA divide responsibilities?
16. Why doesn't JIT expiration automatically close an active session?
17. Under what conditions can a bastion become a pivot host?
18. Why do SSH forwarding/SFTP and remote desktop clipboards intersect with DLP?
19. Which BMC capabilities make it an especially sensitive security asset?
20. How must source access and credentials be governed for IPMI/Redfish/virtual media?
21. How should SNMPv3 read-only vs network config API permissions differ?
22. Why doesn't **BGP/OSPF control traffic** necessarily belong on the management VRF?
23. Through which actions can virtualization managers and SDN controllers impact the data plane?
24. If a VM runtime role can edit virtual switches, what remains of VLAN isolation?
25. How can a cloud API over HTTPS/443 alter routes or firewalls?
26. What IAM/account constraints do private cloud endpoints need to prevent data loss?
27. What ServiceAccount/RBAC/egress should a Kubernetes Pod have if it does not need the API server?
28. What happens if a CNI does not enforce created NetworkPolicies?
29. Why doesn't a new default-deny egress policy override another allow-all policy?
30. How do CoreDNS and NodeLocal DNSCache alter DNS egress design?
31. How does logging ingestion differ from SIEM search/export permissions?
32. Why should backup control requests be separated from payload transfers?
33. How do you verify a backup reaches only an approved repository/account/tenant?
34. Which data fields in logs require masking or strict retention limits?
35. Where must BGP/route propagation be audited when separating management/data over hybrid VPNs?
36. How can IPv6 and NAT64 alter an egress path audited only for v4?
37. What must be tested across primary and DR paths before concluding security parity?
38. During an IdP/PAM outage, how should **fail closed** and **break-glass** work together?
39. Why can't open SSH from any corporate subnet serve as permanent break-glass?
40. Who can edit firewalls/NetworkPolicies/cloud IAM, and why does that right directly affect segmentation?
41. What alert and test should trigger if a management prefix appears in the DATA VRF?
42. In Case Study 1, why is a route leak alone insufficient to prove BMC compromise?
43. In Case Study 2, why do application cloud IAM permissions break boundaries despite separated L3/L4 traffic?
44. In Case Study 3, why does PAM recording fail to stop all file exports?
45. In Case Study 4, what risk arises from separating BMC NICs while retaining shared credentials?
46. In Case Study 5, why doesn't a private object-storage endpoint guarantee backups stay in the right tenant?
47. In Case Study 6, how must backup/DR routes be verified to avoid management access from the data zone?
48. When an admin SSH attempt times out, how do you distinguish route, firewall, TLS/SSH identity, and authorization errors?
49. To declare segmentation **PASS**, what evidence is required from firewalls, identity, routing, and DLP?
50. Design an **ALLOW/DENY** matrix for three sources (App Pod, Admin workstation, PAM bastion) toward three targets (DB, server-admin, BMC).

## 46. Key Takeaways

**Separating management paths and data paths** aims to stop an application/data-network incident from spreading to **interfaces capable of configuring, operating, or copying infrastructure**. Distinguish the **data plane** (transporting/processing data), **control plane** (orchestrating state), and **management plane** (administrative access), while recognizing that certain APIs/devices serve multiple functions. **VLANs, VRFs, subnets, and dedicated OOB** establish logical/physical separation; they are trustworthy only alongside **route policies, firewalls, identities, managed endpoints, and negative tests**.

Standard administrative paths should flow through **managed admin workstation → MFA/ZTNA or admin VPN → PAM/bastion/JIT → target-specific SSH/HTTPS/API**, backed by **server identity verification, RBAC, and audit**. **BMC, network device, hypervisor, cloud admin API, and Kubernetes API/kubelet** interfaces need dedicated controls; keep them off the public Internet and never let data workloads hold cloud/cluster credentials capable of rewriting security boundaries. **A management path is not automatically safe**: if bastions, SIEMs, remote desktops, or backups hold unconstrained data export rights, they become exfiltration vectors over HTTPS/SSH despite separated networks.

A complete design governs **both data→management reachability and management→unapproved data destinations**, while allowing legitimate dependencies such as **DNS, NTP, PKI, monitoring, backups, and software updates** under owner-governed policies. Boundaries must hold across **IPv4/IPv6, VPN/peering, cloud private endpoints, containers/Kubernetes, hybrid clouds, and primary/DR/failover**. For outages, rely on **HA OOB/bastions and approved, time-bound, audited break-glass** rather than a permanent public admin bypass.

Acceptance rests neither on neat diagrams nor on an unpingable subnet. Reconcile **effective routes/VRFs, firewall/SG/NACL/NetworkPolicy enforcement, identity permissions, TLS/SSH verification, PAM sessions, destination/tenant data policies, and runtime logs**. Declare separation successful only when **authorized admins reach approved assets, workloads/data clients cannot touch management endpoints, backups/logging continue working properly, and no unauthorized data export paths exist via administrative channels**.
