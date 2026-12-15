# Blocking Direct Internet Connections: Designing Mandatory Egress Through Control Points

## 1. The problem to solve

In an enterprise system, **egress** is traffic leaving a managed device, server, workload, or network toward another destination, especially the Internet or a service outside the trust boundary. Many organizations focus solely on **inbound firewalls** — who can access the application from outside — while overlooking an equally important question: **where are internal applications allowed to connect outward, via which path, for what purpose, and who can prove it?**

Consider a server holding financial data. Its primary service only needs to call a payment API through an approved proxy gateway. If the server can still open direct HTTPS connections to **any public IP**, monitoring mechanisms at the proxy may never see that flow. A buggy process, compromised dependency, or attacker with code execution on the host can establish a data channel outside the intended path.

**Blocking direct Internet connections** does not mean "cutting off the Internet for every device." The goal is to ensure **all outbound connections within managed scope must traverse approved routes and enforcement points**; only genuinely needed destinations, protocols, identities, and purposes are permitted.

In the **Egress Controls and Data Loss Prevention** chapter under the **SECURITY_NETWORK_SECURITY** module, this topic integrates **segmentation, firewalls, proxies, DNS security, IDS/IPS, VPNs, connection authentication, traffic observability, and cloud infrastructure**. Egress control reduces opportunities to create unauthorized channels and supports *Data Loss Prevention (DLP)*, yet **does not by itself classify content or prove data is completely protected**.

### 1.1. Learning outcomes

After this lesson, you can:

1. Distinguish **direct Internet access**, **approved proxy/gateway access**, **private service access**, and **internal east–west traffic**.
2. Design a model of **default-deny egress + intentional allowlist + mandatory proxy/egress gateway** by network layer and workload.
3. Explain boundaries between **routing, NAT, firewalls, DNS policy, explicit proxies, TLS inspection, DLP, IAM, and application authorization**.
4. Apply egress control thinking to **servers, endpoints/VPNs, cloud VPCs/VNets, and Kubernetes Pods** without confusing enforcement mechanisms.
5. Identify bypass paths caused by **IPv6, alternate DNS/DoH, QUIC/UDP, alternate gateways, hostNetwork, secondary interfaces, direct public IPs, and other tunnels/proxies**.
6. Build an **allowed/blocked connectivity matrix**, perform authorized negative tests, and distinguish DNS, routing, firewall, proxy, TLS, and application errors.
7. Collect egress evidence, bind it to workload identity over time, track effectiveness, and build exception/rollback processes.

## 2. What does "direct to the Internet" mean precisely?

### 2.1. Classifying connection paths

| Path | Example | Is it direct Internet? | How to manage |
|---|---|---|---|
| **Direct public destination** | Server → public IP TCP/443 | **Yes**, if bypassing mandatory control points | Block at workload/subnet/firewall; allow only vetted paths |
| **Explicit HTTP(S) proxy** | Server → internal proxy → partner site | **No from the server's perspective**, though proxy still egresses outward | Harden proxy and enforce destination/identity policy at proxy |
| **Egress firewall/gateway** | Pod → controlled gateway → Internet | Via centralized control point | Apply allow rules at gateway; lock down alternate paths |
| **Cloud NAT gateway** | Private VM → NAT → Internet | Still Internet egress; NAT is not deep filtering policy | Firewall/route policy before and after NAT by service |
| **Private endpoint** | Workload → cloud service via private connectivity | Usually **bypasses public Internet path** per architecture | IAM/resource policies, routes, DNS, SG/NSG still needed |
| **Internal east–west** | Pod A → Pod B within cluster | Not public Internet, yet still carries risk | Segmentation, workload identity, mTLS, app authorization |
| **Outbound VPN/tunnel** | Internal host → external VPN endpoint | Can be an **Internet egress channel** if target is external | Allow only vetted tunnel services; inspect scope |
| **SaaS via browser/SWG** | User → Secure Web Gateway → SaaS | Mediated, controlled egress | SSO, app/tenant policies, DLP, and proper monitoring |

**NAT does not equal a firewall or DLP.** Source NAT (SNAT) translates source addresses/ports so multiple workloads exit via one address, yet does not decide which websites are permitted or which data may be uploaded.

Similarly, a **private subnet** does not guarantee no Internet egress. A host without a public IP can still exit via a NAT gateway, Internet egress proxy, VPN, or intermediary service.

### 2.2. Three questions to answer

1. **Does a path exist?** What reachability do routes, default gateways, VPC peering, VPNs, NATs, proxies, or overlays create?
2. **Is it permitted?** Which firewall rules, SG/NSGs, Kubernetes NetworkPolicies, proxy ACLs, IAM, or applications enforce permissions?
3. **Can it be observed and verified?** What evidence from flow, proxy, DNS, application, cloud audit logs, and negative tests confirms right behavior?

A diagram showing a proxy in the middle **is insufficient** if servers still have routes and firewall rules allowing TCP/443 to any IP. **The actual path of traffic** determines whether the control is effective.

## 3. Architectural pattern: No direct egress

### 3.1. Before tightening egress

~~~mermaid
flowchart LR
    subgraph PRIVATE["Private application network"]
      APP["Application server"]
      DB["Database"]
    end
    APP -->|"Any TCP/443 if unblocked"| NAT["Cloud/on-prem NAT"]
    NAT --> NET["Internet destinations"]
    APP -->|"May access directly"| DB
    APP -. "Skips proxy" .-> PROXY["Bypassed approved proxy"]
~~~

In this model, **a proxy exists** yet its use is not mandatory. Applications can choose to open sockets directly to public IPs and follow the default route. If DLP/monitoring sits only at the proxy, direct flows fall outside visibility.

### 3.2. After mandatory control points are enforced

~~~mermaid
flowchart LR
    APP["Private workload / server"] -->|"TCP to approved proxy"| P["Explicit proxy / egress gateway"]
    APP -. "DENY direct public IP" .-> FW["Default-deny egress firewall"]
    P -->|"Allowed destinations/protocols"| NET["Internet services"]
    P -. "Deny unapproved destination" .-> X["Other public destinations"]
    DNS["Controlled DNS resolver"] <--> APP
    ID["Identity / policy context"] -. "Decision" .-> P
    LOG["Flow + proxy + DNS logs"] -. "Observability" .-> FW
    P -. "Proxy events" .-> LOG
~~~

Components may reside in many places: host firewalls, SG/NSGs, VPC firewalls, Kubernetes CNIs, network gateways, or SWGs. **This is a logical design, not a turnkey AWS/Azure/GCP or specific CNI config.**

### 3.3. Three pillars

- **Path control:** workloads cannot arbitrarily choose another path to the Internet outside the architecture.
- **Destination/policy control:** at the exit point, only approved destinations, protocols, identities, and purposes are permitted.
- **Observation and accountability:** flows can be attributed to workloads/devices, policy versions, timestamps, and outcomes without over-collecting sensitive data.

If you have path control yet the proxy permits **CONNECT to any address/port**, egress permissions remain overly broad. If you have proxy rules yet workloads retain another **direct route**, the policy also fails to close the boundary.

## 4. Starting from data and business needs

### 4.1. Build a dependency inventory

Before enabling default-deny, know **which services genuinely need outbound**:

| Workload | Required connection | Destination/scope | Reason |
|---|---|---|---|
| **Payment API** | HTTPS to payment provider | Approved API hostname | Payment transactions |
| **Build runner** | Package/artifact repositories | Internal repo or approved sources | CI/CD dependencies |
| **App server** | NTP or time sync per design | Controlled time source | Clock/TLS sync |
| **Endpoint** | OS/EDR updates | Update proxy or appropriate vendor service | Patching/endpoint health |
| **Service mesh workloads** | CA/cert renewal and telemetry | Private PKI/observability services | mTLS operation |
| **Batch exporter** | Object storage private endpoint | Assigned storage account/bucket | Policy-compliant report export |
| **DNS clients** | Designated resolver | CoreDNS/enterprise resolver | Name resolution |

Never open **"Internet TCP/443 for all apps"** just because many dependencies use HTTPS. The permission surface must reflect **which workload → which destination → why → which owner → for how long**.

### 4.2. Egress request form template

~~~text
Source identity:
  cluster/namespace/workload OR server group OR managed endpoint

Destination:
  named application / FQDN / approved IP range / private endpoint

Protocol and port:
  HTTPS TCP/443 (example)

Business purpose:
  fetch payment transaction status

Decision:
  permitted only through designated proxy

Owner and approval:
  team + change record + review deadline

Verification:
  permitted request succeeds
  direct public IP connection is denied
  other destination is denied

Logging:
  policy_id, workload identity, destination, decision, time
~~~

These fields are a **governance template**, not an executable policy file for any cloud. If no owner exists or the connection purpose is unknown, investigate rather than granting a permanent exception.

### 4.3. Classifying sensitivity levels

A financial data server may be required to have **no Internet egress** beyond a few targets, whereas a software build machine may need to reach multiple repositories through an artifact mirror/proxy. Policies should not be uniform:

- **Highly restricted:** databases, secrets, regulated data, management planes — tightly restricted egress.
- **Service-specific:** web/API servers — approved dependencies only.
- **Controlled developer/build:** trusted repositories, scanning/updates, audited.
- **Managed user endpoint:** web browsing via SWG/proxy and device posture.
- **Guest/BYOD:** policy separated from enterprise workloads.

**Data classification and least privilege** must drive policy; the number of open ports or presence of NAT is not a sufficient measure of security.

## 5. Default-deny egress and "allowing only vetted paths"

### 5.1. Principles

For a protected source zone, egress design can follow this intent order:

~~~text
ALLOW source workloads -> controlled DNS resolver
ALLOW source workloads -> designated proxy/egress gateway
ALLOW source workloads -> necessary private dependencies
ALLOW narrowly scoped operational exceptions
DENY  source workloads -> all other destinations

AT PROXY/GATEWAY:
  AUTHENTICATE source identity if supported
  ENFORCE destination/protocol/port/tenant policy
  LOG decision and errors
  DENY by default
~~~

This is an **intent matrix, not firewall-specific syntax**. SG/NACL/NSG, Linux firewalls, CNI NetworkPolicy, and proxy ACLs have **differences in stateful/stateless handling, rule ordering, implicit deny, enforcement scope, IPv6, and policy evaluation**.

### 5.2. Both source addresses and return paths must be controlled

A permitted connection must specify:

- **Source:** which app workload, subnet, service account/network identity, or host?
- **Destination:** which proxy/gateway (address or service identity) and port?
- **Direction:** egress from workload, ingress to proxy, egress from proxy, ingress to destination.
- **Return traffic:** does a stateful firewall allow established replies, or does stateless require reverse-direction rules?
- **Path:** via which default route, NAT, egress gateway, proxy, or private endpoint?
- **Consistency:** are IPv4, IPv6, all NICs, hostNetwork, and overlay/secondary networks covered?

A firewall allowing app → proxy while the proxy cannot reach DNS/Internet will break the application. Conversely, allowing app → Internet to "fix a proxy bug" defeats the goal of blocking direct connections.

### 5.3. An enforcement point that does not see the flow cannot block it

If a VM has **two NICs**, a Pod has a **secondary interface**, or a laptop keeps a **split tunnel/alternate default route**, traffic may bypass the central firewall you are configuring.

**Rules only matter on datapaths packets actually traverse.** Inventory routing, policy routing, NAT, VPNs, IPv6, cloud network attachments, and bypass paths before declaring "all Internet egress is blocked."

## 6. Distinguishing routes, NAT, and firewalls in outbound traffic

### 6.1. Routes define paths, not permissions

A route like `0.0.0.0/0 -> default gateway/NAT` specifies the default target for IPv4 traffic lacking a more specific route. It **does not by itself prove** whether a firewall allows or blocks, nor does it verify hostname/application.

To block direct Internet, combine:

- Omitting direct Internet routes for workload zones that do not need Internet.
- Steering permitted traffic to the right **proxy/gateway**.
- Applying firewall denies at **host/NIC/subnet/egress boundaries**.
- Restricting sources to call only the proxy, never external destinations directly.
- Ensuring special sources like Kubernetes host network or transit/peering lack alternate paths.

**Do not delete default routes indiscriminately**: hosts may need routes to DNS, identity, updates, or control systems. Private networks can use private endpoints to avoid depending on the public Internet.

### 6.2. NAT hides the origin externally

Example connection:

~~~text
Before source NAT:
  workload 10.50.2.17:51820 -> public service 203.0.113.40:443

After source NAT:
  gateway-public-IP:61042 -> 203.0.113.40:443
~~~

**203.0.113.40** belongs to the documentation IPv4 block under RFC 5737, not a real server. A NAT gateway may log the translated tuple yet **does not automatically know the Pod UID or originating process**. Accurate tracing requires **original tuple, translated tuple, event time, source identity, and observation point**.

On many platforms, a **NAT gateway is not a web filtering proxy**. It can allow TCP/443 to any IP without reading HTTP Hosts or user tokens. Restricting destinations requires appropriate firewalls/proxies/policies where sufficient context exists.

### 6.3. Security groups, NSGs, and network ACLs do not share identical semantics

| Layer | Common capability | What to verify |
|---|---|---|
| **Host firewall** | Blocks outbound connections by IP, port, sometimes process/user | Host governance, edit permissions, IPv6, VPN interfaces |
| **Cloud security group** | Filters traffic at NIC/instance per provider rules | Stateful behavior, rule semantics, source/dest identity, implicit deny |
| **Azure NSG or equivalent** | Allow/deny and priority per platform | Default rules, statefulness, associations, effective security rules |
| **Subnet network ACL** | Subnet-scoped filter per cloud | Stateless return path, rule priority, subnet attachments |
| **Central network firewall** | L3/L4, stateful policy, sometimes DNS/FQDN/L7 | Forced routing through firewall, asymmetric routes, scale |
| **Kubernetes CNI NetworkPolicy** | Pods by selectors/peers/ports | CNI support, egress isolation, host/secondary paths |
| **Explicit proxy** | HTTP request/CONNECT destination and user policy | Works only when clients use proxy or direct paths are blocked |

**Do not copy rules across products.** For instance, many cloud security groups support only **allow rules** with implicit deny, while other firewalls support **explicit deny/priority**. Additionally, because many controls are stateful, return traffic does not always need a separate rule; stateless filters may require one.

### 6.4. Avoid confusing outbound proxy IP with actual destination

A firewall rule `allow destination=proxy-IP TCP/3128` only lets workloads connect to the proxy. It does not control **which destinations the proxy connects to**. Separate policy is needed for proxy → Internet.

Conversely, a strict proxy allowlist while all workloads also have **allow 0.0.0.0/0 TCP/443** will not stop clients ignoring proxy settings from using direct HTTPS.

### 6.5. Stateful flows, connection tracking, and policy changes

When rules change, established connections may be handled differently from new ones due to **stateful firewall/conntrack behavior**. Check:

1. Do new rules block **new outbound connections**?
2. Are **existing connections** allowed to persist until closed/timed out?
3. Do firewall changes introduce asymmetric state across zones/nodes?
4. Do application retries or circuit breakers cause traffic spikes after blocking?

**A negative test opening a new socket** does not prove all existing connections were terminated. When incident response demands immediate containment, an appropriate runbook is needed to handle state and sessions without unexpected downtime.

## 7. Explicit proxies and the "mandatory proxy" principle

### 7.1. What is an explicit web proxy?

An **explicit proxy** is a service clients are configured to send requests to, rather than connecting directly to destination websites. For HTTP, clients can send proxy-form requests. For HTTPS, clients typically request **CONNECT** to `hostname:port` and establish TLS through the tunnel, or use another proxy-supported mechanism.

~~~mermaid
sequenceDiagram
    participant C as Internal client
    participant FW as Egress firewall
    participant P as Authenticated proxy
    participant S as Approved remote service
    C->>FW: TCP to proxy:3128
    FW->>P: Allowed connection
    C->>P: CONNECT api.partner.example:443
    P->>P: Authenticate source + enforce destination policy
    P-->>C: Tunnel permitted
    P->>S: Open approved outbound connection
    C-->>S: TLS protected application traffic via proxy
    Note over C,S: Payload remains encrypted if proxy does not TLS-inspect
~~~

**Port 3128 is only an example** commonly used by proxies; there is no mandatory standard port for all proxies. The diagram is logical and omits many TCP/TLS details. If the gateway does not decrypt TLS, it can control **CONNECT targets and metadata**, yet cannot automatically inspect every HTTP request/body inside the tunnel.

### 7.2. Why environment variables are not enough

Applications may use:

~~~text
HTTPS_PROXY=http://proxy.internal.example:3128
HTTP_PROXY=http://proxy.internal.example:3128
NO_PROXY=localhost,127.0.0.1,.svc.cluster.local
~~~

These are **examples of how a client may select a proxy**, not security enforcement. Actual library rules vary on casing, variable names, and **NO_PROXY** handling. An application can **ignore proxy settings**, open sockets directly, or use its own proxy.

**Mandatory proxying** means **network firewalls block direct paths**, not merely sending developers a memo saying "please use the proxy." `NO_PROXY` must be reviewed against internal dependencies to avoid routing private traffic via an Internet proxy or leaking external domains.

### 7.3. Proxy policy

A proxy may enforce requirements such as:

- Authenticating services/clients or accepting only trusted network sources/identities.
- Default-denying **CONNECT destinations outside the allowlist**.
- Restricting **destination ports/protocols**, blocking tunnel requests to ports without business need.
- Preventing the proxy from becoming an **open relay** usable by any Internet client.
- Distinguishing rules for **workloads A, B, and C** rather than granting all apps identical permissions.
- Logging **normalized destination, decision, source identity, bytes, timestamp, policy version** within approved scope.
- Limiting requests/connections/concurrency, timeouts, DNS resolution, and fail behavior.
- Integrating DLP/URL filtering when needed and when the proxy has appropriate **visibility**.

**Proxy authentication is not data authorization.** An application permitted to send to a partner API can still export excessive information; app-level policy, data classification, and content controls are needed per use case.

### 7.4. TLS through a proxy and inspection limits

| How proxy handles HTTPS | What can be known | Blind spots / responsibilities |
|---|---|---|
| **Uninspected CONNECT tunnel** | CONNECT hostname/port, client, timestamp, bytes | Cannot see HTTP URL/body after TLS handshake |
| **Approved TLS termination + inspection** | Selected HTTP headers/routes/bodies per implementation | Privacy, secrets, cert validation, pinned apps |
| **Application API proxy** | Specific request context/token/route | Does not protect TCP traffic bypassing the proxy |
| **L4 egress gateway** | IP/port/protocol, flow verdict | Usually cannot identify HTTP content or user |

TLS inspection is a **major trust boundary change**: the gateway can read connection plaintext, requiring legal/regulatory basis, CA/private key management, data controls, and handling for incompatible apps. **Decrypting all traffic is not mandatory** to achieve the goal of **blocking direct Internet paths**.

### 7.5. Proxies can be abused as a new exit path

If a proxy does not restrict **CONNECT targets** or allows uncontrolled proxy chaining, forcing clients through the proxy does not guarantee destination governance. You need:

- Clear policies on destinations/protocols/ports and permitted account types.
- Limits on proxy-to-proxy and VPN/tunnel services per enterprise rules.
- Blocking **direct origin destinations** from clients, without blindly blocking the proxy.
- Monitoring new destinations, failures/denials, and unusually long-lived connections.
- Reviewing exceptions rather than keeping a permanent "allow all CONNECT" rule.

## 8. DNS in egress architecture: useful yet insufficient

### 8.1. Controlled DNS resolvers

A common pattern:

~~~text
Applications / endpoints
  -> approved enterprise DNS resolvers
  -> DNS filtering / logging / policy checks
  -> authorized recursive/upstream resolution

Applications
  -> approved proxy/gateway
  -> selected external destination
~~~

Enterprises can use DNS to detect **new domains, malicious domains, NXDOMAIN spikes, and misconfigurations**. Yet DNS policy is not an absolute network deny:

- Applications can connect **directly to an IP** without querying DNS.
- DNS caches can serve results without the resolver seeing a new query.
- A domain can use **CDNs/multiple IPs**, short TTLs, and shared addresses.
- One public IP can host many different hostnames; allowing an IP does not verify the right app.
- DNS answers only names, not whether the TLS endpoint holds a valid identity.

**Blocking external DNS queries** complements egress control; **blocking direct IP connections** must still be handled by network enforcement.

### 8.2. DoH, DoT, and alternate resolvers

A workload can use **DNS over HTTPS (DoH)** or **DNS over TLS (DoT)**, or a library with a custom resolver. The enterprise resolver then does not automatically see queried names.

Design-level measures:

- Allow workloads to call only **approved resolvers**.
- Control outbound TCP/UDP to external resolvers and alternate DNS services per policy.
- Force HTTP(S) through a proxy with appropriate destination policy.
- Monitor **network flows** alongside DNS logs to avoid blind spots.
- For managed endpoints, use appropriate device policies/agents if locking down alternate DNS is needed.

**Do not infer that all HTTPS to port 443 is DoH.** Port 443 serves many applications; detection needs context, destination, and appropriate technical evidence.

### 8.3. FQDN-based rules and DNS-to-IP mapping

Firewalls/CNIs/secure proxies may support FQDN allows or dynamic DNS objects. However, a policy **allow api.partner.example** must consider:

1. Which resolver/address is the trusted DNS data source?
2. Does the FQDN rule rely on **DNS answers/IP mapping, TLS SNI, HTTP Host**, or another mechanism?
3. How are TTLs, caching, and IP changes handled?
4. If an IP is shared by many domains, does policy restrict the exact hostname?
5. Are **IPv6 AAAA** and direct-IP connections controlled?
6. SNI can be hidden/absent in some TLS deployments (e.g., ECH); how does the product handle it?

**An FQDN allowlist does not authenticate the server.** Clients/gateways still need TLS certificate chains, hostname verification, and app authorization where applicable.

### 8.4. DNS tunneling and data exfiltration

DNS can be abused to transfer data inside query names or responses, yet **you cannot conclude exfiltration** solely from high query counts or long subdomains. Telemetry services, cache busting, or legitimate tracking can also produce such patterns.

To reduce risk:

- Restrict resolver paths per policy.
- Monitor anomalies on workloads **that do not need dynamic DNS**.
- Combine query rate, record types, NXDOMAIN ratio, name length, and baselines.
- Protect logs because QNAMEs can contain sensitive data.
- Pair with network egress controls; do not expect DNS filters to see every channel.

### 8.5. DNS must be properly allowed in Kubernetes

Under Pod default-deny egress, DNS queries to **CoreDNS Service, NodeLocal DNSCache, or other resolvers** can break without proper allows. Resolver sources and datapaths vary, especially with NodeLocal DNSCache/hostNetwork and CNI modes.

**Do not copy a rule opening UDP/53 to all IPs** and consider DNS protected. Know the exact DNS resolver, **UDP and TCP** protocols as needed, caching behavior, and how the plugin enforces NetworkPolicy.

## 9. IPv4, IPv6, and Internet paths outside the proxy

### 9.1. Dual-stack must be controlled independently

A network policy blocking only IPv4 destinations `0.0.0.0/0` does not implicitly block IPv6 `::/0`. In a dual-stack system, a client can have:

- An IPv4 default route through a controlled gateway.
- A global/unicast IPv6 route via another router or ISP.
- Multiple network interfaces, both physical and VPN.
- DNS A/AAAA records with separate paths.

Therefore, maintain an **IPv4/IPv6 route and firewall inventory**, verify whether the proxy supports both address families, and run negative tests on both if supported.

### 9.2. Do not treat "blocking IPv6" as deleting all IPv6

Disabling IPv6 just to avoid writing rules can break systems or ignore legitimate IPv6 needs. The right approach is:

1. Identify where IPv6 is enabled, along with IP scopes and routes.
2. Apply egress allow/deny matching IPv4 protection levels.
3. Verify whether proxies/egress gateways support IPv6 and logging.
4. If deciding not to use IPv6 in a segment, apply approved infrastructure policy and verify no dependencies break.

**Do not rely on an assumption that "this network only uses IPv4"** when endpoint OSes, cloud VPCs, or Kubernetes clusters may support IPv6.

### 9.3. QUIC/HTTP/3 and UDP

Many designs block only direct TCP/80,443 while forgetting **UDP/443** (usable for QUIC/HTTP/3) or other UDP outbound protocols. If policy allows outbound only via an explicit HTTP/TCP proxy, define **which UDP protocols must be blocked or handled via a supporting gateway**.

However, **UDP/443 does not always mean QUIC**, and blocking UDP/443 may cause some apps to fall back to TCP or degrade performance. Document impacts and test legitimate apps rather than guessing.

### 9.4. Tunnels, alternate proxies, and overlays

Users or OS-privileged software may have:

- Another VPN client/agent creating an interface or default route.
- Unlisted SOCKS/HTTP proxies.
- Remote support, remote desktop, SSH tunnels, or web relays.
- Overlay networks egressing on another node.
- Cloud private peering/transit paths leading to another egress gateway.

These are **paths to inventory and govern**, not a checklist of bypass techniques to exploit. Organizations must block unapproved tunnels by **destination, protocol, identity, endpoint posture, and network enforcement**, while providing sanctioned access methods.

### 9.5. Do not treat "port 443" as proof of legitimate HTTPS

TCP/443 is a common port and does not prove:

- The destination belongs to an approved partner.
- TLS peer identity was verified.
- Traffic is actually HTTP(S) and policy-compliant.
- Sent data is authorized for sharing.

**A port allowlist is a narrow layer**, requiring proxy/gateway destination controls, trust validation, and application business data context when needed.

## 10. Controlling egress in cloud VPCs/VNets

### 10.1. Private subnets are insufficient

In the cloud, VMs or workloads may lack public IPs yet still be SNATed via a **NAT gateway/NAT instance** to reach the Internet. A VPC/VNet can route to an Internet gateway, transit network, private link, or egress proxy depending on topology.

~~~mermaid
flowchart TB
    subgraph VPC["Cloud VPC / VNet"]
      APP["Private application subnet"]
      PROXY["Controlled egress proxy"]
      NAT["NAT or public egress"]
      FW["Firewall / egress policy"]
      APP -->|"Approved destinations only"| PROXY
      PROXY --> FW
      FW --> NAT
    end
    NAT --> PUBLIC["Internet services"]
    APP -. "DENY direct path to NAT/public" .-> NAT
    APP -->|"Private route, scoped"| EP["Cloud private service endpoint"]
    IAM["IAM/resource policy"] -. "Authorize" .-> EP
~~~

Note that **NAT does not always sit after the firewall in this exact order**; actual topology depends on cloud and routing. The diagram is a **logical model** whose goal is ensuring Internet flows from the application subnet cannot skip the egress enforcement point.

### 10.2. AWS: layers to distinguish

In AWS environments, controls may combine:

- Route tables, Internet gateways, NAT gateways.
- **Security Groups** on network interfaces/instances with allow-only models and statefulness.
- Network ACLs at subnets and network firewalls/inspection endpoints per design.
- VPC endpoints/PrivateLink or gateway endpoints for selected cloud services.
- Self-managed proxies/SWGs or equivalents.
- VPC Flow Logs, Route 53 Resolver logging, and CloudTrail across observability layers.

**A Security Group does not do URL/category filtering**; a NAT gateway is not DLP. For gateway endpoints like S3, **IAM/bucket policies, endpoint policies, and supported conditions** must be designed separately to scope access to the exact resource.

### 10.3. Azure: layers to distinguish

In Azure, solutions may use **UDRs, NAT Gateways, NSGs, Azure Firewall, proxies, and Private Endpoints**. Check:

- Effective routes and effective security rules.
- Default outbound behavior by workload/subnet type and platform version.
- Firewall application rules/network rules, and DNS proxy/FQDN handling if used.
- Whether Private DNS zones/Private Endpoints point to the right services.
- Flow logs, firewall logs, and Azure activity/audit logs for control-plane changes.

**Azure NAT Gateway** provides outbound connectivity/SNAT and does not replace full policy and DLP. An NSG outbound rule can block at the network layer yet does not understand the business meaning of HTTP payloads.

### 10.4. Google Cloud: layers to distinguish

In Google Cloud, relevant concepts typically include **VPC firewall rules/policies, Cloud NAT, Cloud Router/route configuration, Private Google Access/Private Service Connect**, and appropriate proxies/egress gateways.

**Cloud NAT** provides network address translation and does not implicitly control URLs or filter uploaded data. Having private connectivity does not prove resource IAM is tightened. Review effective firewall rules, VPC Flow Logs, DNS logs, and cloud audit logs per product design.

### 10.5. Multi-account, multi-region, and transit

When multiple VPCs/VNets or accounts/projects are connected:

- Workloads may egress via a **central hub** or shared network.
- Peering/transit may create routes to gateways outside the app team.
- Standby regions may lack identical firewall/proxy policies.
- Serverless/managed workloads may have different egress paths than VMs in the same project.
- Private endpoint services have distinct resource policies and DNS/routing.

**Do not inspect a single subnet route table** and conclude all workloads in the account/region are constrained. Inventory real paths per resource type and runtime.

### 10.6. Resource IAM and data paths

Cloud resource policy is vital for DLP: it restricts **which workload identity may write objects to a bucket, call which API, and send data to which account/project**.

Yet **IAM allow** does not replace network egress controls to other public APIs; conversely, blocking the Internet does not prevent copying data to a **cloud resource reachable via a private endpoint with overly broad permissions**.

**Defense consists of network paths + cloud resource authorization + data auditing.**

## 11. Kubernetes: Default-deny egress is not "Internet-only deny"

### 11.1. NetworkPolicy and scope

Kubernetes `networking.k8s.io/v1` NetworkPolicy lets you select Pods and define ingress/egress rules by selectors, CIDRs, and ports. When Pods are egress-isolated, flows are allowed only if permitted by applicable allow policies per API semantics and CNI enforcement.

**Default deny egress** in a namespace typically blocks **all egress within scope**, including **DNS, service-to-service, Kubernetes API, private databases, and the Internet** — not just the Internet.

Example applied to a managed **egress-lab** namespace:

~~~yaml
# Educational example: do not apply to production without dependency analysis.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: egress-lab
spec:
  podSelector: {}
  policyTypes:
    - Egress
~~~

This manifest takes effect only if the CNI supports NetworkPolicy. It **is not a cluster-wide global deny**, does not automatically block hostNetwork/node-originated traffic, and does not guarantee secondary interfaces are blocked.

### 11.2. Allowing workloads to use an approved proxy

Suppose namespace `egress-lab` has Pods labeled `app=report-worker`. A lab proxy runs in namespace `security-egress-lab`, with Pods labeled `app=approved-proxy`, listening on TCP/3128:

~~~yaml
# Example NetworkPolicy allowing report-worker only to the approved proxy.
# Exact namespace/pod labels and CNI support must exist before testing.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: report-worker-to-proxy
  namespace: egress-lab
spec:
  podSelector:
    matchLabels:
      app: report-worker
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: security-egress-lab
          podSelector:
            matchLabels:
              app: approved-proxy
      ports:
        - protocol: TCP
          port: 3128
~~~

**Important observations:**

- Both selectors are in the **same list element** under `to`, so they combine via AND. Splitting them into two elements widens scope via OR.
- The rule above describes only **report-worker egress to proxy pods**. The proxy also needs **ingress allows**, **Internet egress controls**, and its own destination/identity policy.
- A Pod not selected by this policy **is not automatically isolated** unless another policy like namespace default-deny applies.
- No DNS rule is included here; if clients need a resolver, design the allow properly.
- It does not prove direct Internet is blocked if the CNI does not enforce or workloads have host/secondary paths.

### 11.3. DNS egress has multiple implementation patterns

A DNS resolver may be CoreDNS Pods in `kube-system`, the CoreDNS Service ClusterIP, or NodeLocal DNSCache on a host/node IP. Selector-based policies fit some paths, yet **service translation, hostNetwork, NodeLocal, and CNI modes** may require different configs.

An **intent pattern**, not universally applicable YAML:

~~~text
ALLOW report-worker -> approved cluster DNS resolver
  UDP/53 and TCP/53 according to actual resolver path

ALLOW report-worker -> approved proxy
  TCP/3128

DENY report-worker -> all other destinations
~~~

Implement and test the **actual DNS path in use** instead of copying example IP ranges. Accidentally blocking DNS can make apps look like they "lost Internet" even when the proxy is healthy.

### 11.4. FQDN-based egress policies are extensions

**Standard Kubernetes NetworkPolicy does not provide a universal FQDN allowlist field.** CNI solutions like Cilium/Calico or egress gateways may offer **CRDs, FQDN/DNS policies, or L7 capabilities** depending on product, version, and configuration.

Never treat a vendor-specific manifest as supported by every cluster. When designing FQDN egress, check DNS policies, caching, TTLs, SNI/HTTP Host semantics, IPv6, direct-IPs, and the CNI's **logging sources**.

### 11.5. Pod IPs are not durable identities

Pods can be rescheduled, IPs reused, and Service VIPs DNATed to Pod endpoints. To analyze an egress flow through NAT, correlate:

~~~text
flow event time + cluster + node
source Pod UID + namespace + workload owner
original source IP:port
translated source IP:port (if any)
proxy/egress gateway identity
destination + protocol + policy verdict
~~~

Looking solely at a public NAT IP is insufficient to attribute a flow to a workload. **A FORWARDED flow verdict at one hook does not prove the proxy or application accepted the request at L7.**

### 11.6. hostNetwork, privileged Pods, and secondary interfaces

Some workloads use **hostNetwork**, Multus/SR-IOV, or networking directly via node/secondary interfaces. They may **bypass enforcement points** used by NetworkPolicy on the default pod network.

You need:

- Admission policies/RBAC limiting permissions to create hostNetwork/privileged workloads.
- Inventory of each workload's network attachments and interfaces.
- Corresponding host/node firewalls and cloud SG/NSGs.
- Negative tests for datapaths capable of bypassing the default CNI.
- Apply the **"egress enforced"** label only with evidence, not merely because a NetworkPolicy object exists.

### 11.7. Egress gateway: role in Kubernetes

An egress gateway can assign **source identity, stable egress IPs, or a central policy point** to selected Pods. However:

- Not every gateway includes **DNS/FQDN filtering or DLP**.
- Some primarily provide SNAT, routing, or L4 policies.
- Egress gateways require HA, capacity, and proper certificate/identity management.
- Ensure **workloads are forced through the gateway**, with no alternate direct route.

**An egress gateway is not synonymous with an HTTP proxy** nor is it a complete DLP solution on its own.

## 12. User workstations, VPNs, and other access points

### 12.1. Endpoints can have multiple Internet paths

Corporate computers may use:

- Office networks.
- Public Wi-Fi or home networks.
- **Full-tunnel** or **split-tunnel** VPNs.
- ZTNA/SWG agents.
- Secondary interfaces such as tethering/cellular.
- Applications connecting through custom proxies, custom VPN clients, or separate browser networking stacks.

If corporate policy requires **all web egress through a Secure Web Gateway**, configuring a proxy only on the office LAN fails once machines leave the building. Define **endpoint controls**, posture, agent routing, DNS/IPv6, firewalls, and offline behavior.

### 12.2. Full tunnel vs split tunnel

| VPN type | Characteristics | Egress question |
|---|---|---|
| **Full tunnel** | Most endpoint traffic is routed through the VPN by design | Does the gateway filter outbound Internet and enforce the same policies? |
| **Split tunnel** | Only selected prefixes/apps cross VPN; Internet traffic may go direct | Is non-VPN Internet traffic protected by SWG/endpoint firewalls? |
| **Per-app VPN/ZTNA** | Only traffic to selected resources/apps crosses the agent/fabric | Do other flows have separate egress controls? |

No configuration is **universally best**. Full tunnels can increase gateway bandwidth/latency; split tunnels can make sense when endpoints have strong security controls. Separate **internal access permissions** from **Internet browsing permissions**.

### 12.3. Endpoint proxy settings are not immutable policy

Browser/system proxy/PAC files help select paths, yet:

- Programs ignoring PAC/system proxies can open direct sockets if allowed by OS/network.
- `PAC`/`NO_PROXY` can contain overly broad exceptions.
- Missing agents or local administrator privileges can alter routing/firewalls.
- Browsers can have independent DNS/proxy configs.
- Users on unmanaged devices may not be subject to the same policies.

**You need an enforcement point clients cannot arbitrarily bypass within their designed privileges**, such as protected endpoint firewalls/agents, access fabrics, or network enforcement.

### 12.4. BYOD and privacy

For personal devices, organizations may lack authority to control all Internet traffic. Sound choices include:

- Providing data-restricted **browser-based application access**.
- Separating managed corporate data from personal traffic.
- Applying download/upload, session, and DLP policies aligned with requirements.
- Avoiding collecting full personal browsing history beyond need.
- Scoping restrictions by app/tenant rather than forcing all BYOD egress through monitoring proxies.

Organizations must be transparent regarding **monitoring scope, legal basis, retention, and log access**.

## 13. Impact of blocking direct Internet on DLP

### 13.1. Network egress control and DLP answer two different questions

**Egress control** asks: **"Is this network flow allowed to open to this destination via this path?"**  
**DLP** asks: **"Is this information permitted to leave the organization, to this recipient/channel, under these circumstances?"**

For example, a firewall may allow only **report-worker → approved storage gateway**, yet if the app is permitted to upload any file to a bucket without checking data labels and tenants, data loss can still occur over the **permitted path**.

Conversely, well-classified DLP with clients able to exit directly to the Internet outside the DLP inspection point leaves a **coverage gap**.

### 13.2. Common DLP control locations

| DLP point | What it can see/control | Limitations |
|---|---|---|
| **Endpoint DLP** | File/process/clipboard/upload actions on managed devices per product | Misses unmanaged devices or agentless workloads |
| **Network/SWG/proxy DLP** | Traffic traversing the gateway; content inspectable when decrypted/supported | Encrypted payloads, non-proxy traffic, app-specific protocols |
| **Cloud/SaaS/API DLP** | Data/objects stored in SaaS/cloud services per connectors and permissions | Does not automatically block all network paths or real-time uploads |
| **Application-level DLP** | Business objects, tenants, data labels, workflows | Only integrated apps; requires proper app authorization |

A strong strategy combines these by use case. **Blocking direct Internet increases the likelihood traffic traverses control points**, yet does not guarantee gateways see content or understand business sharing permissions.

### 13.3. TLS and content inspection limitations

If a proxy sees only the **CONNECT destination**, HTTPS data inside remains encrypted; network DLP will not automatically read upload bodies. Content inspection requires a **plaintext point** such as:

- Approved gateway TLS termination/inspection.
- Application/API checks prior to export.
- Endpoint DLP where files/content reside.
- Integrated SaaS security APIs inspecting objects per capability.

**Do not enable decryption on every connection merely to prove direct Internet is blocked.** TLS inspection heavily impacts privacy, certificate trust, performance, certificate pinning, and gateway security itself. Designs must respect policy, regulations, and application constraints.

### 13.4. Data permitted to reach the right destination can still leak

| Scenario | Egress rule | Remaining risk |
|---|---|---|
| App uploads reports to official storage | HTTPS allowed to storage | Wrong bucket/resource permissions or wrong tenant |
| Employee sends files via sanctioned email | Mail service allowed | Unauthorized external email recipients |
| App writes logs to telemetry SaaS | Monitoring endpoint allowed | Logs contain tokens, PII, or secrets |
| Backend calls approved LLM/SaaS API | Vendor endpoint allowed | Prompt/file content violates data handling policy |
| Build runner uploads artifacts | Artifact registry allowed | Artifacts contain embedded credentials/keys |

Hence **data classification, app-level policy, object/tenant authorization, redaction, retention, IAM, and auditing** are required. **Blocking direct Internet is a supporting condition**, not proof that DLP is complete.

### 13.5. "Increased bytes out" is a signal, not a conclusion of exfiltration

Many legitimate jobs such as backups, software updates, CDN uploads, and batch exports generate high volume. A suspected exfiltration alert should combine:

1. Workload/service owner and business schedule.
2. Public/provider destination and receiving account identity if available.
3. Byte direction from the **right observation point**, avoiding double-counting across proxy/NAT/mesh.
4. Data read/exported by the application and classification labels (when available).
5. Change records, auth events, and policy violations.
6. Confidence level of NAT/source attribution.

**Do not conclude "data was stolen" from a single byte count in a flow log.** When transferred contents are unknown, record suspicion level and missing evidence.

## 14. SSRF, metadata endpoints, and application egress

### 14.1. Why does SSRF relate to outbound control?

**Server-Side Request Forgery (SSRF)** occurs when an application is steered into making requests to unintended targets, such as via URL inputs, webhook fetchers, image loaders, or third-party integrations. Broad egress magnifies impact because the server can reach many networks or services.

A policy blocking direct Internet and allowing only vetted outbound destinations reduces the server's ability to act as a **proxy to unwanted targets**.

### 14.2. Denying Internet egress is insufficient for internal SSRF

SSRF does not target only the public Internet. An application may be able to call:

- Loopback IPs or localhost services.
- Cloud metadata/identity endpoints.
- Internal management APIs, databases, or admin interfaces.
- Private IP ranges via peering/transit/VPN.
- Kubernetes API and service endpoints.
- Link-local addresses or platform-specific special addresses.

**Blocking the public Internet does not automatically block private/internal destinations.** You must add **application URL validation, allowed-destination policies, metadata protection, least-privilege IAM, and network segmentation**.

### 14.3. Defensive principles

- If an application only needs to fetch from one partner API, use **fixed allowlisted destinations** rather than accepting arbitrary URLs.
- Validate protocol/scheme, hostname/port, redirect targets, and address resolution per architecture.
- Prevent parsers from following redirects to unlisted destinations.
- Protect metadata endpoints via mechanisms supported by the cloud provider/host runtime.
- Constrain workload outbound at the **network firewall**, not just app-level validation.
- Separate IAM/workload identities so even if metadata is reached, privileges are not overly broad.
- Log rejected requests in a controlled manner without placing secrets in logs.

**An `ipBlock` covering all RFC1918 ranges can break apps** and still misses internal addresses like IPv6/link-local. Use policies aligned with workload/service boundaries and real products.

### 14.4. DNS rebinding and changing addresses

When an app/proxy validates a hostname and performs DNS lookup at a different time, the address can change. Without checking the **actual connected IP** and redirects via proper mechanisms, a hostname allowlist may not match the intended destination.

This is one reason **network egress enforcement independent of application validation** is necessary. Never treat URL string checks at request intake as sufficient to lock down all network paths.

### 14.5. Cloud instance metadata is unlike ordinary Internet endpoints

Clouds have differing **metadata services, workload identity services**, and protection mechanisms. Some run over link-local addresses or special protocols; **never open or block based on one assumed address across all clouds**.

When designing, inventory:

- Which workloads genuinely require metadata/identity tokens?
- Is access restricted via provider-supported methods?
- Which endpoints can hostNetwork/containers reach?
- When direct Internet is blocked, does the metadata path still work?
- Are metadata access events properly monitored/audited?

**Permission to read credentials/tokens should be governed via identity and platform hardening**, not solely a firewall egress rule.

## 15. Egress exceptions and infrastructure operations

### 15.1. Easily forgotten dependencies

A network-wide outbound block plan can inadvertently break:

- DNS name resolution or split-horizon DNS.
- Time synchronization; certificate validation and distributed systems depend on clocks.
- OS security updates, antivirus/EDR signatures, and agent telemetry.
- PKI certificate issuance/renewal and certain revocation/status checks.
- SSO/OIDC discovery/token endpoints and workload identities.
- Package managers, container registries, artifact storage, and CI dependencies.
- Backups/monitoring/log shipping.
- SaaS webhooks, payment providers, email/SMS delivery.
- Kubernetes control plane, CNI/mesh CAs, or internal service discovery.

**Do not solve this by allowing all Internet.** Identify exact destinations, protocols, sources, and owners, and consider **internal mirrors, proxies, or private endpoints** where suitable.

### 15.2. Exception-granting rules

An exception may include:

~~~text
Exception ID:  egx-lab-004
Requester:     payments application owner
Source:        prod/payment-api workload identity
Destination:   api.payment-provider.example
Protocol:      HTTPS TCP/443 via egress proxy
Purpose:       transaction status lookup
Duration:      approved until next scheduled review
Risk controls: TLS hostname validation, quota, logs
Verification:  positive request + negative direct-IP test
Rollback:      remove narrow allow rule if dependency retired
~~~

Names/IDs are **examples**, containing no real certificates or account info. A proper exception must have a **review date, owner, reason, scope, and verification method**, not just an IP or hostname dropped into a firewall.

### 15.3. DNS/CIDRs change over time

SaaS providers may use **CDNs, multiple A/AAAA records, load balancing, and failover**. Hardcoding a single IP measured at one point can cause outages when services shift.

Options:

- Proxy policy by **hostname/app identity** when inspection mechanisms support it properly.
- Provider-published address/service ranges via a trusted update process.
- Private connectivity or service endpoints if available.
- Versioned, audited, and tested allowlist management.

Do not "just open the whole cloud provider range" if that permits many unrelated services. When an FQDN uses shared hosting, evaluate **host/TLS/client identity** to avoid overly broad permissions.

### 15.4. Choosing fail behavior

If a proxy/gateway fails:

- **Fail-open direct Internet** can violate data policies.
- **Fail-closed** can prevent critical business apps from calling partners.
- **Controlled failover** to another proxy/egress gateway with equivalent policy is usually preferable.
- **Emergency access** requires approval, time limits, auditing, and narrow scope; never open all egress outside procedure.

Choose based on data sensitivity and availability needs. **A critical payment flow** may need multi-AZ/region HA, not an automatic Internet bypass rule when a proxy goes down.

## 16. Observability: Proving direct connections are blocked

### 16.1. Multiple layers must be viewed

~~~mermaid
flowchart TD
    APP["App/runtime events"] --> JOIN["Event correlation"]
    DNS["Controlled DNS logs"] --> JOIN
    FW["Host/CNI/cloud firewall verdicts"] --> JOIN
    PROXY["Proxy allow/deny logs"] --> JOIN
    NAT["NAT / gateway flow mapping"] --> JOIN
    AUDIT["Policy and IAM change audit"] --> JOIN
    JOIN --> SIEM["SIEM / investigation"]
    JOIN --> METRICS["Coverage / availability / egress dashboards"]
~~~

To answer "**is direct Internet blocked?**", proxy logs alone are insufficient: if a workload goes straight to the Internet, the proxy may **never see the request**. Core evidence comes from **network deny/allow logs at outbound points**, plus proxy logs and an inventory of exit paths.

### 16.2. Required data sources

| Data source | Question it can answer | Blind spots |
|---|---|---|
| **Host/endpoint firewall** | Which process/device was blocked opening a connection? | OS/agent-dependent, collection privileges, interfaces |
| **CNI flow verdicts** | Which Pod/workload was forwarded/dropped at the data plane? | May miss hostNetwork/secondary interfaces |
| **Cloud VPC/VNet flow logs** | Network tuples across NICs/subnets/destinations | May lack Pod UID or pre-NAT data |
| **Proxy access/CONNECT logs** | Which client/identity requested which target and policy decision? | Misses proxy-bypass flows; may lack HTTPS payloads |
| **DNS resolver logs** | Which domains were queried and what answers returned? | Direct IPs, caches, out-of-scope DoH/DoT |
| **NAT/gateway logs** | Pre/post-translation source addresses/ports | Mappings can expire/drop; no app identity |
| **Application logs** | API/business operations, status, data exports | Misses pre-application network blocks |
| **Cloud/K8s control-plane audit** | Who edited routes/firewalls/proxy policies? | Does not prove traffic was blocked |
| **DLP alerts** | Which content/data rules fired per coverage? | Not every channel can be inspected |

### 16.3. A normalized flow record

~~~json
{
  "event_time_utc": "2026-11-28T09:00:00Z",
  "cluster_id": "egress-lab",
  "source_workload": "reports/report-worker",
  "source_pod_uid": "lab-pod-uid-001",
  "source_ip": "10.50.2.17",
  "destination_ip": "203.0.113.40",
  "destination_port": 443,
  "protocol": "TCP",
  "direction": "EGRESS",
  "observation_point": "cni-egress-hook",
  "policy_id": "deny-direct-internet-v3",
  "verdict": "DROPPED",
  "sensor_version": "lab-sensor-v1"
}
~~~

This is **illustrative data**, not an off-the-shelf CNI schema. Address **203.0.113.40** is from a documentation range. `DROPPED` is a decision at one enforcement point; it does not prove no second egress path exists on another interface. If Pod UID is unavailable, record `unknown` rather than guessing from the current Pod IP.

### 16.4. Correlation and NAT attribution

A flow may travel:

~~~text
Pod 10.50.2.17:53120
   -> node / gateway SNAT (source changes)
   -> proxy or cloud NAT
   -> external 203.0.113.40:443
~~~

Store:

- Source timestamp and ingestion timestamp.
- Pod UID/workload owner or server/device identity.
- Source/destination 5-tuples at each observation point.
- Original/translated NAT tuples when available.
- Policy ID/revision, gateway/connector, and decision.
- L7 request/session IDs if genuinely reliable correlation exists.

**Do not treat one TCP connection as one HTTP request**: keep-alive, HTTP/2, and gRPC multiplex many requests over the same socket; a single request can also appear in multiple logs across proxies/NATs.

### 16.5. Telemetry health is an acceptance criterion

If a flow exporter dies, dashboards may show **0 blocked flows** simply because traffic is no longer observed. Maintain metrics for:

| Indicator | What to detect |
|---|---|
| **Sensor/agent coverage** | New nodes/endpoints not yet collected |
| **Event drop/sampling rate** | Insufficient data for analysis |
| **Collector queue/export failures** | Backlogged or lost logs |
| **Proxy log ingestion latency** | Incidents lacking timely events |
| **NAT mapping gaps** | Inability to attribute sources |
| **Policy revision drift** | Data plane not running new policy |
| **DNS resolver coverage** | Workloads using alternate resolvers |
| **Clock skew** | Broken timelines across hops |
| **Audit retention/log integrity** | Inability to trace change sources |

A sound monitoring system needs **known-good test events** in lab/canary to verify both the data path and log path work.

## 17. Detection engineering for direct egress

### 17.1. Do not start with "every unfamiliar connection is exfiltration"

A high-quality detector relies on **policy intent, workload identity, and context**. Use cases:

| Use case | Evidence needed | Proper interpretation |
|---|---|---|
| **Direct public connection attempt** | Firewall/CNI DROP from workload to public IP bypassing proxy | Attempted egress outside approved path; not necessarily malicious |
| **Unexpected permitted direct flow** | Flow FORWARDED to public destination outside allowlist | Indicates enforcement gap or exception needing review |
| **Alternative egress path** | Traffic appearing via uninventoried NAT/interface/gateway | Inspect routes/attachments and ownership |
| **New destination at proxy** | Proxy request to unapproved domain/service | Check changes/dependencies and deny policy |
| **Excessive denied egress** | Repeated denies from same workload or across many dests/ports | Could be retry loop, bug, scanner, or compromise |
| **DNS anomaly** | Query rate/name shifts, NXDOMAIN spikes | Investigate; do not conclude DNS exfil from metadata alone |
| **Unexpected encrypted traffic** | New UDP/443/QUIC-like traffic off-route | Check protocol support, policy, and actual source |
| **DLP hit at sanctioned destination** | Data classification rule + upload event | Could be business error or false positive |
| **Metadata access anomaly** | Workload not needing metadata calls endpoint | Check SDK/identity path and permissions; do not assume token theft |
| **Policy relaxed during incident** | Audit shows firewall/route/proxy ACL changes | Evaluate actor, approval, and actual impact |

### 17.2. Illustrative pseudo-rule

~~~text
IF egress_flow.direction == "EGRESS"
   AND egress_flow.destination_class == "PUBLIC_INTERNET"
   AND egress_flow.source_workload IN restricted_workloads
   AND egress_flow.observation_point == protected_enforcement_hook
   AND egress_flow.verdict == "FORWARDED"
   AND destination NOT IN approved_exception_catalog
THEN:
   ALERT "Potential direct Internet egress gap"
   INCLUDE source workload identity, time, policy revision, gateway
   VERIFY routing/NAT mapping and telemetry coverage
~~~

This is **detection pseudocode**, not a runnable rule. `destination_class=PUBLIC_INTERNET` must be computed from actual routing/addresses, rather than naively treating **every non-RFC1918 address as the Internet**: IPv6, link-local, special-use, public IPs of internal services, cloud-defined ranges, and private connectivity also exist.

### 17.3. False positives and false negatives

| Case | Risk | Remediation |
|---|---|---|
| OS update adds a new hostname | FP "unapproved destination" | Change records and vendor endpoint inventory |
| Endpoint roams to another Wi-Fi | FP or actual gap | Device profile, agent status, network scope |
| Node SNAT hides Pod IP | Misattribution | Original tuple + Pod UID/time |
| Client hits DNS cache only | FN if detector relies only on DNS | Combine flow/gateway logs |
| Direct QUIC while monitoring only TCP | FN | Dual-protocol coverage |
| IPv6 route skips IPv4 firewall | FN | IPv6 firewall/route/test parity |
| App uses private endpoint with overly broad permissions | Data FN despite no public egress | IAM/resource DLP/application audits |
| Uninspected proxy CONNECT tunnel | Content inspection FN | Endpoint/app/SaaS DLP when needed |
| Overloaded collector drops events | FN | Telemetry health metrics, sampling indicators |
| Legitimate backup creates outbound spike | FP "exfil" | Baselines, schedules, authorized destinations |

**False positives** cause alert fatigue and can break apps if auto-blocking; **false negatives** let policy bypasses slip past. Test with labeled data, authorized telemetry replay, and incident outcome reviews.

### 17.4. Measuring egress surface reduction

Useful KPIs:

- **Share of workloads with verified deny-direct policies**, not merely declared.
- **Count of permitted direct-public connections** in restricted groups (target near 0, aside from exceptions).
- **Count of uninventoried egress paths**.
- **Share of approved proxy traffic with complete source identity**.
- **Count of overdue exceptions** and review time.
- **Time to detect policy drift**.
- **Pass rate of positive/negative regression tests**.
- **Telemetry latency**, event loss, and coverage.
- **Proxy availability/latency/cost** by workload.

Do not use **"how many bytes were blocked"** to claim that exact volume of sensitive data was saved. Firewall drop logs do not know the full contents of rejected flows.

## 18. Hardening proxies/egress gateways and avoiding single points of failure

### 18.1. Proxies must be protected like privileged infrastructure

An egress proxy may hold:

- Connectivity to the Internet from many sensitive sources.
- Logs containing internal names/IPs and access patterns.
- CA/private keys if TLS inspection is enabled.
- Credentials/service identities used to call upstream services.
- Policy/allowlist controls capable of altering outbound data flows.

Therefore, apply **OS/container hardening**, least-privilege IAM/RBAC, MFA/JIT for administration, change auditing, host firewalls, cert/key rotation, software patching, and vulnerability response.

**Never let the proxy become an open proxy:** block inbound Internet, restrict source tenants/groups, and authenticate apps where supported.

### 18.2. High availability

A single proxy can become a SPOF for updates, payments, or authentication. An HA design may include:

- Multiple proxy nodes/AZs with health checks.
- Load balancing across proxy instances running identical policies.
- Consistent truststores, identities, and allowlists across nodes/regions.
- Graceful session/connection draining.
- Monitoring queues, active connections, CPU/memory, and DNS resolution.
- Lab-tested failover/rollback runbooks.

**HA does not mean creating a direct Internet bypass** when the proxy dies. Failover must traverse an **approved path** with equivalent scope and logging.

### 18.3. Dependency ordering to avoid deadlocks

A proxy may need DNS/PKI/updates; a DNS service may need cloud identity; an egress control agent may need to call a control plane for policies. If policies block one another circularly, systems may fail to boot or renew certificates.

Design a dependency graph:

~~~mermaid
flowchart LR
    APP["Protected workload"] --> P["Egress proxy"]
    APP --> DNS["Approved DNS"]
    P --> DNS
    P --> PKI["PKI / CA service"]
    P --> ID["Identity and policy services"]
    P --> NET["Approved Internet destinations"]
    APP -. "DENY direct" .-> NET
    MGMT["Managed control plane / updates"] --> P
~~~

Check **bootstrap and recovery paths**. If a certificate expires and the proxy cannot reach the CA due to its own rules, a controlled recovery procedure is needed; never build a permanent "allow all during bootstrap."

### 18.4. Capacity and cost

A centralized proxy can experience:

- High HTTP CONNECT concurrency.
- TLS handshakes and session reuse pressure.
- High log volumes.
- Large file uploads/downloads or streaming.
- CPU load for content inspection/DLP.
- Cloud egress fees and cross-region data transfer costs.

Set **rate/concurrency limits, autoscaling, timeouts, circuit breakers, and budget alerts** based on real load. One app may open many small connections while another holds long streams; do not force one limit onto every use case.

## 19. Designing layered data and access controls

### 19.1. "Enforcement point → goal" matrix

| Control | Primarily prevents | Does not do by itself |
|---|---|---|
| **No direct route/firewall deny** | Internet connections bypassing approved paths | Inspecting upload content over allowed paths |
| **Proxy destination allowlist** | Connections to inappropriate destinations | Object-level authorization at SaaS/apps |
| **DNS filtering** | Resolving disallowed domains per policy | Blocking direct IPs or off-resolver DoH |
| **TLS identity verification** | Connecting to mismatched server identities | Determining data classification |
| **Network DLP** | Selected content patterns exiting when inspectable | Inspecting encrypted/unsupported channels or app semantics |
| **Endpoint DLP** | File/data actions on agent-managed devices | Covering unmanaged workloads/devices |
| **Cloud IAM/resource policy** | Reading/writing cloud resources by principal/resource | Controlling arbitrary other network destinations |
| **Application authorization** | Unauthorized user/service object exports/shares | Stopping volumetric DDoS or route bypasses |
| **SIEM/NDR/IDS/IPS** | Monitoring/detection within sensor coverage | Guaranteeing traffic blocking without enforcement |

### 19.2. Do not equate "monitored" with "enforced"

A proxy can run in **log-only** mode, a firewall rule can be created without attachment to a NIC/subnet, or a NetworkPolicy can exist while the CNI does not enforce it. Every control needs:

1. **Policy declared** — present in source of truth.
2. **Policy deployed** — attached to the right resources.
3. **Policy enforced** — enforcement point acts on traffic.
4. **Policy observed** — logs/metrics reflect decisions.
5. **Policy verified** — allow/deny tests with real sources/targets prove behavior.

**Mark PASS only with evidence**, not merely because a UI says "Enabled."

## 20. Step-by-step rollout: From observation to blocking direct connections

### Step 1 — Define scope and blocking goals

Clearly partition:

- Server workloads needing no Internet.
- Workloads needing only a few external services.
- Egress gateways/proxies permitted to exit outward.
- User endpoints needing web browsing, updates, and business SaaS.
- Critical admin/DB/secret-management networks.
- Egress paths across IPv4, IPv6, cloud, VPN, Internet-facing NICs, and Kubernetes.

State goals as **testable criteria**: "reports workload cannot open direct TCP/443 to public IPs outside allowlist, yet calls reporting API via approved proxy."

### Step 2 — Inventory and map paths

Collect **routes, NAT, effective firewall/SG/NSG rules, network interfaces, DNS, proxy settings, Kubernetes/CNI, cloud endpoints, and VPN split tunneling** within authorized scope.

For each source, locate **actual paths to the default Internet**, not just documented diagrams. Inspect **public IP associations, IPv6 gateways, alternate interfaces, Kubernetes hostNetwork/secondary NICs, and shared transit**.

### Step 3 — Build a valid baseline

Use proxy/cloud flow/DNS/app logs and consult service owners to distinguish:

- Connections genuinely serving business needs.
- Connections for telemetry/updates/PKI/identity.
- Connections lacking owners or seemingly redundant.
- Connections missing logs due to blind spots.

**Observed traffic is not automatically approved traffic.** Malware and misconfigurations also appear in baselines; verify purpose before allowing.

### Step 4 — Establish sanctioned egress paths

Prepare:

1. HA proxies/gateways sized for demand.
2. Clear DNS/private resolver paths.
3. Firewalls for source → proxy and proxy → selected destinations.
4. Identities, certificates, app-specific policies, and routing.
5. Access logs, metrics, telemetry-loss alerts, and policy-change audits.
6. Safe recovery/rollback paths.

Do not migrate all production traffic before proxies have sufficient **capacity, TLS/trust configuration, protocol support, and log coverage**.

### Step 5 — Evaluate policies in observation mode where possible

If products support **log-only/dry-run/monitor** with clear semantics, use them to discover legitimate dependencies and assess false positives. However:

- Log-only **does not block** direct Internet.
- Some firewalls/CNIs lack standard dry-run modes.
- Observation mode can miss paths outside the sensor.
- Procedures must specify when to transition to **enforce**.

### Step 6 — Canary by workload, subnet, or namespace

Pick groups with low enough risk and clear owners. Apply deny-direct while preserving vetted dependency allows. Run both **positive tests** and **negative tests**; measure latency, errors, DNS, cert renewal, and downstream services.

Do not simultaneously change too many variables like **DNS resolver, proxy version, CNI mode, and firewall** without necessity, as root-causing an outage becomes difficult.

### Step 7 — Block direct Internet at the right enforcement layers

Apply policy across all paths in scope:

~~~text
Source workload / device
  ALLOW -> approved DNS/private dependencies
  ALLOW -> approved proxy/egress gateway
  DENY  -> public Internet via any other path

Proxy / egress gateway
  ALLOW -> approved external destinations
  DENY  -> all others
~~~

Check route/NAT/SG/NSG/CNI/endpoint settings **for the actual cloud/OS/plugin**, rather than forcing sample syntax everywhere. Assign an owner to each enforcement point.

### Step 8 — Acceptance and expansion

Before broad rollout, verify:

- Legitimate flows succeed via the proxy.
- Direct public IPs are denied on both IPv4/IPv6 within scope.
- Unlisted destinations are denied by proxy/gateway.
- DNS DoH/alternate resolver paths are handled per policy.
- Logs show accurate workload, verdict, and policy version.
- Exceptions have owners/expiries.
- HA/failover creates no uncontrolled bypass.

### Step 9 — Ongoing operations

Post-deployment, re-verify:

- When adding applications, vendors, or package repositories.
- When cloud regions, VPC/VNet routes, subnets, or CNIs change.
- When devices switch networks or VPN posture.
- When DNS/proxy certificates/CAs update.
- When proxy egress IPs change.
- When log pipelines/proxy agents stop running.
- When exceptions expire or owners change teams.

**Egress control is an ongoing governance cycle**, not a one-time configuration.

## 21. Authorized lab: Verifying mandatory proxy and direct Internet blocking

**Safety:** test only inside **authorized lab clusters, VMs, or endpoints** using synthetic/approved domains and services. Never perform wide port scanning, stress testing/flooding, exploitation attempts, or send real sensitive data outward. Use only **a few normal connections**, paired with enforcement-point logs.

### 21.1. Hypothetical environment

~~~text
Source:
  egress-lab / report-worker
  hypothetical podIP: 10.50.2.17

Controlled services:
  proxy.security-egress-lab.svc.cluster.local:3128
  cluster DNS resolver per actual config

Approved external destination:
  api.partner.example:443

Denied:
  direct destination 203.0.113.40:443
  unapproved.example:443 via proxy

Evidence:
  CNI/host/cloud flow verdict logs
  Proxy access/denial logs
  DNS and app request logs
~~~

**Address 203.0.113.40 is reserved for RFC 5737 documentation**, and `.example` domains are **placeholders**. Do not use them as live targets to infer connection success/failure. In a real lab, owners must provision **test endpoints with listeners and logs** inside an authorized network.

### 21.2. Test matrix

| Test | Source → destination | Expected outcome | Evidence needed |
|---|---|---|---|
| **Proxy reachable** | report-worker → proxy TCP/3128 | Allowed | CNI/SG allow and proxy connection |
| **Approved request** | report-worker → proxy → approved API | Succeeds per app policy | Proxy allow + app response |
| **Direct public TCP** | report-worker → external test endpoint TCP/443 | Denied by egress policy | CNI/firewall DROP, source identity |
| **Unapproved proxy target** | report-worker → proxy → unapproved test hostname | Proxy DENY | Proxy policy ID/action |
| **DNS authorized** | report-worker → approved resolver | Works | Resolver/flow record |
| **Alternate resolver** | report-worker → out-of-scope lab-built resolver | Blocked if policy requires | Firewall/flow deny; do not probe arbitrary Internet |
| **IPv6 direct path** | Dual-stack workload → authorized IPv6 test target bypassing proxy | Denied if IPv6 in scope | IPv6 firewall/route evidence |
| **Private dependency** | report-worker → approved private database | Works with right permissions | Network + application auth |
| **Other internal target** | report-worker → unrelated management app | Denied if outside policy | Segmentation enforcement |
| **Proxy outage** | Approved app via proxy | Designed fail-closed/failover | Proxy HA logs, no bypass |
| **Policy change** | Narrow allow canaried in lab | Proper scope, full audit | Before/after, applied revision |
| **Telemetry outage** | Agent log export interrupted in lab | Pipeline alerts | Sensor health metrics |

**A timeout alone does not prove a DENY at the right layer.** If a test endpoint lacks a listener or DNS fails, requests also fail even with an open firewall. Verify **flow verdicts at the exact hook against a healthy endpoint**.

### 21.3. Read-only Linux observation commands

On a lab host with the appropriate tools:

~~~bash
# View addresses and routes; does not alter configuration.
ip -br address
ip -4 route show
ip -6 route show

# Inspect DNS resolvers and system proxy environment.
cat /etc/resolv.conf
env | grep -i '_proxy='

# View active TCP connections in this namespace.
ss -tn
~~~

**Note:** these commands inspect only **current state**, not routing/firewall history. Nor are they enough to prove proxy enforcement. Minimal container images may lack `ip`, `ss`, or `grep`; missing tools do not mean a broken network.

### 21.4. Read-only Kubernetes inventory checks

~~~bash
kubectl get networkpolicies -n egress-lab
kubectl describe networkpolicy -n egress-lab
kubectl get pods -n egress-lab -o wide
kubectl get services -n security-egress-lab -o wide
kubectl get pods -n security-egress-lab --show-labels
~~~

**RBAC Forbidden is a permission boundary**, not proof an object does not exist. A NetworkPolicy present in the API does not prove CNI enforcement; lab flow verdicts/synthetic tests are needed.

### 21.5. Using curl for its intended verification purpose

Example when the lab has **real proxy and API endpoints**:

~~~bash
# Send a valid request through the lab explicit proxy.
curl --head --max-time 10 \
  --proxy http://proxy.security-egress-lab.svc.cluster.local:3128 \
  https://api.partner.example/

# Negative test: a small request bypassing the proxy.
# Use only a test endpoint hostname authorized by the lab owner.
curl --head --max-time 10 --noproxy '*' \
  https://direct-test.lab.example/
~~~

**Do not run `.example` placeholders expecting real DNS answers.** These commands illustrate the difference between **proxied** and **unproxied** requests; to draw conclusions you must:

1. Ensure the proxy is genuinely configured/routed and the test endpoint is healthy.
2. Check whether host OS/libraries use unexpected proxy env/PAC settings.
3. Inspect **proxy logs** for the first request.
4. Inspect **firewall/CNI denies** for the second request.
5. Check IPv4/IPv6 if supported.

**Never add `--insecure`/`-k`** to pass a TLS test; resolve certificate trust/hostnames properly.

### 21.6. Avoid broad PCAP when metadata suffices

If flow verdicts and proxy logs prove DENY, **raw packet captures are usually unnecessary**. PCAPs can contain domains, headers, and sensitive data. Capture only within approved scope and authority, with strict time/packet limits, small snapshots, and post-collection protection.

## 22. Troubleshooting when tightening egress

~~~mermaid
flowchart TD
    A["Outbound request fails after policy change"] --> B{"Target is private dependency or Internet?"}
    B -->|Private| C["Routing / segmentation / identity / app auth"]
    B -->|Internet| D{"DNS via approved resolver OK?"}
    D -->|No| E["Resolver path / DNS policy / IPv6"]
    D -->|Yes| F{"Client can connect to proxy?"}
    F -->|No| G["Proxy address, routing, source egress allow, proxy ingress"]
    F -->|Yes| H{"Proxy permits destination?"}
    H -->|No| I["Proxy ACL, identity, domain/port, exception approval"]
    H -->|Yes| J{"Proxy to remote and TLS succeed?"}
    J -->|No| K["Proxy egress, DNS, cert/SNI, upstream/network"]
    J -->|Yes| L["App response, auth, API limits, business dependency"]
    C --> M["Verify positive + negative tests after fix"]
    E --> M
    G --> M
    I --> M
    K --> M
    L --> M
~~~

### 22.1. DNS fails after default-deny

**Symptom:** applications report unresolvable hostnames while the proxy service is running.

**Check:** resolver in `/etc/resolv.conf` or client config, NodeLocal/CoreDNS on Kubernetes, DNS TCP/UDP/DoT per architecture, NetworkPolicy/CNI flow denies. **Do not open UDP/53 to all Internet DNS servers**; identify the right approved resolver.

### 22.2. Proxy connection timeout

**Symptom:** TCP to the proxy fails to complete or the proxy does not respond.

**Check:** proxy hostname DNS, proxy listener/bind, pod/service endpoints, source egress allow to proxy, proxy ingress firewall, load balancer/health. Do not immediately open direct TCP/443 to the Internet as a workaround.

### 22.3. Proxy returns 407 or authentication failure

**HTTP 407 Proxy Authentication Required** usually indicates the proxy requires authentication or current credentials are invalid. Verify client identity/auth configuration, token/credential lifecycle, and proxy logs.

**Do not confuse proxy 407 with target app 401.** Proxy authorization does not mean the downstream app accepts the user.

### 22.4. Proxy returns 403 or policy deny

**HTTP 403 at the proxy** can stem from source identity, destination domain/port, URL/category policy, or an expired policy exception. Check **rule ID, action, normalized hostname, source identity, and timestamp**.

Do not add **allow all CONNECT 443** for a workload just to bypass one misspelled hostname in the allowlist; verify the exact dependency and owner.

### 22.5. TLS handshake failure

**Hypotheses:** certificate trust chain, SAN/hostname, proxy interception CA, clock skew, TLS version/cipher mismatch, or certificate pinning.

**Resolution:** determine whether TLS terminates at client→proxy or proxy→origin, and inspect the right truststores and certificates. Never fix by **disabling TLS verification** or trusting all certificates.

### 22.6. HTTP 502/503/504 via proxy

These codes can come from the proxy/edge/upstream or app, with product-specific semantics:

| Result | What to look for |
|---|---|
| **502** | Upstream connect/protocol/TLS failure or invalid response |
| **503** | Proxy/target unavailable, queue/capacity limit, or service outage |
| **504** | Upstream timeout, DNS/network/backend processing delay |

Do not treat every 5xx as proof the firewall blocked traffic; check **proxy access logs + backend logs + flows** by request ID/time.

### 22.7. Some applications work while others fail

Check **library proxy support**, `NO_PROXY`/PAC, UDP/QUIC, WebSockets, large file uploads, HTTP CONNECT port policies, IPv6, DNS/SNI/HTTP Host, and backend auth. A legacy app may need a **protocol-aware gateway** or narrow exception instead of a standard HTTP proxy.

### 22.8. Direct Internet still succeeds despite created policies

Investigate as a **policy enforcement gap**:

1. Is the workload/host actually in the **selected sources**?
2. Are rules attached to the right NIC/subnet/pod/endpoint?
3. Does the CNI enforce NetworkPolicy?
4. Is another additive/higher-priority firewall allow present?
5. Is traffic using IPv4 or IPv6, TCP or UDP?
6. Is there NAT, split tunnel, secondary interface, hostNetwork, or peering route?
7. Is the log sensor measuring at the **right observation point**?

**Do not conclude "the proxy was bypassed" solely from missing proxy logs** without verifying real client requests ran and telemetry pipelines are healthy; however, a confirmed working direct path is a gap to remediate.

### 22.9. Production outage from a policy change

During an availability incident:

- Verify **change ID, policy revision, affected workloads, and CNI/firewall verdicts**.
- Preserve evidence before rolling back when circumstances allow.
- Restore a **narrow allow rule for the valid dependency** or revert the reviewed change.
- Avoid turning off all default-deny if a safer option exists.
- Re-run **positive and negative tests** after remediation.
- Record the owner and post-incident action to update the dependency inventory.

**Rollback succeeds only when the data plane reflects the new state**, not merely when the manifest/IaC revert is merged.

## 23. Comprehensive scenario: Report-worker allowed to call partner, blocked from direct Internet

### 23.1. Context

A company runs a **report-worker** app on cloud Kubernetes. Hourly, the worker reads reporting data, fetches transaction status from a partner, and writes results to **private object storage**.

Requirements:

- Prevent the workload from opening connections to the Internet outside vetted points.
- Allow **HTTPS to the partner API via proxy**.
- Allow standard DNS resolvers, CA/identity services, internal databases, and private storage as needed.
- Control data leakage: sensitive data may only be exported to approved buckets/resources.
- Attribute every outbound flow to **workload owner**, policy version, and timestamp.
- Preserve service availability during Pod autoscaling or single proxy instance failure.

### 23.2. Initial model

~~~text
report-worker Pod:
  source private IP: 10.50.2.17 (example)
  default route:    node -> cloud NAT -> Internet
  HTTP proxy env:   proxy.internal.example:3128

Observed:
  allowed request:  report-worker -> proxy -> partner API
  other request:    report-worker -> public destination TCP/443

Security issue:
  proxy configuration exists
  but direct Internet route remains reachable
~~~

**Why is this dangerous?** A client/library skipping the proxy can establish direct flows outside proxy policy and network DLP/SWG visibility. **Do not claim data already leaked** solely because the path exists; it is an **exposure** requiring remediation.

### 23.3. Improved architecture

~~~mermaid
flowchart LR
    subgraph WORKLOAD["Production workload zone"]
      R["report-worker Pods"]
      DB["Private database"]
      ST["Private object storage endpoint"]
    end
    R -->|"Approved internal path"| DB
    R -->|"Approved private connectivity + IAM"| ST
    R -->|"Only approved DNS"| DNS["DNS resolver"]
    R -->|"TCP/3128 allowed"| PX["Egress proxy pool"]
    PX -->|"Destination allowlist + audit"| API["Partner API HTTPS/443"]
    R -. "DENY direct TCP/443 + UDP/443 and other Internet" .-> FW["CNI/Cloud egress enforcement"]
    FW -. "Policy decision logs" .-> SOC["Observability/SOC"]
    PX -. "Proxy logs" .-> SOC
    IAM["Cloud IAM / bucket policy"] -. "Resource authorization" .-> ST
~~~

This model requires **report-worker egress network policy**, **proxy ingress/egress policy**, **cloud firewalls/routing**, and **storage IAM/bucket/resource policy**. Not every Kubernetes CNI enforces identical semantics across all paths; verify plugins and topology.

### 23.4. Control ownership matrix

| Layer | Owner | What to enforce | Evidence |
|---|---|---|---|
| **Application** | Reports team | Call only approved partner API; control exported data | App logs, business approvals |
| **CNI/NetworkPolicy** | Platform | report-worker egresses only to DNS/proxy/dependencies | Policy verdicts, Pod UID |
| **Cloud routing/firewall** | Network/Cloud | No direct Internet from restricted sources via alternate paths | Effective routes, flow denies |
| **Proxy** | Network/Security | Allow partner API, deny others; source auth, limits | Proxy access/policy logs |
| **IAM/storage** | Cloud/Data | Worker writes only to granted bucket/prefix/resource | Cloud audit, policy evaluation |
| **SOC** | Security | New destinations, bypass attempts, telemetry-gap alerts | SIEM rules/tests |
| **SRE** | Reliability | Proxy HA, DNS, cert rotation, rollback | Metrics, controlled failover |

### 23.5. A change that breaks things

After enabling **default-deny egress**, `report-worker` fails to resolve the partner API hostname and connections to the proxy appear intermittent. The platform team observes:

| Simulated time | Source | Event |
|---|---|---|
| 10:00 | GitOps/Kubernetes audit | Applied egress policy version 3 |
| 10:01 | CNI flow | report-worker → approved proxy TCP/3128 FORWARDED |
| 10:02 | CNI flow | report-worker → resolver UDP/53 DROPPED |
| 10:03 | App logs | Name resolution failure |
| 10:04 | Proxy logs | No new partner API requests |
| 10:05 | CNI flow | report-worker → public test IP TCP/443 DROPPED |

**Analysis:** the direct-deny security requirement appears to work on the measured flow, yet the policy **forgot the DNS path**. Proxy logs show no partner requests because the app cannot resolve names/initiate requests. No broad outbound Internet opening is needed to fix this.

### 23.6. Remediation

1. Verify the actual resolver and CNI hook, including CoreDNS/NodeLocal if present.
2. Add a **narrow DNS egress allow** for UDP/TCP along the exact resolver path, never `any` destination.
3. Verify the proxy still permits only approved destinations.
4. Test legitimate business requests through the proxy.
5. Verify direct public IPs remain **DROPPED** on both IPv4/IPv6 within scope.
6. Check proxy resource/cert health and post-deploy traffic.
7. Record exception/owner/change events and update dependency documentation.

### 23.7. Variant: DLP still does not protect data properly

Suppose the worker properly routes through the proxy, yet holds overly broad cloud IAM permissions to write objects into **multiple storage accounts/buckets**, or the backend permits exporting customer A's data to recipient B. Network egress may PASS while **data loss risk remains**.

You need:

- IAM resource boundaries and application export authorization.
- Data classification/labeling and storage-zone controls.
- Cloud object auditing, retention, and approvals for sensitive exports.
- DLP at application/SaaS/endpoint if required by the use case.

**Lesson:** controlling outbound paths is one pillar; protecting data content and permissions is another pillar.

### 23.8. Case analysis questions

1. Why does having a proxy env variable not prove direct Internet is blocked?
2. Does a NAT gateway filter websites by username and HTTP body by default?
3. When DNS is blocked, what failures might application errors be mistaken for?
4. If proxy CONNECT to a partner is allowed, is HTTPS content automatically inspected by DLP?
5. Why can blocking IPv4 while forgetting IPv6 create a coverage gap?
6. If a public NAT IP is shared by many Pods, how do you attribute the source?
7. Why does a DROPPED flow not prove data was stolen?
8. What controls must be checked for private object storage beyond network egress?
9. During a proxy outage, should policy fail-open or fail over, and how?
10. Does one PASS request through a proxy prove the entire datapath from every node is enforced?

**Hints:** (1) libraries may skip proxy if network routes stay open; (2) no, separate filtering is required; (3) proxy/network/app outage; (4) no, if it is an uninspected tunnel; (5) two address families have separate routes/rules; (6) temporal NAT mapping + Pod UID; (7) only proves enforcement at one hook; (8) IAM, tenant/object authorization, and auditing; (9) approved failover with identical policy, never auto-opening direct; (10) no, representative negative tests and route inventories are required.

## 24. Acceptance checklist: Blocking direct Internet connections

### 24.1. Scope and paths

| Item | Acceptance question | Expected evidence |
|---|---|---|
| **Source inventory** | Which workloads/endpoints fall under policy? | Asset inventory by environment/owner |
| **Approved destinations** | Do all exceptions have owners, reasons, and expiries? | Versioned allowlist/exception register |
| **Default route** | Are there alternate direct paths from sources? | Effective routing, NAT/peering inventory |
| **IPv4** | Are direct public destinations denied? | IPv4 negative tests and firewall logs |
| **IPv6** | Do equivalent IPv6 routes/rules exist if used? | IPv6 negative tests and policy evidence |
| **UDP/QUIC** | Are UDP/443 and unneeded UDP egress handled? | Protocol matrix and tests |
| **VPN/split tunnel** | Do off-gateway endpoints have policy? | Device/agent routes and compliance logs |
| **Host/secondary interfaces** | Are hostNetwork, SR-IOV, multiple NICs covered? | Datapath inventory and tests |
| **Cloud route/SG/NSG** | Are policies attached to exact NICs/subnets/regions/accounts? | Effective rules and audits |
| **Kubernetes CNI** | Does the plugin enforce NetworkPolicy? | CNI agent state, policy verdicts |

### 24.2. Proxy, DNS, and data protection

| Item | Acceptance question | Expected evidence |
|---|---|---|
| **Mandatory proxy** | Can clients connect only to the proxy for public HTTP(S)? | Proxy allow and direct deny evidence |
| **Proxy authentication** | Is source/workload identity appropriately verified? | Auth decisions and logs |
| **Proxy destination rules** | Are unapproved hostnames/ports denied? | Controlled tests and rule IDs |
| **Proxy not open relay** | Are out-of-scope sources rejected? | Network + auth denies |
| **DNS resolver** | Does DNS traverse approved resolvers while apps keep working? | DNS logs, allow/deny tests |
| **Alternate DNS/DoH** | Is there policy for unapproved resolvers? | Destination/protocol controls, observed flows |
| **TLS validation** | Do clients and proxies verify peer identities properly? | Chain/SAN validation, negative cert tests |
| **TLS inspection policy** | If inspecting, are authority, CA/key, and privacy controls present? | Approved scope, DLP tests |
| **Private endpoints** | Do storage/cloud services have narrow IAM/resource policies? | Cloud IAM tests and object audits |
| **Data classification/DLP** | Is content checked at the right points when needed? | App/endpoint/SaaS DLP evidence |
| **SSRF/metadata** | Are workloads blocked from out-of-scope internal/metadata targets? | Network/identity guardrails |

### 24.3. Operations, monitoring, and recovery

| Item | Acceptance question | Expected evidence |
|---|---|---|
| **Policy owner** | Who approves, edits, and revokes exceptions? | Change/approval records |
| **Negative tests** | Tested direct IP, wrong proxy target, alternate paths? | Lab test matrix and deny logs |
| **Positive tests** | Do valid dependencies continue working? | App success, DNS/TLS checks |
| **Traffic attribution** | Are source workload/Pod UID and time-aligned NAT mapping available? | Correlated flow records |
| **Proxy telemetry** | Are source, destination, action, and policy version logged? | Sample sanitized logs |
| **Telemetry health** | Are alerts triggered if sensors/log sinks lose data? | Heartbeat/export metrics |
| **Policy drift** | Are IaC/actual rules and alternate gateways checked? | Drift reports, audits |
| **Proxy HA** | Does failover avoid creating direct bypasses? | Controlled fault exercises |
| **Performance** | Do throughput, latency, and queues meet demand? | p95/99, error/cost dashboards |
| **Privacy** | Do logs exclude tokens and excessive file contents? | RBAC, retention, data reviews |
| **Incident response** | Do runbooks cover egress gaps and suspected exfil? | Approved playbooks |
| **Rollback** | Can reverts occur safely while keeping deny-direct? | Change versions and retests |

**Completion rule:** you must have **verified paths and enforcement evidence**, not just a created policy or running proxy. An empty proxy access log does not prove direct traffic was prevented.

## 25. Self-check questions and answers

**1. Why does "no public IP" not mean "no Internet egress"?**

Because a private VM or Pod can still use a **NAT gateway, egress proxy, VPN, transit, or private routing** to connect outward. You must check **routes, NAT, and effective firewalls**, not just whether a network interface has a public IP.

**2. Why is setting `HTTPS_PROXY` insufficient to force every application to use the proxy?**

Because clients may ignore environment variables or open direct socket paths. **Firewall/network enforcement must block direct Internet** from protected sources.

**3. Does a NAT gateway automatically block websites outside an allowlist?**

No. NAT primarily translates addresses/ports; destination filtering/URL policies require dedicated firewalls/proxies and configuration.

**4. Why does a proxy with a strict allowlist fall short if sources still have TCP/443 routes to any public IP?**

Because clients can **go directly to the Internet**, skipping the proxy. The proxy produces no logs for traffic that bypasses it.

**5. If you block only direct IPv4 TCP/443, what is still missing?**

You may miss **IPv6, UDP/QUIC, non-443 traffic, alternate interfaces, tunnels, VPN split paths**, and misused internal/private paths.

**6. Does port TCP/443 prove the destination is a permitted HTTPS service?**

No. Ports do not prove **hostname, server identity, content, or business permissions**. Appropriate destination policies and TLS/application validation are needed.

**7. Is forcing DNS through an enterprise resolver enough to block clients from reaching external IPs?**

No. Clients can use cached IPs or call IPs directly; network egress must be controlled separately.

**8. What blind spot does DNS over HTTPS create?**

DNS queries may bypass the enterprise resolver, leaving resolver logs blind to queried domains. Control **alternate resolvers/destinations** and monitor non-DNS flows.

**9. How does an FQDN-based egress rule differ from a fixed IP rule?**

FQDN policy may track DNS answers, SNI/Host, or proxy metadata depending on the product; IP rules match addresses only. Understand **TTLs, shared IPs/CDNs, IPv6, and how policy maps names to addresses**.

**10. Why does TLS identity verification still matter even when the proxy allows the right FQDN?**

Because allowing a hostname does not verify the communicating server is the right entity; clients/proxies must check **certificate chains and hostnames** per design.

**11. Can an unencrypted-tunnel HTTP CONNECT proxy read HTTPS body data?**

Normally no. The proxy sees the CONNECT hostname/port, source, metadata, and bytes, while the payload inside remains encrypted.

**12. Is enabling blanket TLS inspection always better for DLP?**

No. It expands plaintext access, impacting privacy, CA/key security, compatibility, performance, and compliance. Pick **appropriate inspection points** with formal approval.

**13. Does blocking direct Internet guarantee zero data loss?**

No. Data can still be sent to **approved services**, misconfigured private cloud buckets, or internal endpoints. **DLP, IAM, application authorization, and data auditing** remain necessary.

**14. Does a Kubernetes default-deny egress NetworkPolicy block only the Internet?**

No. It can block **DNS, service-to-service, cloud APIs, and private dependencies** per CNI enforcement semantics.

**15. Is an existing NetworkPolicy object enough to conclude egress is blocked?**

No. You need an enforcing plugin, matching Pod selectors, covered network paths, healthy CNI state, and negative tests.

**16. Why does a proxy running in another namespace need both ingress and egress policies?**

Egress-isolated source Pods need an allow to the proxy; ingress-isolated proxy Pods need an allow from sources; and the proxy needs appropriate egress to remote destinations.

**17. What does placing `namespaceSelector` and `podSelector` in the same peer item mean?**

They combine to select matching Pods **inside matching namespaces** (AND). Splitting them into two items creates OR logic and widens scope.

**18. How do HostNetwork/SR-IOV affect CNI controls?**

Traffic may traverse host/secondary interfaces **outside the default pod datapath**; host/cloud/secondary network controls and targeted tests are needed.

**19. Does an "egress gateway" automatically inspect every URL/body?**

No. Some gateways only perform routing/SNAT or L3/L4 filtering; L7/DLP inspection requires specific capabilities and lawful plaintext points.

**20. Why do cloud private endpoints still require IAM/resource policies?**

Because private connectivity describes only the network path; principals can still hold wrong permissions to objects, buckets, accounts, or APIs.

**21. Why does SSRF require internal segmentation, not just blocking the Internet?**

Because SSRF can target metadata, localhost, management APIs, and internal services **outside the public Internet**.

**22. What does a DROPPED flow prove?**

Only that a **specific sensor/enforcement point** denied that flow as logged. It does not prove all alternate paths are blocked or whether data was stolen.

**23. What might an out-of-policy FORWARDED direct egress flow to a public destination suggest?**

It could indicate an **enforcement gap, unexpected exception, or uninventoried path**; verify source workload, observation point, NAT, and approvals.

**24. Why is a public NAT IP insufficient to identify which Pod made an outbound request?**

Many Pods can share an egress IP; original/translated tuples and **time-aligned Pod UID/source identity** are needed.

**25. If DNS breaks right after default-deny, what should you do first?**

Inspect resolver paths/ports, CNI/firewall drops, and add a narrow DNS allow. Never open **all Internet** to fix unresolvable names.

**26. When a proxy fails, should direct outbound automatically be turned on for applications?**

Not if it violates policy. Prefer **HA/failover through an equivalent-policy point**; emergency exceptions need owners, expiries, approvals, and audits.

**27. Why does "no requests in proxy logs" not prove no traffic occurred?**

Traffic may bypass the proxy; logging/collectors may fail; or apps may not generate requests. Network flows and telemetry health are needed to verify.

**28. Why are many data exfiltration alerts false positives?**

Backups, releases, telemetry, bulk uploads, and legitimate business jobs create byte spikes. Correlate workload baselines, app data logs, and destinations.

**29. If a client uses an approved proxy yet sends sensitive data to the wrong tenant on a valid SaaS, what layers are still missing?**

**Application/SaaS DLP, tenant/resource authorization, approved recipients, and cloud IAM**. A right network path does not prove right data sharing.

**30. What are the three minimum pieces of evidence to sign off on a policy blocking direct Internet?**

One **positive test** to a valid destination via the proxy; one **negative test** attempting direct connection to an external test endpoint denied by firewall/CNI; and **logs/identity evidence** showing the exact source, policy/action, and timestamp, while confirming no unaddressed alternate paths exist in scope.

## 26. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Private subnet means no Internet." | NAT, proxies, or transit can provide outbound access. |
| "Configuring proxy settings in the app forces all egress through the proxy." | Direct paths must be blocked via network enforcement. |
| "A NAT gateway automatically filters websites." | NAT translation differs from firewall/proxy destination policies. |
| "Having proxy logs means the proxy sees all outbound." | Bypassed traffic never appears in proxy logs. |
| "Blocking only TCP/443 blocks the Internet." | IPv6, UDP, other ports, tunnels, and alternate interfaces remain. |
| "IPv4 denies automatically cover IPv6." | The two address families typically have separate routes/rules. |
| "UDP/443 is always malicious." | It may be legitimate QUIC/HTTP3; verify protocol/approvals. |
| "Port 443 is always a trusted HTTPS service." | Ports do not verify hostnames, certificates, or content. |
| "DNS filtering guarantees all outbound is controlled." | Direct IPs, caches, alternate resolvers, and DoH can bypass scope. |
| "Seeing no DNS queries means no Internet access." | Clients may use caches or direct IPs. |
| "FQDN allowlists always stay accurate when CDNs rotate IPs." | Depends on DNS/TTL, shared hosting, and firewall/proxy mechanics. |
| "TLS CONNECT proxies know all upload contents." | They cannot read HTTP bodies when only forwarding ciphertext. |
| "TLS inspection needs no privacy controls." | Plaintext visibility creates data, key, and compliance risks. |
| "Internet is blocked, so DLP is complete." | Data can leave via sanctioned SaaS/private endpoints. |
| "One allow rule in NetworkPolicy lets a Pod reach the Internet." | CNI, routing, source/destination, cloud firewalls, and proxies still govern. |
| "Default-deny egress affects only the public Internet." | It can block DNS, private services, CAs, identity, and updates. |
| "An existing NetworkPolicy proves the data plane is blocking." | Requires CNI enforcement and negative tests. |
| "A Kubernetes Pod IP is an immutable identity." | Pod IPs change and are reused; use UIDs and timestamps. |
| "HostNetwork and secondary NICs always follow default CNI policies." | Coverage must be verified separately. |
| "An egress gateway automatically includes DLP." | It may handle only L3/L4 or SNAT. |
| "Cloud NAT and private endpoints do the same thing." | NAT translates addresses; private endpoints provide service-scoped private connectivity. |
| "A private endpoint guarantees only the right data is written." | IAM/app authorization are still required. |
| "Blocking public Internet stops all SSRF." | SSRF also targets internal, localhost, metadata, and link-local addresses. |
| "Allowing 0.0.0.0/0 TCP/443 is a narrow exception." | That is a very broad destination scope, usually violating least privilege. |
| "If the proxy fails, fail-open to direct Internet." | Use HA and controlled recovery instead. |
| "A FORWARDED flow means the app upload succeeded." | A network verdict is not an application transaction outcome. |
| "A firewall DROP is proof of exfiltration." | It reflects a block at one hook, without knowing what data was accessed. |
| "High outbound bytes is definitely data theft." | Could be legitimate activity; check context/data audits. |
| "0 logs means 0 flows." | Collectors or sensors may be dropping data. |
| "Having cloud policy protects every VPC/region." | Must check attachments, transit, and policy parity. |
| "Every application works with an HTTP proxy." | Legacy TCP/UDP/discovery protocols may need different gateways. |
| "Traffic-blocking policies solve every incident." | Investigate the source and preserve evidence while avoiding unintended downtime. |

## 27. Summary

**Blocking direct Internet connections** narrows outbound data paths and forces workloads, servers, or endpoints through **approved proxies/egress gateways/sanctioned paths** equipped with matching policies, authentication, and observability. The objective is not merely "having a proxy," but ensuring **no out-of-policy Internet paths remain** within committed scope.

Core principles:

1. **Direct default-deny:** restricted sources may not open direct public connections; allow only DNS, proxy, and essential dependencies.
2. **Control both legs:** source → proxy must be scoped properly; proxy → destination must enforce its own allowlist/identity/protocol policy.
3. **Do not confuse NAT, routes, DNS, and firewalls:** NAT does not filter websites, DNS filtering does not stop direct IPs, and routes do not prove authorization.
4. **Cover every datapath:** IPv4/IPv6, TCP/UDP/QUIC, VPN/split tunnels, cloud transit, Kubernetes hostNetwork/secondary interfaces, and alternate egress.
5. **Per-workload least privilege:** govern exceptions by purpose, owner, lifecycle, identity, and review; never assume all observed flows must stay open.
6. **Data-driven DLP:** network controls reduce bypasses, while data classification, application authorization, IAM, and content inspection at appropriate points handle sensitive content.
7. **Protect internal targets and SSRF:** blocking the public Internet does not replace microsegmentation, metadata/identity safeguards, and app URL validation.
8. **Verifiable operations:** proxy HA, DNS/PKI/update dependencies, telemetry health, policy versioning, negative tests, incident triage, and narrow rollbacks.
9. **Measure accurately:** a denied flow is evidence at one point, not the whole system; a high byte counter is not proof of data loss.

Within **SECURITY_NETWORK_SECURITY**, egress control unites **firewalls, segmentation, DNS, VPNs, proxies, IDS/IPS, workload identity, cloud/Kubernetes networking, and monitoring** into a defense-in-depth architecture. Only when **legitimate requests take the right path** and **direct/unauthorized requests are denied at the right enforcement points** can an organization truthfully state its direct-Internet blocking policy is working.

### References and further reading

- **NIST SP 800-207 — Zero Trust Architecture:** resource/identity-based access, reducing reliance on network location and privilege zones.
- **NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy:** firewall and policy design and operational principles.
- **NIST SP 800-53 Rev. 5 — Security and Privacy Controls:** control families for information flow enforcement, data transmission, logging, networking, and access control.
- **Kubernetes Documentation — Network Policies:** ingress/egress isolation semantics, pod/namespace selectors, IPBlocks, and plugin enforcement.
- **Kubernetes Documentation — DNS for Services and Pods, Service/EndpointSlice:** DNS/service networking paths requiring protection when tightening egress.
- **Container Network Interface (CNI) Specification and deployed CNI documentation:** verifying policy scope, NAT, host networking, interfaces, and flow visibility.
- **AWS VPC, Security Groups, Network ACLs, NAT Gateway, VPC Endpoints, and Network Firewall Documentation:** distinct purposes of routing, NAT, firewalls, and private services.
- **Microsoft Azure Virtual Network, NSG, Azure Firewall, NAT Gateway, Private Endpoint Documentation:** effective routes/rules and outbound controls.
- **Google Cloud VPC Firewall, Cloud NAT, Private Service Connect/Private Google Access Documentation:** managing network paths and resource access.
- **RFC 9110 — HTTP Semantics:** proxies, HTTP CONNECT, status codes, and request/response behavior.
- **RFC 8446 — TLS 1.3:** protecting TLS channels, server authentication, and handshakes.
- **RFC 8484 — DNS Queries over HTTPS (DoH):** DNS over HTTPS and observation points.
- **RFC 7858 — DNS over TLS (DoT):** DNS over TLS connections.
- **RFC 5737 — IPv4 Address Blocks Reserved for Documentation:** example addresses used in this lesson.
- **RFC 2606 — Reserved Top Level DNS Names:** `.example` domain names in documentation.
- **OWASP SSRF Prevention Cheat Sheet:** input/URL validation, redirect policies, network segmentation, and metadata service protections.
- **OWASP Kubernetes Security Cheat Sheet:** Pod networking, egress policies, and workload hardening.
- **OpenTelemetry Documentation and organizational SIEM/NDR documentation:** logging, identity correlation, pipeline health, and retention.
- **Documentation for the deployed proxy/SWG/DLP/endpoint agent:** explicitly verify HTTPS/CONNECT/TLS inspection, FQDN handling, QUIC support, logging, privacy, HA, and fail behavior by exact product/version.
