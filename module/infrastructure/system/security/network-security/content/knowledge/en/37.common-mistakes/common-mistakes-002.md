# Opening Ports to Troubleshoot Incidents and Forgetting to Close Them

In network security operations, a connectivity incident is sometimes resolved by temporarily opening a port on a firewall, security group, router, or host firewall. If this change has no **expiration and revocation mechanism**, temporary access can persist for weeks or months after the incident has ended. This is a common misconfiguration, especially dangerous for management ports, databases, and services intended solely for internal networks.

This lesson belongs to the **Common Mistakes** chapter of the **SECURITY_NETWORK_SECURITY** module. Knowledge of network segmentation, firewalls, VPNs, IDS/IPS, DNS management, Wi-Fi, and cloud infrastructure all applies: a seemingly small exception can create a path bypassing multiple designed layers of defense.

**Opening scenario:** At 22:00, an engineer cannot SSH to an application server to troubleshoot an error. To resolve it quickly, the operations team adds a rule allowing TCP 22 from `0.0.0.0/0` to the server. By 23:00, the service has recovered; the ticket is marked resolved, yet the rule remains. The next day, the SSH port is still reachable from the Internet even though it was only needed for a brief maintenance session.

The problem is not setting up temporary access to support operations when genuinely required. The problem is that the access **is not scoped narrowly enough, is not tied to a lifecycle, and is not verified as revoked**.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish between a **listening service**, a **port permitted by policy**, and a **service reachable from a specific source**.
2. Explain the pathways by which a temporary open rule becomes a long-term attack surface.
3. Design network exceptions with **owner, ticket, scope, expiration, stop conditions, monitoring, and rollback**.
4. Choose the least-privilege troubleshooting option, such as management VPN, bastion, console, or session manager.
5. Read and verify firewall policies, NAT, security groups, host firewalls, IPv4/IPv6, and secondary access paths.
6. Execute a port-closure procedure and **re-test from both permitted and unauthorized sources**.
7. Detect overdue exceptions through inventory, policy reviews, change alerts, and configuration reconciliation.
8. Produce incident reports and evidence sufficient to improve change management processes.

## 2. Understanding Correctly: What Does "Opening a Port" Mean?

In operational language, "opening a port" is often used for several distinct technical actions. Distinguishing them accurately helps assess risk precisely and prove closure.

| Action | Example | Practical Consequence |
|---|---|---|
| **Starting a listening service** | SSH daemon binds TCP 22; database binds TCP 5432 | The process can accept connections on the corresponding address/interface |
| **Adding an allow rule on a firewall** | Allowing TCP 22 from a subnet to a server | Matching traffic can pass through this control point |
| **Opening a security group/NSG** | Inbound TCP 3389 from Internet to a VM NIC | The cloud-layer network path permits traffic per rule scope |
| **Configuring NAT/port forwarding** | Public TCP 8443 forwarded to internal IP TCP 443 | Creates a mapping path to an internal service |
| **Publishing a route/Ingress/load balancer** | Exposing an internal backend on a public hostname | An endpoint becomes reachable through a proxy/LB even without a public IP on the host |
| **Allowing a port on the appliance itself** | Enabling HTTPS management on a firewall's WAN interface | Increases the **management plane** surface, distinct from transit forwarding |
| **Creating VPN/ZTNA access** | Support group granted access to target subnet/port | Opens an additional access path after initial authentication |

An "open" port in probe results from a specific source means the tester **observed a response** consistent with a listening service under the test conditions. It does not prove the port is reachable from every source. Likewise, a "filtered" state could be caused by a firewall, routing, or a down network; it cannot yet be confirmed as properly closed by the intended policy.

**Three layers must align before concluding:**

1. **Listener:** which IP/interface is the service listening on?
2. **Reachability:** do routing, NAT, VPN, LB, and access rules allow the specific source to connect to the listener?
3. **Authentication/authorization:** if the connection succeeds, who has permission to use the functions inside?

Strong protection requires combining all three. Changing the SSH port from 22 to a higher port does not automatically make the service secure, nor does it replace source restrictions or authentication.

## 3. Why Are Temporary Rules Forgotten?

### 3.1. Incident Response Pressure

When a service is failing, on-call teams tend to optimize for **time to recovery**. If the root cause is not yet identified, they may widen sources, ports, or destinations to "rule out the firewall." Once the service works again, policy restoration is skipped because it is not on the ticket-closure checklist.

Common examples:

- Opening SSH/RDP for direct vendor access, then failing to revoke after maintenance.
- Temporarily allowing the entire employee VPN network to management ports, then forgetting to restrict it again.
- Opening TCP 443 to the firewall management interface on WAN because the admin VPN is down.
- Widening a database rule from one application subnet to `any` to test connectivity.
- Temporarily disabling inspection/WAF or switching IPS to bypass mode, then closing only the application ticket and forgetting the security change.

### 3.2. Divergence Between Management Systems

A rule created in an emergency web UI while primary infrastructure uses IaC may not appear in the original change request. A security group edited directly in the console can diverge from Terraform configuration. A firewall with an HA pair, multiple policy packages, or rules across multiple zones can cause operations to close only **one copy** of the open permission.

Sources of configuration drift can include:

- Manual operations not recorded in Git/IaC.
- Permissions granted through IAM/SG groups or object groups that the responder overlooks.
- Independent NAT rules, local-in policies, ACLs, or host firewalls.
- An IPv6 path, site-to-site VPN, or private endpoint missing from inventory.
- A rule disabled on one node while the peer node still enforces it.

### 3.3. Lack of Owner and Expiration Time

A ticket saying "temporarily open port 22" provides far too little data. Without knowing **for whom**, **to where**, **for how long**, **who revokes it**, and **how to verify**, the next shift engineer cannot safely wrap up the work.

**Root cause:** exceptions are managed as isolated configuration actions rather than **permissions with a lifecycle**: create → use → expire → revoke → verify.

## 4. Security Impact and Risk Scope

### 4.1. Expanding the Attack Surface

A port reachable from unintended sources can create opportunities for:

- Discovering listening services and software versions.
- Trying leaked credentials or guessing passwords.
- Exploiting unpatched vulnerabilities in SSH, RDP, VPN, web admin, APIs, or databases.
- Unauthorized access using still-valid contractor accounts.
- Lateral movement from user or partner networks into management and data zones.
- Sending excessive traffic to services lacking rate limiting or resource controls.

Not **every open port has been exploited**, and specific port numbers are not automatically vulnerabilities. Risk depends on service type, version, exploitability, authentication, permitted sources, detection capability, and asset value.

### 4.2. Examples of Sensitive Ports

| Service | Common Port | Why Caution Is Needed When Opening Temporarily |
|---|---|---|
| SSH | TCP 22 | Shell/admin access surface; requires source and identity restrictions |
| RDP | TCP/UDP 3389 depending on deployment | Desktop session and system resource access |
| Web management | TCP 443, 8443, or custom port | May allow modifying appliance configuration |
| PostgreSQL | TCP 5432 | Database interface typically needed only by applications |
| MySQL | TCP 3306 | Data and query execution privileges |
| Redis | TCP 6379 in common configs | Cache service may store sensitive data; requires auth/TLS/policy |
| SNMP | UDP 161 | Status collection; use SNMPv3 and collector allowlists |
| DNS | UDP/TCP 53 | May be a service that **must serve many sources**; separate resolver/authoritative and admin |
| VPN | Product-specific ports, e.g., UDP 500/4500 for IPsec NAT-T | Remote access and tunnel security service; do not modify arbitrarily |
| Debug/metrics | App-configured ports | Internal endpoints can leak config/trace/health data |

**Note:** port numbers are common examples only and are not enough to determine actual function. Applications can change ports, use proxies, or multiplex routes over TCP 443. Assessments must be based on the **actual service**, not just a list of port numbers.

### 4.3. Path-Based Risk

```mermaid
flowchart LR
    X["Internet / partner network"] --> E["Router / WAN firewall"]
    U["User VPN"] --> E
    E --> N["NAT / Load balancer / proxy"]
    N --> H["Host firewall"]
    H --> A["SSH / Web admin / DB"]
    M["Approved bastion"] --> E
    S["SIEM / monitoring"] -.-> E
    S -.-> H
    S -.-> A
```

If the WAN firewall blocks external sources while the host firewall still opens TCP 22, that may align with an administrative requirement **only via bastion**. However, if NAT or VPN creates an alternate path, the WAN firewall policy is not the sole protective layer.

Distinguish **paths to the firewall appliance itself** (*local-in*, management plane) from **paths through the firewall** (*forward/transit*). Blocking transit from WAN to a server does not necessarily close the firewall's own web admin on the WAN IP.

## 5. How Should Access Scope Be Described?

An exception must include at minimum **source, destination, service, action, expiration, purpose, owner, and verification method**.

### 5.1. Bad vs. Better Example

Suppose troubleshooting is required on an internal server `10.20.30.12`:

| Component | Overly Broad Rule | Controllable Restricted Rule |
|---|---|---|
| Source | `0.0.0.0/0` | Bastion `10.20.10.10/32` |
| Destination | Entire subnet `10.20.30.0/24` | Single host `10.20.30.12/32` |
| Service | `any` | TCP 22 |
| Action | Indefinite allow | Time-bound allow tied to ticket |
| Identity | Long-lived shared account | Individual/temporarily provisioned account, MFA at VPN/bastion when supported |
| Visibility | Logging disabled | Access logs, rule hits, alerts on unexpected sources |
| Revocation | No accountable owner | Named owner; expiry and closure verification step |

Addresses in the table are simulated internal examples. For source addresses passing through VPN/NAT, use **the source address actually seen by the enforcing device**; do not assume an external laptop's IP reaches the host unchanged.

### 5.2. Time-Bounded Opening

An exception reading "until resolved" is not a clear operational expiration. Record a UTC timestamp, e.g. `expires_at_utc: 2026-12-01T02:00:00Z`, the responsible monitor, and the action at expiry.

Ideally, **the provisioning workflow binds the revocation schedule upfront**. If the platform does not support native TTL, use a scheduled job/IaC automation with an owner, permissions, and alerting; do not assume a firewall, security group, or ACL automatically deletes a rule at expiration simply because the rule description contains an "expires" field.

### 5.3. Opening the Proper Administrative Path

When SSH/RDP access is required, prefer pre-designed paths:

1. Console or out-of-band (OOB) when rescue operations are required.
2. Management VPN or ZTNA with MFA, identity, and device policies.
3. Bastion/jump host with a fixed IP, least privilege, and auditing.
4. Cloud session-management service requiring no inbound SSH/RDP when properly deployed.
5. Direct exception from a specific source IP only when no valid alternative exists and it has been approved.

Do not allow every employee on the VPN into the management network just because one engineer needs to fix one server. Nor should an allowlisted IP be treated as proof of the actor's identity.

## 6. Lifecycle-Based Exception Design

### 6.1. Recommended States

```mermaid
flowchart TD
    A["Incident / maintenance need"] --> B["Identify minimum flow to open"]
    B --> C["Approval, owner, expiry, rollback"]
    C --> D["Apply narrow rule and log"]
    D --> E["Test required path; monitor"]
    E --> F{"Completed or expired?"}
    F -->|"No, valid reason remains"| G["Evaluate extension with approval and new expiry"]
    G --> E
    F -->|"Yes"| H["Revoke exception across enforcement points"]
    H --> I["Verify prohibited and valid paths"]
    I --> J{"Closed properly?"}
    J -->|"No"| K["Investigate drift/NAT/IPv6/sessions, remediate"]
    K --> I
    J -->|"Yes"| L["Update ticket, inventory, and evidence"]
```

Useful states: `REQUESTED` → `APPROVED` → `ACTIVE` → `EXPIRING` → `REVOKED` → `VERIFIED_CLOSED`. If the impact is unclear or logs cannot be obtained, use `INVESTIGATE` instead of prematurely confirming closure.

### 6.2. Minimum Exception Request Form

| Field | Purpose | Example |
|---|---|---|
| `change_id` | Link to ticket | `INC-2026-042` |
| `asset_id` / `zone` | Identify asset/zone | `app-node-12 / application` |
| `source` | Source **at the rule enforcement point** | `10.20.10.10/32` |
| `destination` | Target IP/service | `10.20.30.12/32` |
| `protocol` / `port` | Restrict to actually required port | `tcp / 22` |
| `purpose` | Incident and planned remediation commands | "Check service error after deploy" |
| `owner` / `approver` | Implementation/approval accountability | `network-ops / security-oncall` |
| `valid_from_utc` | Start timestamp | `2026-12-01T00:00:00Z` |
| `expires_at_utc` | Expiration timestamp | `2026-12-01T02:00:00Z` |
| `enforcement_points` | Layers to modify and re-verify | Firewall policy, host ACL |
| `monitoring_ref` | Dashboard/logs to watch | Rule hit + AAA audit |
| `rollback_ref` | Configuration restoration procedure | `RBK-2026-042` |
| `verification_ref` | Proof of revocation | `TEST-2026-042` |

**Do not** put passwords, private keys, API tokens, or secret configuration data into tickets. Use only references to controlled storage.

### 6.3. Mandatory Controls in the Workflow

- **Requestor** explains the incident and actual requirement.
- **Approver** reviews scope and approves the exception for a short window.
- **Implementer** records full rule IDs, before/after configuration, and deployment locations.
- **Monitoring system** tracks expiration, administrative events, and connection behavior.
- **Ticket closer** verifies the rule has been revoked; not merely that the application error stopped.

In small teams, one person may wear multiple hats if allowed by process, but sensitive changes should have an independent check, especially for management ports or critical data.

## 7. Declarative Configuration Example for Managing Temporary Access

An **illustrative** policy record, not syntax applied directly to a device:

```yaml
exception_id: "TEMP-NET-2026-042"
change_ticket: "INC-2026-042"
service_owner: "Application Operations"
security_approver: "Security On-call"
environment: "staging"
purpose: "SSH check during configuration recovery"
enforcement:
  device: "segmentation-firewall"
  direction: "ingress-to-application-zone"
  source_cidr: "10.20.10.10/32"
  destination_cidr: "10.20.30.12/32"
  protocol: "tcp"
  destination_port: 22
  action: "allow"
lifecycle:
  valid_from_utc: "2026-12-01T00:00:00Z"
  expires_at_utc: "2026-12-01T02:00:00Z"
  revoke_method: "approved-change-workflow"
  owner_ack_required: true
evidence:
  prechange_policy_ref: "POLICY-SNAPSHOT-041"
  firewall_log_ref: "SIEM-QUERY-042"
  rollback_ref: "RBK-2026-042"
  closure_test_ref: "TEST-2026-042"
state: "APPROVED"
```

The YAML example is **metadata** for lifecycle management. It does not automatically enforce deny or delete the rule at expiry. Enforcement requires the corresponding change/IaC/firewall orchestration system, proper separation of duties, and confirmation that the result was applied on the actual device.

### 7.1. Idempotency and Error Handling in Automated Revocation

If automating rule closure at `expires_at_utc`, the workflow should:

1. Verify the exact **rule ID, policy version, and ticket** to avoid deleting a similarly named rule by mistake.
2. Perform an idempotent revoke/update; if already revoked, record that the desired state is reached.
3. Confirm the configuration is committed and distributed to all relevant nodes/devices.
4. Check access path status after the change; if still reachable due to another rule, do not confirm closure.
5. Report errors and escalate alerts to on-call personnel if the API, device, or change system fails.
6. Never auto-extend indefinitely just because the application has not "closed the incident."

When a rule references shared object groups, do not delete an object used by other business rules. Distinguish **deleting a temporary exception** from deleting shared resources.

## 8. Paths Easily Missed When Closing Ports

### 8.1. IPv4 and IPv6

An IPv4 rule for `0.0.0.0/0` and an IPv6 rule for `::/0` are two separate scopes. Closing an IPv4 rule does not close a service listening on IPv6. A process binding `::` may accept IPv6, and whether IPv4-mapped addresses are handled depends on OS/configuration.

Review:

- Interfaces and IPs on which the service listens.
- Allow/deny rules for each address family.
- Public IPv6, ULA, link-local, and routes able to reach the service.
- Policies on edge firewalls, cloud SGs, and host firewalls, including IPv6.
- Public/private/hybrid paths reaching the same endpoint.

### 8.2. NAT, Load Balancers, Reverse Proxies, and CDNs

A public port 8443 may NAT to internal port 443. Closing TCP 443 on the public IP may be **unrelated** to the published TCP 8443 ingress path. Conversely, a service can be exposed via HTTPS ingress/reverse proxy even when the host has only a private IP.

To verify, trace the **destination at each layer**:

```text
Client:203.0.113.25:xxxxx
       |
       v
PublicIP:8443 (NAT / LB / proxy)
       |
       v
PrivateIP:443 (web management)
```

`203.0.113.0/24` belongs to documentation-reserved ranges; example IPs are not intended to identify any real-world system.

When a proxy sits in front of an application, source-IP-based policies must specify which device observes the true client IP, proxy IP, or post-SNAT IP. Headers such as `X-Forwarded-For` are trustworthy only if emitted by a trusted proxy with a properly configured trust boundary; client-supplied headers from the Internet must never be used to grant administrative privileges.

### 8.3. Transit vs. Local-In Firewalls

Two different questions:

- "Can an Internet source pass **through** the firewall to reach an internal server?"
- "Can an Internet source connect to HTTPS/SSH ports on the **firewall itself**?"

Policies protecting transit traffic may not affect management services on the appliance itself. When temporarily opening firewall web admin, check local-in policies, account trusted hosts, and listener/interface bindings; upon closing, revoke the exact mechanism used.

### 8.4. HA, Multi-Zone, and IaC Configurations

An environment with two HA firewalls, multiple cloud zones, or instances sharing a security group can have **multiple enforcement points**. When closing:

- Verify configuration is synced, committed, and applied properly on active/standby nodes as needed.
- Confirm the rule in Git/IaC will not be recreated by the next deployment.
- Read the effective policy rather than relying solely on a single declarative file diff.
- Check security group/NSG attachments on other resources in the same group.
- Check origin/bypass paths alongside WAF/CDN or VPN.

**"Deleted in the UI" is not enough** if a controller can re-push the old rule or a parallel path remains open.

## 9. How to Inventory Existing Exceptions

### 9.1. Gathering Evidence from Multiple Sources

| Data Source | What Can Be Found | Source Limitations |
|---|---|---|
| Firewall policy export | Allow/deny rules, zones, sources, destinations, services, schedules | Does not prove the rule still matches on the actual path |
| Firewall session/hit logs | Actual sources, sessions, match counts | Counters can reset; some records are sampled |
| NAT/LB/Ingress | Published ports, backends, listeners, and routes | Can create paths outside traditional firewall rule lists |
| Security group/NSG | Rules per NIC/resource | Effective policy also depends on NACLs, routes, and network firewalls |
| Host firewall/OS | Listeners and rules enforced directly on the host | Cannot see the entire edge path |
| VPN/ZTNA/bastion | Who was granted access paths; which sessions were used | Cannot conclude the target service is closed if other paths remain |
| IdP/AAA/PAM | Users, groups, logins, tokens/sessions | Does not cover local accounts or credentials outside the IdP |
| CMDB/change tickets/IaC | Owner, purpose, deadline, revocation plan | Data may be stale or out of sync with runtime |
| SIEM/IDS/IPS | Scan indicators, connections, and policy changes | Silent alerts do not prove absence of risk |

### 9.2. Priority Inspection Filters

Compile a list of exceptions that:

- Allow `0.0.0.0/0` or `::/0` to management, database, or debug ports.
- Were created as *temporary*, *troubleshooting*, or *hotfix* with **no expiration**.
- Have passed `expires_at_utc` without revocation evidence.
- Lack an owner/ticket or clear application need.
- Have duplicate rules, broader rules above them, or overlapping policies.
- Are marked `DISABLED` in tickets yet remain `ENABLED` on the appliance.
- Differ from the Git/IaC baseline.
- Show traffic from sources outside the support plan.

**Do not automatically delete every rule with hit = 0.** A backup rule may be used only in DR drills; a rule may have had its counters reset after a reboot; a zero-hit deny rule may still be needed. This lesson focuses on **temporary open exceptions** and permissions lacking valid justification, verified via owner and change history.

## 10. Post-Incident Port Verification and Closure Procedure

### 10.1. Step 1: Confirm Objective

Before revocation, confirm the troubleshooting task is complete, the responder has ended their session, the application operates normally, and any scheduled jobs/automation relying on the rule have been reviewed.

If access is still needed, prioritize transitioning to a standard management path or extending **with approval and a new explicit expiration**. Never leave a state of "not done yet, so keep it indefinitely."

### 10.2. Step 2: Capture Pre-Change Configuration

Record:

- Appliance name, version/config revision, rule ID, position in policy.
- Source–destination–protocol–port, IPv4/IPv6, and associated NAT mappings.
- Pre-change firewall/SG/host policies, owner, and ticket.
- Active sessions, deny/allow logs, and recent access sources.
- Evidence that normal functionality works over the legitimate access path.

Retain configuration backups for rollback if needed, and avoid exposing secrets in tickets.

### 10.3. Step 3: Accurately Revoke the Exception

Depending on the platform, actions may include:

- Deleting/disabling the temporary allow rule in the exact policy; commit and deploy.
- Revoking the security group/NSG ingress rule tied to the temporary source/destination/port.
- Removing temporary DNAT/port-forward mappings or public listeners used only for support.
- Disabling debug services or rebinding them to protected management IPs.
- Removing temporary VPN/ZTNA/PAM group permissions and revoking separately issued sessions/credentials.
- Re-syncing IaC so future deploys remain in the closed state.

On stateful firewalls, deleting an allow rule may affect only **new connections**; already-established TCP sessions can persist in the session table depending on implementation. If the goal is immediate termination of access, check session-clearing policies and revoke credentials/sessions **under proper control**.

### 10.4. Step 4: Verify Valid Connectivity and Blocked Connectivity

Run tests from the appropriate authorized vantage points:

1. From the **bastion/valid management source**, confirm the standard path still works.
2. From the **source previously granted temporary access and now invalid**, confirm new connections cannot be established.
3. If there was Internet exposure, probe from an **external network within test scope**.
4. Test **IPv4 and IPv6**, alternate hostnames/routes, port forwards, and load balancers separately.
5. Check firewall deny logs, rule hits/counters, actual config state, and destination listeners.
6. Confirm existing open sessions have expired if immediate revocation is required.

Do not accept `Connection timed out` as sole proof. Timeouts can happen because the host stopped, DNS failed to resolve, the network broke, or another ACL intervened. Prove the policy block at the **intended enforcement point**.

### 10.5. Step 5: Update Records

Mark `VERIFIED_CLOSED` only when you have:

- Configuration evidence that the rule was revoked at all relevant points.
- Test showing new connections are blocked from unauthorized sources.
- Test showing legitimate connections still succeed.
- Logs/counters or policy evidence confirming state.
- UTC timestamp, tester identity, results, and any remaining exceptions.
- Ticket/CMDB/IaC synchronized with runtime state.

If tests fail, record `INVESTIGATE` or `FAILED_CLOSURE`, detail the findings, and continue remediation. Do not cover it up because the application ticket is complete.

## 11. Safe Verification Tools in Practice

The commands below are for **labs or managed/authorized assets in test scope**. Checks generate minimal connection volume; never run wide scans or password guessing to prove a port is open.

### 11.1. Checking Listeners and Firewall on Linux

```bash
# Listening services (appropriate privileges needed to view processes).
sudo ss -lntup

# View active nftables policy with rule handles.
sudo nft -a list ruleset

# If the system uses iptables:
sudo iptables -S

# Check IPv6 if the host uses ip6tables:
sudo ip6tables -S

# Check route to an internal address.
ip route get 10.20.30.12
```

**Explanation:** `ss` shows local listeners, not Internet reachability. `nft` or `iptables` shows host policy, but upstream firewalls and NAT still require inspection. On many Linux distributions, `iptables` may be a compatibility frontend to nftables; in operations, verify the actual active ruleset rather than guessing from command names.

### 11.2. Checking Connectivity from an Authorized Client

```bash
# Test TCP 22 to a lab machine in scope.
nc -vz -w 3 10.20.30.12 22

# If a test web admin exists, check HTTP headers and TLS over a valid path.
curl -I --connect-timeout 3 --max-time 5 \
  https://admin.example.internal/

# Single authorized TCP port test on a single lab host:
nmap -sT -Pn -p 22 10.20.30.12
```

- An `open` result from nmap describes only **the view from that probe vantage point**.
- A `closed` result usually means the destination was reached, with no listener responding on that port during the test.
- A `filtered` result may indicate network policy or no response received; confirm via logs/rules.
- With HTTP 401/403, the client **reached** the application or proxy, so the port cannot be considered closed at the network layer if the goal is preventing reachability to the service.

Example names and addresses must be replaced with authorized lab/target endpoints; do not assume they exist in your system.

### 11.3. Read-Only Inspection of Cloud Security Groups

Example AWS CLI query for a security group **identified in an authorized account and region**:

```bash
aws ec2 describe-security-group-rules \
  --filters Name=group-id,Values=sg-EXAMPLE \
  --region ap-southeast-1 \
  --query 'SecurityGroupRules[*].[SecurityGroupRuleId,IsEgress,IpProtocol,FromPort,ToPort,CidrIpv4,CidrIpv6,Description]' \
  --output table
```

`sg-EXAMPLE` is a placeholder to replace with an actual ID. This command is **read-only** and does not delete permissions. Do not check rules on only one security group if the NIC/load balancer has other security groups attached; evaluate effective union, routes, network ACLs, and corresponding network firewalls. Adding a "temporary" description in an SG **does not cause a rule to auto-expire**.

### 11.4. Recording Results per Path

```text
TEST-01 | Bastion -> SSH host     | ALLOW expected | PASS
TEST-02 | User VLAN -> SSH host   | DENY expected  | PASS
TEST-03 | External test -> SSH    | DENY expected  | PASS
TEST-04 | IPv6 external -> SSH    | DENY expected  | PASS
TEST-05 | Web admin via WAN LB    | DENY expected  | PASS
TEST-06 | App HTTPS normal        | ALLOW expected | PASS
```

**PASS** applies only when logs/counters or other evidence at the enforcement point confirm the result. In many environments, an IPv6 test source or external vantage point is unavailable; in such cases record `NOT_TESTED` and the verification limit—do not fill in PASS by assumption.

## 12. Practice Scenario: SSH Rule Forgotten for Three Weeks

### 12.1. Simulated Timeline

An enterprise operates a segmentation firewall, employee VPN, management bastion, SIEM, and internal applications. Below is a simulated scenario illustrating change management failure:

| Timestamp | Event |
|---|---|
| 2026-11-01, 22:00 UTC | Operations team encounters an SSH error from bastion to application server |
| 2026-11-01, 22:10 UTC | Temporary rule added for TCP 22 from `0.0.0.0/0` to management IP over a public path |
| 2026-11-01, 23:20 UTC | Application recovers, ticket closed; rule has no expiry and is not revoked |
| 2026-11-20, 09:00 UTC | Security review discovers a new rule without owner/expiry |
| 2026-11-21, 01:00 UTC | Team verifies standard management path and prepares revocation |
| 2026-11-21, 02:00 UTC | Rule deleted, external/IPv4/IPv6 tested, and ticket updated |

The interval from 2026-11-01 to 2026-11-21 is **20 days**; it does not itself confirm an intrusion occurred. Actual exposure depends on reachability, listeners, connection logs, patch status, and authentication. If abnormal successful logins occurred during the open window, that is an indicator to escalate to incident investigation—not merely close the rule and move on.

### 12.2. Root Cause Analysis

**Direct error:** overly broad allow rule, no expiration, and forgotten when closing the incident.

**Process failures:**

- Application troubleshooting ticket lacked a **revert security exception** checklist.
- No owner assigned to track the rule after the on-call shift.
- No alert for management rules opening `0.0.0.0/0` and no IaC reconciliation.
- Backup administrative access was unprepared, pushing the engineer to pick a public path.
- Operations did not run external-source testing after removing the change.

**Do not conclude** that merely telling staff to "be more careful" suffices; change processes and tooling so temporary access expires independently of personal memory.

### 12.3. Immediate Remediation

1. Verify bastion/VPN paths are working and administrative accounts are valid.
2. Snapshot policies, firewall logs, change history, and accessible SSH login logs during the exposure window.
3. Revoke the public rule, close temporary NAT/port forwarding if any, and check both IPv4/IPv6.
4. Confirm standard management path still succeeds and the public path is blocked for **new connections**.
5. Inspect active sessions, accounts, SSH keys, and anomalies during the exposure window if suspicion exists.
6. Update ticket and policy baseline; monitor other open temporary rules in the same environment.

If the host was compromised, revoking the rule is **access surface containment**; it does not replace incident response such as investigation, persistence removal, credential rotation, and restoring from a trusted state.

### 12.4. Preventing Recurrence

- Enforce an exception template with complete fields, expiration, and mandatory approval.
- Disallow creating broad public management rules via regular console; apply guardrails/IaC policies where possible.
- Implement automated revocation or at least pre-expiry alerts and owner assignment.
- Tickets cannot fully close while an exception remains `ACTIVE`, unless an extension is approved.
- Run periodic reports on expired rules, ownerless rules, and rules with overly broad sources.
- Drill OOB/bastion access to reduce the need for emergency port openings.

## 13. Operational Trade-offs: Closing Ports Without Breaking Legitimate Services

Blocking a port can cause an outage if it is still needed for services, backups, failover, or administration. Therefore distinguish:

| Port/Flow Type | Appropriate Decision |
|---|---|
| Approved public service, e.g., application HTTPS | Retain per business policy; continue applying appropriate TLS/WAF/rate limiting/monitoring |
| Management port needed for bastion | Keep narrow-source rule; revoke temporary broad rule |
| Port opened for debugging in a time window | Close after window and verify |
| Port used for quarterly backup/DR | Confirm owner, schedule, and conditional policy |
| Port used only for a resolved incident | Revoke after verification and record evidence |
| Port with unknown owner | Mark INVESTIGATE, gather dependencies, and assess risk |
| Port suspected of intrusion use | Coordinate incident response, preserve logs, and isolate per procedure |

**Risk management principle:** preserve connections needed for business while narrowing privileges by function and identity. "Close every port" is not practical network management; conversely, "open every port for speed" has no security basis.

### 13.1. When Should a Maintenance Window Be Used?

For core appliances, HA firewalls, VPN gateways, DNS servers, or OT systems, revoking a rule may affect active traffic. Use an appropriate change window, test dependencies, and prepare rollback. However, if a management rule is broadly exposed, risk response procedures may require reducing scope sooner; decisions must weigh exposure severity and operational authority.

### 13.2. Tracking Risk of Temporary Permissions

Risk grows with **service privilege**, **source scope**, **exposure duration**, **number of affected assets**, and **exploitability**. Exact attack probability cannot be inferred solely from the number of days a rule existed. Preliminary triage priorities can be used:

- **Critical:** management/database ports to critical assets for `0.0.0.0/0` or `::/0`, no MFA/allowlist, overdue.
- **High:** cross-zone access that could reach sensitive data, no owner.
- **Medium:** relatively narrow source rule lacking expiry or verification evidence.
- **Lower:** rule has expiry, owner, purpose, logging, and controlled management path.

This scale is only for prioritizing investigation; each case must be assessed against real architecture.

## 14. Lifecycle Management with IaC and Monitoring

### 14.1. Controls at Rule Creation

A system may require:

- Temporary rules created only via pipeline or ticket-integrated UI.
- Mandatory `expires_at_utc` and owner fields; maximum lifetime set by organizational policy.
- Special blocking/checks when source is `0.0.0.0/0` or `::/0` on sensitive ports.
- Independent approval for direct administrative paths.
- Every change backed by config diff, commit ID, and action logs.

For emergencies when the pipeline is unavailable, maintain a **break-glass procedure** with automatic recording or post-incident reconciliation within a set timeframe.

### 14.2. Controls While Exceptions Are Active

Monitor expiration times, connection counts from unplanned sources, and ticket changes. A rule having hits does not mean it remains justified: traffic could be legitimate or anomalous. A 0-hit rule might also simply await an upcoming maintenance window.

Alerts to consider:

| Condition | Action |
|---|---|
| Approaching `expires_at_utc` | Notify owner, verify standard path readiness |
| Past due while still ACTIVE | Auto-revoke if policy permits; if failed, high-priority alert |
| Rule source widened from /32 to /0 | Trigger security change alert, require immediate verification |
| Connections from sources not in ticket | Investigate, narrow, or isolate per risk |
| Rule modified by break-glass account | Special audit logging and post-review |
| Runtime differs from Git/IaC state | Open config drift issue and confirm change source |
| Auto-revoke failure | Escalate to on-call; do not auto-mark "closed" |

### 14.3. Metrics to Measure Operational Quality

Useful KPIs:

1. **Count of ACTIVE exceptions**, broken down by risk level, zone, port, and owner.
2. **Overdue exception rate**: exceptions past expiry not yet `VERIFIED_CLOSED` divided by total due exceptions.
3. **Median/p95 time from end of need to verified closure**.
4. **Percentage with owner, ticket, expiry, and rollback** out of total exceptions.
5. **Count of overly broad public management rules** and days exposed.
6. **Successful automated revocation rate**, with actual verification.
7. **Rollbacks/service errors caused by mistaken closures** to measure impact-assessment quality.

Example: 45/50 due exceptions have verified closure evidence on time, a completion rate of **90%**. If the remaining 5 exceptions include WAN → management rules with source `any`, risk cannot be treated as low. Examine the **nature** of exceptions alongside statistical counts.

## 15. Sample Network Troubleshooting Ticket-Closure Checklist

The checklist should be a mandatory ticket section whenever a change touched a port/ACL/firewall rule:

- [ ] Identify **service, source, destination, protocol/port** of every exception created.
- [ ] Reconcile rule ID, ticket, expiration, owner, and active effective policy.
- [ ] Verify the supported task has finished or transitioned to the standard path.
- [ ] Revoke temporary rules/NAT/listeners/VPN permissions at **all** relevant points.
- [ ] Check IPv4, IPv6, interfaces, SGs/NSGs, HA, and proxy/LB paths if present.
- [ ] Verify unauthorized sources cannot establish **new connections**.
- [ ] Verify authorized sources/applications continue operating normally.
- [ ] Check/revoke temporary sessions or credentials when required.
- [ ] Record logs, config diff, UTC timestamp, implementer, and verifier.
- [ ] Synchronize IaC/CMDB and mark `VERIFIED_CLOSED` or state the reason incomplete.

A checklist is effective only when each tick corresponds to **verification evidence**, rather than being auto-checked on ticket closure.

## 16. Mistakes When Trying to Fix This Mistake

| Rushed Reaction | Why Insufficient or Dangerous | Proper Handling |
|---|---|---|
| "Changing port 22 to 2222 is safe" | The service can still be discovered and exploited | Restrict entry paths, sources, identity, and privileges |
| "Turned off SSH on the server, so done" | Firewall/NAT/SG may still retain excess permissions; other services might use the same path | Revoke excess policy; keep listeners per requirement |
| "Rule disabled in UI means fully closed" | HA, IaC recreation, or other rules may still allow | Verify effective state and drift |
| "Only firewalled public IPv4" | IPv6/VPN/private endpoints can bypass | Audit all address families and paths |
| "Timed out means blocked" | Could be routing, DNS, or host down | Reconcile rule logs/counters and run control tests |
| "Zero hits means harmless" | Counters reset, logging disabled, rarely used flows | Verify log window, owner, and application |
| "Delete all open ports to avoid risk" | Can break DNS, VPN, applications, DR | Classify required access; manage narrowing with verification |
| "Putting expiry in the description is enough" | Many platforms do not auto-revoke based on descriptions | Integrate automation/tickets; verify after expiry |
| "Deleted the rule so all sessions are cut" | Existing stateful sessions may persist | Inspect sessions and revoke immediately if required |
| "Just remind on-call staff to close it" | Humans forget during incident shifts | Ticket-closure workflow + owner + automation/alerts |

## 17. Applied Exercises

### Exercise 1 — Reading Configuration

A rule was added at 13:00:

```text
action      = allow
source      = 0.0.0.0/0
destination = 10.20.30.12
service     = tcp/22
reason      = temporary support
expires     = (empty)
```

Identify missing details, exposure risks, and how to create a replacement rule for an engineer working via bastion `10.20.10.10`.

*Hint:* The `/0` source is overly broad and lacks ticket, owner, UTC expiry, and revocation checks. Prefer `10.20.10.10/32 → 10.20.30.12/32 TCP 22` during an approved window, with auditing and verification that direct WAN access is no longer reachable.

### Exercise 2 — Distinguishing Listener from Reachability

On a Linux host, `ss -lntup` shows SSH listening on `0.0.0.0:22`. The perimeter firewall denies TCP 22 from the Internet, while allowing the internal bastion.

1. Can the SSH port be concluded as "open to the Internet"?
2. Why should IPv6 and the host firewall still be checked?
3. If a regular VPN user can access SSH, which layers must be inspected?

*Hint:* Listening on all IPv4 interfaces does not prove Internet reachability. Inspect NAT/VPN paths, transit firewalls, host policies, IPv6, and authorization mechanisms. The bastion IP may require access; general VPN users usually do not.

### Exercise 3 — Auto-Expiry Failure

The system has a job to close the rule at 02:00 UTC, but the firewall API failed to respond and there was no retry or alert. The ticket displays `EXPIRED`.

- Could the rule still be active?
- Why is `EXPIRED` not equivalent to `VERIFIED_CLOSED`?
- Design states and alerts to handle this failure.

*Hint:* Distinguish time elapsing from a change actually succeeding. Idempotent retries, commit confirmation, effective-policy readback, external-source verification, and on-call alerts if unrevoked are needed.

### Exercise 4 — NAT and Cloud

A VM's security group allows only TCP 443 from the proxy IP, yet a public load balancer still has listener 8443 forwarding to internal web admin. An engineer deleted the SG rule for TCP 8443 and assumed it was closed.

- Why is the check incomplete?
- Why can frontend and backend ports differ?
- Which points must be verified to prove unauthorized access no longer exists?

*Hint:* Inspect LB listener 8443, target groups, proxy routing, backend port 443, SGs/NSGs, NAT, IPv6, routes, and application policy. A frontend SG rule for 8443 may be irrelevant to the backend when actual traffic arrives on TCP 443.

### Exercise 5 — Investigating Overdue Open Access

An inbound TCP 3389 rule from `0.0.0.0/0` persisted for 14 days after maintenance. There are several failed login attempts in the logs, with no successful logins seen.

1. Can you assert "not compromised"?
2. What evidence should be preserved and across which layers should analysis occur?
3. If logs are insufficient, how should the conclusion report be written?

*Hint:* Certainty cannot be concluded merely from seeing no successful logins; logs may be missing, or access outside the login service might not be recorded. Preserve firewall, host, RDP/AAA, EDR, config-change events, and exposure timeframe; state evidence limitations, revoke the rule, and escalate to investigation as needed.

### Exercise 6 — Process Design

Write a runbook for handling a request to "open SSH for 2 hours for a contractor to maintain a switch," including:

1. Access option via VPN/bastion or OOB.
2. Source–destination–service–expiration matrix.
3. Owner, ticket, approver, and required logs.
4. Steps to open, monitor during use, revoke, and verify.
5. Extension conditions, auto-expiry, and handling auto-revoke failure.
6. Closure evidence and final ticket state.

## 18. Self-Check Questions

1. How do "port with a listener," "allow rule," and "reachable service" differ?
2. Why does a `0.0.0.0/0` exception to SSH typically carry higher risk than a rule allowing only from a bastion?
3. When must ports on the firewall itself be checked separately from ports on a server behind the firewall?
4. Why does closing an IPv4 rule not guarantee closing every access path to a service?
5. How do NAT and reverse proxies complicate inspecting public/backend ports?
6. Why can a rule with `expires_at_utc` still be active past expiration?
7. How do "ticket expired" and "revocation verified" differ?
8. Why does deleting a rule not guarantee existing TCP sessions terminate immediately?
9. What data should be collected before a change to enable rollback and investigation?
10. When is a listening port a legitimate business need rather than a misconfiguration?
11. Why are zero hits insufficient proof that a rule is no longer needed?
12. If an `nc` test times out, what evidence is needed to confirm a firewall deny?
13. How should an emergency process allow controlled exceptions without creating long-term holes?
14. Which KPIs reflect exception-control quality better than "number of ports closed"?

**Key Takeaway:** Temporarily opening a port during troubleshooting is a risky access change that must be managed from grant to revocation. Access should be constrained by source, destination, protocol, purpose, and time; have an owner and monitoring; be closed through actual configuration changes; and be considered complete only after **reading back the policy and testing the access paths**. Such a workflow reduces the attack surface while preserving troubleshooting and infrastructure operations.
