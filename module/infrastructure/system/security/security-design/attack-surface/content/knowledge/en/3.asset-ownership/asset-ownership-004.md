# Host Asset

Servers, workstations, virtual machines, and compute nodes are where applications, services, and data actually run. They connect to networks, receive identities, store credentials, execute code, and provide administrative access points. If a host is missing from the asset catalog or lacks a clear owner, the organization may not know who needs to patch it, who is allowed to change configurations, what data resides on it, or what paths could lead from the host to critical systems.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, host asset management is part of asset inventory and attack surface reduction. The goal is to identify each relevant host, understand its role and exposure, link the host to owners, identities, networks, workloads, and data, and then prioritize hardening and track changes.

## 1. What is a host asset?

A **host asset** is a compute system with a distinct identity and management lifecycle, capable of running an operating system or runtime environment and participating in the organization's operations. A host can be a physical device, virtual machine, cloud server, employee workstation, office server, compute cluster node, or specialized appliance capable of executing workloads and connecting to a network.

Common examples:

| Host category | Examples | Characteristics to manage |
|---|---|---|
| Physical server | Server in a data center, branch office server | Hardware, firmware, OS, physical location, management ports, and network connections |
| Virtual machine | VM on internal virtualization or cloud | Instance ID, source image, snapshots, machine configuration, security groups, and provisioning lifecycle |
| Workstation | Employee or contractor laptop, desktop, workstation | User, disk encryption status, EDR, local admin privileges, updates, and remote access capabilities |
| Cloud server | Compute instance, bare-metal instance, server in a cloud account | Cloud account/project, region, subnet, attached role, metadata service, and public configuration |
| Compute cluster node | Kubernetes node, worker node, data processing node | Cluster, node pool, running workloads, node permissions, and administrative flows |
| Specialized host | OS-based network device, security appliance, industrial control server | Firmware, management interface, specialized protocols, update constraints, and vendor dependencies |

The boundary between host and workload should be clearly recorded. A VM may run multiple services; a Kubernetes node may run many pods; a container may be created and destroyed continuously. The host is the underlying platform asset or execution device, whereas applications, container images, pods, and processes are workloads or components running on the host. Their relationship is critical when tracing attack paths.

A host is also not synonymous with an IP address or hostname. IPs can change, hostnames can be reused, and a single host may have multiple network interfaces. Use a stable platform or organizational identifier, then link active names and addresses to that identifier.

## 2. Why inventory host assets?

A host often sits at the intersection of multiple parts of the attack surface:

- The host receives connections from users, partners, other services, or management networks.
- The host executes application code and processes data.
- The host uses service accounts, workload identities, keys, or secrets.
- The host can access databases, storage repositories, internal APIs, or the cloud control plane.
- The host generates logs and security signals to detect anomalous activity.

When a host is absent from the inventory, security processes may fail to apply properly: the machine goes unpatched, lacks EDR, is not backed up, falls outside monitoring scope, or is not decommissioned when no longer used. An old host still connected to the network can become an overlooked entry point; a test machine with production permissions can create a path to critical data.

A good inventory helps answer:

1. Which hosts exist or can access the system?
2. What function does the host serve, which environment does it belong to, and who is accountable?
3. Which operating system, version, and workloads is the host running?
4. Where can the host be accessed from, via which interfaces, and with which identities?
5. Which data, services, and trust boundaries does the host connect to?
6. Which controls are active, and what is the latest update evidence?
7. Is the host still needed, and has the decommissioning process been completed?

## 3. Building verifiable host records

A host record needs enough information for operations teams to locate the exact asset, understand its impact, and assign remediation to the right person. Do not rely on a single field like IP or machine name to identify a host.

### 3.1. Identification and location

Identification fields should include:

| Field | Meaning |
|---|---|
| Asset ID | Stable identifier in the CMDB or inventory system |
| Platform ID | Instance ID, VM ID, device ID, or ID issued by the management platform |
| Hostname/FQDN | Current machine name and fully qualified domain name if available |
| Serial or hardware ID | Serial number or hardware ID for physical devices |
| IP and interface | IPv4/IPv6 addresses, network interfaces, and observation timestamp |
| Location | Cloud account/project, region, zone, cluster, data center, or physical site |
| Environment | Production, staging, development, test, or lab |
| Lifecycle status | Requested, provisioning, active, maintenance, inactive, or decommissioned |

Mutable values must include an observation timestamp. For example, an IP recorded from DHCP yesterday does not prove the host currently uses that address. If a hostname is reused, mapping history must distinguish the old asset from the new one.

### 3.2. Roles and owners

Each host needs an accountable person or team. Distinguish the following roles:

- **Business owner:** accountable for purpose, criticality, and business impact if the host goes down.
- **Technical owner:** accountable for design, configuration, operations, and handling changes to the host.
- **Custodian/operator:** directly administers hardware, OS, virtualization platform, or cloud services.
- **Security contact:** coordinates risk assessments, tracks controls, and supports security finding remediation.

One person can hold multiple roles, but the record must show which responsibility is assigned. Generic groups such as "IT" or "Cloud" are usually insufficient to turn a specific finding into assigned work. An owning team and an active contact channel are required.

### 3.3. Configuration, workloads, and data

Record attributes that help understand what the host does and what impact it can cause:

- Provider or platform, machine type, CPU, memory, and architecture where relevant.
- Operating system, version, kernel, firmware, and support status.
- Machine role: web server, application server, database host, bastion, worker, user endpoint, or specialized device.
- Listening services and ports; management agents and remote access tools.
- Associated workloads, applications, container runtime, cluster, and images.
- Data processed or stored; classification level and protection requirements.
- Machine identities, service accounts, workload identities, secrets, and certificates that may be used.
- Backup, recovery, logging, EDR, and configuration management policies.

Do not store secret values such as passwords, private keys, or tokens in the CMDB. Record only credential types, the secrets management system, the owner, and the corresponding revocation procedure.

## 4. Discovering hosts from multiple sources

No single data source reflects all hosts completely. Combine data from existing management systems, platforms, and observability sources, then reconcile by identifier.

| Source | Can discover or verify | Limitations to note |
|---|---|---|
| CMDB or asset catalog | Asset ID, owner, purpose, status, and lifecycle | May miss auto-created hosts or contain outdated info |
| Cloud inventory/API | Instances, account/project, region, tags, subnet, roles, and machine state | May miss accounts or regions not yet connected to the inventory workflow |
| Virtualization platform | VMs, hypervisors, templates, snapshots, and resource configs | Must link VMs to business systems and owners |
| EDR/endpoint management | Devices with agents installed, OS, protection status, and last check-in | Hosts without agents or with disabled agents may not appear |
| DHCP, DNS, and IPAM | Name mappings, IPs, leases, and network zones | Point-in-time data; IPs are not persistent identifiers |
| Network and firewalls | Hosts generating traffic, open ports, network zones, and connections | Traffic observation alone does not determine owner or purpose |
| Vulnerability management | Scanned hosts, OS, and vulnerability findings | Scan scope and credentials may not cover every asset |
| IaC and deployment systems | Hosts declared in configs and provisioning workflows | Declared config may differ from running state |
| Procurement and device management | Devices purchased, issued, or returned | Does not fully reflect current config or network status |
| Authentication and admin logs | Hosts or identities that accessed systems | Logs may be incomplete, expired, or unlinked to an asset ID |

### Reconciliation workflow

1. Collect records from authorized sources.
2. Normalize hostnames, platform IDs, serial numbers, accounts, regions, and network addresses.
3. Match records using stable IDs first; use hostnames or IPs only as supporting signals.
4. Handle cases where one host has multiple IPs, multiple hostnames, or multiple agent records.
5. Detect assets appearing in only one source, duplicate assets, and assets no longer observed.
6. Assign verification to the technical owner or operations team.
7. Update status and store the source, timestamp, and confidence level of each conclusion.

For example, the cloud inventory shows a running VM, while the CMDB has no corresponding record. This is an unreconciled asset, not immediate proof that the VM is unauthorized. Verify the account, tags, creator, workload, and owner; then add a record or handle according to asset governance processes.

## 5. Classifying hosts by exposure and role

Classification helps security teams know which hosts need stricter controls and where to test. Multiple dimensions can be combined instead of attaching one simplistic label.

### 5.1. By reachability

- **Internet-facing:** has an address or service directly reachable from the Internet.
- **Partner-facing:** connects to partner networks or services.
- **Internal:** reachable only via internal networks or internal identities.
- **Management plane:** used to administer hosts, infrastructure, accounts, or other systems.
- **Isolated/restricted:** resides in a restricted network zone with only approved access paths.

Classification must be based on actual reachability paths, including firewalls, load balancers, VPNs, proxies, peering, routes, and access permissions. A host without a public IP can still be reached via an intermediary host or compromised internal service.

### 5.2. By criticality

Evaluate business role, data, permissions, and impact if the host is taken over:

| Level | Examples | Consequences to consider |
|---|---|---|
| Very high | Admin bastions, identity servers, hosts holding keys or processing critical data | Can open paths to many systems or broad privileges |
| High | Production servers, database hosts, production deployment runners | Can directly impact critical services or data |
| Medium | Staging servers with internal links, workstations handling business tasks | Can act as a pivot or hold non-public data |
| Lower | Isolated lab machines, test devices without real data | Impact is usually more limited, yet connections and lifecycle still need control |

Criticality does not replace risk assessment. A lab host can become high risk if it holds production secrets or connects to the management network. Conversely, a public host may have limited impact if it serves only static content and is well isolated.

## 6. Linking hosts to the attack surface

To evaluate a host, understand its interaction points and relationships. A single host may have multiple entry points:

- Listening application or API service ports.
- SSH, RDP, management interfaces, support agents, or remote management tools.
- Cloud control plane, hypervisor, or Kubernetes node management interfaces.
- Scheduled tasks, job runners, update agents, and deployment tools.
- File-sharing services, databases, or internal protocols.
- Machine identities and access permissions to APIs, secrets, or data stores.

For each host, record access sources, ports/protocols, target services, authentication methods, identities used, and further reachable targets. Outbound connections also matter: a host may call external APIs, download packages, exfiltrate data, or access the control plane.

### Tracking trust boundaries

A host may sit at one or more trust boundaries:

- Internet or partner network to DMZ.
- User network to server network.
- Application host to database.
- Workload on a node to cluster management services.
- Virtual machine to cloud control plane or metadata service.
- Build host to artifact registry and deployment environments.

At each boundary, identify traversing data and identities, exercised permissions, authentication controls, and monitoring capabilities. Do not assume that because a host is on an internal network, every process on it is trustworthy.

### Example of an attack path

A production web server receives Internet traffic. The application has an input handling vulnerability and runs under a service account permitted to read multiple data stores. If the host also permits SSH access from a broad administrative zone, an attacker could seek to pivot from the application flaw to data access or lateral movement to other systems.

The following diagram illustrates a hypothetical chain to verify:

```mermaid
flowchart LR
    A["Internet"] --> B["Load balancer / WAF"]
    B --> C["Web host"]
    C --> D["Application process"]
    D --> E["Service identity"]
    E --> F["Database / object storage"]
    C -. "Remote administration" .-> G["Management network"]
    G --> H["Bastion / admin host"]
    classDef exposed fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef internal fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class A,B,C exposed
    class D,E,F,G,H internal
```

This is an illustrative model, not a claim that a specific host has such vulnerabilities or permissions. When applying it, verify actual network configurations, processes, identities, data permissions, and logs. Controls such as narrowing service identity permissions, isolating management zones, restricting outbound connections, and monitoring processes help reduce the chance of chaining steps into a complete attack path.

## 7. Hardening hosts by role

Host hardening starts with a baseline appropriate to the OS type and role, followed by verifying live state. A secure configuration for a workstation is not necessarily suitable for a database host or specialized appliance.

### Operating system and software

- Use supported OS and firmware versions; plan replacements for end-of-life versions.
- Apply patches based on severity, reachability, and host criticality.
- Remove or disable unnecessary services, packages, ports, and default accounts.
- Use version-controlled standard configurations; detect drift between baseline and running state.
- Restrict installed software and control installation sources.

### Identities and permissions

- Use individual accounts for interactive access and separate identities for workloads.
- Restrict local administrator/root privileges; grant elevated access based on need and time limits.
- Enable MFA for administrative access where possible; use bastions or centralized access management solutions.
- Do not embed secrets in images, scripts, user data, or readable config files.
- Store secrets in dedicated secrets management systems, limit permissions, and rotate as needed.
- Revoke accounts, keys, and certificates when the host or user no longer needs access.

### Network and service surface

- Open only necessary ports and protocols; restrict access sources by role.
- Segment hosts by environment, function, and sensitivity level.
- Restrict outbound connections to reduce tool downloading, data exfiltration, or lateral movement.
- Separate management interfaces from business traffic.
- Protect platform metadata services and control interfaces per provider recommendations.
- Periodically review firewall rules, security groups, routes, and VPN connections.

### Detection and recovery

- Install and maintain EDR/endpoint protection suitable for the platform.
- Collect authentication, privilege change, process, service, configuration, and critical connection logs.
- Synchronize time so events can be correlated across hosts and other services.
- Monitor agent health, last log check-in, updates, and protection policies.
- Back up necessary data and configurations; test recovery capability per business requirements.
- Define procedures to isolate hosts, preserve evidence, and rebuild from trusted images.

### Cloud hosts and virtual machines

For cloud hosts, add platform-specific controls:

- Bind the host to the correct account/project, region, subnet, security group, and owner.
- Use vetted, updated standard images; manage images, snapshots, and templates through their lifecycle.
- Attach workload identities with least privilege; avoid long-lived access keys on the machine.
- Verify metadata service accessibility and restrict permissions to retrieve identity tokens from it.
- Monitor changes to tags, roles, public addresses, disks, snapshots, and network configs.
- Delete or revoke unneeded snapshots, disks, and IPs per retention workflows.

### Container hosts and orchestration clusters

Container hosts need management at both node and workload layers:

- Use maintained, patched node images; limit node administration privileges.
- Separate node pools by trust level and workload type when architecture requires it.
- Prevent untrusted workloads from using host privileges or mounting sensitive resources without justification.
- Restrict container runtime and service account permissions; apply appropriate network policies.
- Track pods, images, node assignments, and cluster config changes to link workloads to their underlying hosts.
- When pods or containers are replaced, retain historical links to the node, image, and identity that ran them.

For specialized appliances or legacy systems that cannot be updated conventionally, document limitations, compensating controls such as network segmentation, allowlists, enhanced monitoring, and a replacement plan.

## 8. Managing the host lifecycle

Hosts must follow a workflow from request through decommissioning. Every stage can open or close entry points.

| Stage | Actions required | Evidence to retain |
|---|---|---|
| Request | State purpose, environment, data, criticality, and owner | Provisioning request and approvals |
| Provisioning | Select image, network, identity, baseline, and management tools | Initial configuration, asset ID, and creation source |
| Handover | Attach business owner, technical owner, operations team, and contact channel | Confirmed asset record |
| Operations | Patch, monitor, back up, review permissions, and check baseline | Control status, logs, and change history |
| Change | Assess impact when changing role, network, data, image, or permissions | Change record and verification results |
| Maintenance | Track downtime, support access permissions, and temporary configs | Maintenance log and restoration confirmation |
| Decommissioning | Remove from network, revoke identities, handle data, and update inventory | Deletion/revocation confirmation and final status |

Do not mark a host as decommissioned simply because it stops responding to ping or was deleted from one management console. Check instances, disks, snapshots, IPs, DNS, accounts, keys, certificates, backups, and dependent connections. If data must be retained per policy, record storage location, access permissions, and expiration date.

## 9. Detecting drift and unmanaged hosts

Signs requiring investigation include:

- A host running in the cloud with no asset record or owner.
- A host present in the CMDB but unseen on the platform or network for a long time.
- A host missing EDR, management agents, or sending no logs for an extended period.
- A host running an unsupported OS or with unapplied critical patches.
- A host exhibiting new ports, services, public IPs, or permissions outside approved changes.
- A test host holding real data, secrets, or connectivity to production.
- A retired host whose accounts, snapshots, disks, or network rules still exist.

A single indicator may have a valid cause. For example, an offline agent may be due to a powered-off host or network maintenance. Record the discovery source, timestamp, confidence, and verification results before drawing conclusions. Hosts lacking an owner or identifiable purpose should enter the asset governance workflow to assign someone to resolve them.

To detect drift, compare intended state in IaC or baselines with live state. When discrepancies appear, determine whether it is an undocumented legitimate change, out-of-band configuration, or a sign of compromise. Avoid auto-remediating a critical host without understanding operational impact and required change approvals.

## 10. Prioritizing hosts by risk

Not all hosts can be handled simultaneously. Prioritize by reachability, criticality, permissions and data, control status, and data certainty.

| Factor | Assessment question |
|---|---|
| Exposure | Does the host expose public services, partner connections, or broad admin interfaces? |
| Backing assets | What data does the host process, and which business services does it support? |
| Permissions | Does the host or workload hold admin rights, broad data reads, or code deployment privileges? |
| Protection status | Is the OS still supported, and are patches and EDR active? |
| Connectivity | Which networks, secrets, databases, or control planes can the host reach? |
| Detectability | Are logs, alerts, and accountable responders ready? |
| Data confidence | Have the Asset ID, owner, config, and status been verified recently? |

Examples of prioritization decisions:

| Host | Assessment | First actions |
|---|---|---|
| Production web host with public IP, OS nearing end-of-support | High exposure and rising patch risk | Plan upgrade, review services/ports, verify EDR and app permissions |
| Bastion with multi-zone admin access but no MFA | Can expand access across many hosts | Enable MFA, restrict sources, use on-demand access, and log sessions |
| Employee workstation not sending EDR logs | Lacks detection and response visibility | Verify agent, device status, and management connectivity |
| Test VM with role reading production bucket | Non-production environment holds real data access | Narrow or revoke role; check data and secrets on VM |
| Old server powered off, yet snapshots and service account remain | Asset may still retain residual data and permissions | Confirm retention needs, restrict access, revoke identities, and schedule deletion |

When prioritizing, document evidence, accountable person, actions, deadlines, and completion criteria. If immediate patching is impossible, apply appropriate interim mitigations such as network isolation, disabling unneeded services, restricting access sources, or increasing monitoring, while setting a review deadline.

## 11. Tracking inventory quality

A host catalog is useful only when kept up to date and reconcilable. Operational metrics to track include:

- Percentage of active hosts with a confirmed Asset ID and owner.
- Number of active hosts appearing in only one data source.
- Number of hosts missing required EDR, logging, or management tools.
- Number of hosts running end-of-support OS or overdue for patching.
- Number of hosts with unapproved admin interfaces or public services.
- Number of hosts lacking recent verification or with unknown purpose.
- Number of retired hosts with remaining IPs, disks, snapshots, accounts, or permissions.
- Average time from discovering a new host to assigning an owner and baseline.

Each metric requires a clearly defined scope and denominator. For instance, EDR coverage should only count host types supported by the EDR solution and required by policy. Specialized devices with exceptions must be tracked separately alongside compensating controls.

Schedule periodic reconciliation and trigger updates on events: provisioning new machines, network changes, owner changes, OS upgrades, added workloads, role changes, or host decommissioning. In highly dynamic cloud and container environments, use automated inventory sources and retain history to track short-lived assets.

## 12. Applied example: inventorying an application server cluster

An operations team has three VMs running an ordering application, one VM running an invoice-processing worker, and one bastion for administration. The initial catalog recorded only hostnames and IPs. When reconciling cloud inventory, EDR, and CMDB, the team found a worker VM with no owner, a bastion using an overly broad role, and a staging VM still able to access a production bucket.

The team enriched records per host:

| Host | Role | Owner | Items to address |
|---|---|---|---|
| app-prod-01 | Production web/application | App platform team | Verify ports, baseline, EDR, and workload permissions |
| app-prod-02 | Production web/application | App platform team | Reconcile OS version and database connections |
| app-prod-03 | Production web/application | App platform team | Check network config and patch schedule |
| invoice-worker-01 | Invoice processing | Unassigned, needs owner | Identify data, identities, and storage permissions |
| bastion-admin-01 | Host administration | Infrastructure team | Narrow role, enable MFA, and log sessions |
| app-stage-01 | Staging | Development team | Revoke production bucket read access if unneeded |

Next, the team verified entry points and connection paths, updated owners, applied role-based baselines, and recorded remediation evidence. They also verified that the worker reads only the needed data scope, the bastion reaches only approved hosts, and staging no longer holds unneeded production permissions. After changes, the inventory was reconciled again against cloud inventory and EDR.

The outcome was not merely a list of six machines. The team now knew what each host did, who was accountable, where it could be reached from, what permissions were in use, and which paths could lead to critical data.

## 13. Self-check list

Before considering a host asset managed, verify:

1. Does the host have an Asset ID or stable platform identifier, hostname, and current location?
2. Are the business owner, technical owner, and operations team clearly defined?
3. Are the OS, version, role, workloads, and associated data known?
4. Have management interfaces, listening services, access sources, and outbound connections been identified?
5. Are machine identities, permissions, secrets, and certificates managed under least privilege?
6. Does the host have an appropriate baseline, patching, EDR, logging, backups, and recovery procedure?
7. Has the host been reconciled across CMDB, cloud inventory, EDR, and network sources?
8. Do lifecycle status and decommissioning workflows handle disks, snapshots, IPs, DNS, and identities?
9. Do exceptions or discrepancies have an owner, evidence, deadline, and closure criteria?

If any answer is missing, record the gap, the source to verify, and the accountable person. A well-managed host asset must have a clear identity, specific purpose and owner, explainable access paths, evidenced controls, and an up-to-date lifecycle status.
