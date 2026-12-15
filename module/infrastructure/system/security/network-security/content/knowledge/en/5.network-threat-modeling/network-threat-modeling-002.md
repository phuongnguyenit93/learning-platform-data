# What Can an Adversary Do? Modeling Adversary Capabilities in Network Security

When designing a secure network, the question **"What can an adversary do?"** matters more than simply asking "Will hackers attack?". Two adversaries may both want to steal data, yet their capabilities differ drastically: an Internet user can only send requests to public-facing services; a device already inside an internal VLAN may be exposed to broadcasts and certain internal services; an administrator whose account is compromised can alter routing, firewall policies, and DNS configurations alike.

**Threat modeling** must clearly state what an adversary can observe, access, send, alter, spoof, or disrupt; **from which position, with what privileges, and under what conditions**. This forms the foundation for choosing segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS protection, Wi-Fi, and cloud infrastructure controls in the **SECURITY_NETWORK_SECURITY** module, under the **Network Threat Modeling** chapter.

After this lesson, learners can distinguish adversary goals from capabilities, build adversary profiles with clear conditions and boundaries, link capabilities to realistic attack paths, and evaluate the effectiveness and gaps of each defense layer.

## 1. Distinguishing Adversary, Goal, Capability, and Attack Surface

An **adversary** is an entity that may intentionally cause harm to a system: an external individual, an insider abusing privileges, an attack group, or a party that has compromised a device or account. In some models, the adversary is represented by the **capabilities an attacker currently possesses**, rather than attempting to pinpoint a specific identity or motive.

Commonly confused concepts:

| Concept | Question answered | Example in an enterprise network |
|---|---|---|
| **Goal/objective** | What outcome does the adversary want to achieve? | Exfiltrate customer data, disrupt VPN, control DNS |
| **Capability** | What can the adversary actually do at the point of assessment? | Send packets to a public IP, read DNS logs, modify a security group |
| **Position/vantage point** | Where is the adversary observing/acting from? | Internet, same guest VLAN, routing device, compromised workstation |
| **Privilege** | What permissions does the adversary already hold? | Unauthenticated, standard user account, switch configuration privilege |
| **Attack surface** | Which points can be reached or interacted with? | Public HTTPS port, switch access port, cloud management API |
| **Attack path** | What sequence of steps and conditions leads to the goal? | Exposed credentials → VPN access → management subnet access |
| **Risk** | What is the likelihood and impact of the scenario? | Data confidentiality loss due to overly privileged cloud account |

**Example:** "The adversary wants to read HTTPS content" is a **goal**, not proof that they **have the capability** to read the data. An on-path observer can see certain metadata such as destination IP, traffic volume, and timing, whereas reading content inside a properly configured TLS session typically requires additional conditions such as compromising an endpoint, stealing relevant keys, or tricking clients into accepting a TLS termination point under the adversary's control.

A good model always separates three questions:

1. **What does the adversary want to achieve?**
2. **What capabilities and scope of action does the adversary already have?**
3. **To move from current capabilities to the goal, what conditions must still be overcome?**

Do not automatically escalate "can send packets" to "can log in," or "on the same Wi-Fi network" to "can read all data."

## 2. Five Capability Dimensions to Examine

An adversary can be described across five dimensions, each tied to a specific network scope or resource.

### 2.1. Observe

What information **can the adversary see**?

- **Public information:** advertised IPs/domains, public Internet interfaces, public DNS records, public documentation.
- **Network flow metadata:** IP addresses, ports, packet sizes, timing, traffic direction, and occasionally domain names or visible protocol fields depending on encryption layers and design.
- **Unencrypted payloads:** content of certain protocols when the adversary is genuinely on an observation path or controls a collection point.
- **Logs and configurations:** DNS query history, NetFlow traffic, reverse proxy logs, VLAN diagrams, firewall rules if the adversary holds corresponding read permissions.
- **Post-decryption data:** cases where the adversary controls an endpoint, processing service, TLS termination point, or a legitimate location holding plaintext.

Observation capability is not equivalent to having permission to modify data. **A packet capture from a normal switch port does not by default see all traffic between other ports.** SPAN/mirroring, network taps, or privileges on the switching device change the observation scope.

### 2.2. Traffic Manipulation (Inject, Alter, Block)

Which packets or frames **can the adversary send or control**?

| Capability | Interpretation | Key conditions and limits |
|---|---|---|
| **Send/inject** | Emit new packets or application requests to a target | Requires appropriate network reachability/path; firewalls, ACLs, and authentication may block |
| **Spoof** | Forge source address or identity at a layer | Being able to forge an address does not mean receiving responses or bypassing authentication |
| **Modify** | Alter in-transit packet/frame content | Typically requires path/intermediary control; integrity checks and TLS/MACsec can detect or effectively prevent alteration |
| **Drop/block** | Discard, refuse forwarding, or disrupt | Possible when controlling a path component; remote DoS can also cause congestion before the receiver |
| **Delay/reorder/replay** | Slow down, reorder, or resend old messages | Depends on position, protocol, and session state; protected protocols have differing anti-replay mechanisms |
| **Redirect** | Steer users/traffic to another endpoint | Requires control over DNS, routing, gateway, proxy, or a trusted redirection mechanism |
| **Create configuration changes** | Modify firewall rules, routes, ACLs, security groups, VPN policies | Requires actual administrative or API privileges; impact can be very broad |

In particular, an **off-path adversary** and an **on-path adversary** differ: an off-path actor can send requests to a service but usually cannot directly see or modify flows between two endpoints; an on-path actor can observe or interfere with traffic passing through a component they control, yet remains bounded by cryptographic protections.

### 2.3. Identity and Privilege

The ability to act on infrastructure depends on privileges already held:

- **Unauthenticated:** can only interact with publicly exposed ports/interfaces or pre-authentication endpoints.
- **Standard user:** accesses VPN, Wi-Fi, or internal resources according to assigned roles.
- **Network-joined device/workload:** can communicate with endpoints permitted by ACLs/segmentation; a compromised machine does not automatically possess network administrative rights.
- **Infrastructure administrator:** can act on switches, firewalls, DNS, IAM, or cloud configurations strictly within granted scope.
- **Service/CI/CD privileges:** tokens or service accounts can modify resources permitted by IAM and organizational policies.

You must distinguish **being able to log in** from **being allowed to execute sensitive actions**. Real systems enforce RBAC, conditional policies, separation of duties, multi-factor authentication, and session auditing. An adversary holding a leaked credential only gains the capabilities of that credential, unless an escalation path is demonstrated.

### 2.4. Resources and Duration

Capabilities also depend on funding, the number of controlled machines or identities, persistence of footholds, time present on the network, and sustained operational capacity. A distributed botnet can generate high aggregate traffic without internal access; an insider may control few devices yet understand the network map and maintenance schedules.

Resource factors affect **feasibility and likelihood**, but you should not invent bot counts, budgets, or dwell times without evidence. If unknown, document assumptions or mark as **unverified**.

### 2.5. Scope and Trust Boundary

An adversary may be strong in one scope yet weak in another:

- Has permission to read DNS logs but cannot modify DNS records.
- Controls a host in VLAN 20 but cannot send packets directly to VLAN 10 because a firewall blocks them.
- Can edit one workload's security group but lacks permission to alter route tables across the entire VPC.
- Controls guest Wi-Fi but does not control employee workstations.
- Can establish a VPN connection but is restricted to a single subnet or application group.

A **trust boundary** is where assumptions about privileges and trust levels change: Internet ↔ DMZ, guest Wi-Fi ↔ employee LAN, users ↔ management plane, workloads ↔ cloud control plane, application subnet ↔ data subnet.

## 3. Adversary Positions in a Network System

Do not divide attackers solely into "insiders" and "outsiders." Position directly affects observation rights and reachability.

| Position / profile | Possible capabilities | Do not automatically assume |
|---|---|---|
| **Remote, off-path** from Internet | Send requests to public services, observe own responses, generate load on public services | Seeing internal traffic, reading others' TLS sessions, reaching internal-only ports |
| **Actor on same L2 segment** | Send frames on assigned VLAN, see appropriate broadcast/multicast, reach same-segment hosts if policy allows | Automatically reading all switch unicast, controlling all hosts in the VLAN |
| **On-path device** | Observe, drop, alter, or redirect traffic passing through the controlled component | Automatically decrypting TLS/MACsec, forging trusted certificates |
| **Compromised endpoint/workload** | Read data/privileges of the compromised process or account; send requests from host position | Already having highest OS privileges, compromising other devices, automatically reaching all subnets |
| **Controlled infrastructure component** | Alter routes/ACLs/VLANs/DNS or mirror traffic per device privileges | Having equivalent rights across the entire organization from controlling one device |
| **Compromised cloud principal** | Call management APIs for resources within IAM scope, e.g., edit a specific security group | Already having permission to read workload data, KMS keys, or all cloud accounts |
| **Physical or RF proximity** | Plug into exposed ports, interfere with links, observe/jam radio depending on device and environment | Bypassing 802.1X, WPA3, port controls, or encryption layers without additional preconditions |

These groups **do not form an absolute power hierarchy**. A DDoS actor from the Internet may saturate an uplink far beyond a VPN user's capability; conversely, a compromised DNS admin account can redirect service access without controlling cables or routers.

### 3.1. Same Network Does Not Mean On-Path

For example, laptop X and laptop Y plug into an Ethernet switch on the same VLAN. X may see certain broadcasts/multicasts, send traffic to Y, and communicate with the gateway per policy; X **does not automatically receive** all Y ↔ gateway unicast frames. To become on-path, an adversary generally needs an additional condition such as control over an intermediary device, neighbor resolution manipulation if the network permits it, port mirroring configuration, or control of a node along the path.

As another example, two machines on the same Wi-Fi SSID can still be blocked from talking directly by **client isolation**. Sharing an SSID is insufficient to conclude they share a broadcast scope or can read each other's data.

### 3.2. On-Path Does Not Mean Reading Plaintext

An intermediary router, proxy, or forwarding node can see IPs and certain protocol fields, and can drop packets or disrupt connections. However, with properly authenticated TLS, it should not be able to read payloads or modify payloads in a way the endpoint accepts, unless it holds keys or controls an endpoint or TLS trust mechanism.

This leads to two distinct types of objectives:

- **Confidentiality/integrity:** protecting content and preventing tampering; HTTPS, mTLS, VPN, and MACsec are effective within their respective scopes.
- **Availability:** the path can still be congested or severed even when content is perfectly encrypted.

## 4. Adversary Model Across Network Layers

| Layer/scope | Data and controls an adversary may target | Example scenarios | Appropriate control layer |
|---|---|---|---|
| **L1 — Physical** | Ports, cables, transceivers, power, RF spectrum | Disconnecting links, jamming, plugging in rogue devices | Physical security, redundancy, cable checks, port locking, RF controls |
| **L2 — Data Link** | MAC, VLAN, ARP/ND, BPDU, switch/AP access | MAC spoofing, ARP spoofing when conditions hold, misconfigured trunk ports | 802.1X, segmentation, DAI/DHCP snooping, BPDU Guard, WPA2/WPA3 |
| **L3 — Network** | IP, routes, ICMP, ACLs, gateways | Sending traffic to exposed subnets, misrouting, flooding | Firewalls/ACLs, network zoning, routing controls, anti-spoofing |
| **L4 — Transport** | TCP/UDP, connections and state | Abusing open connections, exhausting ports/services | Rate limiting, stateful filtering, DDoS protection, service hardening |
| **L7 — Application/DNS/Identity** | HTTP, DNS, VPN, login sessions, management APIs | Token abuse, DNS manipulation if authorized, API exploitation | TLS/mTLS, MFA, authentication/authorization, DNSSEC where appropriate, API protection |
| **Infrastructure/cloud control plane** | IAM, route tables, security groups, firewall policies, DNS zones, KMS policies | Altering network policies with leaked cloud privileges | Least-privilege IAM, change approval, audit logs, guardrails, and drift control |

An adversary may **start at one layer and impact another**. For instance, a compromised workstation (endpoint) can emit ARP packets on its VLAN (L2), probe permitted internal APIs (L7), or abuse cloud credentials stored on the machine (control plane). A layered table merely prevents omissions; it does not confine attack paths to a single fixed layer.

## 5. The "Adversary Controls the Network" Model and Cryptographic Assumptions

In protocol analysis, analysts sometimes use a very strong network adversary model, commonly along the lines of **Dolev–Yao**: the adversary can receive, craft, intercept, replay, and reorder messages traversing the network they control; they only perform cryptographic operations permitted by the model and do not arbitrarily break cryptographic primitives assumed to be secure.

This is a useful model for testing protocols against an active adversary, **not a default description of every Internet user or every device on the same VLAN**. When applying it, specify clearly:

- **Which network** is under the adversary's control: a specific Internet segment, guest LAN, VPN, an application channel, or the entire transport between two ends?
- To what extent can the adversary **observe, intercept, modify, replay, or inject messages**?
- Are **keys, certificates, and endpoints** still secret and trustworthy, or compromised?
- Does the system enforce **peer authentication, integrity checks, anti-replay, and freshness guarantees**?
- What content remains exposed as metadata, DNS, IP/port, size, and communication timing?

**Example:** suppose an adversary controls an intermediary router without TLS keys, and the client verifies certificates properly. The model should still allow the adversary to drop connections, delay packets, observe metadata, or redirect packets. It **must not automatically assume** the adversary can modify HTTPS content and have the client accept it.

Conversely, if the adversary controls the application server where TLS terminates, they can see the plaintext data processed by the application; in that case, transport encryption alone does not resolve the full risk.

### 5.1. Which Capabilities Do Security Mechanisms Limit?

| Mechanism | Capabilities reduced when properly deployed | Limitations to understand |
|---|---|---|
| **TLS / HTTPS** | Eavesdropping and tampering with application payloads in transit between TLS endpoints | Does not prevent link congestion, does not protect compromised endpoints, does not hide all metadata |
| **mTLS** | Adds mutual authentication for TLS connection endpoints | Application authorization still needs checking; compromised keys/certificates invalidate assumptions |
| **IPsec / WireGuard / TLS VPN** | Protects traffic within the tunnel scope, authenticates tunnel endpoints per configuration | Does not protect data after exiting the tunnel; does not block lateral movement inside the target network |
| **MACsec** | Protects confidentiality, integrity, and anti-replay on supported/configured Ethernet links | Per-link protection; does not automatically span multiple hops |
| **WPA2/WPA3** | Protects access and traffic across the Wi-Fi link depending on mode and configuration | Wi-Fi security does not replace TLS, application authentication, or network segmentation |
| **DNSSEC** | Enables validators to verify origin and integrity of signed DNS data | Does not encrypt DNS queries; cannot fix compromised endpoints or legitimately compromised DNS zone administration |
| **DoH / DoT** | Encrypts connections between clients and supporting resolvers | The resolver still sees queries; resolver trust policies are required |
| **802.1X** | Controls network admission when combined with identity and appropriate policies | Network authentication does not make endpoints safe or replace ACLs |
| **Firewall / ACL** | Restricts flows allowed across policy enforcement points | Does not replace intra-VLAN protection; does not control all paths if bypass routes exist |
| **IDS/IPS** | Detects or blocks a set of behaviors based on visibility, signatures, and analytics | Does not automatically inspect decrypted traffic or detect all novel behaviors |

Select controls by asking **"which specific capability does this mechanism block, at which boundary?"** rather than checking off "has firewall/VPN" and assuming all threats are eliminated.

## 6. Describing Capabilities by Conditions, Not Generic Labels

Labels like "powerful attacker," "malicious user," or "rogue insider" are too vague. A useful specification includes these fields:

| Profile field | Testable way to write it |
|---|---|
| **Adversary ID / role** | A-GUEST: an unmanaged device on guest Wi-Fi |
| **Vantage point** | Guest SSID, VLAN 50, Internet route only |
| **Existing access** | Valid guest Wi-Fi user; no employee account |
| **Can observe** | Connections initiated by the device itself, observable link metadata, public data |
| **Can actively do** | Send requests to Internet services and destinations allowed by guest policy |
| **Not assumed** | Direct access to management subnet, decrypting employee HTTPS, editing AP configuration |
| **Preconditions to escalate** | Misconfiguration in guest isolation/ACLs, leaked credential, or another proven weakness |
| **Target assets** | Internal portal, DNS resolver, management devices |
| **Evidence** | VLAN diagrams, firewall policies, connection logs, authorized connectivity tests |
| **Confidence** | Verified / assumed / unverified; identify person responsible for verification |

The phrase **"can"** should reflect three distinct certainty levels:

- **Confirmed:** backed by evidence from configurations, operational docs, valid test results, or observed incidents.
- **Analytical assumption:** unconfirmed yet plausible and explicitly conditioned, e.g., "if an IAM account with route-table modification rights is compromised."
- **Unknown:** missing information; this is a question requiring further collection, not guesswork.

### 6.1. Reusable Profile Template

~~~yaml
adversary_id: A-02
objective: "Disrupt user connectivity to internal applications"
vantage_point: "Guest device on VLAN 50"
current_access:
  - "Connected to Guest Wi-Fi"
  - "Internet access per firewall policy"
observations:
  - "Device's own traffic and responses"
active_capabilities:
  - "Send requests to destinations permitted by ACLs"
not_assumed:
  - "AP/switch admin privileges"
  - "Ability to read others' TLS"
  - "Direct access to VLAN 10"
required_preconditions:
  - "Must prove a path exists from VLAN 50 to target asset"
trust_boundaries:
  - "Guest Wi-Fi -> Employee LAN"
evidence:
  - "VLAN and ACL configs verified by administrator"
confidence: "partially_verified"
~~~

The template above is **illustrative data for this lesson** and does not represent a real system's configuration. The **not_assumed** and **required_preconditions** fields are especially useful to prevent analysts from accidentally granting adversaries privileges they do not have.

## 7. From Capabilities to Attack Paths

Consider an enterprise scenario with an employee network, guest network, internal services, and cloud workloads:

~~~mermaid
flowchart LR
    I[Internet] --> E[Perimeter firewall]
    E --> W[Public HTTPS application]
    E --> V[VPN Gateway]
    V --> F[Employee LAN]
    G[Guest Wi-Fi / VLAN 50] --> GF[Guest policy]
    GF --> I
    F --> IF[Internal firewall]
    IF --> D[Internal apps & data]
    W --> CF[Cloud network policy]
    CF --> DB[(Private DB)]
    CP[Cloud IAM / Control plane] -.configures.-> CF
    CP -.configures.-> W
~~~

**Assumption limits:** the diagram only shows logical links to evaluate. Arrows do not assert that every packet is permitted through firewalls; specific rules govern reachability. Analysts must verify actual paths, including public endpoints, private endpoints, NAT, routes, service meshes, and IAM permissions.

### 7.1. Scenario A — Adversary from the Internet

**Goal:** extract data from the private DB.

**Initial capability:** discovers the public HTTPS application and sends valid requests to it; has no account or connectivity to the DB subnet.

A potential attack path requires sequential conditions:

1. The public application entry point has a weakness enabling unauthorized actions **or** credentials are exposed.
2. The application's identity/workload has access rights to sensitive data.
3. Network paths and policies from the application to the DB allow the corresponding operation.
4. DB authentication/authorization controls fail to block the abusive action.

If any link in the chain does not exist, that attack path can be broken. For instance, a **security group allowing only app → DB** is necessary, yet insufficient if the app itself is compromised and holds broad DB privileges. Application controls, IAM/database permissions, authentication, and auditing are needed alongside network segmentation.

### 7.2. Scenario B — Device on the Same Internal VLAN

**Goal:** cause workstations to send certain traffic to an adversary-controlled intermediary.

**Initial capability:** a device is connected to VLAN 10; can send frames/ARP within the VLAN subject to switch controls.

**Additional conditions to verify:** is client isolation enabled, is Dynamic ARP Inspection or an equivalent mechanism enforced, are IP/MAC/port bindings configured, and are both endpoints truly in the same L2 domain? Under suitable conditions, certain address-resolution spoofing techniques can place the adversary in an intermediary position. However, **HTTPS payloads with proper TLS validation remain protected for confidentiality and integrity** against mere packet forwarding.

**Capability-aligned defenses:** device authentication via 802.1X, endpoint segmentation, DHCP snooping + DAI per device capabilities, monitoring ARP/MAC churn, and TLS/mTLS for critical applications.

### 7.3. Scenario C — Compromised DNS Administration Rights

**Goal:** steer users to the wrong destination.

**Initial capability:** a credential with permission to edit records in a specific DNS zone.

This capability **differs** from observing DNS packets on the network. The adversary can make changes within the scope of zone admin rights, yet the outcome may be constrained by caching, TTL, approval workflows, DNSSEC policies, or independent application-layer authentication. An altered DNS record does not automatically give the adversary a valid TLS certificate for the service or backend data access.

**Defenses:** least-privilege IAM for DNS zones, MFA/change approval, audit logs, drift monitoring, DNSSEC where appropriate, strict TLS certificate validation, and domain lifecycle management.

### 7.4. Scenario D — Compromised Cloud Workload or Control Plane

There are two distinct profiles:

- **Compromised container:** the adversary leverages the network namespace and credentials held by the container; lateral movement depends on segmentation, workload identity, network policies, and assigned secrets.
- **Compromised IAM principal with security group edit rights:** the adversary can alter inbound/outbound rules strictly within permitted scope; you cannot conclude they have permission to alter route tables, read the DB, or create admin accounts.

This scenario illustrates that the **data plane** (packets in transit) and **control plane** (APIs configuring the network) must be modeled separately. A firewall blocking direct traffic can be neutralized if the adversary themselves has permission to edit rules without independent guardrails.

### 7.5. Scenario E — Adversary Congesting Services from the Internet

An adversary does not need to be on-path to send massive traffic toward a public service. With sufficient traffic-generation capability or distributed resources, **uplinks, DNS, CDNs, firewalls, VPN concentrators, or applications** can become overloaded.

TLS does not solve bandwidth exhaustion; rate limiting on a web server may come too late if congestion occurs at the ISP. The model should identify **the first component likely to exhaust resources**, provider DDoS mitigation capacity, failover, and response procedures.

### 7.6. Scenario F — Adversary Near Wi-Fi Coverage Area

Someone within RF range can observe certain broadcast information and attempt to interact with wireless association mechanisms. That **does not mean** they can decrypt payloads of a properly configured WPA2/WPA3 network. The model needs to specify the network authentication mode, how clients validate the EAP server identity, PMF, guest isolation, trusted AP lists, and actual observation scope.

Scenarios A through F illustrate one principle: **select defenses based on specific capabilities and conditions**, not on an attack-type label.

## 8. Matrix of Capabilities, Assumptions, and Controls

For the network in the previous section, an **illustrative** table can be built:

| Adversary profile | Observes | Initial action | Assets at risk | Key boundaries and controls |
|---|---|---|---|---|
| **A1: Remote Internet** | Public service info, responses to own requests | Send requests to public IPs/ports | Web apps, VPN gateway | WAF/firewall, TLS, rate limits, auth, DDoS protection |
| **A2: Guest Wi-Fi device** | Own traffic and observable L2 data | Access targets allowed by guest policy | Guest portal, accidentally exposed services | Guest isolation, VLAN/ACLs, DNS policy, monitoring |
| **A3: Compromised employee host** | Data/tokens within host privileges, reachable internal services | Send requests within host rights; exploit weak configs if present | Workstations, internal apps | EDR, 802.1X, segmentation, least privilege, mTLS, logging |
| **A4: Compromised intermediary router** | Traffic traversing the router, metadata | Drop/delay/redirect packets on path | Availability, unencrypted traffic | TLS/VPN, route monitoring, device management, redundancy |
| **A5: Limited-privilege cloud IAM** | Resource metadata per IAM permissions | Modify resources allowed by policy | Routes/security groups, corresponding workloads | IAM scope, guardrails, audit trail, change control |

For the matrix to be useful, record **verified boundaries**: what ACLs the guest VLAN has, whether IPv6 paths exist, what conditions apply to cloud policies, whether VPN accounts can reach the management network, and whether alternate routes exist. Do not inspect IPv4 alone if running dual-stack; an overlooked IPv6 path can invalidate segmentation conclusions.

## 9. Practical Workflow for Determining Adversary Capabilities

A workflow suitable for threat modeling workshops or architecture reviews:

### Step 1 — Lock Down Assets, Objectives, and Impacts

List assets to protect: data, keys, VPN gateways, DNS resolvers, routers, cloud control planes, monitoring systems, and uplink paths. For each asset, define losses along three axes:

- **Confidentiality:** which data must not leak, and who is permitted to view it?
- **Integrity:** which configurations or messages must not be altered without authorization?
- **Availability:** what outage duration or degradation level is unacceptable?

For example: **integrity of the internal DNS zone** affects name-based application routing; **VPN availability** affects remote operations; **DB confidentiality** depends on both application permissions and network paths.

### Step 2 — Map Paths and Trust Boundaries

Draw endpoints, switches/VLANs, firewalls, routers, DNS, VPN, Wi-Fi, load balancers, apps, DBs, and cloud IAM along with necessary data flows. Distinguish:

- **Data plane:** actual packet flows.
- **Control plane:** authority to change routes/ACLs/DNS/IAM and update configurations.
- **Management plane:** administrative interfaces, SSH/APIs, monitoring, backups, and recovery mechanisms.

Include administrative flows and backup paths. A diagram showing only business paths often misses components empowered to change policies.

### Step 3 — Set Vantage Points and Initial Privileges

Select adversary profiles realistic within the assessment scope: Internet visitors, guest Wi-Fi devices, compromised employee machines, VPN contractors, leaked cloud admin accounts, third-party DNS operators. For each profile, state **starting position, existing privileges, and evidence source**.

Avoid lumping all "possible" privileges from multiple roles into one nameless super-attacker; doing so creates unrealistic attack paths and skews defense priorities.

### Step 4 — Tabulate Permitted Operations at Each Boundary

For each **adversary → asset** pair, ask in order:

1. **Reach:** is there a network path to the corresponding IP/port/protocol or API? Do IPv4 and IPv6 share the same policy?
2. **Observe:** can the relevant flow be observed; payload or only metadata; before or after decryption?
3. **Inject:** can requests/frames/messages be sent into that channel; who validates source authenticity?
4. **Alter:** can information be modified, dropped, redirected, or replayed; are cryptographic integrity/freshness bound?
5. **Authenticate/authorize:** which identities/tokens/certificates are held, and what operations does policy permit?
6. **Control:** where can configs/routes/firewalls/DNS/IAM be altered? Does the change require approval or hit another guardrail?
7. **Persist/scale:** how long can presence persist or how many hosts/bandwidth can be impacted, and under what conditions?

If evidence is missing, mark **UNKNOWN** and create a specific verification task.

### Step 5 — Map Attack Paths and Required Conditions

An attack path can be represented as a condition tree:

~~~mermaid
flowchart TD
    G[Read private DB data]
    G --> A{Has data access privilege?}
    A -->|Yes| B{Has path to DB or DB-reading API?}
    A -->|No| C[Must compromise identity or app privilege]
    C --> A
    B -->|Yes| D{Does DB / app allow read operation?}
    B -->|No| E[Needs additional network or app condition]
    E --> B
    D -->|Yes| F[Unauthorized read risk if no other controls]
    D -->|No| H[Path blocked by current privileges / policy]
~~~

This represents conditions, **not step-by-step attack instructions**. Each branch should point to a control that breaks the path or an assumption requiring verification.

### Step 6 — Identify Controls, Evidence, and Gaps

A control only counts as effective when it is clearly established that:

- It sits **on the mandatory path** of the adversary's action, rather than having bypass routes.
- It enforces on the **right traffic type, VLAN, IP version, and identity**.
- It cannot be altered by the very adversary privilege being modeled.
- There is evidence from **configurations, logs, approved tests, or audits**.
- If the adversary bypasses or disables the control, an independent defense layer remains.

For example: a policy blocking Guest → Employee may work for L3 traffic, yet you must check whether guest machines share a broadcast domain elsewhere and whether management paths over VPN or IPv6 exist outside the policy.

### Step 7 — Prioritize Remediation and Update the Model

Assess asset criticality, impact level, reachability evidence, ease of exploitation, control reliability, and detection/recovery capability. Avoid assigning exact probabilities like "73%" without supporting data.

The threat model must be updated when changing VLANs, firewall policies, IAM systems, cloud architectures, DNS providers, VPN scopes, or introducing new access methods.

## 10. Mapping Adversary Capabilities to Defense Strategies

| Key adversary capability | How to narrow the capability | How to detect/investigate |
|---|---|---|
| Observe or tamper with traffic in transit | TLS/mTLS, VPN, MACsec within appropriate scope, protect intermediary devices | Anomalous certificates, route changes, proxy/VPN logs, endpoint discrepancies |
| Join local network with rogue device | 802.1X, NAC management, disable unused ports, guest isolation | 802.1X/RADIUS logs, MAC moves, device inventory |
| Send traffic across segments | Firewalls/ACLs, microsegmentation, egress policies, service-to-service authorization | Flow logs, deny/allow logs, IDS/IPS within visibility scope |
| Manipulate name or neighbor resolution | DNS governance and appropriate DNSSEC, DAI/DHCP snooping, app authentication | DNS audits, record changes, anomalous ARP/ND signals |
| Abuse network/cloud admin privileges | Least-privilege IAM, MFA, separation of duties, policy guardrails, change approval | Cloud audit logs, config drift, rule/route/security group change logs |
| Exhaust resources or sever connectivity | Upstream DDoS mitigation, rate limiting, load balancing, capacity planning, redundant paths | Bandwidth telemetry, saturation, packet loss, latency, service health |
| Move laterally from compromised host | Endpoint hardening, segmentation, mTLS, least privilege, secrets control | EDR, DNS/flow analytics, anomalous authentication, lateral movement indicators |

**Layered principle:** firewalls control routed paths across them, 802.1X controls network admission, TLS protects sessions, and IDS/IPS aid detection/prevention within observable scope. These layers complement one another because they constrain **different capabilities** of the adversary.

Simply noting a control as "deployed" is insufficient. State controls as verifiable assertions, e.g.: "From the Guest VLAN, egress policy only allows DNS via the managed resolver and HTTPS to the Internet; no direct route exists to the management subnet over either IPv4 or IPv6." Then verify via configuration inspection and permitted testing.

## 11. Common Mistakes When Assessing Adversaries

1. **Equating intent with capability.** Wanting to steal keys does not prove the key store was read.
2. **Granting absolute power to the adversary.** Having LAN access does not mean being on-path, having admin rights, or reading TLS payloads.
3. **Ignoring the control plane.** An IAM principal able to edit network policies can alter reachability assumptions even without initially reaching the target subnet.
4. **Treating encryption as protecting every property.** TLS protects content and session integrity under its assumptions; it does not guarantee availability or protect a compromised machine.
5. **Forgetting backup paths and IPv6.** An IPv4 policy on one firewall does not protect other paths if the architecture does not force traffic through the same checkpoint.
6. **Assuming sharing an SSID/VLAN allows sniffing all traffic.** Switches, isolation, encryption, and AP architectures limit visibility differently.
7. **Omitting preconditions.** "ARP spoofing is feasible" requires confirming a shared L2 domain and relevant controls rather than asserting it from an internal device label.
8. **Trusting unverified controls.** Firewall rules, DNSSEC, 802.1X, or NAC only matter when properly enforced on the path requiring protection.
9. **Ignoring privilege limits of a leaked account.** Read-only access and configuration-edit rights produce very different consequences.
10. **Treating the model as static.** After changes to cloud IAM, Wi-Fi/VLANs, VPNs, or DNS, adversary capabilities must be re-evaluated.

## 12. Thought Exercises and Suggested Answers

### Scenario 1 — Office Visitor

A visitor is given separate guest Wi-Fi and has no employee account. The visitor claims: "I am in the same building as the company servers, so I can definitely read server traffic."

**Question:** is that claim well-founded? What facts are needed to assess it?

**Suggested answer:** insufficient. You must verify whether guest Wi-Fi is isolated on a separate VLAN, whether client isolation is enabled, what routes/ACLs reach servers, whether server traffic crosses the same observation point, and whether sessions are encrypted. Physical location or sharing an AP does not prove the ability to receive all traffic or decrypt TLS.

### Scenario 2 — Router Between Client and Server

Suppose an adversary controls a router on the client ↔ server path. The client connects over HTTPS with proper certificate verification; endpoints and TLS keys are uncompromised.

**Question:** what capabilities should be assigned to the adversary?

**Suggested answer:** can observe considerable metadata, drop/delay, or forward packets per router control, and disrupt availability. Do not assign the ability to read/modify HTTPS payloads accepted by the client without conditions bypassing TLS or compromising an endpoint.

### Scenario 3 — Cloud Account Authorized to Edit One Security Group

A leaked credential only permits editing a web service's security group; it has no database read rights and no IAM administrator rights.

**Question:** does this mean the DB is already exposed?

**Suggested answer:** not yet. The adversary can alter **one network boundary** of the web tier, potentially creating an access opportunity if routes and policies allow; however, reading the DB still requires a path and permissions granted by the DB/application. Assessment requires actual IAM policies, security group associations, routes, network ACLs, service parameters, DB privileges, and independent guardrails.

### Scenario 4 — Internal DNS Returns an Unexpected Address

An employee accesses an internal domain name and receives an unusual IP address.

**Question:** from this symptom alone, can we conclude an adversary controls DNS?

**Suggested answer:** not yet. It could result from zone configuration, split-horizon DNS, TTL/caching, resolver configuration, or legitimate changes. Cross-check authoritative records, change logs, query paths, results from a trusted resolver, and DNSSEC policies if present. Only after gathering evidence should DNS observation or modification capabilities be assigned to a specific adversary profile.

## 13. Checklist for Finalizing an Adversary Profile

- [ ] Identified target goals and threatened assets, clearly distinguishing goals from capabilities.
- [ ] Recorded initial vantage point and network admission conditions.
- [ ] Distinguished **metadata** observation from **plaintext** observation.
- [ ] Recorded rights to send, modify, block, delay, replay, or redirect **on the actual path**.
- [ ] Listed existing identities/IAM/roles and the limits of each privilege.
- [ ] Examined physical, LAN/Wi-Fi, routing, firewall, DNS/VPN, and cloud layers as applicable.
- [ ] Checked trust boundaries, including both IPv4/IPv6 and alternate paths.
- [ ] Determined the status of TLS/mTLS, VPN, MACsec, or equivalent protection per hop.
- [ ] Stated preconditions required for the adversary to expand capabilities and evidence to test each condition.
- [ ] Flagged assumptions/unknowns rather than inventing privileges for the adversary.
- [ ] Linked each attack path to concrete preventive, detective, and recovery controls.
- [ ] Assigned verification owners and triggers requiring model updates.

**Core takeaway:** a useful adversary model is not measured by how many attack types it names, but by whether it can answer verifiably: **"In their current state and position, what can the adversary do to which assets, what conditions are needed to advance further, and which defense layer constrains that exact capability?"**.
