# Allowlist and Blocklist

> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** Network access control  
> **Scope:** Designing and operating allow/block network access policies by identity, device, network zone, IP, port, protocol, domain name, and application context. This lesson connects to network segmentation, firewalls, VPNs, DNS, IDS/IPS, Wi-Fi, and cloud infrastructure.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **allowlists** from **blocklists** and identify the appropriate scope for each approach.
2. Translate access requests into rules specifying **source, destination, action, conditions, scope, order, and expiration**, avoiding decisions based solely on a single IP or domain.
3. Explain how firewalls, ACLs, NAC/802.1X, VPN/ZTNA, DNS filtering, and cloud security controls enforce policy at different layers.
4. Design policies following **least privilege**, segmentation, and **default deny** at appropriate boundaries while managing exceptions safely.
5. Analyze risks such as false positives, missed detections, device identity spoofing, IP/DNS changes, IPv6, CDNs, and encrypted flows.
6. Write test cases, monitor allow/deny decisions, and structure the policy change lifecycle.

## 1. The Network Access Control Problem

**Network access control (NAC)** in the broad sense is the process of deciding **who or which device may access which resource, from where, over which protocol, and under what conditions**. In practice, the term *NAC* is also used more narrowly for systems controlling devices joining wired/wireless networks (such as 802.1X). This lesson covers both allowlist/blocklist policies and enforcement across related control layers.

Two common list models:

- **Allowlist:** Only entities or flows satisfying explicit permit criteria may cross the enforced boundary. Everything else is denied when **no other allow rule applies**.
- **Blocklist:** Denies entities or flows matching block criteria. Everything else may be permitted **if the baseline policy permits it**; a blocklist alone does not grant access.

For example: allowing only application server `10.20.10.15` to connect to database `10.30.20.10` on TCP 5432 is an **allowlist** policy. Blocking IP addresses verified to emit malicious traffic is a **blocklist** example. Both frequently coexist within a defense architecture.

**Key point:** A list is only one part of **policy**. Final access still depends on rule order, default allow/deny, statefulness, identity, routing configuration, and other defense layers. You cannot infer whole-system behavior from the mere existence of an allowlist or blocklist.

## 2. Comparing Allowlists and Blocklists

| Criterion | Allowlist | Blocklist |
|---|---|---|
| Core question | *Which flows truly need to be permitted?* | *Which flows must be blocked due to risk?* |
| Typical setup | Permit specifically; deny unlisted cases | Block specifically; other flows follow baseline policy |
| Best suited for | Admin services, east–west connections, sensitive egress, fixed partners | Blocking IOCs, malicious domains, offending networks, incident response |
| Advantages | Shrinks attack surface; easy to justify access by business need | Rapidly adds defense against known threats; flexible for broad Internet access |
| Challenges | Requires accurate inventory; easy to break things when apps change endpoints | Cannot stop unknown risks; bad feeds cause false positives or go stale fast |
| Nature | **Preventive, based on approved need** | **Exclusionary, based on prohibited conditions** |

Neither list is universally superior in every scenario. An internal payment service needing only three valid flows is a clear candidate for an allowlist. Office users browsing many public websites typically require combining web controls, DNS, endpoint protection, and context-aware blocklists rather than pre-listing every valid website. Even when using a blocklist, admin APIs and database networks must still be protected by explicit access controls.

### Example Policy Pair

**Minimal permit:**

```text
Source:      App subnet 10.20.10.0/24
Destination: Database 10.30.20.10
Protocol:    TCP
Dest port:   5432
Action:      ALLOW
Default at application → database boundary: DENY
```

**Blocking a verified threat:**

```text
Source:          Verified high-risk IP group
Destination:     Public service
Action:          DENY
Validity:        Time-bounded, reviewed per IOC lifecycle
Baseline policy: Application/Internet rules continue to apply
```

IP addresses in these examples are illustrative. Real rules must also account for NAT, IPv6, return traffic, connection direction, and service objects.

## 3. What Attributes Comprise an Access Decision?

General model of a network access request:

```text
AccessRequest = (
    principal,      # user, device, workload / service account
    source,         # IP/subnet, segment, interface, site, VPN zone
    destination,    # IP, subnet, service, domain, or resource
    protocol,       # TCP, UDP, ICMP...
    destinationPort,
    context,        # device posture, time, MFA, risk, environment...
    action          # read, admin, connect... if the control layer understands it
)
```

A standard **L3/L4 firewall** sees only part of this—such as IP, port, protocol, zone, and connection state. An **identity-aware proxy/ZTNA** can add user identity and device posture. An **API** understands `read` vs. `admin` actions. Therefore, policies must be placed at the **appropriate enforcement point**.

| Attribute | Example | Limitations to Remember |
|---|---|---|
| Source IP / subnet | `10.20.10.0/24` | NAT, DHCP, roaming, and shared IPs alter source meaning |
| Destination IP / subnet | `10.30.20.10/32` | IPs change; load balancers/CDNs have multiple addresses |
| Port / protocol | TCP 5432, UDP 53 | Ports do not guarantee app identity or action authorization |
| FQDN / domain | `api.partner.example` | Multiple IPs, CNAMEs, TTLs, encrypted DNS, or differing resolvers |
| User identity | Group `Finance-Viewer` | Requires trusted authentication; roles change over lifecycle |
| Device identity | Device certificate, MDM status | MAC address alone is not strong authentication |
| Workload / service identity | Service account, mTLS identity | Must restrict audience, scope, and resource permissions |
| Time / risk conditions | Valid VPN session, MFA, compliant posture | System must pull/verify signals from trusted sources |

**Do not conflate “can establish TCP” with “authorized to perform the operation.”** Allowing access to a database port does not grant SQL permissions; reaching an Admin API path does not grant admin privileges. Firewalls, IAM, RBAC, and application authorization are complementary layers.

## 4. How Rules Are Evaluated

Platforms do not all use the same precedence algorithm. Some use **first match** top-to-bottom, some use **deny overrides**, some sort rules by priority, and some evaluate multiple chained policies. When designing, always verify the **exact semantics of the product in use**.

### Illustrative Example: Hypothetical First-Match Firewall

| Priority | Source | Destination | Service | Action | Explanation |
|---:|---|---|---|---|---|
| 10 | Admins via management channel | Bastion | TCP 22 | ALLOW | Supports management via proper channel |
| 20 | App subnet | Database | TCP 5432 | ALLOW | Business flow |
| 30 | All other sources | Database | Any | DENY | Locks down direct DB entry |
| 40 | User network | Internet proxy | TCP 443 | ALLOW | Web browsing through proxy |
| 1000 | Any | Any | Any | DENY | Default deny |

In this model, the top-most matching rule decides the outcome. Placing `ALLOW Any → Database` at priority 5 can render the DENY rules beneath it ineffective. Conversely, putting `DENY Any → Any` ahead of everything blocks legitimate flows too.

```mermaid
flowchart TD
    A["New packet/connection"] --> B{"Accepted session state exists?"}
    B -- "Yes" --> C["Process per state table and applicable policies"]
    B -- "No" --> D["Normalize source/dest zone, address, service"]
    D --> E{"Matches highest-priority rule per product?"}
    E -- "Matches ALLOW" --> F["Permit flow and record state/log per config"]
    E -- "Matches DENY" --> G["Deny, log per policy"]
    E -- "No match" --> H["Execute defined default action"]
```

This diagram illustrates logic; a **stateful firewall** usually lets return traffic for accepted sessions pass without opening all ephemeral ports, yet many devices still enforce inspection, IPS, or session updates. A **stateless ACL** may require rules in both directions. Never treat one device's behavior as universal.

### Conflicts Across Policy Layers

Suppose the network allows a client to TCP 443, the DNS filter blocks the target name, the web proxy has a domain allowlist, and the app checks roles itself. **The final outcome must pass every applicable layer.** An ALLOW on the firewall cannot override a proxy DENY, nor replace backend authorization.

When troubleshooting, pinpoint **which exact device or layer issued the denial**: NAC, DNS, firewall, VPN, proxy, WAF, IAM, or the application.

## 5. Allowlist: Designing Around Legitimate Access Needs

Start from **business flows**, not from an IP list scraped out of logs. A good design answers: *Which service needs to connect to which resource to perform which task? Who owns that flow? When should it be retired?*

### Allowlist Construction Process

1. **Inventory assets and dependencies:** Apps, backends, databases, DNS, NTP, identity providers, update servers, backup networks, cloud endpoints, and partners.
2. **Define boundaries:** Internet/DMZ, employee VLAN, management VLAN, guest Wi-Fi, VPN, workload subnets, VPCs/VNets, and cloud control plane.
3. **Identify principals and needs:** Which user/device/workload identities need what access to which resources.
4. **Define minimal rules:** Restrict source, destination, port, protocol, connection direction, duration, environment, owner, and logging behavior.
5. **Check foundational dependencies:** DNS resolution, certificates, login, time sync, health checks, load balancers, and return traffic.
6. **Assess impact:** Measure current flows, verify app health and recovery; distinguish traffic that “is happening” from traffic that “is approved.”
7. **Deploy with controls:** Review, stage, canary, watch unexpected denies, and prepare rollback.
8. **Recertify periodically:** Remove expired permissions, ownerless rules, and broad exceptions lacking justification.

### Illustrative Policy-as-Code

This is a **vendor-neutral policy description**, not a ready-to-run firewall config:

```yaml
policyId: pay-app-to-db
owner: payments-platform
environment: production
source:
  workloadIdentity: payments-api
  subnet: 10.20.10.0/24
destination:
  asset: payments-db
  address: 10.30.20.10/32
  protocol: tcp
  port: 5432
decision: allow
reason: "Payments app needs to read/write business data"
expiresAt: "2027-02-28"
reviewRequired: true
logging: metadata
```

To turn this into real rules, map `workloadIdentity`, `asset`, `expiresAt`, and `logging` to mechanisms supported by your product. A firewall that understands only IP/port **cannot** directly verify workload identity or expiry without external management integration.

### Choosing Enforcement Points

| Case | Appropriate Way to Allow | Complementary Layer |
|---|---|---|
| App → database | Subnet/workload → required DB port | DB auth, schema/table privileges |
| Employee → reporting portal | Identity-aware policy, device and permission group | Resource-level application authorization |
| Admin → management plane | Management bastion/ZTNA/VPN, MFA | Device or API RBAC |
| Pod A → Pod B | CNI-enforced NetworkPolicy, service identity | mTLS and service-to-service authorization |
| Workstation → DNS resolver | Managed resolvers only | Endpoint/DoH policy, DNS inspection |
| Guest Wi-Fi → Internet | Necessary outbound Internet ports; block internal nets | Isolation, rate limiting, DNS/web protection |

### Default Deny and Default Allow

- **Default deny** at sensitive boundaries is the natural partner of allowlists: no valid rule means denied.
- **Default allow** may be used in lower-sensitivity zones or general Internet access per business requirements, but must still be bounded by egress policies, endpoint protection, and contextual blocklists.
- Evaluate each boundary individually rather than applying a single slogan across all infrastructure. For example, blocking DNS/NTP/identity providers that apps rely on will break operations.

In production deployments, changing default actions must account for emergency management access, monitoring streams, backup tools, and configuration recovery.

## 6. Blocklist: Blocking Unauthorized Entities

Blocklists are useful when you identify **a risk indicator** or disallowed group—especially IOCs (indicators of compromise), phishing domains, attack-source IPs, or policy-prohibited resources.

Blocklist sources include vetted threat intelligence, IDS/IPS events, internal investigation findings, organizational acceptable-use policies, or asset owner requests. Every entry should record **source, rationale, enforcement scope, creation time, expiration, and owner**.

### Lifecycle of a Block Entry

```mermaid
flowchart LR
    A["Detect IOC / policy request"] --> B["Verify source and confidence"]
    B --> C["Assess impact and scope"]
    C --> D["Apply DENY rule / monitor mode per plan"]
    D --> E["Track hits, impact, false positives"]
    E --> F{"Review due / IOC expired?"}
    F -- "No" --> E
    F -- "Yes" --> G["Remove or renew with fresh evidence"]
```

### Verification Criteria Before Blocking

| Question | Why It Matters |
|---|---|
| Is the indicator an **IP**, **CIDR**, **FQDN**, **URL**, or identity? | Each type is enforced at a different layer |
| Does the indicator come from a trusted, fresh source? | IOCs can change ownership, go stale, or be misattributed |
| Is the IP shared by a CDN, cloud, or NAT? | Blocking one IP can break multiple legitimate services |
| Does the domain look like a good name or use an overly broad wildcard? | Risk of blocking parent domains, subdomains, or unrelated services |
| Will the rule actually apply to the target traffic? | Routes, proxy bypasses, DoH, IPv6, and overlay networks can alter paths |
| Is there monitoring and expiration? | Long-lived blocklists become technical debt and outage hazards |

**Do not make a blocklist the sole source of truth** for authorization. An IP absent from a blocklist is neither trustworthy nor authorized to enter management networks. IOC blocklists also never replace patching, authentication, authorization, and behavioral detection.

### Accuracy: False Positives and False Negatives

- **False positive:** Legitimate traffic gets blocked—for example, a shared CDN IP wrongly flagged as malicious. Result: application outages and support burden.
- **False negative:** Risky traffic misses the list—because the IOC is unknown, IP/domain rotated, or traffic takes another channel.

Key metrics to track include per-rule hit rate, confirmed false positives, on-time exception handling, feed update latency, expired entries, and impact on legitimate flows. Every metric depends on logging coverage and evaluation scope.

## 7. Common Technical Pitfalls

### 7.1 IP Does Not Always Equal One Service or One User

Behind **NAT**, many users share one public IP. On clouds/CDNs, many domains share one IP. DHCP-assigned IPs rotate. An IP block can cause collateral damage; an overly broad IP allow can expose more workloads than intended.

When policy needs to distinguish users or services, prefer **authenticated identity** at layers that support it, and restrict network paths to reduce exposure.

### 7.2 DNS/FQDN, CNAME, TTL, and Encrypted Paths

FQDN-based rules often require the management plane to resolve names to IPs. Resulting IPs vary by resolver, location, TTL, CDN, `CNAME`, and load balancing. Some firewalls/proxies offer FQDN objects or hostname filtering, but **support and synchronization behavior differ by vendor**.

DNS blocking at a resolver only affects queries sent to managed resolvers. Endpoints may use private DoH/DoT if permitted; DNS results may sit cached; an application can connect directly by IP. Hence, **DNS filtering does not replace firewall/egress policies**. Conversely, IP blocking cannot distinguish websites sharing one IP.

TLS encrypts HTTP payloads; SNI visibility may be limited by ECH. Filtering URLs/paths inside HTTPS requires an enforcement point authorized and able to inspect application traffic, such as a controlled proxy or the service's own gateway; never assume an L3 firewall sees URLs inside TLS.

### 7.3 IPv6 Requires Equivalent Policies

If you write only IPv4 rules, **IPv6** connections may take another path or bypass equivalent controls. Inventory IPv6 addresses, routes, `AAAA` records, IPv6 firewalls, and allowed tunnels/overlays. Simply disabling IPv6 is not automatically sufficient for policy governance.

### 7.4 Protocols, Ports, and Return Traffic

Opening TCP 443 **does not prove** traffic is valid HTTPS; UDP 443 is commonly used by HTTP/3/QUIC. DNS uses both UDP and TCP 53. ICMP serves diagnostics and network operations; hard-blocking all ICMP can break operations or protocol behavior.

With a **stateful firewall**, permitted sessions can create state for return traffic; with **stateless** ACLs, bidirectional rules may be required. NAT can translate IPs/ports along the path, so write rules from the enforcing device's perspective (pre- or post-NAT depending on platform).

### 7.5 MAC Allowlists and Wi-Fi

MAC addresses can be **spoofed** and can change via MAC randomization. MAC allowlists fit only as an auxiliary management layer or for capability-limited devices—never as strong authentication.

On capable networks, **802.1X/EAP** and AAA/RADIUS bind connections to user/device identities; NAC can return VLANs, dACLs, or access roles based on posture and policy. **MAC Authentication Bypass (MAB)** for non-802.1X devices offers weaker assurance and requires narrow network zones and proper monitoring.

## 8. Applying Allowlists/Blocklists Across Defense Layers

| Location | What Is Filtered | Policy Example | Capabilities and Limits |
|---|---|---|---|
| **Switch / WLAN NAC** | Device/user identity, port, VLAN, role | Managed devices join employee VLAN; guests join guest VLAN | 802.1X authenticates; plain MAC is easily spoofed |
| **Router / L3 ACL** | IP, subnet, protocol, port per features | Only app subnet to DB subnet on TCP 5432 | Does not understand DB ops; stateless needs return rules |
| **Stateful firewall / NGFW** | Session, IP/port, zone, sometimes app/user | Block direct Internet to DB; force path through app | App ID, TLS handling, and rule order vary by vendor |
| **VPN / ZTNA** | Principal, device, resource, context | Helpdesk group reaches only support bastion | VPN connectivity does not grant admin rights on target hosts |
| **DNS policy / RPZ** | Domain names / DNS queries | Block verified phishing domains | Does not control direct-IP connections or external resolvers |
| **Secure web gateway / proxy** | URL, domain, identity, HTTP method per features | Update workloads reach only approved vendor domains | HTTPS filtering depends on architecture and visibility |
| **WAF / API gateway** | Endpoint, method, token, request context | Block disallowed routes, rate-limit public APIs | Does not replace backend authorization checks |
| **Cloud SG / NACL** | Flows between workloads/subnets | SG opens DB 5432 only to app SG | Security Group/NACL stateful/stateless semantics vary by cloud |
| **Kubernetes NetworkPolicy** | Pod ingress/egress enforced by CNI | Only specific namespace/workload calls DB service | Does not replace RBAC/IAM, mTLS, or app authorization |
| **EDR / endpoint firewall** | Process, application, address/port | Only managed agents may connect to service | Requires tamper protection and local-privilege controls |

A block rule on DNS or a firewall reduces attack paths, yet **intrusion monitoring (IDS/IPS)** remains vital to spot unknown behaviors or policy violations. Alerts help propose new blocklist entries after verification; automated blocking needs scope limits and rollback capability.

## 9. Sample Architecture: Segmentation and Role-Based Access

Suppose an enterprise has a guest network, employee network, application zone, data zone, and management zone, alongside VPN and cloud workloads.

```mermaid
flowchart TB
    G["Guest Wi-Fi"] --> FW["Firewall / Segmentation"]
    U["Employees / Managed devices"] --> NAC["802.1X + NAC / Posture"]
    NAC --> FW
    V["Remote users"] --> ZT["VPN / ZTNA"]
    ZT --> FW
    FW --> PX["Managed web proxy / DNS"]
    FW --> APP["Application zone"]
    APP --> DB[("Database zone")]
    ADM["Admin + MFA / Bastion"] --> MGMT["Management plane"]
    MGMT --> DB
    MGMT --> APP
    APP --> C["Cloud services"]
    FW -. "Allow/deny logs" .-> SIEM["SIEM / IDS-IPS / Monitoring"]
    NAC -. "AuthZ logs" .-> SIEM
    ZT -. "Access logs" .-> SIEM
    MGMT -. "Audit" .-> SIEM
```

### Recommended Access Matrix

| Source | Destination | Condition | Decision |
|---|---|---|---|
| Guest Wi-Fi | App, DB, management networks | Any direct access | **DENY** |
| Guest Wi-Fi | Internet | Through managed access service | **Controlled ALLOW** |
| Posture-compliant employee | Reporting application | Valid HTTPS and identity | **ALLOW** on network path; app checks role |
| Employee VPN | Database directly | No business need | **DENY** |
| Reporting application | Reporting database | Exact workload/segment and DB port | **ALLOW** |
| Admin bastion | DB admin interface | MFA-authenticated admin, approved scope | **ALLOW with audit** |
| Cloud workload | Control-plane API | Job-specific privileges, no broad admin tokens | **Per IAM and egress policy** |
| All other sources | Sensitive resources | No specific rule | **Default DENY** |

This is a **target design matrix**, not a ready-to-deploy config. Never use network-layer `ALLOW` to skip authorization checks in databases, services, IAM, or APIs. Management paths require strict identity controls and auditing.

### Distinguishing Allowlists From Microsegmentation

An **allowlist** is a way of expressing permitted flows. **Microsegmentation** is a strategy for shrinking trust domains and placing policies between workloads/zones. Microsegmentation typically uses allowlists for east–west flows, while also requiring asset discovery, enforcement points, workload-change tracking, and consistent policy management.

## 10. Designing the Policy Change Process

A rule lacking an owner and review date easily turns into **stale access**. An unexpiring blocklist entry can cause outages when an IP/domain changes hands.

### Standard Workflow

1. **Request:** record owner, business function, source, destination, protocol/port, identity type, duration, impacted systems, and rationale.
2. **Inventory cross-check:** verify assets/addresses/domains and dependent flows. Check NAT, IPv6, DNS, proxies, and fallback paths.
3. **Threat modeling:** check whether the rule opens a path from a lower-trust zone to data/control planes; assess expanded privilege and blast radius if the source is compromised.
4. **Review:** check conflicts with existing rules, over-breadth, requester rights, and approvers.
5. **Pre-apply testing:** simulate traffic paths or deploy to staging; test both allowed and denied flows.
6. **Phased rollout:** canary or narrow scope, scheduled window, monitor rising denies and service health.
7. **Audit and monitor:** record rule version, author, ticket, timestamps, and impact.
8. **Expiry / recertification:** remove redundant rules, purge old IOCs, and review exceptions.

### Minimal Metadata Every Rule Should Have

```yaml
id: nac-allow-reporting-api
kind: allowlist
owner: platform-network
requestedBy: reporting-team
source: managed-employee-vpn
destination: reporting-api
service: tcp/443
reason: "Authenticated internal reporting access"
changeTicket: "CHG-EXAMPLE-001"
reviewBy: "2027-01-31"
audit:
  decisionLog: true
  logOwner: security-operations
```

This is a **governance documentation model**, not a standard device schema. In production, add zone, rule order, exact identity, environment scope, expiration, config version, and rollback path.

## 11. Monitoring Allow/Deny and Distinguishing Failures

Relying solely on blocked-packet counts can mislead. A spike in blocklist hits could indicate an attack, automated scanning bots, or a misconfigured internal app. Few allowlist hits might mean the flow is obsolete or sensors are missing logs.

### Fields Recommended in Decision Logs

| Field | Purpose |
|---|---|
| Timestamp, device, and interface/zone | Identify enforcement point and context |
| Rule ID / policy version | Identify the exact rule making the decision |
| Source/dest, IP/port/protocol, NAT translation if any | Trace the flow actually evaluated |
| User/device/workload identity if supported | Distinguish multiple principals sharing an IP |
| `ALLOW`/`DENY` action, reason, and session state | Explain the decision and error type |
| Session/correlation ID | Link firewall, VPN, DNS, proxy, and application logs |
| Hit count, duration, bytes | Spot trends and impact |
| Owner, ticket, or exception policy | Support triage, review, and audit |

Restrict log-read access because access metadata itself reveals topology, asset names, and user behavior. Never write tokens, passwords, or sensitive payloads into open logs.

### Symptom-Based Diagnosis

| Observation | Possibility | What to Check |
|---|---|---|
| DNS resolves, yet TCP times out | Firewall/ACL/route/NAT or listener | Rule logs, live routes, source/dest zones, port |
| Only IPv6 fails or differs from IPv4 | IPv6 policy not equivalent | `AAAA` records, IPv6 routes, family-specific ACLs/policies |
| CDN-backed app breaks after IP deny added | Shared IP, bad feed | IOC source, tenant/CDN, impact scope, rollback |
| Connected to VPN, yet API returns `403` | Network passed; app denied authorization | RBAC/authorization, identity, and resource |
| One browser works, another blocked by DNS | Different resolver/DoH/cache | DNS, proxy, and endpoint policy settings |
| Firewall logs ALLOW, yet web still fails | Another layer blocked, TLS/app error | Proxy, WAF, certificate, HTTP status |
| Blocked by DNS, yet client connects by IP | DNS filtering does not cover direct IP | Egress firewall, proxy, endpoint policy |
| Wi-Fi MAC accepted, yet user cannot reach apps | Passed MAC only; 802.1X/role/ACL differs | NAC logs, RADIUS, VLAN assignment |
| Access window ended, yet old traffic continues | Stateful sessions and session policy | State table, timeouts, device re-evaluation behavior |

**Investigation procedure:** reproduce under control, record source/destination/protocol, trace the path, inspect rules and connection state at each enforcement point, and check logs at the next layer. If a rule just changed, distinguish **existing sessions** from **new connections**; many platforms do not tear down old sessions immediately on rule change.

## 12. Unexpected Ways Controls Can Be Bypassed

Analyzing these gaps is for **building defenses and authorized testing**, not for dismissing filtering mechanisms as useless.

| Design Gap | Scenario | Mitigation |
|---|---|---|
| **Trusting source IP as identity** | NAT/DHCP changes or multiple users share one IP | Authenticate users/devices; bind IP to trusted sessions when needed |
| **Over-trusting MAC allowlists** | Devices use untrusted MACs | 802.1X/certificates, restricted VLANs for MAB, monitoring |
| **Controlling only IPv4** | IPv6 flows follow unintended paths | Synchronize IPv4/IPv6 policies and verify routes |
| **Filtering only plain DNS** | Apps use external resolvers or direct IP | Endpoint DNS controls, egress policies, and proxies |
| **Overly broad ALLOW rules** | `Any → Any` or large CIDRs left as exceptions | Shrink scope, attach owner and expiration, review |
| **Relying solely on blocklists** | IOCs change addresses or are missing from feeds | Least privilege, detection, segmentation, endpoint controls |
| **Unclear rule order/priority** | Broad allow sits above specific deny in first-match systems | Test policy evaluation and rule shadowing |
| **Checking network only, not business logic** | User reaches Admin API without role checks | Application authorization and least-privilege IAM |
| **Uninventoried cloud/overlay channels** | VPC peering, private endpoints, or tunnels take another path | Connection inventory, central policy, and flow audits |

**Suggested threat model:** “If a compromised workload can reach an administrative API from the application subnet due to an overly broad CIDR rule, it can access the control plane. The mitigation is restricting routes/ACLs to exact workloads, enforcing identity-aware authn/authz at the API, and monitoring out-of-band management connections.” This describes a risk scenario; **network reachability alone does not prove privilege escalation**.

## 13. Policy Design Lab in a Simulated Environment

Use simulated addresses from documentation ranges and private networks in an **authorized test lab**. Never modify live firewalls outside change control.

### Problem Statement

A company has these network groups:

- **Users:** `10.10.10.0/24`.
- **Applications:** `10.20.10.0/24`; reporting API at `10.20.10.20:443`.
- **Databases:** `10.30.10.0/24`; reporting DB at `10.30.10.10:5432`.
- **Management:** `10.40.10.0/24`; bastion at `10.40.10.10:22`.
- **Guest Wi-Fi:** `10.50.10.0/24`, allowed Internet access only per policy.
- **VPN:** Role-based access, not equivalent to admin by default.

Requirements: employees may call the reporting API; only the reporting API reaches the reporting DB; admins reach the bastion via the management channel; guests reach no private networks. A phishing domain blocklist is enforced at the resolver/proxy per policy, with a review schedule.

### Expected Outcome Matrix

| Source | Destination | Condition | Expected | Layer(s) to Enforce |
|---|---|---|---|---|
| Managed employee | `10.20.10.20:443` | Valid authN | ALLOW connection | Firewall/NAC + app auth |
| Regular employee | `10.30.10.10:5432` | Any | DENY | Segmentation/firewall |
| Report API workload | `10.30.10.10:5432` | Authorized workload | ALLOW | Network ACL + DB auth |
| Other workloads | `10.30.10.10:5432` | Unauthorized | DENY | Microsegmentation |
| MFA-verified admin | Bastion `:22` | From management channel | ALLOW | ZTNA/VPN + SSH auth |
| Guest Wi-Fi | `10.10/10.20/10.30/10.40` nets | Any | DENY | Guest isolation + firewall |
| Guest Wi-Fi | Internet | Via managed egress path | Limited ALLOW | Firewall/proxy |
| Reporting user | Admin API | Lacks admin role | DENY action | Application authorization |
| User device | Confirmed phishing domain | Active DNS/web policy | DENY per policy | Resolver/proxy + endpoint |

### Access Evaluator Pseudocode

This is a **first-match logic simulation** for discussing rule ordering, not a substitute for vendor-specific evaluation engines:

```python
def decide(request, ordered_rules):
    for rule in ordered_rules:
        if rule.matches(request):
            return {
                "decision": rule.action,
                "rule_id": rule.id,
            }
    return {
        "decision": "DENY",
        "rule_id": "implicit-default-deny",
    }

# "matches" is well-defined only when source/destination,
# protocol, port, identity, and scope of each condition are explicit.
# Application/IAM decisions must be tested separately.
```

Never use a policy simulator's output in place of live verification of routing, NAT, DNS, stateful sessions, and application policy.

### Minimum Test Case Suite

```gherkin
Feature: Network access control follows approved application flows

  Scenario: Application service reaches its database
    Given a trusted reporting workload in the applications zone
    When it requests the reporting database on TCP 5432
    Then the intended network path is allowed
    And database authentication is still required

  Scenario: Employee cannot directly reach the reporting database
    Given a regular employee in the users zone
    When the employee initiates a new TCP 5432 connection to reporting DB
    Then the connection is denied by segmentation policy
    And the decision identifies the applied rule

  Scenario: Guest Wi-Fi cannot access management
    Given an unauthenticated guest device in the guest Wi-Fi zone
    When it attempts a new connection to the management bastion
    Then the network policy denies access
    And no management session is established

  Scenario: VPN connectivity does not grant administrator rights
    Given a viewer user with a valid VPN session
    When the user requests an administrator-only API action
    Then the application denies that action
    And the protected resource remains unchanged
```

In test cases, separately verify **legitimate flows allowed**, **out-of-scope flows blocked**, **decision logs containing rule IDs**, and **business resources remaining unchanged** after denied requests. Additional tests can cover IPv6, DoH, pre-existing sessions across policy changes, and rollback readiness.

## 14. Operational Case Study: Blocking a Service via CDN by Mistake

**Context:** The SOC adds a risky IP to the enterprise-wide blocklist. Following the change, users report failures on two legitimate services. Investigation reveals the blocked IP is also used by multi-tenant or CDN infrastructure at that time.

**Analysis:** An IP-based rule can be broader than the actual target. An IP appearing in a risky event **does not automatically** mean every service hosted on that IP is malicious. Applying the rule network-wide spreads impact to unrelated services.

**Controlled remediation:**

1. Correlate rule hit logs, change timestamp, client scope, and affected services; preserve IOC evidence.
2. Verify the IOC's source/age and potential IP sharing. Avoid drawing conclusions from a single point-in-time DNS lookup.
3. If evidence confirms false blocking, narrow scope or roll back via emergency change procedures; select a more precise layer (proxy/domain/URL) where suitable and observable.
4. Re-test legitimate apps and ensure the real threat target remains blocked; monitor alternate bypass paths.
5. Update owner, ticket, rationale, expiry, and reactivation criteria to prevent recurrence.

**Lesson:** The broader a blocklist rule, the more rigorously you must assess **indicator accuracy**, **business impact**, and **change lifecycle**.

## 15. Review Questions and Answer Guide

1. **Does an allowlist automatically block everything not on the list?**  
   Only within an **enforcement scope** that has default deny and no other permitting rules. Always check the device's policy evaluation model.
2. **Is an IP absent from a blocklist allowed to access the Admin API?**  
   Cannot be assumed; network admission and API authorization must be verified independently.
3. **Why shouldn't MAC allowlists be treated as strong device authentication?**  
   MAC addresses are easy to spoof/randomize and do not prove device identity; 802.1X/certificates provide stronger authentication.
4. **When protecting a database, should you use an IP allowlist or database roles?**  
   Combine both: allow only necessary network paths while enforcing DB authentication and least-privilege authorization.
5. **Why are FQDN allowlists hard to operate on CDNs/cloud?**  
   Target IPs change frequently, are shared, and depend on DNS/caches/resolvers; filtering devices may only support part of the mechanism.
6. **Does a DNS domain blocklist stop every connection to that service?**  
   No. Direct IPs, cached entries, DoH, or alternate resolvers can bypass the DNS filter point.
7. **Which fields belong in decision logs to explain a blocked connection?**  
   Rule ID, source/dest, IP/port/protocol, zone, timestamp, NAT, identity if available, action, and policy version.
8. **When a new rule breaks a service, what is the safe action?**  
   Isolate the affected rule and flows using evidence, roll back or adjust under change control, and re-verify both security and functionality.

## 16. Production Implementation Checklist

- [ ] Categorized network zones, apps, data, control planes, identities, and flow owners.
- [ ] Documented **business-justified allowed flows** instead of copying all observed traffic.
- [ ] Policy enforcement points support the required condition types (IP, port, domain, identity, workload, application).
- [ ] Explicit default actions at each boundary, with verified priority/stateful/NAT semantics.
- [ ] Accounted for IPv4, IPv6, DNS, proxies, VPN, Wi-Fi, cloud, overlays, and return traffic.
- [ ] Management privileges separated from network connectivity; apps and IAM enforce authorization independently.
- [ ] Blocklists have source, confidence, scope, owner, expiration, and false-positive recovery procedures.
- [ ] Broad or temporary ALLOW rules have justification, review, expiry date, and narrowing plan.
- [ ] Positive/negative tests, decision logs, impact monitoring, and rollback plans are in place.
- [ ] Policy change permissions, rule logs, audits, and config backups are appropriately protected.

## Summary

**Allowlists** restrict access to required flows; **blocklists** deny identified risky entities or conditions. In a secure network architecture, both are complementary: use allowlists and least privilege at sensitive boundaries, and verified blocklists for incident response and residual risk reduction. Effective defense depends on enforcement placement, trusted identities, layered policies, segmentation, DNS/VPN/IDS/IPS, and verified rule operations. A connection allowed by a firewall must still pass **destination service authentication and authorization**.

**Further reading:** NIST SP 800-41 Rev. 1 (*Guidelines on Firewalls and Firewall Policy*); NIST SP 800-207 (*Zero Trust Architecture*); IEEE 802.1X (port-based network access control); RFC 5280 (X.509 certificates), RFC 7011 (IPFIX). Rule syntax, precedence, statefulness, FQDN matching, and identity integration must always be verified against your deployed platform's documentation.
