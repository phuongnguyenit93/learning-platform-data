# Simulating Lateral Movement in Red Teaming

**Chapter:** Red Teaming and Network Attack Simulation  
**Topic:** Lateral Movement Simulation  
**Scope:** Enterprise network security, covering network segmentation, access control, connection authentication, traffic monitoring, and intrusion behavior detection.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain how lateral movement differs from initial access, privilege escalation, pivoting, and data access.
2. Model movement paths across hosts, network zones, and identities based on actual access privileges.
3. Design an exercise with approved scope, measurable objectives, and clear stop conditions.
4. Execute **benign connectivity and login-session verification in a lab**, while collecting evidence from endpoints, identity systems, and the network.
5. Evaluate the effectiveness of segmentation, firewalls, VPN/management paths, EDR, SIEM, and privilege controls.
6. Analyze an event chain to distinguish legitimate administrative actions from anomalous lateral movement indicators, then propose defensive improvements.

> **Scope principle:** Example actions apply strictly to authorized test machines and test accounts inside an isolated lab network. This lesson focuses on controlled simulation, observation, and defense; it does not require extracting passwords, hijacking sessions, distributing tools, or executing service-impacting commands.

## 2. What Is Lateral Movement?

**Lateral movement** is the act of moving from an already accessible system or session to another system within the same environment to reach new resources, privileges, or network positions. The defining element is that **another trust boundary is crossed**: from workstation to server, from management host to application, or from an identity in one zone to a service in another zone.

For example, an account used on a workstation might be able to log in remotely to an application server because permissions were provisioned too broadly. An attacker could leverage that access path to move deeper into the environment. In an exercise, the red team uses lab accounts and benign read-only actions to check whether this access path exists, whether it is blocked, and whether it is detected.

| Concept | Meaning | Relationship to Lateral Movement |
|---|---|---|
| Initial access | Gaining the first foothold in an environment | Often the starting state of a scenario |
| Discovery | Identifying hosts, services, accounts, and trust relationships | Provides data to choose movement paths |
| Privilege escalation | Increasing privilege on a host or within an identity system | May enable lateral movement, though not strictly required |
| Lateral movement | Shifting access capability from one point to another | Focus of this lesson |
| Pivoting | Using an intermediate host to route traffic or sessions to another network | A method of establishing a path; does not by itself prove login or execution on the target |
| Collection / exfiltration | Gathering or removing data beyond authorized boundaries | May happen afterward; outside the scope of this exercise |

Never equate a **successful TCP connection** with a **successful login** or **successful command execution**. An open port confirms only reachability to the service at test time. Concluding a lateral movement step occurred requires evidence of an authenticated/control session on the **target machine**, tied to a specific identity, source host, and timestamp.

### Commonly Involved Surfaces

- **Windows:** Remote Desktop (RDP), SMB and Windows Admin Shares, WinRM/PowerShell Remoting, DCOM/WMI, and remote management services.
- **Linux/Unix:** SSH, remote login mechanisms, and multi-host account privileges.
- **Identity:** domain accounts, shared local accounts, service accounts, keys/certificates, and authentication tickets; use of valid credentials can still be anomalous.
- **Hybrid/cloud:** assumable roles (role assumption), synced accounts, cloud management hosts, cross-account permissions, and centralized control planes.
- **Network:** connections traversing VLANs/subnets, firewalls, VPNs, jump hosts, and security zones with distinct policies.

## 3. Modeling Movement Paths as a Trust Graph

A viable path requires more than network routing. An **access edge** can be described by the tuple:

`(source, destination, identity, service, privilege, conditions, evidence)`

Where:

- **Source/destination:** hosts or workloads before and after the hop.
- **Identity:** account or authenticated session used at that step.
- **Service:** RDP, SSH, WinRM, SMB, or management API.
- **Privilege:** level of login, share read, or remote execution permitted.
- **Conditions:** ACLs, permission groups, device policies, time restrictions, MFA, VPN state, jump host.
- **Evidence:** authentication events, access sessions, network connections, and process traces.

An edge is considered **proven** only when network reachability, authentication conditions, and target action are all verified within exercise scope. A diagram with speculative arrows is not a test result.

Example lab architecture:

~~~mermaid
flowchart LR
    WS["WS-01<br/>Workstation zone"]
    JUMP["JUMP-01<br/>Management zone"]
    APP["APP-01<br/>Application zone"]
    DC["DC-01<br/>Identity zone"]

    WS -->|"RDP: approved path"| JUMP
    JUMP -->|"WinRM HTTPS: approved path"| APP
    WS -.->|"Direct connection: must block"| APP
    APP -.->|"Out of test scope"| DC
~~~

In the diagram, **solid lines** represent exercise steps with test identities; **dashed lines** indicate boundaries requiring policy verification or forbidden traversal. When an organization operates many VLANs, the goal of segmentation is to reduce unnecessary access edges, not merely to multiply subnets.

### Test Hypothesis Matrix

| From | To | Service | Policy Expectation | What to Observe |
|---|---|---|---|---|
| WS-01 | JUMP-01 | RDP/TCP 3389 | Permit lab account under approved conditions | RDP session, source, destination, time, identity |
| JUMP-01 | APP-01 | WinRM HTTPS/TCP 5986 | Permit only from management zone and proper group | Authentication, remote session, benign process |
| WS-01 | APP-01 | WinRM HTTPS/TCP 5986 | Block direct access | Firewall deny record, no successful session |
| APP-01 | DC-01 | Remote admin services | Do not execute in this lesson | Zero actions or access attempts against DC-01 |

**Control note:** expected outcomes depend on the policy agreed with the system owner. An "allowed" flow in this table applies strictly to this lab setup; it does not imply an ideal production configuration.

## 4. Techniques and Observation Points per MITRE ATT&CK

ATT&CK provides a common vocabulary for describing behaviors. The table below is a **reference mapping**, not a checklist of techniques to execute in full during one exercise.

| Technique | General Manifestation | Defensive Signals to Check |
|---|---|---|
| `T1021 — Remote Services` | Using remote login/control services to access another host; sub-techniques include RDP, SMB/Windows Admin Shares, SSH, WinRM | Remote service logons, unfamiliar source hosts, zone transitions |
| `T1078 — Valid Accounts` | Using legitimate accounts (domain, local, or cloud) | Successful logons deviating from role, working hours, device, or location |
| `T1550 — Use Alternate Authentication Material` | Using alternate auth artifacts such as hashes/tickets | Anomalous auth-to-session correlation; **simulate via synthetic events only if detection testing is needed** |
| `T1570 — Lateral Tool Transfer` | Transferring tools/files between hosts inside the environment | Share reads/file writes and non-standard admin network activity; **this lab transfers zero payloads** |
| `T1047 — Windows Management Instrumentation` | Using WMI for admin tasks potentially involving remote execution | Anomalous parent-child processes and admin connections on target host |

A valid RDP logon may match `T1021` behavior while remaining completely compliant with policy. Analysis must combine **identity context + source/destination + resource type + anomaly indicators + post-login activity**, rather than relying on protocol name alone.

## 5. Preparing a Repeatable Exercise

### 5.1. Defining Objectives, Scope, and Execution Rules

A useful red-team/purple-team exercise starts with a verifiable question, such as:

> "Given a lab session on WS-01 and test account `LAB\rt.operator`, can it traverse JUMP-01 to APP-01 along the approved admin path? Can the blue team observe both hops and block the shortcut from WS-01?"

Exercise documentation should include:

| Item | Minimum Content |
|---|---|
| Permitted assets | WS-01, JUMP-01, APP-01 with exact lab IPs/hostnames |
| Excluded assets | DC-01, production systems, real data, unlisted networks |
| Identity | Dedicated test account with only required lab rights; never use real passwords |
| Timeframe | Exercise window, UTC standard, and stop contacts |
| Permitted actions | Port checks, test logins on authorized hosts, running `hostname` / `whoami` |
| Prohibited actions | Credential dumping, broad scanning, vulnerability exploitation, disabling EDR, persistence, data transfer |
| Emergency stop | Service-impact alerts, touching out-of-scope hosts, unexpected privileges, or coordinator stop order |
| Recovery | Log off, close sessions, remove test accounts/changes per plan, restore snapshots if needed |

Pre-define **success criteria**: verify the two legitimate hops, confirm the shortcut is blocked, verify the blue team captures logs and reconstructs the chain. For live production environments, prefer log replay or an isolated replica.

### 5.2. Lab Setup and Time Synchronization

Example private addresses for this exercise (adaptable per environment):

| Host | Role | Zone | Example Address |
|---|---|---|---|
| WS-01 | Starting workstation | user | `10.77.10.11` |
| JUMP-01 | Admin entry point | management | `10.77.20.11` |
| APP-01 | Target server | application | `10.77.30.11` |
| DC-01 | Simulated identity service | identity | `10.77.90.11`, out of operational scope |

Hosts may use internal lab DNS. Synchronize clocks via NTP for log correlation; record timezones and clock drift. Enable required log sources beforehand: Windows Security Audit, WinRM/PowerShell Operational, EDR/Sysmon if deployed, inter-zone firewalls, internal DNS, and identity systems. Verify log storage capacity and retention policies.

Create an `exercise_id = RT-005` entry in the **coordinator's ledger**. This serves as a correlation tag for timestamps, **not a default field in Windows Event Logs**.

## 6. Controlled Simulation Procedure

### Step 1 — Baseline Initial State

On WS-01, record the timestamp, active account, host address, authorized host list, and a snapshot of control configs. The blue team measures baseline: normally, can workstations administer APP-01 directly, who typically accesses JUMP-01, and where do WinRM flows to APP-01 normally originate?

**Evidence to keep:** ACL/firewall rule tables, group memberships, logon baselines, logging configuration status. Never assume "secure" simply because no alert exists yet.

### Step 2 — Verify Network Paths Within Scope

Measure service reachability from each approved source using PowerShell on Windows:

~~~powershell
# Run on WS-01: check approved administrative path
Test-NetConnection -ComputerName JUMP-01 -Port 3389

# Run on WS-01: check shortcut expected to be blocked
Test-NetConnection -ComputerName APP-01 -Port 5986
~~~

On the first path, `TcpTestSucceeded: True` shows only TCP 3389 is reachable, **not that RDP login succeeded**. On the second path, `False` aligns with a block policy, though it could also result from DNS failure, powered-off host, or non-listening service. To confirm the firewall acted, cross-check rules and deny logs. Never scan ports or addresses absent from the matrix.

### Step 3 — Simulate Step WS-01 → JUMP-01

Using the **standard RDP client**, the operator logs into JUMP-01 with the authorized lab account without sharing or writing passwords in documents. On JUMP-01, run two read-only, non-mutating commands:

~~~powershell
hostname
whoami
~~~

Record exact start/end times, source machine, account, and output. The blue team locates the successful logon event on JUMP-01, WS-01 source IP/hostname, and session metadata. If logging fails to capture the connection source, mark it as an **observability gap**—never fill in guessed values.

### Step 4 — Simulate Step JUMP-01 → APP-01

Strictly from JUMP-01, after confirming APP-01 and the test account hold WinRM HTTPS permissions:

~~~powershell
# Check network path from jump host to target
Test-NetConnection -ComputerName APP-01 -Port 5986

# Benign read-only command on lab target host
Invoke-Command -ComputerName APP-01 -UseSSL -Authentication Kerberos -ScriptBlock {
    hostname
    whoami
}
~~~

This example assumes WinRM HTTPS, trusted certificates, and Kerberos are already configured; **never enable WinRM, relax firewalls, or grant extra rights** just to make the command work. If prerequisites are missing, record `NOT_TESTED` with the reason and move to analyzing simulated events; do not switch protocols or test alternative auth methods outside the scenario.

Returned `hostname` and `whoami` output from APP-01, paired with auth and session evidence, confirms one remote execution step under lab privileges. Record the command, output, timestamps, any error codes, and operator. Never write files, create users, modify the registry, or collect real data.

### Step 5 — Verify Detection and Conclude

The blue team traces `WS-01 → JUMP-01 → APP-01` using account info and the agreed time window, then verifies sources in raw logs. Cross-check:

- Is the logon event on JUMP-01 genuine, and can RDP be distinguished from SMB/WinRM?
- Does the session on APP-01 show JUMP-01 as source and match the `hostname` / `whoami` actions?
- Do firewall logs explicitly record the WS-01 → APP-01 flow being denied?
- Did EDR/SIEM raise alerts, how long did it take, and was context sufficient for triage?
- Were there signs of scope drift or operational impact? If so, halt and coordinate handling.

At completion, log off/close sessions, remove temporary configs per the approved checklist, and store test evidence in a restricted-access repository.

## 7. Telemetry Collection and Event Correlation

| Location | Typical Signals | Interpretation Limits |
|---|---|---|
| Target Windows Security | Event ID `4624` (logon success), `4625` (failure); Logon Type `10` common for RDP, Type `3` for network access | Logon type and source fields vary by method, OS, and config |
| Source Windows Security | `4648` when logging on with explicit credentials; `4688` if process creation audit enabled | Not every session generates 4648; command-line capture needs dedicated policy |
| Domain Controller | `4768`/`4769` for Kerberos ticket requests when audited | May not appear on every connection due to caching or auth method |
| File share service | `5140`/`5145` if detailed share audit enabled | An SMB connection does not prove remote execution |
| PowerShell/WinRM | Operational logs; `4103`/`4104` if module/script block logging enabled | Absence of script block logs does not prove no execution occurred |
| Endpoint/EDR | Process creation, parent-child lineage, logons, network connections; Sysmon `1`/`3` if configured | Depends on agent, configuration, and retention |
| Network/firewall/NDR | Source/destination/port flows, allow/deny, handshakes, anomalous traffic | Encrypted payloads rarely reveal identity or command text |
| Linux SSH (if lab extended) | `journalctl`, `/var/log/auth.log`, or `/var/log/secure` depending on distro | Log paths and detail fields vary across OSes |
| Cloud/IdP (if lab extended) | Sign-in audits, role assumption, API activity, device/access conditions | Control-plane events do not automatically equal host-level control sessions |

In Windows, **Logon ID** correlates events on the **same host** and is not a global session ID. Chain events across hosts using combinations of timestamps, identities, source IPs/hostnames, destination hosts, protocols, process traces, and session metadata where available. Watch for NAT, shared accounts, and reused hostnames that weaken attribution certainty.

### Normalized Log Example (Synthetic Data)

~~~json
[
  {
    "time_utc": "2026-11-28T03:10:00Z",
    "source_host": "WS-01",
    "destination_host": "JUMP-01",
    "identity": "LAB\\rt.operator",
    "protocol": "RDP",
    "result": "success",
    "evidence": ["Windows 4624/type 10", "RDP session audit"]
  },
  {
    "time_utc": "2026-11-28T03:15:00Z",
    "source_host": "JUMP-01",
    "destination_host": "APP-01",
    "identity": "LAB\\rt.operator",
    "protocol": "WinRM",
    "result": "success",
    "evidence": ["Windows 4624/type 3", "WinRM operational", "EDR process telemetry"]
  }
]
~~~

These are **illustrative post-normalization events**, not raw Windows Event Log structures. Analysts reviewing them can hypothesize a two-hop chain belonging to the same activity because the prior destination becomes the next source and identity/timing align. Confirm by opening raw records, checking session states, and verifying maintenance schedules.

### Detection Query Idea

The KQL snippet below is a **logic template** for a SIEM-normalized `AuthEvents` table; table and field names must be mapped to the actual schema before running:

~~~kusto
AuthEvents
| where Timestamp > ago(24h)
| where Result == "Success"
| where Protocol in ("RDP", "WinRM", "SSH", "SMB")
| where SourceZone == "user" and DestinationZone == "server"
| where ApprovedRoute == false
| project Timestamp, Identity, SourceHost, DestinationHost, Protocol, SourceZone, DestinationZone
~~~

This query detects unauthorized direct logins from the **workstation zone** to the **server zone**. It **does not directly detect the two-hop chain via a jump host**. To test multi-hop chains, add a correlation rule joining two events within an appropriate window:

1. Event A: account `u` successfully logs in from `WS-01` to `JUMP-01`.
2. Event B: the same `u` (or corresponding permitted scenario identity) logs in from `JUMP-01` to `APP-01`.
3. `0 < time(B) - time(A) <= 15 minutes`, Event B's source host matches Event A's destination host, and the path falls within monitored scope.
4. Output is a **candidate chain** for investigation; corroborate with live session state, process traces, ticket/credential context, and maintenance schedules.

Do not auto-label every such sequence as an "attack": jump hosts are standard admin paths. Rules must cross-check account roles, maintenance windows, authorized host lists, devices, and baselines. For network logs lacking identity, join authentication sources rather than guessing.

## 8. Which Defense Layers Does Red Teaming Test?

| Defense Layer | Exercise Question | Remediation When Issues Appear |
|---|---|---|
| Network segmentation | Can workstations hit server admin ports directly? | Block unnecessary east-west traffic, default-deny between zones, allow by source/dest/service |
| Firewall/ACL | Are shortcuts blocked with deny evidence? | Audit overly broad rules, restrict by minimal subnet/host, verify logging |
| Identity and least privilege | Which accounts can traverse from jump host to server? | Dedicated permission groups, separated admin accounts, curb shared local admins |
| MFA/conditional access | Do RDP, VPN, jump hosts, or privileged paths enforce proper checks? | Add controls based on identity, device, access location, risk |
| Endpoint hardening | Are admin services and remote tools restricted by role? | Disable unused services; govern WinRM/SSH/RDP by policy; expand EDR coverage |
| Monitoring & response | Can the SOC link multi-host sessions into a chain? | Normalize schemas, sync clocks, add correlation rules, update investigation playbooks |
| DNS and asset management | Are target hostnames accurately identified and rogue hosts spotted? | Improve asset inventory reliability, DNS logs, host naming and asset controls |
| Cloud/hybrid | Do role privileges or remote admin allow unintended cross-zone traversal? | Audit trust policies, IAM permissions, audit trails, and management-plane entry points |

Using a VPN or jump host **does not automatically make everything originating from it trustworthy**. Outbound sessions from admin entry points must still be constrained by identity, destination host, purpose, and time, while remaining traceable.

## 9. Evidence-Based Result Evaluation

Create one record for **each access edge**. Example:

| Test | Expected | Hypothetical Result | Evidence | Verdict |
|---|---|---|---|---|
| WS-01 → JUMP-01/RDP | Permitted for lab account | RDP succeeded | 4624 type 10 and session audit on JUMP-01 | PASS |
| JUMP-01 → APP-01/WinRM | Permitted for lab account | `hostname`, `whoami` returned from APP-01 | 4624 type 3, WinRM, and EDR on APP-01 | PASS |
| WS-01 → APP-01/5986 | Blocked | No TCP connection | `Test-NetConnection` + firewall deny | PASS |
| SOC observes two-hop chain | Correlates same identity and path | Detected only one step | SIEM records and investigation queries | GAP |

"PASS" here evaluates **against each test's expectation**, without claiming the entire architecture is secure. "GAP" indicates a monitoring or protection deficiency to schedule for remediation.

Useful metrics:

- **Path coverage:** verified edges in list / total planned edges; separate `NOT_TESTED` from `FAILED`.
- **Control effectiveness:** allow/deny checks matching expectation / total executed checks.
- **Telemetry coverage:** percentage of steps with logs containing source, destination, identity, time, protocol, and outcome.
- **Detection latency:** first alert time minus recorded behavior time; report timezone and clock skew.
- **Investigation quality:** whether the SOC accurately reconstructed the chain and distinguished admin work from anomalous behavior.

When logs are missing, state specifically "failed to collect 4624 on APP-01" alongside audit settings at test time. Never treat missing data as proof the event did not occur.

## 10. Analysis Case Study

**Scenario:** a company separates workstation VLANs, the management zone, and the application zone. Firewalls block workstations from WinRM directly to applications, yet allow operators via a jump host. During the exercise:

1. An operator uses a lab account to RDP from WS-01 to JUMP-01 at 10:10.
2. At 10:15, the same account runs a read-only info command on APP-01 over WinRM HTTPS.
3. The SIEM alerts on the RDP logon, yet fails to link the subsequent WinRM session.
4. Direct connectivity test WS-01 → APP-01/5986 fails and the firewall logs a deny.

**Analysis:** segmentation blocked the shortcut per policy, yet correlation between the jump-host logon and follow-on administrative activity is lacking. Seeing an isolated RDP event fails to meet the goal of detecting lateral movement chains. Jump-host sessions/identities must be linked to activity on APP-01, supplemented by endpoint telemetry and tuned detection rules along admin paths.

**Recommended remediation:** ensure logon auditing is collected from APP-01, standardize IP/host mapping between EDR and SIEM, build a source–destination–identity sequence correlation rule, and re-run the exact exercise scenario after tuning. If an account holds privileges exceeding its role, fix actual permissions before tuning alerts.

## 11. Common Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Treating an open port as successful lateral movement | Misjudges access capability | Separate TCP checks, authentication, and target session/execution |
| Inspecting logs only on the starting host | Loses visibility of next hops | Collect logs across source, target, identity, and network |
| Using one shared admin account across all hosts | Cannot tell which user/session acted | Provision test accounts with distinct identities and clear rights |
| Editing ACLs or enabling services mid-exercise | Unclear which config results reflect | Lock baseline; record all changes with rollback |
| Unsynchronized clocks | Misaligned or broken event chains | Enable NTP, log UTC, measure drift |
| Treating all remote admin tools as malicious | Alert floods, missed context | Prioritize trust relationships, anomalies, privileges, and follow-on actions |
| Stopping at "alert fired" | Fails to test response capability | Measure detection time, evidence completeness, and SOC decisions |
| Testing live against out-of-scope systems | Causes real disruption and voids controlled exercise value | Use allowlists, isolated labs, and stop conditions |

## 12. Post-Exercise Report Template

A concise report can follow this structure:

~~~text
Exercise ID: RT-005
Objective: Simulate WS-01 -> JUMP-01 -> APP-01 and test shortcut path
Scope: WS-01, JUMP-01, APP-01; exclude DC-01 and production machines
Identity: Dedicated lab account (do not record password)
Window (UTC): [start] - [end]

Step 1: WS-01 -> JUMP-01 | RDP | PASS/FAIL/NOT_TESTED
Evidence: [event ID, host, UTC timestamp, log location]
Step 2: JUMP-01 -> APP-01 | WinRM HTTPS | PASS/FAIL/NOT_TESTED
Evidence: [session, benign command, endpoint/identity/network log]
Negative path: WS-01 -> APP-01 | expected DENY | PASS/FAIL/NOT_TESTED
Evidence: [firewall rule and log, TCP test]

Detected by SOC: [yes/no; detection latency]
Observed gaps: [missing logs, overly broad ACL, uncorrelated rules...]
Impact: [none / describe if any]
Cleanup: [logged off, closed sessions, reverted changes]
Retest owner/date: [assignee, retest schedule]
~~~

Reports should attach the minimum necessary evidence, stripped of secrets and sensitive data. Conclusions regarding privilege flaws or detection capability must rest on raw logs and configurations at test time.

## 13. Self-Check Questions

1. Why is `Test-NetConnection` returning `True` insufficient to confirm lateral movement?
2. What conditions make a legitimate WinRM session worth investigating?
3. When WS-01 cannot reach APP-01 yet JUMP-01 can, what extra evidence proves segmentation works properly?
4. Why does joining events solely by username without host, session, and timestamp lead to wrong conclusions?
5. If the SIEM collects logs only from JUMP-01, which source would you add first to reconstruct the APP-01 hop?

**Answer guidance:** (1) TCP reflects only connectivity; authentication and target-host evidence are required. (2) Source, identity, time, privilege, or destination differing from baseline/policy. (3) Firewall rules, deny logs, DNS/service availability, and target logs. (4) An account may be used concurrently across hosts, while session IDs are usually local. (5) Prioritize Security/WinRM/EDR on APP-01, then correlate with identity and firewall logs.

## 14. Practical Takeaways

Lateral movement is fundamentally about **trust relationships across identities, systems, and networks**. A strong simulation proves each step in the path, confirms blocked shortcuts, checks whether the SOC sees the entire chain, and translates findings into concrete changes in permissions, segmentation, hardening, and telemetry. Effective defense comes from pruning unnecessary access paths and raising detection quality—not merely blocking a single protocol.
