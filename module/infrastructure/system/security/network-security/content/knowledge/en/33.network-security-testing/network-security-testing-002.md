# Identifying Assets Authorized for Scanning

## 1. Why Must Scope Be Defined Before Testing?

Network security testing verifies the effectiveness of defensive layers such as network segmentation, firewalls, VPNs, IDS/IPS, DNS protection, wireless networks, and cloud infrastructure. However, a scan is operationally safe and in-bounds only when **targets are explicitly authorized**. Merely seeing a device on the network, observing an IP in a familiar range, or discovering it via DNS **does not automatically make it an authorized target**.

In the **Network Security Testing and Verification** chapter, identifying authorized scan targets is the first step to answer:

- **What to scan?** Asset names, IP addresses, subnets, hostnames, API endpoints, services, and environments.
- **Who has authority to approve?** Asset owners, operations teams, service providers, or delegated approvers.
- **To what extent?** Test types, ports/protocols, authentication, depth, rate limits, and prohibited actions.
- **When and from where?** Time windows, scan sources, network zones, and dependencies.
- **When to stop?** Scope drift, third-party discovery, service impact, expired authorization, or incidents.

Learning objectives:

1. Distinguish between **known assets**, **organization-owned assets**, and **assets authorized for scanning**.
2. Gather sufficient proof of ownership, approval, and testing conditions for each asset group.
3. Build accurate allowlists and exclusion lists for IPs, CIDRs, FQDNs, services, and environments.
4. Recognize risks from DNS, NAT, CDNs, cloud, shared networks, and continuously changing assets.
5. Validate target lists under a **deny-by-default** principle before and during scan sessions.

## 2. Three Easily Confused Concepts

| Concept | Meaning | Sufficient to Scan? |
| --- | --- | --- |
| **Discovered asset** | Appears in logs, DNS, CMDB, network diagrams, or investigation results | **No**; only identification information |
| **Managed asset** | Owned or operated by the organization | **Not necessarily**; still requires task approval, timing, and constraints |
| **Authorized scan target** | Resource with valid authorization evidence within an approved testing scope | **Yes, but only under approved conditions** |

For example, a company uses RFC 1918 addresses on its internal network. An engineer finds a server in that range that is absent from the test list. An IP residing in a private block does not prove scanning authority. The host could belong to a VPN-connected partner, an isolated research network, or an excluded production system.

Similarly, a corporate domain may point through a CDN or SaaS provider. Owning the domain **does not automatically confer ownership** of every DNS-resolved IP or authority to scan provider infrastructure.

**Foundational rule:** enter a target into a tool only when you can clearly demonstrate *asset identity + authorizing party + permitted action type + time validity + execution conditions*. If evidence is ambiguous, treat it as **out of scope** until confirmed.

## 3. Identifying Approval Authority

Approval must come from a person or organization with authority over the **specific asset and activity**. A network manager may approve scanning switches managed by their team, yet lack authority to approve scanning servers owned by another department, outsourced services, or OT systems.

| Role | Primary Responsibility |
| --- | --- |
| Business / asset owner | Confirms asset identity, criticality, and acceptable impact |
| Platform / network operations | Verifies addresses, dependencies, maintenance windows, and technical limits |
| Security lead / test coordinator | Defines methodology, intensity, evidence, and stop conditions |
| Third-party infrastructure owner | Confirms scope and limits per contract and service policy |
| Scan operator | Reconciles allowlist, configures tools to scope, monitors, and logs actions |

An **authorization document** or Rules of Engagement (RoE) should include:

1. Project name, purpose, contacts, and accountable approvers.
2. Reconcilable asset list or scope: asset ID, IP/CIDR, hostname, cloud account, resource group, environment.
3. Permitted activities: host discovery, port scanning, service version checks, configuration testing, vulnerability verification via approved methods.
4. Excluded activities: e.g., DoS/stress, brute force, data-modifying exploits, destructive tests, or service-impacting methods.
5. Conditions: time window, timezone, scan source range, packet/request rate limits, authentication, communication channels, stop mechanisms.
6. Change approval process: who may add/remove assets, how approval versions are tracked, and expiration timestamps.

An approval stating “check the corporate network” lacks target specificity and operational bounds. Translate it into a structured scope before configuring any scanner.

## 4. Information Sources for Asset Inventory

To avoid omissions or asset mix-ups, cross-check multiple sources; **discovery sources serve only as inventory evidence, not substitutes for approval**.

| Source | Useful Information | Verification Needed |
| --- | --- | --- |
| CMDB / asset inventory system | Asset ID, owner, service group, environment, status | Data can lag; owners change |
| IPAM / DHCP / subnet management | IPv4/IPv6 ranges, IP allocations, VLANs, VRFs, leases | Assigned blocks may contain assets from other units |
| DNS / internal authoritative DNS | FQDNs, A/AAAA, CNAMEs, service aliases | Targets may change or point to CDNs or external providers |
| Virtualization and container systems | VMs, clusters, namespaces, services, ephemeral IPs | IPs/instances can be recycled rapidly |
| Cloud inventory | Account/subscription/project, VPC/VNet, instances, load balancers, public IPs | Tenant vs. provider boundaries; shared resources |
| Network, firewall, and NAT diagrams | Paths, NAT, protection groups, segmentation | One public IP may front multiple internal services |
| Contracts and service catalogs | SLAs, providers, testing restrictions | Customer rights may exclude underlying infrastructure |

Each inventory row should carry a **stable identifier** such as an asset ID or resource ID rather than relying solely on IP addresses. IPs are mutable attributes; asset IDs tie together owners, scan results, and authorization records accurately.

### Grouping by Operational Sensitivity

- **Lab / staging:** generally suited for rehearsing scan procedures first, though still requires authorization.
- **Standard production:** requires confirmed execution windows, rate limits, and on-call contacts.
- **Core network devices, firewalls, VPN concentrators, AAA, critical DNS:** impact can cascade; design testing conservatively within load tolerances.
- **OT/ICS, medical devices, legacy IoT, real-time services:** may crash upon receiving unfamiliar packets or queries; scan only when owners and domain specialists approve specific methods.
- **Partner systems, SaaS, CDNs, or shared networks:** verify terms and explicit third-party permissions.

Never infer scan intensity automatically from criticality labels. Even a lab host might link to production systems or shared environments.

## 5. Representing Scope by Target Type

### 5.1. Single IP

A scope like `192.0.2.10` identifies one address at a point in time. Reconcile ownership and routing paths, especially where addresses can be reassigned by DHCP, NAT, or cloud recycling.

### 5.2. CIDR Ranges

`192.0.2.0/27` describes a 32-address IPv4 routing block; **it does not mean all 32 addresses are authorized for scanning**. Approval must clarify whether the entire block or a subset is allowed, and whether any subnets or addresses are excluded. Example:

| Item | Illustrative Content |
| --- | --- |
| Allowed CIDR | `192.0.2.0/27` |
| Excluded IP | `192.0.2.5` (sensitive service) |
| Excluded CIDR | `192.0.2.16/29` (outsourced network) |
| Scan methods | Discovery and TCP port probing per bounded profile |
| Window | 22:00–23:00 in the timezone stated in the RoE |

In this example, `192.0.2.5` and all IPs in `192.0.2.16/29` must be excluded even though they fall inside the broader allowed block. These addresses are **documentation-only blocks**, not real targets.

### 5.3. IPv6

With IPv6, large blocks such as `/64` span an enormous address space. **Never automatically enumerate or sweep an entire block** solely because the subnet is owned. Use explicit approved asset lists, up-to-date inventory sources, or approved discovery methods. Record exact prefixes, exclusions, limits, and IPv6 scan sources.

### 5.4. Hostnames, FQDNs, and Wildcards

`app.example.test` may change A/AAAA records, follow CNAMEs, or sit behind load balancers. To control targets:

1. Verify the hostname belongs to a service in the RoE and identify its owner.
2. Inspect CNAME chains, A/AAAA answers, and service routing.
3. Reconcile **every actual resolved IP** against the allowlist and exclusions before sending traffic; handle DNS changes during testing.
4. If an unapproved CDN, hosting provider, or shared IP appears, stop and request confirmation rather than expanding scope unilaterally.

Wildcards like `*.example.test` demand special scrutiny: they can encompass third-party systems or unapproved environments. **Do not use a wildcard as blanket authorization** unless the RoE explicitly permits it and mechanisms filter generated targets.

### 5.5. NAT, VIPs, Load Balancers, and CDNs

One IP or VIP can front multiple applications, tenants, or services routed by Host header/SNI. Distinguish:

- **Target address** (IP/VIP) configured in the scanner.
- **Target service** (hostname, port, protocol, virtual host) authorized for testing.
- **Backend systems** that may receive traffic generated by probes.

For example, a company may authorize testing an application at a hostname, yet lack permission to scan all ports on a CDN IP or all provider-owned backends. Coordinate limits across **address, service name, and method**, not just a generic IP allowlist.

### 5.6. Cloud and Dynamic Assets

In the cloud, bind scope by account/subscription/project, region, resource ID, VPC/VNet, governed asset tags, current IP lists, and approval from the right owner. A new VM can inherit the former IP of a deleted VM; permission to scan the old VM does not transfer automatically to the new one.

In Kubernetes environments, pod IPs and service endpoints shift rapidly. Verify namespace, cluster, service, owner, and permitted testing approach. If the final target cannot be reliably identified, reject it from the scan job. For cloud or hosted services, also check the provider's testing policies, terms of use, and shared-resource limits.

## 6. Designing Machine-Checkable Scope Manifests

To avoid copying fragmented lists from emails into tools, store a **scope manifest** describing the scan session. The example below is an **illustrative format proposed by this lesson**, not the syntax of a specific scanner tool.

```yaml
assessment:
  id: NET-TEST-2026-014
  purpose: "Verify service exposure in the lab network"
  approval_reference: "ROE-2026-014"
  approved_by_role: "lab-asset-owner"
  status: approved
  valid_from: "2026-12-01T22:00:00+07:00"
  valid_until: "2026-12-01T23:00:00+07:00"
  source_ips:
    - "198.51.100.10"

targets:
  allow:
    ip_addresses:
      - "192.0.2.10"
    cidrs:
      - "192.0.2.0/27"
    fqdn:
      - "lab-app.example.test"
  exclude:
    ip_addresses:
      - "192.0.2.5"
    cidrs:
      - "192.0.2.16/29"
    fqdn:
      - "legacy.lab-app.example.test"

methods:
  permitted:
    - "host-discovery"
    - "limited-tcp-port-inventory"
  excluded:
    - "dos-or-stress"
    - "password-brute-force"
    - "destructive-exploitation"
  approved_tcp_ports: [22, 80, 443]
  max_parallel_targets: 2

operations:
  contact: "Internal contact per ROE-2026-014"
  stop_on:
    - "unknown-target-ownership"
    - "unexpected-service-impact"
    - "approval-expired"
    - "resolved-ip-out-of-scope"
```

Addresses `192.0.2.0/24`, `198.51.100.0/24`, and `example.test` are documentation sample resources. A manifest is operationally valid only when linked to a real, active approval record confirmed by accountable teams. A self-declared `status: approved` field **does not create authority**.

In real deployments, add asset ID, owner, criticality, environment, approval ticket, revision, and a hash or signature of the locked scope. Scan execution systems must validate the manifest against an authoritative approval source prior to execution.

### Precedence and Validity Rules

Let:

- `A`: explicitly approved target set (allowlist).
- `E`: excluded target set (exclusion list).
- `C`: candidate target set proposed to the scanner.
- `P`: targets satisfying time, scan source, method, and ownership conditions.

Then the targets eligible at the initial check are:

\[
T = C \cap (A \setminus E) \cap P
\]

This **does not mean the scanner may automatically run everything against every element of `T`**: the RoE may restrict individual ports, techniques, and testing depth. All conditions must hold simultaneously. When an allow rule and an exclusion rule conflict, **the exclusion rule wins**.

Comparison examples:

| Proposed Target | In Allowlist? | In Exclusion? | Decision |
| --- | --- | --- | --- |
| `192.0.2.10` | Yes | No | Eligible to scan if remaining conditions hold |
| `192.0.2.5` | Yes via `/27` | Yes | **Deny** |
| `192.0.2.18` | Yes via `/27` | Yes via `/29` | **Deny** |
| `192.0.2.40` | No | No | **Deny** |
| `lab-app.example.test` | Yes by name | Actual IP unverified | Scan only after verifying resolved target/IP and owner |

## 7. Pre-Scan Input Validation

Scope approval workflows need a **preflight** step independent of whether a tool discovers hosts. A typical pipeline:

```mermaid
flowchart TD
    A["Proposed target set"] --> B{"Valid RoE and proper approval?"}
    B -- "No" --> X["Stop and request clarification"]
    B -- "Yes" --> C["Normalize IPs, CIDRs, FQDNs, asset IDs"]
    C --> D["Reconcile owners and current inventory"]
    D --> E{"All targets verified?"}
    E -- "No" --> X
    E -- "Yes" --> F["Apply exclusions and check DNS / NAT / cloud"]
    F --> G{"Targets, methods, timing, and source all match?"}
    G -- "No" --> X
    G -- "Yes" --> H["Lock scope version and configure scanner"]
    H --> I["Run bounded scan, monitor, re-check if targets change"]
    I --> J{"Drift or unexpected impact?"}
    J -- "Yes" --> X
    J -- "No" --> K["Store results with scope evidence"]
```

### Syntax and Validity Checks

For IP/CIDR lists:

- Normalize IPv4/IPv6 using a trusted networking library; distinguish single IPs from prefixes.
- Reject malformed IPs, invalid prefixes, or entries missing owner/approval.
- Never auto-expand a `/32` into a larger subnet; never convert an FQDN into the entire subnet containing its IP.
- Distinguish VRF/VLAN, VPN, NAT, and routing contexts when private IP spaces overlap.
- Avoid using all private IP space or all public IPs tied to an organization as a blanket allowlist.

The following Python example checks **local membership only** and sends zero network packets. It is a technical check layer, **not a substitute for authorization evidence**:

```python
from ipaddress import ip_address, ip_network

# Documentation example ranges, assumed to have passed approval.
approved = [ip_network("192.0.2.0/27")]
excluded = [
    ip_network("192.0.2.5/32"),
    ip_network("192.0.2.16/29"),
]

def in_authorized_ip_ranges(ip_text: str) -> bool:
    address = ip_address(ip_text)
    return (
        any(address in network for network in approved)
        and not any(address in network for network in excluded)
    )

for candidate in ["192.0.2.10", "192.0.2.5", "192.0.2.18", "192.0.2.40"]:
    print(candidate, in_authorized_ip_ranges(candidate))

# 192.0.2.10 True
# 192.0.2.5  False
# 192.0.2.18 False
# 192.0.2.40 False
```

That check filters IPs by range only. Deciding whether a scan task is valid also requires verifying asset ID, owner, behind-NAT object or service hostname, time window, action type, and approval state. For IPv6, configure proper IPv6 networks; do not mix IPv4 and IPv6 without scope evidence.

### Preventing Unintended Scope Expansion

Scanner options such as following redirects automatically, hostname discovery, `-A`/broad script scans, expanding full CIDR ranges, following links, scanning auxiliary endpoints, or pivoting from hostname to third-party IPs can generate unapproved targets. Carefully review each tool's auto-expansion features and disable or bound them per the RoE.

In particular, DNS can change between scoping and request transmission. Re-verify destination IPs at connection time and whenever resolution changes; do not assume DNS checked once remains valid throughout the session.

## 8. Cases Requiring Separate Evaluation

### 8.1. Multi-Team Shared Assets

A central firewall manages network zones for multiple teams. Even when organization-owned, testing rules on that firewall can impact applications outside the approving group. Coordinate with the device owner, affected application owners, and operations to define exact test methods and traffic limits.

### 8.2. SaaS and Hosted Infrastructure

A SaaS application under corporate subscription does not equate to permission to actively scan the vendor's servers. Review testing policies and contracts, obtain consent where needed, and if prohibited, substitute documentation review, tenant configuration checks, or vendor-supported testing sources.

### 8.3. Devices Discovered Outside the List

During an authorized scan, new hostnames, banners, IPs, or services may appear. **Do not add them to scope simply because they were discovered.** Record minimal verification details (within permitted bounds), notify the responsible owner, update the list, and proceed only after approval.

### 8.4. Assets Changing IP or Owner

When a VM is replaced, DNS changes IP, or a subnet transfers ownership, prior authorization for the old asset must be re-examined. For dynamic assets, automatically reconcile against inventory and block unverified targets. Recording discovery source, timestamp, and scope revision explains why an IP was once authorized but no longer is.

### 8.5. Internet vs. Internal Segment Assessments

Specify the **scanner location**: external Internet, inside a VLAN, behind VPN, or within a cloud VPC. The same FQDN can resolve to different IPs under split-horizon DNS; the same internal IP can overlap across VRFs. Results from one vantage point do not prove reachability or scope from another.

## 9. Practical Workflow in an Assessment

### Step 1 — Create the Proposed List

Gather targets from the ticket and designated inventory. For each asset, record `asset_id`, hostname, IP/CIDR or resource ID, owner, environment, service type, criticality, and verification source. Propose only the scope needed for the test objective.

### Step 2 — Reconcile Owners and Approvals

Ensure approvers hold valid authority; align each asset group with the RoE and test methods. If traffic traverses third-party networks, tenants, or services, record their conditions and permitted scope. Assets lacking evidence must remain `pending` or `excluded`.

### Step 3 — Build the Allowlist and Exclusions

Convert the list into tool-readable format while keeping exact addresses/hostnames/resource IDs. Add exclusions, sensitive segments, NAT/shared addresses, and prohibited conditions. Prefer the **smallest specific list** sufficient to achieve the objective, avoiding broader scans than necessary.

### Step 4 — Technical Checks and Pilot Run

Reconcile DNS, IPAM, routing context, ownership, and scope version close to execution time. Run first against an approved subset of targets with a light-load profile; monitor latency, application errors, IDS/IPS alerts, and system state. The pilot **must also lie within authorized scope**.

### Step 5 — Monitor Scope During the Scan

Log actual targets touched, resolved IPs, scan source, scan profile, ports, and timestamps. Alert if the scanner attempts to add new hosts, follow out-of-scope redirects, or exceed the time window. Pause if ownership is uncertain or service impact appears.

### Step 6 — Reconcile and Close the Session

Compare the list of targets actually touched against the allowlist, exclusions, and approval active at scan time. If discrepancies occur, document and handle them under the incident process. Archive the manifest version, authorization evidence, tool config, results, stop logs, and recommendations for improving future scoping.

## 10. Scenarios: Decide Whether Scanning Is Permitted

| Scenario | Decision | Reason |
| --- | --- | --- |
| IP is in CMDB, has an owner, and is approved for testing within an active window | **Conditional yes** | Must follow permitted methods and technical limits |
| A `/24` subnet is in corporate IPAM, but the RoE only authorizes a `/28` | **Only the approved `/28`** | Owning a larger block does not expand assigned scope |
| Host is in the allowlist but appears in the latest exclusion list | **No** | Exclusions take higher precedence |
| FQDN is authorized, but currently resolves to an unconfirmed CDN IP | **Pause** | Must verify third-party infrastructure scope |
| A VM is deleted; another VM receives its former IP | **Pause and re-verify** | Authority binds to asset and purpose, not IP alone |
| Organization rents a SaaS app without vendor approval | **Do not scan vendor infrastructure** | Service usage rights do not grant infrastructure testing rights |
| Approval expires before the scan finishes | **Stop** | Scope is time-bounded |
| Scanner discovers additional unlisted servers from DNS responses | **Do not auto-expand** | New targets require verification and approval |
| Asset is approved, but DoS methods are banned in the RoE | **Do not run DoS** | Asset authority and test-type authority are independent conditions |

## 11. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Relying solely on corporate IP ownership | Scans partner assets or out-of-project systems by mistake | Link IPs to asset IDs, owners, and approvals |
| Entering broad CIDRs and forgetting exclusions | Hits sensitive or out-of-scope systems | Apply and validate exclusions with top precedence |
| Using wildcard domains without checking CNAME/CDN | Sends test traffic to third-party platforms | Verify every resolved target and service scope |
| Failing to distinguish lab/prod environments | Impacts live user-facing systems | Record environment and approved profile per group |
| Testing tools before scope approval | Even a pilot can be unauthorized activity | Run pilots only on validly authorized targets |
| Keeping IP lists unverified for weeks | Addresses get recycled; DNS or owners change | Check inventory and scope immediately before/during sessions |
| Checking lists only at launch time | Dynamic targets shift mid-scan | Block new targets or re-validate at connection time |
| Saving only vulnerability reports without scope evidence | Cannot prove activities complied with RoE | Save approvals, revisions, target logs, and scan configs |

## 12. Pre-Start-Scan Checklist

- [ ] A valid RoE or authorization document exists naming proper approvers and targets.
- [ ] Each target has a verified owner, asset ID, or equivalent identifier.
- [ ] IP/CIDR/FQDN lists are normalized; subnets and wildcards are not implicitly expanded.
- [ ] Exclusions, sensitive devices, NAT/CDN/shared IPs, and third-party assets are handled.
- [ ] DNS, cloud inventory, and IP state were reconciled close to start time.
- [ ] Limits on test types, ports, rate, concurrency, scan source, and time window are configured.
- [ ] Contacts, stop procedure, and service-impact monitoring are in place.
- [ ] Tool or check logic rejects every target outside the allowlist after applying exclusions.
- [ ] Scope version is locked and logging of actual targets touched is prepared.

If any mandatory item is unmet, defer execution on the affected scope until verified.

## 13. Self-Check Questions

**Question 1.** An engineer obtains `10.10.0.0/16` from IPAM. The approval ticket explicitly specifies `10.10.20.0/24`. May they scan the full `/16`?

*Hint:* No. Only the `/24` is approved, and exclusions and method limits still apply. IPAM is not authorization evidence.

**Question 2.** The security team is permitted to test `portal.example.test`, but its DNS points to a CDN provider absent from the RoE. What should they do?

*Hint:* Stop active probing against unapproved IPs; clarify authority with the owner and provider or use an assessment method they permit. Never extrapolate authority from the domain name.

**Question 3.** During a scan, the scanner finds a new service on an IP outside the approved range. Should it be added automatically because it appears corporate?

*Hint:* No. Record minimal details within permitted bounds, verify the owner, and approve a scope update before scanning further.

**Question 4.** An approved cloud VM was deleted, and its public IP was assigned to another VM. Can the old IP allowlist still be used?

*Hint:* Not automatically. Reconcile current asset/resource ID and owner, and update approval for the new asset and test conditions.

**Question 5.** Why store both logs of actual targets touched and the approved list version?

*Hint:* To reconcile what was actually scanned against what was authorized **at execution time**, detect dynamic DNS/cloud drift, and provide audit or incident-response trails.

## Conclusion

Identifying assets authorized for scanning combines **asset management, authorization evidence, and technical scope enforcement**. Start with owners and the RoE, normalize targets into an allowlist with explicit exclusions, verify IPs/FQDNs/cloud resources against live state, enforce method and time limits simultaneously, and reconcile what the scanner actually touched. A trustworthy scope always answers: **why is this exact asset, at this time, using this method, authorized to be tested?**
