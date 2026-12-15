# Restricting Allowed Management Access Sources

Within the **Network Device and Service Hardening** chapter, a critical step is controlling **who can connect to management interfaces and from where**. Routers, switches, firewalls, VPN gateways, IDS/IPS, DNS servers, wireless access points, and cloud service consoles commonly expose SSH, HTTPS, APIs, SNMP, or dedicated management interfaces. If every host on the internal network—or worse, the Internet—can open connections to these ports, attackers gain more opportunities to guess passwords, exploit service flaws, and abuse stolen accounts.

**Management access source restriction** means allowing only approved connection sources to reach the exact management interfaces, protocols, and ports. This measure complements strong authentication, least-privilege authorization, monitoring, and network segmentation. It does not mean that an IP address on an allowlist becomes a trusted user identity.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish the management plane from the data-forwarding plane and public network services.
2. Build a source–destination–protocol matrix for management policies following the **deny by default** principle.
3. Evaluate management models using management VLANs/VRFs, VPNs, bastion hosts, and Zero Trust Network Access (ZTNA).
4. Choose enforcement points for source restriction: device ACLs, segmentation firewalls, host firewalls, and cloud network policies.
5. Apply and verify illustrative configurations for SSH/HTTPS/SNMP, accounting for IPv4, IPv6, and NAT.
6. Deploy changes safely to avoid management lockout and establish monitoring for anomalous access.

## 2. Understanding the Management Surface Properly

### 2.1. Management Plane, Control Plane, and Data Plane

Network devices typically handle three groups of operations:

| Plane | Role | Examples | Connection to Hardening |
|---|---|---|---|
| **Management plane** | Configure, operate, and observe the device | SSH, web admin UI, NETCONF/RESTCONF, SNMP, config APIs | Restrict sources, interfaces, accounts, and action privileges |
| **Control plane** | Build and maintain network control state | OSPF, BGP, ARP/ND, certain control protocols | Apply dedicated protections, such as neighbor authentication and CoPP where appropriate |
| **Data plane** | Forward application/user packets | Web connections to servers behind a firewall, user VPN traffic | Avoid accidentally blocking production traffic while securing management |

For example, the same firewall may process user HTTPS traffic passing through the device while also serving an HTTPS interface for operations staff to configure it. Rules permitting user HTTPS **must not implicitly** allow users to access the firewall's management HTTPS.

Similarly, a DNS service answering client queries may require UDP/TCP port 53 from many sources; the DNS admin console, SSH to the DNS server, or zone-modification APIs must still be restricted to approved sources.

### 2.2. Why Disabling Telnet or Changing the SSH Port Is Not Enough

Switching from Telnet to SSH better protects management session confidentiality. However, if SSH is open to `0.0.0.0/0` (all IPv4 addresses), adversaries can still attempt logins or exploit pre-authentication flaws in the service. Changing SSH from port 22 to another port only reduces some automated scanning and does not replace source policies. Likewise, MFA does not completely prevent exploiting vulnerabilities in the service prior to the login stage.

A stronger configuration requires independent layers:

- **Narrow connectivity scope:** only authorized management subnets/hosts can reach the port.
- **Strong authentication:** SSH keys or certificates, MFA at VPN/IdP, individual accounts instead of shared accounts when supported.
- **Authorization:** read-only, operator, and config-change roles; logging sensitive actions.
- **Service protection and monitoring:** patches, secure protocols, login logs, and alerts for anomalous changes.

## 3. Identifying Trusted Sources and Scope of Application

### 3.1. Do Not Equate "Internal Network" with "Management Network"

Office networks, staff Wi-Fi, application server VLANs, or vendor IPs can all be compromised. Therefore, never write a rule stating “all RFC 1918 addresses may manage devices”. Management sources must be defined **specifically by role**:

| Source Group | Permitted Scenarios | Accompanying Conditions |
|---|---|---|
| **Bastion/jump host** | Centralized SSH/HTTPS administration | Managed hosts only; MFA before entry; session recording when required |
| **Management VPN** | Remote staff accessing the management network | Dedicated role group, strong auth, IP pool separated from regular users |
| **Automation runner** | Config backups, Ansible, automation APIs | Dedicated service identity, restricted privileges, execution logs |
| **Monitoring systems** | SNMPv3, read-only APIs, or health checks | Open only exact ports, monitoring accounts/roles |
| **Out-of-band (OOB) management gear** | Incident recovery when primary network fails | Dedicated network/path, controlled independent access sources |
| **Maintenance partners** | Temporary access via intermediate gateway | Approval, expiration, device scope limits, and activity logging |

**Permitted sources** should be a small, controlled set of IPs/CIDRs, or sources identified after traversing an access gateway with verified identity. A subnet assigned to general endpoint devices is not a safe management source merely because it resides on the LAN.

### 3.2. Identifying Assets, Services, and Paths

Before configuring, catalog all entry points:

1. Dedicated management addresses of switches/routers/firewalls and the interfaces connecting to them.
2. SSH, HTTPS, API, NETCONF/RESTCONF, SNMP, and other management ports actually enabled.
3. Paths from each source group to devices: LAN, VPN, WAN, cloud overlays, OOB paths.
4. Components modifying source addresses such as NAT, proxies, or load balancers.
5. Emergency access paths when the bastion/VPN is unavailable.

Do not stop at ports 22 and 443. For example, a device may expose a web UI on port 8443, NETCONF over SSH on port 830, SNMP on UDP 161, or vendor-specific APIs. Inventory IPv6 and secondary management interfaces as well.

### 3.3. Building a Policy Matrix

Fictitious example for an organization with a VPN gateway, bastion, and monitoring host. The addresses `192.0.2.0/24`, `198.51.100.0/24`, and `2001:db8::/32` are **documentation-reserved ranges**; replace them with real addresses in deployment environments.

| Source | Destination | Service | Decision | Explanation |
|---|---|---|---|---|
| Bastion `192.0.2.10/32` | Router mgmt `10.20.0.1` | TCP 22 | Allow | Operations engineers via SSH |
| Bastion `192.0.2.10/32` | Firewall mgmt `10.20.0.2` | TCP 443 | Allow | Configuration interface |
| Automation `192.0.2.20/32` | Switch mgmt `10.20.0.3` | TCP 22 | Allow | Config backup with dedicated key |
| Monitoring `192.0.2.30/32` | Switch `10.20.0.3` | UDP 161 | Allow | SNMPv3 collection |
| Regular user VPN | `10.20.0.0/24` | All management ports | Deny | Not in operations group |
| WAN/Internet | `10.20.0.0/24` | All management ports | Deny | No direct management from Internet |
| All remaining sources | Management destinations | Management services | Deny | Default deny |

When devices have IPv6, equivalent IPv6 policies are required rather than creating IPv4 ACLs alone. General rule: **right source, right destination, right service, right purpose, right timeframe**.

## 4. Designing a Source-Restriction Architecture

### 4.1. Dedicated Management Network

Place management addresses on a dedicated management VLAN, VRF, or OOB network; route into them only from permitted points. Separating subnets shrinks reachability and simplifies ACLs.

```mermaid
flowchart LR
    U["Operations staff"] -->|MFA + conditional access| V["Management VPN/ZTNA"]
    V --> B["Controlled bastion"]
    A["Automation runner"] --> F["Management segmentation firewall"]
    M["Monitoring"] --> F
    B --> F
    G["User network / Wi-Fi / Internet"] -->|Deny| F
    F --> S["Management VLAN / VRF"]
    S --> R["Routers, Switches"]
    S --> W["Firewalls, VPNs, IDS/IPS"]
    S --> D["DNS servers & infra services"]
```

The diagram illustrates path control intent. “Deny” means packets are not forwarded to management endpoints, depending on actual firewall and routing placement. An OOB network should ideally have connectivity independent of the data plane to allow recovery when primary routing or firewall configs fail.

**Note:** a VLAN is only one segmentation building block. If routers/firewalls between VLANs have overly broad allow rules or a device leaves multiple management interfaces open, segmentation loses its intended effect. VRFs separate routing tables, yet still require controlling *route leaking* and access to local device services.

### 4.2. Bastion Hosts and VPN/ZTNA

A **bastion** centralizes management sessions. Its benefit is shrinking source lists on target devices: instead of allowing every staff laptop, only the bastion IP is allowed. It also enables MFA at the access layer, session management, logging, and file-transfer restrictions.

A **management VPN** provides an encrypted path for remote staff. Separate its privileges and IP ranges from regular user VPNs, enforce MFA, restrict target devices, and check device posture where appropriate. Connecting to the corporate VPN **does not automatically** grant permission to manage every switch or firewall.

**ZTNA** can authorize connections by identity, device state, application, and context instead of routing access to an entire subnet. However, legacy SSH/API services may still need a connector/bastion and destination ACLs. An “authorized users” policy in the IdP is only effective if direct paths to management services are closed.

### 4.3. Multi-Point Enforcement

| Enforcement Point | Example | Pros | Limits to Watch |
|---|---|---|---|
| **Segmentation firewall/ACL** | Ingress rules to management subnet | Blocks traffic before reaching multiple devices | Must guard bypasses, direct links, IPv6 |
| **Device ACL** | Restrict SSH sources on router VTY lines | Enforced directly on the protected asset | Does not automatically cover HTTPS, SNMP, and all interfaces |
| **Host firewall** | nftables / Windows Defender Firewall | Blocks right on the service host | Must coordinate with existing rules and exact interfaces |
| **Management service** | Bind SSH/API to management IP; built-in allowlist | Reduces listening interfaces | Not supported by every service |
| **Cloud security group / NSG** | Inbound from bastion/VPN to management ENI | Network control in front of workload | Easy to misconfigure via broad rules, multiple ENIs, public IPs |
| **Identity-aware proxy** | ZTNA, IAP, PAM gateway | Verifies identity/device/context | Must disable direct bypass paths |

Use multiple layers with clear purpose. For example, a segmentation firewall protects the management subnet; a router ACL serves as a secondary barrier if a network rule is misplaced.

## 5. Implementation Patterns for Common Environments

All configurations below are **illustrative**. Before applying, verify OS/firmware version, actual interfaces, backup access, and rollback procedure; execute within an appropriate maintenance window. Modifying firewall policies or management ACLs can immediately sever your current session.

### 5.1. Cisco IOS-Style Router/Switch: Restricting SSH on VTY

When needing to allow only bastion `192.0.2.10` and backup ops host `192.0.2.11` for SSH access:

```text
ip access-list standard MGMT-SSH-SOURCES
 permit host 192.0.2.10
 permit host 192.0.2.11
 deny any log
!
line vty 0 4
 transport input ssh
 access-class MGMT-SSH-SOURCES in
```

Meaning:

- `permit host` allows a single exact source IPv4 address.
- `access-class ... in` applies source restriction to incoming sessions on the configured VTY lines.
- `transport input ssh` restricts VTY protocols to SSH rather than Telnet.
- `deny any log` denies remaining sources; logging may be rate-limited depending on platform and version.

Devices may have additional VTY lines such as `line vty 5 15`; inspect and apply policy to **all** relevant VTY lines. This directive **does not** automatically protect web UIs, SNMP, or management APIs. IPv6 requires separate filtering per platform capabilities; never assume an IPv4 ACL blocks IPv6. SSH still needs proper authentication and authorization (AAA/RBAC, keys, logging).

Before and after applying, verify SSH status, VTY lines, active ACLs, and actual login sessions from both allowed and disallowed sources. Exact syntax varies across IOS, IOS XE, NX-OS, and other vendors.

### 5.2. Linux: Restricting Ingress with nftables

Suppose an infrastructure server has a dedicated management interface `mgmt0` and runs management SSH/HTTPS only there. Permitted IPv4 source is `192.0.2.10`, and permitted IPv6 source is `2001:db8:100::10`. The example below creates an illustrative table with an `input` chain:

```nft
table inet mgmt_guard {
    set allowed_admin_v4 {
        type ipv4_addr
        flags interval
        elements = { 192.0.2.10 }
    }
    set allowed_admin_v6 {
        type ipv6_addr
        flags interval
        elements = { 2001:db8:100::10 }
    }

    chain input {
        type filter hook input priority filter; policy accept;

        iifname "mgmt0" tcp dport { 22, 443 } ip saddr @allowed_admin_v4 accept
        iifname "mgmt0" tcp dport { 22, 443 } ip6 saddr @allowed_admin_v6 accept
        iifname "mgmt0" tcp dport { 22, 443 } counter drop
    }
}
```

The rules above block other sources **targeting TCP 22/443 via interface `mgmt0`**. They do not govern traffic on other interfaces, do not block other management services, and do not replace existing firewall policies. To ensure no bypass paths remain:

1. Bind management services solely to `mgmt0`'s IP if supported by the software, or add rules blocking management access on all other interfaces.
2. Integrate rules with the existing ruleset so other priority tables/chains do not produce unexpected outcomes; an `accept` in one base chain does not override drops in other nftables base chains.
3. Test IPv4, IPv6, user networks, WAN networks, and all inventoried management ports.
4. Save the configuration and maintain recovery via console or configuration management tools.

Use `nft -c -f <file>` to validate syntax of saved rulesets, run `nft list ruleset` to inspect active rules, and apply only with a backup access session ready. The example uses documentation IP ranges; substitute real IPs.

If the server also serves a **user HTTPS application** on the same port 443, do not copy this rule blindly or you may lock out app users. Bind web admin to a separate address/port and condition rules on **destination + interface + service**.

### 5.3. Firewalls/Security Appliances: Local-In Policy

For a firewall acting as gateway across multiple zones, distinguish:

- **Transit policy:** allows/blocks traffic passing *through* the firewall.
- **Local-in / management policy:** allows/blocks traffic destined *to the firewall itself* (e.g., SSH, HTTPS, SNMP, or config APIs).

A transit rule blocking Internet to the management subnet might not restrict HTTPS hitting the firewall's own WAN IP. Therefore, verify per-interface service toggles, admin-account trusted host lists, or local-in policies per device capability.

Design requirement example: only `10.10.30.5` (internal bastion) may open TCP 443 to `10.20.0.2` (firewall management IP); WAN ports have web admin disabled; SSH serves only the OOB network. For SNMP, only the monitoring host gets UDP 161, using SNMPv3 with appropriate view/role restrictions. Sending syslog to SIEM is **outbound traffic** (normally from device to collector), not a reason to open inbound management ports from anywhere.

### 5.4. Cloud Services: Security Groups, NSGs, and Private Management Paths

Example of an SSH-managed VM in a cloud network:

- Remove inbound rules allowing `0.0.0.0/0:22` and `::/0:22` if open.
- Allow TCP 22 only from the actual source IP of the bastion/VPN, or from the bastion's security group when the platform supports referencing and both resources are in valid scope.
- Prefer private connectivity, identity-controlled access services, or session-management solutions instead of assigning public IPs to managed hosts.
- Cross-check rules on all network interfaces and secondary paths such as peering, transit networks, or private endpoints.

Never assume a remote employee's external IP is the source IP seen by the workload: VPNs may assign internal IPs or perform SNAT. Confirm the **post-NAT source address at the rule enforcement point** before configuring allowlists.

### 5.5. Wi-Fi Controllers, DNS, and Monitoring Platforms

Different device and service classes have specific requirements:

| Target | Channels to Restrict | Operational Notes |
|---|---|---|
| Wi-Fi controller / AP | HTTPS, SSH, control APIs | Separate user SSIDs from the management VLAN; never expose admin UI on guest SSIDs |
| DNS server | SSH, zone-change UI/API, zone transfers where relevant | Do not confuse with DNS resolver service ports; zone transfer ACLs are separate policies |
| IDS/IPS sensor | SSH, web console, management API | SOC/bastion only; sensor telemetry to manager needs separate rules |
| VPN gateway | API/web admin, SSH | User VPN login portal and admin portal are two surfaces requiring separate protection |
| Hypervisor / virtualization | Web UI, SSH, API | Manage from jump host; restrict access from regular VM networks |
| SNMP agent | UDP 161 from monitoring system | Prefer SNMPv3 authPriv; allowed source IP does not replace encrypted auth |

## 6. Pitfalls That Cause Misaligned Allowlists

### 6.1. NAT Alters Source Addresses

When staff connect from the Internet over a VPN, target devices may see the VPN IP pool, concentrator SNAT IP, or bastion IP—not necessarily the laptop's public IP. Verify the **source address at the enforcement point** using logs, session tables, or authorized packet captures.

NAT can also make multiple users share one source IP. An IP allowlist proves only that traffic arrived via an authorized network path, **not who the individual user is**. Identity must still come from authentication and session logs.

### 6.2. IPv6 Is an Independent Management Path

Devices may carry global, ULA, or link-local IPv6 addresses, and SSH/HTTPS daemons may listen on `::`. Disabling or blocking IPv4 does not block IPv6. You should:

- List all IPv6 addresses and listening interfaces.
- Implement matching IPv6 rules, or disable IPv6 on management services if unused and permitted by environment policy.
- Test connectivity from unauthorized IPv6 sources.
- For link-local addresses, consider same-link reachability and local interface policies.

### 6.3. Dynamic IPs, DNS, and Shifting Sources

Do not automatically allowlist every new ISP IP just because it belongs to an employee's ISP. For engineers with changing home IPs, the right solution is usually a **management VPN/ZTNA** or a bastion with a stable address.

If using FQDNs as source conditions where firewalls support it, carefully examine DNS resolution timing, TTLs, failover, cache updates, and unauthorized DNS modification risks. Never assume a domain name equates to a static network identity.

### 6.4. Overly Broad Lists and Permanent Temporary Access

Common practices that introduce gaps:

- Allowing all of `10.0.0.0/8` simply because it is an internal range.
- Allowing all partner IPs when one engineer needs short-term support.
- Allowing a company-wide employee VPN into the management VLAN.
- Leaving temporary maintenance allowlists open without revocation.
- Controlling only the primary interface while missing secondary WAN IPs, IPv6, secondary APIs/ports, or OOB paths.

Assign every allow rule an owner, change ticket/request, justification, review date, and expiration date for temporary access.

## 7. Safe Deployment Process and Avoiding Self-Lockout

**Real risk:** a wrong ACL can sever SSH/HTTPS, preventing operations from fixing the device. Building recovery capability is therefore part of hardening.

### Phase A — Survey

1. List management ports/protocols and every listening interface/IP.
2. Document administrator and automation paths (post-VPN/NAT source IPs, destinations, ports).
3. Verify which accounts/groups genuinely need access; classify privileges by role.
4. Check dependent connections such as monitoring, backups, orchestration, and emergency ops accounts.
5. Prepare routing diagrams and an approved allow/deny matrix.

### Phase B — Prepare Rollback

- Back up current configurations and verify restoration capability.
- Establish console/OOB or a backup management session **independent of the rule about to change**.
- Use **commit confirmed / rollback timers** if supported by the platform and well understood.
- Prepare exact recovery commands, responsible owners, and abort criteria beforehand.
- For cloud, ensure a controlled emergency access path (e.g., console/session access) exists before narrowing security groups.

### Phase C — Layered Rollout

1. Establish stable management sources (bastion/VPN subnet/automation/monitoring).
2. Test valid connections from each source, verifying authentication and logging.
3. Add explicit allow rules for genuinely required sources, destinations, and services.
4. Apply denies where the management plane is controlled; avoid accidentally blocking the data plane or user DNS/VPN.
5. Audit IPv6, secondary interfaces, APIs, and bypass paths.
6. Save changes after confirming both authorized paths and blocked paths.

Run port scans, logins, or connectivity checks strictly within authorized assets/networks and under organizational change control.

## 8. Policy Testing and Acceptance Criteria

Testing must include **positive tests** (valid sources still connect) and **negative tests** (invalid sources are blocked). Both are mandatory to avoid falsely concluding “secure” when a device actually lost connectivity due to a routing or service failure.

| Test ID | Test Source | Service/Target | Expected | Evidence to Save |
|---|---|---|---|---|
| T1 | Permitted bastion | Router management SSH | Succeeds after auth | Session log, user, IP, timestamp |
| T2 | Host in office VLAN | Router management SSH | Cannot connect | Deny log/ACL counter; test from known source |
| T3 | Permitted bastion | Firewall web admin HTTPS | Connects via TLS | Target URL, TLS, account log |
| T4 | Guest network/WAN | Firewall HTTPS admin | Blocked | Rule hit or firewall log |
| T5 | Monitoring | SNMPv3 to switch | Queries with right role | SNMPv3 audit, source IP |
| T6 | Non-monitoring host | SNMP to switch | Blocked | Deny log/counter |
| T7 | Unauthorized IPv6 | Management SSH/HTTPS | Blocked | IPv6 rule and test output |
| T8 | Automation runner | Required API/SSH | Operates normally | Backup/job logs, service account |
| T9 | WAN / secondary mgmt IP | Any management port | Closed per policy | Listener and policy checks |
| T10 | Emergency console/OOB | Backup admin path | Remains usable | Recovery test record |

Illustrative commands from an **authorized test host**:

```bash
# Check whether a TCP connection opens to the SSH port.
nc -vz -w 3 10.20.0.1 22

# Check TLS certificate and management HTTPS connection.
curl -I --connect-timeout 3 https://10.20.0.2/

# SSH test from bastion; use only provisioned accounts.
ssh -o ConnectTimeout=5 admin@10.20.0.1
```

Interpret results in context:

- `Connection refused` may mean the service is not listening, not necessarily that an ACL blocked it.
- `Timeout` may reflect firewall filtering, routing failure, or a powered-off host.
- A web `401/403` response shows traffic reached the application, which may **fail** network-reachability blocking requirements.
- Failing login while seeing an SSH/HTTPS prompt still proves the service is reachable from the test source.

To confirm policy, combine client test results, counters/rule logs on the blocking device, routing tables, and target service logs. Never rely on a single error code.

## 9. Ongoing Operations, Alerting, and Reviews

Post-deployment, management source policies must be managed as lifecycle assets:

| Signal | Possible Meaning | Response |
|---|---|---|
| Repeated denied connections from same source | Service scanning, misconfiguration, unauthorized source | Analyze source, rate, path, and context |
| Successful login from new IP within allowlist | Bastion/NAT change or anomalous session | Cross-check VPN session, user, ticket, and asset |
| Allowlist rule suddenly widened | Legitimate change or misconfiguration | Check change request, actor, and scope |
| Multiple devices suddenly lose telemetry | SNMP/API blocked after update | Check policies, monitoring source, and NAT |
| Web admin appears on WAN | Service listening on unexpected interface | Disable listener, block local-in, re-verify externally |
| Off-hours management access | Maintenance activity or account abuse | Correlate IdP/VPN/bastion logs, verify change |

**Logs should capture:** UTC-normalized timestamps, actual source IP at the control point, destination, port/protocol, allow/deny action, interface/zone, rule ID, user or session ID if available, and policy change rationale. Correlate VPN, bastion, AAA, firewall, and SIEM logs to trace from network address back to the human actor.

You do not need to log every dropped packet at high rates if it floods storage or degrades performance. Use counters, sampling/rate limiting, and threshold alerts. However, rule-change logs and successful management sessions must remain detailed enough for audits and incident investigations.

**Periodic reviews:** confirm owners of every allow rule, retire unused IPs, check new devices/addresses, IPv6, and secondary ports. A rule that is valid today can become dangerous if a subnet is repurposed or a bastion falls out of management.

## 10. Practical Scenario: Securing Branch Firewall Management

An organization operates a branch firewall, guest Wi-Fi, staff LAN, user VPN, and an operations bastion. Incident responders discover the firewall's HTTPS admin interface also listens on its WAN IP. Current rules accept TCP 443 from several ranges, including the user VPN.

**Business requirements:** remote admins access the firewall via management VPN and bastion; monitoring still polls status via SNMPv3; staff LAN, guest Wi-Fi, and the Internet must not reach the admin UI.

**Proposed design:**

1. Assign a dedicated management IP to the firewall in the management VLAN/VRF and serve HTTPS admin only there.
2. Disable web admin on the WAN interface if supported; apply local-in/management ACLs permitting only the bastion to the management IP on TCP 443.
3. Restrict SSH (if genuinely needed) to the bastion or OOB; open UDP 161 solely from monitoring using SNMPv3.
4. Enforce MFA on the management VPN, granting access to the bastion; regular user VPN groups have no route/policy to the management VLAN.
5. Set default deny for all other sources at enforcement points; verify IPv6 and all secondary interfaces.
6. Test connectivity from bastion, user VPN, LAN, guest Wi-Fi, and external networks; save logs/counters and outputs.
7. Configure alerts for new local-in rules, anomalous admin logins, or connections to management ports from unauthorized zones.

**Analyzing an emerging event:** after closing WAN HTTPS, an engineer working from home can no longer log in directly via the public IP as before. That is the intended policy outcome. The valid path is management VPN → bastion → firewall's private management IP, with identity checks at each layer. If SNMPv3 monitoring also drops out, check the source IP observed by the firewall, port/protocol, routes, rules, and SNMPv3 settings; never reopen UDP 161 to all sources as a quick workaround.

### Scenario Completion Criteria

- Path map exists from authorized management sources to target devices.
- Clear source–destination–service matrix exists with positive and negative test results.
- No direct management interfaces remain on WAN or user networks outside approved needs.
- IPv4/IPv6, VPN/NAT traversal, automation, and monitoring cases have all been accounted for.
- Console/OOB and tested rollback plan exist.
- Management access logs and ACL changes trace back to the executing person/tool.

## 11. Common Mistakes and Self-Check

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Using strong passwords without source restriction | Services remain exposed to scanning and exploits from anywhere | Narrow network reachability and enable MFA/AAA |
| Filtering only on transit firewalls | Management UI on the firewall itself may stay open | Inspect local-in policies and per-interface listeners |
| Securing only SSH | Web UI, API, and SNMP remain exposed | Inventory every management service |
| Allowing entire user subnets | Compromised user hosts can reach management | Allow only required bastions, runners, and monitoring |
| Creating only IPv4 ACLs | IPv6 becomes a bypass path | Control both IP families and all interfaces |
| Writing rules using pre-NAT IPs | Valid sources blocked or unintended sources allowed | Verify IPs at the enforcement point |
| Skipping backup management path checks | Loss of config access after a bad ACL | Console/OOB, commit confirmed, rollback |
| Confusing timeouts with blocks | Could be routing failures or host down | Corroborate with counters/logs and multi-source tests |
| Failing to revoke temporary access | Partners keep access after maintenance ends | Attach tickets, expirations, and periodic reviews |

### Self-Check Questions

1. Why can an IP address on an allowlist never replace administrator authentication?
2. What is the difference between a firewall transit rule and a local-in rule? Give an example.
3. A device runs SSH on IPv4 and HTTPS on IPv6. Is an IPv4 ACL restricting SSH sufficient?
4. Why should policy permit the bastion IP rather than the entire user VPN pool?
5. When a VPN performs SNAT, which address must be entered into the destination firewall's source ACL?
6. How would you verify that a management port is genuinely blocked by an ACL rather than the service simply being stopped?
7. What preparations prevent locking yourself out of management when modifying rules?
8. Propose a matrix for a bastion, automation runner, and SNMP monitoring managing switches and firewalls.

**Design exercise:** write a 6–10 rule matrix protecting a fictitious management VLAN, presenting source, destination, protocol/port, rationale, expiration, logging, and test plan. Then describe how to respond if an engineer's laptop is compromised while still holding an IP in the management VPN range; your answer should show coordination across network controls, identity, authorization, and monitoring.

Restricting management sources is a measurable attack-surface reduction control: authorized people and devices become explicit, unintended paths are blocked, and every management session becomes traceable. To be truly effective, the policy must cover every management path and interface while preserving operability and incident recovery.
