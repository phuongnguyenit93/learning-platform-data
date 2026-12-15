# Egress firewall

> **Course unit:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** Firewall  
> **Focus:** Controlling **outbound** traffic leaving a device, workload, or network zone; restricting unnecessary communication paths, preventing data leakage, and improving network visibility across segmentation, VPN, DNS, IDS/IPS, Wi-Fi, and cloud infrastructure.

## Learning objectives

After this lesson, you will be able to:

1. Explain **egress firewalls** and distinguish egress from ingress from the perspective of each security zone, interface, or workload.
2. Build an **egress traffic matrix** for workstations, servers, DMZs, databases, guest networks, VPNs, containers, and cloud workloads.
3. Combine **allowlists, default deny, DNS controls, proxies, identity, and network segmentation** to curb unauthorized outbound connections.
4. Analyze real traffic paths involving NAT, stateful filtering, IPv4/IPv6, TCP, UDP, DNS/DoH/DoT, QUIC, and overlay networks.
5. Identify risks such as command-and-control (C2), data exfiltration, SSRF, uncontrolled Internet egress points, and false positives.
6. Design policy changes with testing, log/IDS/IPS visibility, rollback plans, and exception review processes.

## 1. What is an egress firewall?

**Egress** is traffic leaving **the scope under consideration**: a host, subnet, security zone, VPC/VNet, Kubernetes cluster, or an entire organization. An **egress firewall** enforces policy on connections or packets exiting that scope—typically at connection initiation—to permit or block communication based on addresses, services, identity, or context supported by the device.

For example, an internal API is allowed to connect to a database on TCP 5432, managed DNS resolvers on UDP/TCP 53, and a specific update service. If the API tries to open a connection to an arbitrary Internet IP on TCP 443, the egress policy can deny and log it. This policy reduces the destinations a workload can contact if exploited.

**Ingress** is traffic **entering** the scope under consideration. The same connection can simultaneously be:

- **Egress** from the application zone;
- **Ingress** into the data zone;
- An internal **east–west** flow that never goes to the Internet.

Therefore, "egress" is **not synonymous** with "all traffic to the Internet." Egress rules can restrict connections from a pod to another service, from a user zone to a management zone, or from a cloud workload to a control plane.

### Comparing ingress and egress

| Perspective | Ingress firewall | Egress firewall |
|---|---|---|
| Core question | Who may enter the **zone/asset**? | Where may the **zone/asset connect to**? |
| Example | Only reverse proxy may call backend TCP 443 | Backend may only call DB TCP 5432 and managed DNS |
| Enforcement points | Perimeter firewall, host firewall, cloud SG, WAF, etc. | Internal/perimeter firewall, host firewall, SG, proxy, NetworkPolicy, etc. |
| Typical risks reduced | External attacks, unauthorized service access | Data exfiltration, C2, uncontrolled outbound connections, lateral movement |
| Limitations | Permitting inbound paths does not prove user app permissions | Blocking outbound paths does not stop data abuse over allowed destinations |

**Egress control** is an additional defensive layer. It does not replace patching, authorization, identity checks, endpoint protection, or TLS verification. When an application is compromised, restrictive egress narrows an attacker's connection options, though it does not guarantee preventing every form of abuse.

## 2. Why control outbound traffic?

In many networks, perimeter firewalls focus on traffic coming **from** the Internet into the system, while internal hosts connect out to the Internet fairly freely. That is convenient operationally, but introduces several risks:

| Scenario | What an attacker can leverage | Role of an egress firewall |
|---|---|---|
| Compromised workstation | Call a C2 server or download additional components | Restrict allowed destinations/protocols; generate logs of anomalous connections |
| Backend processing untrusted input | Send unexpected requests to management networks or metadata services | Limit workload outbound paths; complement anti-SSRF and IAM |
| Compromised service account | Use the service's network path to reach other APIs/cloud resources | Open only needed endpoints; verify permissions independently at target |
| Data exfiltration | Upload to storage, web, DNS, or pre-allowed services | Block many unapproved channels, observe anomalies; still need DLP/authorization |
| Hard-to-patch IoT devices | Call arbitrary domains or hosts | Lock connections to approved controllers, brokers, and update servers |
| Cloud workload with Internet route | Connect directly to any destination via NAT gateway | Set explicit egress policy; NAT does not automatically filter by business need |
| Guest Wi-Fi or VPN | Devices reach unnecessary internal zones | Restrict flows between guest/VPN and security zones |

A practical principle is that **each workload should only have outbound paths serving its function**. Achieving this requires knowing its true dependencies, including DNS, time sync, authentication, updates, monitoring, and health checks.

### Three security objectives

1. **Reduce reachability:** narrow the addresses, protocols, zones, and services to which a source may initiate connections.
2. **Reduce data exfiltration paths:** limit unexpected receivers and make outbound data transfer harder and more visible.
3. **Increase detectability:** record blocked connection attempts or deviations from baseline for operations/IDS/IPS investigation.

An egress firewall knows only what it can observe. A valid HTTPS connection to a permitted destination can still carry out-of-policy data if the application is abused; application-layer checks, proxies, DLP, and data policies remain necessary.

## 3. Egress by security zone and actual paths

Consider an architecture with guest Wi-Fi, internal users, public services, backends, databases, a management zone, and cloud workloads.

```mermaid
flowchart LR
    G["Guest Wi-Fi"]
    U["User / VPN"]
    DMZ["DMZ / Reverse proxy"]
    APP["Application zone"]
    DB[("Data zone")]
    MGMT["Management zone"]
    DNS["Managed DNS"]
    PX["Approved outbound proxy"]
    EF["Egress firewall / Policy enforcement"]
    INT["Internet / SaaS"]
    SOC["Logs / IDS-IPS / SIEM"]

    G -->|"Internet per guest policy"| EF
    U -->|"Web per identity policy"| PX
    DMZ -->|"Approved backends only"| APP
    APP -->|"TCP DB port"| DB
    APP -->|"Required DNS"| DNS
    APP -->|"Outbound HTTP(S) per allowlist"| PX
    APP -. "Management: deny by default" .-> MGMT
    PX --> EF
    EF --> INT
    EF -. "Decision / flow logs" .-> SOC
    PX -. "Access logs" .-> SOC
    DNS -. "Query logs" .-> SOC
```

This diagram shows **intended access paths**, not a claim that every organizational request crosses a single firewall.

Before deploying, verify:

- Which interfaces, gateways, and devices do packets traverse, **pre- or post-NAT**?
- Do IPv6, VPN split tunnels, VPC peering, private endpoints, or Kubernetes overlays take **different** paths than expected?
- Is **east–west** traffic filtered within the same subnet, node, or VPC?
- Which policy governs **session-initiating** packets versus **return traffic**?
- Are users, devices, or workloads identified by IP, certificates, identity-aware gateways, or application services?
- Are DNS and proxy settings enforced consistently across OSes, browsers, agents, and containers?

A syntactically valid rule placed at the **wrong enforcement point** will not stop flows taking another path. Audit routing, NAT, cloud policies, and host policies together.

## 4. Build an egress matrix before writing rules

A **source → destination → service → reason → action** matrix separates business intent from vendor syntax. Illustrative example:

| Source / zone | Intended destination | Protocol and port | Decision | Purpose |
|---|---|---|---|---|
| User zone | Internal DNS `10.10.70.53` | UDP/TCP 53 | **ALLOW** | Policy-compliant name resolution |
| User zone | Secure web proxy | Published proxy port | **ALLOW** | Identity/policy-governed Internet access |
| User zone | Data/Management | Any direct | **DENY** | Block direct paths to sensitive zones |
| DMZ reverse proxy | Application API `10.10.40.20` | TCP 443 | **ALLOW** | Forward legitimate requests |
| DMZ | Data zone / Cloud control plane | Any direct | **DENY** | Prevent stepping stones if public service is compromised |
| Reporting API | Reporting DB `10.10.50.30` | TCP 5432 | **ALLOW** | Business data queries |
| Reporting API | Internal DNS resolver | UDP/TCP 53 | **ALLOW** | Name resolution |
| Reporting API | Outbound proxy | Approved proxy port | **ALLOW per target policy** | Call partner APIs / updates when needed |
| Reporting API | Direct Internet | Any outside exceptions | **DENY** | Narrow egress surface |
| Data zone | Direct Internet | Any if unneeded | **DENY** | Curb exfiltration and C2 from DB |
| Guest Wi-Fi | Internal management/data | Any | **DENY** | Isolate guests |
| Monitoring agent | Managed collector | Exact telemetry port | **ALLOW** | Send logs/metrics |
| Cloud workload | Private service endpoint | Exact port, identity, and policy | **Conditional ALLOW** | Connect to managed services |
| Unapproved workload | Any new destination | No matching rule | **DEFAULT DENY** within protected scope | Curb unnecessary flows |

The `10.10.0.0/16` addresses are private network examples. In practice, add asset owners, workload IPs/clusters, TLS/authn, source NAT, failover sessions, IPv6, traffic direction, logging, and review dates.

**Do not treat the matrix as a permanently static IP list.** Partner APIs, cloud services, and CDNs change IPs. Use FQDN management, proxies, private endpoints, or identity-aware policies capable of tracking changes rather than opening the entire Internet unrestricted.

### Vendor-neutral policy-as-code

```yaml
policyId: EGRESS-REPORTING-API-001
source:
  zone: application
  workload: reporting-api
destination:
  asset: outbound-proxy
  address: 10.10.80.10/32
service:
  protocol: tcp
  port: 3128
decision: allow
businessReason: "Reporting API calls partner API through controlled proxy"
owner: reporting-platform
changeTicket: "CHG-DEMO-001"
reviewBy: "2027-02-28"
logging:
  connectionDecision: true
```

This is a **policy-intent description**, not a configuration schema directly runnable on every firewall. A typical L3/L4 firewall cannot natively understand `workload`, `reviewBy`, or asset names; it requires a policy manager, asset mapping, or an identity layer.

## 5. Allowlists, blocklists, and default deny for egress

### 5.1 Allowlist

An **egress allowlist** lists permitted destinations or flows—for instance, a backend calling only its database, DNS, monitoring, and proxy. When boundary policy uses **default deny**, new connections not matching valid rules are blocked.

This fits workloads with **fairly clear dependencies**, such as transaction servers, databases, IoT/OT, fixed-purpose cloud workloads, or management zones. The challenge is discovering all legitimate dependencies to avoid outages.

### 5.2 Blocklist

An **egress blocklist** denies IPs, domains, URLs, or indicators verified to pose risk. It complements environments needing broad Internet access, such as user zones.

Blocklists have limits: unknown or fast-changing IOCs, shared CDN/NAT IPs, domains changing providers, and stale or inaccurate feeds. **Absence from a blocklist does not mean a destination is trustworthy**, nor does it override other controls.

### 5.3 Recommended approach by zone

| Zone/workload | Commonly suitable approach | Rationale |
|---|---|---|
| Databases, backups, control planes | Very tight allowlist / no Internet by default | Few external dependencies; high compromise impact |
| Backends/APIs with partner integrations | Endpoint/service allowlist or managed proxy | Preserves function while restricting targets |
| User zone / laptops | Proxy, DNS/web security, identity-based policy & blocklist; restrict direct paths | Rich web needs; impossible to enumerate every target manually |
| Guest Wi-Fi | Isolated from internal nets, policy-filtered Internet, behavioral limits | Grants no access to enterprise networks |
| IoT/OT | Allowlist verified controllers, brokers, time sync, and update servers | Fixed-purpose devices, often difficult to monitor |
| Kubernetes/cloud workloads | Per-workload egress policy + private endpoints/IAM | Separates per-service permissions, reduces lateral movement |

**Default deny** must be rolled out with a **defined scope**, especially in production. When dependencies are uncertain, gather baselines, confirm flow owners, test in stages, and prepare rollback. Never blindly copy all observed historical traffic into allow rules, as existing traffic may already include misbehaviors.

## 6. Understanding the limits of IPs, ports, and protocols

L3/L4 egress firewalls typically filter on IP, port, protocol, interface/zone, direction, and sometimes connection state. Know what those fields **do not prove**.

| Criterion | What can be verified | Limitations |
|---|---|---|
| Source IP | Address/subnet initiating the connection | NAT, DHCP, multiple workloads sharing one IP |
| Destination IP | Address packets are sent to | One IP can host many services/tenants |
| TCP 443 | Target uses the standard HTTPS port | Does not guarantee the right app or valid data exchange |
| UDP 443 | May be QUIC/HTTP/3 or another protocol | TCP-only policies miss modern HTTPS over QUIC |
| UDP/TCP 53 | Traditional DNS | Does not cover DoH/DoT/DoQ or direct IP connections |
| TCP 853 / UDP 853 | Commonly used for DoT / DoQ | Not all encrypted DNS protocols use port 853 |
| ICMP / ICMPv6 | Diagnostics and network functions | Blocking all ICMP hampers operations or breaks IPv6 |
| IPv4 / IPv6 | Two separate address families/paths | IPv4-only policies may bypass or break IPv6 flows |

### Stateful vs. stateless

A **stateful firewall** tracks connection state. For instance, if a client in zone A is permitted to **initiate** TCP to a server in zone B, the firewall typically passes matching return packets for that accepted session depending on configuration and inspection. You do not need an overly broad inbound rule opening all ephemeral ports.

A **stateless ACL** decides per packet; it may need rules for both outbound and return directions or explicit criteria to match replies. In the cloud, security groups and network ACLs have distinct semantics by platform.

**NAT/SNAT** rewrites addresses and sometimes ports. When evaluating rules, know whether the firewall inspects **pre- or post-NAT** addresses and which path return traffic follows. A NAT gateway provides an outbound path, yet **NAT itself is not an identity- or FQDN-based egress allowlist**.

### Flows that are easily overlooked

- IPv6 having an outbound route while rules cover only IPv4.
- UDP/QUIC when proxies/firewalls inspect only TCP.
- VPN split tunnels letting part of endpoint traffic exit directly via home/guest Wi-Fi.
- Containers/pods, overlays, private routes, or VPC peering bypassing the central firewall.
- Traffic between workloads in the same subnet or node bypassing perimeter appliances.
- Sessions established before a policy change; whether active sessions are re-evaluated varies by platform.

## 7. Controlling DNS and FQDNs in egress design

DNS aids destination discovery, yet **a DNS answer does not prove an application is authorized to connect to that target**.

### 7.1 Traditional DNS and encrypted DNS

| Mechanism | Common channel | What egress policy must consider |
|---|---|---|
| Standard DNS | UDP/TCP **53** | Allow clients to query approved resolvers; do not forget TCP 53 |
| DNS over TLS (DoT) | TLS/TCP **853** | Can restrict target resolvers and verify identity where supported |
| DNS over HTTPS (DoH) | HTTPS, typically TCP/QUIC **443** | Hard to distinguish from general HTTPS web traffic by port alone |
| DNS over QUIC (DoQ) | QUIC/UDP **853** | Requires UDP policy and approved resolver endpoints |
| DNSSEC | Validates DNS integrity | Does not encrypt queries or replace egress filtering |

If the system requires internal resolvers for private names, align DNS configuration across OSes, browsers, VPNs, and workload runtimes. Letting any endpoint query external resolvers can leak internal hostnames or bypass DNS filtering policies.

**Do not assume blocking UDP/TCP 53 forces all DNS through internal resolvers.** DoH uses 443, answers may be cached, and applications can connect directly by IP or embed private resolvers. Combine **endpoint configuration + egress rules + DNS policy + proxy**.

### 7.2 FQDN allowlists

An FQDN allowlist uses names such as `updates.example.net` instead of static IP lists. Depending on the product, a firewall may resolve names and update IPs; a web proxy may filter hostnames or URLs; or DNS policy may allow/block queried names. **These three mechanisms are not equivalent.**

Issues to verify:

- Names resolving to multiple `A`/`AAAA` records, region-specific IPs, shifting TTLs, or `CNAME` chains.
- CDNs and clouds sharing IPs across many domains; permitting one IP does not guarantee permitting only one service.
- Applications following HTTP redirects or calling extra API/telemetry endpoints beyond the initial hostname.
- Policy evaluated against DNS answers at resolver A diverging from answers the app gets from resolver B.
- DNS caching, ECH, QUIC, TLS, and proxies changing hostname visibility at each checkpoint.
- Inspecting only SNI/hostnames without authenticating the channel and service may fall short of desired assurance.

Never try to "scrape all current provider IPs" into permanent rules when providers run dynamic infrastructure. Choose the right enforcement point, verify FQDN update mechanics, and plan for endpoint shifts.

## 8. Egress proxies and HTTP(S) control

When systems must call partner APIs or the Internet over HTTP(S), an **outbound proxy / secure web gateway** centralizes egress at one checkpoint. The firewall allows workloads to reach the **approved proxy**, and the proxy decides targets, methods, identity, categories, and logging per system capability.

```mermaid
sequenceDiagram
    autonumber
    participant A as Application workload
    participant F as Egress firewall
    participant P as Outbound proxy
    participant D as Destination service
    participant L as Audit / SIEM
    A->>F: Open connection to approved proxy
    F-->>A: Permit per source -> proxy rule
    A->>P: Request target access (via proxy protocol)
    P->>P: Check identity / destination / policy
    alt Target authorized
        P->>D: Connect outbound to target per policy
        D-->>P: Response
        P-->>A: Return response
        P-->>L: Log permitted access metadata
    else Target denied
        P-->>A: Deny access
        P-->>L: Log denial event
    end
```

This is a logical flow; real deployments also include DNS, TLS, proxy authentication, and return paths. **CONNECT** requests establish tunnels; how much content the proxy sees depends on whether TLS inspection is enabled, deployment authority, and privacy policies.

### Advantages and limitations

**Advantages:**

- Enforces more consistent policies across workloads and user groups.
- Controls targets by hostname/URL at the granularity supported by the proxy.
- Produces logs tying principal, workload, application, domain, and access verdict together.
- Eliminates direct Internet HTTP(S) paths from sensitive servers.

**Limitations:**

- Not all applications support proxies; some use non-HTTP(S) protocols.
- If a direct path exists bypassing the proxy, apps can evade the intended control point.
- TLS inspection carries operational, compatibility, and privacy costs; never assume it is always active or appropriate.
- Misconfigured proxy settings, DNS, certificate trust, auth, or `NO_PROXY` can break services.
- One allowed domain can host many paths/accounts; actions must still be governed at the target app or service.

**Design pattern:** the firewall restricts sources to calling only the proxy, and the proxy restricts targets; workload identity and authorization at the partner API are still enforced. If a service genuinely needs direct connectivity due to protocol constraints, grant a **narrowly scoped exception** with an owner and expiration.

## 9. Egress for cloud and Kubernetes

### 9.1 Public egress from cloud workloads

In many cloud architectures, workloads in a private subnet can still initiate Internet connections **if** routing, NAT, and security policies allow it. The label "private subnet" describes routing and inbound exposure in that specific architecture; it does not mean **default deny outbound**.

| Component | Role in egress | Common confusion |
|---|---|---|
| Route table | Selects paths to targets, NAT, private links, transit, etc. | Having a route does not mean policy allows it |
| NAT gateway | Enables outbound connectivity with translated source IP per design | Does not enforce FQDN allowlists or app permissions |
| Security group / NSG | Filters traffic at workload/NIC or cloud resource per vendor | Check platform specifics for statefulness and default rules |
| Network ACL | Filters at subnet level per supported conditions | Stateless on some platforms; return traffic must be handled |
| Cloud firewall / egress gateway | Centralized or distributed outbound checkpoint | Ineffective for paths routed around it |
| Private endpoint / service endpoint | Connects workloads to cloud services privately as configured | Still requires IAM/resource policies; grants no permissions by itself |
| IAM / workload identity | Governs API and cloud resource permissions | Does not replace network path restrictions |
| Flow logs / audit | Provides flow metadata and cloud control actions | Not full packet capture; capture limits vary by service |

When workloads access object storage or secret managers, prefer private endpoints with tight policies. However, a private endpoint **does not waive** authentication/authorization: service accounts still require least-privilege IAM scopes.

### 9.2 Kubernetes NetworkPolicy egress

Kubernetes `NetworkPolicy` defines permitted connections at the pod level, **provided the CNI/network plugin enforces it**. The example below allows pods labeled `app: reporting-api` in namespace `demo` to connect to the matching database pods in namespace `data` and to the designated DNS pods in `kube-system`.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: reporting-api-egress
  namespace: demo
spec:
  podSelector:
    matchLabels:
      app: reporting-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: reporting-db
      ports:
        - protocol: TCP
          port: 5432
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

**Limits and caveats when using this pattern:**

- Actual **namespace/pod labels**, DNS service names, and paths to DNS must be verified in your cluster. `k8s-app: kube-dns` is a common example, not universal.
- NetworkPolicies are additive: if **another policy** selects the same pod and allows extra egress, those connections are also permitted. This snippet does not guarantee blocking all other flows in every cluster.
- If an **ingress policy** protects database pods, the DB side must also allow matching ingress. NetworkPolicy governs network reachability only and **does not grant DB permissions**.
- Standard Kubernetes NetworkPolicy selects pods/IPs/ports; do not assume every CNI natively supports FQDN filtering, application identity, or proxy steering.
- Traffic via **Kubernetes Service IPs, NodeLocal DNS cache, NAT, `hostNetwork`, or egress gateways** can behave differently depending on the CNI and deployment. Test along live traffic paths.

A **default deny egress** policy for all pods in a namespace typically uses `podSelector: {}` with `policyTypes: [Egress]` and an empty egress list, though other NetworkPolicies selecting the same pods can still add allow rules. Inventory policies and verify against your CNI.

### 9.3 Hybrid, VPN, and wireless networks

- **Full-tunnel VPN:** endpoint traffic can pass through centralized egress controls, depending on routes and policies.
- **Split-tunnel VPN:** some flows exit directly through home/guest networks; data center firewalls may never see them. Combine endpoint controls and identity-based policies.
- **Guest Wi-Fi:** grant restricted Internet access isolated from app/data/management zones; watch for unexpected DNS or protocols.
- **Hybrid cloud:** VPC peering, transit gateways, dedicated links, and VPNs create extra east–west paths; audit outbound flows across every link, not just one Internet gateway.

## 10. Threat modeling: C2, data exfiltration, and SSRF

Egress firewalls reduce certain **attack paths**, though not all suspicious activity is detectable by IP/port alone. When threat modeling, document **actors, initial access, assets, network boundaries, unauthorized targets, and missing controls**.

### 10.1 Command-and-control (C2)

A compromised endpoint or workload may try to contact external control infrastructure. If the source can reach the Internet freely on all ports, the adversary has wide channel choices. Egress allowlists, proxies, and monitoring constrain those choices.

**Limitation:** if malware uses a permitted cloud service or domain without obvious anomalies, port/domain rules alone may miss it. Combine EDR, behavioral analytics, IAM, IDS/NDR, and data controls.

### 10.2 Data exfiltration

A service can be abused to send data out via HTTPS, DNS, storage APIs, or permitted channels. **Blocking all direct Internet from databases** eliminates certain exfil paths, yet the database still returns data to legitimate applications; if an application is compromised, data can still exit through allowed paths.

Model the **data path from sensitive source to external target**, rather than inspecting only one perimeter firewall. Combine authorization, token scoping, data minimization, DLP where appropriate, query auditing, and anomalous traffic monitoring.

### 10.3 Server-side request forgery (SSRF)

If an API accepts client-supplied URLs and issues network requests, the backend can be steered toward management networks, metadata services, or internal endpoints without controls.

**Defense in depth:**

- The application validates allowed destinations by business logic, sanitizing inputs and redirects.
- Egress firewalls restrict zones, IPs, ports, and endpoints the workload may reach.
- Control DNS resolution and address changes that could cause time-of-check to time-of-use discrepancies.
- Protect cloud metadata endpoints and workload identities via platform mechanisms and least-privilege tokens/IAM.
- Target services still enforce authentication and authorization.

SSRF **does not automatically grant** admin access; escalation depends on reachable paths and the privileges of the abused component.

### Sample threat statement

> A workload processing user-supplied URLs has overly broad egress to the Internet and internal networks. If manipulated into sending requests to resources unrelated to its business function, it could reach management services or exfiltrate data outside intended boundaries. Mitigate with application destination validation, zone-based egress allowlists/denies, least-privilege workload identities, and monitoring of denied requests.

| Threat / STRIDE | Risk indicator | Core controls |
|---|---|---|
| **Information disclosure** | DB/app sends unusual data volume to new targets | Egress restriction, DLP, API authz, resource logs |
| **Spoofing** | Endpoint impersonates partner/DNS service | TLS verification, DNS policy, identity-aware proxy |
| **Tampering** | Egress rule widened without change ticket | IAM/PAM, config auditing, policy review |
| **Denial of service** | Deny change breaks updaters, IdP, or DNS | Dependency testing, canary rollouts, rollback |
| **Elevation of privilege** | Workload abuses network path and broad IAM to hit control plane | Least-privilege IAM, egress restrictions, target authz |
| **Repudiation** | Unknown who changed rules or exported logs | Independent audit, versioning/tickets/owners |

## 11. Monitoring egress: firewall, proxy, DNS, and IDS/IPS

Egress logs help answer **who tried to connect where, when, and which policy handled it**. Full investigations require correlating multiple sources.

| Log source | Typical data | Investigative value |
|---|---|---|
| Firewall/SG/ACL | IP/port, direction, zone, allow/deny, rule ID, bytes | Identifies policy enforcement path and traffic patterns |
| Web proxy / SWG | Principal, hostname/URL per capability, decision, byte counts | Analyzes HTTP(S) access against target policies |
| DNS resolver | QNAME/QTYPE, client, RCODE, timestamp | Links target names to flows when clients use managed DNS |
| VPN / ZTNA / Wi-Fi NAC | User/device, session, role, VLAN, connections | Ties network sources to identity where available |
| Cloud flow logs | Connection metadata, interface, action per service | Observes private/public outbound flows in cloud |
| IDS/IPS / NDR | Alerts and visible traffic characteristics | Adds behavioral or IOC detection |
| Endpoint / EDR | Process, user, socket, and behavior | Identifies which application initiated outbound traffic |
| App/IAM audit | Resource, action, principal, response, token scope | Identifies business actions, privilege changes, exfil over valid paths |

**Avoid over-interpreting firewall logs:** an `ALLOW TCP 443` does not reveal the exact website or data exchanged, and a `DENY` does not prove malware; it may reflect a misconfigured app or missing dependency.

### Indicators warranting alerts

- Databases or control planes initiating outbound Internet connections when they have no outbound business need.
- DMZ or low-privilege services suddenly connecting to management subnets or many new endpoints.
- Spikes in denied outbound requests to unfamiliar IPs/domains outside approved flows.
- Sharp surges in outbound bytes through proxies or cloud storage compared to workload baselines.
- Workstations using unapproved DNS resolvers or initiating DoT/DoQ/DoH outside configuration.
- Egress rules opened from narrow sources to `0.0.0.0/0` or `::/0` without a change ticket.
- Sensors or firewalls stop sending logs; "no alerts" can indicate an **observability blind spot**.

Correlate signals with owners, deployments, batch windows, patching schedules, tickets, workload identities, and system logs. Retain logs per policy, protect user privacy, and avoid logging tokens or passwords in access logs.

### Sample event record

```text
time=2026-11-28T09:10:00Z
source_zone=APP source_asset=reporting-api
source_ip=10.10.40.20 destination_ip=203.0.113.77
protocol=TCP destination_port=443
policy_id=EGRESS-APP-DEFAULT-DENY action=DENY
session_state=NEW identity=workload:reporting-api
context="Unapproved outbound destination"
```

`203.0.113.0/24` is a documentation range, not a real IOC. This illustrative event indicates a new connection was denied by policy; additional logs and context are needed to determine whether it reflects misconfigured software or risky activity.

## 12. From observed baseline to enforced policy

Flipping **default deny immediately** in production without knowing dependencies can break applications, DNS, logins, or monitoring. Follow a staged process:

1. **Inventory:** list workloads, owners, roles, environments, subnets/VLANs, identities, DNS resolvers, proxies, and cloud/VPN paths.
2. **Collect flows:** observe across full business cycles—batches, backups, deployments, failovers, updates, weekend jobs—recording source → destination → protocol.
3. **Classify:** for each flow, ask whether it is legitimate, necessary, approved, and still active. Never treat all historical traffic as worthy of allowlisting.
4. **Build the matrix:** define exact destinations, services, TLS/identity, segmentation, and default action, including DNS, time sync, IdP, and monitoring.
5. **Technical validation:** ensure routes cross the PEP, NAT, IPv4/IPv6, proxy/FQDN, and stateful sessions as designed.
6. **Test:** use staging, policy simulators, or canaries; run both allowed and blocked cases.
7. **Deploy:** record versions/tickets/owners, enable logging, watch impact, and keep rollback ready.
8. **Maintain:** remove obsolete rules, review exceptions, sync IPs/FQDNs, track partner endpoint changes, and audit log/export permissions.

Some products offer **monitor-only/audit modes** for policies or suggested rules; do not assume every firewall includes this. Verify log coverage before basing decisions on it.

### Rules with expiration and ownership

```yaml
ruleId: EGRESS-PARTNER-API-TEMP
sourceZone: application
sourceWorkload: billing-service
destinationService: approved-partner-api
protocol: https
direction: outbound
action: allow
owner: billing-platform
businessReason: "Payment partner for reconciliation"
expiresAt: "2027-01-31"
changeTicket: "CHG-DEMO-087"
verification:
  positive: "Billing service connects to approved partner API"
  negative: "Billing service cannot access domains outside allowlist"
  logDecision: true
```

This sample documents process intent, not a direct L3/L4 firewall rule. `protocol: https` and service names take effect only when mapped to suitable enforcement mechanisms such as proxy/service policies.

## 13. Illustrative scenario: application calling a partner API

**Context:** an invoicing service in the application zone must send data to a partner API over HTTPS and reach DNS, time sync, and monitoring. The security team wants to block direct Internet access from the backend to reduce C2 and exfiltration risks.

**Proposed design:**

- The backend is permitted to reach **internal DNS resolvers** and **managed NTP**.
- The backend is permitted to reach the **egress proxy**; the proxy allows that service identity to call **only the approved host/path or API**, per capability.
- The backend cannot connect directly to the Internet or management zone via alternate paths.
- Partner API tokens have minimal scopes; TLS verifies hostnames and certificates; secrets are excluded from logs.
- IDS/NDR, DNS logs, proxy logs, and app audits correlate actions if unfamiliar destinations or traffic spikes appear.

### Event flow

```mermaid
sequenceDiagram
    autonumber
    participant B as Billing service
    participant D as Internal DNS
    participant P as Egress proxy
    participant F as Firewall/Network policy
    participant A as Partner API
    participant S as SIEM / Audit
    B->>D: Resolve partner hostname via approved resolver
    D-->>B: Policy-compliant resolution result
    B->>P: HTTPS request to approved destination
    P->>P: Verify identity and destination
    P->>F: Outbound connection to partner API
    F-->>P: ALLOW per proxy egress policy
    P->>A: Permitted HTTPS request
    A-->>P: API response
    P-->>B: Return response
    P-->>S: Log destination / principal / decision
    F-->>S: Log flow / rule
```

This is a logical model: an HTTP proxy may resolve DNS itself rather than the backend, and TLS may tunnel through or terminate at the proxy depending on architecture. **Measure your actual deployment** to confirm who resolves names and who validates certificates.

### Questions to verify

1. If the partner changes IPs/CDNs, can the proxy/FQDN mechanism keep up?
2. If the API redirects to another domain, is the new flow approved and filtered?
3. If the proxy fails, does the app retry/fail over cleanly or fall back to an unauthorized direct path?
4. If a service account is compromised, which APIs can its token access and what data can it send?
5. When a temporary rule is opened during an incident, who approves it, when does it expire, and who verifies removal?

## 14. Controlled egress testing

All scenarios below run in a **lab or authorized environment** using workloads and test targets you control. The objective is verifying policy—not generating traffic toward unauthorized external systems.

### Security invariants

```gherkin
Feature: Application egress follows approved dependencies

  Scenario: Application can reach its internal database
    Given the approved application workload in the application zone
    When it opens a new TCP connection to its database on port 5432
    Then the network path is allowed
    And database authentication is still required

  Scenario: Application cannot connect directly to the Internet
    Given the application workload is assigned to the restricted egress policy
    When it initiates a direct connection to an unapproved test endpoint
    Then the connection is denied by network policy
    And the deny event identifies the applied rule

  Scenario: Application may call an approved partner via proxy
    Given the application uses its authorized proxy identity
    When it requests an approved partner API destination
    Then the proxy allows the request according to policy
    And the destination and principal are recorded in audit

  Scenario: Application may not access management from the application zone
    Given a normal application workload without administrative purpose
    When it opens a new connection to a management endpoint
    Then segmentation policy denies that connection
    And no administrative session is created

  Scenario: DNS must use the approved resolver
    Given the workload is configured to use the approved internal DNS
    When it queries the internal DNS service
    Then the query is permitted
    And unauthorized direct DNS destinations are denied
```

### Measuring outcomes properly

| Test case | Layers verified | Expected result | Evidence |
|---|---|---|---|
| App → DB | Network + DB auth | Network allow; DB still verifies auth | Firewall/DB audit |
| App → direct Internet | Firewall/routing | Deny or no route, per design | Policy hit, flow logs |
| App → partner via proxy | Proxy + firewall | Allow per destination and granted identity | Proxy rule + app result |
| App → management | Segmentation | Deny, no session opened | Firewall/management logs |
| App → valid resolver | DNS + egress | Allow required DNS | DNS log, policy |
| App → external resolver | Egress | Deny prohibited DNS channels per capability | DNS/port logs, endpoint config |
| App → new target over IPv6 | IPv6 policy | Equivalent decision to IPv4 | IPv6 flow/rules |
| App → out-of-policy UDP/443 | Protocol policy | Blocked outside proxy or exceptions | UDP policy logs |

**Never equate "timeout" with "blocked by firewall."** Timeouts can result from routing, DNS, listeners, or target servers; TCP `connection refused` can mean the host actively rejected the connection. Inspect **routes, policy hits, packet/flow logs, and application responses** to classify accurately.

### Basic observation commands

On an **authorized** Linux host:

```bash
# View addresses and routes (including IPv4 routes)
ip address
ip route

# View IPv6 routes when supported
ip -6 route

# Check DNS resolution per host configuration
getent hosts partner-api.example.net

# Observe HTTPS connection to a test endpoint you manage
curl -v https://partner-api.example.net/
```

`partner-api.example.net` is illustrative; replace with a valid lab endpoint. `curl -v` shows connection/TLS details, yet does not prove all rules are right; correlate firewall, proxy, and DNS logs and verify application behavior. Never expose API keys/tokens when sharing logs.

## 15. Troubleshooting egress issues

| Symptom | Possible causes | Isolation steps |
|---|---|---|
| DNS succeeds but HTTPS times out | Routing, egress deny, proxy, or listener | Check packet path, rules, ports, NAT, state table |
| Only one CDN/API target fails | FQDN/IP shifted, redirects, shared IPs, proxy rule | Compare DNS resolver, hostname, proxy logs, endpoint |
| App fails only when using HTTP/3 | UDP 443 blocked by policy; fallback differences | Check QUIC/HTTP3 and protocol expectations |
| Works off VPN, fails on VPN | Route/tunnel, DNS/proxy, differing policies | Check full/split tunnel and actual packet path |
| Cloud private subnet still reaches Internet | NAT/default route and SG/firewall permit it | Inspect routes, NAT, SG/NACL, private endpoints |
| Pod reaches external target despite NetworkPolicy | CNI not enforcing or another policy allows it | Check CNI, policy union, egress gateway, labels |
| Firewall allows yet API returns `403` | Network allows, app/IAM denies | Check tokens, roles, scopes, app audit; do not widen firewall |
| No DNS logs for an application | Cache, alternate resolver, DoH/DoT, or direct IP | Check runtime DNS, egress, and endpoints |
| Old connections persist after deny rule | State table does not drop active sessions immediately | Check session lifetimes and re-evaluation settings |
| Traffic drops after a change | Missing dependency or rule/NAT order | Compare with baseline, owner, rule ID, deploy, rollback |
| Only IPv6 bypasses policy | Dual-stack routes/policies out of sync | Inspect IPv6, DNS AAAA, routes, and matching rules |

Typically effective workflow:

1. Record **workload/source identity, source zone, hostname/target, protocol/port, and timestamp**.
2. Check DNS, actual resolved IP, routes, and proxy configuration.
3. Locate the exact **PEP** traffic must traverse and confirm whether the rule applies.
4. Correlate session state, NAT, IPv4/IPv6, TCP/UDP, and logs from both ends.
5. Inspect TLS, HTTP status, tokens/IAM, and app permissions once network connectivity succeeds.
6. If linked to a recent change, use the change ticket and rollback plan for controlled recovery.

## 16. Operating rules and exceptions across their lifecycle

An "Allow Any → Any just to get it working" rule almost always outlives expectations and leaves broad, unowned egress permissions. Conversely, an untested sudden deny can sever DNS, SSO, OS updates, or monitoring.

### Checklist for an outbound access request

| What to confirm | Example |
|---|---|
| Requester, owner, purpose | Reporting team, partner API access |
| Exact source | Workload identity, namespace, subnet |
| Exact destination | FQDN/service or tightest CIDR |
| Protocol/port, method | HTTPS 443 via proxy; DNS to managed resolver |
| Traffic path | Firewall/proxy/NAT/IPv6/cloud egress gateway |
| Identity and channel security | mTLS/tokens/TLS validation and scopes |
| Data classification | Contains PII/secrets; is DLP/audit needed? |
| Expiration and review plan | 7-day exception, owner confirmation at expiry |
| Positive/negative tests | Calls required API; cannot call other targets |
| Logging and rollback | Rule ID, SIEM query, pre-change configuration |

For IOC blocklists, also record justification, source, confidence, expiration, and false-positive handling. An IP previously tied to malicious activity may change ownership or serve legitimate tenants later.

### Exception monitoring principles

- Alert on new egress rules opening `0.0.0.0/0` or `::/0` for sensitive zones.
- Detect expired temporary rules that remain active; enforce owner reviews.
- Check whether active traffic still uses a rule before decommissioning per process.
- Maintain audit trails of who changed what, before/after state, why, and when applied.
- Measure both **security** and **service availability** impacts after rollout.

## 17. Common misconceptions

**"Egress firewalls only filter Internet-bound connections."** No. Egress is traffic leaving any considered source scope; App → Data or Pod A → Pod B also have an egress perspective.

**"Blocking outbound TCP 80/443 stops all exfiltration."** No. Many other protocols and paths exist, and blanket blocks can break apps. Even permitted connections can be abused without authorization/DLP.

**"A NAT gateway is an outbound firewall."** Not by default. NAT translates addresses and provides connectivity; network/proxy/IAM policies are required to control allowed targets.

**"If a domain is allowlisted, connections to it are always safe."** No. Domains/IPs can change, hosting/CDNs are shared, and destination apps/data still need scrutiny.

**"Blocking DNS port 53 is enough to control domains."** No. DoH/DoT/DoQ, caching, and direct IP access complicate paths; combine resolver governance, endpoint config, and egress policies.

**"Kubernetes NetworkPolicy guarantees all other outbound traffic is blocked."** Only when the CNI enforces it and policy aggregation is accounted for; policies are additive, and host/overlay paths depend on architecture.

**"Firewall ALLOW means the user is authorized to perform the request."** No. Network reachability and application/IAM authorization are separate layers.

**"No deny logs means we are safe."** No. Traffic may traverse unmonitored paths, logging may be off, or malicious flows may use an already-permitted destination.

## 18. Practical exercise with solution

**Scenario:** A transaction service in the application zone uses PostgreSQL in the data zone, requires internal DNS, sends audit logs to a collector, and calls a single partner payment API over HTTPS. Currently the subnet firewall allows all outbound TCP/UDP to all destinations. The cloud network has a NAT gateway and a private endpoint to object storage.

**Tasks:**

1. Identify the service's legitimate egress destination groups.
2. Build a minimal allow/deny matrix, indicating where a proxy is needed.
3. Name three paths that could undermine policy effectiveness.
4. Propose logs and two negative tests.
5. Distinguish outbound connection control to the private storage endpoint from bucket operation permissions.

### Suggested solution

**(1)** Approved DNS resolvers, PostgreSQL, log collector, time sync/identity if depended upon, outbound proxy, and partner API via proxy path. Do not treat all observed traffic as legitimate without owner/business verification.

**(2)** Allow DB TCP 5432, DNS UDP/TCP 53, telemetry to the collector on its defined port, proxy on policy port, and private endpoint if needed. The proxy permits only the exact partner endpoint with appropriate TLS/identity verification. Deny direct access to the Internet, management, and unrelated subnets.

**(3)** Paths to watch: IPv6 outside IPv4 rules; cloud routes/peering/private endpoints bypassing the egress gateway; pods/hosts with additive policies or an unenforced CNI. Also VPN split tunnels or egress from downstream services invoked on the workload's behalf.

**(4)** Collect policy decision logs, proxy access logs, DNS logs, and app/IAM audits. Negative tests: workload cannot connect directly to unlisted Internet endpoints; workload cannot open sessions to the management zone. Positive tests must verify DB, DNS, logging, and partner API keep working.

**(5)** A private endpoint restricts the **network connection path** to storage via network policy; rights to create/read/delete objects belong to separate **IAM/resource policies**. A permitted private network path does not prove a workload has or should have broad bucket permissions.

## 19. Egress firewall deployment checklist

- [ ] Defined egress scope: host, pod, subnet, zone, VPC/VNet, or entire network.
- [ ] Inventoried assets, applications, owners, workload identities, and business dependencies.
- [ ] Built a source → destination → protocol/port → purpose → decision matrix per zone.
- [ ] Prioritized allowlists/default deny for sensitive workloads with tested rollouts.
- [ ] Audited DNS, TCP/UDP 53, DoH/DoT/DoQ, QUIC, IPv4/IPv6, and direct-IP flows.
- [ ] Verified routes, NAT, private endpoints, peering, VPNs, host/overlay paths, with no PEP bypasses.
- [ ] Deployed proxies or FQDN/service filtering suitable for targets whose IPs change frequently.
- [ ] Distinguished network allow from TLS validation, authorization, IAM/RBAC, and data controls.
- [ ] Blocked unneeded outbound paths from DMZ, DB, control planes, and low-privilege workloads.
- [ ] Correlated firewall/proxy/DNS/IDS/IPS/endpoint logs by rule, identity, timestamp, and flow.
- [ ] Tested policies for allowed, denied, IPv6/UDP, and pre-existing connections.
- [ ] Assigned clear owners, reasons, tickets, review/expiration dates, and rollback plans to rules, exceptions, and IOCs.
- [ ] Verified logging coverage and impact on DNS, NTP, identity, updates, backups, and monitoring.

## Conclusion

An **egress firewall** limits where a user, server, or workload may initiate connections, from the Internet to internal zones and cloud environments. Effectiveness depends on accurately understanding **business flows, enforcement points, routing, protocols, DNS, identity, and application permissions**, rather than blocking a few common ports. Combining egress allowlists, segmentation, proxy/DNS policies, authentication, IAM, IDS/IPS, and logging builds mutually reinforcing layers: curbing C2 and exfiltration paths, strengthening investigations, and preserving required system connectivity.

**Further reading:** NIST SP 800-41 Rev. 1 (*Guidelines on Firewalls and Firewall Policy*); NIST SP 800-207 (*Zero Trust Architecture*); NIST SP 800-53 control SC-7 (*Boundary Protection*); RFC 1034/1035 (DNS); RFC 7858 (DNS over TLS), RFC 8484 (DNS over HTTPS), RFC 9250 (DNS over QUIC); Kubernetes documentation on `NetworkPolicy`. Specific egress configurations must be verified against the documentation and actual behavior of the firewall, proxy, cloud provider, and CNI in operation.
