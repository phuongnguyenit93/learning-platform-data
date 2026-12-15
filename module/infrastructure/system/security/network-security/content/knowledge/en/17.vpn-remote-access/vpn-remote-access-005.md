# Split tunnel and full tunnel in remote-access VPN

An employee working from home needs to access the internal application `intranet.corp.example.test`, join online meetings, and open public SaaS services. When VPN is enabled, which traffic should cross the corporate network, and which should exit directly to the home Internet? Saying "all traffic must go through VPN to be secure" can saturate the VPN gateway and add meeting latency; letting all traffic exit directly for performance may leave DNS, proxy, monitoring, and endpoint protections short of expectations.

**Split tunnel** and **full tunnel** are two ways of designing **traffic routing/steering when a client connects to a VPN**, not two encryption algorithms. Choosing between them depends on assets, applications, device trust, access policies, network paths, and operational capacity. This lesson belongs to the **VPN and remote access** chapter of the **SECURITY_NETWORK_SECURITY** module, tying into segmentation, firewalls, connection authentication, DNS, IDS/IPS, wireless security, cloud infrastructure, and threat modeling.

**Principle:** A VPN protects a connection segment and builds a policy-governed path. **Traversing a VPN does not mean the user is authorized for every resource**, and **full tunnel does not automatically stop every leak path** if endpoint, DNS, IPv6, or routing policies are mismanaged.

## 1. Foundation: which paths does a VPN change?

In remote access, a VPN client usually creates a **logical tunnel interface** between the device and a VPN gateway/concentrator. Data is encapsulated and protected per VPN protocol and policy, then delivered to the tunnel endpoint. Beyond the endpoint, traffic proceeds across networks and controls toward its destination.

| Component | Responsibility | What must be verified |
|---|---|---|
| **Remote endpoint** | User device, VPN client, OS routing, and DNS resolver | Is the device managed, which routes are active, where does DNS go? |
| **VPN tunnel** | Transports traffic per policy, usually with authentication and crypto protection | Security properties, session, keys, protocol, MTU, and connection state |
| **VPN gateway** | Terminates tunnels, controls sessions and outbound paths | Which users/devices can enter, which destinations are permitted? |
| **Identity provider / MFA** | Authenticates and provides identity signals | Sessions, conditional access, revocation, and device checks |
| **Firewall / segmentation** | Controls connections from remote-access zones to other networks | Default deny, least privilege, IPv4/IPv6, and logging |
| **DNS / proxy / SASE** | Resolves names, handles web access, and enforces policy per architecture | Split DNS, DNS leaks, actual egress paths, and exceptions |
| **Applications** | Authenticate and authorize resources/data | Role/tenant permissions; never trust VPN source IP alone |

A VPN may use IPsec/IKEv2, TLS-based VPN, WireGuard, or another protocol. Capabilities for route push, DNS, per-app tunnels, MFA, posture checks, and access revocation **depend on product, OS, and configuration**, not defaults shared by all protocols.

### 1.1. Traffic classes to categorize

Suppose an employee has three needs:

1. **Private:** connect to internal server `10.70.10.20`, reachable only via VPN or approved private channels.
2. **Public SaaS:** join meetings or open public Internet services.
3. **Local LAN:** print to a home printer or reach the home network's gateway/router.

A tunnel model can steer these groups along **different paths**. Never infer results solely from the label "split" or "full": check actual routes, DNS, proxies, local-LAN exceptions, IPv6, app policies, and VPN reconnect behavior.

## 2. Full tunnel: routing traffic through an organization-managed egress

**Full tunnel** typically means the VPN client sends **most or all policy-scoped IP traffic** into the tunnel, including public Internet access. Upon reaching the VPN gateway, traffic is classified, inspected, NATed/proxied, or forwarded per organizational policy.

~~~mermaid
flowchart LR
    C["Remote laptop"] -->|"Internal + Internet traffic"| T["VPN tunnel"]
    T --> G["VPN gateway / egress"]
    G --> F["Firewall / proxy / DNS controls"]
    F --> I["Internal applications"]
    F --> W["Public Internet / SaaS"]
    L["Home Wi-Fi network"] -.-> C
~~~

**The diagram shows intended paths**, not proof that every real connection enters the tunnel. Clients may keep a host route to the VPN gateway itself, link-local traffic, admin exceptions, or out-of-tunnel IPv6 flows if configuration is incomplete.

### 2.1. Common benefits

- **Consistent egress policy:** web traffic can pass through centrally designed proxies, DNS filters, firewalls, and controls.
- **Centralized observability:** SOC teams can correlate VPN sessions with firewall/IDS/IPS/proxy logs when logging policies and packet paths support it.
- **Reduced reliance on untrusted access-network protections** for flows staying inside the tunnel.
- **Egress-location access control:** some services allow connections from managed IPs/gateways, though app identity authentication remains essential.
- **Simplified traffic control compliance** in organizations requiring managed flows through designated inspection points.

### 2.2. Trade-offs and limitations

| Trade-off | Explanation | Mitigation |
|---|---|---|
| **Hairpin/trombone routing** | SaaS sits near the user yet traffic detours through a data center/VPN gateway before reaching the Internet | Regional egress or policy-controlled split tunnel for SaaS where appropriate |
| **Gateway/Internet link load** | Video, downloads, and OS updates consume VPN capacity | Capacity planning, HA, QoS, and distributed egress architecture |
| **Latency and jitter** | Voice/video suffers from detours and packet loss | Measure RTT/jitter; choose topology and controlled exceptions |
| **Central point of failure** | VPN/gateway/proxy outage can break Internet access too | Redundancy, failover, explicit tunnel-loss behavior |
| **Monitoring cost and volume** | Higher bandwidth, logs, TLS inspection, and retention needs | Select needed telemetry, address privacy, and size properly |
| **Local devices** | Home printers or local gear may become unreachable | Risk-assessed local-LAN exceptions or separate flows |

Full tunnel **does not automatically decrypt application TLS**. Unless the organization deploys an authorized inspection point, firewalls/proxies may see only metadata or partial traffic. Beyond the VPN gateway, data travels onward under separate protections; **VPN encryption does not extend end-to-end to external backends**.

## 3. Split tunnel: sending only selected traffic over VPN

**Split tunnel** lets **a defined subset of flows** (by prefix, application, domain/policy, or combination) traverse the VPN while remaining traffic uses the local/direct Internet connection, depending on client and product capabilities.

~~~mermaid
flowchart LR
    C["Remote laptop"] --> D{"Route / app policy"}
    D -->|"Approved private resources"| T["VPN tunnel"]
    T --> G["VPN gateway + firewall"]
    G --> I["Internal apps"]
    D -->|"Public Internet per policy"| H["Home router / ISP"]
    H --> W["SaaS / Public Internet"]
    D -.->|"Local-link when allowed"| L["Home LAN devices"]
~~~

Split tunnel does not inherently lack controls: direct Internet flows can be protected by **endpoint firewalls, EDR, DNS/web security agents, browser policies, device posture, and application authentication**. Conversely, if an organization enforces security controls only in its data center, bypassing the tunnel can reduce visibility.

### 3.1. Split tunnel styles

| Style | Tunnel inclusion criteria | Advantages | Challenges |
|---|---|---|---|
| **Route-based include** | Only approved IP prefixes enter tunnel | Intuitive; fits stable private networks | Changing cloud/tenant IPs, overlapping prefixes, DNS drift |
| **Route-based exclude** | Tunnel by default, excluding specified prefixes | Keeps most traffic in VPN; offloads specific groups | Hard to define SaaS by durable IPs; requires exception upkeep |
| **Application-based** | Only traffic from managed apps/processes/bundles enters tunnel | Suits specific apps and MDM-managed environments | Process identity, helper processes, OS/product support vary |
| **Domain/FQDN-based** | Client/policy classifies domains and steers traffic to resolved IPs | Convenient for SaaS/private names with shifting IPs | DNS caches, CNAME/CDNs, shared IPs, DoH, SNI/ECH, update lag |
| **Policy/identity-based** | Decides by user, device, zone, and application | Customizable to risk | Needs reliable identification and consistent enforcement |

**There is no single split-tunnel standard** forcing every VPN to behave identically. Some clients combine DNS policies with routes; some support per-app tunnels or dynamic exclusions; others simply push routes to the VPN interface.

### 3.2. Route-based split tunnel example

Suppose a laptop connects from home Internet and receives an IP from a VPN pool. The enterprise wants all `10.70.0.0/16` via VPN, while public targets go direct:

~~~text
Endpoint routes (illustrative, not a real route table):
Destination           Next hop / interface      Meaning
10.70.0.0/16          VPN virtual interface     Internal network over VPN
192.168.1.0/24        Home Wi-Fi interface      Home LAN
0.0.0.0/0             Home router / ISP         Default Internet

Packet to 10.70.10.20      -> VPN virtual interface
Packet to 198.51.100.80    -> Home router
~~~

`198.51.100.0/24` is a **documentation range**, not representing any real SaaS. `10.70.0.0/16` and `192.168.1.0/24` are hypothetical private addresses; verify conflicts with actual environments before designing.

In normal IP route lookup, **more specific prefixes** take precedence over broader prefixes; equal-length routes depend on route metrics and OS rules. However, **policy-based routing, VPN filters, per-app tunnels, and multiple routing tables** can alter outcomes. Never look at `0.0.0.0/0` alone to declare where traffic goes.

### 3.3. Route-based split tunnel differs from split DNS

**Split DNS** determines **which resolver handles a DNS query** by domain/suffix/policy. **Split tunnel** determines the **IP path of connections**. The two coordinate closely yet are not identical:

~~~text
intranet.corp.example.test
  -> Internal DNS over VPN
  -> A: 10.70.10.20
  -> Route 10.70.0.0/16 via VPN
  -> Firewall permits exact application port

public.example.test
  -> Public resolver per policy
  -> Public IP
  -> Default route via ISP (with split include as above)
~~~

A client may receive the right private IP yet lack a VPN route to it, or have the VPN route yet query a public DNS and get a public answer. Always check **DNS resolution, then routing, then connectivity/authorization**—never infer all three from ping.

## 4. Comparison table: split tunnel vs. full tunnel

| Criterion | Full tunnel (typical model) | Split tunnel (typical model) |
|---|---|---|
| Traffic to permitted private resources | Over VPN | Over VPN when route/app policy matches |
| Public Internet traffic | Usually via corporate VPN gateway/egress | Usually direct per policy |
| DNS | Can use centralized resolver/policy | Can use split DNS; error-prone across resolvers |
| Data-center proxy/web filter | Can cover tunneled traffic | Covers only data-center flows unless using edge/agent |
| SaaS/video experience | Prone to hairpinning and jitter | Often lower detour/latency |
| VPN gateway capacity | Must size for users' Internet traffic too | Usually lower if most Internet bypasses VPN |
| Risk from malware-infected endpoint | **Still exists**; malware can use tunnel within granted scope | **Still exists**, plus direct path outside gateway |
| Impact of VPN outage | Can cut Internet too if policy blocks direct | Private apps fail; public apps may continue if allowed |
| Local LAN control | Must explicitly define exceptions and on-link routes | Must manage simultaneous home LAN + corporate exposure |
| IPv4/IPv6 handling | Must handle both stacks | Must handle both stacks and matching split policies |
| Fits every organization? | No | No |

The decision is not a binary "full is safe, split is dangerous." **Full** aids centralized egress control yet still depends on endpoints and bypass paths. **Split** can fit well with managed endpoints and independent secure web/DNS filtering, though it demands clear responsibility and monitoring models.

## 5. Packet paths, routes, and active effective policies

### 5.1. Full tunnel commonly uses a default route

Conceptually:

~~~text
IPv4:
  Internal subnet: 10.70.0.0/16 -> VPN
  Internet default: 0.0.0.0/0 -> VPN
  Reachability to VPN server itself -> appropriate ISP path

IPv6, when fully managed:
  Internet default: ::/0 -> VPN (or offline block policy)
~~~

Some clients implement full IPv4 using **two more specific routes** (such as `0.0.0.0/1` and `128.0.0.0/1`) rather than visibly replacing `0.0.0.0/0`. Therefore inspect **route lookups to representative targets** and live traffic, not just a single default route entry.

Additionally, a path to the **VPN gateway's public address** must remain outside the tunnel for the tunnel to stay up. Never manually delete host routes, alter metrics, or change default gateways on production-connected endpoints just to test.

### 5.2. Route conflicts and home networks

Suppose a corporate private service uses `192.168.1.20` while the user's home router also assigns `192.168.1.0/24`. If the VPN simply adds an overlapping prefix route, the OS may pick the wrong interface based on metrics, policy routing, or client route control. The private service becomes unreachable or traffic leaks to the home LAN.

Mitigation approaches include:

- Designing **planned corporate address blocks**, avoiding overly common home ranges where feasible.
- Adding controlled host/per-app routes when suitable, avoiding hard-to-maintain exceptions.
- Using application proxies/ZTNA instead of requiring clients to route directly into overlapping subnets.
- When forced to interconnect overlapping networks, formally evaluate NAT or translation architectures, checking DNS and return paths.

Never treat "telling employees and contractors to renumber their home routers" as a scalable solution.

### 5.3. Return paths and firewall state

A VPN client reaching an internal app needs more than a **request route**; responses must return along a valid path. Gateways and firewalls may require NAT, routes back to the VPN pool, stateful policies, and anti-spoofing checks.

~~~mermaid
flowchart LR
    C["VPN client 10.250.20.15"] -->|"Encrypted tunnel"| G["VPN gateway"]
    G -->|"Source routed/NATed per design"| F["Internal firewall"]
    F --> A["App 10.70.10.20"]
    A -->|"Response route"| F
    F --> G
    G -->|"Tunnel response"| C
~~~

If the return route to `10.250.20.0/24` is missing or NAT/stateful rules are misconfigured, the client may obtain a VPN IP and resolve DNS yet still time out reaching the app. In many VPN designs with NAT or proxies, the backend **never sees the client's VPN IP directly**; identity in application/API logs is needed for accurate investigations.

### 5.4. Always-on VPN and kill switch

Distinguish two mechanisms:

- **Always-on VPN:** the client attempts to connect automatically and keep the session active per policy.
- **Kill switch / block-outside-tunnel:** the client or OS blocks selected flows when the tunnel is unavailable to prevent accidental out-of-policy egress.

**Always-on does not imply a kill switch by default**, and kill switches may permit exceptions (captive portals, VPN bootstrap, local LAN, device recovery) depending on the product. Test states **before VPN connects, upon disconnect, after reconnect, across sleep/wake, and when switching Wi-Fi**. In split tunnel, policy may intentionally let public Internet continue during drops, while ensuring **private traffic never falls back to unapproved paths**.

## 6. DNS, DoH/DoT, and domain name leaks

DNS is where a VPN setup can look "properly routed" yet still break or leak.

### 6.1. Common DNS models

| Model | Expected behavior | What to inspect |
|---|---|---|
| **Full tunnel + corporate DNS** | Client DNS goes to organization-designated resolver via VPN | Does client/browser use a separate resolver? IPv6 DNS? |
| **Split tunnel + split DNS** | Private names via internal resolver; public names per out-of-tunnel policy | Suffix matching, CNAMEs, caches, NRPT/OS behavior |
| **Split tunnel + secure DNS agent** | Public DNS/browsing protected by dedicated agent/cloud edge | Does agent work when VPN drops? Logs & privacy? |
| **App-specific tunnel** | Private apps use app-scoped DNS/connections | Helper processes, embedded resolvers, and app updates |

**DNS leak** broadly refers to queries reaching resolvers or taking paths outside expected policy, exposing internal/sensitive names or returning wrong-view answers. However, a public DNS query leaving outside the VPN **is not automatically a bug** if split-tunnel policy intentionally permits and protects it separately.

### 6.2. Common mistakes

1. **Split DNS missing suffixes:** internal names hit public resolvers, returning NXDOMAIN or public addresses.
2. **Browser custom DoH/DoT:** apps bypass OS DNS settings, especially on remote networks; apply matching endpoint policy.
3. **IPv6 DNS outside VPN:** even when IPv4 DNS traverses the tunnel, IPv6 resolvers receive queries out-of-path.
4. **Stale cache:** client transitions from Internet to VPN while keeping cached public answers for the same FQDN.
5. **CNAME chains:** a private name CNAMEs into a zone or CDN with different policies; resolver and route intents may diverge.
6. **DNS64/NAT64 or captive portals:** names and addresses are rewritten/redirected by network settings; separate security flaws from legitimate network behavior.
7. **Unsynchronized policies:** gateway adds a new private route without adding the DNS zone, or vice versa.

For private DNS, consider **split-horizon DNS** scoped by VPN/identity/zone. Never rely on "hidden" hostnames as security in place of firewalls, segmentation, and AuthN/AuthZ. If DNSSEC validation is deployed, verify private DNS policies do not unintentionally break trust chains.

### 6.3. Do not confuse DNS path with application connectivity

Running `dig` and getting `10.70.10.20` does not prove HTTPS packets to that IP traverse the tunnel. Check:

- Did the actual resolver answer per policy?
- Does route lookup for the resulting IP select the VPN interface?
- Do firewalls/gateways see an allowed session?
- Does TLS to the application validate the certificate hostname?
- Does the backend authenticate and authorize user/tenant/device independently of VPN IP?

## 7. IPv6, multi-homing, and bypass paths

### 7.1. IPv4 full tunnel does not mean IPv6 full tunnel

If a VPN tunnels only the IPv4 default route while the OS retains a direct IPv6 Internet route via the home router, applications can resolve **AAAA** records and exit outside the tunnel. This can be a **policy violation** if the organization expects dual-stack full tunneling.

The same applies to split tunnel: routing only `10.70.0.0/16` does not cover private apps assigned an IPv6 prefix. Plan IPv6 routes/policies/ACLs along the same trust boundaries, or deliberately block unauthorized flows.

Documentation-reserved IPv6 prefix example:

~~~text
Corporate IPv4: 10.70.0.0/16
Corporate IPv6: 2001:db8:70::/48  # Illustrative; not Internet-routable
Remote VPN IPv4 pool: 10.250.20.0/24

Split tunnel policy:
  route to 10.70.0.0/16 -> VPN
  route to 2001:db8:70::/48 -> VPN
  remaining traffic -> approved local/secure edge policy
~~~

`2001:db8::/32` is reserved for documentation. In production, use properly allocated IPv6 prefixes or planned ULA space, while controlling **RA, route precedence, and IPv6 firewalls** on endpoints.

### 7.2. Multi-homing: Wi-Fi + Ethernet + cellular

Laptops often carry Wi-Fi, Ethernet, cellular modems, Docker/VM virtual adapters, and VPN interfaces simultaneously. Certain apps also bind specific sockets or proxies. With route metrics, policy-based routing, or network changes, the **actual path** may differ from reading a single line in a route table.

Verify scenarios:

- Switching public Wi-Fi to hotspot/4G: does VPN auto-reconnect and keep policy?
- Does a secondary interface hold a higher-priority route, different DNS servers, or IPv6?
- Do NAT/bridged VMs/containers on the host traverse the tunnel as expected?
- Do local network exceptions expose untrusted home routers/IoT devices?
- Does VPN disconnect while an app holds sessions cause direct fallback?

Never use a single browser "What is my IP?" test as proof all processes traverse the tunnel. Use a **matrix covering apps, protocols, IPv4/IPv6, and connection states**.

## 8. Endpoint security across split tunnel and full tunnel

### 8.1. Why split tunnel requires careful risk assessment

A device connected simultaneously to Internet/local LAN and the corporate VPN sits **astride two trust domains**. If the endpoint is compromised, malware can leverage the granted VPN identity/session to reach internal systems. Still, split tunnel alone **does not turn an endpoint into a packet-forwarding router between networks**; bridging/forwarding depends on OS settings, attacker privileges, and firewalls.

Risks to assess:

- **Web paths outside corporate gateway:** missing web/DNS/proxy controls without matching endpoint/cloud security.
- **Untrusted home/guest networks:** rogue DNS, vulnerable LAN gear, captive portals, evil-twin Wi-Fi, file-sharing services.
- **Overly broad VPN permissions:** once authenticated, a client sees many subnets if the gateway relies solely on "connected."
- **Weak endpoint hygiene:** missing disk encryption, patching, EDR, hardening, or malicious browser extensions.
- **Offline data exposure:** apps cache data locally earlier; full tunnel cannot protect files already sitting on disk.

### 8.2. What extra layers does full tunnel still need?

Even under full tunnel, a device can be infected via permitted files, software, or sites. Attackers can abuse **a legitimate tunnel** or exploit broad post-VPN permissions. Maintain:

- MFA/conditional access and user/device identity binding where supported.
- EDR/host firewalls, OS/browser patching, disk encryption, and application control.
- Least-privilege authorization in VPN gateways, zone firewalls, and apps.
- Segmentation by asset group, tenant, and service—never open "any internal subnet" to all staff.
- Auditing and capability to revoke tokens, VPN sessions, certificates, or credentials upon incident detection.
- DLP and data policies where required; never assume "over a tunnel" prevents data copying.

**Full tunnel does not replace Zero Trust**, nor application authentication and authorization. A VPN is a connectivity layer; data rights must be re-evaluated at the target.

### 8.3. ZTNA/SASE is not synonymous with split tunnel

**ZTNA** typically designs access to **specific applications based on identity/device/context**, avoiding broad internal network routing. **SASE/SSE** combines web/DNS/CASB/ZTNA protections as cloud services. They can pair with either split or full tunnel, yet **architecture buzzwords do not reveal actual routing**.

With ZTNA/SASE, still verify:

- Does the client reach the app via connector, proxy, tunnel, or direct Internet?
- Does the platform inspect all target flows, including UDP/QUIC, DNS, and IPv6?
- Where are user/tenant rights verified, what are session lifetimes, and how does revocation work?
- Are there bypass paths via origin public IPs or alternate private subnets?

## 9. Selecting a model by workload and control tier

| Scenario | Design direction to consider | Reason |
|---|---|---|
| Managed-device employees using heavy SaaS video | Policy-governed split tunnel or regional secure egress | Avoids hairpinning while keeping independent EDR/web/DNS controls |
| Environments requiring centralized proxy web egress | Full tunnel or equivalent secure agent/edge coverage | Minimizes policy gaps, though needs capacity and HA |
| Contractors needing only one app | App-specific VPN/ZTNA or ultra-narrow split scope | Avoids granting broad internal network routes |
| Privileged system administrators | Dedicated privileged channel, strong MFA, bastion/ZTNA, and posture | Restricts rights and logs actions; tunnel mode is not the sole defense |
| Unmanaged BYOD clients | Prefer narrow app access via proxy/ZTNA; avoid default full LAN VPN | Limits risk from endpoints of unknown state |
| Workloads with fixed private IPs and no SaaS dependencies | Prefix-based split include or full per policy | Simplifies routing; still verify DNS and ACLs |
| Services needing home local resources | Risk-assessed local exceptions | Keeps printers/Internet working without over-granting rights |

Do not mandate "company-wide split" or "company-wide full" by personal preference. Classify **roles, device types, data sensitivity, locations, apps, and compliance rules**. An organization can maintain multiple VPN profiles with distinct policies, provided overlapping or unowned profiles are avoided.

## 10. Capacity planning and user experience

### 10.1. Why can full tunnel create bottlenecks?

Suppose there are **2,000 concurrent employees**, each averaging **3 Mbit/s** of Internet and application traffic. If all traffic traverses full tunnel, theoretical throughput needed at the measured point is:

\[
2{,}000 \times 3\ \mathrm{Mbit/s} = 6{,}000\ \mathrm{Mbit/s} = 6\ \mathrm{Gbit/s}.
\]

This is **not enough on its own to size hardware**: also factor peak/burst ratios, encryption throughput, packets/s, concurrent sessions, TLS handshakes, encapsulation overhead, bidirectional flows, gateway failover, VPN licenses, proxy/firewall inspection, and headroom.

If split tunnel sends only an average **0.6 Mbit/s/user** of private traffic through the gateway, the illustrative average is:

\[
2{,}000 \times 0{,}6\ \mathrm{Mbit/s} = 1{,}2\ \mathrm{Gbit/s}.
\]

VPN load drops significantly, yet direct traffic must be governed by other policy layers, and actual traffic metrics should be measured rather than guessed from app labels.

### 10.2. Metrics to measure before deciding

| Metric | Question |
|---|---|
| **VPN concurrent users** | How many active sessions at peak, and how many devices per user? |
| **Ingress/egress bps and pps** | Can gateways handle simultaneous file transfers or meetings? |
| **RTT/jitter/loss** | Do SaaS routes detour through a distant data center? |
| **MTU/MSS and retransmissions** | Does tunnel overhead trigger fragmentation or PMTU black-holes? |
| **Gateway CPU, crypto, and session tables** | Is the bottleneck encryption, forwarding, or state tracking? |
| **DNS latency and failure rate** | Are split DNS/forwarders slow or returning wrong views? |
| **Application SLO** | Are logins, business APIs, video, voice, and uploads degraded? |
| **Security coverage** | Which traffic is monitored by proxy/EDR/DNS/firewall/SOC? |

### 10.3. MTU, encapsulation, and TCP MSS

VPN adds headers/overhead, so **effective path MTU** is lower than the physical link. If packets exceed it and Path MTU Discovery malfunctions, **some sites/apps work while others time out or fail large uploads**.

Principles:

- Validate MTU/MSS per protocol and platform; no single value fits all VPNs.
- Do not block all ICMP/ICMPv6 essential for PMTUD purely out of caution.
- Measure TCP retransmissions and latency over the tunnel, especially for video/voice and UDP apps.
- Account for NAT, firewalls, IPv6, and proxies; some products adjust MSS automatically, yet never assume it.

## 11. Threat modeling: common failure points

| ID | Risk / boundary | Scenario | Mitigation and verification |
|---|---|---|---|
| V01 | **IPv6 bypass** | IPv4 full tunnel while AAAA exits direct | Check `::/0`, IPv6 route lookup, DNS, and egress policy |
| V02 | **DNS leak** | Private domains queried outside permitted path | Split DNS suffixes, DoH/DoT policy, resolver logs |
| V03 | **Route conflict** | Home LAN overlaps corporate prefix | IPAM, route lookup, app/proxy steering as suitable |
| V04 | **Endpoint compromise** | Malware uses valid VPN session | EDR, MFA, posture, least privilege, internal segmentation |
| V05 | **Overprivileged VPN pool** | All remote users reach servers/management | Zone firewalls, role-based network access, app AuthZ |
| V06 | **Misconfigured kill switch** | Tunnel drops and private traffic takes unintended route | Disconnect/reconnect tests, OS firewall policies |
| V07 | **Local LAN exposure** | Untrusted home gear probes VPN-connected laptop | Host firewall, sharing settings, narrow local exceptions |
| V08 | **SaaS direct egress blind spot** | Split direct while web/DNS controls exist only at data center | Secure endpoint/cloud egress, log coverage review |
| V09 | **Full tunnel bottleneck** | VPN gateway/ISP/proxy saturated during meetings | Capacity, HA, regional egress, QoS, and SLOs |
| V10 | **Broken return path** | Internal app lacks return route/NAT to VPN pool | Inspect routes, firewall state, NAT/session logs |
| V11 | **Credential/session theft** | Attacker abuses VPN account/certificate | MFA, device binding where supported, revocation, anomaly monitoring |
| V12 | **Origin bypass** | Private app exposes public IP bypassing gateway | Firewalls, private ingress, authentication, and inventory |
| V13 | **Policy drift** | Old route/DNS exceptions diverge from cloud/CDNs | Owners, versioning, rule reviews, regression tests |
| V14 | **Multi-interface path** | Wi-Fi VPN works yet cellular/VM takes wrong path | Multi-NIC, IPv4/IPv6, process, and app testing |
| V15 | **Captive portal / onboarding** | Full tunnel blocks portal before guest Wi-Fi sign-in | Scoped, safe bootstrap exception and testing |
| V16 | **Log identity mismatch** | NAT/proxy gives all users the same gateway IP | Correlate VPN session, IdP, firewall, and application IDs |

### 11.1. Never infer safety from a single egress address

A "What is my IP?" website shows the IP that **one specific request** presents on the Internet. It does not prove other apps, IPv6 targets, DNS, local routes, or VM traffic take the same path.

Conclusions about a tunnel model must rely on **routes and policies, per-traffic-type tests, VPN gateway/firewall/endpoint telemetry, and application outcomes**, conducted with proper consent and authorization.

### 11.2. Incident example: split tunnel route overlap

~~~mermaid
flowchart TD
    A["Employee reports intranet timeout"] --> B["Check VPN authentication/session"]
    B --> C{"Private DNS name right?"}
    C -->|"No"| D["Check resolver, suffix, DoH, and cache"]
    C -->|"Yes"| E["Route lookup for target IP"]
    E --> F{"Routes via VPN per policy?"}
    F -->|"No"| G["Analyze local subnet, metric, IPv6, per-app policy"]
    F -->|"Yes"| H["Check firewall, return path, AuthZ, and app SLO"]
    D --> I["Correlate logs and apply minimal fix"]
    G --> I
    H --> I
    I --> J["Regression tests and rollback if needed"]
~~~

## 12. Checking paths with read-only commands

Run only on **endpoints and networks you are authorized to test**. Example addresses are documentation or private lab ranges; commands below **do not modify routes, DNS, or VPN profiles**.

### 12.1. Windows PowerShell

~~~powershell
# List active interfaces, IPs, gateways, and DNS.
Get-NetIPConfiguration
Get-DnsClientServerAddress

# List IPv4/IPv6 routes and path selection attributes.
Get-NetRoute |
  Select-Object DestinationPrefix, NextHop, InterfaceAlias, RouteMetric |
  Sort-Object DestinationPrefix

# Current user's VPN profiles (if Windows native VPN).
Get-VpnConnection

# Query only private names via authorized resolvers.
Resolve-DnsName -Name "intranet.corp.example.test" -Type A
Resolve-DnsName -Name "intranet.corp.example.test" -Type AAAA
~~~

`Get-VpnConnection` reflects only profiles managed by the Windows cmdlet, **not all third-party VPN clients**. Availability of cmdlets depends on Windows edition, privileges, and endpoint policies. When running PowerShell remotely, inspect routes **directly on the machine actually connected to VPN**.

### 12.2. Linux

~~~bash
# View interfaces and assigned addresses.
ip -br address

# Read route tables; note some VPNs use multiple tables/policy routing.
ip -4 route show
ip -6 route show
ip rule show

# Check route lookup for a private and a public IPv4 destination.
ip route get 10.70.10.20
ip route get 198.51.100.80

# Check IPv6 route lookup using documentation prefix.
ip -6 route get 2001:db8:70::20

# Per-interface resolvers (if using systemd-resolved).
resolvectl status
~~~

`ip route get` checks routing decisions under default query conditions at that moment; **it does not prove application packets succeed**, especially with per-process VPNs, namespaces/containers, proxies, OS firewalls, or mark-based routing. With multiple policy tables, consult official VPN client tools/logs on how routes are managed.

### 12.3. Practical observation procedure

1. Record **VPN profile, tunnel mode, user role, client version, endpoint OS, timestamp, and access network**.
2. Check DNS answers for private and public names using the device's actual resolver.
3. Check the route to the **resolved IP**, not just the generic gateway.
4. Check application connectivity and **correct permissions**; correlate request IDs, firewall actions, and authentication logs.
5. Repeat across IPv4/IPv6, Wi-Fi/Ethernet/cellular, and reconnect states.
6. Test VPN off/disconnect **under an approved plan**; never disrupt machines running critical services.

Never change default routes, disable host firewalls, turn off DNS validation, or tamper with corporate VPNs just to "prove split tunnel."

## 13. Designing an auditable tunnel policy

The following is a **pseudo-policy for requirements discussion**, not a directly deployable config for any VPN product:

~~~yaml
policyId: REMOTE-ACCESS-EMPLOYEE-001
scope:
  users: managed-employees
  devices: compliant-corporate-endpoints
identity:
  mfaRequired: true
  sessionRevocationSupported: true
tunnel:
  mode: split-include
  ipv4Includes:
    - 10.70.0.0/16
  ipv6Includes:
    - 2001:db8:70::/48  # Documentation-only prefix
  internetTraffic:
    path: approved-local-egress-with-endpoint-security
  localLan:
    allowedOnlyWhenApproved: true
dns:
  privateSuffixes:
    - corp.example.test
  privateResolver: authorized-corporate-resolver
  publicResolver: approved-secure-dns-policy
security:
  endpointEDRRequired: true
  remoteAccessRole: employee
  allowManagementByDefault: false
  ipv6AndDnsLeakProtectionRequired: true
failureBehavior:
  privateTraffic: block-when-vpn-unavailable
  publicTraffic: follow-managed-endpoint-policy
observability:
  - vpn-session-and-identity
  - route-policy-version
  - dns-and-egress-policy-status
  - gateway-firewall-actions
owner: network-security-team
review: on-new-app-or-routing-change
~~~

**YAML fields do not enforce security by themselves.** For instance, `privateTraffic: block-when-vpn-unavailable` is only a **requirement**; it must be configured and tested on actual OSes/VPN products. `approved-local-egress-with-endpoint-security` requires active agent/web/DNS controls, not merely listing it in a file.

### 13.1. Tying policy to operational conditions

| Record field | Verification question |
|---|---|
| **Owner and version** | Who approves route/DNS/app exceptions? Is rollback ready? |
| **User/device scope** | Are revoked users or non-compliant devices denied access? |
| **Routing includes/excludes** | Are current prefixes complete? Were new cloud services added? |
| **DNS policy** | Is split-horizon returning the right view with no IPv4/IPv6 leaks? |
| **Egress security** | Is direct Internet traffic protected by the chosen agent/proxy/cloud edge? |
| **Failure mode** | Do VPN loss, Wi-Fi switch, or sleep/wake cause unsafe fallback? |
| **Monitoring** | Can SOC distinguish gateway traffic from direct traffic with proper privacy? |

## 14. Pre-rollout test matrix

| ID | Environment/flow | Expected outcome | Evidence |
|---|---|---|---|
| P01 | Split: private IPv4 `10.70.10.20` | Enters tunnel; if authorized, connection succeeds | Route lookup, VPN/firewall logs, app result |
| P02 | Split: public IPv4 `198.51.100.80` | Takes split egress path without unintended corporate detour | Suitable route/egress observation |
| P03 | Full: public Internet | Traverses corporate egress per policy, including related DNS | VPN gateway/proxy/firewall telemetry |
| N01 | Non-admin user | Accesses management zone | Denied even while VPN is connected |
| P04 | Private FQDN | DNS returns proper private answer; IP routes over VPN | Resolver logs, routes, TLS/application |
| N02 | Private FQDN from out-of-scope public resolver | Private data not exposed outside policy | Public DNS answer, DNS policy logs |
| P05 | IPv6 private app | Routed and authorized properly if IPv6 VPN enabled | AAAA/IPv6 routes/firewalls |
| N03 | Out-of-VPN IPv6 under mandatory full profile | Routed via VPN or blocked per policy; no leaks | IPv6 routes and egress logs |
| P06 | Split public SaaS/video | Meets latency/jitter and egress security targets | App SLOs, agent/web security logs |
| N04 | VPN disconnect/reconnect | Private traffic never falls back outside; Internet follows profile | Endpoint route/firewall state, VPN logs |
| N05 | Home LAN overlapping corp IP | Private data not misrouted to LAN; conflict plan works | Routes, representative target test, error message |
| P07 | Wi-Fi → cellular switch | Tunnel recovers preserving routes/DNS/role | Client logs and app connectivity |
| N06 | Browser custom DoH/DoT | Complies with internal domain policy; no unauthorized bypass | Browser/OS resolver policy |
| N07 | VM/container on same endpoint | Cannot reach private zones against policy | Namespace/VM route and access tests |
| P08 | Lab gateway failover test | Traffic handled per published HA/fail mode | HA logs, SLOs, packet loss, recovery |
| N08 | App/gateway origin with secondary public route | Controls cannot be bypassed via direct IP | Firewalls, ingress, app AuthZ |
| P09 | Post route/DNS change | Monitor and roll back to prior policy if criteria fail | Version diff, change ticket, test results |

**Negative tests need a control reference.** For example, an admin connection failing because the server is powered down does not prove the firewall blocked it. Record the firewall action and verify from a valid role if testing procedures permit.

## 15. Safe split/full tunnel change procedure

### Step 1 — Inventory assets and data flows

List private networks, cloud VPCs/VNets, apps, SaaS, management, DNS, proxies, VPN pools, split-horizon zones, IPv6, and local LAN exceptions. Assign owners to each resource group. Build a DFD covering **request, response, and identity paths**.

### Step 2 — Classify users and devices

Identify employees, contractors, admins, BYOD, and managed devices; separate network permissions by role, especially admin access. Enforce MFA, posture, and revocation processes before opening any new routes.

### Step 3 — Select paths and compensating controls

Weigh full vs. split by risk, performance, and coverage. For split, verify web/DNS/endpoint controls protect out-of-tunnel flows. For full, size gateway/egress/HA capacity and SaaS/video impact. Verify IPv6, local LAN, and proxy/DoH apps.

### Step 4 — Establish baseline and test

Measure VPN throughput, latency/jitter, DNS failures, login success, app errors, firewall denials, and endpoint health. Create positive/negative tests from the matrix and run them in lab or an authorized canary group.

### Step 5 — Small, versioned changes with rollback

Record policy diffs, approvers, timestamps, and rollback criteria. Avoid flipping all staff to full tunnel without standby gateway capacity; avoid opening broad split routes without monitoring coverage.

### Step 6 — Monitor post-rollout

Verify **actual client routes/DNS**, VPN gateway/firewall logs, EDR/web security health, and app SLOs. When misrouting occurs, isolate the affected prefix/role/client and restore policy; never disable firewalls or EDR arbitrarily.

### Step 7 — Periodic reviews

Whenever adding cloud subnets, tenants, SaaS/CDNs, switching IdPs, updating client OSes, adopting IPv6, or changing carriers, re-verify routes, DNS suffixes, bypasses, client posture, and resource permissions. A policy valid today can **drift** as addresses, domains, and paths evolve.

## 16. Case exercise: faster VPN, but are boundaries still intact?

**Context:** A company has 1,500 remote employees. The app `intranet.corp.example.test` uses private IP `10.70.10.20`, and management systems sit in `10.70.50.0/24`. Previously in full tunnel mode, users saw video meeting stutter and the VPN gateway neared saturation at peak hours. The network team plans to route SaaS directly via split tunnel while keeping `10.70.0.0/16` routed over VPN.

**Additional facts:**

| Observation | Question to ask |
|---|---|
| Employees access private app cleanly from the office | At home, do split DNS/routes behave differently? |
| Some users' home networks use `10.70.0.0/16` | Route conflict exists; is a per-app/renumbering solution available? |
| Browsers use DoH bypassing OS policy | Are private FQDNs queried outside corporate resolvers? |
| Some staff have native IPv6 links | Are AAAA or IPv6 routes escaping policy? |
| Video SaaS consumes heavy VPN bandwidth | Does direct egress have required EDR/web/DNS protection? |
| VPN management subnet lies within `10.70.0.0/16` | Does routing the entire /16 via VPN let regular users reach admin? |
| Some devices run VMs/containers | Does guest networking route differently from the host VPN client? |

**Questions:**

1. Contrast split tunnel's performance gains with the **compensating controls** required.
2. Why does routing `10.70.0.0/16` over VPN fail to justify access to management `10.70.50.0/24`?
3. Design DNS and IPv4/IPv6 tests for `intranet.corp.example.test`, public SaaS, and VPN disconnect.
4. Propose how to handle users whose home LAN overlaps corporate prefixes **without** telling them to disable router security.
5. What should monitoring collect to compare user experience and security coverage before/after?
6. Should admins or BYOD get the exact same split tunnel profile as managed employees? Why?

**Reference guidance:**

- Measure meeting p95 latency/jitter, gateway bps/pps, and SaaS errors; direct public egress cuts hairpinning, yet requires active off-VPN endpoint/web/DNS controls.
- A route to `10.70.0.0/16` gives only **reachability**; firewalls must **DENY management by default** for regular employees, permitting only admin roles via approved paths; admin apps still enforce auth/MFA/audits.
- Test A/AAAA and DNS suffixes via actual resolvers, per-IP route lookups, VPN logs, firewall actions, and app AuthZ. Test tunnel loss, DoH, and multi-interface setups to uncover bypasses.
- For overlapping IPs, consider ZTNA/app proxies, controlled specific routes, or NAT/renumbering per architecture; never promise one fix works for every endpoint.
- Collect policy version, client OS/VPN version, gateway throughput, EDR/secure DNS/VPN/RADIUS/IdP health, login success, firewall allow/deny, app SLOs, and log privacy impacts.
- Admins/BYOD have distinct threat models, ownership, and posture; they normally need dedicated profiles and permissions rather than broad network paths just because they work remotely.

## 17. Split tunnel and full tunnel review checklist

- [ ] Distinguished tunnel routing, VPN encryption, DNS routing, and application authorization.
- [ ] Inventoried private prefixes/zones, VPN pools, apps, SaaS, IPv4/IPv6, and owners.
- [ ] Know exactly which traffic clients place into the tunnel: route lookups, per-app policies, proxies, and exceptions.
- [ ] Full tunnel is not assumed "leak-proof"; tested IPv6, DNS, and multi-interface behavior.
- [ ] Split tunnel has web/DNS/EDR/host firewall protections covering direct flows per policy.
- [ ] Verified split DNS, DoH/DoT, DNS caches, CNAMEs, and split-horizon names.
- [ ] Checked home LAN overlap, local LAN exceptions, and endpoint bridging/forwarding risks.
- [ ] Private traffic does not fall back improperly on VPN disconnect, sleep/wake, or network switch.
- [ ] VPN gateway/firewall enforces by user/device/role and zone, not merely "connected" state.
- [ ] Access to management networks, DBs, and other tenants is restricted independently of routes.
- [ ] Designed endpoint compliance, MFA, certificate/credential lifecycle, and revocation.
- [ ] Verified return routing, NAT/state, hairpinning, MTU/MSS, and failover sessions.
- [ ] Capacity-planned gateways, Internet egress, proxies, DNS, IDS/IPS, and peak loads.
- [ ] Measured app SLOs, latency/jitter, DNS failures, packet loss, and security control coverage.
- [ ] Ran positive/negative tests for full/split, IPv4/IPv6, Wi-Fi/cellular, VMs/containers, and client DoH.
- [ ] Logs link VPN sessions/identities to firewalls/apps without storing excessive secrets.
- [ ] Separate policies exist for employees, contractors, BYOD, and admins instead of one profile for all roles.
- [ ] Canary rollout, version control, approval tickets, and tested rollback in place.
- [ ] Reviewed route/DNS/app exceptions whenever SaaS, cloud, addresses, devices, or threat models changed.

**Remember:** **Full tunnel prioritizes sending broad traffic through managed egress; split tunnel prioritizes selecting VPN-bound flows while letting others exit per policy.** Neither model supplies complete security by itself. Secure architecture must prove **actual paths, right DNS, both IPv4/IPv6, protected endpoints, segmentation and target authorization, adequate telemetry, and safe tunnel-failure behavior** — then choose the trade-offs matching the business.
