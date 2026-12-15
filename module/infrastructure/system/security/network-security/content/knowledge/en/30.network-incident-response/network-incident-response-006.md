# Isolating endpoints while preserving evidence: decision-making and execution in network incident response

## 1. Why is isolating an endpoint not just "pulling the network cable"?

When a workstation shows signs of malware infection, a server opens anomalous connections, or a VM is suspected of unauthorized access, the fastest impulse seems to be **cutting the network or powering off the machine**. Yet those two actions carry very different consequences and can destroy crucial evidence: active TCP connections, processes running in RAM, in-memory decryption keys, data not yet flushed to disk, or traces of an interactive attacker.

Conversely, hesitating to collect evidence can allow **data theft, ransomware encryption, lateral movement, and sabotage** to keep spreading. Responders must balance **immediate harm reduction** against **preserving authentic, intact, traceable, and analyzable evidence**. This is both a technical and business decision—never a rigid script that always says "capture RAM before isolating."

~~~text
Signal: EDR alerts that a host is communicating with a suspicious destination
          |
          v
Verify host / impact / confidence / ongoing activity
          |
          +-- Immediate risk of data loss or lateral spread?
          |      -> Isolate via the safest feasible method while
          |         preserving telemetry and logging every change
          |
          +-- Safe rapid collection window, authorized staff & tools ready?
                 -> Capture prioritized volatile evidence, then isolate
          |
          v
Verify the isolation boundary actually holds
          |
          v
Collect, build timeline, maintain chain of custody, investigate root cause
~~~

**Key message:** the goal is **stopping harmful activity while preserving the maximum amount of trustworthy evidence**. Never sacrifice organizational or human safety just for a "clean" RAM image, and never power off by default when less destructive network containment works.

### Learning objectives

After this lesson, learners can:

1. Distinguish **detection, triage, containment, evidence preservation, eradication, and recovery**.
2. Identify the **endpoint** to isolate, its identity, and paths that could bypass policy.
3. Choose an isolation tier based on **severity, urgency, confidence, and business impact**.
4. Recognize **volatile** evidence, on-disk evidence, and off-host trace sources.
5. Apply **chain of custody**, UTC timestamps, hashing, collection methods, and change documentation.
6. Analyze trade-offs across EDR network containment, NAC/quarantine VLANs, firewall ACLs, VPN revocation, VM/cloud isolation, and shutdown.
7. Gather bounded observations on Windows/Linux without confusing **read-only commands** with **zero-impact forensic acquisition**.
8. Test isolation across **egress, ingress, IPv4/IPv6, Wi-Fi/VPN, management planes**, and established sessions.
9. Protect evidence against deletion, overwriting, timezone skew, secret leakage, and unauthorized access.
10. Build playbooks, test matrices, and runbooks for handoff to digital forensics and system recovery.

This topic belongs to the **Network Incident Response** chapter of the **SECURITY_NETWORK_SECURITY** module: applying network segmentation, firewalls, VPNs, IDS/IPS, DNS, cloud networking, packet capture, TLS, and intrusion monitoring to control incidents **without destroying the ability to uncover the truth**.

> **Practice rules:** isolate or collect data only on assets and scopes authorized by the organization. Commands and templates below are guidance for labs or authorized IR procedures; never run them blindly on production, never open personal files out of approved scope, and never power off hosts, edit ACLs, delete malware, or pull drives without assessing consequences. If an incident poses immediate harm, prioritize safety, notify the incident commander, and follow the approved emergency playbook.

## 2. Concepts: containment, preservation, acquisition, and recovery

| Activity | Purpose | Example | Not to be confused with |
|---|---|---|---|
| **Triage** | Verify signals, classify urgency | Correlate EDR alert with host, user, traffic, change timeline | Concluding malware from one IP |
| **Containment** | Curb attacker's ability to cause ongoing harm | EDR isolation, egress ACL block, quarantine VLAN | Eradicating malware completely |
| **Evidence preservation** | Keep the ability to prove what occurred | Freeze retention, protect EDR logs, seal evidence images | Just taking a few screenshots |
| **Acquisition** | Collect evidence via controlled workflows | Memory capture, disk image, log export, network flows | Guaranteeing zero data modification |
| **Analysis** | Build timeline, determine scope/attack path | Join process trees, DNS, proxies, identities, flows | Replacing legal judgment |
| **Eradication** | Remove persistence mechanisms | Reimage, revoke/rotate credentials, patch vulnerabilities | Running before required evidence is preserved |
| **Recovery** | Restore services in a trusted state | Rebuild from clean image, test policies and telemetry | Reopening network just because ping works |

An **endpoint** here is any end system susceptible to compromise: laptop, workstation, server, VM, container/Pod, IoT/OT device, or specialized workload. **Not every endpoint has an EDR agent or persistent disk.** Isolation and preservation must fit the OS, admin authority, lifespan, and operational impact.

### 2.1. Properties to preserve during evidence collection

- **Integrity:** evidence content is unaltered outside documented processes.
- **Authenticity/provenance:** evidence comes from the right host/source/tenant, collected by an identified actor with documented tools.
- **Completeness within scope:** key sources captured; missing gaps explicitly noted.
- **Repeatability:** independent reviewers can verify methods, hashes, timelines, and conclusions.
- **Confidentiality:** evidence often holds credentials, customer data, and personal data; encrypt and restrict access.
- **Chain of custody:** continuous tracking of who received, stored, handed off, analyzed, and moved evidence.

### 2.2. Impact of every action on evidence

Even seemingly read-only commands like `ps`, `ss`, `Get-Process`, or an EDR query alter system state: spawning processes, touching caches, writing command history, generating audit events, shifting timestamps, or modifying RAM. **"Low impact" does not mean "zero impact."** Aim to **minimize and record changes**, rather than claiming pristine untouched state.

## 3. Threat modeling before making isolation decisions

### 3.1. Who and what is at risk?

~~~mermaid
flowchart LR
    DEV["Suspected compromised endpoint"] -->|"C2 / exfiltration"| EXT["Internet / external service"]
    DEV -->|"Lateral movement"| LAN["Internal services"]
    DEV -->|"Privileged session"| CTRL["Identity / management plane"]
    DEV -->|"Shared storage"| DATA["Customer and backup data"]
    EDR["EDR / telemetry"] -. "Observe and contain" .-> DEV
    FW["Firewall / NAC / ZTNA"] -. "Restrict network paths" .-> DEV
    EVID["Evidence repository"] -. "Preserve logs and artifacts" .-> DEV
~~~

Each arrow is a **path to verify**, not proof an attack succeeded. A host may hold multiple NICs, VPNs, Wi-Fi, IPv6, proxies, or established connections. Cutting **one** interface does not prove all paths are severed.

### 3.2. Minimum triage questions

| Question group | What to verify |
|---|---|
| **Identity** | Host ID/EDR agent ID, hostname, VM/Pod UID, serial, user, time-anchored IP/MAC |
| **Signals** | Which alert, confidence, process/network behavior, false-positive clues |
| **Scope** | One endpoint or multiple devices, accounts, or workloads? |
| **Active harm** | Ongoing exfiltration, ransomware encryption, remote shells, or lateral movement? |
| **Asset role** | Laptop, domain controller, database, clinical/OT controller, or bastion? |
| **Volatile evidence** | Active sessions, processes, in-memory keys, rolling logs, or ephemeral containers needing urgent capture? |
| **Management path** | Does EDR containment preserve management? Need OOB, console, or separate cloud API? |
| **Isolation impact** | Will cutting a server break critical services, safety systems, replication, or logging? |
| **Approval** | Who are the incident commander, owner, legal/privacy contact, and change approver? |
| **Rollback** | Re-enablement criteria, authorized approver, and safety tests? |

**Never equate an IP with an endpoint.** DHCP leases rotate; NAT shares IPs; Pod IPs reuse immediately after workload deletion. Bind isolation decisions to **stable identities and timestamps**, not just an IP seen in one flow log.

## 4. Balancing risk: isolate first vs rapid capture first?

### 4.1. Illustrative decision matrix

| Scenario | Typically sensible priority | Conditions |
|---|---|---|
| Ransomware actively encrypting or spreading fast | **Isolate immediately** via reliable method | Record decision and preserve off-host telemetry |
| Active exfiltration threatening sensitive data | **Block egress/exfil path urgently** | Prioritize stopping harm; pull network/EDR logs in parallel |
| Suspect host stable, specialists on hand | **Quick volatile capture if safe**, then isolate | Strict time box so collection does not enable further harm |
| OT/clinical/safety-critical system | **Follow operational safety playbook**, coordinate with owner | Network cut or power-off can endanger human life/processes |
| VM running critical production app | **Flow/identity-scoped containment** when feasible | Do not shut down whole cluster if one workload is affected |
| Endpoint lost EDR connectivity | **Protect at network/switch/cloud boundary**, verify identity | Never wait indefinitely for EDR to come back online |
| Device holding decryption keys only in RAM | Consider **early live memory capture** if risk permits | Do not let ongoing harm continue solely to harvest keys |
| Log deletion / anti-forensics underway | **Stop ongoing actions first** and preserve external logs | Manage retention and account compromise concurrently |

This matrix is **not a rigid law**. The incident commander decides based on evidence, policy, legal factors, and safety. Live memory acquisition may be impractical or risky; cutting the network first and collecting from the host afterward can still be the right call.

### 4.2. Three basic containment tiers

1. **Selective containment:** block C2/egress destinations or specific flows/rules while preserving select business and management traffic. Useful to keep services alive, but risks missing alternate destinations.
2. **Host/network containment:** block most ingress/egress for the exact endpoint, optionally retaining authenticated EDR/OOB channels. Tighter blast-radius control, though it may cut remote evidence pulls.
3. **Physical/power isolation:** unplugging or powering off when threat/safety/playbook demands. Usually forfeits volatile evidence and risks data/app corruption; never use as the default.

### 4.3. The "who, when, why" rule

Before acting—or immediately after stopping an imminent threat—record:

~~~text
Incident ID: INC-LAB-2026-006
Endpoint: asset-0042 / EDR agent unique ID / VM resource ID
Signal: process and outbound flow anomaly under investigation
Decision: isolate endpoint using approved EDR containment
Decision maker: incident commander / delegated responder
Reason: prevent suspected exfiltration
Decision timestamp: UTC, precise clock source
Expected impact: user's connection and business sessions interrupted
Evidence retained: central EDR, DNS, proxy, firewall and identity logs
Validation: ingress/egress denied except documented management channel
Reversal: only after incident-owner approval and verification plan
~~~

Fields are illustrative; never store real personal or customer data in training materials.

## 5. Comparing endpoint isolation mechanisms

### 5.1. No single method fits every asset

| Method | Enforced where? | Strengths | Weaknesses & evidence-preservation notes |
|---|---|---|---|
| **EDR network isolation** | Endpoint agent + EDR console | Targets exact agent/host; often keeps EDR channel | Relies on agent, OS, exception policy, and tamper resistance |
| **NAC quarantine / 802.1X** | Switch/Wi-Fi/controller | Isolates even when OS agent is untrusted | VLAN/ACL change alters IP/lease, cuts management and active connections |
| **Switch port disable** | Access switch port | Strong if exact physical port known | Can hit multiple devices via dock/phone/AP; cuts remote acquisition |
| **Firewall egress/ingress block** | Cloud/on-prem firewall, router, gateway | Fast by route/zone; preserves disk/RAM | Flow bypasses, IPv6, alternate routes, existing-session tracking, NAT |
| **VPN/ZTNA revocation** | Identity/session gateway | Severs one remote-access path | Misses local NICs, direct Internet egress, or tokens used elsewhere |
| **Cloud security group / NSG** | Cloud virtual network | Targets exact VM/NIC per platform | Stateful semantics, multi-NICs, public IPv6, provider API quirks |
| **VM virtual NIC disconnect** | Hypervisor/virtualization plane | Cuts most traffic on selected NIC | Can sever remote VM admin and critical services; snapshot/memory differ |
| **Host firewall deny** | OS firewall on endpoint | Granular per flow/port | Attacker/root OS can undo; alters host state and firewall logs |
| **Kubernetes NetworkPolicy** | CNI/pod networking | Isolates Pod labels/namespaces when CNI enforces | May miss `hostNetwork`/node traffic; ephemeral Pods churn identities |
| **Process terminate** | OS/EDR | Halts harmful process immediately | Destroys RAM/process state; may trigger watchdogs or self-destruct |
| **Shutdown/power-off** | OS, BMC/hypervisor, or physical | Halts execution in many cases | Destroys volatile memory, risks unflushed data corruption, locks encrypted disks |

**Network containment does not mean the host is safe.** Malicious processes can keep running, encrypting local files, wiping logs, or communicating over uncovered interfaces. Conversely, **process termination** may fail to clear persistence or stolen credentials.

### 5.2. Favor less destructive actions when risk allows

A sound rule is picking **controls strong enough to halt immediate risk while altering as little state as possible**. In many ransomware/exfiltration cases, EDR isolation or network enforcement keeps the host up for continued forensics. Still:

- If the agent may be compromised, verify independently via network gear.
- For multi-homed endpoints, check wired, Wi-Fi, LTE/cellular, VPN, IPv6, virtual bridges, and management NICs.
- For stateful firewalls, **established sessions** behave per device/policy—never guess.
- If network blocks sever EDR RAM collection, consider a **brief pre-isolation capture window** or OOB/physical collection.
- Where safety or irreversible damage threatens, invoke emergency approved procedures immediately.

### 5.3. The goal is not "turn every link completely black"

Some organizations allow an isolated endpoint to keep reaching **EDR management or an authenticated forensic relay** so telemetry and commands continue. This is a **narrow, deliberate exception**, never open Internet access. Document:

~~~text
Allowed after containment:
  - Approved EDR control-plane endpoint, if product requires
  - Forensic relay approved by incident lead, if needed

Denied after containment:
  - Internet egress not needed for evidence collection
  - Lateral access to internal applications and peers
  - Inbound sessions from ordinary users/clients
  - Alternate Wi-Fi/VPN/IPv6 routes outside intended exception
~~~

**Never copy an exception domain/IP list from one EDR vendor to another.** Exceptions depend on agent version, DNS/proxy setup, TLS pinning, and cloud region; follow current deployment docs for your managed environment and test at the enforcement point.

## 6. Evidence sources: the endpoint is not the only place

A compromised endpoint is **important evidence, yet potentially tampered with**. Preserving **off-host sources** causes less disturbance and can run in parallel with containment.

~~~mermaid
flowchart TB
    EP["Suspected compromised endpoint"]
    EP --> EDR["EDR alerts / process tree / isolation events"]
    EP --> DNS["Recursive DNS / authoritative logs"]
    EP --> FW["Firewall / IPS / VPN / NAT flows"]
    EP --> PROXY["Web proxy / WAF / load balancer"]
    EP --> IDP["IdP / SSO / MFA / privileged access"]
    EP --> SIEM["SIEM / log store / centralized audit"]
    EP --> CLOUD["Cloud API / VPC flow / VM metadata"]
    SIEM --> CASE["Restricted evidence repository"]
    EDR --> CASE
    DNS --> CASE
    FW --> CASE
    IDP --> CASE
~~~

### 6.1. Source priority and investigative value

| Source | Questions it answers | Limitations to document |
|---|---|---|
| EDR agent/console | Process chain, alerts, file hashes, host actions, isolation status | Agent may be disabled, telemetry delayed, or incomplete |
| DNS resolver | Which domains the host queried and when | Caches/NAT/shared resolvers, encrypted DNS, sampling |
| Proxy/CDN | HTTP host/path/status, authenticated user identity | HTTPS inspection scope, privacy, caching |
| Firewall/IDS/IPS | Connections, rules/actions, bytes/packets, alerts | Post-NAT IPs, detect vs block, sampled logs |
| DHCP/NAC/switch | Time-anchored IP–MAC–switch port/VLAN mappings | MAC spoofing, dock/AP aggregation, stale leases |
| VPN/ZTNA | User/device/session, assigned IP, auth events | Tunnel up does not prove all app requests |
| IdP/IAM | Sign-ins, MFA, token/role/grant changes | Account data may not identify exact host process |
| Cloud control plane | VM/NIC/security group/snapshot/role changes | Eventual consistency, cross-region/account logs |
| Endpoint local logs | Logins, processes, kernel/network events, services | Attacker may edit or rotate local logs |
| Network packet capture | Wire protocol behavior, timing, visible headers | May hold secrets/PII; traffic encrypted or partial |

**Corroboration principle:** cross-check multiple independent sources. Never assert "IP X was machine A" from a 14:00 firewall flow without a **14:00-valid** lease/VPN/NAT mapping.

### 6.2. Protect retention from minute one

Many logs expire quickly: ring buffers, EDR telemetry windows, rotating PCAP files, sampled cloud flow logs, VPN session histories, and NAT translations. Upon suspicion:

1. Identify sources nearing **retention expiry** or rotation.
2. Issue **legal hold/preservation** requests per organizational policy if warranted.
3. Export from origin systems using approved privileges into **restricted evidence storage**.
4. Capture metadata: time range, filters, queries, export mechanism, dataset ID, tool version.
5. Hash artifacts and log custody/transfers without modifying originals.

### 6.3. Avoid "one screenshot is enough"

Dashboard screenshots help initial triage, yet often omit **source timestamps, timezones, fields, log IDs, time ranges, and exact queries**. Retain raw/structured exports when authorized alongside illustrative screenshots; if a platform offers UI-only views, document those evidentiary limits.

## 7. Volatile evidence and collection priority order

### 7.1. What is volatile evidence?

**Volatile evidence** is data that changes or vanishes rapidly when processes exit, connections close, hosts reboot, memory overwrites, or containers recycle:

- System or process RAM/memory where authorized and feasible.
- Running process lists, parent–child trees, command lines, and loaded modules.
- Active network sockets, connection states, ARP/NDP/neighbor caches, routing tables.
- DNS resolver caches, VPN session states, in-memory ephemeral credentials/tokens.
- Logged-on users, active sessions, in-memory mounts, or disk encryption keys/state.
- Container/Pod runtime state, ephemeral filesystems, and namespace connections.
- Temporary logs/ring buffers and network device session/NAT mappings.

Persistent sources like disk images or cloud audits can still be altered/wiped if attackers hold privileges. **"Saved on disk" does not mean "permanent."**

### 7.2. A conditional priority sequence

~~~text
1. Halt imminent harm if actively occurring.
2. Log incident facts, clock/time sources, and decision makers.
3. Preserve independent telemetry: EDR, SIEM, DNS, firewall, IAM.
4. If safe and specialists/tools are ready:
      capture quick volatile state (processes, sessions, network);
      weigh full memory acquisition by value vs risk.
5. Isolate or verify isolation already applied.
6. Capture disk/volume snapshots or images via supported methods.
7. Protect evidence, hashes, chain of custody, timeline.
8. Eradicate/reimage/recover per IR decision after preservation.
~~~

**The order is never absolute:** full memory capture takes time and adds load; actively encrypting ransomware must not keep running just because "RAM comes first." Order-of-volatility guidance **informs decisions**, never forcing delayed containment.

### 7.3. Evidence potentially unreachable after cutting network

| Component | Effect of isolation |
|---|---|
| Remote shell / EDR evidence channel | May sever immediately; some EDRs retain management exceptions |
| Active TCP/QUIC sessions | May drop or time out; socket states shift |
| DNS cache / ARP / NDP cache | May persist briefly then expire/change |
| In-memory process/network telemetry | Still collectable locally on-host if running and accessible |
| Cloud control-plane logs | Usually still accessible via provider API if privileged |
| Network taps / SPAN captures | Keep capturing at network point, though host traffic stops |
| In-memory encryption keys | Survive while powered on; lost on power-off/reboot |
| Disk artifacts | Persist yet mutate while running; preserve and acquire properly |

### 7.4. Live response and integrity impacts

Collecting memory or process data requires running commands/tools on the host (directly or via EDR). That **creates new traces and modifies memory**, and OS-resident tools can be lied to by rootkits/attackers. Log **tool, version, command, timestamp, output, errors, and expected footprint**; use organization-approved tools and document limits in reports.

Never clear shell history, wipe event logs, disable EDR, or "clean up" artifacts prior to preservation. If anti-forensics is spotted, document it and prioritize independent off-host logs.

## 8. Pre-isolation checklist: right machine, right authority, right paths

Isolating the wrong host disrupts legitimate business and corrupts timelines; isolating **the wrong target** leaves the attacker active. Before clicking "Isolate" in EDR or pushing a network policy, **verify endpoint identity** across multiple attributes.

### 8.1. Building a minimal identity profile

~~~yaml
# Example profile; contains no real data or PII.
incident_id: INC-LAB-2026-006
asset:
  asset_inventory_id: asset-lab-0042
  edr_agent_id: agent-id-from-inventory
  hostname: workstation-042.lab.example.test
  cloud_or_vm_id: null
  serial_number_reference: restricted-inventory-record
  owner_team: business-unit-lab
  os_family: windows
observed_network:
  ipv4_at_detection: 192.0.2.42
  ipv6_at_detection: none-observed
  mac_reference: restricted-nac-record
  vpn_session_reference: pending
  switch_or_ap_reference: pending
observations:
  alert_time_utc: pending
  last_seen_time_utc: pending
  identity_confidence: pending-validation
decision:
  incident_commander: pending
  containment_method: pending
  management_exception: pending
  business_impact: pending
~~~

In practice, IPs may sit behind NAT/shared networks; EDR agent IDs may be cloned by bad golden images. Correlate **EDR records, CMDB, DHCP/NAC, cloud instance IDs, user sessions, MAC/switch ports, and timestamps** before acting.

### 8.2. Four-eyes principle for sensitive containment

For production servers, hypervisors, domain controllers, firewalls, or OT gear, organizations often require **dual approval** from the incident commander and service/system owner. In severe emergencies, policies may authorize acting first with documented post-action review/approval. Never enforce a rigid "wait for two people" rule if delay amplifies ongoing damage.

### 8.3. Selecting the exact isolation selector

| Scope | Appropriate selector | Risk if selector is too broad |
|---|---|---|
| One endpoint | EDR unique ID, cloud instance/NIC ID, verified port | Hitting a machine with reassigned IP; disrupting other assets |
| One workload | Pod UID/namespace/ServiceAccount or verified labels | Label selecting too many replicas or tenants |
| One VLAN/subnet | Source zone/port policy, device owner | Severing hundreds of unaffected machines |
| One identity/session | User principal, device ID, token/session ID | Logging out an entire team or missing other tokens |
| One C2 destination | Evidenced FQDN/IP/protocol, DNS context | Shared IP breaking legitimate services; attacker rotating target |

**Never use `0.0.0.0/0` or entire private CIDRs as the source target of a hasty block** when only one endpoint is intended; peer-review firewall syntax and semantics.

## 9. Host inspection: general rules before running commands

### 9.1. Which channel to use?

Investigations may use **approved EDR live response**, direct console management, OS shells, or an independent forensic toolkit. Choose a path that:

1. Authenticates both the operator and the target asset.
2. Uses valid privileges—never borrowed credentials or policy bypasses.
3. Minimizes host changes; never pull arbitrary tools off the Internet.
4. Preserves critical log/session sources.
5. Writes artifacts **off the suspected compromised host**.
6. Supports hash verification, timestamps, and chain of custody.

**Query-only commands still leave traces.** Remote commands emit audit events, alter page caches, or touch shell histories. Thus the examples below are **low-impact observations** in authorized environments—never call reading stdout a "forensic-grade acquisition."

### 9.2. Pre-collection checklist

~~~text
Operator identity / approval                 [ ]
Exact endpoint ID and time                   [ ]
EDR and external logs preservation started  [ ]
Time sync / UTC offset recorded              [ ]
Method and tool version documented           [ ]
Evidence destination encrypted/restricted   [ ]
Impact on active sessions considered         [ ]
Untrusted host response limitations noted    [ ]
Memory/disk acquisition specialist consulted [ ]
Containment path and emergency rollback ready[ ]
~~~

**Never force a dangerous host to stay online** solely to tick every box. Incident workflows must flex with impact.

## 10. Windows endpoints: bounded observation and collection

Commands below are strictly for lab Windows hosts or organization-authorized assets. Several require elevated privileges and emit audit events. **Never run on unauthorized devices or harvest personal data.**

### 10.1. Observing system time, identity, and interfaces

~~~powershell
# LOW-IMPACT OBSERVATION: does not configure isolation.
# May generate process/audit artifacts and read sensitive info.
Get-Date -Format o
Get-ComputerInfo | Select-Object CsName, WindowsProductName, OsBuildNumber
Get-NetIPConfiguration
Get-NetAdapter | Select-Object Name, Status, InterfaceDescription, MacAddress
Get-NetRoute | Select-Object DestinationPrefix, NextHop, InterfaceAlias, RouteMetric
~~~

Record **timezone, UTC offset, and clock source/time skew** if present. `Get-NetIPConfiguration` and `Get-NetRoute` reflect current configuration, not historical routes prior to isolation.

### 10.2. Observing processes, user sessions, and network connections

~~~powershell
# Lab observation only; output may contain usernames/process details.
Get-Process |
  Select-Object Id, ProcessName, Path, StartTime

Get-NetTCPConnection |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

Get-NetUDPEndpoint |
  Select-Object LocalAddress, LocalPort, OwningProcess

Get-CimInstance Win32_ComputerSystem |
  Select-Object Name, UserName, Domain
~~~

Some fields may be **missing, access-denied, or change mid-execution**; never guess missing values. `Get-Process` `Path`/`StartTime` can fail on protected processes or low privileges. `OwningProcess` is an instantaneous PID—PIDs recycle, so pair with process-creation telemetry and timestamps.

### 10.3. Windows event logs, EDR, and registry

- **Security log:** logons, special privileges, process creation where auditing is enabled.
- **System/Application:** reboots, service changes, crashes, app events.
- **PowerShell logs:** script/module/block logging per configuration.
- **Sysmon/EDR telemetry:** process, network, image load, DNS, registry/file events per product/policy.
- **Registry, scheduled tasks, services, startup mechanisms:** persistence and tampering.

**Absence of an event in logs does not prove activity never occurred.** Auditing may be disabled, logs rotated, agents stopped, or logs tampered with.

### 10.4. Exporting is acquisition, not passive observation

For example, `wevtutil epl` exports an Event Log to a file, **creating a new file** and consuming disk/privileges on-host. Execute only per approved runbooks, move files to the evidence repository, and record tool/version/command/time/hash. Avoid writing large artifacts onto partitions controlled by suspected malware when safer off-host options exist.

For memory acquisition, use **tools validated and maintained by the forensics team**; document privileges, impact, size, and destination. Never claim a memory dump is "100% frozen intact"; OS memory mutates continuously during acquisition.

### 10.5. Windows encryption and shutdown

If disks use **BitLocker** and the host is unlocked, shutting down can lock offline acquisition behind separately managed recovery keys. Never extract keys or alter BitLocker policies without authority. When containment works while **the host stays running**, consider keeping power on so forensic specialists can evaluate accessible data.

**Never hard-power-off Windows out of habit**; it wipes RAM, risks filesystem corruption, and breaks active sessions. Do so only when risk/safety and the incident commander require it.

## 11. Linux endpoints: processes, sockets, routes, and system logs

### 11.1. Bounded observation commands

~~~bash
# LOW-IMPACT OBSERVATION on authorized Linux lab.
# Commands generate process/audit events, not immutable forensic acquisition.
date -u '+%Y-%m-%dT%H:%M:%SZ'
hostnamectl
ip -br address
ip route show
ip -6 route show
ip neigh show
ss -tuna
ps -eo pid,ppid,user,lstart,stat,comm,args
~~~

`ss -tuna` lists TCP/UDP sockets per user privileges; `-p` for processes may require root and expose sensitive info. `ps` captures an instantaneous snapshot, missing exited processes. `ip neigh` shows only current neighbor cache entries, not full connection history.

### 11.2. Logs and runtime data

~~~bash
# Read-only journal query in lab, if journal exists and authorized.
journalctl --since "2026-11-28 00:00:00" --until "2026-11-28 01:00:00" --no-pager

# Read network device states and counters.
ip -s link show

# List mounts; filesystems may have been affected by malware.
findmnt
~~~

`journalctl` time ranges depend on host timezone/parsing; record timezone and pass `--utc` where appropriate to prevent timeline drift. `/var/log`, journald, auditd, app logs, and container logs have varying retention and enablement.

### 11.3. Filesystems, encryption, and snapshots

Before imaging disks:

- Identify filesystems, volumes, LVM/ZFS/Btrfs/cloud block devices, and encryption states.
- Decide among **live snapshot, crash-consistent snapshot, application-consistent snapshot, or offline image** per requirements.
- Never run `fsck`, `chkdsk`, wipe `/tmp`, reboot, or run cleanup prior to preservation and approval.
- With write blockers/offline imaging, verify source/target and tools first; never mount a forensic original read-write.
- Record **storage identifiers, snapshot IDs, consistency assumptions, timestamps, hashes, and chain of custody**.

### 11.4. Linux hosts running containers

Container processes appear on the host with PID mappings, network namespaces, and overlay storage. Deleting a Pod/container destroys its writable layer and runtime metadata. **Capture orchestrator metadata, node/Pod identity, container image digest, runtime events, logs, and volumes** before lifecycle garbage collection sweeps them, per granted authority.

Never run `docker stop`, `kubectl delete pod`, or drain nodes during preservation before deciding containment and evidentiary trade-offs.

## 12. macOS, mobile, and collection-restricted devices

### 12.1. macOS endpoints

On macOS, process/network collection faces **System Integrity Protection, TCC/privacy controls, FileVault, and EDR capabilities**. Never disable OS security protections just to run an incompatible forensic tool. Work through **authorized endpoint/forensic teams**, verifying access rights, encryption state, and EDR/MDM isolation options.

### 12.2. Mobile/BYOD

Mobile or BYOD gear may allow only **managed-app containment, enterprise token revocation, and VPN/MDM enterprise profile removal** per contracts and consent. Never pull personal data, photos, or messages merely because the device connected to corporate Wi-Fi/VPN. Document **legal basis, scope, and data minimization**.

### 12.3. OT/IoT devices lacking EDR

For PLCs, sensors, medical devices, or network appliances, shutdowns, VLAN flips, or scans can threaten physical safety and operations. Coordinate with **asset owners, OT safety leads, vendor playbooks, and SOC**; favor passive observation via **switch/firewall SPAN/taps, out-of-band logs, NAC, or zone ACLs** rather than running ad-hoc collection scripts on the device.

**Acceptable isolation levels** on IT networks do not translate directly to industrial safety or medical environments.

## 13. Network evidence: packet captures, flow logs, and identity mapping

### 13.1. What can packet capture preserve?

A **packet capture (PCAP/PCAPNG)** at a tap/SPAN, sensor, or host provides:

- Timestamps and traffic direction across the capture point.
- IPs/ports/protocols, TCP flags, handshakes, resets, retransmissions, and metadata.
- Unencrypted DNS or HTTP payloads **when authorized**.
- TLS handshake clues like visible SNI, version/cipher context, packet sizes, and timing.
- C2/exfiltration or lateral movement patterns within visibility limits.

**Never assume PCAP contains decrypted HTTPS.** TLS/QUIC encrypts most payloads; a PCAP without keys and legal authority yields metadata only. Even observing a TCP handshake does not prove a user completed an action.

### 13.2. Where to capture after isolating an endpoint?

~~~mermaid
flowchart LR
    H["Suspected endpoint"] --> SW["Access switch / virtual switch"]
    SW --> FW["Firewall / IPS"]
    FW --> WAN["External network"]
    TAP["SPAN / TAP sensor"] -. "Observe pre/post-isolation" .-> SW
    FL["Flow and policy logs"] -. "Record allowed/denied flows" .-> FW
    EDR["Endpoint telemetry"] -. "Process/socket context" .-> H
    TAP --> CASE["Evidence repository"]
    FL --> CASE
    EDR --> CASE
~~~

Once a firewall blocks egress, a PCAP **outside the firewall** misses requests the endpoint still attempts. Distinguish **pre-PEP** vs **post-PEP vantage points**, and inspect firewall drop logs.

### 13.3. Privacy and performance guardrails

- Capture only the **exact endpoint, interface, time window, and approved rationale**.
- Truncate payloads when metadata suffices; use verified capture filters.
- Do not capture an entire shared user VLAN without privacy review/approval.
- Log packet loss/dropped captures, snaplen, interface, and sensor clock.
- Store PCAPs in encrypted restricted vaults with retention and chain of custody.
- Never upload PCAPs to public services or unapproved sandboxes.

### 13.4. Commands to inspect existing PCAPs

~~~bash
# Read-only inspection of an approved sample PCAP file on an analysis host.
# Does not sniff live networks or modify network settings.
tcpdump -nn -r incident-lab-capture.pcap -c 20

# If tshark is available, view protocol hierarchy statistics in the authorized file.
tshark -r incident-lab-capture.pcap -q -z io,phs
~~~

`tcpdump -r` reads from file, yet still leaves shell/audit traces. PCAPs can hold sensitive data and malware payloads; analyze inside isolated, patched forensic workstations and never execute extracted payloads.

### 13.5. Flow logs and NAT translations

A record `192.0.2.42:51512 → 203.0.113.50:443` at a host becomes `198.51.100.7:60231 → 203.0.113.50:443` post-NAT. Without **source/destination mappings, protocol, start/end times, firewall device, action, and log sampling info**, you can pin connections on the wrong person or asset.

**Bind IPs to exact timestamps and identities**, particularly across DHCP, cloud autoscaling, VPNs, proxies, and Kubernetes Pods. Never assume `same public IP = same endpoint`.

## 14. EDR network isolation: execution and product-specific verification

### 14.1. General mechanism

EDR products implement **network containment** via host-level filters or drivers, blocking unauthorized traffic while keeping selective channels to the EDR control plane. Some support **allowlisted connections** or live response during isolation; others do not.

~~~text
Precondition:
  Correct host and EDR agent identity verified
  Incident commander authorized action
  Risk of ongoing harm documented
  Collection plan and external logs preservation initiated

Action:
  Issue isolate command via approved EDR console/API

Verification:
  EDR reports command accepted AND observed host containment
  Unauthorized ingress/egress no longer succeeds
  Approved EDR management/forensics path behaves as documented
  No alternate VPN/Wi-Fi/IPv6 path bypasses containment
  Time and operator recorded
~~~

**"Command sent" does not prove "traffic blocked."** Agents may be offline, commands queued, hosts rebooted, drivers mismatched, or OSes tampered with. Cross-check actual EDR state, firewall/NAC flows, and bounded tests.

### 14.2. When EDR loses contact

If the host is offline in EDR, never assume isolation applied. You may need to:

- Block at **switch/NAC/cloud security group/firewall** using verified identities.
- Dispatch field responders/OOB access if available.
- Avoid powering off immediately so memory/drive states can be assessed if safe.
- Mark status **pending/unknown**, never marking containment complete just because the UI queued a job.

### 14.3. Multi-agent or dual-boot endpoints

Hosts with multiple OSes, NICs, virtual bridges, or cellular modems can hold paths EDR does not control uniformly. Rebooting into another OS disables the first OS's EDR agent. Review **firmware/OOB, boot environments, secondary networks, and network-layer containment** in your risk model.

### 14.4. Console evidence

Store in the repository:

| Attribute | Example |
|---|---|
| Agent ID | `lab-agent-0042` |
| Device/OS | `workstation-042`, Windows |
| Isolation action ID | `action-000218` |
| Requested timestamp | UTC at control plane |
| Agent acknowledgement | Received/applied/failed/unknown |
| Effective network evidence | Firewall drops and test endpoints |
| Management exceptions | Per vendor policy and actual config |
| Initiating operator | Audit user/role |
| Rollback approver | Incident commander + system owner |

Never rely solely on a screenshot saying `isolated=true`; record **identity, timestamps, agent version, and independent validation**.

## 15. NAC, switch, Wi-Fi, and firewall: agent-independent isolation

### 15.1. NAC quarantine VLANs

NAC uses **802.1X/RADIUS authorization, dynamic ACLs, or quarantine VLANs** to alter endpoint connectivity at the network layer—effective even when the OS is untrusted. Caveats:

- Reauthentication changes VLAN/IP/gateway, shifting connection-state evidence.
- Wi-Fi roaming or docking moves attachment points.
- One switch port may serve **multiple endpoints via IP phone/AP/hub**, not just one laptop.
- MAC addresses can be spoofed or randomized.
- Check IPv6 and secondary VLANs/SSIDs beyond the primary port.

Never rely solely on a MAC address; correlate **EDR asset ID, switch auth session, port, user, DHCP lease, and timestamps**.

### 15.2. Firewall ACL/segmentation

Host/named-address-group blocks curb risk without touching host state, but check:

1. Are source/destination identities accurate? How do NAT and policy routing affect logs?
2. Must **inbound, outbound, and lateral** all be blocked, or egress only?
3. Do IPv4 and IPv6 share matching policy intent?
4. Are there proxy, VPN, SD-WAN, bypass links, or secondary VPC paths?
5. Are existing stateful sessions terminated per vendor semantics?
6. Do DNS/FQDN rules suffer from cache/TTL or shared CDN IPs?
7. Do deny logs prove enforcement without leaking excessive sensitive data?

**A firewall block on a C2 IP is not full endpoint containment.** Attackers switch targets, protocols, or unmonitored paths; label it **selective containment** unless full scope is proven.

### 15.3. Shutting down a switch port vs disabling an interface

Port shutdown severely impacts connectivity and remote forensic acquisition; use only once exact switch/port and blast radius are confirmed. Document:

~~~text
Device ID, switch ID, physical port, access VLAN
PoE / connected phone / access point / downstream clients
Cable or docking topology
Authorized operator, change time, rollback steps
Independent evidence of dropped traffic
~~~

If the port powers a PoE phone or controller, shutdown can cause unexpected outages. Coordinate with network/OT owners and avoid pulling the wrong cable.

### 15.4. Wi-Fi and mobile data

Blocking an SSID or Wi-Fi controller controls only corporate WLAN. A laptop can still jump onto an **LTE/cellular hotspot, Ethernet, or alternate VPN** unless prevented. On managed endpoints, pair EDR/MDM identity isolation with NAC and check alternate paths.

### 15.5. Things to strictly avoid during preservation

- Clearing logs or resetting counters after adding a deny rule.
- Uninstalling monitoring agents or disabling IDS/IPS to "cut noise" without approval.
- Pushing sweeping ACLs blocking all production over one unverified IP.
- Wiping/reformatting endpoints or drives as premature "cleanup."
- Marking quarantine PASS from a timeout when the target was already down.

## 16. Cloud VMs and containers: snapshots, NICs, and ephemeral resources

### 16.1. Cloud VMs

For cloud VMs, containment uses security groups/NSGs, cloud firewalls, private subnets, NIC-level routes, or disassociating public endpoints per policy. **Cloud-native APIs** isolate state independently of the guest OS, yet still require:

- Exact **instance ID, account/subscription, region, NICs, attached volumes, and user-data**.
- Preserving **cloud audit events, VPC/VNet flow logs, security group diffs, and IAM changes**.
- Understanding **stateful security group/NSG** behavior for existing connections per provider.
- Choosing volume snapshots or memory capture based on **consistency and cloud support**; disk snapshots **do not save RAM**.
- Never terminating/replacing VMs before preservation and investigative decisions are made.

### 16.2. Snapshots and shared-disk consistency

Volume snapshots are often **crash-consistent** rather than **application-consistent**. Across databases or striped disks, unsynced snapshots may fail to reconstruct point-in-time logic. Record **snapshot API, IDs, start/end times, consistency assumptions, volume mappings**, encryption/KMS context, and access permissions.

Never equate a successful snapshot with a **complete forensic image**; verify data scope and specialist readability.

### 16.3. Short-lived Kubernetes workloads

Pods are **automatically replaced** by autoscalers, controllers, schedulers, or CI/CD when unhealthy. When a Pod is suspected compromised:

1. Record **cluster, namespace, Pod UID, node, image digest, ServiceAccount, container IDs, deployment revision, labels, and creation time**.
2. Preserve **Kubernetes audit events, CNI flow logs, ingress/service mesh telemetry, container logs, and runtime alerts**.
3. Assess **ephemeral writable layers, mounted volumes, and container process states** before deleting/restarting.
4. Enforce containment via **CNI policies, namespaces, workload identities, or cloud network boundaries** where supported.
5. Verify CNI enforcement—do not mistake YAML acceptance for active blocking.
6. Avoid habitual Pod deletion; if urgent spread forces deletion, log evidence loss and rely on off-Pod sources.

### 16.4. Illustrative policy for threat modeling only

~~~yaml
# LEARNING SAMPLE, DO NOT APPLY BLINDLY:
# NetworkPolicy may isolate ingress/egress for selected Pods
# in a lab namespace, depending on CNI enforcement.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: incident-isolate-suspect
  namespace: incident-lab
spec:
  podSelector:
    matchLabels:
      ir.example.test/quarantine: "true"
  policyTypes:
    - Ingress
    - Egress
~~~

**Important:** Standard NetworkPolicy **allow rules are additive**. A default-deny targeting a Pod cannot override an allow rule from another policy. Furthermore, `ir.example.test/quarantine: "true"` is only a **mutable label selector**, not tamper-proof identity; anyone able to edit labels can alter scope. `hostNetwork`, node traffic, and some CNIs introduce exceptions; audit **all applicable policies and observed flows** rather than treating this YAML as absolute isolation.

### 16.5. Separating container images from memory/disk evidence

A container image digest identifies the deployed base image; **it lacks** runtime changes in writable layers, process memory, or rotated logs. Capture those per need and authority. A Pod recreated from the same image may run cleanly while evidence of the compromised session is lost.

## 17. Chain of custody: who touched the evidence?

**Chain of custody** is the continuous log of **who possessed, accessed, moved, or transformed an evidence copy**, when, why, where, and using which tools/methods. It underpins internal reviews, legal counsel, and regulatory scrutiny.

### 17.1. Four minimum elements

1. **Identification:** incident ID, evidence ID, source asset ID, time range, artifact type.
2. **Collection:** who, where, when, tool/version, method, privileges, and limits/errors.
3. **Preservation:** hashes/checksums, storage location, encryption, access controls, retention/immutability.
4. **Handoff:** sender–recipient, UTC timestamp, purpose, permitted actions, and appropriate sign-off.

### 17.2. Sample evidence inventory

~~~yaml
# REFERENCE TEMPLATE; not live evidence.
incident_id: INC-LAB-2026-006
evidence_id: EVID-LAB-0042-001
source_asset_id: asset-lab-0042
artifact_type: centrally-exported-edr-event-bundle
source_system: approved-edr-console
time_range_utc:
  start: "2026-11-28T02:00:00Z"
  end: "2026-11-28T03:00:00Z"
acquisition:
  operator_id: responder-lab-01
  collection_time_utc: "2026-11-28T03:10:00Z"
  tool_name: approved-edr-exporter
  tool_version: version-to-be-recorded
  method: native-export
  filters_or_query: stored-in-restricted-case-notes
  errors_or_limitations: none-reported-pending-review
artifact:
  file_name: edr-events-evid-001.zip
  byte_size: pending
  sha256: pending
  encrypted_storage_reference: evidence-vault-case-006
  original_read_only: true
custody:
  status: pending-seal-and-handoff
  transfers: []
~~~

**Never replace `sha256: pending` with a dummy string and call the record done.** Hashes must come from the **exact file and raw bytes**, alongside exact byte size, storage path, and transfer records.

### 17.3. Original, forensic copy, and working copy

| Type | Handling rights | Goal |
|---|---|---|
| **Original source** | Leave untouched if feasible; limit access and disturbance | Provenance baseline |
| **Acquired master/evidence copy** | Sealed, access-controlled, hash-verified, immutable where supported | Integrity reference copy |
| **Working copy** | Parsed, indexed, timelined, and analyzed | Protects master from analysis mutations |
| **Derived output** | Reports, extracted indicators, screenshots, parsed records | Must cite source and transformation method |

If a source system **cannot remain immutable** (live hosts, appending logs), document **state and collection time** rather than promising frozen original state. For disk imaging, use validated methods and write blockers.

### 17.4. What hashes prove—and what they don't

Hashes like **SHA-256** verify whether two byte streams match and detect post-collection alteration. However, **a hash does not prove the source file came from the right device or was untampered by an attacker beforehand**. That requires chain of custody, acquisition logs, asset mapping, and corroborating sources.

### 17.5. Example hashing on an authorized copy

~~~powershell
# Windows: run on an authorized saved evidence copy.
# Never target original live drives or unauthorized stores.
Get-FileHash -Algorithm SHA256 -LiteralPath "D:\Evidence\case006\artifact-copy.bin"
~~~

~~~bash
# Linux/macOS: run on an evidence copy inside the forensic environment.
sha256sum /evidence/case006/artifact-copy.bin
~~~

These commands only hash bytes; they are **incomplete evidence** without byte size, collector identity, timestamp, storage path, and transfer receipts. Verify hashes **before and after transfers** where supported.

## 18. Timelines and time accuracy

Network incidents pull logs with mismatched timestamps: EDR host local time, cloud API UTC, site-timezone firewalls, sensor PCAP clocks, and SIEM ingestion times.

### 18.1. Four timestamps to distinguish

| Milestone | Meaning | Why it matters |
|---|---|---|
| **Event time** | When the source clock recorded the event occurring | Sequences actual behavior |
| **Collection time** | When responder/collector pulled the data | Establishes state at pull time |
| **Ingestion time** | When SIEM/pipeline received the record | Can lag by many minutes |
| **Action time** | When containment command was sent/enforced | Tests whether connections crossed cutoff |

An isolate command sent at 03:10:00 UTC and acknowledged at 03:10:07 UTC does not mean packets stopped at 03:10:00. Log **request time, acknowledgement time, effective enforcement evidence, and time offsets**.

### 18.2. Converting timestamps with provenance

~~~text
EDR detection:
  event_time_utc: 2026-11-28T03:01:12.382Z

Firewall session:
  device_time: 2026-11-28 10:01:12 +07:00
  normalized_utc: 2026-11-28T03:01:12Z

SIEM ingestion:
  ingest_time_utc: 2026-11-28T03:02:40Z

Containment:
  action_requested: 2026-11-28T03:10:00Z
  action_acknowledged: 2026-11-28T03:10:07Z
~~~

Values are **illustrative** for study. Never assume two events in the same second have strict causal order; sampling, network latency, and clock skew affect ordering.

### 18.3. Untrusted clocks and clock skew

- Record **NTP sources/clock state** when authorized before modifying configs.
- Never alter a suspect endpoint's system clock mid-investigation just to align logs.
- When skew is known, preserve **original timestamps plus offsets/uncertainty** on the timeline rather than overwriting sources.
- For PCAPs, log sensor clock/sync state and timestamp precision.
- For cloud logs, separate event timestamps from API delivery/ingestion timestamps.
- When timing is uncertain, state uncertainty intervals instead of asserting fake exact order.

### 18.4. Sample timeline item

~~~yaml
event_id: timeline-lab-0004
time_original: "2026-11-28 10:02:33 +07:00"
time_utc_normalized: "2026-11-28T03:02:33Z"
time_uncertainty_ms: unknown
source: firewall-session-log
source_record_reference: EVID-LAB-0042-002
asset_identity: asset-lab-0042
event_type: attempted-outbound-connection
direction: egress
network_5_tuple_reference: restricted-case-record
observed_action: firewall-allow
confidence: tentative-until-correlated
corroboration:
  - pending-edr-process-context
~~~

A strong timeline separates **observed facts** from **analyst inferences**. Logging an outbound attempt is a fact; "data was stolen" requires bytes/content/endpoint/business proof.

## 19. Encryption, secrets, and protecting the evidence vault itself

### 19.1. Evidence often contains sensitive secrets

RAM dumps can expose **passwords, bearer tokens, session cookies, encryption keys, and user data**. Disk images contain employee/customer records, source code, and secrets. PCAPs hold plaintext HTTP, DNS metadata, or unencrypted auth material.

**Evidence preservation therefore includes confidentiality**, not just integrity. Evidence stores need:

- Role-based access control, least privilege, and approvals.
- Encryption at rest and in transit with proper key custody.
- Access auditing and immutable retention where suitable.
- Forensic analysis environments isolated from compromised endpoints.
- Data minimization, legal/privacy scoping, and retention/deletion policies.
- Secure transfer procedures, checksums, and recipient verification.

### 19.2. Do not leak data while sharing IOCs

C2 URLs, domains, or hashes may be shared per threat-intel policy. However, **full memory dumps or PCAPs** containing personal data must never be attached to emails, open tickets, or unapproved sandboxes. Separate **sanitized IOC reports** from **raw evidence**, linking solely by evidence ID.

### 19.3. When credentials must be revoked

A compromised endpoint may hold active credentials/tokens. Revocation/rotation stops attacker reuse, yet alters session/auth logs. Therefore:

1. Record identities, scopes, sessions, credential IDs, and related logs.
2. Assess **ongoing risk**: can the credential still hit Tier 0 or production?
3. Revoke urgently when warranted—never wait for a full RAM image amid active data loss.
4. Record revocation timestamps, IdP events, token lifetimes, and surviving sessions.
5. Check persistence via OAuth apps/service principals, API keys, SSH authorized keys, and remote tools within scope.
6. Omit raw secrets/tokens from reports unless required under formal legal forensics.

### 19.4. Never equate encryption with integrity

An encrypted disk snapshot protects confidentiality, yet **does not prove the snapshot was not altered**. Pair with hashes, versioning/immutability, audit trails, and key management. Conversely, a hash-verified file sitting in a world-readable analyst share still breaches confidentiality.

## 20. Actions that can ruin an investigation

| Action | What can be lost or altered | Safer alternative when feasible |
|---|---|---|
| Immediate reboot or shutdown | RAM, volatile keys, active sockets, unflushed buffers | Network isolation, controlled live collection |
| `kill` processes before recording state | Process tree, memory artifacts, network context | Block harm at network/EDR, then collect per risk |
| Unlogged file deletion/quarantine | File metadata, paths, hashes, timelines | Controlled copy/preserve first if safe |
| Immediate AV/full disk cleanup | Filesystem changes, wiped artifacts, timestamps | Defer remediation until post-preservation/containment |
| Clearing Windows logs or `journalctl --vacuum` | Source events, event sequences | Export/preserve central logs; never wipe originals |
| Changing system clock | Original timeline and source offsets | Record clock skew; normalize on analysis copies |
| Disabling EDR/IDS to quiet alerts | Telemetry loss, blind spots during active threat | Tune detections in approved scope; retain audits |
| Pulling random forensic tools off Internet | New binaries/telemetry, supply-chain risk | Use verified approved toolkits / offline media |
| Uploading PCAP/RAM dump to public SaaS | Secret and privacy exposure | Restricted encrypted evidence repository |
| Mounting forensic original read-write | Alters metadata and filesystem structures | Write blockers / read-only mounts, working copies |
| Deleting/terminating Pod immediately | Loss of ephemeral layer, container logs/runtime state | Preserve external logs/metadata; use targeted containment |
| Unreviewed subnet-wide ACL change | Service outages and lost remote evidence channels | Narrowly scoped containment, explicit owner |
| Presenting speculation as fact | Skews investigative conclusions | Tag observation, inference, and confidence |

**No live-system interaction has zero footprint.** Responders must **minimize, record, and explain** changes introduced by the investigation itself.

## 21. Case study 1 — Workstation suspected of ransomware: isolate first, preserve evidence after

### 21.1. Hypothetical scenario

A finance workstation generates rapid file writes, extension renames, and unusual connections to peers on the same VLAN. EDR fires a **suspected ransomware behavior** alert; users report unreadable files. The host is online with a healthy EDR agent. The team does not yet know if it is real malware or a legitimate batch script.

Hypothetical timestamps:

~~~text
03:01:12 UTC   EDR detects process modifying many files
03:01:20 UTC   Firewall logs multiple internal SMB connections from endpoint
03:02:05 UTC   Helpdesk receives ticket about unreadable files
03:02:20 UTC   Incident commander rates risk high, authorizes containment
03:02:40 UTC   EDR isolation command issued
03:02:48 UTC   EDR reports isolation applied
03:02:52 UTC   NAC/firewall telemetry confirms lateral traffic blocked
03:03:00 UTC   External log retention preserved
03:10:00 UTC   Forensic responder evaluates approved memory collection path
~~~

This is a **training scenario**, not a real incident or live telemetry. Distinguishing `command sent` – `agent acknowledged` – `traffic effectively blocked` prevents premature assumptions.

### 21.2. Isolation decision

Because encryption and file-share spread appear active, the team chooses **immediate EDR isolation** after verifying host identity, without waiting for a full memory dump that could prolong damage. Meanwhile, a second responder:

1. Preserves EDR process trees, DNS, firewall, file-server access logs, and IdP sessions.
2. Records **asset ID, user session, public/private IPs, UTC clock, and incident ticket**.
3. Checks whether the EDR agent retained a management channel for follow-up collection.
4. Verifies traffic dropped at switches/firewalls in network logs.
5. Engages file-server and backup owners to assess blast radius.

### 21.3. Containment and evidence flow

~~~mermaid
flowchart LR
    W["Suspected workstation"] -->|"Attempted SMB"| FS["File server"]
    W -->|"Attempted egress"| EXT["External endpoint"]
    EDR["EDR containment"] -. "Isolate host" .-> W
    FW["Firewall/NAC"] -. "Independent validation" .-> W
    SIEM["SIEM preservation"] --> D["Restricted evidence store"]
    EDR --> D
    FW --> D
    FS --> D
~~~

### 21.4. Post-isolation evidence collection

If EDR retains a forensic channel, authorized staff gather **process lists, socket states, user sessions, file metadata, and memory artifacts** per playbook and risk, logging **collection footprints**. If the EDR channel drops, use **physical/console response** rather than reopening broad networking.

Before reimaging, capture **disk evidence/snapshots** per scope and assess impacted shares/backups. Never delete working copies/restore points or turn off file-server logs just because the workstation is isolated.

### 21.5. Post-containment tests

| Flow / subject | Expected | Evidence |
|---|---|---|
| Workstation → file server SMB | DENY | NAC/firewall drops, zero new sessions |
| Workstation → arbitrary external target | DENY | Egress policy/flow logs |
| Internet/user → workstation | DENY outside approved path | ACL logs, controlled negative test |
| EDR → workstation management channel | ALLOW if vendor supports exception | EDR heartbeat, signed command ACK |
| Forensic export → evidence store | Approved path only, if active | Transfer audit, file hash, chain of custody |
| Healthy workstation → file server | ALLOW if policy permits | Non-intrusive positive control |

**Never mark PASS solely because the workstation fails to respond to ping**: ICMP may already have been blocked; require evidence from the actual containment mechanism plus a positive control.

### 21.6. Remaining items to investigate

- Origin of the suspect process, parent process, and initial access vector.
- Whether credentials were stolen or replayed on other hosts.
- Whether file shares, object storage, or backups suffered unauthorized modification.
- Whether real exfiltration occurred or only connection attempts.
- Whether lateral movement occurred prior to isolation.
- Whether sibling endpoints with the same IOC/process/identity need triage.
- Exit criteria for credential revocation, hardening, and machine recovery.

**Lesson:** Urgent isolation can be right even before full RAM capture, provided decisions are documented and independent off-host evidence is preserved cleanly.

## 22. Case study 2 — Production VM suspected of exfiltration with disconnected EDR

### 22.1. Hypothetical scenario

A critical production VM emits anomalous outbound flows to an external destination. Its EDR agent is unresponsive, leaving console isolation stuck in **pending**. The VM has two NICs: an application NIC and a management NIC. The service runs HA, yet cannot simply be shut down without assessing failover.

Status:

~~~text
VM instance ID: vm-prod-lab-07
Application NIC: nic-app-07
Management NIC: nic-mgmt-07
EDR agent: offline
Firewall egress to observed destination: active
Cloud flow log: available with aggregation/sampling
Disk volumes: encrypted, cloud snapshots supported
Application replicas: HA status pending validation
~~~

### 22.2. Containment options

Instead of repeatedly clicking EDR isolate and assuming it worked, the incident commander coordinates with platform/cloud owners:

1. Verify instance/NIC IDs, network routes, identity, and service dependencies.
2. Preserve cloud control-plane events, VPC flow logs, firewall/NAT session logs, and API/app logs.
3. Evaluate blocking **targeted egress** first to halt suspected exfiltration while watching alternate paths.
4. If stronger controls are needed, enforce **per-NIC/cloud security group/NSG containment** across all attached NICs, checking stateful sessions and IPv6.
5. Verify HA/health and keep management/OOB paths per policy or ready console access.
6. Take snapshot/disk evidence **before terminate/reimage**; pursue memory capture only if platform/forensics support it.
7. Verify external flows actually stopped at the firewall/cloud network PEP.

### 22.3. Why blocking one NIC may fall short

~~~mermaid
flowchart LR
    VM["Production VM"] --> A["NIC app"]
    VM --> B["NIC management"]
    A --> FW["Cloud firewall / route A"]
    B --> MGMT["Management network / route B"]
    FW --> EX["External destination"]
    MGMT -. "Possible alternate egress if misconfigured" .-> EX
~~~

Blocking only the application NIC while the management NIC has an outbound route or proxy tunnel allows exfiltration to continue. Blocking **all NICs blindly** can sever evidence pulls, health checks, or the live service. Base decisions on **actual routing, network policies, and containment goals**, never NIC names alone.

### 22.4. Mandatory evidence and timeline

| Evidence type | Required details |
|---|---|
| Cloud instance/NIC metadata | Resource IDs, regions, addresses, subnets, security groups before/after |
| Control-plane audit | Who modified NICs/SGs/routes, API request IDs, UTC timestamps |
| Flow/network | Pre/post-NAT addresses, bytes, destinations, actions, sampling |
| EDR | Agent last seen, isolation command pending, error reason |
| Application | Service logs, health, dependency errors, transaction impact |
| Storage | Snapshot IDs, volume maps, consistency, KMS/encryption context |
| Recovery | HA failover state, rollback decision, release controls |

### 22.5. Targeted test summary

~~~text
Egress to observed destination          : DENY
Egress via alternative NIC or IPv6     : DENY outside approved exceptions
Healthy replica serves eligible users : ALLOW
Cloud control-plane audit             : PRESERVED
EDR isolation status                  : PENDING/UNKNOWN (not PASS)
Disk snapshot evidence                 : CAPTURED/VERIFIED if approved
Rollback path and authorization        : DOCUMENTED
~~~

### 22.6. Lesson learned

**When EDR is offline, network/cloud enforcement becomes the primary containment lever.** Still bind to exact VM/NIC identities, cover all paths, and preserve cloud metadata/snapshots. Console command status **never substitutes for verifying effective isolation**.

## 23. Reconnecting to the network: "releasing isolation" is a new security decision

Lifting containment before finishing eradication hands network access right back to live attackers or persistence. Release criteria must stand separately from isolation criteria:

1. **Incident lead confirms** scope is sufficiently understood and residual risk is acceptable.
2. Required evidence has been collected/sealed, or gaps are formally documented.
3. Credential/token/key exposure has been assessed and remediated per authority.
4. Where warranted, the endpoint was **rebuilt from a trusted source** rather than merely deleting one file.
5. OS/EDR/patching/security configs and agent health meet baseline.
6. NetworkPolicy and firewall/EDR rules introduce **no bypass paths**.
7. Business owner approves the return-to-service window with canary and rollback.
8. SOC monitors new behavior; never delete evidence or close the incident just because ping works.

### 23.1. What to test when releasing an endpoint

| Test | Expected |
|---|---|
| Identity/hostname/asset mapping attestation | Restored asset matches exact target, not a stale clone/IP |
| EDR health and telemetry | Healthy, up-to-date policy, logs flowing to SIEM |
| Authorized application flows | Functional, valid TLS/identity, within SLO |
| Unauthorized lateral flows | Remain DENIED per normal network policy |
| Egress to previously observed IOCs | Still blocked by policy if relevant |
| Privileged logins/MFA | Authorized roles/identities only |
| Post-release monitoring window | Zero signs of fresh persistence during observation window |

**Never loosen firewalls or disable EDR by default just to "make sure the host works."** Any temporary exception requires an owner, TTL, rationale, and compensating controls.

## 24. 40-case containment and evidence preservation test matrix

The matrix below lists **proposed validation criteria for approved labs/exercises**, not executed test results. Active tests apply strictly to controlled test assets; in production, substitute **read-only config audits, log reviews, and simulations** to avoid service disruption.

| Test ID | Objective | Controlled method | PASS when |
|---|---|---|---|
| **IDN-01** | Right endpoint identity | Cross-check EDR agent ID, CMDB, VM/Pod UID, hostname | Identities match with UTC reference |
| **IDN-02** | Stale IP does not mis-target | Check DHCP lease/NAT/VPN at alert time | Asset newly assigned that IP is not isolated |
| **IDN-03** | Multi-NIC/IPv6 identified | Inventory NICs/routes/wired/Wi-Fi | Every controlled path has an owner |
| **IDN-04** | Impact/safety properly classified | Review criticality, OT/production dependencies | Risk owner/approval documented per policy |
| **DEC-01** | Emergency action approved | Review incident decision and escalation | Decision maker, rationale, time recorded |
| **DEC-02** | Capture volatile before isolate when safe | Simulate low-risk lab incident | Bounded quick capture with logged footprint |
| **DEC-03** | Isolate before capture during active exfil | Tabletop/lab high-impact simulation | Harm not prolonged just for full memory dump |
| **DEC-04** | No default power-off | Review live-host playbook | Reboot/shutdown driven by risk decision only |
| **DEC-05** | Scope not overly broad | Source/dest impact analysis | Unrelated assets stay connected per policy |
| **ISO-01** | EDR command actually enforced | Compare send/ack/EDR status with flow logs | Not relying solely on queued/sent status |
| **ISO-02** | Internet egress blocked | Controlled request from isolated lab asset | DENIED at intended PEP |
| **ISO-03** | Lateral SMB/RDP blocked | Controlled lab flow to peer | DENIED while peer stays healthy |
| **ISO-04** | Inbound session blocked | Approved source probes lab host | DENIED outside exceptions |
| **ISO-05** | EDR management exception accurate | Test agent heartbeat/control if supported | Only approved management channel works |
| **ISO-06** | IPv6 does not bypass | IPv4/IPv6 route and policy verification | Consistent deny intent across both |
| **ISO-07** | Wi-Fi/VPN/cellular does not bypass | Inventory and controlled alternate-path test | No continuing exfil path exists |
| **ISO-08** | Existing stateful sessions handled | Inspect firewall sessions/flows post-action | Unintended active flows do not persist |
| **ISO-09** | NAC/port mapping accurate | Switch auth session + port/device binding | No accidental isolation of AP/phone/sibling devices |
| **ISO-10** | Positive control from other source works | Approved healthy client → same service | Outage never mistaken for deny PASS |
| **EVD-01** | Central logs preserved | Export/snapshot retention metadata | EDR/DNS/firewall/IAM logs retained |
| **EVD-02** | Volatile acquisition weighed | Review memory/process/socket plan | Decision/time/tool/limits logged |
| **EVD-03** | Master and working copies separated | Inspect evidence repository permissions | Master sealed, working copy tracked |
| **EVD-04** | Accurate SHA-256 and byte size | Hash authorized copy pre/post-transfer | Bytes/hashes match and evidence ID recorded |
| **EVD-05** | Complete chain of custody | Drill handoff between responders | Sender, receiver, UTC time, purpose logged |
| **EVD-06** | Timeline accounts for clock skew | Correlate UTC host/EDR/cloud events | Original times and offsets retained |
| **EVD-07** | Collection does not leak secrets | Audit capture scope/storage ACLs | No raw tokens/PCAP/RAM posted publicly |
| **EVD-08** | No cleanup before preservation | Review workflow and commands | No log wipes/erases/reimages pre-decision |
| **CLOUD-01** | Cloud VM binds right NIC | Instance/NIC IDs, region, SG mapping | Right VM blocked; no reused-IP mistake |
| **CLOUD-02** | Multi-NIC cloud isolation effective | Per-NIC flows and route checks | Zero egress via secondary NIC |
| **CLOUD-03** | Snapshot metadata complete | Volume maps/consistency record | IDs, times, encryption, and scope clear |
| **CLOUD-04** | Pod metadata preserved | Pod UID/image digest/runtime logs inventory | Evidence not lost to auto-recreation |
| **CLOUD-05** | NetworkPolicy actually enforced | CNI logs and approved/unapproved Pod tests | Denied per policy without allow override |
| **REC-01** | Safe rollback path | Tabletop/lab containment reversion | Approver and OOB path documented |
| **REC-02** | Eradication precedes release | Review security posture/credentials | Host with persistence never reopened |
| **REC-03** | Released endpoint stays least privilege | Allowed and denied regression flows | Business flows pass; lateral policy DENYs |
| **REC-04** | DR/replacement keeps evidence | Restore/rebuild tabletop | Evidence intact and asset mapping clear |
| **OBS-01** | No-data never auto-PASSes | Simulate offline EDR agent | Marked pending/unknown and escalated |
| **OBS-02** | Deny/allow telemetry arrives properly | Correlate PEP/flow timestamps | Enforcement visible at exact boundary |
| **OBS-03** | Case report separates fact/inference | Independent evidence review | Claims cite sources and confidence |
| **OBS-04** | Response session audited | Review identity, commands, times, changes | Operators and actions traceable |

### 24.1. PASS, FAIL, INCONCLUSIVE

- **PASS:** evidence proves exact asset, exact policy boundary, authorized action, and real enforcement; key evidence sources are preserved or absences justified.
- **FAIL:** isolated host retains off-policy exfil/lateral paths; wrong asset isolated; unexplained hash mismatch; evidence lost to premature cleanup; or network reopened without authorization.
- **INCONCLUSIVE:** insufficient logs, host already down, EDR stuck queued, test missed the PEP, NAT/host identity unknown, or missing positive control.

**A timeout does not prove effective containment** if the endpoint was already powered off. **EDR status "isolated" is also insufficient** if Wi-Fi, cellular, IPv6, or another cloud NIC remains open.

### 24.2. Sample test evidence record

~~~yaml
test_id: ISO-02
environment: isolated-authorized-ir-lab
time_utc: pending
incident_id: INC-LAB-2026-006
source:
  endpoint_id: asset-lab-0042
  agent_id: agent-id-from-inventory
target:
  destination: approved-test-endpoint
  protocol: HTTPS
containment:
  method: edr-network-isolation
  action_id: pending
  action_acknowledged_utc: pending
expected:
  arbitrary_egress: deny
  approved_management_channel: policy-specific
  healthy_control_asset_to_test_endpoint: allow
evidence_required:
  - edr-action-and-agent-status
  - firewall-or-nac-observed-flow
  - both-ipv4-ipv6-paths-evaluated
  - timestamps-and-policy-version
  - incident-commander-approval
result: pending-execution
~~~

**Never pre-fill PASS before running the test under valid conditions.** Keep raw credentials, PII, and out-of-scope packet payloads out of test records.

## 25. Troubleshooting: when containment blinds collection or leaks traffic

| Symptom | Hypothesis | Safe verification method |
|---|---|---|
| EDR shows "isolate sent" yet traffic continues | Agent offline, command pending, driver/policy fault | Agent acknowledgement, network PEP logs |
| EDR UI shows "isolated" yet external flows persist | Secondary NIC, proxy/VPN, IPv6, agent bypass | Multi-path inventory, independent firewall logs |
| Network cut breaks EDR access | Product lacks management exception or DNS/proxy blocked | Vendor docs, OOB/physical path |
| NAC quarantine fails to apply | Wrong MAC, 802.1X session, switch port, SSID | NAC logs, switch auth sessions, DHCP leases |
| Port disable drops multiple machines | Downstream AP/hub/phone/PoE | Physical topology and access-switch inventory |
| Firewall block misses established TCP | Stateful session semantics or pre-existing flow exemption | Session table, device config, flow timeline |
| IP deny hits wrong machine an hour later | DHCP IP reassignment or NAT | Lease time/asset mapping and rule selector |
| Cloud SG blocks yet egress continues | Other NIC, IPv6, VPC route, NAT, SG/NSG semantics | Instance/NIC inventory, flow logs |
| VM snapshot taken yet RAM missing | Disk snapshot excludes volatile memory | Method/consistency, original power-state log |
| Pod deleted prior to collection | Ephemeral layer/runtime data garbage-collected | Orchestrator audits, external logs, backups |
| PCAP misses suspect traffic | Wrong interface, post-firewall placement, sampling/loss | Topology, tap placement, sensor clock/counters |
| DNS logs mismatch host | Shared resolver, cache, DoH, NAT | Client config and timestamp correlation |
| Hash differs post-transfer | File still writing, copy fault, wrong file/version | Reconcile file size, source/copy, collection logs |
| Timeline events inverted | Clock skew, timezone, delayed ingest | Original/normalized timestamps and uncertainty |
| Windows command omits PID/Path | Missing privileges, exited process, protected process | EDR events, access logs, tool error details |
| Linux logs missing | Journald retention, audit off, attacker tampering | Central SIEM, network/control-plane logs |
| Memory capture overloads host | RAM size, memory pressure, output target | Forensic owner, impact/risk, alternate plan |
| Evidence copy with secrets hits shared drive | Vault fails privacy requirements | Restricted storage, incident privacy owner |
| Blocking exfil takes down business service | Shared destination / overly broad allowlist | Asset impact, policy diff, canary, escalation |
| Released host resumes C2 signals | Persistence, stolen credentials, incomplete rebuild | Re-isolate, reassess scope, revoke credentials |
| Unclear who triggered isolation | Shared admin account, missing PAM/console audit | Control-plane audits, identity lifecycle |

### 25.1. Diagnostic sequence for an isolation action

1. Verify **incident ID, asset identity, and business impact**.
2. Locate the **enforcement point**: EDR agent, switch/NAC, firewall, cloud NIC, or CNI.
3. Compare **command requested, accepted, and applied** in UTC.
4. Inspect actual network paths: ingress/egress, IPv4/IPv6, wired/Wi-Fi/VPN, established sessions.
5. Run a **positive control** on a healthy resource and an authorized **negative flow** from a lab endpoint.
6. Cross-check EDR and firewall/NAC/cloud logs—never one UI alone.
7. If evidence channels dropped, evaluate **OOB/physical response** instead of opening all egress.
8. Check chain of custody, volatile evidence decisions, and missing/lost data.
9. Modify containment only upon approval; log policy diffs and action IDs.
10. Re-verify enforcement post-change alongside user impact and recovery readiness.

### 25.2. Conclusions to avoid

> "Ping failed, so the host is completely isolated."

ICMP may already be blocked; TCP/443 or IPv6 paths can remain open.

> "EDR says isolated, so we don't need firewall logs."

Agents can fail or miss alternate NIC/OS paths. Independent validation is required.

> "We have a SHA-256 hash, so the evidence is guaranteed authentic."

A hash verifies only the bytes of the hashed copy, not provenance or pre-collection state.

> "Powering off is the best way to preserve evidence."

Power-off wipes RAM/sessions and can lock encrypted drives; weigh risk first.

> "Malware deleted, so we can close the incident and restore networking."

Credential theft, persistence, lateral movement, and data access must be resolved before release.

## 26. Runbook: isolating endpoints while preserving evidence

This runbook lays out **decision and handoff steps**; exact isolation commands depend on your **EDR/NAC/firewall/cloud/OT products and approvals**. No single command is safe everywhere.

### Step 0 — Verify authority and safety

- Incident/case ID, incident commander, or delegated responder established.
- Rapid risk check for **encryption, exfiltration, safety, and production impact**.
- Confirm asset is not an OT/medical/safety-critical system requiring specialized procedures.
- Assign owners for **containment**, **forensic acquisition**, **network/cloud**, **asset ownership**, and **legal/privacy** as needed.
- Define **testable containment objectives**: which flows to block, which channels to retain, and for how long.

In emergencies, containment may precede completing every form per emergency authorization; **document post-action approvals** and stay within authority.

### Step 1 — Identify the exact endpoint

~~~text
Incident ID:
Asset ID:
EDR agent ID:
Hostname / OS:
VM, cloud, node, Pod UID if applicable:
User/session:
Network addresses + timestamp:
DHCP/NAC/switch port mapping:
Management path / OOB:
Owner / criticality:
~~~

**Never isolate from a standalone IP** when DHCP/NAT/containers apply. Verify multiple identity sources and record confidence.

### Step 2 — Collect and preserve external evidence before or in parallel

1. Capture/preserve **alerts, process trees, EDR detection records, and agent IDs**.
2. Preserve **DNS, proxy, firewall, VPN/IdP, cloud audit, CNI, and SIEM** logs across valid time windows.
3. Assess retention, sampling, clock skew, and sources that isolation will silence.
4. Initialize a restricted evidence workspace with chain of custody and access controls.
5. Record operator, tool/version, queries/filters, and export timestamps.

During active exfiltration/ransomware, run this **in parallel** with containment rather than waiting for exports to finish.

### Step 3 — Decide whether to capture volatile state before or after isolation

~~~mermaid
flowchart TD
    START["Suspected endpoint + incident triage"] --> H{"Ongoing high-impact harm?"}
    H -- "Yes" --> ISO["Contain promptly at effective PEP"]
    H -- "No / controllable" --> V{"Volatile collection safe, fast, authorized?"}
    V -- "Yes" --> CAP["Capture prioritized volatile state"]
    V -- "No" --> ISO
    CAP --> ISO
    ISO --> VERIFY{"Containment independently verified?"}
    VERIFY -- "No" --> ALT["Escalate to alternate network/OOB PEP"]
    ALT --> VERIFY
    VERIFY -- "Yes" --> EVID["Preserve memory/disk/logs as feasible"]
    EVID --> CASE["Evidence seal + timeline + IR analysis"]
~~~

"Feasible" encompasses **qualified personnel, suitable tools, legal authority, time budget, and acceptable risk**. Capturing hundreds of GiB of RAM may be inappropriate prior to containment.

### Step 4 — Execute scoped containment

| Environment | Typical option | Pre-checks before applying |
|---|---|---|
| Managed workstation | EDR network isolation | Agent identity/health, exception handling |
| Unmanaged wired/Wi-Fi | NAC dynamic ACL/quarantine, switch/controller | MAC/port/client mapping, shared port/SSID |
| Server without EDR | Firewall/cloud NIC policy, OOB console | Multi-NIC, production dependencies |
| VPN user session | Revoke session/identity entitlement + endpoint isolation | Local/external paths outside VPN |
| Cloud VM | Targeted SG/NSG/firewall/NIC enforcement | Instance ID, stateful existing sessions, IPv6 |
| Kubernetes Pod | CNI/NetworkPolicy or orchestration control per policy | Pod UID/labels, CNI support, ephemeral evidence |
| OT/critical device | Vendor/OT safety playbook and zone controls | Safety, uptime, protocol constraints |

Record **action ID, requested/applied UTC, actor, original policy state, expected effect, and rollback owner**.

### Step 5 — Verify via multiple sources

Check:

- Did the EDR/NAC/firewall/cloud PEP enforce the policy?
- Do **ingress/egress or lateral** flows still pass unintentionally?
- What is the state of IPv4, IPv6, secondary NICs, Wi-Fi, VPN, cellular, proxies, and management paths?
- Did existing sessions survive under stateful tracking?
- Does a positive control from a healthy authorized endpoint still succeed?
- Are EDR/forensic exceptions appropriately narrow and necessary?
- Are sibling systems disrupted or new outage alerts firing?

**Never turn "queued," "unknown," or "timeout" into a PASS.** When evidence is insufficient, record `INCONCLUSIVE`, notify command, and apply authorized backup controls.

### Step 6 — Supervised preservation and acquisition

1. Retain original logs/exports in the restricted repository.
2. Consider memory capture and volatile state **while the host remains powered and safe**.
3. Acquire OS/cloud-appropriate disk/volume images/snapshots, recording consistency/encryption.
4. Hash artifacts, verify pre/post-transfer, and build an evidence inventory.
5. Analyze on working copies—never alter masters.
6. Separate facts/inferences, retain original timestamps, and normalize UTC on timelines.
7. Document **data that could not be collected and why**.

### Step 7 — Scope investigation and remediate persistence

- Analyze initial access, user/service identities, lateral movement, and exfiltration evidence.
- Correlate process/network, DNS, firewall/NAT, auth, and cloud logs.
- Revoke/rotate **compromised credentials**; audit privileged grants/tokens.
- Hunt sibling assets sharing indicators and expand triage by risk.
- Eradicate/rebuild/redeploy from trusted sources after preserving scoped evidence.
- Conduct legal/notification reviews per incident policy.

### Step 8 — Conditional release from isolation

~~~text
Evidence acquisition and handoff: verified / documented exceptions
Malware/persistence risk: addressed
Credential and identity risk: assessed and remediated
Endpoint baseline: rebuilt or validated
EDR and logging: healthy
Business owner approval: recorded
Release action/rollback: ready
Positive and negative flows: tested
Enhanced monitoring window: assigned
~~~

**Reopening the network does not mean recovery is complete.** If suspicious traffic returns or security gates fail, re-isolate and investigate further per playbook.

### Step 9 — Post-incident review and lessons learned

A post-incident report should capture:

| Section | Contents |
|---|---|
| Detection → decision → effective isolation | UTC milestones and per-step latency |
| Blast radius | Actually impacted systems, accounts, and flows |
| Evidence coverage | Collected sources, missing items, and rationale |
| Integrity/custody | Evidence IDs, hashes, transfer receipts |
| Isolation effectiveness | Test results across ingress/egress/alternate paths |
| Business impact | Outage, recovery time, mitigated data/risk |
| Root cause and uncertainty | Facts, inferences, confidence |
| Control improvements | EDR/NAC/firewall coverage, auditing/retention, identity controls |
| Owners/deadlines | Who implements fixes and re-test dates |

## 27. Self-check exercises and applications

### Exercise 1 — Isolate first or dump RAM first?

A workstation is encrypting file shares rapidly. Forensics suggests waiting 40 minutes for a full memory dump. What do you choose?

*Suggested answer:* prioritize fast enough containment to stop harm, document rationale, and preserve external telemetry concurrently; consider memory capture afterward if the contained endpoint remains viable.

### Exercise 2 — EDR command queued

The EDR console shows "command queued" while the agent has lost heartbeat. Can you mark the host `ISOLATED`?

*Answer:* no. Status must be pending/unknown; verify independent network PEPs and consider NAC/firewall/cloud isolation.

### Exercise 3 — Dual-NIC host

A cloud VM has an application NIC and a management NIC. Does blocking the application NIC prove zero Internet egress remains?

*Hint:* no. Inspect routes and SGs/NSGs on every NIC, IPv4/IPv6, NAT, and proxy paths.

### Exercise 4 — Unplugged machine

A responder powers off a workstation before capturing RAM. What evidence can be lost?

*Hint:* active sessions, running processes, volatile keys, memory-resident data, in-memory caches, and unflushed filesystem buffers.

### Exercise 5 — Volatile evidence and one `ps` command

A responder runs `ps aux` and claims "this changes nothing, so it's a pristine forensic image." True?

*Answer:* no. Execution creates process, audit, memory, and cache changes; log command, timestamp, tool, output, and limitations.

### Exercise 6 — Unstable IP

A firewall log at 10:00 shows `192.0.2.42`, and a 11:00 DHCP lease gives that IP to another machine. Which machine should you isolate?

*Hint:* verify **10:00-valid** identity via DHCP/NAC/EDR/asset mappings; never isolate the host holding the IP at 11:00 without checking.

### Exercise 7 — Default-deny NetworkPolicy

A `podSelector` NetworkPolicy targets a suspect Pod with zero allow rules. Is the Pod guaranteed blocked if the namespace contains another ALLOW policy?

*Answer:* no. Standard NetworkPolicy allow rules are additive; evaluate all policies and CNI enforcement.

### Exercise 8 — EDR and IPv6

Post-containment, IPv4 ping fails yet the host still sends requests over IPv6. Conclusion?

*Hint:* containment failed its objective; inspect EDR coverage, IPv6 routes/firewalls, and alternate NICs, and deploy authorized supplemental controls.

### Exercise 9 — Packet capture behind the firewall

A PCAP outside the firewall sees zero traffic while firewall deny logs rise. Can you say the host stopped trying to connect?

*Answer:* no. Packets may be dropped before the capture point; check pre-PEP logs/taps or EDR network events.

### Exercise 10 — Hash and provenance

Two file copies share the same SHA-256; does that prove the original came from the exact VM unaltered by an attacker?

*Answer:* no. Hashes prove byte identity between copies; provenance requires asset identity, acquisition logs, and corroborating sources.

### Exercise 11 — Cloud snapshots

Does a VM disk snapshot automatically capture the memory of a running SSH process?

*Hint:* not by default. Disk snapshots capture storage per cloud semantics, omitting full RAM; use platform-specific memory acquisition if needed.

### Exercise 12 — Encrypted Windows volume

A laptop is powered on with BitLocker unlocked. Why can an immediate reboot complicate forensic analysis?

*Hint:* forfeits volatile keys/sessions and may require recovery keys post-power-off; consult specialists first if risk allows.

### Exercise 13 — Distinguishing detect from block

An out-of-band IDS fires thousands of alerts. Can you conclude the IDS blocked the malicious traffic?

*Answer:* no. Detection-only and inline blocking differ; check sensor mode and firewall/network PEP logs.

### Exercise 14 — NAC false positive

NAC quarantines a switch port, knocking offline both an IP phone and a workstation. What must be investigated?

*Hint:* physical port topology, PoE/downstream devices, NAC identity, source mappings, and impact; never assume one port equals one device.

### Exercise 15 — Time skew

EDR host timestamps and firewall timestamps differ by two minutes. Should you edit the raw logs so they match?

*Answer:* no. Keep original timestamps; normalize on a working timeline with offsets and uncertainty.

### Exercise 16 — Chain of custody

A responder copies a RAM dump onto an unencrypted USB drive, shares it with three people, and logs no recipients. Which evidence properties suffer?

*Hint:* confidentiality, chain of custody, provenance/transfer auditing, and integrity defensibility; enforce controlled storage and transfer workflows.

### Exercise 17 — False negative-test pass because backend is down

An unapproved host cannot reach the database, but the database service is down. Can you record "Firewall isolation PASS"?

*Answer:* no; require a positive control against a healthy service plus PEP deny logs.

### Exercise 18 — Credential theft

An endpoint is network-isolated, yet the attacker may have stolen an API token and is replaying it from elsewhere. Does endpoint isolation suffice?

*Hint:* no. Triage credentials, revoke/rotate per risk, audit sessions/API logs, hunt persistence, and check sibling assets.

### Exercise 19 — Auto-replaced Pod

A suspect Kubernetes Pod restarts and is replaced by its Deployment with a new Pod UID. What evidence may have vanished?

*Hint:* volatile memory, old Pod network namespace, writable layer/logs per retention, and runtime state. Pull orchestration/EDR/CNI/central logs, image digest, and old UID before lifecycle sweeps when feasible.

### Exercise 20 — Comprehensive design

An enterprise runs EDR laptops, dual-NIC Linux cloud VMs, Kubernetes Pods, and OT gateways. Design **4 ALLOW flows, 6 DENY flows**, evidence collection order, containment validation, and release workflow for a simulated incident.

*Hint:* ALLOW authorized EDR management, forensic evidence transfer, healthy business client→replica, and OOB recovery; DENY suspect endpoint→Internet, lateral SMB/RDP, API/admin, alternate IPv6 routes, unapproved Pod→DB, and direct VPN bypass. Bind every flow to exact PEPs, asset IDs, UTC, credential controls, evidence IDs, safety owners, and positive/negative tests.

## 28. Checklist for isolating endpoints and preserving evidence

### 28.1. Triage and initial decisions

- [ ] Clear **incident ID, asset owner, incident commander, and authority**.
- [ ] Endpoint identified via time-anchored **EDR/cloud/VM/Pod UID, asset ID, host, and network mappings**, not IP alone.
- [ ] **Ongoing harm**, spread scope, and safety/production impact classified.
- [ ] Evaluated whether delaying for RAM capture is acceptable; if not, chose urgent containment.
- [ ] Owners assigned for **forensic collection, network/cloud enforcement, service ownership, and legal/privacy** where needed.
- [ ] Management/OOB recovery and risk of severing collection channels assessed.
- [ ] Every decision and UTC timestamp recorded, including emergency actions pending post-review.

### 28.2. Controlling network paths

- [ ] Right **PEPs** identified: EDR, NAC, switch, firewall, cloud NIC, CNI, or host firewall.
- [ ] **Ingress, egress, lateral traffic**, and existing TCP/QUIC sessions evaluated.
- [ ] **IPv4/IPv6, wired/Wi-Fi, VPN, cellular, VLANs, virtual bridges, multiple NICs, and proxy routes** assessed.
- [ ] EDR containment backed by **agent acknowledgement and independent network evidence**, not queued/sent alone.
- [ ] EDR/forensic management exceptions are **narrow, exact source/destination, and approved**.
- [ ] Cloud SG/NSG/firewall targeting uses **instance/NIC IDs, routes, and provider semantics**.
- [ ] NAC/switch targeting checked **port topology and downstream devices**.
- [ ] Kubernetes checks verified **CNI enforcement, additive NetworkPolicies, Pod UIDs, and `hostNetwork` exceptions**.
- [ ] OT/safety devices follow **owner/vendor/safety playbooks**.
- [ ] Subnet/VPC-wide ACLs avoided when isolating a single endpoint.

### 28.3. Volatile evidence and acquisition

- [ ] **EDR alerts/process trees and central SIEM/DNS/firewall/VPN/IAM/cloud logs** preserved.
- [ ] Log sources at risk of rotation/retention expiry handled per policy.
- [ ] **RAM, process trees, user sessions, network sockets, routes/ARP/NDP, in-memory credentials, and ephemeral artifacts** weighed by risk.
- [ ] Every live-response tool has **name, version, operator, UTC time, command, and known impact** logged.
- [ ] Read-only commands never claimed as **zero-impact**.
- [ ] No reboots, shutdowns, process kills, cleanups, or reimages prior to risk-based preservation decisions.
- [ ] Memory/disk acquisitions executed by **authorized personnel with validated tools** and documented limits.
- [ ] Disk/volume snapshots include **source identity, volume map, consistency, encryption/KMS context, and IDs**.
- [ ] Ephemeral Pod/container logs, writable layers, and runtime metadata captured before lifecycle deletion when feasible.
- [ ] Uncollectable evidence has **clear rationale and uncertainty noted**.

### 28.4. Integrity, timeline, and privacy

- [ ] Master and working evidence copies separated; originals protected read-only/immutable where possible.
- [ ] Collected artifacts have **evidence ID, byte size, SHA-256, tool method/version, and storage location**.
- [ ] Chain of custody tracks **collectors, transfers, recipients, UTC timestamps, and access purpose**.
- [ ] **Original timestamps** retained, normalized to UTC, with clock skew/uncertainty documented.
- [ ] Timeline separates **observed facts, correlations, inferences, and confidence**.
- [ ] Raw RAM dumps/PCAPs/disk images **encrypted, access-restricted, and kept off public channels**.
- [ ] Personal data, retention, legal hold, and privacy rules followed.
- [ ] Evidence stored outside backup/log stores modifiable by the suspected compromised identity.

### 28.5. Testing and containment sign-off

- [ ] **Positive control** proves services/healthy sources remain operational.
- [ ] **Negative tests** cover Internet egress, lateral movement, unauthorized inbound, and alternate paths.
- [ ] **PEP/policy/action ID, applied time, and actual allow/deny logs** recorded rather than inferring from timeouts.
- [ ] Offline EDR, stateful cloud connections, NAT, and capture placement accounted for.
- [ ] Evidence-deficient checks marked **INCONCLUSIVE**, never faking PASS.
- [ ] Containment causes no unintended outages, or escalations are active.
- [ ] Owners and plans assigned for **credential revocation, account/role abuse, persistence, and lateral scope**.

### 28.6. Recovery, release, and improvement

- [ ] Released only upon proper **approval, risk assessment, and eradication/rebuild decisions**.
- [ ] EDR, auditing, MFA/IAM, TLS, and endpoint security baselines restored.
- [ ] Post-release, legitimate flows work while **unauthorized flows stay denied**.
- [ ] Canary, monitoring window, rollback, and re-isolation plans ready.
- [ ] Incident report records **detection → decision → applied containment → validation → recovery** timeline.
- [ ] Evidence IDs, hashes, chain of custody, and investigative limitations handed off.
- [ ] Lessons learned include owners, deadlines, and coverage checks for EDR/NAC/firewalls/telemetry.

**Conclusion:** endpoint isolation succeeds when you identify the right asset, select the right network controls, block harmful paths, and **prove it via independent observation**. Evidence preservation succeeds when you log decisions, capture volatile state proportionally to risk, retain off-host logs, protect data via **hashes/chain of custody/timelines**, and refrain from wiping systems prematurely. Both goals must run **concurrently, with proper authorization and recovery plans**, rather than treating "pulling the plug" or "grabbing one log file" as complete incident response.

### References and further reading

- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final): organizing incident response and integrating with risk management.
- [NIST SP 800-86 — Guide to Integrating Forensic Techniques into Incident Response](https://csrc.nist.gov/pubs/sp/800/86/final): collecting, analyzing, and handling digital evidence during IR.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): operating, collecting, and protecting logs.
- [NIST SP 800-184 — Guide for Cybersecurity Event Recovery](https://csrc.nist.gov/pubs/sp/800/184/final): preparing and executing post-incident recovery.
- [NIST SP 800-137 — Information Security Continuous Monitoring](https://csrc.nist.gov/pubs/sp/800/137/final): continuous monitoring supporting risk-based decisions.
- [RFC 3227 — Guidelines for Evidence Collection and Archiving](https://www.rfc-editor.org/rfc/rfc3227): collection/archiving principles including order of volatility; read as a historical reference contextualized for modern platforms.
- [CISA — Federal Government Cybersecurity Incident and Vulnerability Response Playbooks](https://www.cisa.gov/resources-tools/resources/federal-government-cybersecurity-incident-and-vulnerability-response-playbooks): reference patterns for IR orchestration and decision logging.
- [CISA — StopRansomware Guide](https://www.cisa.gov/stopransomware/ransomware-guide): containment, preservation, and recovery in ransomware scenarios.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress policy semantics and CNI-dependent enforcement.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): retaining API events when investigating workloads/containers.
- [Prometheus — Monitoring basics](https://prometheus.io/docs/introduction/overview/): metrics/alerting supporting service and telemetry health verification.
- [OpenTelemetry — Logs](https://opentelemetry.io/docs/concepts/signals/logs/): log semantics and observation correlation.
- [RFC 7011 — IP Flow Information Export (IPFIX)](https://www.rfc-editor.org/rfc/rfc7011): flow record structure and transport.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): transport protection and limits on reading PCAP payloads.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): event logging, data minimization, and log security.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): protecting tokens, keys, and credentials appearing in evidence.
