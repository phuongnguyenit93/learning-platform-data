# Overlooking IPv6 While Protecting Only IPv4

## 1. Why Protecting IPv4 Does Not Mean the Network Is Safe

In many systems, engineers implement firewall rules, VLAN segmentation, VPNs, IDS/IPS monitoring, and penetration testing primarily using **IPv4**. However, endpoints, servers, cloud workloads, DNS, routers, and operating systems may **simultaneously support IPv6**. If the IPv6 path traverses a different policy or bypasses designed control points, the organization can inadvertently create an unmanaged access path even while all IPv4 tests pass.

This is an architectural mistake in the **Common Mistakes** chapter of the **SECURITY_NETWORK_SECURITY** module: protecting only one *address family* instead of protecting **all actual communication paths**. The lesson connects directly to network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, Wi-Fi, traffic analysis, and cloud networking.

Example: the IPv4 firewall prohibits the GUEST network from accessing internal applications. An engineer tests address `10.20.0.10` and confirms TCP/8443 is blocked. Yet the same application has an IPv6 address and network equipment permits IPv6 across that boundary. When testing from the GUEST network over IPv6, the connection can succeed. The issue is not that **IPv6 bypasses firewalls on its own**; the issue is that firewalls, routes, or policies **for IPv6 were not defined and verified equivalently to IPv4**.

**Objectives after this lesson:**

- Understand why a host can use IPv4 and IPv6 in parallel, even when operators have not intentionally deployed IPv6.
- Distinguish IPv6 presence from actual reachability to a service.
- Identify IPv6 blind spots: DNS AAAA, listeners, ACLs, VPNs, cloud, Wi-Fi, containers, and monitoring systems.
- Build an **IPv4/IPv6 policy matrix under identical business requirements**; protect the IPv6 control plane without breaking essential protocols.
- Perform low-impact checks on authorized assets, reconcile logs, and plan configuration fixes with rollback.

**Principle:** model and test access control **by service, identity, zone, protocol, and both address families**; do not infer from an IPv4 result that the IPv6 flow is controlled.

## 2. Differences in IPv6 That Easily Lead to Wrong Decisions

IPv4 is commonly represented as 32-bit addresses, e.g. **192.0.2.10**; IPv6 uses 128-bit addresses, e.g. **2001:db8:10:20::10**. Both examples belong to documentation-reserved ranges. IPv6 is not an alternate notation for IPv4: operating systems may maintain **separate address tables, routes, neighbor discovery, and filtering rules**.

| Aspect | Typical IPv4 | Typical IPv6 | Risk When Examining Only IPv4 |
| --- | --- | --- | --- |
| Addressing | 32-bit, RFC 1918 private addresses | 128-bit, global, ULA, link-local, and other scopes | Incomplete inventory of actual host addresses |
| DNS | **A** records | **AAAA** records | Hostname may steer clients to an IPv6 endpoint |
| Routing | IPv4 routes | Independent IPv6 routes | A boundary may be routed differently |
| Neighbor discovery | ARP | Neighbor Discovery using ICMPv6 | Blocking ICMPv6 blindly breaks connectivity |
| Default router | DHCPv4 or static/other config | Commonly learned via Router Advertisement (RA) or static config | Checking only DHCP misses IPv6 routes |
| MTU discovery | IPv4 ICMP and PMTUD mechanisms | ICMPv6 Packet Too Big is essential for PMTUD | Blocking all ICMPv6 causes path failures |
| NAT | NAT44 widely used | End-to-end routing typically does not require NAT66 | Confusing NAT with firewalls and access control |
| Forwarding/protocol | IPv4 forwarding | IPv6 forwarding and extension headers | Devices may apply different policy/parsing |
| Service access | Listener on IPv4 | Listener on IPv6 or dual-stack socket | A port may be open on an unexpected family |
| Monitoring | IPv4 flows/logs, IPv4 allowlists | IPv6 flows/logs, full addresses and prefixes | SIEM has blind spots for IPv6 |

**There is no general conclusion that IPv6 is inherently less secure than IPv4.** Both require identity, least privilege, segmentation, firewalls, and telemetry. Problems arise when an organization implements only half of those requirements.

### 2.1. IPv6 Address Ranges to Recognize

| Range or Address | Meaning | Operational Note |
| --- | --- | --- |
| **::1/128** | Loopback | Not a target accessible from other hosts |
| **fe80::/10** | Link-local | Used on a single link; often requires an interface/zone ID when referenced |
| **fc00::/7** | Unique Local Address (ULA) | Not routed on the public Internet by design; still requires internal controls |
| **2000::/3** | Primary current global unicast space | Having a global address does not mean the Internet can connect directly |
| **ff00::/8** | Multicast | NDP and several protocols/services use multicast |
| **::/128** | Unspecified address | Not used as a normal destination address for hosts |
| **2001:db8::/32** | Documentation prefix | Used in examples, not real production addresses |
| **::ffff:0:0/96** | IPv4-mapped IPv6 form | Some APIs/sockets represent IPv4 this way; understand application semantics |

A single host can simultaneously hold **link-local**, **ULA**, **global IPv6**, and multiple temporary addresses. Link-local addresses cannot be routed like global addresses across the Internet, yet still warrant protection on the same segment due to risks involving NDP, RA, or link-layer access control.

### 2.2. Having a Global Address Does Not Mean Public Reachability

A host carrying a global unicast address can still be blocked from the Internet by a stateful firewall, security group, route, or policy. Conversely, a host without global IPv6 can still use ULA or link-local for internal communication. Avoid two wrong inferences:

- "A global IPv6 address is definitely exposed to the Internet."
- "No global IPv6 means the system needs no IPv6 policy."

Check **address + listener + route + policy + source vantage + connection outcome** before determining exposure scope.

## 3. Why Does IPv6 Appear Even When Operations Designed Only IPv4?

Many operating systems enable the IPv6 stack by default or support it without separate application configuration. Link-local addresses can be generated even when the organization has not allocated global IPv6. When a network advertises an IPv6 prefix or has matching routing, hosts can auto-configure additional addresses.

Common sources of IPv6 presence:

1. **ISP/CPE/router:** allocates an IPv6 prefix and sends Router Advertisements into a segment.
2. **Operating system:** includes IPv6 stack, link-local interfaces, temporary/privacy addresses, and IPv6 routes.
3. **DNS/CDN:** hostnames publish AAAA records; services expose both IPv4/IPv6 endpoints.
4. **Cloud:** subnets, NICs, load balancers, or services configured as dual-stack.
5. **Container/service mesh:** CNI or ingress controllers configured for IPv6/dual-stack.
6. **VPN:** tunnel carries only IPv4 while the client endpoint still has IPv6 over the local underlay network.
7. **Wi-Fi/BYOD:** a client receives IPv6 from a guest network or an unexpected RA.
8. **Transition technologies:** NAT64/DNS64 or tunneling/translation mechanisms can create IPv6 paths absent from IPv4 diagrams.

OS capability **does not prove IPv6 has a usable route**. Therefore inspection must record both addresses and routes/default gateways, rather than checking a single "IPv6 enabled" checkbox.

### 3.1. SLAAC, RA, and DHCPv6 Are Different

With **SLAAC**, a host learns prefix information from Router Advertisements and generates its own address per the active mechanism. RA can also advertise the default router and other parameters. **DHCPv6** can supply addresses or extra parameters, yet **is not the standard method for providing a default router the way DHCPv4 usually does**. DNS resolvers may be advertised via RDNSS in RA, DHCPv6, or platform-specific config.

**Common mistake:** seeing no DHCPv6 server and concluding "the network has no IPv6." Hosts can still have link-local addresses, receive RAs, form addresses, and route over IPv6. Inspect **RA, IPv6 routes, and DNS configuration sources** for a complete picture.

## 4. Trust Boundary Maps Must Represent Both IPv4 and IPv6

Consider a hypothetical environment:

~~~mermaid
flowchart LR
    G[GUEST / BYOD Wi-Fi] --> R[Access switch / VLAN]
    R --> F[Segmentation firewall]
    A[APP network] --> F
    F --> P[API gateway]
    P --> D[(Database)]
    V[Remote VPN client] --> F
    C[Cloud VPC / VNet] --> P
    T[SIEM / NDR / Flow logs] -. Monitors .-> F
    T -. Monitors .-> P
~~~

Such a diagram is incomplete if it labels only IPv4 CIDRs on links. For each arrow, you must know:

- Do source and destination have **IPv4, IPv6, both, or only one family**?
- Which prefix do addresses belong to: DHCP/SLAAC, ULA, or global IPv6?
- Which **A/AAAA** records does DNS return for the same service name in each zone?
- Does the IPv6 route pass through the **same firewall and same PEP** as the IPv4 route?
- Do ACLs, security groups, Kubernetes NetworkPolicies, and host firewalls apply to IPv6?
- Does the VPN carry IPv6 inside the tunnel or let IPv6 escape outside?
- Do proxies/WAFs/IDS/IPS/NDR actually inspect IPv6 traffic at the right points?
- If a failover path activates, does IPv6 traverse an equivalent policy?

### 4.1. Flow Matrix by Address Family

| Source | Destination | Business Requirement | Expected IPv4 | Expected IPv6 |
| --- | --- | --- | --- | --- |
| GUEST | Payment API | Must not call internal API | Deny | Deny |
| APP order-service | Payment API | Only authenticated service calls TCP/8443 | Conditional Allow | Conditional Allow if IPv6 is deployed |
| Other APP workload | Payment database | No direct access | Deny | Deny |
| VPN contractor | Management network | No admin rights | Deny | Deny |
| Authenticated VPN admin | Management API | Access via PAM/MFA and identity | Conditional Allow | Conditional Allow if path approved |
| Internet | Public HTTPS edge | Only published public listener | Allow TCP/443 | Allow TCP/443 if service is dual-stack |
| Internet | Direct application origin | Do not bypass edge | Deny | Deny |

**If a service does not intentionally support IPv6**, the requirement should state "no IPv6 path to destination" and **test that**, rather than leaving the IPv6 column blank. When supported, policies for both families must express the **same security intent**, though they may need separate syntax/objects.

### 4.2. Both Data Plane and Control Plane Must Be Considered

An IPv4 rule blocking packets to a database does not protect against an overly privileged cloud account modifying IPv6 security rules via API or enabling IPv6 on a load balancer. When modeling, include:

**Data plane:** source → route → firewall/security group → proxy/LB → backend.

**Control plane:** user or automation → IAM/API → modifying addresses, prefixes, RAs, routes, policies, DNS, and permissions.

The mistake is not merely missing an IPv6 rule; it is also failing to control **who is authorized to enable IPv6 or alter IPv6 paths**.

## 5. DNS AAAA and Client IPv4/IPv6 Selection

A hostname can simultaneously return A and AAAA records:

~~~text
api.example.test.  IN A     192.0.2.20
api.example.test.  IN AAAA  2001:db8:10:20::20
~~~

These are illustrative records using documentation names/addresses. Many modern clients implement address-selection algorithms or **Happy Eyeballs**-style mechanisms to reduce latency when one family performs poorly. **Do not assume applications always prefer IPv4, nor assert they always choose IPv6**; selection depends on OS, resolver, routing, policy, and connection results.

From a security standpoint:

1. The network team verifies TCP/443 only via the **A** address.
2. The service additionally publishes **AAAA** via edge or origin.
3. The client has a usable IPv6 route.
4. IPv6 traffic traverses a different rule or a backend lacking equivalent protection.
5. An unmodeled connectivity path emerges outside the original control matrix.

**An AAAA record does not by itself prove a vulnerability.** Verify routes, listeners, firewalls, TLS termination, and actual application behavior from the exact zone.

### 5.1. Split-Horizon and Load Balancing Multiply Paths

Enterprises may return different A/AAAA records across internal DNS, guest Wi-Fi, and the Internet. CDNs may rotate IPs by geography and service health. When assessing exposure:

- Record which DNS resolver was queried, timestamp, and both **A** and **AAAA** answers.
- Test the FQDN from **each network zone authorized for testing**.
- Map addresses to VIPs, reverse proxies, or direct origins.
- Do not automatically expand scanning scope to every CDN provider IP merely because a hostname points there.

### 5.2. Domains and URLs Do Not Replace IP Testing

A request by domain name can pick IPv4 or IPv6 depending on the client. To test a specific family, use explicit client flags or test directly against confirmed addresses. Note when testing HTTPS by IP: **SNI, hostname, and certificate validation** can alter outcomes; distinguish TLS/application errors from TCP reachability and never disable certificate verification just to make a test "pass."

## 6. Listeners and Host Firewalls: Same Port, Two Connection Surfaces

An application can listen on IPv4, IPv6, or both. Notation **0.0.0.0** usually indicates listening on host IPv4 addresses; **::** usually indicates listening on IPv6, and whether that socket also accepts IPv4-mapped connections **depends on the OS/`IPV6_V6ONLY` configuration**. Do not assume an IPv4-only config constrains IPv6.

| Illustrative Listener | Possible Meaning | What to Verify |
| --- | --- | --- |
| 127.0.0.1:8080 | Bound to IPv4 loopback | Cannot infer whether an IPv6 listener exists |
| 0.0.0.0:8080 | Bound to IPv4 addresses | Whether a separate IPv6 listener exists |
| [::1]:8080 | Bound to IPv6 loopback | Not a global IPv6 listener |
| [::]:8443 | Bound to wildcard IPv6 | Whether IPv4-mapped support is active, and host firewall rules |
| [2001:db8:10:20::20]:443 | Bound to specific global IPv6 address | Routes, zone, firewall, and application permissions |

For example, a server is protected by an IPv4 rule allowing TCP/443 only from the load balancer. Yet the service also has listener **[::]:443** and an IPv6 route from another zone. If the host firewall is configured only for the IPv4 family, those rules **do not automatically protect IPv6**.

**Do not disable the entire IPv6 OS stack as the first resort.** Some applications/infrastructure depend on IPv6 or dual-stack APIs; unplanned disabling can break DNS, clusters, VPNs, or operations. Prioritize inventory, listener restriction, routing, and controlled IPv6 policy enforcement.

## 7. Firewalls, ACLs, and Security Groups: Both Families Must Be Examined

The most common error is replicating a policy only in IPv4:

~~~text
Security design:
  GUEST -> APP: deny all except approved flows

Flawed actual configuration:
  IPv4 GUEST -> APP: deny
  IPv6 GUEST -> APP: missing equivalent rule or overly broad rule

Potential consequence:
  IPv4 test: denied
  IPv6 test: may be allowed via a different path/policy
~~~

This is a causal model, **not the default behavior of every firewall**. Some products block IPv6 by default, some separate IPv4/IPv6 policies, some engines apply dual-family objects uniformly, and exceptions vary by firmware version. Inspect the **effective ruleset** on the exact platform and verify with traffic from authorized zones.

### 7.1. Rule Syntax and Scope Differ by Platform

| Platform | What to Know |
| --- | --- |
| Linux nftables | Family **inet** can cover both IPv4/IPv6; **ip** covers IPv4 only, **ip6** covers IPv6 only |
| Linux iptables/ip6tables | Separate tables per address family; also depends on actual nft/legacy backend |
| Windows host firewall | Rules can scope addresses/protocols/profiles; verify IPv6 coverage and active profiles |
| Firewall appliance | IPv4/IPv6 rulebases, object types, implicit deny, and policy ordering vary by vendor |
| Cloud security group/NSG | IPv4/IPv6 CIDRs may be separate rules; review both ingress and egress |
| Network ACL | May be stateless, requiring both request and response directions, including IPv6 |
| Kubernetes/CNI | NetworkPolicy and IPv6/dual-stack support depend on CNI/version; test on live cluster |

**Do not blindly port an IPv4 rule to IPv6 and assume completion.** Prefixes, identity sources, routes, service objects, connection states, and log fields can differ. Nor should you add an **`::/0` allow** rule just to "enable IPv6": that is the entire IPv6 address space, equivalent in breadth to `0.0.0.0/0` in IPv4.

### 7.2. Abstract Dual-Family Policy Example

This data expresses intent, **not configuration for a specific appliance**:

~~~yaml
policy_id: guest-to-payment-boundary
owner: network-security
source_zone: GUEST
destination_service: payment-api
protocol: tcp
port: 8443
expected:
  ipv4: deny
  ipv6: deny
controls:
  - verify_ipv4_rule_and_route
  - verify_ipv6_rule_and_route
  - verify_host_firewall_for_both_families
  - verify_cloud_or_network_acl_if_present
evidence:
  - firewall_decision_log
  - endpoint_connection_test
  - policy_version
~~~

Using policy-as-code can help **catch omitted IPv6 branches**, provided the pipeline renders accurately to the vendor's engine and tests the **effective policy**, not merely YAML syntax.

### 7.3. Special Attention to CIDR-Based Rules

IPv6 commonly uses a `/64` prefix on a LAN or `/128` for a specific host address, though prefix lengths depend on design. **Do not treat every `/64` as a trusted group**, because it can contain many devices and numerous temporary addresses. A prefix-wide rule needs an owner, purpose, and blast-radius assessment.

## 8. ICMPv6, NDP, and Router Advertisements Cannot Be Treated Like ICMPv4

In IPv6, **ICMPv6 is an essential component of network operation**, not just ping packets. Core functions rely on ICMPv6:

| Message Type | Role | Risk of Blind Blocking |
| --- | --- | --- |
| Neighbor Solicitation/Advertisement (NS/NA) | Neighbor Discovery, resolving link-layer neighbors | Cannot resolve neighbors; loss of local connectivity |
| Router Solicitation/Advertisement (RS/RA) | Hosts discover routers/prefixes and certain configs | No default route/SLAAC when required |
| Packet Too Big | IPv6 Path MTU Discovery | Large transfers hang or fail in hard-to-diagnose ways |
| Destination Unreachable | Signals unreachable target/path | Confusing app errors, unnecessary retries |
| Time Exceeded | Hop limit exceeded or related conditions | Harder path diagnostics |
| Multicast Listener Discovery (MLD) | Joins/manages multicast groups | Can disrupt multicast and L2 infrastructure |
| Echo Request/Reply | Reachability diagnostics | Can be restricted per policy; does not represent all ICMPv6 |

**Blocking all ICMPv6 to "stay safe like blocking ping" is a mistake.** Policies must allow necessary message types at the proper scope while controlling sensitive ones, rather than a broad drop rule for all ICMPv6. Detailed rules must fit the platform, device role, and architecture.

### 8.1. Rogue RA and Access Network Boundaries

An unauthorized host emitting **Router Advertisements** can cause clients on the same segment to adopt wrong routing or DNS information (depending on mechanism), causing outages or redirecting traffic through unintended points. Mitigations may include:

- **RA Guard** on switches/access networks where supported and verified.
- Restricting which ports may transmit RAs and marking valid router uplinks.
- Using NAC/802.1X, port security, or appropriate IPv6 first-hop controls.
- Monitoring anomalous RAs/ND, prefixes, and unmanaged routers.
- Checking implementation against extension headers, fragmentation, and hardware limits; do not assume every RA Guard device provides equal coverage.

**RA Guard does not replace firewall segmentation or application authentication.** It addresses a local-link problem, whereas inter-zone access must still be enforced at the corresponding boundary.

### 8.2. Neighbor Discovery Is Not ARP

IPv6 uses ICMPv6-based NDP instead of ARP. Monitoring designs watching only ARP miss which devices are actively using IPv6 on a segment. Asset assessment must combine neighbor tables, switch/controller telemetry, inventory, DHCPv6/RA state, and endpoint logs; never treat a single temporary IPv6 address as a permanent user identifier.

## 9. Dual-Stack VPNs and Out-of-Tunnel IPv6 Path Risks

A VPN client may receive routes for internal IPv4 **without an equivalent IPv6 routing policy**. In that situation, the same endpoint might behave as:

~~~text
Client application
    |-- Internal IPv4 --> VPN tunnel --> Enterprise gateway --> Firewall
    |
    +-- IPv6 to AAAA service --> Local access network / ISP
                                 (may bypass enterprise gateway)
~~~

This is a **split-tunnel or unprotected-path scenario**, not an assertion that every IPv4-only VPN leaks IPv6. Impact depends on OS routing tables, endpoint firewall policy, DNS resolution, VPN client capabilities, and network management.

Mandatory questions:

1. Is the VPN **full tunnel** or **split tunnel** for IPv4, and for IPv6?
2. Does the client have an IPv6 default route or target route via an interface outside the VPN?
3. Does VPN-assigned DNS return AAAA records causing app traffic to pick IPv6?
4. Does the endpoint enforce policy blocking out-of-tunnel paths when enterprise requirements demand it?
5. Does the VPN gateway inspect and log inner IPv6 traffic?
6. Is access policy based on user/device identity or only post-NAT IP?
7. When the VPN disconnects, reconnects, or fails over, how does the IPv6 path behave?

### 9.1. Do Not Check Only "What Is My IPv4"

VPN testing must inspect **IPv4/IPv6 routes, DNS A/AAAA, egress paths, and designated business targets**. If policy requires all work traffic to pass through corporate controls, prove both address families traverse the enforcement point or are appropriately blocked.

Do not arbitrarily disable IPv6 on every laptop as a quick fix. That may be a temporary measure within a managed scope after compatibility testing, yet a durable design uses **explicit policy by user, device, destination, and path**, paired with periodic testing.

## 10. Wi-Fi, BYOD, and NAC: Same SSID Does Not Mean Same IPv6 Policy

In wireless networks, an SSID maps to a guest or corporate VLAN; **802.1X/RADIUS/NAC** verifies the device/user and assigns role groups. However:

- Clients can obtain IPv6 via RA even without DHCPv6.
- Hosts on the same Wi-Fi segment may communicate directly over IPv6 if **client isolation** or local ACLs are incomplete.
- An IPv4 firewall may block inter-VLAN traffic while IPv6 routes/ACLs differ.
- BYOD/IoT devices can hold multiple IPv6 addresses, including temporary addresses.
- Wi-Fi controllers may log IP/MAC/username inconsistently between IPv4 and IPv6.

Verification tests should include **guest client → guest peer**, **guest → corporate subnet**, **guest → management interface**, and **guest → DNS/VPN dependencies**, evaluating IPv4 and IPv6 wherever deployed. Blocking connections to an IPv4 address does not prove the same resource is unreachable via IPv6.

### 10.1. Attention to First-Hop Security

On supporting switches/controllers, evaluate RA Guard, DHCPv6 Guard, IPv6 source guard, or suitable neighbor-validation controls. Do not apply policies blindly on ports carrying legitimate IPv6 routers or infrastructure; blocking necessary RA/ND causes hard-to-diagnose outages.

## 11. Cloud and Hybrid Networks: IPv4 Configuration Does Not Protect IPv6

In the cloud, IPv6 can be enabled on **VPCs/VNets, subnets, network interfaces, virtual machines, load balancers, public endpoints, or managed services**. Many platforms configure IPv4 CIDRs and IPv6 CIDRs in security policies via distinct rules/objects. When migrating an application from IPv4-only to dual-stack, adding only IPv6 addresses and AAAA records leaves the **security implementation incomplete**.

### 11.1. Check at Least Four Layers

| Layer | Verification Question | Example Mistake |
| --- | --- | --- |
| **Addressing** | Which IPv6 prefixes are on NICs/subnets/VIPs, who owns them, are they public? | Assigning global IPv6 to an instance unintentionally |
| **Routing** | How do IPv6 route tables, gateways, peering, private links, and failover work? | An IPv6 path skipping the designed inspection point |
| **Enforcement** | Do security groups/NSGs, NACLs, cloud firewalls, and host firewalls have IPv6 policies? | Defining IPv4 deny/allow while IPv6 rules are missing or overly broad |
| **Exposure/identity** | How are DNS AAAA, load balancer listeners, origins, IAM, and service authz set? | Public VIP uses WAF while origin has a direct IPv6 path |

**IPv6 does not require NAT to reach the Internet.** However, **no NAT** does not mean open inbound by default: security groups, stateful firewalls, routes, and policies still govern reachability. Conversely, NAT44 alone was never sufficient proof of access control in IPv4.

### 11.2. Stateful Security Groups and Stateless Network ACLs

Depending on the provider, security groups generally define rules by address family and direction, whereas network ACLs can be **stateless**, requiring both request and response rules, including return ports when needed. Never copy one generic syntax across all clouds; verify the actual semantics of the exact platform.

Example requirement:

~~~text
Public edge:
  IPv4 internet -> edge TCP/443: allowed
  IPv6 internet -> edge TCP/443: allowed, if dual-stack approved

Application origin:
  IPv4 internet -> origin directly: denied
  IPv6 internet -> origin directly: denied

Gateway -> origin:
  IPv4 or IPv6: only approved sources/destinations and service identity
~~~

If a provider offers an **egress-only gateway for IPv6**, understand that it protects the **configured outbound path type** and does not automatically govern every connection across peering, private networking, VPNs, or other interfaces.

### 11.3. Managed Services and Provider Logs

Not all cloud services support IPv6 identically. An API gateway may be dual-stack while a backend or managed database supports only IPv4, with connections proxied or translated between components. Check:

- IPv6 feature support, versions, and deployment regions.
- DNS, listeners, routes, source-IP handling, and real client identity.
- Whether flow log format captures complete IPv6 source/destination, action, interface, and timestamp.
- IAM permissions for allocating IPv6 addresses/prefixes, editing routes, editing firewalls, and publishing AAAA records.
- Effects of autoscaling, load-balancer target rotation, and rollback when removing IPv6.

**Cloud audit logs** showing IPv6 assignment help investigate changes, yet do not replace network-path verification. A cloud **flow ACCEPT** log at one point also does not prove the application received or authorized the request.

## 12. Dual-Stack Containers, Kubernetes, and Service Meshes

In Kubernetes, applications can be exposed through **Pod IPs, Service ClusterIPs, Ingress/Gateway, NodePorts, or external load balancers**, with IPv6 behavior depending on cluster config, CNI, version, and cloud integration. Some layers may remain IPv4-only while others are dual-stack.

### 12.1. Easily Overlooked Points

| Object | What to Determine | Risk |
| --- | --- | --- |
| Pod | Has IPv4, IPv6, or both; how do sockets bind? | Service listens on IPv6 unintentionally |
| Service | ClusterIP/service address family and policies | New IPv6 path goes untested |
| Ingress/Gateway | Public/private listeners, TLS termination, IPv4/IPv6 | Path bypassing WAF or auth gateway |
| CNI | Enforces NetworkPolicy for IPv6, egress, and ingress? | Dual-stack rules take effect only partially |
| NetworkPolicy | Selectors, ipBlock, namespaces, and protected directions | Certain traffic not matched by policy |
| Sidecar/mesh | Does IPv6 traffic pass through proxies with identity and mTLS? | Mesh policy misses bypass paths |
| Node/host network | Node host firewall and IPv6 routes | Confusing pod restrictions with host restrictions |
| Egress gateway | Addresses/routes for external destinations | IPv6 goes direct while IPv4 is forced through proxy |

**Standard Kubernetes NetworkPolicy is not user-level API authorization**, and enforcement depends on the CNI. Notably, **ingress and egress are independent directions**: having an ingress deny policy does not block outbound IPv6. Multiple NetworkPolicies selecting the same pod can stack allow rules additively; never infer behavior from one YAML file—verify combined effective behavior.

### 12.2. Pre-Deployment Intent Illustration

Suppose `order-service` needs to call `payment-service` in the same cluster:

~~~yaml
control_intent:
  source_identity: order-service
  destination_identity: payment-service
  application_action: create-payment-intent
  transport:
    protocol: tcp
    port: 8443
  network_policy_expectation:
    ipv4: only-approved-workloads
    ipv6: only-approved-workloads-if-enabled
  service_authorization: require-verified-principal
  deny:
    - direct-database-access-from-order-service
    - unintended-external-origin-access
  validation:
    - ipv4-positive-and-negative
    - ipv6-positive-and-negative
    - failover-and-policy-readback
~~~

This is an **intent schema**, not a valid Kubernetes resource. In production, translate it into NetworkPolicy, CNI extensions, gateway/mesh authorization, and application policies tailored to the cluster. **mTLS alone does not specify which transactions a caller may modify**; workload identity and resource-level authorization remain distinct layers.

### 12.3. Dual-Stack Can Exist at the Edge Without Existing in the Backend

A public load balancer may accept IPv6 and connect to backends over IPv4. In that setup, backends might not have IPv6 listeners, yet you must still test **edge IPv6 policies, WAF, TLS, rate limiting, client-IP attribution, and logging**. Do not conclude a system has zero IPv6 exposure simply because pods or databases use IPv4.

## 13. IPv4/IPv6 Transition Mechanisms and Paths Invisible on Legacy Diagrams

A system need not carry traffic end-to-end from IPv6 client to IPv6 server. Transition, translation, and tunneling mechanisms bridge environments with differing address families:

| Mechanism | Conceptual Meaning | What to Verify |
| --- | --- | --- |
| **NAT64/DNS64** | IPv6-only clients reach IPv4 servers via address translation and DNS synthesis | Pre/post-translation policy, mapping logs, identity |
| **464XLAT** | Supports IPv4 apps on IPv6-only access networks using layered translation | Actual path, logging points, and endpoint visibility |
| **Dual-stack proxy/LB** | One family client-side, the other upstream | TCP/TLS termination and ACLs per hop |
| **Legacy IPv6-over-IPv4 tunnels** | IPv6 payload encapsulated across IPv4 infrastructure | Are tunnels permitted; do sensors inspect outer or inner traffic? |
| **Dual-stack site-to-site VPN** | One or both families traverse a managed tunnel | Inner/outer policies, routes, and logging |
| **IPv6-only/private cloud segment** | Internal services use IPv6 or translation to remaining systems | Policies aligned with identity and data paths |

For example, an external sensor outside a VPN seeing only outer IPv4 traffic likely cannot inspect encrypted inner IPv6 traffic. Conversely, a firewall controlling **outer tunnel endpoint** IPv4 addresses cannot see inner IPv6 sources/destinations unless an enforcement point exists where the tunnel terminates.

Some legacy automatic tunneling mechanisms may no longer be recommended or may be disabled in modern environments. **Do not assume they are active**, yet inventory what policy permits and what applications/OSes actually use.

### 13.1. IPv4-Mapped IPv6 Addresses Are Not a Separate Security Channel

Some APIs format IPv4 endpoints as **::ffff:192.0.2.10**. This affects how applications log, compare addresses, or enforce allowlists on dual-stack sockets. It **does not turn an IPv4 connection into an IPv6 path through a firewall**. When implementing application-level IP policies, normalize/parse addresses properly and test representations to avoid identity and rule-matching bugs.

### 13.2. TLS/QUIC and Extension Headers

For HTTPS, TLS encrypts application payloads over both IPv4 and IPv6; HTTP/3 typically uses QUIC/UDP. Appliances inspecting only TCP/443 on IPv4 may lack coverage for **UDP/443 and IPv6**. IPv6 extension headers and fragmentation also require packet-inspection engines that parse the protocol correctly; do not assume legacy IDS/IPS or older firewall versions handle them identically.

If an appliance claims IPv6 support, test on the **exact software version and features in use**, including logging, routing, failover, and performance—never trust a support checkbox alone.

## 14. Monitoring, IDS/IPS, and Network Forensics: IPv6 Blind Spots

When SOC dashboards/alerts cover only IPv4, IPv6 traffic can traverse the system without proper classification, correlation, or investigation. Risks include:

- Flow exporters configured only for IPv4 or sensors omitted from IPv6 paths.
- SIEM parsers failing on IPv6 literals, CIDRs, compressed forms, or IPv4-mapped IPv6.
- Correlation rules built on IPv4 regexes skipping IPv6 records.
- Asset inventory/DHCP tracking only IPv4; an endpoint with multiple temporary IPv6 addresses appears as many distinct hosts.
- IDS/IPS signatures or policies scoped differently by protocol/address family than expected.
- Firewall deny logs enabled only in the IPv4 rulebase.
- DNS visibility capturing only A records, ignoring AAAA and resolver context.
- VPN logging capturing only inner IPv4 tunnel traffic.
- NDR observing outer IPv4 tunnels while missing inner IPv6 traffic.

**Absence of IPv6 alerts does not justify concluding there is no IPv6 risk.** Verify whether telemetry sources see the flow and whether detection rules are designed to inspect it.

### 14.1. Recommended Fields in Network Telemetry

| Field | Role |
| --- | --- |
| event_time_utc / ingest_time_utc | Distinguish traffic time from pipeline latency |
| source_ip / destination_ip | Full IPv4 or IPv6 without truncating to IPv4 string formats |
| address_family | Distinguish family or derive from normalized data type |
| source_asset_id / workload_id | Correlate multiple addresses belonging to the same host/workload |
| source_port / destination_port / protocol | Identify 5-tuple and TCP/UDP |
| zone / interface / VRF / VPC / tenant | Tie source to trust boundary |
| action / policy_id / policy_version | Identify which point decided allow/deny |
| dns_query / dns_answer / resolver | Check A/AAAA correlation and service |
| nat_or_translation_context | Pre/post-address and port mapping for NAT64, proxy, or NAT |
| sensor_id / capture_scope | Know observation location and limitations |
| user / device / service_identity | Attribute via authentication, not IP address alone |

If the SIEM requires address normalization, use IP-aware types or libraries handling **IPv6 compression, canonicalization, CIDR/prefixes, and IPv4-mapped representations** correctly. Never split addresses on colons because IPv6 uses colons in its syntax.

### 14.2. Reconciling Logs from Independent Sources

~~~mermaid
flowchart LR
    H[Endpoint / Client] --> R[IPv4 + IPv6 route]
    R --> F[Firewall / Security group]
    F --> W[WAF / Gateway]
    W --> S[Application]
    D[DNS A / AAAA] -. Context .-> H
    E[EDR + Asset inventory] -. Identity .-> H
    F -. Flow + decision log .-> SIEM[SIEM / Forensics]
    W -. HTTP + TLS / request ID .-> SIEM
    S -. App authz/audit .-> SIEM
    E -. Endpoint process .-> SIEM
    D -. Resolver events .-> SIEM
~~~

Correlate **firewall sessions/flows, DNS AAAA, host listeners, EDR, and application access logs** to distinguish whether IPv6 merely exists, attempted a connection, bypassed a control, reached the backend, or was processed by the application. Two dashboards querying the same flow source do not constitute two independent pieces of evidence.

### 14.3. Temporary IPv6 Addresses and Asset Attribution

A client may rotate source IPv6 addresses over time due to privacy addressing or management policies. Grouping solely by source IPv6 without timestamps, endpoint IDs, and connection context can miscount hosts or misattribute users. Attribution evidence can include:

- Endpoint/EDR device ID and timestamp.
- NAC/RADIUS/802.1X association or VPN session identity.
- Prefix/interface/neighbor mapping history from network devices.
- DHCPv6 leases if the network actually uses DHCPv6.
- Cloud instance/pod UID and audit history.

**Neither MAC nor IPv6 address alone guarantees actor identity**; rely on identity sources with appropriate assurance.

## 15. Read-Only IPv6 Inventory Commands

The commands below are for **observation on systems where you hold administrative/testing authorization**, not bulk scanning or altering configuration. Addresses/domains in examples are placeholders; replace them with lab assets or approved targets.

### 15.1. Linux: Addresses, Routes, and Listeners

~~~bash
# List IPv6 addresses on interfaces.
ip -6 addr show

# View IPv6 routing table, including default route if present.
ip -6 route show

# Check expected route to an authorized IPv6 test destination.
ip -6 route get 2001:db8:10:20::20

# View listening TCP/UDP sockets; check for ::, ::1, or specific IPv6 binds.
ss -lntup

# View current neighbor entries on the link.
ip -6 neigh show
~~~

**How to read:** having an **fe80::** address does not prove the host has an IPv6 route to the Internet. An IPv6 default route indicates a candidate path, yet does not prove the firewall allows requests. Listener **[::]:443** must be checked alongside OS socket semantics and host firewall rules; do not conclude every external client can reach it.

### 15.2. Linux: Host Firewall and DNS

~~~bash
# Read current nftables ruleset without altering rules.
sudo nft -a list ruleset

# Systems using ip6tables can inspect IPv6 rules separately:
sudo ip6tables -S

# Check DNS A and AAAA from configured resolvers:
dig api.example.test A
dig api.example.test AAAA
~~~

**ip6tables** may be absent or fail to reflect the entire firewall when the host uses nftables, firewalld, cloud security groups, or another engine. Identify the **actual platform** and compare effective rules for IPv4/IPv6. **api.example.test** is illustrative only and is not expected to resolve live records.

For nftables, the **inet** family can filter both families; do not report "missing IPv6 firewall" merely because no **ip6** chain exists when a valid **inet** policy covers it. Conversely, an **ip** family chain applies only to IPv4; an equivalent policy for IPv6 must exist where appropriate.

### 15.3. Windows: Verifying Local IPv6 Configuration

~~~powershell
# List IPv6 addresses and routes by address family.
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6

# View IPv6 DNS resolver config if present.
Get-DnsClientServerAddress -AddressFamily IPv6

# View active TCP listeners.
Get-NetTCPConnection -State Listen

# Check DNS resolution for both record types.
Resolve-DnsName api.example.test -Type A
Resolve-DnsName api.example.test -Type AAAA
~~~

Having no dedicated IPv6 DNS server in output **does not prove clients will not query AAAA**: DNS queries can travel to a resolver over IPv4 and return AAAA records. Separate **DNS transport protocol** from **queried record type**.

### 15.4. Testing Connectivity Paths Within Approved Scope

On a Linux host with appropriate routes and authorization:

~~~bash
# Time-bounded HTTPS check to an approved FQDN;
# forces client to use the specified address family.
curl -4 --connect-timeout 3 --max-time 8 -I https://api.example.test/
curl -6 --connect-timeout 3 --max-time 8 -I https://api.example.test/

# Inspect IPv6 path to an authorized target (in lab):
traceroute -6 -n 2001:db8:10:20::20
~~~

Commands are **syntax examples**, with no live targets to run from this lesson. Execute within approved Rules of Engagement, with attempt limits and monitoring. If **curl -6** fails, distinguish missing AAAA, no route, firewall deny, TCP timeout, TLS certificate failure, or HTTP error; do not lump them all under "IPv6 safely blocked."

On Windows, test TCP to an authorized IPv6 literal:

~~~powershell
Test-NetConnection -ComputerName "2001:db8:10:20::20" -Port 443
~~~

Results verify TCP status only from **the testing host** at that moment; they do not prove policy for every zone, every port, or UDP/QUIC flows. When testing link-local, tools and OSes may require a **scope/interface ID**, and that path applies only on the local link.

### 15.5. Do Not Use Address Count as Proof of Exposure

A machine with many global IPv6 addresses does not necessarily expose many services. One application with a wildcard listener and multiple routes/policies can create multiple paths to it. Inventories must combine **assets, listeners, service identity, routes, firewalls, and application permissions**, not merely count addresses.

## 16. Designing Dual-Family Tests with Provable Results

Before testing, establish **Rules of Engagement**: owner, addresses/zones, protocols/ports, timeframe, methodology, rate, logging, stop conditions, and impact handling. Start with read-only configuration checks and connection tests to **the exact designated endpoints**. Never scan an entire IPv6 prefix or target third parties merely to test a path.

### 16.1. Minimum Test Matrix

| Code | Source | Destination | Family | Expected | Evidence to Collect |
| --- | --- | --- | --- | --- | --- |
| T01 | GUEST | APP API TCP/8443 | IPv4 | Deny | Client result + firewall deny |
| T02 | GUEST | APP API TCP/8443 | IPv6 | Deny | Client result + IPv6 policy/flow |
| T03 | Permitted APP service | Payment API | IPv4 | Allow | TCP/TLS + app access log |
| T04 | Permitted APP service | Payment API | IPv6 | Allow if designed | Same path + policy + identity |
| T05 | Other APP service | Payment DB | IPv4 | Deny | Firewall/DB audit |
| T06 | Other APP service | Payment DB | IPv6 | Deny | IPv6 deny + endpoint result |
| T07 | VPN contractor | Management port | IPv4 | Deny | VPN/auth/firewall |
| T08 | VPN contractor | Management port | IPv6 | Deny or no route per design | VPN client route + logs |
| T09 | Internet | Public HTTPS edge | IPv4 | Allow | WAF/gateway/access log |
| T10 | Internet | Public HTTPS edge | IPv6 | Allow if published | TLS/gateway/firewall IPv6 log |
| T11 | Internet | Direct origin | IPv4 | Deny | Origin/edge policy |
| T12 | Internet | Direct origin | IPv6 | Deny | Origin address/route + firewall deny |
| T13 | Internal test host | DNS resolver | IPv4 | Per ACL | DNS response + logs |
| T14 | Internal test host | DNS resolver | IPv6 | Per ACL | DNS response + IPv6 logs |

If the environment **does not use IPv6** for a flow, do not leave the expected state blank. State clearly "no IPv6 path permitted to target asset" and use controlled testing/config analysis to prove it.

### 16.2. Statuses to Distinguish in Reports

| Observation | What Can Be Stated | What Should Not Be Claimed |
| --- | --- | --- |
| No AAAA found | Queried resolver/view returned no AAAA at that time | Asset has no IPv6 or cannot be reached directly |
| No default IPv6 route | Host currently lacks an IPv6 default route in checked table | No link-local/ULA IPv6 traffic is possible |
| TCP timeout | No successful connection in test window | A specific firewall definitely denied it |
| TCP connection succeeded | Target port reachable from tested source | Service authenticated/authorized the request |
| Firewall IPv6 deny log | Device enforced deny on the logged flow | Every other path is also blocked |
| WAF access log | Request traversed WAF at that time | All requests to origin go through WAF |
| No NDR alert | No corresponding alert in inspected source | No traffic or no security issue occurred |
| IPv6 matches IPv4 policy | Selected tests met expectations within that scope | Entire dual-stack deployment is secure |

### 16.3. Test Quality Assurance

- Verify **source interface, zone, VPN state, and actual routes** before testing.
- Record exact **IPv4/IPv6 literals**, FQDN, DNS answers, and UTC timestamps.
- Do not change DNS, ACLs, VPN, and application listeners simultaneously and infer causation from one test.
- Run both **positive tests** (valid flows) and **negative tests** (flows that must be blocked).
- Compare logs at the **exact enforcement point** with application logs; confirm sensors see both directions.
- When testing IPv6, account for ICMPv6 PMTUD/ND to avoid false conclusions from broken network plumbing.
- For asymmetric paths, failover, and cloud dual-stack, test from additional key sources per RoE.

## 17. Case Study: Guest Network Blocked on IPv4 Yet Permitted on IPv6

### 17.1. Context

A company operates a **GUEST** network, an **APP** zone, an API gateway, and a segmentation firewall. Business policy specifies guest devices **must not call internal admin APIs** on TCP/8443. The network team configured firewall policies blocking IPv4 from GUEST to APP and verified with TCP tests.

During an IPv6 pilot rollout, routers advertised an IPv6 prefix to GUEST, the application had an IPv6 listener, and internal DNS returned AAAA for the same hostname. Boundary policies for IPv6 had not received an equivalent review.

~~~text
GUEST client
  |-- IPv4: 10.50.0.20 --> FW IPv4 deny --> APP API 10.20.0.10:8443
  |
  +-- IPv6: 2001:db8:50::20 --> Different FW IPv6 policy --> APP API
                                           2001:db8:20::10:8443

Business expectation: deny both families from GUEST.
Hypothetical result: IPv4 blocked; IPv6 TCP connection succeeded.
~~~

This is a **hypothetical educational scenario**, not a description of a real organization. IPv6 did not bypass the firewall by magic; the connection succeeded because **the IPv6 path and effective policy permitted it**.

### 17.2. Illustrative Investigation Timeline

| UTC | Source | Evidence | Interpretation |
| --- | --- | --- | --- |
| 09:00 | Change record | Router/segment had IPv6 and RA enabled during maintenance | Change occurred affecting IPv6 path |
| 09:05 | Endpoint inventory | GUEST client has IPv6 prefix and route to APP | IPv6 path may exist |
| 09:06 | DNS resolver | Hostname returns both A and AAAA | Client may select IPv6 |
| 09:07 | Firewall policy | IPv4 GUEST→APP deny; no equivalent IPv6 rule | Policy gap to confirm |
| 09:08 | Client test | IPv4 TCP/8443 fails, IPv6 TCP/8443 succeeds | Reachability discrepancy observed |
| 09:08 | Firewall/flow logs | IPv6 flow crossed boundary with action allow | Enforcement point located |
| 09:09 | API gateway log | Received test connection/request with marker | Confirms reachability to app layer if logs match |

These timestamps illustrate **how to link evidence**, not real captured logs. Even if TCP succeeds while the app rejects with HTTP 403, that still represents **unintended network reachability** despite app-layer authorization stopping the action.

### 17.3. Identifying Root Cause

Investigators should not write "IPv6 is insecure" or "firewall was bypassed" without verification. An evidence-backed conclusion:

> **Root cause:** the GUEST→APP segmentation requirement was implemented and tested in IPv4 but not equivalently enforced on IPv6. After the router advertised RA, DNS returned AAAA, and the API listener supported IPv6, an uncontrolled IPv6 policy path allowed connections from GUEST to APP. Tests from GUEST, firewall session logs, and API gateway logs confirmed this path during the tested window.

Investigate further whether access reached sensitive resources or was blocked by application authentication/authorization; never assume data was exfiltrated merely because a TCP connection succeeded.

### 17.4. Non-Disruptive Remediation

1. **Preserve** IPv4/IPv6 configs, logs, DNS answers, routes, and change timestamps.
2. Confirm flow owner, boundary, and rule **deny GUEST→APP in both families**.
3. Check legitimate IPv6 dependencies: RA, ND, DNS, VPN, monitoring, and approved internal traffic.
4. Author policy changes in staging using native firewall/ACL/host policy suited to the platform.
5. Test that both GUEST IPv4/IPv6 are denied and valid APP/service flows remain accessible.
6. Deploy in a monitored change window with pre-change config snapshot and rollback.
7. Read back effective policy, verify flow logs, API health, and DNS post-change.
8. Add IPv6 checks to CI/policy-as-code and upcoming dual-stack deployments.

**Do not block all ICMPv6 or bulk-delete AAAA records** as a default fix. Such actions can break legitimate IPv6 and mask the real cause, which is a missing boundary policy.

### 17.5. Properly Scoped Reporting

After remediation, state: "Across approved test paths, GUEST→APP TCP/8443 connections are blocked on both IPv4 and IPv6; legitimate flows and dependent services were confirmed operational." **Do not** report "the entire IPv6 environment is secure" when other subnets, apps, cloud endpoints, or failure paths remain untested.

## 18. Playbook for Fixing IPv4-Only Protection Mistakes

### Phase 1 — Discovery

1. Inventory devices/zones and support modes: **IPv4-only, IPv6-only, dual-stack**.
2. Collect addresses, prefixes, RAs, default routes, DNS A/AAAA, and listeners.
3. Map paths through firewalls, routers, VPNs, LBs, cloud gateways, and CNI/mesh.
4. Identify gaps lacking owners, IPv6 policies, or telemetry.

### Phase 2 — Define Equivalent Requirements

For each flow, state clearly **who → which resource → protocol/port → privileges and purpose**. Then map those to IPv4 and IPv6 requirements. Identity-based rules still require proper network reachability; never replace application authorization with source addresses.

### Phase 3 — Risk-Based Prioritization

| Priority | Target | Rationale |
| --- | --- | --- |
| High | Management plane, VPN, payment/data stores, public origins | High privilege or sensitive data |
| High | Internet-facing AAAA/IPv6 VIPs and direct-to-origin paths | Can expose services outside edge controls |
| High | Guest/BYOD/contractor → corporate segments | Boundary between low-trust zones and critical assets |
| Medium | Internal east-west, cloud workload egress, service mesh | Risk of lateral movement and bypass |
| Contextual | Link-local, RA/ND on access networks | Needs first-hop security and availability |
| Scheduled | Labs, legacy systems, or inactive IPv6 networks | Still need inventory and restrictions before enabling |

### Phase 4 — Design Safe Changes

- Use vendor-supported configuration; avoid custom packet filters where firewalls/CNIs provide native support.
- Preserve **essential ICMPv6**, first-hop policies, and dependencies.
- Govern permissions to modify routes/prefixes/DNS/ACLs via appropriate IAM/PAM.
- Set guardrails for **`::/0`**, broad source/destination prefixes, or rules without expiration.
- Verify corresponding IPv6 flows have logging and SIEM correlation.
- Prepare backups, recovery points, health checks, change approval, and rollback.

### Phase 5 — Deployment and Acceptance

~~~mermaid
flowchart TD
    A[Inventory + DNS A/AAAA + routes] --> B[Dual-family trust boundary matrix]
    B --> C[Review policies and ICMPv6 dependencies]
    C --> D[Lab / staging / canary]
    D --> E{Positive and negative tests pass?}
    E -->|No| F[Fix policy and analyze failures]
    F --> D
    E -->|Yes| G[Change approval + phased zone rollout]
    G --> H[Read back effective config + flow/health logs]
    H --> I{Any impact or bypass?}
    I -->|Yes| J[Stop / rollback / investigate]
    I -->|No| K[Close change, save evidence, monitor drift]
~~~

**Disabling IPv6 completely** should only be an explicit architectural decision after inventorying dependencies and assessing impact; never treat it as the default fix for every organization. If an environment is intentionally IPv4-only, ensure **IPv6 has no unintended permitted paths**, without breaking required OS/service components.

## 19. Misconceptions and Mistakes to Avoid

| Misconception | Why Incorrect | Right Practice |
| --- | --- | --- |
| "IPv4 firewall blocks it, so IPv6 blocks it too." | Both families can have different policies/routing | Read effective rules and test IPv4/IPv6 |
| "No DHCPv6 means no IPv6." | SLAAC and RA can still assign routes/addresses | Check RA, addresses, routes, and DNS |
| "Global IPv6 means Internet can definitely connect." | Reachability depends on routing, firewall, listener | Test by source vantage and policy |
| "Only link-local needs no protection." | Same LAN still carries RA/ND and internal-service risks | First-hop security and inventory |
| "IPv6 has no NAT so it has no firewall." | NAT and stateful filtering are separate functions | Enforce firewalls/ACLs independently of NAT |
| "Block all ICMPv6 to harden." | Breaks ND, RA/PMTUD, and essential flows | Permit required types in appropriate scope |
| "DNS queries go over IPv4 so there is no AAAA." | DNS transport and record type are distinct | Query A/AAAA and inspect routes |
| "Tested hostname, no need to test both families." | Clients can choose different families per environment | Force/record IPv4 and IPv6 explicitly in tests |
| "IPv4 full-tunnel VPN protects all traffic." | IPv6 can follow a separate route | Verify both IPv4/IPv6 paths, DNS, and endpoint policy |
| "WAF protects public IPv4 so IPv6 origin is safe." | Origin may have a direct IPv6 path | Test direct-origin deny and edge IPv6 |
| "An IPv4 security group rule covers `::/0`." | CIDRs and address families are separate | Review IPv6 ingress/egress independently |
| "Having NetworkPolicy means dual-stack Kubernetes is safe." | CNI, selectors, and direction require verification | Test effective policy per family |
| "No alerts means no IPv6 attacks." | Sensors/parsers/pipelines may lack IPv6 | Verify coverage and raw flows |
| "Each IPv6 source address is one host." | One host can have many temporary addresses | Correlate to asset/identity over time |
| "IPv4-mapped IPv6 is always a bypass tunnel." | Often just socket API representation | Understand API mechanics and normalize addresses |
| "No AAAA in one DNS view is enough." | Split DNS, direct IPs, or cloud VIPs may exist | Check multiple zones and inventory |
| "Just disable IPv6 on every host to fix." | Can break dependencies and hide policy gaps | Design by boundaries with rollback |
| "One timed-out IPv6 probe means safe." | Could be DNS/route/TLS/transient error | Correlate client, FW, app logs, and telemetry |

## 20. IPv6 Verification Checklist Before Declaring the Network Protected

- [ ] Defined trust boundaries and business requirements for both **IPv4 and IPv6**.
- [ ] Inventoried assets, addresses, prefixes, IPv6-only/IPv4-only/dual-stack modes, and owners.
- [ ] Recorded link-local, ULA, global IPv6, and temporary addresses as needed.
- [ ] Checked IPv6 default routes, inter-zone routes, and failover paths.
- [ ] Verified DNS **A/AAAA**, split-horizon, resolvers, and actual target IPs.
- [ ] Checked application listeners, wildcard sockets, and host firewalls for both families.
- [ ] Audited IPv6 firewalls, ACLs, security groups/NSGs, NACLs, and cloud firewalls.
- [ ] Confirmed no overly broad **`::/0`** rules or ownerless exceptions outside approved intent.
- [ ] Tested guest/BYOD/contractor → management/APP/DATA across both families.
- [ ] Evaluated VPN split/full tunnel and out-of-tunnel endpoint IPv6 egress.
- [ ] Identified RA/SLAAC/DHCPv6/NDP, first-hop policies, and legitimate RA sources.
- [ ] Did not block all ICMPv6; ND/RA/Packet Too Big and dependencies operate properly.
- [ ] Checked IPv6 on Wi-Fi controllers, NAC, and client isolation if in scope.
- [ ] Audited cloud NICs, subnets, LBs, public origins, IAM, and IPv6 routes.
- [ ] Verified Kubernetes CNI/NetworkPolicy, Services, ingress, egress, and dual-stack mesh.
- [ ] Inventoried NAT64/DNS64, proxies, translations, and tunnels that alter paths.
- [ ] Confirmed NDR/IDS/IPS/firewall flows/SIEM genuinely ingest and parse IPv6.
- [ ] SIEM and inventory normalize addresses properly without splitting temporary IPv6 addresses into separate users.
- [ ] Positive and negative tests exist per critical boundary for both families, or IPv6 non-support is proven.
- [ ] Tests are authorized, with source zones, UTC timestamps, rate limits, and stop conditions.
- [ ] Backups, owners, change approval, canary, rollback, and post-change monitoring are in place.
- [ ] Report clearly states tested paths, untested paths, evidence sources, and conclusion scope.

**Conclusion:** The mistake of "overlooking IPv6 while protecting only IPv4" lies not in the IPv6 protocol itself, but in **designing, enforcing, and monitoring security controls for only one address family**. A secure network architecture must account for addressing, DNS, routing, identity, firewalls, VPNs, ICMPv6/NDP, cloud, and application paths across both families. When security requirements are written by trust boundary and accepted through controlled IPv4/IPv6 testing, an organization can support dual-stack without leaving overlooked access paths.
