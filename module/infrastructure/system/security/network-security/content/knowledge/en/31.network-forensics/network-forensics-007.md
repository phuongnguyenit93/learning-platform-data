# Detecting Lateral Movement Over the Network

## 1. What Is Lateral Movement and Why Observe It at the Network Layer?

**Lateral movement** is the process by which an attacker, after gaining an initial foothold, attempts to access or take control of additional accounts, servers, workstations, or network zones. The objective may be expanding privileges, reaching systems holding sensitive data, bypassing network segmentation, or progressing toward encryption, sabotage, or data theft.

In *network forensics*, we look for **sequences of connections and authentication activity between assets** that help reconstruct the attacker's path. Unlike traffic entering public-facing services from the Internet (*north-south*), lateral movement typically leaves **east-west** traces: internal hosts talking to other internal hosts, frequently using legitimate administrative protocols such as SMB, RDP, SSH, WinRM, RPC, or cloud management APIs.

For example:

1. A compromised workstation initiates connection requests to multiple hosts in a server VLAN.
2. The same account appears in login sessions across multiple new targets.
3. After an SMB/RPC session, a server starts running an unusual remote service or task.
4. From the newly accessed server, new connections open onward to a third host.

Notably, **each individual connection may look legitimate**. Suspicion arises when linking events by *source → account → destination → timestamp → action → next destination*.

This lesson applies within the **SECURITY_NETWORK_SECURITY** module: combining traffic monitoring, segmentation, firewalls, VPNs, IDS/IPS, DNS, wireless networks, and cloud networks with identity and target-host logs to detect lateral movement, determine scope, and support secure network architecture.

### Learning Outcomes

After completing this lesson, learners will be able to:

- Recognize network indicators of lateral movement across Windows, Linux, and cloud/hybrid environments.
- Correlate traffic, logins, accounts, assets, and service changes to distinguish legitimate administration from unauthorized access.
- Use flow logs, DNS, Zeek, PCAPs, IDS/IPS, and OS logs to build a lateral movement timeline.
- Build context-aware detection queries, set thresholds, and reduce false positives.
- Document conclusions with appropriate confidence levels, preserve evidence, and recommend response actions.

## 2. Distinguishing Lateral Movement from Other Network Activity

| Phenomenon | Characteristics | Why It Is Insufficient to Conclude Lateral Movement |
|---|---|---|
| **Network discovery / scanning** | One source probes multiple IPs/ports | Could be asset inventory, an approved scanner, or reconnaissance without successful access |
| **Remote administrative login** | Authenticated SSH/RDP/WinRM/SMB connections | Administrators, software deployment tools, and ops toolkits use these protocols daily |
| **Suspected lateral movement** | Sequential paths, unusual accounts/sources, new relationships, signs of access or remote execution | Must check identity, approvals, authentication results, and post-connection activity |
| **Corroborated lateral movement** | Evidence of unauthorized privilege use on target, remote execution, followed by onward connections | Still must state exact proven scope and unverified gaps |
| **Exfiltration** | Data leaving to an unauthorized location | May follow lateral movement, but is not synonymous with lateral movement |
| **Command and control (C2)** | Controlled host communicates with C2 infrastructure | May establish foothold or execute commands without accessing additional internal assets |

Two useful terms:

- **Pivot:** an intermediate host leveraged to connect to other assets or forward traffic.
- **Path:** a sequence of observed edges, such as `WS-23 → APP-02 → DB-01`. A connection edge **does not by itself prove** the target asset was compromised.

Lateral movement can use valid accounts, certificates, tokens, SSH keys, or stolen access sessions. Consequently, approaches that only look for malware or malicious IPs miss many cases.

## 3. Common Methods and Network Traces

Default ports are only an **initial hint**: services can run on non-standard ports, be forwarded through proxies/tunnels, or be encrypted. Identification should combine protocol fingerprinting, connection direction, context, and target-host logs.

| Movement Method | Common Protocols/Ports | Network Traces to Watch | Useful Supplementary Evidence |
|---|---|---|---|
| **Remote Desktop (RDP)** | TCP/UDP 3389 | Unusual workstation connecting to multiple admin hosts; first-time RDP session between two machines | Windows Security 4624 logon type 10; TerminalServices logs, jump host policy |
| **SMB / Windows Admin Shares** | TCP 445, sometimes 139 | SMB between hosts with no prior relationship; access to ADMIN$, C$, IPC$; SMB followed by RPC | 4624 type 3, 5140/5145 if auditing enabled, file access, service creation |
| **WinRM / PowerShell Remoting** | TCP 5985 (HTTP), 5986 (HTTPS) | New source host opening multiple admin sessions to unusual targets | WinRM/PowerShell operational logs, 4624, script logs, and process trees |
| **WMI / DCOM / RPC** | TCP 135 and dynamic RPC ports | RPC connections from non-administrative hosts followed by remote actions | WMI-Activity, process creation, 4624, service changes |
| **Remote service / PsExec-like** | SMB and RPC; ports vary by environment | Writing a file over SMB then controlling a service remotely | Windows System 7045, Security 4697 if audited, 5145, process creation |
| **SSH** | TCP 22 | Newly accessed host opening SSH to many others; first-time source/target communication | `sshd`/journal logs, `authorized_keys`, sudo, process trees |
| **RDP/SSH via jump host** | Direct or forwarded ports | Connections originating from a bastion; out-of-schedule or wrong-user access chains | Session recordings, PAM, bastion audits, IAM |
| **Cloud/hybrid admin access** | HTTPS 443, private endpoints, VPN | APIs altering permissions, opening connections to other subnets/VPCs, same principal across resources | Cloud control-plane audits, IAM, security groups, VPC/NSG flow logs |

Mappings to **MITRE ATT&CK** can help label behaviors: **T1021 Remote Services** (T1021.001 RDP, T1021.002 SMB/Windows Admin Shares, T1021.004 SSH, T1021.006 Windows Remote Management), **T1047 WMI**, **T1569.002 Service Execution**, **T1078 Valid Accounts**. These IDs describe techniques; they do not replace scene evidence.

### Why Not Just Filter Port 445 or 3389?

A connection to port 445 may be file sharing, GPO updates, patching, or remote administration. An attacker may run SSH on a non-standard port or call APIs over HTTPS; many legitimate RDP sessions also occur in operations. Effective rules detect **deviations from normal host-to-host and account-to-host baselines**, then look for corroborating events.

## 4. Data Required for Network-Based Investigation

### 4.1. Flows, Metadata, and Packet Contents

| Source | Fields to Collect | Value and Limitations |
|---|---|---|
| **NetFlow/IPFIX/sFlow** | Timestamps, src/dst IP, ports, protocol, direction, bytes, packets | Maps connection relationships at scale; does not prove identity or successful auth; sFlow may sample |
| **East-west / microsegmentation firewall** | Rule, allow/deny action, zone, IP, port, NAT, timestamp | Shows whether that enforcement point blocked traffic; `allow` does not mean application session succeeded |
| **Zeek `conn.log`** | `ts`, `uid`, `id.orig_h`, `id.resp_h`, `id.resp_p`, `service`, `conn_state`, bytes | Links connections to protocol logs; `SF` indicates connection state, not user login verification |
| **Zeek protocol logs (SMB, Kerberos, NTLM, RDP, DCE/RPC...)** | Resource names, operations, observed identifiers per protocol/version | Adds semantics; parsing visibility varies with TLS, protocol version, and sensor config |
| **PCAP/PCAPNG** | Packets, ordering, TCP flags, unencrypted data when authorized | Reconstructs detailed sessions; capturing at wrong vantage or post-incident leaves blind spots |
| **IDS/IPS** | Signature, alert payload/reference, IP/port, timestamp, verdict | Detects recognized activity sequences; a single alert does not prove unauthorized access |

In cloud environments, VPC Flow Logs / NSG Flow Logs help observe internal paths per collection point. They typically **do not** carry usernames or executed commands, so they must be joined with control-plane audits, IdP logs, and workload logs.

### 4.2. Supplementary Data to Prove Behavior

**Windows:**

- **4624:** successful logon; logon type **3** typically indicates network access, type **10** indicates RemoteInteractive/RDP. Never treat a logon type alone as malicious.
- **4625:** failed logon, useful for spotting password spraying across accounts or targets.
- **4648:** logon using explicit credentials; inspect account, source, and context.
- **4672:** special privileges assigned to a new logon; frequently appears in legitimate admin activity.
- **4768/4769:** Kerberos TGT/service ticket requests at the DC in Active Directory; a service ticket **does not** prove a session was opened to the service.
- **4776:** NTLM authentication validated by an authoritative machine; does not necessarily show the entire connection path.
- **5140/5145:** share access / access checks if appropriate auditing is enabled.
- **7045** (System): new service installed; **4697** if corresponding audit policy is enabled.
- **Sysmon Event ID 3** (if configured): network connections bound to processes; useful for tying IP/port to host behavior.

**Linux:** `sshd` and systemd journal, PAM, `sudo`, `auditd`/process telemetry, SSH key change history, and configuration changes. Distinguish an established TCP session from an "Accepted publickey/password" entry in authentication logs.

**Cloud/identity:** IAM sign-ins, role creation/assumption, network policy modifications, remote management/session services, Kubernetes API audits, container exec, bastion/session manager logs. Identify the logical identity of workloads, not just node IPs.

### 4.3. Minimum Context Map

To recognize an "unusual" connection, you must know what "normal" looks like:

- Asset inventory: hostname, current IP, DHCP leases, owner, role (workstation, DC, application, database, backup, jump host).
- Subnet, VLAN, VPC, routing, and trust-zone diagrams; which assets are authorized to administer which assets.
- Lists of admin hosts, vulnerability scanners, software deployment servers, backup systems, patch management, maintenance windows, and change tickets.
- Account → privilege group → device → authorized usage schedule mappings.
- Sensor placement and east-west traffic coverage; blind spots caused by switches, overlays, encryption, or cloud architecture.

**Observability limits:** NAT, DHCP, proxies, IPv6 privacy addresses, pod/container IPs, and load balancers alter the meaning of source addresses. Never immediately assign an IP to a person or device without checking timestamped mapping logs.

## 5. Lateral Movement Detection Patterns

Effective detection combines multiple signals into a sequence, categorized by each query's goal.

### Pattern A — Fan-Out to Multiple Administrative Targets

A regular workstation initiates connections for the first time to multiple hosts over SMB, RDP, WinRM, or SSH within a short window.

**Inputs:** `src_host`, `dst_host`, `dst_port`, time window, role, allowlist, and baseline. Example starting threshold for a small environment: **at least 5 new targets within 10 minutes** across one or more admin services; tune based on actual baseline distribution.

**Often confused with:** vulnerability scanners, software deployment tools, jump hosts, backups, endpoint inventory tools. Look for authentication success/failure signals and follow-on activity.

### Pattern B — Multi-Hop Movement Chain

Asset A initiates a connection to B; subsequently, **B begins** contacting C using an administrative protocol it has not used before. Watch B as a pivot rather than looking solely at A as the initial source.

**Inputs:** time-ordered graph of connection edges and login/execution events on each target.

**What to verify:** an RDP session from A to B does not prove the B → C connection is attacker-controlled. Check the user session, the process initiating the connection, and approved change context.

### Pattern C — Same Account Appearing on Multiple Targets

The same account records successful logins on multiple distinct hosts in a short period—especially privileged accounts or accounts with no administrative duties on those machines.

**Inputs:** 4624/IdP/VPN/`sshd` logs, user identity, target host, actual source, logon type, authentication outcome. Can prioritize `first_seen(account, host)`.

**Often confused with:** service accounts, single sign-on mechanisms, distributed jobs, team admin workflows, or delegated login systems.

### Pattern D — SMB Combined with RPC/Service Execution

Host X connects over SMB to host Y, accesses administrative shares, and Y then logs service creation or unusual process execution; X repeats this sequence across multiple machines.

**Evidentiary strength:** stronger than seeing TCP/445 alone. Concluding remote execution requires evidence from service/process logs or traffic capable of exposing the corresponding operation.

### Pattern E — Cross-Segment Lateral Movement

A source in a user VLAN unexpectedly accesses TCP/3389, 445, 5985/5986, or SSH in a production subnet with which it has no administrative relationship. Firewalls permit it via overly broad rules, or an ACL/security group was recently modified.

**Priority:** increases when targets are domain controllers, secret/key stores, backup systems, core DNS, firewall/VPN managers, or sensitive data servers.

### Pattern F — Anomalous Authentication Paired with Valid Connections

Multiple failed logins across different targets are followed by a successful login from the same source/account or a related account, immediately followed by new logins originating from the target host.

**Note:** failures followed by success can happen after a password change. Analyze volume, cadence, targets, privileges, and post-auth behavior.

### Pattern G — Cloud/Hybrid Activity

An identity or instance recently logged in via VPN or assumed a new role, then calls resource-management APIs in another region, opens a firewall/security group, and initiates administrative connections to previously unrelated workloads.

**Note:** HTTPS/API flows can conceal administrative actions; cloud audits are required to identify the principal, API action, and modified resource.

## 6. Timeline-Driven Investigation Workflow

~~~mermaid
flowchart TD
  A["Receive alert for east-west traffic or anomalous login"] --> B["Verify timestamps, observation sources, IP/hostname mappings"]
  B --> C["Establish baseline by asset role and approved changes"]
  C --> D{"Is connection anomalous given context?"}
  D -->|No| E["Record findings, close or tune rule if justified"]
  D -->|Yes| F["Correlate authentication and actions on target host"]
  F --> G{"Evidence of unauthorized access/execution?"}
  G -->|Unclear| H["Triage with owner, deadline, and hypotheses to test"]
  H --> I["Gather target host logs, PCAP, identity, change tickets"]
  I --> G
  G -->|Yes or credible suspicion with high impact| J["Open or escalate security incident"]
  J --> K["Identify hops, assets, accounts, and scope"]
  K --> L["Preserve evidence and coordinate containment per runbook"]
  L --> M["Update timeline, confidence, and preventive controls"]
~~~

Follow these steps:

1. **Lock timeframe and hypothesis:** when did the alert begin? How far back do earlier signals go? Convert all timestamps to UTC in the analysis platform while keeping original timezone values intact.
2. **Identify source and destination:** cross-check DHCP leases, NAT translations, CMDB, VPN/sessions, cloud instance IDs, and container IDs at the *exact time of occurrence*.
3. **Locate the starting session:** unusual logins, access from a non-admin workstation, endpoint activity, or initial compromise point if known.
4. **Construct east-west edges:** group by `source → destination → protocol/port → timestamp`, noting new relationships, target sets, attempts, and responses.
5. **Gather authentication and execution evidence:** 4624/4625, Kerberos/NTLM, SSH, RDP, WinRM, services, file access, process creation. Verify alignment of time and identity; avoid reading "TCP accepted" as "login success".
6. **Follow onward from each accessed target:** check for new outbound sessions originating from the target forming A → B → C; look for parallel branches.
7. **Determine impact scope:** critical assets, account privileges, data exposure, number of segments, persistence or exfiltration indicators; distinguish verified facts from suspicions.
8. **Report and coordinate:** preserve evidence, notify SOC/IR; evaluate isolation, session/privilege revocation, segmentation tightening, and service resilience per authority.

### Relationship Graph to Reconstruct

~~~mermaid
graph LR
  U["WS-23\nSuspected compromised workstation"] -->|"09:12 SMB/445 + auth"| A["APP-02\nInternal application"]
  U -->|"09:13 RDP/3389"| B["ADMIN-01\nAdmin host"]
  A -->|"09:19 WinRM/5985"| C["DB-01\nDatabase"]
  B -->|"09:22 SSH/22"| D["BACKUP-01\nBackup server"]
~~~

This diagram illustrates only **observed edges**. Calling A or B compromised requires additional evidence of unauthorized sessions, processes, or actions on those hosts.

## 7. Analyzing Sample Network Logs

Suppose the SIEM normalizes flows, authentication, and host activity. The illustrative dataset below uses internal private addresses and timezone-aware timestamps.

| Time | Source | Destination | Observation | Initial Interpretation |
|---|---|---|---|---|
| 09:10:12 | 10.20.5.23 (WS-23) | 10.30.8.12 (APP-02) | TCP/445 established | SMB session present; login unverified |
| 09:10:14 | WS-23 | APP-02 | Security 4624, type 3, account `corp\helpdesk2` | Network logon observed; verify legitimacy |
| 09:10:30 | APP-02 | APP-02 | System 7045: new service outside approved changes | Strongly raises suspicion of remote execution; check origin |
| 09:11:07 | 10.30.8.12 (APP-02) | 10.40.1.30 (DB-01) | TCP/5985, absent from baseline | New edge APP-02 → DB-01 appeared |
| 09:11:09 | APP-02 | DB-01 | 4624 type 3 and WinRM log | Remote management session matches network edge |
| 09:12:02 | DB-01 | 10.40.2.9 (BACKUP-01) | TCP/445 + new share access log | Further hop observed; does not yet prove malware or backup compromise |

**Analysis:**

- A plausible chronological path is **WS-23 → APP-02 → DB-01 → BACKUP-01**.
- Strong signals lie in **first-seen relationships**, an admin account misaligned with role, **new service creation on APP-02**, and the **continuing connection chain**.
- Verify whether `helpdesk2` was executing an approved task, who created the new service, and which process on APP-02 opened WinRM.
- Do not conclude DB-01 or BACKUP-01 were compromised solely from network entries; seek application and endpoint evidence on those targets.

### Query 1 — Detecting One Source Connecting to Multiple Admin Targets

This is **conceptual SQL** over a normalized telemetry table. Column names, time bucketing, and SQL functions vary by SIEM or database.

~~~sql
-- assumed schema: network_flows(ts, src_host, dst_host, dst_port, action)
WITH admin_connections AS (
  SELECT
    FLOOR(EXTRACT(EPOCH FROM ts) / 600) AS window_10m,
    src_host,
    dst_host,
    dst_port
  FROM network_flows
  WHERE dst_port IN (22, 445, 3389, 5985, 5986)
    AND action = 'allow'
)
SELECT
  window_10m,
  src_host,
  COUNT(DISTINCT dst_host) AS distinct_targets
FROM admin_connections
GROUP BY window_10m, src_host
HAVING COUNT(DISTINCT dst_host) >= 5
ORDER BY distinct_targets DESC;
~~~

**Meaning:** detects *fan-out*, does not confirm successful access. Once an unusual source is flagged, cross-check approved scanners/admin hosts and authentication outcomes on each target.

### Query 2 — Finding First-Time Host-to-Host Relationships in 30 Days

~~~sql
-- assumed schema: network_flows(ts, src_host, dst_host, dst_port, action)
-- assume :analysis_start is the start date of the analysis window
WITH history AS (
  SELECT DISTINCT src_host, dst_host, dst_port
  FROM network_flows
  WHERE ts >= :analysis_start - INTERVAL '30 days'
    AND ts < :analysis_start
),
current_edges AS (
  SELECT DISTINCT src_host, dst_host, dst_port
  FROM network_flows
  WHERE ts >= :analysis_start
    AND ts < :analysis_start + INTERVAL '1 day'
    AND action = 'allow'
    AND dst_port IN (22, 445, 3389, 5985, 5986)
)
SELECT c.src_host, c.dst_host, c.dst_port
FROM current_edges c
LEFT JOIN history h
  ON c.src_host = h.src_host
 AND c.dst_host = h.dst_host
 AND c.dst_port = h.dst_port
WHERE h.src_host IS NULL;
~~~

Newly discovered edges should be ranked by source/destination host roles, privilege tiers, timing, and authentication outcomes. Absence of logs in the prior 30 days could reflect a new system, log loss, or very infrequent traffic; **"first seen" is a property of available data**, not proof it never occurred historically.

### Query 3 — Extracting Connections from PCAP via Wireshark/TShark

~~~bash
# Analyze a lawfully collected PCAP offline; never touch live network traffic.
tshark -r incident.pcapng \
  -Y "tcp.port == 445 || tcp.port == 3389 || tcp.port == 5985 || tcp.port == 5986 || tcp.port == 22" \
  -T fields \
  -e frame.time_utc -e ip.src -e ip.dst \
  -e tcp.srcport -e tcp.dstport -e tcp.flags.syn -e tcp.flags.ack
~~~

This filter locates sessions to inspect; **it does not classify lateral movement on its own**. When SMB, RDP, SSH, or WinRM runs over TLS/encryption, application payloads are protected; analysts typically need authentication and endpoint logs. If the environment uses IPv6, add IPv6 fields and filters; if protocols run on non-standard ports, inspect protocol dissectors or corresponding logs.

### Query 4 — Correlating Identity, Logins, and Flows

A detector logic can be expressed as:

~~~text
Within a 15-minute window:
  (1) Source host is not on the approved admin-host list
  (2) New connections opened to >= 3 hosts over remote-admin services
  (3) Successful login recorded on >= 1 target host
  (4) At least one additional signal is present:
      - account rarely or never seen on target host
      - unusual new service/process created on target host
      - target host initiates connections onward to a third host
      - traffic crosses unauthorized network segment boundaries
=> Generate high-priority case for analyst review.
~~~

These numbers are **illustrative starting thresholds**. Every environment must tune them to its baseline and detection goals. Thresholds too low cause alert fatigue; thresholds too high miss slow attackers moving one host at a time.

## 8. Case Study: Detecting Lateral Movement from Workstation to Servers

### Context

An enterprise has three network zones:

- `10.20.5.0/24`: employee workstations.
- `10.30.8.0/24`: internal application servers.
- `10.40.1.0/24`: databases and critical systems.

Remote administration via RDP/WinRM to servers is designed to traverse a jump host, yet a legacy firewall rule still permits certain direct connections from the user VLAN.

The SOC receives a flow analytics alert: `WS-23` opened TCP/445 sessions to 7 application servers within 6 minutes, whereas its prior-month baseline showed only file-server access. Several hosts refused connections; one host `APP-02` completed a full TCP session.

### Step-by-Step Analysis

**Step 1 — Verify source:** map `10.20.5.23` to `WS-23` via DHCP at event time. Check VPN and EDR to avoid confusing it with another user/laptop.

**Step 2 — Separate scanning from access:** firewall logs show multiple targets had no completed sessions. On `APP-02`, Windows Security logs show logon type 3 using an account with local admin rights and no associated change ticket.

**Step 3 — Check impact on target:** System log 7045 records a new service; EDR shows the service process spawning administrative commands. Service names or paths alone can match legitimate tools, so the SOC inspects file hashes, creator account, timestamps, and system owner.

**Step 4 — Hunt for pivots:** flows show `APP-02` calling WinRM to `DB-01` minutes later. WinRM and logon logs on `DB-01` record a session at the same time. On `DB-01`, no malicious execution or anomalous data access is evidenced yet.

**Step 5 — Decide:** unauthorized authentication, remote execution, and pivoting provide grounds to open a **suspected/confirmed security incident** per organizational verification tiers. Confirmed scope covers activity on `WS-23`, `APP-02`, and the connection/session into `DB-01`; the degree of actual control over `DB-01` remains under investigation.

**Step 6 — Respond:** per authority and runbook, responders preserve logs/PCAP, isolate the origin or terminate risky sessions where appropriate, secure involved accounts, audit all hosts along the path, and remediate the segmentation rule permitting unintended direct access.

### Why Is This Better Than a Standalone SMB Alert?

The alert chained **fan-out pattern → unusual successful login → new service → remote admin session from target to another host**. That links timing, identity, and behavior. Still, do not infer data theft, total network compromise, or attacker identity without matching evidence.

## 9. Reducing False Positives Without Losing Sensitivity

| Benign Activity That Resembles Lateral Movement | How to Verify | Detector Tuning |
|---|---|---|
| Software deployment, patching, orchestration | Authorized server list, change tickets, maintenance window, service account | Baseline scoped source/identity roles instead of suppressing all activity from them |
| Vulnerability scanning, asset inventory | Job ID, scan schedule, scanner IP, app signature | Tag approved activity; alert separately if out of scope or from unexpected source |
| Backup and recovery | Backup service, targets, schedule, traffic volume | Baseline by time window and host group; detect new behavior on backup hosts |
| Admin via jump host/bastion | Bastion audit, account, session recording, request ticket | Rank higher any sessions bypassing jump host or using new principals |
| Batch jobs with service accounts | Scheduled jobs, execution host, vault, privilege policy | Monitor new targets, unusual hours, or actions outside routine job profile |
| Internal apps calling SMB or APIs | App owner, dependency map, release/deployment | Compare against dependency graph and release state |

Three core principles:

1. **Use scoped allowlists:** allow by `principal + source role + destination scope + protocol + timeframe`; never exclude an entire subnet, account, or jump host globally.
2. **Separate observation from confirmation:** "SMB succeeded" may be just a TCP handshake; "4624 succeeded" does not say admin commands or malware ran.
3. **Detect slow-and-low behavior:** pair 5–15 minute rules with 24-hour, multi-day, and rare-edge analytics to catch adversaries moving slowly across few hosts.

Risk scoring can prioritize sequences, for example:

~~~text
+2: source host is a workstation, outside admin groups
+2: multiple new destinations over administrative protocols
+3: successful auth with privileged account unusual on target
+4: anomalous service creation or remote execution on target
+3: newly accessed target becomes source to a third host
+3: crosses segmentation boundary to critical asset
-2: valid change ticket matches source, identity, scope, and time
~~~

This scoring table is solely an illustrative design. Scores do not prove malicious intent; crucially, **a change ticket does not erase evidence of compromise** if actual actions fall outside approved scope.

## 10. Limitations in Encrypted, Cloud, and Modern Networks

- **Encrypted SMB, SSH, RDP, WinRM over HTTPS:** PCAPs show session metadata, not commands or content. Supplement with host logs, PAM, session audits, and EDR.
- **Overlays, containers, service mesh:** original pod or workload IPs may be hidden by nodes, sidecars, or SNAT; correlate Kubernetes audits, workload identities, and network policy logs.
- **Cloud control plane:** access and privilege changes can happen via HTTPS APIs rather than traditional SSH/SMB connections.
- **Missing east-west traffic:** a sensor at the Internet gateway may see zero traffic within a VLAN/VPC; place sensors or flow exporters appropriately.
- **Unsynchronized log clocks:** when systems drift by minutes, A → B → C ordering can invert; always record clock offsets and timestamp accuracy.
- **Cannot prove absence:** missing logs do not prove lateral movement did not occur. Reports must separate "not observed" from "ruled out".

When recommending defensive architecture, combine **segmentation/microsegmentation**, least privilege, strong authentication, jump hosts, restricted admin protocols, DNS protection, and centralized logging. Detection checks whether preventive layers were bypassed; firewalls/VPNs/IDS/IPS shrink the attack surface and provide investigative context.

## 11. Collecting and Preserving Evidence

To make a finding reproducible:

1. **Preserve data sources and integrity:** save raw logs/PCAPs or exports with metadata, hashes, collector, timestamp, and storage location; restrict edits post-collection.
2. **Record exact observation points:** sensor name, interface, network TAP/SPAN, VPC mirror, network zone; record clock state, drop/sampling rates, and capture health.
3. **Collect within reasonable bounds:** scope time ranges, IPs/assets, and relevant log types; respect access controls, personal data rules, and retention policies.
4. **Preserve source–destination linkage:** retain DHCP leases, NAT mappings, cloud ENI/instance mappings, DNS, hostnames, and identities at the relevant timestamps.
5. **Build a cited timeline:** each observation records `timestamp | source | destination | principal | evidence_ref | observation | confidence`; separate hypotheses from evidence.
6. **Document blind spots:** incomplete sensor coverage, unenabled logging, shared accounts, encrypted sessions; state them in conclusions and remediation plans.

Minimum example record for one hop:

~~~yaml
edge_id: "edge-03"
observed_at: "2026-11-28T09:11:07+07:00"
source:
  host: "APP-02"
  ip: "10.30.8.12"
destination:
  host: "DB-01"
  ip: "10.40.1.30"
network:
  protocol: "TCP"
  destination_port: 5985
  observation: "connection established"
authentication:
  account: "corp\\helpdesk2"
  result: "success"
  evidence_ref: "event-4624-target-001"
related_evidence:
  - "flow-uid-abcd"
  - "winrm-log-008"
interpretation: "Candidate lateral movement step; verify authorization and legitimacy"
confidence: "medium"
~~~

The sample record contains no passwords, tokens, operational secrets, or sensitive session payloads.

## 12. Checklist for SOC, NOC, and Investigative Teams

- [ ] Identified source/destination asset identities accurately in time, resolving NAT/DHCP/VPN?
- [ ] Assessed **roles**, **baseline relationships**, and **network segmentation** on both sides?
- [ ] Checked for fan-out, new targets, multiple logins, cross-subnet movement, or A → B → C chains?
- [ ] Checked authentication outcomes on the **target host**, not merely TCP established or firewall allow?
- [ ] Searched for service, process, WMI/WinRM, SSH, RDP, or share-access traces post-connection?
- [ ] Checked relevant change tickets, patching, scanners, backups, and bastion audits?
- [ ] Scoped affected assets, privileged identities, and critical systems?
- [ ] Preserved logs/PCAPs, identity mappings, timeline, and observation limits?
- [ ] Assigned case owner, priority, update cadence, and criteria for escalating to a security incident?
- [ ] Coordinated isolation, credential revocation, ACL edits, or recovery to avoid destroying evidence or causing outages?

## 13. Self-Check Questions

1. Why are 20 TCP/445 connections from a workstation to multiple servers insufficient to conclude lateral movement? What two additional types of evidence would you collect?
2. Distinguish *fan-out* and *multi-hop* signals. Which legitimate administrative tasks can each be confused with?
3. In Active Directory, how do Event 4769 on the DC and Event 4624 type 3 on the target host play different roles when reconstructing a hop?
4. Why does a WinRM connection on port 5985 from APP-02 to DB-01 not prove APP-02 was compromised?
5. If VPC Flow Logs lack usernames, which additional logs must you combine to identify the principal executing administrative changes?
6. Name three common blind spots when analyzing PCAPs in environments with TLS, overlays, and NAT.
7. Propose a detector that catches an attacker moving slowly across only two hosts in a single day; how would you keep false positives low?

**Key takeaway:** Detecting lateral movement over the network is a practice of **linking multiple pieces of evidence**: a new connection path, an unexpected identity, a successful authentication, and suspicious remote execution. Only by chaining edges chronologically and verifying on the targets can investigators map the movement path, assess impact, and establish grounds for response.
