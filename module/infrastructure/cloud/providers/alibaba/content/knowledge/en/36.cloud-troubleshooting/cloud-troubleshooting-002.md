# ECS Unreachable: Routing, Security Groups, and OS Services

## 1. Scenario and Lesson Objectives

In the **CLOUD_PROVIDERS_ALIBABA** module, learners deploy and operate applications on Alibaba Cloud, spanning RAM accounts, VPC, ECS, OSS, and databases through containers, serverless, events, monitoring, security, and cost. In the **Troubleshooting** chapter, the "ECS unreachable" error occurs frequently and never has a single fixed cause.

For example, an **Elastic Compute Service (ECS)** instance runs Spring Boot on Linux. This morning, a developer tries to SSH to the machine via its public IP and gets `Connection timed out`. At the same time, HTTP traffic through ALB may still work normally. Another case: a Windows ECS returns `Connection refused` on TCP 3389 even though the Security Group allows it. Rushing to open all ports or restart the instance immediately can leave the **actual fault unfixed** while introducing security risks and data loss.

**Principle:** reaching an ECS requires multiple layers to work simultaneously:

1. Correct **instance, region, VPC, vSwitch, ENI, and target IP/DNS/port**.
2. **Bidirectional routing** to the target, including public IP/EIP, NAT Gateway, or VPC/VPN/CEN connectivity as appropriate.
3. **Network ACL** (if attached to the vSwitch) permits both request and response traffic.
4. **Security Group** attached to the right ECS/ENI permits traffic by protocol, source, and destination port.
5. **Operating system firewall** is not blocking the traffic.
6. **Service** (SSH/RDP/web server) is actually listening on the right IP/port.
7. **Authentication/authorization and OS state** permit session establishment after TCP connects.

After this lesson, learners can:

- Turn `timeout`, `refused`, `permission denied`, DNS errors, and TLS errors into testable hypotheses.
- Trace and inspect the path from **laptop/VPN/bastion** to the **public IP/EIP or private IP** of an ECS.
- Distinguish **public vs private access**, **SNAT vs DNAT**, stateful SG vs stateless NACL, and OS firewalls.
- Use **ECS Self-service Diagnostics, Network Connectivity Diagnostics, NIS Reachability Analyzer, Workbench, Session Manager, VNC, and Cloud Assistant** within their exact boundaries.
- Diagnose Linux `sshd`, `firewalld`/`ufw`/`nftables`, disk/CPU pressure; and Windows `TermService`, RDP ports, and Windows Defender Firewall.
- Write a runbook following **measure first, change as little as possible, verify from the right source, rollback, and audit**.
- Practice SSH/RDP/HTTP connectivity failure scenarios on a test ECS without **exposing management ports to the entire Internet**.

Examples in this lesson use Linux and Windows Server, VPC, ECS, EIP, NAT Gateway, ALB, RAM, and CloudMonitor. Menu/API names, Workbench/VNC availability, and networking features depend on region, edition/OS/instance type; verify against current documentation before acting in production.

## 2. Layering Connectivity: Where Does "Unreachable" Fail?

### 2.1. Path of a TCP Connection

```mermaid
flowchart LR
    C["Client laptop / VPN / bastion<br/>source IP:port"] --> N["Internet / private WAN<br/>routing + DNS"]
    N --> P["EIP / ECS public IP<br/>or NAT DNAT / VPN / CEN"]
    P --> R["VPC route + vSwitch<br/>ENI network path"]
    R --> A["vSwitch Network ACL<br/>stateless filter"]
    A --> S["ECS Security Group<br/>stateful filter"]
    S --> F["Linux / Windows firewall"]
    F --> L["TCP listener<br/>sshd / TermService / app"]
    L --> H["SSH/RDP/HTTP<br/>authentication + application"]
```

This is a **diagnostic model**, not the exact internal packet-processing order of every gateway type. Public IPs can be mapped by cloud infrastructure, and individual paths may not traverse every component. However, if any required layer drops the packet, the end-to-end connection fails.

**Always identify the 5-tuple**: `source IP, source port, destination IP, destination port, protocol`. When NAT is present, the source/destination address seen at the ECS may differ from what the user imagines; do not copy a CIDR into an SG or ACL before confirming **which source address that layer actually observes**.

### 2.2. Distinguishing Three Common Problems

| Problem | Example | Layers to Check First |
| --- | --- | --- |
| **SSH/RDP administration** | Laptop → Linux ECS TCP 22 or Windows ECS TCP 3389 | IP/public access, SG/NACL, OS firewall, daemon, authentication. |
| **Accessing an app on ECS** | Browser → HTTPS 443 via ALB → backend 8080 | DNS/TLS, ALB listener/server group/health, backend SG, app listener. |
| **ECS outbound calls** | ECS → package repository, OSS public endpoint, or partner API | DNS, default route/IPv4 gateway when used, SNAT/EIP, SG egress, inbound/outbound NACL. |

Do not apply one fix to all three. For instance, **adding inbound TCP/22** will not fix an ECS unable to reach a package repository; **adding SNAT** does not automatically enable inbound SSH from the Internet to a private ECS.

## 3. Diagnose from Symptoms, Not from a Single Ping

| Message/Symptom | Approximate Explanation | Meaningful Check |
| --- | --- | --- |
| `Connection timed out` | TCP SYN received no reply within deadline; may be dropped by route/ACL/SG/host firewall or host/link down | Public/private path, source CIDR, SG/NACL, TCP probe, listener via VNC. |
| `Connection refused` | Path to host may work, but no listener exists or host/firewall actively sends TCP RST; middlebox reject is also possible | `ss -lntp`/`Get-NetTCPConnection`, OS firewall REJECT, verify exact port. |
| `No route to host` / `Network is unreachable` | Route/gateway/local network cannot reach destination or ICMP unreachable received | `ip route`/VPN route/route table, gateway, source network. |
| `Permission denied (publickey)` | SSH transport reached the server, but **authentication was rejected** | Username, key mapping, authorized_keys/permissions, `sshd_config`, auth logs. |
| `Connection reset by peer` | TCP established then closed/reset, or reset by service/agent/policy | Server logs, sshd/TermService, rate limits, connection counts, and middleboxes. |
| RDP prompts for credentials then fails | TCP/RDP reachable; user rights, password, NLA, account lockout, or license/session | Event Viewer, local security policy, exact user/domain/time. |
| `Name or service not known` / DNS timeout | Client cannot resolve hostname; does not prove ECS or SSH is broken | `nslookup`/`Resolve-DnsName`, private DNS/VPC route, TTL/stale IP. |
| HTTP 502/503 from ALB | Listener may work, but backend health/upstream is failing | ALB server group, health check, backend TCP port/service logs. |
| TLS certificate or HTTP 401/403 | TCP/HTTP path may work; TLS, app auth/ACL/WAF is the issue | `curl -v`, hostname/SNI, cert chain, application/edge logs. |
| `ping` fails yet SSH succeeds | ICMP is filtered or lacks an ICMP rule | Test the real TCP port instead of relying solely on ping. |
| `ping` succeeds yet SSH times out | ICMP differs from TCP; TCP/22 may be blocked or lack a listener | `nc -vz ... 22` / `Test-NetConnection -Port 22`. |

**Timeout alone does not prove SG is wrong.** Refused does not 100% prove `sshd` stopped either. Combine TCP tests from the **failing source**, diagnostics output, OS listeners, and logs before making changes.

### 3.1. Gather Information Before Touching Configs

Record a minimal investigation ticket:

```yaml
incident:
  affectedService: "orders-admin-ecs"
  environment: "staging"
  ecsInstanceId: "i-example-placeholder"
  region: "ap-southeast-1"
  vpcId: "vpc-example"
  vSwitchId: "vsw-example"
  eniId: "eni-example"
  accessType: "ssh"       # ssh | rdp | https | private-tcp
  clientNetwork: "office-vpn"
  clientPublicIp: "203.0.113.10"  # TEST-NET example, not a real admin IP
  targetAddress: "10.20.1.25"
  targetPort: 22
  startedAtUTC: "2026-11-29T10:00:00Z"
  symptom: "TCP connection timed out"
  lastKnownGood: "2026-11-29T09:30:00Z"
  recentChanges: ["SG rule update CHG-EXAMPLE"]
  owner: "platform-ops"
```

The IDs and addresses above are **examples only**; `203.0.113.0/24` belongs to documentation-reserved IP space. Never attach **private keys, passwords, session cookies, SecurityTokens, kubeconfigs, or personal data** to tickets. Include request IDs or trace IDs in logs/metrics within authorized permissions.

### 3.2. When Production Is Impacted

Assess impact right away: **one admin failing to SSH** differs from **the entire public API failing to serve**. If ALB still returns 200 from remaining replicas, you can investigate one ECS in a maintenance window; if data or availability is being lost, activate the incident commander, notifications, and emergency runbook. Avoid rebooting, overhauling SGs wholesale, or opening `0.0.0.0/0` "for speed" before determining blast radius.

## 4. First Step: Verify the Exact ECS Instance Is Running

In **ECS console → Instances**, select the exact **region, resource group, and instance ID**:

1. Check lifecycle state: `Running`, `Starting`, `Stopping`, `Stopped`; a Stopped instance cannot serve SSH/RDP.
2. Check **Health Status**/system status, CPU/memory/disk I/O, and maintenance events as visible.
3. Verify VPC/vSwitch, primary/secondary ENIs, private IP, public IPv4, EIP association, and actual billing/network state.
4. Confirm whether the OS/image is Linux or Windows, the username, and the **configured port**—do not assume every Linux host uses 22 or Windows uses 3389.
5. Cross-check the hostname's DNS A/AAAA record against the target IP; after EIP changes, ECS recreation, failover, or TTL delays, old addresses may be stale.
6. Check recent changes to **SG, NACL, routes, VPN, Cloud Firewall, sshd_config, RDP/Windows Firewall, image/kernel, and resource pressure**.

If CPU/RAM/disk I/O is saturated, SSH can **time out or hang during login** even when SG/routes have not changed. If the root filesystem is full, audit/auth/PAM files may fail to write; never disable authentication to "fix" it. Alibaba Cloud provides dedicated guidance on hung instances from memory pressure, swap, and full disks in the [ECS Connection FAQ](https://www.alibabacloud.com/help/en/ecs/instance-connection-faq).

### 4.1. Using Out-of-Band Access When Network/Daemons Fail

| Tool | Needs Public IP? | Works When SSH/RDP Listener Fails? | Conditions and Limitations |
| --- | --- | --- | --- |
| **Workbench SSH/RDP** | Not necessarily | Usually **no** if still using SSH/RDP transport; password-free has its own mechanism | Requires RAM permissions and Workbench prerequisites; some scenarios require Workbench egress allowlisting. |
| **Session Manager** | No | Possibly, when agent/management channel qualifies | Requires agent, configuration, and IAM; do not assume support for every OS/instance. |
| **Cloud Assistant** | No SSH/RDP needed | Can run non-interactive commands via agent | ECS Running, healthy Cloud Assistant Agent, RAM permissions; fails if agent/OS/management network fails. |
| **VNC console** | No | **Yes**, console access when guest network/sshd/RDP fails | Requires ECS console/RAM access and OS login credentials; not supported on all instances, unusable when Stopped. |

2026 documentation highlights **VNC** as the recovery path when SSH/RDP fails, while noting instance and lifecycle limitations ([VNC](https://www.alibabacloud.com/help/en/ecs/user-guide/log-on-to-an-instance-by-using-vnc), [Connection methods](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-instance)). **Cloud Assistant** can send Shell/PowerShell commands from the console without SSH/RDP, but **will not work if Cloud Assistant Agent is not running or the instance is not Running** ([Cloud Assistant](https://www.alibabacloud.com/help/en/ecs/user-guide/send-remote-commands)).

**Distinction:** successful VNC access proves **the console/OS is still interactive**, not that public routing or the SSH port is open. VNC is for **observing and fixing the broken service**, not a permanent substitute for properly scoped SSH/RDP.

## 5. Run TCP Tests from the Actual Access Source

**Testing from the real client** matters: a Security Group or firewall may permit only the VPN/office IP, while the tester dropped off VPN or got a new public IP from ISP/NAT. Testing from an ECS in the same VPC yields **different** results from testing over the Internet.

### 5.1. Linux/macOS Client

```bash
# From CLIENT MACHINE, replace IP/port with an authorized target:
nc -vz -w 3 203.0.113.20 22

# Verbose SSH: find which step stalls (TCP, key exchange, or authentication):
ssh -vvv -o ConnectTimeout=5 -p 22 ops@203.0.113.20

# Test HTTPS connectivity and TLS/HTTP on the application port:
curl -v --connect-timeout 5 --max-time 12 \
  https://app.example.invalid/health

# When using a hostname:
nslookup app.example.invalid
```

The IPs and domains above are **TEST-NET/example placeholders**; do not target real systems. `ssh -vvv` can print sensitive metadata about usernames, paths, key fingerprints, and hosts; **redact logs before sharing**. Never expose private keys, passwords, or authentication headers in `curl -v` output. Never use `curl -k` to skip TLS verification.

### 5.2. Windows PowerShell Client

```powershell
# Run on a Windows client/Windows admin bastion:
Test-NetConnection -ComputerName 203.0.113.20 -Port 3389 -InformationLevel Detailed
Resolve-DnsName app.example.invalid
tracert 203.0.113.20

# Verify you are on the expected Internet/VPN source before editing SG.
# Actual public IP may differ from adapter IP due to office SNAT.
Get-NetIPConfiguration
```

`TcpTestSucceeded=True` proves **a TCP connection to the target port was established from that source**; it does not prove RDP username/password validity, TLS cert trust, or normal app behavior.

### 5.3. Vantage Point Comparison Table

| Source A: Laptop on Internet | Source B: Bastion in VPC | Source C: VNC OS Console | Hypothesis |
| --- | --- | --- | --- |
| TCP timeout | TCP OK to private IP | Listener OK | Public path/EIP/DNAT/SG source CIDR/ACL/source-based firewall. |
| TCP timeout | TCP timeout | Listener OK | SG/VPC route/vSwitch ACL across both sources or host firewall rejecting remote traffic. |
| TCP refused | TCP refused | No listener | Service stopped or wrong binding/port. |
| TCP OK, SSH key denied | TCP OK, SSH key denied | `sshd` Running | Authentication, user/key/PAM, not routing. |
| DNS failure | TCP to IP OK | Listener OK | DNS/client resolver/record/TTL. |
| SSH slow/hung | SSH slow/hung | CPU/memory/disk 100% | Host resource pressure, PAM/DNS lookup, disk full. |

Note that connecting to a **public IP from an ECS in the same VPC** may take a different hairpin/NAT path than private IP access; do not rely solely on that test to judge internal connectivity. Pick the **private destination** when testing VPC-only access.

## 6. VPC Routing: Forward Path and Return Path

Alibaba Cloud **Virtual Private Cloud (VPC)** is a logically isolated network consisting of one or more **vSwitches** per zone. An ECS attaches an **elastic network interface (ENI)** with a private IP in a vSwitch; paths depend on CIDRs, route tables, cross-VPC/on-premises links, and public gateways when present.

### 6.1. Do Not Confuse the Three Address Types

| Address | Function | Suitable Connectivity |
| --- | --- | --- |
| **ECS Private IPv4** | IP of the ENI inside the VPC, e.g., `10.20.1.25` | Other hosts in the same VPC, or VPC peering/CEN/VPN/Express Connect with matching routes and policies. |
| **ECS Public IPv4** | Public address assigned to ECS per purchase/bandwidth config | Public access to ports permitted by cloud and OS rules. |
| **Elastic IP Address (EIP)** | Public IP attachable to ECS or gateways depending on usage | Public access, portable during failover, independent lifecycle/billing. |

**Private IPs are not routable on the public Internet.** A host with only `10.x.x.x` needs **VPN/bastion/private connectivity** for inbound administration, or **DNAT/ALB** to intentionally expose a service. Do not confuse an EIP attached to a **NAT Gateway** with an EIP attached **directly to an ECS**.

### 6.2. Do You Actually Need to Add a `0.0.0.0/0` Route?

Never apply a blanket rule "ECS cannot SSH → add default route 0.0.0.0/0". First determine the **traffic path**:

- **Same VPC:** vSwitch/VPC already has routes for internal CIDRs under the VPC model; check subnet, ENI/IP, and SG/NACL/host firewall.
- **Different VPC (same or different region):** requires VPC peering, **Cloud Enterprise Network (CEN)/Transit Router**, VPN, or Express Connect with properly advertised/imported routes; check for **non-overlapping CIDRs** and return paths.
- **From on-premises via VPN:** check VPN tunnels, BGP/static routes, firewalls on both ends, NAT, and the laptop's post-VPN CIDR.
- **From Internet to ECS public IP/EIP:** check public IP binding, bandwidth, and Internet access mode; with **IPv4 Gateway mode**, the vSwitch route table may require a default route pointing to the **IPv4 Gateway**.
- **Private ECS outbound to Internet:** typically uses **NAT Gateway + SNAT** or appropriate EIP/public connectivity; verify routes, SNAT entries, IPs, and outbound policies.

Per the [Alibaba Cloud VPC FAQ](https://www.alibabacloud.com/help/en/vpc/frequently-asked-questions), in a VPC with **IPv4 Gateway enabled**, an ECS with an EIP failing outbound Internet access can be caused by the **vSwitch route table missing a `0.0.0.0/0` default route to the IPv4 Gateway**. This is a **conditional scenario**, not proof that every VPC lacks a default route.

### 6.3. Analyzing Forward and Return Paths

```mermaid
flowchart LR
    A["Office laptop<br/>203.0.113.10"] --> B["VPN Gateway"]
    B --> C["Private network / CEN / TR"]
    C --> D["VPC vSwitch<br/>10.20.1.0/24"]
    D --> E["ECS 10.20.1.25:22"]
    E -. "Response to laptop CIDR" .-> D
    D -. "VPC return route" .-> C
    C -. "VPN / on-prem route" .-> B
    B -. "Return traffic" .-> A
```

This example illustrates **asymmetric routing**. When the client uses a private IP behind VPN, the inbound Security Group must allow the **actual source CIDR** seen by the ECS, not necessarily the laptop's pre-NAT public IP. If requests reach the ECS yet the **return path** is blocked by routes/ACL/firewall, the client still sees a timeout.

### 6.4. Console Verification Steps

1. ECS → Instances → instance → **Network and Security**: VPC ID, vSwitch ID, ENI(s), IPs, security groups.
2. VPC → vSwitches → select vSwitch → **route table association**; verify routes for the **response destination**.
3. If crossing CEN/TR/VPN, verify routes from **source to ECS**, routes from **ECS back to source**, attachment/tunnel health, and on-prem policies.
4. If public/EIP, check EIP binding, related NAT/IPv4 gateway, EIP/bandwidth status, and Cloud Firewall if enabled.
5. From the OS console, compare `ip route get <client-ip>` on Linux or `Get-NetRoute`/`route print` on Windows against the topology; never manually alter default gateways without checking DHCP/VPC design.

Never add overlapping or overly broad CIDR routes casually: that can alter routing for the **entire vSwitch**, impacting RDS, OSS endpoints, Cloud Assistant, or other applications.

## 7. NAT, EIP, ALB, and Bastion: Choosing the Right Inbound Path

### 7.1. SNAT Does Not Open Inbound SSH

```mermaid
flowchart TB
    P["Private ECS<br/>10.20.1.25"] -->|"Outbound request"| S["NAT Gateway SNAT"]
    S -->|"EIP public source"| I["Internet API"]
    B["Admin from Internet"] -. "Inbound SSH without DNAT: no mapping" .-> S
    B -->|"Explicit public TCP port"| D["NAT Gateway DNAT<br/>mapping to 10.20.1.25:22"]
    D --> P
```

- **SNAT:** allows private hosts to **initiate outbound Internet connections** via the NAT Gateway's EIP. It **does not automatically allow** external users to initiate SSH/RDP to a private ECS.
- **DNAT:** maps a **public EIP:port** on the NAT Gateway to a **private IP:port** on the ECS; requires the rule, matching IP/port, and matching SG/ACL/OS permissions.
- **Direct ECS EIP:** public traffic goes to the ECS per SG/NACL/OS policy, **without** gateway DNAT.
- **ALB:** designed for HTTP/HTTPS with listeners, server groups, and health checks; **not a standard mechanism for forwarding SSH 22/RDP 3389**. For other L4 TCP services, evaluate NLB or an approved design.
- **VPN/bastion/Session Manager:** preferred for administrative access to private ECS instances; avoids exposing 22/3389 to the public Internet.

NAT Gateway documentation distinguishes **an EIP bound directly to an ECS** from **an EIP bound to a NAT Gateway for DNAT**, and notes that SNAT is a separate configuration for outbound traffic ([NAT Gateway FAQ](https://www.alibabacloud.com/help/en/nat-gateway/support/nat-gateway-faq)).

### 7.2. Example of "Right EIP, Wrong Destination"

Suppose an admin connects to `203.0.113.20:2222` while NAT DNAT maps:

```text
NAT Gateway EIP:2222/TCP  →  ECS 10.20.1.25:22/TCP
```

In this case:

1. The client must use **public port 2222**.
2. Network ACL/SG/OS firewall must be checked **along the actual path and respective destination port**; do not assume an allow rule for 2222 on the host suffices for an SSH listener on 22.
3. If the mapping points to an ECS whose private IP changed or that was recreated, update the DNAT entry accordingly.
4. If **Cloud Firewall** or gateway-level controls exist, check policy at that layer as well.
5. Verify from a genuine **external source**. Testing from the ECS itself toward the NAT EIP may not reflect the real inbound path.

Do not create public DNAT for SSH if your organization already provides VPN/Session Manager: that needlessly increases attack surface. If unavoidable, enforce IP allowlists, strong auth, logging, and time-bounded changes.

## 8. Security Group: The Stateful Layer Attached to ECS/ENI

A **Security Group (SG)** is a virtual firewall controlling inbound/outbound traffic for ECS. In a VPC, it applies to ENIs/instances, and **multiple SGs** may be associated; do not inspect a single SG, see an allow rule, and assume everything is permitted.

### 8.1. How Security Groups Differ from Network ACLs

| Property | Security Group | Network ACL |
| --- | --- | --- |
| Scope | ECS/ENIs and groups | vSwitch/ENIs in the attached vSwitch |
| Stateful | **Yes**: responses to valid inbound sessions are automatically allowed | **No**: requests and responses must be allowed separately |
| Rule evaluation | Priority, allow/deny, SG type, and default policy | Lowest priority number first, **first matching rule** |
| Traffic direction | Inbound/Outbound | Inbound/Outbound |
| Purpose | Instance/instance-group access control | Broad subnet-level policy, defense in depth |
| Common pitfalls | Wrong source CIDR, port, rule priority, SG attached to wrong ENI | Omitting ephemeral return ports, high-priority deny, attached to wrong vSwitch |

According to ECS **Security Group Rules** documentation (updated 2026-10-12), **stateful** SGs permit return traffic for an allowed session; changing SG associations can affect active sessions and requires a change process ([ECS Security Group Rules](https://www.alibabacloud.com/help/en/ecs/user-guide/security-group-rules)). Alibaba Cloud documents Network ACLs as **stateless** ([VPC Access Control](https://www.alibabacloud.com/help/en/vpc/access-control)).

### 8.2. A **Minimal** Allow Rule Example

Suppose the **actual admin source** is a fixed office address `203.0.113.10` and the Linux ECS uses TCP 22:

| Direction | Policy | Protocol | Port (destination) | Source | Explanation |
| --- | --- | --- | --- | --- | --- |
| Inbound | Allow | TCP | 22/22 | `203.0.113.10/32` | Only this admin IP can access SSH. |
| Inbound | Allow | TCP | 443/443 | As needed, usually at ALB rather than public ECS | Only if ECS actually serves public HTTPS. |
| Outbound | Per policy | As needed | Actual destination | Per architecture | For connections **initiated** by ECS outward; no extra outbound rule needed for SSH responses with stateful SG. |

**Never add `0.0.0.0/0` for TCP 22 or 3389** just to prove connectivity works. If traffic goes through VPN/NAT, `203.0.113.10/32` is only an example—replace it with the source the SG actually sees. For Workbench, the service may use **Workbench source CIDRs** varying by region and connection method; check the allowlist/notice in current Workbench documentation rather than hardcoding a range from an old article ([Workbench SSH Troubleshooting](https://www.alibabacloud.com/help/en/ecs/ssh-connection-issues-to-linux-instances-through-workbench)).

### 8.3. Step-by-Step SG Checks

1. **Wrong region/account/SG:** console is viewing another region or an unrelated ENI's SG.
2. **SG not attached properly:** instance has primary and secondary ENIs, and traffic arrives at the other ENI. Check SG associations.
3. **Wrong direction:** external SSH/RDP coming in is **inbound**; service calling an external API is **outbound**.
4. **Wrong protocol/port:** default SSH TCP 22, RDP TCP 3389; may be customized or behind a different DNAT public port.
5. **Wrong source:** ISP IP changed, VPN disconnected, proxy/bastion uses private source IP, or NAT/Cloud Firewall alters source.
6. **Deny/priority rules:** an explicit **deny** has higher priority than allow, or combining multiple SGs yields unexpected results.
7. **SG type:** basic vs advanced/enterprise SGs have different intra-group/default isolation behaviors; do not assume instances in the same SG always communicate freely.
8. **IPv4/IPv6 mismatch:** hostname returns AAAA while only IPv4 rules exist, and client prefers IPv6.
9. **Cloud Firewall or ACL:** an SG allow does not guarantee packets pass other layers.

Alibaba Cloud provides **ECS Diagnostics → Security Group Rule Diagnosis** for common ports (22, 3389, 80, 443, 8080, ICMP) and custom source IP/ports. Use its output to locate rules, while still running a real TCP test from the client ([Check Security Group Rules](https://www.alibabacloud.com/help/en/ecs/user-guide/safety-set-of-rules-to-detect)).

### 8.4. Do Not Assume "Default SG Allows Everything"

Basic SGs and Advanced/Enterprise SGs have different **implicit default rules**, especially for outbound and intra-group member traffic; permissions can also be altered by custom rules or explicit denies. When troubleshooting, open the actual **effective inbound/outbound rule set** for the specific SG type in the console rather than applying one default mental template across accounts. Reply traffic belonging to an **already established valid SSH session** is normally permitted automatically by stateful SGs, whereas **new outbound connections initiated by ECS** still require checking egress policy.

### 8.5. Safely Modifying an SG When Locked Out

If an allow rule is genuinely missing:

1. Verify VNC/Cloud Assistant or a backup admin session is still usable.
2. Save a snapshot/export of the config and change ticket; confirm the exact `/32` source or VPN CIDR.
3. **Add** a narrow allow rule for the actual TCP destination port; do not replace all rules.
4. Test from the exact client + port, recording TCP result and timestamp.
5. If ineffective, check ACL/host firewall/listener next—**do not keep widening the CIDR indefinitely**.
6. Remove the test rule or retain the approved formal policy; verify rules afterward and audit via ActionTrail.

**Avoid bulk-modifying an SG shared across all production ECS instances** to fix one host. With multiple SGs, removing old associations can drop active sessions; apply sequential changes with a rollback path as recommended by SG documentation.

## 9. Network ACL: Missing Return Rules Also Cause Timeouts

Network ACLs operate at the **vSwitch layer** and govern ENIs in the attached vSwitch. They are **stateless**: an inbound allow for TCP/22 **does not automatically permit** SSH response packets from ECS back to the client. Rules are evaluated in **ascending priority starting from 1**, taking the **first matching rule**; an explicit deny can silently drop packets.

### 9.1. Why Ephemeral Ports Matter

A client initiates a TCP connection:

```text
Client 203.0.113.10:53124  →  ECS 10.20.1.25:22  [SYN]
ECS 10.20.1.25:22       →  Client 203.0.113.10:53124 [SYN-ACK]
```

The **destination port** of the return packet is **53124**, not 22. Under a strict NACL:

| Direction at ECS vSwitch | Source/Destination per Rule | Protocol, Destination Port | Action |
| --- | --- | --- | --- |
| **Inbound** | Source `203.0.113.10/32` | TCP **22** | Allow |
| **Outbound** | Destination `203.0.113.10/32` | TCP **client ephemeral range**, e.g. `1024–65535` | Allow |

According to Alibaba Cloud Network ACL documentation, **to support diverse clients**, outbound rules for ephemeral ports may use **1024–65535**; individual OSes often use narrower ranges, but NAT/VPN can rewrite source ports. Further narrowing should rely on architecture and packet evidence. Also inspect the NACL/ACL on the **source vSwitch** when two ECS instances communicate across different vSwitches ([VPC Network ACLs](https://www.alibabacloud.com/help/en/vpc/network-acl-overview)).

### 9.2. Details That Commonly Cause Misdiagnosis

- An NACL affects only **ENIs in the attached vSwitch**; it does not automatically apply to every resource type in the VPC.
- Traffic between two ECS instances in the **same vSwitch** has specific NACL enforcement exceptions; do not use same-vSwitch success to conclude cross-vSwitch ACLs are correct.
- A vSwitch associates with **one Network ACL** under the current documentation model.
- **Lower priority numbers are processed first.** A deny at priority 1 blocks an allow at priority 10.
- If an ACL allows the SSH request yet **blocks client ephemeral ports on return**, the client still experiences a timeout.
- IPv4 vs IPv6 ACL policies, source/destination CIDRs, custom DNS, and gateway traffic must be inspected separately.
- If a host cannot reach a service only from one specific vSwitch, **that vSwitch's ACL** is a strong suspect.

[VPC Network ACLs](https://www.alibabacloud.com/help/en/vpc/network-acl-overview) explains rule evaluation, return packets, and default behavior; also check [ECS Network Connectivity Diagnostics](https://www.alibabacloud.com/help/en/ecs/user-guide/diagnostic-items-of-ecs-network-connectivity-diagnostics) to verify coverage along the path. **Never disable an entire production ACL** just to test; update scoped rules with approval, then test both outbound and return paths.

## 10. Linux ECS: SSH Service, IP Binding, and OS Firewall

When routes/SG/NACL look right yet TCP 22 still fails, use **VNC or Cloud Assistant** to inspect inside the OS. Avoid modifying configurations without a console recovery path; one wrong firewall command can lock out active SSH sessions.

### 10.1. Read OS State (Read-Only)

```bash
# Run on Linux ECS via VNC/Cloud Assistant/working SSH:
date -u
uptime
ip -br address
ip route
ip route get 203.0.113.10
ss -lntp
sudo ss -lntp 'sport = :22'

# Service name may be sshd (Alibaba Cloud Linux/RHEL family)
# or ssh (Ubuntu/Debian):
systemctl status sshd --no-pager
systemctl status ssh --no-pager

# Inspect errors and health:
journalctl -u sshd --since "30 minutes ago" --no-pager
journalctl -u ssh --since "30 minutes ago" --no-pager
df -h
df -i
free -m
```

**Interpret output in context:** one of the two `systemctl status` commands returning `Unit not found` is normal if the distro uses the other service name. `ip route get 203.0.113.10` merely checks how the kernel selects the **reply route** to an example address; use the real source IP during investigation. `sshd` might listen on a custom port rather than 22; the general `ss -lntp` command helps spot this.

### 10.2. Inspecting `sshd`

```bash
# Check syntax before editing or restarting sshd:
sudo /usr/sbin/sshd -t

# View basic effective settings, depending on OpenSSH version:
sudo /usr/sbin/sshd -T | grep -E \
  '^(port|listenaddress|passwordauthentication|pubkeyauthentication|permitrootlogin|allowusers|denyusers)'

# Check config file and drop-in directories with appropriate privileges:
sudo grep -nE '^(Port|ListenAddress|PasswordAuthentication|PubkeyAuthentication|PermitRootLogin|AllowUsers|DenyUsers)' \
  /etc/ssh/sshd_config
```

If `sshd -t` reports errors, **do not restart/reload the daemon immediately**. Inspect `/etc/ssh/sshd_config`, include paths, Port/ListenAddress, host key permissions, or port conflicts; back up the file and make one targeted edit. On newer OpenSSH versions, `sshd -T` may require `-C user=...,host=...,addr=...` to evaluate `Match` blocks per connection; do not treat default output as the full policy for all users.

**A classic mistake:** `sshd` listens only on `127.0.0.1:22`. Then `ssh localhost` on the host works while network SSH fails. Configure ListenAddress to an allowed private ENI/IP, test syntax, and reload with a backup console ready; never set ListenAddress to a public IP just because you see it in the ECS console—an EIP/public IPv4 may be cloud-mapped and **not bound on a guest OS interface**.

### 10.3. SSH Key/Authentication Issues Are Not Network Issues

Once the client sees the SSH host key or receives `Permission denied (publickey)`, TCP has reached the daemon; check:

- Image-appropriate username (`ecs-user`, `root`, `ubuntu`, etc., depending on distro/policy) and matching keypair.
- Proper ownership/permissions on `~/.ssh` and `authorized_keys`, and no insecure permissions on the user home directory.
- `PasswordAuthentication`, `PubkeyAuthentication`, `PermitRootLogin`, `AllowUsers/DenyUsers`, PAM, account lockout.
- Time/hostname/DNS reverse lookups and `MaxStartups` if connections stall or drop under high SSH attempt volume.
- Auth logs: `journalctl -u sshd` and `/var/log/secure` (RHEL-like) or `/var/log/auth.log` (Debian-like), depending on distro.

Do not solve `Permission denied` by opening port 22 to the entire Internet, setting `PermitRootLogin yes`, or enabling public password authentication. Use a standard user's SSH key with `sudo`/RAM permissions; reset credentials through an approved console workflow if needed.

### 10.4. Linux Firewalls: Check Multiple Tools, Understand the Backend

```bash
# Read-only status checks; missing tools depend on OS:
sudo firewall-cmd --state
sudo firewall-cmd --list-all
sudo ufw status verbose
sudo nft list ruleset
sudo iptables -S
sudo ip6tables -S

# Check SELinux on RHEL-like systems:
getenforce
```

`firewalld`, `ufw`, `nftables`, and `iptables` can all manipulate the firewall backend; one tool's output **does not necessarily show all rules** (including Docker/Kubernetes chains or agent-created rules). Never flush all tables or disable the firewall; if changes are needed, add an **exact source CIDR + destination port allow** via the active rule manager, verify persistence, and record a rollback.

If SELinux is `Enforcing`, failures binding non-standard ports or permission errors can come from labels/policies; **do not rush to `setenforce 0`**. Inspect AVC audit logs and `semanage port -l` where available, and craft minimal policy updates. Modifying commands require security review.

Per [Alibaba Cloud Linux Firewall Guide](https://www.alibabacloud.com/help/en/ecs/user-guide/enable-or-disable-the-system-firewall-in-a-linux-instance), both Security Groups and the host firewall must allow traffic. **Never fix one layer by globally disabling the other.**

### 10.5. Resource Pressure Causing `sshd` Unresponsiveness

Even when `sshd` is running and SG allows traffic, ECS can fail to spawn new sessions/processes if:

- RAM exhaustion causes swap thrashing, OOM killer activity, or killed services.
- Extreme CPU load/run queue, exhausted process limits, or file descriptor exhaustion.
- Disk **100% full** or inode exhaustion prevents PAM/sshd from writing logs.
- Saturated storage IOPS/throughput, hung NFS/PVC mounts, or read-only filesystems.
- Exceeded SSH connection limits or `MaxStartups`, or fail2ban/security agents blocking the source IP.

Inspect via VNC/Cloud Assistant/CloudMonitor: `top`/`free -m`/`vmstat 1 5`/`df -h`/`df -i`/`iostat -x` (if present) and logs. Before killing processes or rebooting, verify user-facing impact, capture state, and snapshot/back up if possible. If memory/disk pressure hangs the entire OS, Cloud Assistant may also fail; do not treat Agent failure alone as proof of a network outage.

## 11. Windows ECS: RDP 3389, TermService, and Windows Defender Firewall

Windows ECS uses a different access flow from Linux: users connect via **Remote Desktop Protocol (RDP)**, defaulting to TCP **3389**, served by `Remote Desktop Services` (`TermService`), depending on RPC, Windows Firewall, Network Level Authentication (NLA), accounts, and remote logon rights.

**Order of checks:** do not reset passwords or edit the registry while external TCP/3389 still times out at the Security Group. Check credentials/NLA only after the TCP listener is confirmed reachable.

### 11.1. Windows Symptom Table

| Symptom | Investigation Direction |
| --- | --- |
| `Test-NetConnection -Port 3389` times out | Public/private route, SG, NACL, Windows Firewall, or customized port. |
| `TcpTestSucceeded=False` yet VNC connects | `TermService`, listener, Windows Firewall profile, and active RDP port. |
| TCP 3389 OK, RDP closes immediately | RDP protocol/NLA, RPC services, session policies, certificates, Windows Event Viewer. |
| RDP prompts for password then rejects | Username/domain, password, `Allow log on through Remote Desktop Services`, account lockout, or group membership. |
| RDP fails only from one office machine | IP allowlist, VPN/NAT, client firewall/proxy, OS account policy. |
| Both RDP and VNC are very slow | CPU/RAM/disk full, pending Windows Update reboot, network/OS driver issue. |

### 11.2. Read-Only Diagnostic Commands on Windows ECS

Use **VNC or Cloud Assistant** with proper privileges:

```powershell
# Windows RDP service status and default port:
Get-Service -Name TermService
Get-NetTCPConnection -LocalPort 3389 -State Listen -ErrorAction SilentlyContinue

# Check port configuration in registry (read-only):
Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server\WinStations\RDP-Tcp' -Name PortNumber

# IP/gateway/DNS and routing:
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetFirewallProfile
Get-NetFirewallRule -DisplayGroup "Remote Desktop" |
  Select-Object DisplayName, Enabled, Direction, Action, Profile

# Inspect event logs; adjust timeframe/ID to investigation goal:
Get-WinEvent -LogName System -MaxEvents 30 |
  Select-Object TimeCreated, Id, LevelDisplayName, ProviderName, Message
```

**Note:** `DisplayGroup` depends on OS language; `"Remote Desktop"` may differ on localized Windows builds. Finding no listener in `Get-NetTCPConnection -LocalPort 3389` may mean RDP uses a custom port. Always read the actual **`PortNumber` from the registry** before concluding the service is dead. Per Alibaba Cloud documentation, `PortNumber` resides under `...Terminal Server\WinStations\RDP-Tcp` and can be changed; clients must connect using the active port ([Windows ECS RDP port](https://www.alibabacloud.com/help/en/ecs/why-can-t-i-log-on-to-a-windows-instance-using)).

### 11.3. Windows Defender Firewall Failures

A Windows Firewall inbound rule may be enabled only for the **Domain** profile while the NIC is classified as **Public**; operators see SG allowing 3389 while Windows drops packets. Check `Get-NetConnectionProfile`, effective firewall policies, and rule source restrictions.

```powershell
Get-NetConnectionProfile
Get-NetFirewallProfile | Select-Object Name, Enabled, DefaultInboundAction
Get-NetFirewallRule -Direction Inbound -Enabled True |
  Where-Object { $_.DisplayName -match 'Remote|RDP' } |
  Select-Object DisplayName, Action, Profile, Enabled
```

If RDP must be opened, prioritize **allowing only the VPN/bastion IP in SG** and scoping the Windows Firewall rule to the **exact interface/profile/RemoteAddress**, rather than disabling Windows Firewall globally or allowing `Any`. Use a change ticket and keep VNC ready as fallback; Group Policy or EDR policies may overwrite local firewall rules.

### 11.4. OS Service Failures

When `TermService` is not Running or has no listener:

1. Check **Event Viewer**: System, Application, and **TerminalServices-LocalSessionManager/RemoteConnectionManager** where available.
2. Check dependencies (especially RPC), pending Windows Updates/reboots, CPU/memory pressure, and port conflicts.
3. Verify RDP is enabled and the account has Remote Desktop Users/Administrators rights per policy.
4. If another process occupies port 3389, identify its PID via `Get-NetTCPConnection` + `Get-Process`. **Never kill an unknown process**; it could be a system component.
5. If port configuration needs repair, snapshot the OS disk and follow the official runbook; Registry/TermService edits may require a reboot. Do not make production changes based solely on a single `Test-NetConnection` failure.

[Troubleshoot Windows ECS Remote Connections](https://www.alibabacloud.com/help/en/ecs/solution-to-failure-in-remote-connection-to-windows-instance) recommends **Self-service Diagnostics**, followed by VNC/Cloud Assistant to inspect instance status, Windows network/services, firewall, and port. Actions such as `netsh winsock reset`, resetting the TCP/IP stack, or editing the registry carry a risk of breaking other connectivity; use them only once the issue is isolated and a rollback exists.

## 12. Web Applications on ECS: ALB, Reverse Proxy, and Binding

An unreachable Java website on ECS **does not mean SSH is broken**. Separate four layers:

1. **Client DNS/TLS:** which ALB/EIP IP does the domain return, and are certificate/SNI valid?
2. **ALB or NLB listener:** protocol/port, frontend SG/ACL, listener rules.
3. **ALB server group → ECS backend:** right ECS, backend port, health check path/status, and ALB-to-ECS security policy.
4. **Process inside ECS:** Nginx/Apache/Spring Boot listening on the right IP/port, not crashed/OOM, able to reach DB/OSS when serving.

### 12.1. ALB HTTPS Flow to Spring Boot

```mermaid
flowchart LR
    C["Browser / client"] -->|"HTTPS 443"| A["ALB HTTPS listener"]
    A -->|"HTTP 8080 or HTTPS backend"| B["ALB server group"]
    B --> E["ECS private IP<br/>Security Group + firewall"]
    E --> J["Spring Boot<br/>:8080"]
    A -. "Health check" .-> J
    J --> DB["RDS / external APIs"]
```

If clients receive `502/503` from ALB, the ALB listener **may be working** while backend health checks or upstream fail. Check:

- Does the listener forwarding rule target the right server group/port?
- Does the ECS/ENI match the registered backend **private IP**, and is the backend registered?
- Do health check **protocol, path, Host header, port, and success status codes** match the app? `/actuator/health` may return 401 if protected by auth.
- Do SG/OS firewall permit traffic **from ALB/health check sources per product docs and configuration**, without exposing backend port 8080 to the entire Internet?
- Does the backend respond within ALB's timeout, or are thread pools/DB connections saturated?

**Never open 8080 publicly** just because ALB health checks fail. If ALB reaches ECS over a private path, configure narrow allow rules for **valid SG/source CIDRs** and verify product-specific backend security rules.

### 12.2. Inspecting Listeners Inside Linux ECS

```bash
# Run on ECS (read-only):
sudo ss -lntp
sudo ss -lntp 'sport = :8080'
systemctl status orders-api --no-pager
journalctl -u orders-api --since "20 minutes ago" --no-pager

# Test directly on ECS; verifies local process only:
curl --fail-with-body --connect-timeout 3 --max-time 5 \
  http://127.0.0.1:8080/actuator/health
```

If local `curl` returns HTTP 200 yet **ALB/VPC to `privateIP:8080`** times out, check:

- `ss` shows `127.0.0.1:8080`: the process binds only loopback; only local Nginx on the **same host** can reach it. If ALB connects directly to Java, the app must bind the private interface or `0.0.0.0` behind restricted SG/firewall rules.
- `ss` shows `0.0.0.0:8080`: listener accepts IPv4 on interfaces; check SG/NACL/OS firewall/routes and request logs next.
- `ss` shows `[::]:8080`: IPv6 socket binding behavior depends on OS dual-stack config; test IPv4 explicitly rather than assuming from one string.
- Process crash/startup failure, port conflict, JVM OutOfMemoryError, wrong environment config, or Spring Security blocking the health endpoint.
- If using an **Nginx reverse proxy** on ECS, binding Java to 127.0.0.1 may be intentional; external traffic must hit Nginx on 80/443, and `proxy_pass` must be verified.

### 12.3. Spring Boot Bind Address and Health Probes

```yaml
server:
  address: 0.0.0.0
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
```

This is only an **example for when ALB must reach the app directly over a private ENI**. `0.0.0.0` does not expose a port publicly if SG/firewalls are properly configured, though broad public allow rules would accidentally expose Spring Boot. Ensure actuator endpoints do not leak sensitive info and health behavior is accurate.

On an ECS running Spring Boot directly, investigate in sequence:

```text
Local curl 127.0.0.1:8080 = 200
VPC bastion curl privateIP:8080 = timeout
ALB backend health = unhealthy
=> suspect binding, SG/NACL, or OS firewall; DO NOT start with DB tuning.
```

Conversely, if local `curl` also fails, check **process logs/port binding** first. If both local and bastion succeed yet ALB returns 503, inspect **ALB server group/health check/Host routing**. Keep the 5-tuple fixed per test so you do not compare different network paths.

## 13. Alibaba Cloud Diagnostics and Network Intelligence Service

Alibaba Cloud offers several tools with distinct scopes:

| Tool | What It Inspects/Does | What It Cannot Guarantee |
| --- | --- | --- |
| **ECS Self-service Troubleshooting** | Checks common ports, SGs, guest firewalls/listeners where supported | Does not replace client-side tests when network/host behavior varies by source. |
| **Security Group Rule Diagnosis** | Analyzes inbound rules for protocol, port, and source IP | Does not prove `sshd`/TermService is actually listening. |
| **ECS Network Connectivity Diagnostics** | Analyzes path configuration between source/target, SGs, routes, and ACLs | Does not confirm live **data-plane packets** currently pass. |
| **NIS Reachability Analyzer** | Simulates source → destination path and pinpoints routing/policy blockers | **Sends no live traffic**, does not check credentials or OS processes. |
| **CloudMonitor** | ECS health/performance and network/disk/CPU metrics | Does not replace a specific TCP probe on the target port. |
| **VNC console** | Accesses guest OS when SSH/RDP fails | Does not prove Internet ingress/egress works. |
| **Cloud Assistant** | Runs OS commands without SSH/RDP when agent is healthy | Unusable if agent/instance/management network fails. |
| **ActionTrail** | Audits SG/route/instance changes per coverage | Does not observe individual dropped TCP packets. |

Both [ECS Network Connectivity Diagnostics](https://www.alibabacloud.com/help/en/ecs/user-guide/diagnose-network-connectivity) and [NIS Reachability Analyzer](https://www.alibabacloud.com/help/en/nis/work-with-reachability-analyzer) note that they analyze **configuration**, not live data-plane measurements. NIS can perform **unidirectional** analysis; run the reverse direction to inspect the return path. Concluding "NIS reachable → SSH login definitely works" is wrong: `sshd` could be stopped or the account locked.

### 13.1. Workflow Combining Diagnostics

1. In the ECS console, open **Diagnostics** in the right region and select the right instance/ENI.
2. Run **Security Group Rule Diagnosis** for `TCP/22` or `TCP/3389` with the **actual source IP**, not just Quick Check from a default source.
3. If two cloud endpoints are involved, run **Network Connectivity Diagnostics** or NIS for the target TCP/port to spot NACL/route/SG blockers.
4. For VPN/on-prem/public paths, model source/destination accurately; verify whether the tool supports that endpoint/route type.
5. Run a **real TCP test** from the actual client network (PowerShell `Test-NetConnection`, `nc`, `ssh -vvv`).
6. Use VNC/Cloud Assistant to inspect **listeners/firewalls/auth logs**; correlate all three evidence sources before editing.

If diagnostics report potentially reachable yet TCP still times out, **never dismiss the live test result**. Next hypotheses include guest OS firewall, listener, CPU/disk pressure, incomplete agent telemetry, unexpected source IP/NAT translation, or external policies outside the analyzer's scope.

### 13.2. When to Use Packet Capture

In authorized environments requiring deeper proof, a packet capture on ECS determines whether packets **reach the guest OS interface**:

```bash
# On Linux ECS, requires root privileges and data-capture approval.
# Capture only a few packets with a narrow filter and time limit:
sudo timeout 20 tcpdump -ni eth0 \
  'tcp port 22 and host 203.0.113.10' -c 30
```

Replace `eth0` with the actual interface name from `ip -br link`; replace the example IP with the **source as observed by the guest OS** (which may be post-NAT). If SYN arrives with no SYN-ACK, inspect firewall/sshd/kernel; if SYN and SYN-ACK leave ECS yet the client times out, suspect return path/ACL/intermediate firewall. If **no SYN appears**, the block point is not yet pinpointed: cloud SG/ACL/route, NAT, client source, or **wrong capture filter/interface** are all possibilities.

**`tcpdump` can capture sensitive metadata and payloads**: restrict filters, packet counts, and duration; never publish full traffic captures; enforce file permissions and retention. When lacking permissions or familiarity with the tool, rely on ECS diagnostics and Alibaba Cloud Support rather than altering production routing during an active outage.

### 13.3. Correlating Change Timestamps

To narrow down the trigger:

- Establish **last-known-good** and **first-failure** timestamps in UTC.
- Inspect ActionTrail for changes to SecurityGroups, RouteTables, NACLs, ENIs, EIPs, Cloud Firewall, DNAT/SNAT, or instance restarts/resizes.
- Cross-check GitOps/IaC/ROS/Terraform, Ansible, and Cloud Assistant command history.
- Compare OS logs around that time: `sshd` restarts, Windows Update/RDP events, firewall/EDR updates.
- When multiple similar ECS instances exist, compare **one variable at a time**: SG lists, OS/firewall versions, vSwitch/NACL, client source.

Never delete or overwrite logs to "clean up" during an investigation; audit trails may be needed for root-cause or security incident analysis.

## 14. End-to-End Branching Procedure

```mermaid
flowchart TD
    A["Cannot reach ECS / port"] --> B{"Right instance, region, IP, and Running?"}
    B -->|No| B1["Fix target, instance state, and DNS"]
    B -->|Yes| C{"TCP test from real client?"}
    C -->|TCP established| D{"SSH/RDP/HTTP auth succeeds?"}
    D -->|No| D1["Credentials, TLS, RDP NLA,<br/>SSHD/PAM, or app policy"]
    D -->|Yes| OK["Connection works; verify user journey"]
    C -->|Timeout| E{"Private or public path?"}
    E -->|Public| F["EIP/public IP, NAT DNAT,<br/>IPv4 gateway, Cloud Firewall"]
    E -->|Private| G["Bidirectional VPC/VPN/CEN routes,<br/>CIDR, ENI, vSwitch"]
    F --> H["SG inbound source/port/priority"]
    G --> H
    H --> I["NACL inbound + return ephemeral ports"]
    I --> J["Use VNC/Cloud Assistant"]
    J --> K{"OS LISTENING on right IP/port?"}
    K -->|No| L["sshd/TermService/app,<br/>binding, config, CPU/memory/disk"]
    K -->|Yes| M["OS firewall, source address,<br/>packet trace + retry TCP"]
    C -->|Refused| J
```

**A decision tree does not replace verification:** one path can have **multiple concurrent faults**, such as a missing SG allow rule *and* a stopped `sshd`. Fixing SG and seeing the error change from timeout to refused is **progress**: you cleared the drop layer and can now address the listener.

### 14.1. Proceed from Cheapest/Safest Checks to Costly/Risky Changes

| Priority | Action | Risk |
| --- | --- | --- |
| 1 | Verify exact instance/IP/DNS/port/state | Low |
| 2 | Run `nc`/`Test-NetConnection` from client and bastion, changing nothing | Low |
| 3 | Run ECS Diagnostics + NIS config analysis; compare routes/SG/NACL | Low |
| 4 | Use Workbench/VNC/Cloud Assistant to **read** listener/logs/firewall | Low–medium depending on permissions/session |
| 5 | Add one narrow allow rule or fix service config after backup | Medium, requires change ticket |
| 6 | Restart sshd/TermService/host network or reboot ECS | High, risks lockout or service interruption |
| 7 | Broad VPC routing changes/disabling firewalls/editing production NAT | Very high, never do as a casual test step |

**Use hypothesis-driven tests:** "SG is missing TCP/22 from the new VPN IP → add one `/32` allow → TCP should shift from timeout to connected or refused." If the expected outcome does not occur, **do not immediately modify three other components**—return to the evidence.

## 15. First 15 Minutes Runbook for SSH/RDP Outages

This is an **incident response runbook template**, not a promise that every outage finishes in 15 minutes. Timeboxes are reference targets for triage in an environment with proper access and clear ownership.

| Window | Action | Minimum Evidence |
| --- | --- | --- |
| 0–2 min | Acknowledge incident, confirm ECS instance/region/status, business impact, source/destination/port | Instance ID, error text, UTC timestamp, owner, and severity |
| 2–5 min | Run TCP test from real client and an alternate source; check DNS/IP, public/private path | `Test-NetConnection`/`nc` output, source IP, Running status |
| 5–8 min | Run ECS diagnostics, check SG associations/effective rules, NACL/route/NAT/VPN as needed | Diagnostic report and redacted screenshots |
| 8–12 min | VNC/Cloud Assistant: check listener, OS firewall, sshd/TermService, CPU/disk | `ss` or `Get-NetTCPConnection`, service logs |
| 12–15 min | Form hypothesis, propose minimal change, obtain approval, test, roll back if unmet | Change ID, old/new config, TCP result, alert status |

If **VNC/Cloud Assistant is unavailable** or you lack permissions to view SGs, do not grant yourself admin privileges or open firewalls broadly. Escalate to the RAM/VPC owner, cloud platform admin, or Alibaba Cloud Support with minimal sanitized evidence.

### 15.1. Pre-Change Record Template

```text
Incident: INC-ECS-SSH-EXAMPLE
Service: orders-admin / staging
ECS: i-example / ap-southeast-1 / vpc-example / vsw-example
Symptoms:
  - Source office VPN: 10.99.4.20 -> ECS 10.20.1.25 TCP/22 timeout
  - Source bastion: 10.20.2.10 -> ECS 10.20.1.25 TCP/22 connected
  - VNC: sshd LISTEN on 10.20.1.25:22
Recent change: VPN address pool moved from 10.98.0.0/16 to 10.99.0.0/16
Hypothesis: SG inbound rule still allows only old VPN source CIDR
Proposed change: allow 10.99.0.0/16 TCP/22 on target SG only
Approval: <platform owner> / <security>
Rollback: remove exactly the new rule
Success: TCP/22 and SSH key authentication from approved VPN
```

Addresses and IDs in the template are illustrative. A `/16` CIDR may be **too broad** in real environments: use the network/security-approved VPN segment CIDR and separate admin control planes where possible. Never put private keys or passwords in change records.

## 16. Worked Diagnostic Scenarios

### Scenario A — SSH Timeout After User Switches VPN Pool

**Symptom:** laptops over VPN A previously SSH'd to private ECS `10.20.1.25:22`, but since this morning they time out. A bastion in the same VPC still SSHs fine. VNC shows `sshd` Running and LISTENING on the private IP.

**Investigation:**

1. Confirm VPN client now has IP `10.99.4.20`, outside the old `10.98.0.0/16` CIDR.
2. Bidirectional network routes to `10.99.0.0/16` are confirmed by the NIS/VPN team; return path is not blocked by ACL.
3. Inbound SG allows only `10.98.0.0/16:22`, with no rule for the new CIDR.
4. Network admin/security approves allowing the **properly scoped new VPN CIDR**, avoiding `0.0.0.0/0`.
5. After the change, `nc`/SSH from the new VPN succeeds; save evidence and keep the old rule only if still required.

**Takeaway:** if a same-VPC source succeeds while VPN clients fail, inspect **source CIDR/routes/ACL** before restarting `sshd`.

### Scenario B — Windows RDP Port Changed

**Symptom:** Windows Server ECS is Running. Security Group allows 3389 from the bastion, yet `Test-NetConnection` returns false. VNC login succeeds.

**Investigation:**

1. Inside Windows, `TermService` is Running.
2. Registry `RDP-Tcp\PortNumber` is **3390**, not 3389.
3. `Get-NetTCPConnection -LocalPort 3390 -State Listen` shows a listener; `3389` does not.
4. Check change history for why the port changed; if 3390 is approved, create SG/Windows Firewall allow rules for TCP/3390 from the exact bastion, then connect to `hostname:3390`.
5. If unapproved, security and Windows admins investigate before rolling back the registry; changing the port may require a restart.

**Takeaway:** an SG opening the **default port** is insufficient if the **service changed its listening port**; the fault is not necessarily in the VPC.

### Scenario C — SSH Reaches ECS but Login Is Denied

**Symptom:** TCP/22 succeeds, SSH prints banner/host key, then `Permission denied (publickey)`.

**Investigation:**

1. Leave SG/NACL untouched; basic TCP transport already works.
2. Verify exact username and SSH key without printing the private key.
3. Via VNC/Cloud Assistant, inspect `sshd -t`, `sshd -T`, and `authorized_keys` permissions/ownership.
4. Check locked/expired accounts, `AllowUsers`/PAM restrictions, and fail2ban.
5. Fix the exact identity/permission per procedure, verify key auth, and rotate old keys if compromised.

**Takeaway:** never open port 22 to all IPs to troubleshoot authentication failures.

### Scenario D — NACL Allows Inbound SSH but Drops Response

**Symptom:** two ECS instances sit in different vSwitches; routes and Security Group allow TCP/22. NIS or packet trace suggests TCP SYN reaches the machine without completing the handshake.

**Investigation:**

1. On the target ECS vSwitch, the NACL allows inbound TCP/22 from the source.
2. Outbound NACL allows only destination port **22**, omitting client ephemeral TCP ports.
3. For a client using source port `53124`, the response from ECS `22→53124` is dropped.
4. Add an approved outbound allow for the **client CIDR and ephemeral destination port range**; verify deny/allow priorities.
5. Retest from the exact source, record before/after, and avoid opening outbound for unneeded protocols.

**Takeaway:** **stateful** SGs need no separate return rule; **stateless** NACLs can require one.

### Scenario E — Private ECS Reaches Internet, Cannot SSH In from Internet

**Symptom:** ECS can download packages and call public APIs via NAT Gateway, yet a laptop cannot SSH to its private IP.

**Explanation:** **outbound SNAT** exists without inbound DNAT, and private IPs are not routable on the Internet. This is **not an error** if the architecture is intentionally private-only.

**Safe resolution:** use **Workbench/Session Manager**, a bastion, or VPN for administration; if public SSH is strictly mandated, design narrowly scoped, approved EIP/DNAT policies rather than slapping on a public EIP just to "test."

### Scenario F — Spring Boot Healthy on Localhost, ALB Reports Unhealthy

**Symptom:** VNC/SSH to ECS works; `curl http://127.0.0.1:8080/actuator/health` returns 200. Yet ALB backend health checks fail.

**Investigation:**

1. `ss -lntp` shows Spring Boot bound to **`127.0.0.1:8080`**; ALB forwards directly to ECS private IP:8080.
2. Connecting from a bastion to `10.20.1.25:8080` gets refused/timed out depending on host policy.
3. If the design is direct **ALB → Spring Boot**, update `server.address` to the private IP/`0.0.0.0` during a change window; restrict the backend port to the ALB path via SG/host firewall.
4. If the design is **ALB → Nginx → Spring Boot**, keep Java on localhost and point ALB's backend port to the approved Nginx port.
5. Test ALB health, client HTTPS, request logs, and p95/5xx after rollout.

**Takeaway:** localhost success **does not** prove the listener accepts network connections.

### Scenario G — Unreachable Due to Full Disk, Not SG

**Symptom:** ECS is Running and SG/routes are unchanged; both SSH and Workbench are unusually slow, though VNC sometimes connects. CloudMonitor shows rising disk usage and I/O pressure.

**Investigation:** check `df -h`, `df -i`, `journalctl`, memory/swap, and logs; an app writing unbounded logs can fill the root filesystem, causing auth/session startup to fail. With evidence and backups in place, on-call cleans/rotates **only approved files** per retention policy without deleting transaction data/logs indiscriminately or resetting the machine.

**Takeaway:** OS resource exhaustion can look like a network failure; cross-check cloud and guest telemetry.

## 17. Controlled Connectivity Recovery: Minimal Edits, Clear Rollback

### 17.1. Prerequisites Before Changing Production

1. **Permissions and owner:** executor holds valid RAM/OS privileges; change ticket or incident approval as needed.
2. **Evidence:** capture SG/ACL/route/sshd_config/firewall state prior to edits; log symptoms and test outputs.
3. **Backup access:** VNC/Cloud Assistant/bastion remains available or an operator is on standby in case of lockout.
4. **Backup:** snapshot/restore plan for the system disk if modifying sshd/PAM, Windows Registry, kernel networking, or high-risk OS settings; verify data policy.
5. **Blast radius:** verify how many ECS instances/vSwitches share the policy so you do not accidentally alter a production-fleet SG.
6. **Rollback:** specify clearly **removing the exact new allow rule**, restoring the exact prior file, or reverting the approved route. Never write "rollback = reboot" without knowing the cause.
7. **Validation:** test from the real client, verify SSH/RDP/auth succeeds, business service/ALB health is unaffected, and alerts clear.

### 17.2. Pattern for Safely Editing Linux `sshd_config`

**Perform only after diagnosing the exact config error, with VNC or a backup channel ready and change approval.** Use authorized admin `sudo`. Controlled example:

```bash
# First check syntax and back up; DO NOT edit before identifying the error:
sudo /usr/sbin/sshd -t
sudo cp -a /etc/ssh/sshd_config /etc/ssh/sshd_config.bak-approved

# Edit the exact directive with a controlled editor, then retest:
sudo /usr/sbin/sshd -t

# ONLY if syntax passes and a VNC fallback exists:
sudo systemctl reload sshd

# On Ubuntu/Debian, the unit may be ssh instead of sshd:
# sudo systemctl reload ssh
```

**Warning:** a fixed backup name like `sshd_config.bak-approved` might already exist; in practice, include a timestamp/Change ID and manage mode/ownership so you do not overwrite a good backup. `reload` cannot rescue every broken config; if the daemon lost its listener, a runbook-guided restart may be needed. When changing the SSH port, update **SG + firewall + client profile** in sync, and verify the new port before revoking the old one.

### 17.3. Pattern for Scoped Host Firewall Edits

With `firewalld` active, inspect the active zone and interface via `firewall-cmd --get-active-zones` first. An example **temporary rule** for a single admin IP, strictly for **test/approved environments**:

```bash
# Run only after confirming the exact zone and ECS interface.
sudo firewall-cmd --get-active-zones

# Example for TCP/22 from a test IP; runtime-only by default, not permanent:
sudo firewall-cmd --zone=public \
  --add-rich-rule='rule family="ipv4" source address="203.0.113.10/32" port port="22" protocol="tcp" accept'

# After measuring connectivity, remove the exact test rule if not approved to keep:
sudo firewall-cmd --zone=public \
  --remove-rich-rule='rule family="ipv4" source address="203.0.113.10/32" port port="22" protocol="tcp" accept'
```

`203.0.113.10` is **not a real admin IP**; substitute a verified source. If the interface is not in the `public` zone, this rule has no effect; **do not switch the entire default zone** as a quick fix. For Windows Firewall, apply the same principle: add only an inbound rule for TCP/3389 (or actual port) from the **approved RemoteAddress**, log the rule name/change ID, and delete test rules after verification.

An SG allow rule without a matching host firewall allow still **gets blocked**, and vice versa. Never "roll back" by disabling every firewall layer simultaneously.

### 17.4. When to Escalate or Contact Alibaba Cloud Support

Escalate when:

- ECS Health Status is impaired, console/VNC/Cloud Assistant are unreachable, or a host/hypervisor issue is suspected.
- Network Connectivity Diagnostics/NIS shows no route/SG/NACL errors, yet packet traces and the OS receive no traffic; **data-plane** or product-level investigation is needed.
- Complex VPN/CEN/Transit Router routing, overlapping CIDRs, asymmetric paths, or provider-side maintenance.
- EIP/DNAT/IPv4 Gateway enters an abnormal state without safe user-side remediation privileges.
- Windows network stack/driver/PAM/SELinux lockout where recovery requires high-risk reboots or migrations.
- Suspected security compromise: unexpected SSH port/rule changes, unknown keys, unauthorized IPs; prioritize **incident response and evidence preservation**, not merely restoring login.

When filing a ticket, include **instance ID, region, UTC time, source/destination 5-tuple, diagnostic task ID, filtered OS error logs, and recent changes**. **Never send AccessKey Secrets, private keys, user passwords, JWTs, session tokens, or customer data.**

## 18. Monitoring to Catch Connectivity Failures Before Users Report Them

### 18.1. Distinguishing Three Check Types

| Check | Purpose | Limitation |
| --- | --- | --- |
| **CloudMonitor instance health** | Instance Running/health and CPU/memory/disk/network | Running does not guarantee SSH/HTTP listeners are reachable. |
| **Synthetic TCP probe** | Tests the real port from one or more defined sources | TCP connected does not prove app/auth health. |
| **Application/business health** | Checks HTTP responses, dependencies, and user journeys | Must handle auth and PII, and avoid probes that mutate real data. |

For public apps behind ALB, monitor **ALB backend health, 5xx, p95/p99 latency, and target count**; for private ECS admin planes, monitor **ECS health, Cloud Assistant Agent, and SSH/RDP port reachability from the bastion** where policy allows. A dashboard showing only CPU < 20% will miss route/SG/port failures.

### 18.2. Reference Alerts and Thresholds

| Alert | Suggested Tuning Condition | On-Call Action |
| --- | --- | --- |
| ECS instance/health abnormal | Health impaired or Stopped outside maintenance window | Confirm instance lifecycle, last change, and failover plan. |
| Private SSH/RDP TCP probe fails | 2–3 consecutive failures from bastion/trusted network | Check VNC/SG/NACL; never open public ports. |
| ALB healthy targets drop | Healthy targets below HA minimum | Check server group, backend SG, app listener/health. |
| Security Group changes outside change window | Broad/unusual rules or source CIDR changes | Review ActionTrail, notify security, and perform approved rollback. |
| CPU/memory/disk pressure | Above baseline/SLO, high swap/IOPS, disk/inode near full | Check resource exhaustion before restarting daemons. |
| SSH/RDP auth failures spike | Repeated invalid logins from new sources | Security incident triage, rate limiting, key rotation, controlled source block. |
| VPN/CEN route/tunnel unhealthy | Tunnel down/route withdrawn per network platform | Network owner triage and failover path. |
| Synthetic check **No Data** | Agent/probe stopped reporting | Investigate monitoring pipeline; never treat No Data as OK. |

**Never place trace IDs, per-session client IPs, usernames, or tokens in Prometheus metric labels**: that drives high cardinality and leaks metadata. Store security investigation details with proper RBAC in SLS/ActionTrail/OS auth logs per retention policy.

### 18.3. Recording Change Traces to Cut Recovery Time

After resolving each incident, update records with:

- Root cause/trigger and eliminated hypotheses.
- Failing layer: route, EIP, NAT, SG, NACL, OS firewall, listener, auth, or resource saturation.
- Affected source network, duration, ECS/user counts, and service impact.
- Before/after policy snapshots, change approver, and passing TCP/auth/app health evidence.
- Prevention: IaC guardrails, SG CIDR drift checks, CI validation for sshd configs, EIP/cert/SG drift alerts, synthetic probes.
- Lessons to **prevent recurrence**: avoid hardcoding public IPs tied to EIP/NAT, enforce private-path admin access, track ports/OS services in a service catalog.

## 19. Verified Hands-On Labs

Execute only on **test ECS/VPC/vSwitch/Security Group** resources and organization-approved addresses. Never scan the Internet, edit production rules, or disable shared firewalls. Creating extra NAT/EIP/ALB or ECS resources incurs **cost**; delete lab resources per policy when finished.

### Lab A — Security Group Source IP Changed

1. Provision a test Linux ECS with SSH key auth and select test access sources `A` and `B` (two distinct subnets/VPNs).
2. Allow inbound TCP/22 **only from A**; verify SSH from A succeeds while B times out/is denied by SG.
3. Run ECS Security Group Rule Diagnosis with **B** as source; record the rule/priority and diagnosis.
4. Add an allow **specifically for B** in the test SG; test TCP/SSH from B and record results.
5. Remove the test rule if unneeded; ensure no `0.0.0.0/0` admin allow exists.

**Deliverable:** table of source → port → effective policy → before/after TCP results.

### Lab B — Stateless Network ACL Return Traffic

1. Provision two test ECS instances in **two different vSwitches** in the same VPC or supported topology.
2. Attach a test NACL to the target vSwitch allowing inbound TCP/22 from a controlled source CIDR.
3. Intentionally **omit outbound allow** for client ephemeral ports in the test NACL; record timeouts or behavior under current rules.
4. Cross-check NIS Reachability Analyzer/Network Connectivity Diagnostics and ACL priorities.
5. Add the outbound allow for the exact CIDR + ephemeral range; verify TCP handshake and SSH key auth.
6. Restore original ACL policy and summarize stateful SG vs stateless NACL findings.

**Deliverable:** demonstration of why inbound allow alone can still time out, without opening all production egress.

### Lab C — Linux `sshd` and Localhost Binding

1. On a test Linux ECS, record `ss -lntp`, `systemctl status sshd`, and `sshd -t`.
2. In a **test VM with VNC ready**, edit `sshd` after backing up to listen on a different port, e.g., 2222; check syntax before reloading.
3. Update SG/firewall only for that exact port and source; verify client SSH with `-p 2222`.
4. Compare with client still connecting on 22, distinguishing refused vs timeout by firewall state.
5. Restore the standard port per runbook and verify both SSH and app health.

**Deliverable:** command logs, actual listener ports, policies, and verified recovery. **Never edit production `sshd` for a lab.**

### Lab D — Windows RDP and Windows Firewall

1. Provision a test Windows Server ECS with VNC access and snapshot, allowing RDP from the exact bastion.
2. From a Windows client, run `Test-NetConnection` to TCP/3389 and record the output.
3. Via VNC, inspect `TermService` status, `Get-NetTCPConnection`, Registry PortNumber, and firewall profiles.
4. In the lab, simulate an **inbound firewall rule blocking RDP** from the bastion or pick a misconfigured port; measure the change.
5. Fix the exact policy/source/port with approval and test valid RDP logon; never globally disable Windows Firewall.
6. Remove test rules and save evidence without exposing account passwords.

**Deliverable:** clean separation between network/firewall/port failures and authentication failures.

### Lab E — Private ECS, SNAT, and DNAT

1. Provision an ECS with only a private IP in a test VPC, with no public EIP attached.
2. If your org has a test NAT Gateway, configure **outbound SNAT** so the ECS calls a test Internet API; verify outbound `curl`.
3. From an external laptop, attempt to reach the **private IP** and explain why it is not routable on the Internet.
4. Use **Workbench/Session Manager/VPN/bastion** for administration instead of opening public SSH.
5. In an approved test setup, describe or configure **DNAT** restricted by source/port, distinguishing public port vs private destination port.
6. Review billing and clean up test EIP/NAT resources per plan.

**Deliverable:** inbound/outbound diagram and proof that SNAT **creates no inbound mapping**.

### Lab F — ALB to Spring Boot ECS

1. Deploy a demo Spring Boot app with `/actuator/health`, using a test ALB listener and private ECS backend.
2. Configure the app to bind `127.0.0.1:8080` in the lab; local `curl` succeeds while ALB health checks may fail.
3. Record `ss -lntp`, health check config, ECS SG/host firewall, and bastion test results.
4. Update `server.address`/proxy design so ALB reaches the backend on the proper interface with narrow access controls.
5. Re-run health tests, measure HTTP responses and traces; never open 8080 to the Internet.
6. Document the difference between 502/503 from backend health vs 401/403 from application auth.

**Deliverable:** clear root cause and verified minimal change.

### Lab G — Game Day: ECS Unreachable After a Change

1. Set up a simulated case: VPN source CIDR changed, SG outdated, `sshd` still running; operators **do not know the root cause beforehand**.
2. Assign an incident responder to run the 15-minute runbook, starting with status/IP/port and TCP tests.
3. Require using ECS Diagnostics/NIS, VNC, and logs to isolate the failing layer; forbid blanket allows.
4. Execute one approved change, test from the right source, and roll back if criteria fail.
5. Write an incident timeline distinguishing **MTTD/MTTA/MTTR**, assigning owners and action items to prevent CIDR drift.
6. Audit for unintended open ports and clean up lab resources.

**Deliverable:** blameless postmortem with before/after evidence and acceptance criteria.

### Acceptance Checklist

- [ ] Verified exact instance/region/ENI, IP, source, target port, and actual error.
- [ ] Distinguished **timeout/refused/permission denied/DNS/TLS/HTTP** before editing.
- [ ] Ran TCP test from real client and at least one alternate vantage point where feasible.
- [ ] Understands private vs public IP, direct EIP, outbound SNAT, inbound DNAT, VPN/bastion.
- [ ] Checked **bidirectional** routes and NACLs on relevant vSwitches.
- [ ] Security Group rules match inbound source/destination port, priority, and SG associations; no `0.0.0.0/0` admin access.
- [ ] Understands stateful SG vs stateless NACL and proper handling of ephemeral return ports.
- [ ] Inspected Linux sshd/sshd_config/OS firewall/listener or Windows TermService/RDP port/Firewall.
- [ ] Used VNC/Cloud Assistant within limits; did not treat NIS reachable as proof of SSH auth.
- [ ] For ALB app access, separated frontend 443, backend 8080, localhost binding, and health checks.
- [ ] Changes backed by backup/approval/rollback, saved evidence, and no weakened IAM/SSH/RDP.
- [ ] Telemetry/alerts and runbook updated; test resources safely cleaned up.

## 20. Self-Check Questions

1. An ECS is Running yet cannot be SSH'd. Why does Running status not prove TCP/22 is reachable?
2. How do `Connection timed out` and `Connection refused` differ? Can you pinpoint the exact root cause from those two strings alone?
3. Why does ping failure not prove SSH failure, and ping success not prove SSH works?
4. When a laptop connects to a VPN, is the source IP seen by SG always the home public IP?
5. A private ECS in a VPC has no EIP, only NAT SNAT outbound. Why can't an external laptop SSH to its private IP?
6. How does an EIP attached directly to an ECS differ from an EIP attached to a NAT Gateway using DNAT?
7. Why shouldn't you blindly add a `0.0.0.0/0` route in every VPC just to fix SSH?
8. How does a stateful Security Group allow return traffic? How about a Network ACL?
9. Why can an NACL allowing inbound TCP/22 yet allowing outbound only to destination TCP/22 cause SSH to time out?
10. Which rule applies when a Network ACL has a deny at priority 1 and an allow at priority 10 matching the same flow?
11. If two ECS instances in the same vSwitch communicate, does that prove NACL policies between two different vSwitches are correct?
12. SSH from a VPC bastion succeeds, while SSH from VPN times out: should you check source CIDR/routes or restart `sshd` first?
13. A Linux ECS has `sshd` listening only on `127.0.0.1:22`. Why does `ssh localhost` succeed while external SSH fails?
14. Why must `sshd -t` be run before reloading the service after editing `sshd_config`?
15. When a client receives `Permission denied (publickey)`, should you open SG TCP/22 to the entire Internet?
16. A Windows ECS has `TermService` Running yet no listener on TCP/3389. Which Registry field must you check?
17. VNC works while RDP times out: what does this prove, and what does it **not** prove?
18. Under what conditions can Cloud Assistant run when SSH fails? When will the agent also fail?
19. NIS Reachability Analyzer reports reachable. Why must you still verify the OS listener and live TCP test?
20. A Spring Boot app returns HTTP 200 on localhost yet ALB health checks time out. Which layers need comparing?
21. Why shouldn't you open backend port 8080 publicly just to fix ALB backend unhealthy?
22. What are the risks of running `kubectl`/`systemctl restart`/`netsh reset` or disabling firewalls indiscriminately in production?
23. When the root filesystem is 100% full, why can SSH/PAM hang even though Security Groups did not change?
24. What evidence should an SSH outage runbook capture to distinguish an SG change from a DNS change post-incident?
25. When suspecting an unknown actor opened an SSH rule, why trigger a security incident instead of merely deleting the rule and moving on?

## 21. References

Official guides should be re-checked for **region, VPC topology, OS, and service version**, especially before performing actions that risk locking out administrative access:

1. [Alibaba Cloud ECS — Troubleshoot SSH Connection Failures](https://www.alibabacloud.com/help/en/ecs/troubleshooting-guidelines-when-you-cannot-remotely-log-on-to-a-linux-instance-through-ssh) — Linux SSH workflow, Workbench/VNC, and common causes.
2. [Alibaba Cloud ECS — Linux SSH via Workbench](https://www.alibabacloud.com/help/en/ecs/ssh-connection-issues-to-linux-instances-through-workbench) — timeout, connection refused, and account authentication.
3. [Alibaba Cloud ECS — Windows Remote Connection Troubleshooting](https://www.alibabacloud.com/help/en/ecs/solution-to-failure-in-remote-connection-to-windows-instance) — RDP, VNC, and Cloud Assistant.
4. [Alibaba Cloud ECS — Default Windows RDP Port Changes](https://www.alibabacloud.com/help/en/ecs/why-can-t-i-log-on-to-a-windows-instance-using) — registry PortNumber and connecting via the actual port.
5. [Alibaba Cloud ECS — Connection Methods](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-instance) — SSH/RDP, Workbench, Session Manager, VNC.
6. [Alibaba Cloud ECS — Connect by VNC](https://www.alibabacloud.com/help/en/ecs/user-guide/log-on-to-an-instance-by-using-vnc) — console access when guest networking fails.
7. [Alibaba Cloud ECS — Cloud Assistant Remote Commands](https://www.alibabacloud.com/help/en/ecs/user-guide/send-remote-commands) — diagnostic commands without SSH/RDP.
8. [Alibaba Cloud ECS — Cloud Assistant Agent Status](https://www.alibabacloud.com/help/en/ecs/user-guide/check-the-status-of-cloud-assistant-and-handle-exceptions) — agent errors, heartbeats, and permissions.
9. [Alibaba Cloud ECS — Security Group Rules](https://www.alibabacloud.com/help/en/ecs/user-guide/security-group-rules) — stateful SG, inbound/outbound, priority, and associations.
10. [Alibaba Cloud ECS — Check Security Group Rules](https://www.alibabacloud.com/help/en/ecs/user-guide/safety-set-of-rules-to-detect) — Security Group Rule Diagnosis and port checks.
11. [Alibaba Cloud ECS — Troubleshoot Pingable Instance but Port Blocked](https://www.alibabacloud.com/help/en/ecs/troubleshoot-the-issue-that-an-instance-can-be-pinged-but-the-required-port-cannot) — host listener and filters.
12. [Alibaba Cloud ECS — Manage Linux System Firewall](https://www.alibabacloud.com/help/en/ecs/user-guide/enable-or-disable-the-system-firewall-in-a-linux-instance) — firewalld/ufw and SG.
13. [Alibaba Cloud VPC — Access Control](https://www.alibabacloud.com/help/en/vpc/access-control) — distinguishing SG vs network ACL.
14. [Alibaba Cloud VPC — Network ACL Overview](https://www.alibabacloud.com/help/en/vpc/network-acl-overview) — stateless, priority, ephemeral return ports.
15. [Alibaba Cloud VPC — Frequently Asked Questions](https://www.alibabacloud.com/help/en/vpc/frequently-asked-questions) — IPv4 Gateway, EIP, SG/ACL, and VPC routes.
16. [Alibaba Cloud NAT Gateway — FAQ](https://www.alibabacloud.com/help/en/nat-gateway/support/nat-gateway-faq) — direct ECS EIP, SNAT, and DNAT.
17. [Alibaba Cloud ECS — Network Connectivity Diagnostics](https://www.alibabacloud.com/help/en/ecs/user-guide/diagnose-network-connectivity) — route/SG/NACL analysis, does not replace data-plane tests.
18. [Alibaba Cloud ECS — Diagnostic Items for Network Connectivity](https://www.alibabacloud.com/help/en/ecs/user-guide/diagnostic-items-of-ecs-network-connectivity-diagnostics) — path details and policies.
19. [Alibaba Cloud NIS — Reachability Analyzer](https://www.alibabacloud.com/help/en/nis/work-with-reachability-analyzer) — hop-by-hop analysis and return-path caveat.
20. [Alibaba Cloud ECS — Remote Connection FAQ](https://www.alibabacloud.com/help/en/ecs/instance-connection-faq) — OS resource pressure and network/SSH failures.
21. [Alibaba Cloud ECS — Troubleshoot Port Inaccessibility](https://www.alibabacloud.com/help/en/ecs/troubleshoot-the-issue-that-an-instance-can-be-pinged-but-the-required-port-cannot) — timeout vs refused.
22. [Alibaba Cloud ECS — Windows Network Service Issues](https://www.alibabacloud.com/help/en/ecs/support/network-related-services-are-not-running-properly) — TCP stack, services, firewall, and drivers.
23. [Alibaba Cloud ECS — Resolve SSHD Configuration Errors](https://www.alibabacloud.com/help/en/ecs/sshd-configuration-error-cannot-connect-remotely-ecs-how-should-solve) — `sshd -t` and fixing configs via VNC.
