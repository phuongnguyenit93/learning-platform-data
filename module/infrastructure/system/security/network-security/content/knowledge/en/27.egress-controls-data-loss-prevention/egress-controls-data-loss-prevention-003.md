# Centralized Egress Firewalls and Proxies

## Learning objectives

After this lesson, you can:

1. Explain **egress traffic**, **default deny**, **egress firewall**, **forward proxy**, **secure web gateway (SWG)**, **NAT gateway**, **DNS security**, **DLP**, and the effective boundary of each layer.
2. Trace flows from endpoints, servers, containers/pods, or cloud workloads to the Internet/SaaS, identifying points where **L3/L4 and L7** policies can be enforced.
3. Distinguish **explicit forward proxy, transparent/intercept proxy, egress gateway**, reverse proxy, and application-aware cloud firewall; understand HTTP `CONNECT` and TLS limitations.
4. Design a **source — destination — service — purpose — protocol — identity — action** matrix under **least privilege**, while preserving essential outbound paths such as DNS, identity, certificates, updates, and telemetry.
5. Assess policy bypass risks via **IPv6, UDP/QUIC, DoH/DoT, DNS rebinding, shared IP/CDN, direct IP, VPN/split tunnel, alternate routes, and cloud NAT**.
6. Combine firewalls/proxies with **classification, DLP, CASB/SSE, endpoint controls, applications, and IAM**, recognizing visibility limits on encrypted content.
7. Design **HA, capacity, fail behavior, privacy, logging/auditing, time-bound exceptions, and incident response**, avoiding turning a centralized proxy into a single point of failure.
8. Apply sample policies, simulate decisions using **offline Python**, construct allow/deny tests, and interpret **PASS, BLOCK, WARN, INCONCLUSIVE** results based on enforcement evidence.

## 1. The problem: applications are allowed network access, yet must not send data arbitrarily

Suppose an organization has:

- Employee laptops accessing SaaS over HTTPS.
- Order-processing APIs on Kubernetes needing to call a payment gateway and secrets vault.
- Database servers needing only to back up to an approved system.
- CI/CD tools needing to pull packages from trusted repositories.
- Administrative devices needing to call IdP, MDM, EDR, and management APIs.

An overly broad egress configuration, such as allowing every workload to connect to `0.0.0.0/0` and `::/0` on TCP/443, may make applications run conveniently. However, **TCP/443 does not mean the destination is trusted, the content is safe, or the behavior is legitimate**. If a process is compromised, it can send secrets, documents, or customer records to an unapproved HTTPS destination.

Conversely, setting a policy to "ban all outbound connections" without analyzing dependencies will cause:

- DNS and service discovery to stop working.
- OIDC/JWKS/token refreshes to fail.
- Applications to miss certificate trust updates or fail to reach required issuance services.
- Container images and OS/EDR updates to fail to download.
- Legitimate backups, email, monitoring, and webhooks to be disrupted.
- An overloaded egress proxy to become a single point of failure.

**Centralized egress firewalls and proxies** must simultaneously answer two questions:

1. **Which flows are allowed outward and why?** — decided by source, destination, protocol, identity, data, and resource policy.
2. **Where is the enforcement point that cannot easily be bypassed?** — topology, routes, firewalls, proxies, endpoint/cluster agents, and verification through real testing.

In the `SECURITY_NETWORK_SECURITY` module, this topic belongs to the **Egress Controls and Data Loss Prevention** chapter. This lesson connects segmentation, firewalls, VPNs, DNS, TLS, IDS/IPS, cloud security, and threat modeling to design minimal yet sufficient outbound paths for business operations.

> **Principle:** **NAT only changes addresses, a proxy is not automatically DLP, a port-only firewall does not understand data; HTTPS is transport encryption, not a certificate of safe operation.** Mechanisms must be combined with resource-level policies and enforcement evidence.

### 1.1. "Egress control" is not a single product

An architecture may use:

- Host firewalls or network firewalls to block unauthorized IP/port paths.
- Approved DNS resolvers to control name resolution and assist detection.
- Forward proxies/SWGs to enforce domain, URL, user/workload, and content rules where capable.
- Egress gateways for container, mesh, or VPC/VNet traffic.
- Application allowlists or cloud IAM for sensitive APIs.
- DLP at endpoints, proxies, SaaS, or applications to protect data.
- SIEM/NDR/flow logs to monitor drift and non-proxied paths.

No single layer independently proves **"no data exfiltration"**; actual paths and data must be analyzed.

## 2. Distinguishing foundational terms

| Term | Primary function | Cannot be inferred |
|---|---|---|
| **Ingress** | Traffic entering a network, host, workload, or application | That egress is also controlled |
| **Egress** | Traffic leaving a trust zone/endpoint/workload | That external targets are always malicious |
| **Egress firewall** | Allow/deny based on network attributes; may add app identity/L7 per product | Ability to read all HTTPS content |
| **Stateful filtering** | Tracks flows/sessions to handle responses by state | User/app business authorization |
| **NAT / SNAT / MASQUERADE** | Translates source address/port, often so private workloads can exit | Automatic destination restriction or exfil prevention |
| **NAT gateway** | Translates addresses and manages outbound traffic per cloud/on-prem config | Automatic filtering by FQDN, content, or identity |
| **Explicit forward proxy** | Client knows the proxy and sends requests to it to reach targets | That every client is forced to use it if direct paths remain open |
| **Transparent/intercept proxy** | Intermediary redirecting/intercepting traffic without explicit client proxy config | Guaranteed understanding of TLS or every protocol |
| **Secure Web Gateway (SWG)** | Controls web egress by user/domain/category/risk; features vary by product | Control over all non-web protocols |
| **CASB/SSE** | Controls access, configuration, or activity on cloud/SaaS services per deployment mode | Visibility into content on unintegrated apps |
| **DLP** | Detects/restricts policy-governed data in motion or in use | Exact detection of every secret or zero false positives |
| **Proxy authentication** | Binds requests to verified user/service identities | That the identity is allowed to send any data |
| **Service mesh egress gateway** | Controlled exit point for in-mesh traffic per config | Automatic capture of all hostNetwork/sidecar-bypass traffic |
| **DNS firewall/policy** | Controls domain name resolution per policy | Blocking all direct-IP or alternate DNS paths |
| **TLS inspection** | Controlled decryption/inspection of selected flows at a trusted proxy | Feasibility or privacy appropriateness for all traffic |
| **Default deny** | Denies when no matching allow rule exists | That all data paths enforce the same policy |

### 2.1. Which boundary defines egress?

A packet can be:

- **Pod egress** yet node ingress.
- **VPC egress** yet partner ingress over private peering.
- **Laptop egress** over local Wi-Fi during VPN split tunneling.
- **Application egress** through a forward proxy, though the proxy initiates an independent egress connection.
- **Intra-subnet traffic** that still leaves a **sensitivity zone**.

Therefore, do not equate "egress" with "going to the Internet." Policies must state **source trust zone and destination trust zone**. For sensitive data, private cross-account links can matter just as much as the public Internet.

## 3. Multi-layer architecture: where do centralized firewalls and proxies sit?

### 3.1. Logical diagram

```mermaid
flowchart LR
    E["Employee endpoint"] --> H["Endpoint / access policy"]
    W["Server / VM"] --> F["Egress network firewall"]
    K["Kubernetes workloads"] --> F
    H --> F
    F --> P["Forward proxy / SWG"]
    P --> D["Policy / DLP / identity"]
    P --> N["Controlled Internet / SaaS"]
    F --> A["Approved direct non-web services"]
    F -. "Default deny" .-> X["Unapproved destinations"]
    DNS["Approved resolver / DNS policy"] --> F
    P --> L["Audit / SIEM"]
    F --> L
```

The diagram shows **intent**: web flows requiring a proxy go through the proxy; other legitimate protocols follow dedicated rules; there is no arbitrary direct default path.

In real environments, routing and NAT may differ:

- Endpoints have explicit proxy PAC/MDM policies and connect directly to the proxy.
- Firewalls allow clients to connect only to the **proxy listener** and approved non-web destinations.
- The proxy opens new sessions to SaaS/Internet via egress WAN/NAT.
- Servers in a private subnet lack a direct Internet gateway.
- Kubernetes traffic may traverse CNI/egress gateways, mesh proxies, cloud NAT, and SGs.
- Cloud firewalls may combine stateful L3/L4 with domain/application policies depending on vendor capabilities.

### 3.2. Separating three planes

| Plane | Components | Question |
|---|---|---|
| **Control plane** | Policy store, IAM, governance, change approvals | Who configures allow/deny and exceptions? |
| **Decision plane** | Policy evaluator, reputation/threat intel, DLP rules, identity mapping | Does this request meet conditions? |
| **Data/enforcement plane** | Host/cloud firewall, proxy, gateway, agent | Is real traffic allowed/denied/inspected per the decision? |

A policy file `deny *.example` is insufficient if the gateway **does not apply the rules**, old connectors have not received policy, or clients still have routes bypassing the PEP. Inspect **effective paths and outcomes**.

## 4. Inventorying flows before enabling default deny

### 4.1. Egress sources

- User workstations, laptops (managed/BYOD), mobile devices, VDI.
- Database/application VMs; frontend, backend, and management subnets.
- Containers, Pods, namespaces, build jobs, and CI runners.
- Cloud workloads (VMs, serverless, managed services per product).
- Monitoring collectors, authorized security scanners, backup agents.
- DNS forwarders, NTP, CA/OCSP/CRL services, artifact registries.
- Partner VPNs, private links, cross-VPC/VNet traffic.
- Legacy/OT/IoT devices using dedicated brokers/proxies.

### 4.2. Sample flow matrix

| ID | Source | Destination | Protocol | Purpose | Illustrative policy |
|---|---|---|---|---|---|
| F01 | Employee managed browsers | Approved SaaS tenant | HTTPS/TCP 443 | Work | ALLOW via authenticated SWG |
| F02 | Employee guest/BYOD | Admin console | HTTPS | Administration | DENY |
| F03 | API workloads | Payment partner endpoint | HTTPS/TCP 443 | Payments | ALLOW exact FQDN/API identity |
| F04 | API workloads | Arbitrary Internet | TCP/443 | No use case | DENY |
| F05 | API workloads | Approved DNS resolver | UDP/TCP 53 | Resolution | ALLOW |
| F06 | API workloads | Unknown DNS resolver | UDP/TCP 53 | Bypass | DENY |
| F07 | API workloads | Cloud secrets API | HTTPS/TCP 443 | Configuration | ALLOW via private/service endpoint |
| F08 | CI runner | Artifact registry | HTTPS/TCP 443 | Build | ALLOW scoped registry |
| F09 | Database | Approved backup target | Service-dependent | Backup | ALLOW by identity |
| F10 | Database | Public file-sharing site | HTTPS | No business need | DENY |
| F11 | EDR agents | Vendor EDR endpoints | HTTPS and published protocols | Sensors/updates | ALLOW with owner |
| F12 | Monitoring collector | SIEM/log endpoint | HTTPS/TCP 443 | Telemetry | ALLOW |
| F13 | Any untrusted workload | Metadata/control service | Link-local/private | No business need | DENY per platform |
| F14 | Proxy | Approved Internet/SaaS | HTTPS | Fetch on behalf of client | ALLOW under proxy identity |
| F15 | Workloads | Proxy listener | Configured TCP | Web egress | ALLOW right client group |
| F16 | Workloads | Proxy bypass via direct IP | TCP/443 | Unapproved | DENY |

**Actual FQDNs, IPs/CIDRs, protocols, source identities, time windows, risk tiers, and owners must be populated from approved sources.** Values in the table are examples; do not copy wildcard rules into production.

### 4.3. Remember less-visible traffic

- DNS, DHCP if required by architecture, NTP/time sync, mTLS cert rotation.
- IdP discovery, OIDC/JWKS, SAML, STS, and MFA callbacks.
- CRL/OCSP/CA endpoints when products require status checking.
- Package repositories, registry pulls/pushes, image signature verification.
- Service mesh control plane, sidecar bootstrap, certificate delivery.
- Cloud metadata/managed identities per architecture — **never open metadata broadly to untrusted apps**.
- Backup/restore, retention, incident logging, and health checks.
- Third-party webhooks, payment processors, email relays, SMS gateways.
- IPv6 AAAA-resolved destinations, UDP QUIC, and private partner APIs.

**Do not accidentally block security services:** if EDR/MDM, IdP, or SIEM loses egress, the system can lose both availability and incident-detection capability.

## 5. L3/L4 egress firewalls: functions, state, and limitations

### 5.1. Fields a policy may evaluate

A typical network firewall rule may evaluate:

```text
source network / workload / identity (if supported)
destination IP / CIDR
protocol: TCP, UDP, ICMP/ICMPv6, ...
destination port or service
direction: egress
state: NEW, ESTABLISHED, RELATED (engine-dependent)
action: ALLOW / DENY / REJECT / LOG
rule priority and policy version
```

Richer L7/app-aware firewalls exist. **An L3/L4 rule does not automatically understand URL paths or file uploads** when traffic runs over TLS.

### 5.2. Placing default deny in the right position

In a server network, the goal is:

1. Identify truly legitimate flows.
2. Permit flows to the **proxy and approved direct services**.
3. Block remaining new outbound flows on the **actual data path**.
4. Monitor counters/logs and close paths via secondary routes/interfaces.
5. Check both IPv4/IPv6, TCP/UDP, and direct/private egress.
6. Ensure replies/established sessions are handled per stateful semantics.

Intent example:

```text
ALLOW source=api-zone -> approved-resolver UDP/TCP 53
ALLOW source=api-zone -> forward-proxy TCP 3128
ALLOW source=api-zone -> secrets-private-endpoint TCP 443
DENY  source=api-zone -> ANY OTHER DESTINATION
```

**This is pseudocode**; implementation differs across cloud security groups, NACLs, host firewalls, CNIs, and vendor firewalls. Avoid running `iptables -F` or enabling allow-all just to "see the app work."

### 5.3. Stateful return traffic

If the API opens a connection to the proxy, the proxy responds on the **already opened session**. A stateful firewall can permit replies based on state; the proxy does not need permission to initiate arbitrary new connections back to the API.

Conversely, a **stateless ACL** may require explicit return-direction/ephemeral port rules. Policies must separate **new connections** from **replies belonging to valid sessions**, avoiding breaking the return path.

### 5.4. UDP connections and lifetimes

UDP lacks a handshake like TCP. Firewalls/conntrack may retain pseudo-state with short timeouts. This affects:

- DNS UDP 53, QUIC UDP 443.
- Streaming/VoIP/gaming, telemetry protocols.
- NAT bindings and idle timeouts.
- Return paths and failover.

Do not use a generic "allow 443" phrase to describe both TCP/443 and UDP/443 if policy permits only one transport.

### 5.5. Limitations of IP/CIDR allowlists

- Shared hosting/CDNs can host multiple tenants on one IP.
- SaaS providers rotate addresses, DNS answers, dual-stack endpoints, and regional routing.
- Allowing an entire broad CIDR opens many unrelated destinations.
- A firewall knowing only IP/port cannot verify the SaaS tenant or URL.
- Even an approved destination can be compromised; allowlists do not stop inappropriate data transfers.

IP allowlists remain useful for **private service endpoints, dedicated partner IPs, internal DNS, or gateway ingress**, but do not solve all web egress.

## 6. A NAT gateway does not replace an egress firewall

### 6.1. What is Source NAT?

Example:

```text
App private IP 10.20.3.7:53000
  -> NAT gateway
  -> public IP 203.0.113.80:45001
  -> SaaS 198.51.100.44:443
```

A NAT gateway translates source address/port so remote endpoints can send replies back. In common NAT egress models, it **does not automatically validate FQDNs, URLs, users, or content**.

A private subnet with a `0.0.0.0/0` route to a NAT gateway can still reach the broad Internet unless other firewalls/policies restrict it.

### 6.2. Distinguishing cloud components

| Component | Purpose | Risk of confusion |
|---|---|---|
| Internet gateway | Connects VPC/VNet and Internet per routing/provider semantics | Does not enforce domain/application policy |
| NAT gateway | Source NAT for private workloads | Mistaken for an egress allowlist |
| Network firewall | Filtering/rules/inspection per capability | Assumed all rules inspect TLS content |
| Forward proxy/SWG | Handles web/HTTP egress and L7 policies when configured | Assumed to block direct IPs even when network allows bypass |
| Private endpoint/service endpoint | Private connectivity to supported services | Equated with cloud IAM least privilege |
| Egress gateway | Centralized exit in mesh/VPC/CNI per architecture | Assumed all pods/hostNetwork traverse it without route restrictions |

**A NAT gateway with a fixed public IP** is very helpful for partners allowlisting source IPs, yet a **fixed source IP does not make data leaving the network safe**.

### 6.3. Understanding identity behind NAT

External network logs may show only a **shared NAT/proxy IP**, not the originating workload. You need:

- Pre-NAT logging or flow attribution by subnet/VM/pod/identity.
- Correlation IDs or authenticated proxy client principals.
- Time-aligned auditing and NAT translation fields where legally/operationally permitted.
- Avoiding having multiple apps share a single proxy credential.
- Never presenting a private/NAT source IP as proof of identity when NAT/proxies/multi-tenancy exist.

## 7. Centralized forward proxy: setup, resolution, and connection flow

### 7.1. Forward proxy vs reverse proxy

- A **forward proxy** sits on the **client** side and initiates connections to resources the client wants to access. For example, a laptop/app sends requests through `proxy.corp.example:3128` to reach SaaS.
- A **reverse proxy** sits in front of **applications/servers** and receives inbound requests from users/clients. For example, an ingress gateway receiving HTTPS for a private app.

One gateway can perform both roles, but **access-control semantics and trust boundaries differ**.

### 7.2. Explicit HTTP proxy

Clients are configured with the proxy via managed policy/OS/application settings. A non-TLS HTTP request to the proxy can use an absolute-form request target; HTTPS commonly uses `CONNECT` to build a tunnel.

```text
Client
   |
   | TCP/TLS connection to forward proxy (per proxy protocol)
   v
Proxy authenticates client / evaluates destination policy
   |
   | Proxy opens new connection to approved origin
   v
Origin server / SaaS
```

When the proxy authenticates clients, identity may rely on **user SSO, mTLS client certs, service tokens, or node/workload identities** depending on the product. Do not trust a self-asserted `X-User` header from a client if the gateway has not verified it.

### 7.3. HTTPS over HTTP CONNECT

Conceptual flow:

```text
Client -> Proxy: CONNECT api.partner.test:443 HTTP/1.1
Proxy  -> Client: HTTP/1.1 200 Connection Established
Client <-> Origin: TLS handshake and encrypted application data
```

**Important:** In a pure CONNECT tunnel model, the proxy knows the client and the **requested authority (host:port)**, but **cannot read the HTTPS body**. The proxy can allow/deny the tunnel per policy and log metadata and observable fields, yet it is not content DLP without inspection/authorization mechanisms at another layer.

The proxy must restrict `CONNECT` destinations/ports/identities to avoid becoming an **open relay**. Never allow unrestricted tunneling to control planes or unapproved endpoints.

### 7.4. Which hostname can the proxy see?

Depending on architecture:

- Client-declared `CONNECT` authority: a **request target**, not proof of TLS origin identity.
- Proxy-side DNS lookup: may return a different IP than the client's DNS; requires policy/anti-rebinding checks.
- SNI in TLS ClientHello may be observable on some paths, though **ECH can conceal the inner name**.
- Server certificates may be observed/verified when the proxy terminates TLS; not fully visible by default inside a tunnel.
- HTTP Host, path, headers, and content are only available where **appropriate HTTP termination/inspection** occurs, not in every CONNECT tunnel.

**Matching only SNI or CONNECT hostname does not sufficiently assure tenant and data safety** when services use shared origins/CDNs, redirects, wildcard domains, or domain-fronting-like behavior.

### 7.5. Proxy DNS vs client DNS

An explicit forward proxy can perform DNS resolution on the proxy side for origin requests, yet:

- The client still needs to resolve the **proxy name** (unless configured by IP).
- Applications may perform their own DNS lookups before using the proxy.
- PAC/WPAD/bypass lists may govern direct vs proxied traffic.
- Some clients/protocols do not support HTTP proxies.
- SaaS/CDN services may pick endpoints based on resolver region and client geography.

Design DNS policies carefully and test the **actual path of each client**; do not assume all DNS queries happen in one place.

## 8. Explicit, transparent, agent, and service-mesh egress

### 8.1. Comparing the models

| Model | Benefits | Risks/limitations |
|---|---|---|
| **Explicit forward proxy** | Client/app is proxy-aware; clear identity and HTTP policy | Apps lacking proxy support; bypass if direct routes stay open |
| **PAC/WPAD** | Selects proxy by URL/domain in supported environments | Complex PAC logic; clients may ignore; WPAD needs hardening |
| **Transparent/intercept proxy** | No per-client config needed in certain topologies | Complex protocol/TLS routing; hard identity attribution; legal/privacy constraints |
| **Endpoint agent** | Can inspect app/process/user and combine posture | Tampering, OS support, unmanaged device limits |
| **Cloud SWG/SSE** | Can combine proxy, CASB, threat intelligence | Vendor-specific features, availability, and data residency |
| **Service mesh egress gateway** | Orchestrates traffic of mesh-enrolled workloads | Does not automatically block unmeshed/hostNetwork or direct paths |
| **CNI egress gateway** | Controls source IP/route per workload/net policy, CNI-dependent | Lacks HTTP DLP/L7 visibility by default |
| **Application-native client** | Knows exact business endpoints and auth | Every app must implement controls correctly; hard to ensure coverage |

### 8.2. Centralized proxies must block bypass paths

If a server sets `HTTPS_PROXY=http://proxy:3128` while the network still permits `server -> Internet TCP/443` directly, another process may simply skip the proxy.

The network model should:

1. Allow workloads to connect only to the approved proxy listener.
2. Allow only the proxy to open connections to the Internet/approved SaaS.
3. Gate exceptional direct flows with dedicated rules having owners and expiries.
4. Block DNS bypasses and alternate interfaces/routes.
5. Inspect IPv4/IPv6, TCP/UDP, and other protocols.
6. Preserve bootstrap dependencies such as identity, DNS, and update endpoints.

A proxy environment variable is only a **client setting**, not an unbypassable security boundary.

### 8.3. No-proxy lists must be governed

`NO_PROXY`/PAC exceptions can be helpful for internal targets like localhost, designed metadata, and private service endpoints. However, overly broad wildcards can disable proxying for many destinations.

Verify:

- Which targets genuinely need to bypass.
- Whether apps/clients interpret leading dots, domain suffixes, CIDRs, and IP literals identically.
- That a broad domain suffix does not accidentally match unintended destinations.
- Whether host/network firewalls enforce direct-egress limits.
- Versions/owners, expiries, and tests for bypass exceptions.

## 9. TLS inspection and technical/legal limits

### 9.1. Without TLS inspection

A proxy performing only CONNECT tunneling can enforce:

- Authentication and policy by client identity.
- Policy by requested target hostname/port, and sometimes DNS/IP reputation.
- Rate/connection limits and metadata-level threat signals.
- Auditing of timestamps, sizes/byte counts, and destination metadata.
- Blocking entire categories/unknown origins per policy.

Yet the proxy **cannot read file uploads, HTTP request bodies, or cloud API contents inside end-to-end TLS** in this tunnel mode. Never claim "full DLP" has been deployed merely by installing a forward proxy.

### 9.2. With approved TLS interception

An SWG can terminate client TLS and open a separate TLS connection to the origin:

```text
Managed client --TLS 1--> Trusted inspection proxy --TLS 2--> SaaS origin
                   |
            Authorized content inspection
```

To be safe:

- Clients must **trust the CA issuing for the inspection proxy** through an appropriate management mechanism.
- The proxy must verify the **origin's certificate chain/hostname**, never using trust-all.
- The inspection proxy CA private key must be protected, scope-limited, and rotated.
- Policy must distinguish traffic groups allowed for inspection from those that must be exempt.
- Sensitive data seen by the proxy (credentials, personal data, financial data) must be protected.
- Check protocol/HTTP correctness, certificate pinning/mTLS, and application compatibility.
- Log minimal data and audit admin access to payloads.
- Provide transparent user notice/consent and comply with legal/privacy requirements.

**TLS inspection is not arbitrarily "breaking TLS"**; it is a trusted TLS termination point when managed endpoints agree to trust the corresponding CA. Poor design can introduce greater risk than benefit.

### 9.3. When should traffic not be decrypted?

Some cases require **controlled inspection bypass** or alternative solutions:

- Sensitive transactions governed by specific legal or privacy mandates.
- Applications using **certificate pinning** or end-to-end mTLS incompatible with MITM proxies.
- Applications with non-HTTP protocols or payloads unsupported by parsers.
- Healthcare/medical/financial content subject to special handling rules.
- IoT/OT clients incapable of installing an enterprise root CA.
- Security update or identity channels needing intact signature/trust semantics.
- Applications using QUIC/HTTP3 or handshake protections beyond inspection capabilities.

**Bypassing TLS inspection does not mean dropping destination filtering and appropriate logging.** Compensate with L3/L4/domain/identity layers and endpoint/SaaS DLP where possible.

### 9.4. Certificate pinning, mTLS, and HTTP/3

- Certificate pinning can cause clients to reject the proxy certificate.
- Client-authenticated mTLS may fail if a proxy sits in the middle without protocol support.
- QUIC/HTTP3 runs over UDP; traditional HTTP CONNECT/TCP proxies are not equivalent inspection points.
- Modern tunneling standards like CONNECT-UDP/MASQUE have different semantics and should only be enabled if products have appropriate controls.
- Never disable hostname verification, use `--insecure`, or alter truststores indiscriminately just to make a proxy work.

## 10. DNS security and FQDN-based egress policy

### 10.1. Why blocking domains at DNS alone is insufficient

A DNS firewall can refuse queries for `bad.example`, yet a client can still:

- Use a cached/pre-known IP.
- Call an IP literal directly over HTTPS or another protocol.
- Use another resolver, DoT, or DoH if egress routes permit.
- Connect to a cloud/CDN IP shared with many domains.
- Use a private resolver inside a VPN or split tunnel.
- Use an embedded DNS cache or endpoint outside the managed resolver.

Therefore, **DNS policy supports egress controls but does not replace network enforcement**. Restrict client resolver paths, DoH/DoT endpoints where justified, and direct connections.

### 10.2. Controlling resolvers

One pattern:

```text
Workload -> Approved DNS resolver UDP/TCP 53
Workload -> Unapproved resolver UDP/TCP 53       DENY
Workload -> Arbitrary DoT TCP/853                DENY by policy
Workload -> Arbitrary DoH HTTPS/443              Controlled by proxy/L7 policy
Approved resolver -> Allowed authoritative recursion paths
```

Note: DoH travels inside HTTPS, so blocking only TCP/853 **is not enough**. Blocking all HTTPS breaks applications; use traffic/endpoint identification methods consistent with law and platform capabilities.

### 10.3. FQDN firewalls and DNS rebinding

A firewall/proxy permitting `api.partner.test` may need to track varying IPs returned by DNS. Challenges:

- **TTL and caches:** IPs may change before policy updates.
- **Shared IPs:** one IP serves multiple tenants and domains.
- **DNS rebinding:** an allowed hostname may switch its target to a private/link-local IP.
- **CNAME chains:** a domain leads to a CDN or another service endpoint.
- **Split-horizon DNS:** internal and public resolvers return different results.
- **IPv6:** AAAA endpoints may be absent from IPv4 allowlists.

Verify that the **resolved destination** remains in a safe scope; never simply match a client-claimed domain string and permit connecting to an arbitrary IP.

### 10.4. FQDN allowlists do not inspect content by themselves

An allowed service `storage.vendor.test` may let different accounts/tenants share the same domain. If sensitive data is uploaded to a **personal account on the same SaaS**, the FQDN rule still matches.

When tenant/account binding is needed, integrate **SaaS tenant controls, CASB, app authorization, API scopes, signed upload targets, or DLP** as appropriate.

## 11. IPv6, UDP/QUIC, ECH, and multiple outbound paths

### 11.1. Dual stack means two control scopes

- `0.0.0.0/0`: all of IPv4.
- `::/0`: all of IPv6.
- IPv4 NAT is not necessarily the datapath for IPv6.
- A Pod/VM with a global IPv6 route can go direct if cloud/host controls allow it.
- An IPv4-only firewall/proxy audit does not prove IPv6 is blocked.
- ICMPv6 is required for several network functions; do not apply a blanket deny without understanding it.

**Every critical egress policy must be evaluated in parallel across deployed address families.**

### 11.2. QUIC/HTTP3

For HTTP/3, traffic typically uses QUIC over UDP/443. A network rule blocking direct outbound TCP/443 while forgetting UDP/443 can leave an open path for QUIC-capable clients.

Design options:

- Permit UDP/443 only to an approved egress gateway/proxy that supports QUIC.
- If QUIC control is unsupported, block direct UDP/443 per policy and verify TCP/HTTPS fallback.
- Use SWG/eBPF/endpoint capabilities covering that specific protocol.
- Log protocol/IP family in logs and test matrices.
- Do not assume every application falls back cleanly or without performance impact.

### 11.3. ECH and SNI visibility

Encrypted ClientHello (ECH) can hide part of the server name in the TLS handshake; SNI is no longer a complete signal for all HTTPS traffic. When designing filtering:

- Do not rely solely on cleartext SNI.
- Use authenticated proxy request targets, DNS context, trusted identity, or application policies where possible.
- Test cases where SNI is absent and define intentional fail behavior.
- Respect privacy and protocol standards; do not treat all ECH traffic as an attack.

### 11.4. Alternate routes and tunnels

An endpoint/workload may have multiple paths:

- VPN split tunnels and local Internet.
- Secondary NIC/IPv6 interfaces.
- Cloud Transit Gateways/VPC peering/private links.
- Overlay networks, mesh sidecars, hostNetwork.
- Different Wi-Fi/hotspots outside the office.
- Secondary egress regions during failover.
- SSH tunnels or authorized proxy chains.

These paths must be **inventoried and policy-controlled**, rather than assuming the default path goes through the proxy and ignoring alternate paths.

## 12. Identity-aware egress: who is actually sending the request?

### 12.1. Source identity is harder than source IP

At a NAT gateway or shared forward proxy, thousands of users/workloads may share **the same public source IP**. A policy stating "IP 203.0.113.80 may upload files" can grant overly broad permissions.

Identity sources can include:

- SSO/IdP user identity at an authenticated SWG.
- Device certificates and posture from MDM/EDR when properly bound.
- Workload service account/mesh identity in supported environments.
- Machine/workload mTLS certificates.
- Cloud IAM/workload identity at API destinations.
- Container/Pod labels and namespaces, which are **metadata usable for network policy selection**, not cryptographic authentication on their own.
- Application API tokens/caller identities at L7 if verified by the proxy/gateway.

### 12.2. Choosing identity by trust boundary

| Use case | Identity to evaluate | Do not rely solely on |
|---|---|---|
| Employee SaaS egress | User + device + tenant/app policy | Office NAT IP |
| Server batch job | Workload certificate/service principal | Self-declared hostname |
| Kubernetes pod HTTP | Verified workload identity or node/namespace policy per CNI | Pod label as a bearer credential |
| Partner API | mTLS/client credential, approved egress source | IP allowlist alone |
| Sensitive file upload | Authorized user/workload and business context | "It uses TCP/443 so it's valid" |
| Admin shell egress | Managed device, PAM/session, proper command/data policy | VPN connected |
| SaaS tenant restriction | Tenant/organization identity verified via app/proxy | Shared SaaS FQDN alone |

### 12.3. Applying least privilege

A CI pipeline may be allowed to download packages from a registry; that does not mean it may send source code to any file-sharing site. A monitoring collector may write logs to SIEM; that does not mean it may call cloud admin APIs.

Policies should bind:

```text
(identity of source,
 authorized application/workload,
 destination/service/tenant,
 protocol and method when visible,
 data sensitivity,
 time window,
 posture/risk,
 explicit business purpose)
  -> ALLOW / DENY / REVIEW / REMEDIATE / INSPECT
```

**Technical limitation:** An L3/L4 firewall cannot directly enforce all of these fields. Place policy at the right point — app, API gateway, SWG, CASB, IAM, or DLP engine — and close direct bypasses.

## 13. DLP and egress: protecting content, not just domains

### 13.1. Four common exfiltration scenarios

1. An employee uploads internal documents to a personal cloud storage account.
2. A compromised application server sends API tokens/secrets to an unapproved HTTPS origin.
3. An ETL job accidentally pushes customer data to the wrong tenant's bucket/test environment.
4. An insider attempts to transfer large files over a network-permitted channel.

Egress firewalls reduce **permitted destinations**, proxies/SWGs enforce web policies and logging, and DLP focuses on **content/data labels/behavior** where observable.

### 13.2. What can DLP see?

| DLP location | Content inspectable | Limitations |
|---|---|---|
| **Endpoint DLP** | File/clipboard/upload/process context on managed devices | BYOD/OS/agent support, tampering, and privacy |
| **Proxy/SWG DLP** | HTTP methods, headers, bodies/files when TLS is lawfully inspected | Uninspected CONNECT tunnels; pinning/QUIC/E2EE |
| **SaaS/API CASB** | SaaS objects/sharing/uploads/configs via authorized APIs | Integrations/permissions/latency; misses unintegrated apps |
| **Application DLP** | Business records, user/tenant/data classification before export | Must be built into the app; policy coverage |
| **Cloud storage DLP** | Objects/events/storage labels inside cloud accounts | Does not prevent all client-side exfil channels |
| **Network IDS/NDR** | Flow anomalies, metadata, selected plaintext payloads | TLS visibility and false positives |

### 13.3. Classification-driven DLP

Policies should distinguish data classes:

- Public: may be exported under normal rules.
- Internal: send only to approved business services.
- Confidential: requires identity+destination restrictions and appropriate logging/inspection.
- Restricted/regulated: requires approval, tokenization, encryption, tenant boundaries, and potentially **blocking exports**.
- Secrets/private keys: can be detected and blocked by patterns/context, though 100% coverage is never guaranteed.

A digit string resembling a payment card can be a **false positive**; encrypted files or transformed data can evade DLP detection. DLP results must serve as **decision-support signals**, not promises of absolute security.

### 13.4. Reducing exfiltration via approved destinations

If a SaaS service is permitted on `*.saas.test`, you may need:

- Restricting to the **corporate tenant** rather than personal tenants.
- Limiting user or service-account uploads/downloads/shares.
- Blocking public sharing/link creation for sensitive data classes.
- File tagging/classification, exact data match/fingerprinting where available.
- Behavioral/volume anomaly alerts rather than raw size thresholds alone.
- Scoped API permissions at the target; only business-justified apps may upload.
- "Allow viewing, block export" policies for certain roles.
- Data owner approvals and incident reviews for exceptions.

**Egress DLP is only strong when paired with application authorization and data governance**: a valid domain does not ensure every account or operation on that domain is legitimate.

## 14. Categorizing destinations: Internet, SaaS, partner, cloud, and private services

### 14.1. Do not equate "private IP" with "trusted"

An IP in RFC1918 or IPv6 ULA space could be:

- An internal database needing protection.
- A cloud or Kubernetes management/control plane.
- A partner's private service over VPN.
- Another tenant's workload via peering.
- A personal device on the same LAN or guest VLAN.
- A sensitive metadata/link-local endpoint.

**Egress from one trust zone to a private destination still requires policy.** Conversely, a vetted public Internet service may need to be allowed for a specific business need.

### 14.2. Destination groups and matching rule types

| Destination type | Control method | Primary risk |
|---|---|---|
| Dedicated partner private IP | Firewall IP/CIDR + mTLS/API auth | Route changes or partner privilege |
| Public SaaS shared domain | Tenant-aware SWG/CASB + IAM/DLP | Personal tenants, shared domains |
| Public web categories | SWG URL/domain reputation | Miscategorization, encrypted content |
| Cloud secrets API | Private endpoint + cloud IAM | Metadata/credential theft and scope |
| OS/EDR package updates | Approved vendor endpoints | Dynamic CDNs and certificate pinning |
| Internal database | Segmentation + DB auth/TLS | Lateral movement |
| DNS resolver | DNS firewall, scoped DNS route | Exfil via unapproved DNS |
| Egress proxy | Proxy auth + client allowlist | Open relay or unauthorized clients |
| Metadata endpoint | Provider-specific hardening + scoped identity | SSRF/credential access |
| Backup/archive | Separate credentials/approvals + audit | Large legitimate transfers hard to distinguish |

### 14.3. Domain policies need tenant verification

Allowing `docs.saas.example` may not stop data from going to a **personal account** if multiple tenants share the domain. Proxy/app layers or CASB should determine:

- Organization/tenant/account name in the request when possible.
- Source data classification and export permissions.
- OAuth scopes and cloud account ownership.
- Share permissions/public link creation.
- API paths distinct from web UIs.
- Direct uploads to presigned URLs/CDN storage endpoints.
- Compensating controls for apps that do not support inspection.

Never assume a hostname corresponds to a single tenant.

### 14.4. Services with dynamic IPs and CDNs

For SaaS/CDNs, hardcoding an IP from an initial DNS lookup can break policies after TTL expiry. Conversely, allowing overly broad CIDRs opens too many targets.

Options by risk level:

1. Use documented vendor endpoints with owners, reviewed regularly.
2. At the proxy, enforce domain/tenant rules and check DNS/rebinding instead of raw IPs alone.
3. Use provider service tags/prefix lists where supported and scope-understood.
4. For sensitive APIs, verify mTLS, hostname, application authorization, and tenant.
5. For high exfil risk, use an application egress broker with destination/business policy.
6. Keep regression tests when SaaS providers change CDNs, certificates, or IPv6 addresses.

## 15. Cloud egress architecture: routes, NAT, firewalls, and proxies

### 15.1. Layering for private workloads

```mermaid
flowchart LR
    APP["App workload in private subnet"] --> RT["Route / security policies"]
    RT --> FW["Network firewall / policy enforcement"]
    FW --> PR["Forward proxy / SWG when web"]
    PR --> NAT["Controlled Internet exit / NAT"]
    FW --> PE["Private service endpoint"]
    NAT --> SAAS["Approved public SaaS"]
    PE --> SEC["Cloud secrets / managed API"]
    APP -. "No direct Internet route" .-> BAD["Unknown destination"]
```

Actual paths differ by cloud provider, route tables, and managed services. The order **firewall → proxy → NAT** is logically illustrative, not mandatory for every topology.

### 15.2. AWS: distinguishing NAT Gateway and Network Firewall

In AWS, you may encounter:

- VPC private subnets/route tables.
- NAT Gateway for IPv4 outbound per appropriate model.
- AWS Network Firewall/third-party firewalls for inspection/filtering when traffic routes through them.
- Security groups and network ACLs at supported boundaries.
- VPC endpoints/PrivateLink for services needing private connectivity.
- Cloud egress gateways/proxies in a central VPC under hub/spoke topologies.

Points to review:

- Do private workloads have any route **bypassing** the firewall/proxy?
- Do firewall routes have symmetrical return paths and cross-AZ availability?
- Which VPC endpoints are permitted, and do endpoint policies/IAM restrict resources?
- Do workloads have public IPs/secondary interfaces/separate IPv6 egress?
- What is the difference between firewall domain policy and HTTP inspection capability in the real deployment?
- Do shared NAT IPs break attribution, and how can flow logs correlate?

**Deploying a NAT Gateway alone does not create egress default deny.** Nor is cloud IAM replaced by an FQDN allowlist.

### 15.3. Azure: Azure Firewall and NAT Gateway

An Azure model may use:

- VNet/subnets and user-defined routes per architecture.
- Azure Firewall or equivalent with network/application rules.
- NAT Gateway for outbound SNAT per configured model.
- Private Endpoints/Service Endpoints for selected services.
- NSGs at subnet/NIC and routes to network virtual appliances.
- Proxies/SWGs if web control by user/tenant/DLP is required.

Distinguish **Network Rules**, **Application Rules/FQDN-based controls**, and whether **TLS inspection/threat intelligence** features are enabled, licensed, and actually enforced. Never assume every firewall rule inspects HTTPS URLs/bodies.

### 15.4. Google Cloud: Cloud NAT, firewalls, and Secure Web Proxy

A Google Cloud environment may include:

- VPCs/subnets/routes and distributed firewall policies.
- Cloud NAT for outbound NAT of eligible workloads.
- Cloud NGFW/firewall rule sets per deployment capability.
- Secure Web Proxy or third-party SWG for HTTP(S) egress in matching architectures.
- Private Google Access/Private Service Connect for managed service needs.
- Cloud IAM/service identities and VPC Flow Logs/Audit Logs.

Cloud NAT **is not by default a full L7 filtering/DLP appliance**. When services use Google APIs or shared endpoints, inspect **IAM/resource policies**, not just domains/IPs.

### 15.5. Hub-and-spoke/centralized egress

Advantages:

- Centralized policy, logging, and governance.
- Fixed egress points for partner allowlists.
- Reduced per-VPC/VNet configuration sprawl.
- Easier review of exceptions and tenant/destination restrictions.

Risks:

- Single point of failure without HA.
- Cross-region routing increases latency/cost and introduces data residency issues.
- A misconfigured route can bypass or blackhole traffic.
- Centralized proxy credentials/logs carry a large blast radius.
- Security policy source attribution can be lost across multiple NAT layers.
- Public vs private endpoint paths differ, requiring checks across multiple route tables.

**"Centralized" only provides security value when workloads have no direct path bypassing the control point**, or all alternative paths enforce equivalent policy.

## 16. Kubernetes and containers: Pod egress differs from node egress

### 16.1. Egress paths to distinguish

- Pod → ClusterIP/PodIP within the same cluster.
- Pod → service in another namespace or another VPC.
- Pod → Internet via node SNAT/cloud NAT.
- Pod → explicit HTTP proxy via `HTTP_PROXY`/`HTTPS_PROXY`.
- Pod → service-mesh egress gateway if workload is enrolled and traffic is captured.
- Pod → CNI egress gateway or cloud firewall.
- Node/container runtime → registry to pull images.
- HostNetwork/privileged processes → node's network namespace and routes.
- DNS queries via CoreDNS/NodeLocalDNS, direct IP, DoH/DoT, or proxy.

**NetworkPolicy selects Pods**, while kubelet/runtime image pulls may not use the Pod network path. Do not treat image-pull success or failure as proof of Pod egress policy.

### 16.2. Native Kubernetes NetworkPolicy: L3/L4 egress only

Example defining a policy allowing `app=orders` only to the proxy pod on TCP/3128 and DNS pods on UDP/TCP 53. Namespace/pod labels must be verified against the real cluster.

```yaml
# Illustrative YAML; does not self-create namespaces/pod deployments.
# Valid only when the CNI supports standard NetworkPolicy and matching labels.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-egress-allow-essential
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: security
          podSelector:
            matchLabels:
              app: approved-proxy
      ports:
        - protocol: TCP
          port: 3128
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

Assumptions:

1. Proxy Pods carry label `app=approved-proxy` in namespace `security`.
2. DNS Pods carry label `k8s-app=kube-dns` in `kube-system`; **not true in every cluster**.
3. Orders Pods carry label `app=orders-api` and have valid DNS/proxy configs.
4. The CNI enforces policy on the real datapath.
5. **No other policy** adds unintended egress allows.

**Standard NetworkPolicy has additive allow semantics**: another policy selecting orders Pods and allowing `0.0.0.0/0` will widen egress, even if the policy above looks strict.

### 16.3. Endpoints after NAT and policy enforcement

Kubernetes Service VIPs, kube-proxy/eBPF service translation, and CNIs can affect the endpoint IP a rule sees. In particular, DNS services/node-local caches, proxies behind Service VIPs, and hostNetwork must be checked as distinct paths.

Do not claim the policy above **guarantees DNS works** without checking the actual resolver and network policy implementation. Test positive DNS from the orders Pod and negative DNS to an external resolver.

### 16.4. Using a service mesh egress gateway properly

A mesh egress gateway can:

- Provide a centralized exit point for mesh-managed workloads.
- Enforce source principal/mTLS policies and service-level routing.
- Log destination identity/traffic within data-plane capabilities.
- Integrate certificates and identity brokers.

However:

- Creating a gateway object alone does not force all Pods through it.
- Non-mesh traffic/sidecar exclusions/hostNetwork can skip the gateway.
- ServiceEntry or route declarations may only serve discovery/routing, lacking **default deny egress**.
- End-to-end encrypted egress TLS payloads may remain opaque to the mesh.
- Firewalls/cloud rules are still needed to **block direct paths** when mandatory proxying is the security intent.
- Mesh root/trust/cert rotation impacts availability and security.

### 16.5. Separating egress permissions for CI Jobs, APIs, and admin Pods

Do not let all Pods share one "allow Internet" policy. For example:

- `ci-builder`: approved registries and package repositories; write-back only to artifact store.
- `orders-api`: payment gateway, secrets, DNS, telemetry.
- `database`: backup endpoint, replication, time/logging as required.
- `monitoring`: log/metrics collectors, no Internet file sharing.
- `security-operator`: control plane per permissions; never uses business API credentials.

Each group should have its own owner and test cases. A compromised workload should have only the **minimal outbound paths needed for its business role**.

## 17. Endpoints and remote users: proxying via config, agents, or browsers

### 17.1. Devices outside the office

Laptops can access the Internet from:

- Corporate LAN/VPN.
- Home/café Wi-Fi.
- Cellular hotspots.
- VDI/remote desktop sessions.
- Split-tunnel VPNs.
- SaaS directly via browsers or native clients.

An on-prem proxy sees only traffic routed through it. To enforce policy when devices leave the office, choose among:

- Managed secure web gateway/agent with identity and device posture.
- VPN/full tunnel to controlled egress when required.
- SaaS conditional access and tenant restrictions.
- Browser isolation/managed browsers/endpoint DLP for sensitive apps.
- DNS policies and endpoint firewalls where platform-supported.
- Application-specific access via ZTNA and data controls.

### 17.2. BYOD is not a corporate-managed device

You cannot assume BYOD has an enterprise-managed agent or inspection root CA. Design access **by resource risk level**:

- Public/low-risk apps may not require interception.
- Sensitive data may only be opened inside VDI/browser isolation.
- SaaS tenant policies restrict downloads/shares when unmanaged.
- Clear consent/privacy/data-minimization terms.
- Never treat unmanaged local PAC/bypass scripts as enforcement proof.

### 17.3. User accounts and proxy identity

Proxy auth can leverage SSO and per-user policies, but:

- Shared workstations require session separation.
- Cached proxy credentials may continue working after user logout if unmanaged.
- Headless CLI/app processes may not inherit browser SSO.
- Service accounts should not share user identities with employees.
- Upload/download operations must be checked at the application layer for sensitive data.

## 18. Paths to metadata, loopback, and SSRF

### 18.1. Why is this an egress problem?

A web application that fetches resources from user-supplied URLs can be abused to send requests to **unintended internal targets**, including metadata, admin endpoints, link-local, localhost, or private services.

This is a **Server-Side Request Forgery (SSRF)** risk class; public Internet access is not required for data exposure to occur.

### 18.2. Multi-layer defense

- Application URL/destination allowlists per use case, not just blocking a few strings.
- Validate URL schemes, redirects, and canonicalized hostnames/IPs.
- Resolve DNS and inspect **all returned IPs**, preventing transitions from public names to internal/link-local addresses.
- Re-check destinations after redirects and DNS changes when risk is high.
- Egress firewalls/proxies block apps from reaching metadata/control planes unnecessarily.
- Provider-specific metadata protection and least-privilege workload IAM.
- Avoid broad `NO_PROXY` entries that let SSRF paths bypass the gateway.
- API/secret endpoints require independent authentication and authorization.
- Check IPv6 link-local, IPv4-mapped IPv6, loopback, private networks, and alternate routes per architecture.
- Monitor anomalies in egress policy and cloud identity logs.

**Do not expect a regex blocking `127.0.0.1` to stop all SSRF.** Nor should you blindly block every private IP if an application must call a controlled private service: apply allowlists by service identity and business purpose.

### 18.3. Lab testing without touching other systems

In approved staging, test:

- Legitimate public endpoint owned by the team: **allow**.
- Unlisted domain/destination: **deny**.
- URL redirecting to team-created mock localhost/container metadata: **deny**.
- Permitted private service: **allow only from authorized workloads**.
- HTTPS to an IP literal without a matching hostname: **deny if required by policy**.

Never probe real cloud metadata or unauthorized third-party services.

## 19. Centralized proxy policies: allow/deny/inspect by source and destination

### 19.1. Decision model

```text
Request attributes:
  verified source identity
  source device/workload risk
  destination hostname/IP and resolved addresses
  destination service/tenant/category
  protocol, destination port
  TLS/HTTP visibility level
  HTTP method/path/size if legally and technically visible
  data classification/DLP verdict if inspectable
  policy version and exception context

Decision:
  ALLOW, DENY, AUTH_REQUIRED,
  INSPECT, REVIEW, QUARANTINE,
  LIMITED or REMEDIATE (theory; product may differ)
```

Each control belongs at the right layer:

- Network firewalls block direct connections bypassing the proxy.
- Proxies/SWGs verify clients and requested destinations.
- DLP inspects content only when authorized visibility and appropriate classifiers exist.
- Cloud IAM/apps enforce resource/tenant permissions.
- SOC ingests logs and executes incident response on anomalous behavior.

### 19.2. Intent configuration sample

```yaml
# Illustrative PSEUDOCODE, NOT directly runnable Squid/Envoy/Azure
# Firewall/AWS Network Firewall/Google Secure Web Proxy config.
policy_id: egress-central-proxy-v1
default_action: deny
source_groups:
  orders-api:
    authenticated_workload: true
    permitted:
      - destination: payment-gateway-approved
        protocol: https
        port: 443
        require_tls_server_validation: true
      - destination: cloud-secrets-private-endpoint
        protocol: https
        port: 443
      - destination: approved-dns-resolvers
        protocols: [udp, tcp]
        port: 53
    deny:
      - destination: arbitrary-internet
  corporate-users:
    authenticated_user_and_device: true
    permitted_categories: [business-saas, sanctioned-web]
    block_saas_personal_tenants: true
    dlp:
      inspect_only_where_authorized: true
      confidential_data_upload: block_or_review
      credential_leak_detection: alert_and_block_if_high_confidence
exceptions:
  require_owner: true
  require_approver: true
  require_business_justification: true
  require_expiry: true
  require_test_evidence: true
enforcement:
  proxy_bypass_routes: deny_unless_approved
  ipv6_parity: required
  udp_protocol_review: required
  log_decision_and_evidence: true
```

**Source group, destination, and category names are examples.** Execution requires mapping to vendor syntax, addresses, identities, DNS/HTTP controls, and real network routes. Valid YAML does not prove the security policy is running.

### 19.3. Hard deny conditions and risk-based policy

Signals that should trigger a **hard block** on sensitive paths:

- Newly appearing unapproved destination.
- Attempted access to cloud metadata/management without business need.
- Unauthenticated proxy client where identity is mandatory.
- High-confidence DLP detection of secrets/private keys sent to unapproved destinations.
- Revoked device/identity or workload under an active incident policy.
- Direct path bypassing the proxy to SaaS blocked by design.

For low-confidence signals, you can **quarantine/review** instead of hard-blocking; this limits false positives but requires SLAs and decision owners.

## 20. Ensuring availability: HA, performance, and fail behavior

### 20.1. A centralized proxy is a major dependency

Services traversing a proxy may depend on:

- DNS, IdP, and proxy authentication providers.
- Policy engines/decision caches.
- TLS inspection CAs and trust chains.
- SaaS threat intelligence/DLP engines.
- Firewall routes, NATs, gateways, and load balancers.
- Storage/logging or SIEM sinks.
- Autoscaling/capacity and availability zones.
- Certificate renewals and software updates.

Without HA and proper health checks, a single policy/CA change can block numerous business workflows.

### 20.2. High availability

- Provision at least standby capacity and routing/failover per SLA.
- Multi-AZ/multi-region depending on latency, data residency, and cross-zone cost.
- Health probes distinguishing **proxy process alive** from **proxy properly authenticating/evaluating policy/forwarding**.
- Consistent policy versions and trust roots across instances.
- Evaluate sticky/long-lived CONNECT/WebSocket sessions during failover.
- Bounded log forwarding buffers to avoid losing audits or spilling secrets.
- Monitor proxy CPU, memory, file descriptors, connection counts, TLS handshakes, bandwidth, and NAT port exhaustion.
- Test failover scenarios using approved test sources/destinations.

### 20.3. Fail-open vs fail-closed

| Situation | Reference option | Note |
|---|---|---|
| Proxy policy engine transient failure, financial data | **Deny or emergency controlled channel** | Never open the entire Internet |
| Low-risk public service needing availability | Cache decisions with risk-scoped TTL if approved | Never cache indefinitely |
| EDR/IdP update endpoints blocked | Remediation-only allowlist | Do not open admin/DB egress |
| SIEM unreachable | Bounded log buffering and alert | Do not lose evidence or dump logs publicly |
| TLS inspection engine failure | Deny/approved category-specific bypass | Do not auto-bypass everything |
| Proxy AZ lost | Fail over to proxy in another AZ with same policy | Avoid routing loops or NAT asymmetry |
| DNS resolver outage | Approved secondary resolver/policy | Never fall back to arbitrary public DNS |

**There is no single fail behavior for all applications.** Yet for sensitive data, proxy failures **must not default to granting direct Internet egress**.

### 20.4. Capacity and sizing

At minimum measure:

- Peak requests/sec and concurrent CONNECT tunnels.
- Average/peak bytes and file upload sizes.
- TLS sessions/handshakes/sec if inspecting.
- Latency added by proxy/DLP/content classification.
- Caching/retry behavior and connection pooling.
- Proxy auth/token validation and JWKS/IdP dependencies.
- NAT ephemeral port utilization and connection timeouts.
- Cross-zone/cross-region egress bandwidth/cost.

Never stake an entire deployment on a single vendor throughput number without load-testing on the real topology.

## 21. Telemetry: distinguishing policy denies, target errors, and exfiltration

### 21.1. Log sources to correlate

| Source | Key data | Limitations |
|---|---|---|
| Endpoint agent/MDM | User/device/process/app and posture | BYOD and agent tampering limits |
| Firewall/SG/CNI | Source/destination IP, port, protocol, action | Cannot see files or SaaS tenants |
| Forward proxy/SWG | Authenticated client, CONNECT authority/URL when visible, bytes, decision | May not see TLS bodies |
| DLP | Rule, data category, confidence, action, evidence token/reference | False positives, privacy, and encrypted payloads |
| DNS resolver | QNAME, answer, client/tenant, timestamp | No logs for direct-IP/alternate DNS |
| Cloud flow logs | Route/NAT context and flow metadata | Aggregation/sampling, post-NAT attribution |
| Application/SaaS audit | User/tenant/object/share action, export/upload | May miss alternate transports |
| IAM/STS | Workload credentials, cloud actions, role assumptions | Does not tell what payload was sent |
| SIEM/SOAR | Correlation, incident status, response | Quality depends on upstream logs |

### 21.2. Sample event schema

```json
{
  "event_type": "egress.policy_decision",
  "observed_at": "2026-11-28T10:00:00Z",
  "environment": "training-lab",
  "policy_version": "egress-v1",
  "source_zone": "orders",
  "source_workload": "orders-api",
  "verified_identity": "workload-orders-lab",
  "destination_host": "unexpected-upload.lab.example",
  "destination_port": 443,
  "protocol": "tcp",
  "route": "forward-proxy-lab",
  "decision": "DENY",
  "reason_codes": ["UNAPPROVED_DESTINATION"],
  "tls_payload_inspected": false,
  "data_exfiltration_confirmed": false,
  "evidence": ["proxy-policy-log", "firewall-block-counter"],
  "correlation_id": "egress-lab-019"
}
```

Synthetic data. **`data_exfiltration_confirmed=false` is not proof of absolute safety**; it means this event did not confirm exfiltration. Distinguish policy violations, attempted connections, successful transfers, DLP matches, and confirmed data incidents.

### 21.3. KPIs and alerts

1. **Direct egress bypass attempts:** clients connecting to the Internet without the proxy.
2. **Unexpected destination count:** new hosts/domains outside baseline.
3. **Exfil signals:** DLP matches, high-volume uploads, unusual destinations.
4. **Sensitive SaaS tenant violations:** uploads or shares to unapproved accounts.
5. **DNS anomalies:** unapproved resolvers, DoH/DoT policy violations.
6. **IPv6/UDP parity:** IPv6/QUIC flows outside TCP/IPv4 rules.
7. **Firewall/PEP drift:** rules diverging from IaC, fail-open instances.
8. **Exception expiry:** unrevoked direct paths.
9. **Proxy authentication coverage:** requests lacking verified user/workload.
10. **Availability:** proxy p95 latency, 5xx/502/timeouts, CPU/ports, DLP classifier errors.
11. **Audit completeness:** missing logs/clock skew, sampling changes.
12. **Incident containment time:** from alert to verified deny/quarantine.

Do not treat every large upload as data theft: backups, CI artifact uploads, and media workflows can be legitimate. **Correlate owner, data classification, destination, and business purpose.**

### 21.4. Data minimization in auditing

A central proxy can see browsing history and sensitive content if TLS inspection is enabled. You must:

- Store only minimal metadata/payload evidence per purpose.
- Hash/mask identifiers appropriately for controlled investigations.
- Never log `Authorization`, `Cookie`, bearer tokens, private keys, passwords, or full request bodies by default.
- Enforce RBAC for log readers, separation of duties, and just-in-time access.
- Apply retention, data residency, and deletion policies.
- Notify users/individuals per regulations, accounting for BYOD.
- Never repurpose egress monitoring data for unauthorized employee surveillance.

## 22. Exception process: properly scoped, time-bound, and tested

### 22.1. Why do exceptions exist?

Modern systems have cases such as:

- SaaS vendors using dynamic CDNs without domain-filtering integration yet.
- Security/OS updates requiring product-hardcoded endpoints.
- Legacy protocols unsupported by HTTP proxies.
- Certificate pinning/mTLS disallowing TLS interception.
- Incident response or business continuity needing temporary egress.
- Data pipelines delivering outputs to a new contracted partner.

**Exceptions are not inherently wrong**, but permanent, ownerless, unverified, and unaudited exceptions break default-deny.

### 22.2. Sample exception record

```yaml
# Review request template, not a directly runnable firewall rule.
exception_id: EGRESS-EX-014
requester_team: application-orders
approved_owner: platform-security
environment: staging
source_identity: orders-batch
destination: vendor-api.lab.example
protocol: tcp
destination_port: 443
purpose: one-time integration compatibility test
inspection_exemption: tls-content-only
network_destination_filtering: still_required
data_scope: synthetic-nonproduction
valid_until_utc: "2026-12-05T00:00:00Z"
compensating_controls:
  - workload_credentials_scoped
  - destination_and_tls_validation
  - proxy_and_app_audit
  - no_unapproved_direct_route
rollback_test_required: true
```

Key takeaway: **bypassing TLS payload inspection** may be necessary, yet **does not mean bypassing destination allowlists, user/workload identity, network firewalls, and auditing**.

### 22.3. Exception lifecycle

1. Owner describes business need and why existing paths are insufficient.
2. Security/network teams assess the threat model and traffic/data types.
3. Select the **smallest scope**: source workload/device, destination, port, protocol, environment, account, time.
4. Select compensating controls if payload is uninspected: app DLP, tenant restrictions, IAM, audit.
5. Test valid allow, deny for other sources/destinations, and direct-path bypass.
6. Create the rule with expiry/owner/ticket and policy revision.
7. Monitor traffic usage, domain/CDN changes, and false positives.
8. Alert automatically near expiry; revoke at end and verify the rule is actually removed.
9. Archive audits and update templates/IaC if the exception reflects an approved long-term need.

## 23. Safe rollout: observe → restrict → enforce

### 23.1. Design phase

- Build service dependency graphs, source identities, and data classifications.
- Tag security-critical services: IdP, DNS, MDM, EDR, SIEM, certificates, registries, backups.
- Identify routes/direct paths and IPv4/IPv6 endpoints.
- Choose centralized proxy/firewall tiers and HA/performance targets.
- Define log data minimization, privacy, and retention.
- Identify apps/protocols incompatible with proxies.
- Define per-environment baselines; never copy dev allowlists to prod.

### 23.2. Report-only/simulate phase

- Collect authorized DNS/host/cloud/CNI flow logs and proxy metadata.
- Compare observed destinations against policy intent.
- Measure shares of non-proxied or unattributable traffic.
- Check SaaS/CDN changes and protocols like UDP/443, DoH.
- Do not turn on bulk TLS inspection without permission and impact reviews.
- Test proxy auth, quotas, certificate trust, and application compatibility.
- Create time-bound exceptions for legitimate traffic not yet described by policy.

### 23.3. Ring-based enforcement phase

- Start with lab/staging and workload groups with clear rollback.
- Place firewall rules to **force** HTTP(S) through the approved proxy.
- Allow other direct protocols via explicit allowlists.
- Verify DNS and security update services remain operational.
- Run negative egress tests from the exact source zone.
- Expand canaries by impact tier, monitoring 4xx/5xx, TLS, DNS, QUIC, and app SLOs.
- Check hostNetwork, alternate routes, IPv6, and failover regions.
- Perform post-deploy audits, policy drift alerts, and test-exception revocations.

### 23.4. Stop/rollback criteria

Halt promotion when:

- Out-of-policy direct Internet paths remain reachable.
- Sensitive data/service egress is allowed with overly broad scope.
- IdP/DNS/EDR/MDM/log pipelines lose availability.
- Proxy authentication or TLS server verification is disabled.
- CNI/firewall fails to enforce egress despite policy declarations.
- Cloud route failover creates a bypass.
- Unreasonable DLP blocks break business-critical functions without remediation.
- Required negative tests lack evidence; **INCONCLUSIVE** cases must be investigated, never treated as PASS.

Rollback should **restore legitimate business flows while retaining high-risk restrictions**, rather than disabling all firewall/proxy/DLP controls.

## 24. Preflight and reading configuration evidence

### 24.1. Separating declared, observed, and enforced state

| Level | Question | Evidence | Not yet proven |
|---|---|---|---|
| **Declared** | How are firewall/proxy/network policies defined? | IaC, routing tables, Proxy PAC, SWG rule exports, NetworkPolicy YAML | Has runtime loaded the policy? |
| **Observed** | What are the actual routes, sockets, attachments, and client proxy settings? | Host/cloud inventories, proxy session tables, `docker inspect`, `kubectl get` | Are flows blocked at the source? |
| **Enforced** | Does real traffic from the source zone get allowed/denied properly? | Positive/negative probes, firewall counters, CNI/PEP logs, app logs | Are all untested paths safe? |

An accurate review cannot mark "full PASS" merely because YAML `default_action: deny` looks right. Nor can it mark "firewall FAIL" just because of HTTP 403: 403 may indicate **application authorization** working properly.

### 24.2. Read-only commands on a Linux lab

```bash
# Run only on authorized LAB hosts/VMs.
# These commands read routes and sockets; they do not alter the firewall.
ip route
ip -6 route
ss -lnt
ss -lnu

# Inspect running firewall BACKEND if authorized.
sudo iptables -S
sudo iptables -t nat -S
sudo nft list ruleset
```

**Warning:** Never run `iptables -F`, `nft flush ruleset`, disable firewalls, or enable `ip_forward` to "test" without change control. `iptables` and `nftables` can coexist under different backends; inspecting one ruleset may not reveal the entire datapath.

### 24.3. Inspecting containers and Kubernetes

```bash
# Docker Engine LAB:
docker ps --format "table {{.Names}}\t{{.Ports}}\t{{.Networks}}"
docker network inspect NETWORK_NAME

# Kubernetes namespace with read permission:
kubectl get pods -n orders -o wide
kubectl get services -n orders
kubectl get networkpolicies -n orders
kubectl describe networkpolicy orders-egress-allow-essential -n orders
```

Use only where resources match those names. A network policy manifest does not prove the CNI enforces it; test from a Pod with matching namespace/labels and inspect the decision point.

### 24.4. Testing explicit proxy with a lab endpoint

Suppose a lab app has a team-controlled HTTPS endpoint and lab CA:

```bash
# Test only against authorized LAB proxies and endpoints.
curl --proxy http://127.0.0.1:3128 \
  --cacert ./lab-ca.pem \
  --connect-timeout 3 --max-time 10 \
  https://approved.lab.example.test/health
```

Condition: the proxy listener must actually be running on lab loopback with team-configured hostname/CA. If no lab proxy/endpoint exists, **do not run** and mark the test N/A.

An HTTP 200 result through the proxy only proves **the allow path worked on that attempt**; it does not prove direct egress is blocked. A separate negative test from the **same source** to a denied test destination with enforcement logs is required.

### 24.5. Notes when testing HTTP CONNECT

An explicit proxy may reject because:

- Client authentication is missing.
- CONNECT destination/port is not in the allowlist.
- Proxy DNS cannot resolve the origin.
- Policy requires TLS inspection incompatible with the app.
- Upstream TCP/TLS fails.
- Proxy is overloaded or failing over.
- SaaS uses certificate pinning/QUIC beyond proxy capability.
- Cloud firewall blocks the proxy-to-origin leg.

Distinguish **proxy refused to open tunnel**, **tunnel opened but TLS failed**, **TLS succeeded but HTTP 401/403**, and **DLP blocked content**. They require different remediation actions.

## 25. Offline policy lab: simulating firewall, proxy, and DLP

### 25.1. Lab rules

The Python lab below **processes only in-memory records**, opens no sockets, modifies no firewalls, accesses no real DNS or content, calls no SaaS/cloud, and sends no data outward.

Intent:

1. Sources must have **verified identity**.
2. Destination/transport/port must belong to the source's allowlist.
3. Web egress to Internet/SaaS must traverse the approved proxy, except dedicated private endpoints.
4. DNS goes only to approved resolvers.
5. Sensitive data must not be sent to destinations unapproved for that data class.
6. High-confidence DLP blocks must deny, while absent visibility must **explicitly state the limitation** rather than claiming "safe."
7. Unknown sources or destinations are denied by default.
8. An allowed flow does not mean end-user/app IAM authorization has passed.

### 25.2. Pure-data Python code

```python
from dataclasses import dataclass
from typing import FrozenSet, Tuple

# All .lab.example values are synthetic.
# Each rule consists of (hostname, protocol, port).
EGRESS_ALLOW: dict[str, FrozenSet[Tuple[str, str, int]]] = {
    "orders-api": frozenset({
        ("payments.lab.example", "tcp", 443),
        ("secrets.private.lab.example", "tcp", 443),
        ("resolver.lab.example", "udp", 53),
        ("resolver.lab.example", "tcp", 53),
    }),
    "ci-builder": frozenset({
        ("packages.lab.example", "tcp", 443),
        ("resolver.lab.example", "udp", 53),
    }),
    "employee-managed": frozenset({
        ("saas.lab.example", "tcp", 443),
        ("resolver.lab.example", "udp", 53),
    }),
}

# Destinations eligible to receive restricted data in the lab use case.
RESTRICTED_DATA_SINKS = frozenset({
    "payments.lab.example",
    "secrets.private.lab.example",
})

# Explicitly approved internal/direct paths.
DIRECT_ALLOW = frozenset({
    "secrets.private.lab.example",
    "resolver.lab.example",
})

@dataclass(frozen=True)
class Flow:
    source: str
    identity_verified: bool
    destination: str
    protocol: str
    port: int
    via_approved_proxy: bool
    data_label: str = "unknown"
    dlp_verdict: str = "NOT_APPLICABLE"

def decide(flow: Flow):
    if not flow.identity_verified:
        return "DENY_IDENTITY"

    allowed = EGRESS_ALLOW.get(flow.source)
    if allowed is None:
        return "DENY_UNKNOWN_SOURCE"

    key = (flow.destination, flow.protocol, flow.port)
    if key not in allowed:
        return "DENY_DESTINATION"

    # Simulate blocking all direct web paths except approved private/DNS.
    if (flow.destination not in DIRECT_ALLOW
            and not flow.via_approved_proxy):
        return "DENY_PROXY_BYPASS"

    if flow.dlp_verdict == "BLOCK":
        return "DENY_DLP"

    # Data label is a trusted input IN THIS MODEL.
    if (flow.data_label == "restricted"
            and flow.destination not in RESTRICTED_DATA_SINKS):
        return "DENY_DATA_DESTINATION"

    # If content needs inspection but pipeline errors, do not auto-PASS.
    if (flow.data_label in {"confidential", "restricted"}
            and flow.dlp_verdict == "UNAVAILABLE"):
        return "REVIEW_DLP_UNAVAILABLE"

    return "ALLOW"

def make(source, destination, protocol, port, via_proxy, **kwargs):
    return Flow(
        source=source,
        identity_verified=kwargs.pop("identity_verified", True),
        destination=destination,
        protocol=protocol,
        port=port,
        via_approved_proxy=via_proxy,
        **kwargs,
    )

cases = [
    (
        make("orders-api", "payments.lab.example",
             "tcp", 443, True, data_label="restricted"),
        "ALLOW",
    ),
    (
        make("orders-api", "payments.lab.example",
             "tcp", 443, False),
        "DENY_PROXY_BYPASS",
    ),
    (
        make("orders-api", "unknown.lab.example",
             "tcp", 443, True),
        "DENY_DESTINATION",
    ),
    (
        make("orders-api", "resolver.lab.example",
             "udp", 53, False),
        "ALLOW",
    ),
    (
        make("orders-api", "resolver.lab.example",
             "tcp", 53, False),
        "ALLOW",
    ),
    (
        make("orders-api", "resolver.lab.example",
             "tcp", 853, False),
        "DENY_DESTINATION",
    ),
    (
        make("orders-api", "secrets.private.lab.example",
             "tcp", 443, False),
        "ALLOW",
    ),
    (
        make("ci-builder", "packages.lab.example",
             "tcp", 443, True),
        "ALLOW",
    ),
    (
        make("ci-builder", "packages.lab.example",
             "tcp", 443, False),
        "DENY_PROXY_BYPASS",
    ),
    (
        make("employee-managed", "saas.lab.example",
             "tcp", 443, True, data_label="restricted"),
        "DENY_DATA_DESTINATION",
    ),
    (
        make("employee-managed", "saas.lab.example",
             "tcp", 443, True, dlp_verdict="BLOCK"),
        "DENY_DLP",
    ),
    (
        make("employee-managed", "saas.lab.example",
             "tcp", 443, True, data_label="confidential",
             dlp_verdict="UNAVAILABLE"),
        "REVIEW_DLP_UNAVAILABLE",
    ),
    (
        make("employee-managed", "saas.lab.example",
             "tcp", 443, True, data_label="internal",
             dlp_verdict="PASS"),
        "ALLOW",
    ),
    (
        make("employee-managed", "saas.lab.example",
             "tcp", 443, True, identity_verified=False),
        "DENY_IDENTITY",
    ),
    (
        make("unknown-worker", "saas.lab.example",
             "tcp", 443, True),
        "DENY_UNKNOWN_SOURCE",
    ),
    (
        make("employee-managed", "saas.lab.example",
             "udp", 443, True),
        "DENY_DESTINATION",
    ),
]

for i, (flow, expected) in enumerate(cases, 1):
    observed = decide(flow)
    assert observed == expected, (
        i, flow, observed, expected
    )
    print(i, observed)
```

Expected: **16 assertions pass** when executed in a suitable Python environment (not executed during content authoring). Meaning:

- Orders API reaches only required destinations; public HTTP(S) goes via the approved proxy.
- Approved DNS resolver is explicitly allowed; TCP/853 is not open by default.
- Secrets private endpoint is a valid scoped direct exception.
- DLP blocks or restricted data sent to unapproved SaaS are denied.
- Unavailable DLP inspection for content needing checks yields **review**, rather than falsely reporting "inspected safe."
- Unauthenticated or unknown sources are denied.
- UDP/443 is not implicitly allowed just because TCP/443 is allowed.

### 25.3. What the code does not simulate

- **Identity authenticity**: a boolean flag is an assumption, lacking mTLS/OIDC/attestation.
- **Data label truth**: apps may mislabel data or encrypt/transform payloads.
- **DNS/CIDR/rebinding**: hostnames in code are strings without real resolution.
- **CONNECT authority vs TLS destination**, ECH, CDN co-hosting, and redirects.
- **Proxy inspection visibility**: DLP verdicts are supplied as synthetic inputs.
- **Routing, NAT, conntrack, IPv6, QUIC, alternate paths**, or packet loss.
- **Cloud IAM/business authorization**: an allowed flow does not prove the resource API is permitted.
- **Real data exfiltration**: no actual data/network transfer occurs.

Therefore, **passing Python tests is not sufficient proof of production egress controls**. Real-source testing, firewall/proxy/CNI logs, and out-of-assumption paths must be verified.

### 25.4. Extended exercises

1. Add IPv4/IPv6 and rules blocking `::/0` for unauthorized workloads.
2. Simulate HTTPS through a CONNECT tunnel without payload inspection.
3. Add an `approved_saas_tenant` condition, not just domain.
4. Change egress rules when a source service account is revoked.
5. Add a short-lived exception with owner/expiry and a single port.
6. Add user role, device posture, and app sensitivity.
7. Add `content_visible` to separate DLP BLOCK from no observation.
8. Add a rule blocking `restricted` uploads to generic SaaS even when the domain is allowed.
9. Simulate proxy outage: high-risk denied, low-risk limited/cached within TTL.
10. Add a direct cloud private endpoint with authenticated IAM.
11. Simulate DNS rebinding: approved domain returning a link-local IP.
12. Add post-NAT IP and correlation ID to trace the real Pod/source.
13. Add QUIC/UDP and DoH/DoT policies.
14. Distinguish trusted proxy-authenticated clients from self-asserted headers.
15. Add a test "proxy policy allows yet origin TLS cert is invalid" to separate layers.
16. Simulate an active session persisting after policy denies new connections.
17. Add replicated proxy instances with differing policy versions.
18. Add an audit event containing data classification without payloads/tokens.

## 26. Network egress and DLP acceptance matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | Private app calls approved proxy | ALLOW |
| T02 | Private app calls Internet HTTPS directly | DENY |
| T03 | Unknown workload calls proxy | DENY if identity missing |
| T04 | Approved workload calls proxy with wrong user/service principal | DENY |
| T05 | Client has no proxy configured while direct route is blocked | DENY |
| T06 | Proxy opens CONNECT to approved domain TCP/443 | ALLOW per proxy policy |
| T07 | Proxy opens CONNECT to unapproved hostname | DENY |
| T08 | Proxy attempts CONNECT to out-of-policy admin/control plane | DENY |
| T09 | Proxy requested hostname and resolved IP conflict with allowlist | DENY/RECHECK |
| T10 | SaaS domain allowed, yet unapproved personal tenant | DENY at tenant-aware control |
| T11 | Partner API hostname valid, yet TLS server cert mismatch | DENY |
| T12 | Client uses `--insecure` in app build/test | Does NOT count as TLS validation PASS |
| T13 | "Restricted" data uploaded to approved business API | ALLOW only when scope/auth and data policy pass |
| T14 | Restricted file uploaded to personal cloud storage | BLOCK by DLP/tenant policy |
| T15 | Token/private key appears in upload, high-confidence DLP hit | BLOCK + security alert |
| T16 | DLP classifier unavailable for mandatory-inspect data class | BLOCK/REVIEW per high-risk policy |
| T17 | Unencrypted-tunnel HTTPS CONNECT reports "full content inspected" | FAIL telemetry correctness |
| T18 | Inspection bypass exception only for approved target | ALLOW transport, still enforce network/identity |
| T19 | Unapproved wildcard CDN destination | DENY |
| T20 | Approved CDN IP changes after TTL | No unnecessary outage; validation policy stays intact |
| T21 | FQDN resolves to unauthorized loopback/private/link-local | DENY |
| T22 | Direct IP literal bypasses DNS rule | DENY per network controls |
| T23 | DNS approved resolver UDP/53 | ALLOW |
| T24 | DNS approved resolver TCP/53 | ALLOW when required |
| T25 | DNS unapproved resolver | DENY |
| T26 | Arbitrary DoT TCP/853 | DENY per policy |
| T27 | Arbitrary DoH over HTTPS | No control bypass; L7/endpoint coverage exists |
| T28 | Egress IPv4 direct TCP/443 | DENY outside policy |
| T29 | Egress IPv6 direct TCP/443 | Equivalent DENY |
| T30 | Egress IPv6 UDP/443 | DENY if unapproved |
| T31 | QUIC HTTP/3 to approved proxy/egress solution | ALLOW only when product supports policy |
| T32 | Proxy-only TCP policy while app tries direct UDP/443 | DENY |
| T33 | Private database calls public file-sharing service | DENY |
| T34 | Database backup to approved target | ALLOW with app/backup auth |
| T35 | API→cloud secrets private endpoint | ALLOW with right identity/IAM |
| T36 | API→cloud metadata outside use case | DENY per provider controls |
| T37 | SSRF mock endpoint to internal admin | DENY |
| T38 | App URL redirect from public to private IP | DENY at destination validation |
| T39 | Managed employee device via SWG to sanctioned SaaS | ALLOW if user policy passes |
| T40 | Unmanaged BYOD to sensitive resource | DENY/VDI limited per policy |
| T41 | CI runner to approved package registry | ALLOW |
| T42 | CI runner to arbitrary Internet | DENY |
| T43 | Kubernetes Pod NetworkPolicy has exact selectors | PASS static + runtime matching |
| T44 | CNI lacks egress support/enforcement | BLOCK release |
| T45 | Another NetworkPolicy allows all egress | Additive policy gap detected |
| T46 | HostNetwork Pod bypasses egress gateway | Detected, blocked, or approved exception |
| T47 | Mesh egress gateway object exists while direct pod route remains | BLOCK if proxy mandatory |
| T48 | Node pulls container image despite Pod egress deny | Do not confuse node path with Pod policy |
| T49 | Cloud NAT gateway has route without firewall | Do not mark default deny PASS |
| T50 | Cloud secondary subnet/router exits Internet outside inspection path | DENY or policy parity |
| T51 | Cloud private link/cross-account route | Enforce source/destination least privilege |
| T52 | Proxy instance holds stale policy after rollout | Detect drift, do not promote |
| T53 | Proxy AZ failover | Legitimate allow flows continue, deny still enforces |
| T54 | Proxy auth provider outage | Resource-appropriate fail behavior, not allow all |
| T55 | DNS/proxy bootstrap deadlock | Scoped recovery path exists |
| T56 | EDR/MDM update endpoints after egress deny | ALLOW legitimate dependencies |
| T57 | Proxy logs leak bearer token | BLOCK writing raw credentials |
| T58 | Exfil alert on high-volume upload | Correlate DLP, data classification, and business context |
| T59 | Active flow persists after denying new connections | Check session/conntrack policy separately |
| T60 | Unauthorized user tries editing egress policy | RBAC/admission DENY and audit |
| T61 | Expired exception | Rule actually removed, negative test PASS |
| T62 | Exception bypasses only TLS inspection | Destination filtering/identity still enforced |
| T63 | Prod and DR egress rules | Parity and failover tests PASS |
| T64 | Service health fails so negative probe times out | INCONCLUSIVE; do not treat as deny PASS |
| T65 | Direct proxy-bypass negative + authorized proxy positive | Evidence for both allow/deny |
| T66 | Proxy CA rotation | TLS origin validation and client trust remain intact |
| T67 | DLP false positive on backup workload | Review/adjust right scope, do not disable all |
| T68 | Sensitive SaaS API has invalid download/export permission | Application/CASB authorization DENY |
| T69 | Proxy logs right source principal despite shared NAT IP | Attribution PASS per system |
| T70 | CI report contains no secrets and includes policy/image revision | Audit PASS |

The **70 test cases** matrix is a design framework. Execute only tests appropriate to your environment and permissions; mark `N/A` with justification for IPv6/QUIC/mesh when absent. In particular, **a negative test timing out because the origin is down is not firewall DENY evidence**.

## 27. Troubleshooting: when traffic is blocked or policy is bypassed

### 27.1. Isolating symptoms by layer

| Symptom | What to check | What not to rush to do |
|---|---|---|
| Proxy returns HTTP 407 | Proxy authentication/credentials/SSO | Open direct Internet route |
| Proxy returns 403 by policy | Client identity, destination category, exception | Disable entire proxy ACL |
| HTTP 502/504 | Proxy-to-origin DNS/TCP/TLS, health, timeouts | Allow all hostnames |
| TLS certificate warning | Inspection CA, origin CA/SAN, SNI, pinning | Use `--insecure` for acceptance |
| DNS failure | Resolver allowlist, policy, NodeLocalDNS, UDP/TCP egress | Allow UDP/53 to any IP |
| App fails only when using proxy | Proxy protocol support, CONNECT port, client config | Switch app to broad egress |
| HTTP works, QUIC fails | UDP/443/proxy support, fallback | Enable UDP/443 to all targets |
| IPv4 works, IPv6 fails | IPv6 route/proxy/firewall, AAAA | Disable IPv6 without review |
| CNI policy exists yet Pod goes direct | Label match, additive policies, hostNetwork, datapath | Treat YAML as evidence |
| SSO/token refresh fails | IdP/STS/JWKS endpoints, proxy auth loop | Remove all egress denies |
| DLP false positive | Classifier, source/dest, data label, policy scope | Disable DLP for all traffic |
| SaaS API 401/403 | SaaS identity/IAM/app permissions | Open more firewall ports |
| Proxy traffic blocked yet direct IP works | Route/SG/firewall enforcement | Edit only the proxy list |
| Proxy logs show no traffic | Client uses direct route, logging outage, bypass list | Conclude user sent no data |
| Backup fails when inspection enabled | Certificate pinning, network protocol, DLP policy | Exempt the entire enterprise |
| Long-lived tunnel not blocked | Conntrack, cached grant, proxy session handling | Conclude all deny rules are broken |
| Only DR region exposed | Route/SG/proxy policy drift | Test only the primary region |

### 27.2. Step-by-step debugging order

1. Identify the real workload/device, source zone, user/SA identity, and time window.
2. Identify destination hostname/IP, port/protocol, expected proxy path, and business need.
3. Check client explicit proxy/PAC/agent/mesh config; are there bypass rules?
4. Check DNS and post-resolution destination, IPv4/IPv6.
5. Check network routes/host/cloud firewalls and proxy listeners.
6. Check proxy authentication, CONNECT ACL, and requested authority.
7. Check TLS server identity/cert/pinning/mTLS; do not bypass validation.
8. Check HTTP status, SaaS IAM, CASB, tenant restrictions, and DLP decisions.
9. Check firewall/CNI/proxy counters and app logs by correlation ID.
10. Separate service outage, network deny, TLS failure, proxy policy deny, and app authorization.
11. Make narrow policy changes with review, rollout, and rollback.
12. Test **both positive and negative** after fixing and record evidence.

### 27.3. Controlled deny test with baseline

Example:

```text
Source: Pod orders-api in namespace orders, part of canary.
Destination ALLOW: approved proxy → payments.lab.example:443.
Expected: successful TCP + verified TLS + API health.
Destination DENY: unrelated lab-owned endpoint.
Expected: blocked at egress firewall/proxy.
Evidence: CNI/firewall/proxy decision log + healthy origin control.
Version: policy-commit-abc123.
Result: PASS / BLOCK / INCONCLUSIVE.
```

If the "DENY" destination does not exist or the service is down, the result is only **INCONCLUSIVE**. If the allow flow also fails, the negative path cannot yet be evaluated. Separate **authorization denials** from **transport denials**.

## 28. Runbook when unauthorized egress or suspected data loss is detected

### Phase A — Detection and scoping

1. Record incident ID, source identity, workload/device, tenant, region, and UTC timeline.
2. Identify accessed destination, protocol/port, via proxy or direct path.
3. Distinguish **unapproved attempt, successful connection, successful transfer, DLP alert, and confirmed exfiltration**.
4. Collect proxy/firewall/CNI/cloud flow logs, DNS, and app/SaaS audits per permissions.
5. Check data classification, application resource, SaaS tenant, and business purpose.
6. Determine whether the source is compromised or merely misconfigured/false positive.
7. Check alternative paths: IPv6, UDP, secondary regions, VPN, private links, NodePort/hostNetwork.
8. Assess availability impact of immediately blocking the entire source network.

### Phase B — Controlled containment

9. Block unauthorized destination/source paths with a **narrow rule** at the proper PEP.
10. If credentials/IAM are exposed, revoke/rotate per incident runbook and owner authority.
11. If an endpoint/workload is compromised, coordinate with EDR/cluster teams to isolate while preserving evidence.
12. If a cloud bucket/SaaS tenant is misused, use SaaS/IAM/app controls to revoke sharing/access.
13. Do not delete logs or block SIEM/EDR updates during containment.
14. If broad web egress must temporarily be denied, coordinate business continuity and approved emergency paths.
15. Record when the rule was deployed **and actually enforced**, not merely ticketed.
16. Separate newly denied sessions from existing tunnels/connections; terminate active sessions when necessary.

### Phase C — Investigation and recovery

17. Inspect object metadata and log/data-transfer evidence to determine **whether exfil actually occurred**.
18. Check DLP classifier confidence, encryption visibility, and false-positive cases.
19. Determine root cause: overly broad allowlist, shared CDN/IP, proxy bypass, network route, IAM, SSRF, user error.
20. Update flow matrices and owner/exception policies.
21. Restore essential services with narrow scope and proper TLS validation.
22. Run deny tests on the incident path and allow tests on business dependencies.
23. Check DR/IPv6/UDP/direct-path parity and monitoring.
24. Record post-incident timeline, evidence refs, policy revisions, revoked credentials, and privacy/legal notifications per regulations.

**A "large upload" log record does not prove sensitive data was stolen.** Conversely, absence of a DLP alert **does not prove no exfiltration occurred**, especially with uninspected encrypted tunnels. Evaluate based on evidence and triage status.

## 29. Common anti-patterns

| Anti-pattern | Why dangerous | Replacement |
|---|---|---|
| "We have a NAT gateway so egress is controlled" | NAT is not an FQDN/data firewall | Route through PEP; enforce firewall/identity |
| Allowing TCP/443 to `0.0.0.0/0` | HTTPS to any destination | Scoped destinations/proxy |
| Blocking only HTTP 80 | HTTPS/QUIC/UDP paths remain | Dual-stack, protocol-aware policy |
| Setting `HTTPS_PROXY` and assuming mandatory | Direct route stays open | Firewall denies direct web egress |
| DNS sinkhole only | Clients use direct IP/DoH/DoT | Network & proxy enforcement |
| Blindly trusting requested CONNECT hostname | Does not verify real server/domain | Resolve/verify origin, anti-rebinding |
| Allowing entire CDN IP ranges | Many tenants share IPs | Tenant-aware proxy/CASB |
| TLS tunnel reported as full-content DLP | Payload is unseen | Honest visibility classification |
| Enabling full TLS inspection by default | Privacy, pinning, mTLS, and availability | Legal review, scoped inspection |
| Disabling app certificate verification | Enables MITM or wrong server | CA/trust and hostname verification |
| Ignoring QUIC because "HTTPS is TCP/443" | UDP/443 takes separate route | QUIC policy/testing or controlled fallback |
| Forgetting IPv6 | Alternate direct path | IPv4/IPv6 parity |
| Unauthenticated open relay proxy | Unauthorized Internet pivot | Client auth + CONNECT ACL |
| Shared proxy auth across teams | Attribution lost | Verified user/workload identity |
| Static IPs only for dynamic SaaS | Drift/outage or overbroad prefixes | Dynamic vendor-aware controls |
| DLP regex = data policy | False positives/negatives | Data classification + context |
| Skipping IAM because DLP sees content | Legitimate apps can still export wrongly | App auth/RBAC/tenant restrictions |
| Omitting DNS after default deny | App outage | Scoped resolver rules |
| Accidentally blocking EDR/MDM/IdP | Loss of security telemetry/auth | Critical dependency allowlist |
| Assuming NetworkPolicy manifest suffices | CNI may not enforce; additive rules | Runtime flow tests |
| Mesh egress gateway without blocking direct | Sidecar bypass/hostNetwork | Route/firewall controls |
| Cloud SG for IPv4 only | IPv6 remains open | Dual-stack inventory/tests |
| Fail-open proxy on DLP failure | Unrestricted data egress | Resource-specific fail behavior |
| Single centralized proxy instance | Single point of failure | HA, capacity, DR |
| DLP logging raw confidential files | Creates a new leak store | Minimal evidence/RBAC/retention |
| Indefinite wildcard exceptions | Policy erodes over time | Owner/scope/expiry/audit |
| Negative probe timeout = firewall PASS | Origin down or DNS failure | Healthy positive + PEP deny log |
| Testing only primary AZ canary | DR/secondary route bypass | Failover path parity tests |
| Removing rules when logs are missing | No enforcement evidence | Monitoring and SIEM pipeline |

## 30. Review questions and answers

**Question 1 — NAT vs firewall.** A workload routes through a NAT gateway. Can we conclude all egress is filtered by FQDN and data?

**Answer:** No. NAT translates source addresses; separate firewalls/proxies/DLP and app controls are needed depending on the goal.

**Question 2 — TLS CONNECT.** A proxy tunnels HTTPS via CONNECT without decrypting. Can it see request bodies/file uploads?

**Answer:** No, in a pure tunnel model. The proxy sees the request target and appropriate metadata, and does not automatically provide full-content DLP.

**Question 3 — Proxy bypass.** A server sets `HTTPS_PROXY` while still having a direct route to the Internet. Risk?

**Answer:** Processes/clients can ignore proxy variables. Network firewalls must block direct paths outside approved exceptions.

**Question 4 — Port 443.** Does allowing all outbound TCP/443 mean only business HTTPS is allowed?

**Answer:** No. TCP/443 can reach arbitrary origins or non-business HTTPS services; policies by identity/destination and application layers are required.

**Question 5 — Domain allowlist.** A storage SaaS shares one domain across corporate and personal accounts. Is allowing the domain enough to prevent leaks?

**Answer:** No. Tenant/account restrictions, API authorization, and DLP/CASB where appropriate are needed.

**Question 6 — DNS.** Does blocking a hostname at DNS block direct IPs or DoH?

**Answer:** No. Network/endpoint/proxy controls are needed against unapproved DNS and direct IP paths.

**Question 7 — IPv6.** IPv4 firewall is default deny, yet a VM has IPv6 egress. Is it secure?

**Answer:** Not yet. Policies and tests are required for IPv6 routes/listeners.

**Question 8 — QUIC.** A proxy handles only HTTPS/TCP. Clients use UDP/443; what must be done?

**Answer:** Design QUIC-aware controls or block direct UDP/443 per policy; test fallback/availability.

**Question 9 — TLS inspection.** Is enabling a proxy inspection CA for every client always feasible?

**Answer:** No. Pinning/mTLS/QUIC, legal, privacy, and platform constraints may prevent it; use scoped inspection and compensating controls.

**Question 10 — Origin verification.** When a proxy terminates TLS and reconnects to the origin, must it verify the origin certificate?

**Answer:** Yes. Never use trust-all/`--insecure` to mask errors.

**Question 11 — NetworkPolicy.** One egress policy allows only the proxy; another policy allows `0.0.0.0/0`. Result?

**Answer:** Standard NetworkPolicy has additive allow semantics; the other policy opens egress. Evaluate the effective policy set.

**Question 12 — Service mesh.** Does creating an egress gateway object block all outbound from Pods?

**Answer:** No. Routing/capture and firewall controls are needed; hostNetwork/unmeshed Pods can take other paths.

**Question 13 — Cloud private endpoint.** An API calls secrets over a private endpoint. Is cloud IAM still needed?

**Answer:** Yes. Private connectivity does not grant permission to read every secret/resource.

**Question 14 — NAT source IP.** One public IP serves 500 workloads. Is it enough to identify which workload uploaded a file?

**Answer:** No. Pre-NAT attribution, proxy auth/workload identity, and correlated logs are required.

**Question 15 — DLP.** DLP finds no secrets inside an uninspected TLS tunnel. Can we declare the content clean?

**Answer:** No. That may simply be a visibility gap. Explicitly record the inspection mode and other controls.

**Question 16 — DLP false positive.** A legitimate backup is blocked by a regex. Should DLP be disabled organization-wide?

**Answer:** No. Review data classification, evidence, and rule scope; create a narrow exception if needed.

**Question 17 — CDN.** A vendor rotates IPs after DNS TTL. How to handle?

**Answer:** Use vendor endpoint controls, proxy domain policies with target verification, and monitor updates; avoid overly broad CIDRs or unmaintained hardcoded IPs.

**Question 18 — SSRF.** An app blocks only `127.0.0.1`. Are metadata/loopback/private targets adequately protected?

**Answer:** Not yet. URL canonicalization, redirect/DNS/IP validation, routing/firewalls, and provider-specific metadata controls are required.

**Question 19 — Source identity.** Is Pod label `app=orders` equivalent to verifying workload identity via mTLS?

**Answer:** No. A label is policy-selection metadata; verified workload identity is a separate authentication step.

**Question 20 — Error 407.** The proxy returns 407. Should we open direct Internet so the app works?

**Answer:** No. 407 indicates a proxy auth issue; fix credentials/SSO/config per permissions.

**Question 21 — Deny test.** Connecting to a prohibited target times out, yet the target is also down. Is it PASS?

**Answer:** INCONCLUSIVE. Positive health controls and PEP logs/counters proving the deny are required.

**Question 22 — DLP evidence.** The proxy logs raw Authorization tokens or entire sensitive files. Is this safe?

**Answer:** No. This creates a new data/credential leak source; redaction, retention, and RBAC are needed.

**Question 23 — Failover.** One proxy AZ fails and traffic automatically goes directly to the Internet. Is this good HA?

**Answer:** No, if it violates egress policy. Failover must preserve enforcement parity or fail according to risk policy.

**Question 24 — Exception.** An app must disable TLS inspection due to pinning. May we open TCP/443 to all destinations?

**Answer:** No. Exempt payload inspection only for that exact app/destination while still enforcing destination/TLS identity/auth and auditing.

**Question 25 — Data governance.** Does blocking all file-sharing domains replace application-level export authorization?

**Answer:** No. Internal apps or approved SaaS can still export improperly; classification, tenant/role restrictions, and DLP are needed.

**Question 26 — DNS outage.** After default deny, an agent cannot fetch certificates or IdP tokens. First step?

**Answer:** Inspect DNS/IdP/CA/proxy-auth dependencies and routes; add scoped allows rather than opening arbitrary Internet.

**Question 27 — Incident.** Proxy logs show a blocked connection attempt. Can we conclude data exfil succeeded?

**Answer:** No. Distinguish attempted traffic, successful connection, transfer, and confirmed data leakage.

**Question 28 — Access to private.** Are private IP destinations trusted by default and exempt from egress filtering?

**Answer:** No. Internal/cross-account/metadata/partner endpoints have their own trust boundaries and risks.

**Question 29 — Monitoring.** No proxy logs appear for a workload. Can we conclude the workload has no egress?

**Answer:** No. It could use a direct path, suffer a log pipeline outage, or use another protocol; inspect network flows and routing.

**Question 30 — Proof.** CI shows a deny-all firewall YAML; does that prove production enforces it?

**Answer:** No. Verify declared, observed, and effective data paths, the right policy revision, and positive/negative tests.

## 31. Design and operations checklist

- [ ] Inventory of source zones, workloads/devices, owners, and business egress dependencies exists.
- [ ] Matrix of source identity → destination/service/tenant → protocol/port → decision exists.
- [ ] Internet egress is distinguished from private/cross-VPC/partner/metadata traffic.
- [ ] Exact enforcement points are defined for L3/L4 firewalls, HTTP(S) proxies, SaaS/DLP, and app IAM.
- [ ] NAT gateways or fixed public IPs are not treated as egress default deny.
- [ ] Web egress traverses an approved proxy/SWG when required by policy.
- [ ] Direct client web egress is blocked at the firewall/network path, not merely via proxy variables.
- [ ] Proxy listeners cannot act as open relays; client authentication/ACLs are valid.
- [ ] Proxy CONNECT destinations/ports are policy-restricted, not allow-all.
- [ ] Proxy-to-origin verifies certificates/hostnames and never uses trust-all.
- [ ] SNI/CONNECT/DNS hostnames are not treated as absolute proof of SaaS tenant.
- [ ] DNS goes only through approved resolvers; DoH/DoT/direct-IP bypasses are assessed.
- [ ] FQDN allowlists handle TTL/CDN/IP sharing/rebinding and resolved-address validation.
- [ ] SaaS tenant restrictions and API authorization are designed for shared domains.
- [ ] Equivalent IPv4/IPv6 policies exist, including alternate routes/interfaces.
- [ ] UDP/QUIC/HTTP3/MASQUE traffic is controlled or intentionally blocked by policy.
- [ ] ICMPv6 is not arbitrarily blocked in ways that break required network functions.
- [ ] TLS inspection applies only within approved scope, with root CA/key protection and privacy review.
- [ ] Certificate pinning/mTLS is never "fixed" by disabling TLS verification.
- [ ] Paths without payload inspection still enforce identity/destination/network controls.
- [ ] Data classification/tenant/user role and DLP have clear purposes, owners, and false-positive handling.
- [ ] Full DLP is never claimed when only CONNECT tunnel metadata is visible.
- [ ] Endpoints/remote devices/BYOD have appropriate controls when off the corporate network.
- [ ] Kubernetes NetworkPolicy/CNI/mesh egress controls have real enforcement tests.
- [ ] No unapproved hostNetwork/unmeshed Pod or cloud route bypasses exist.
- [ ] Node image pulls, Pod egress, and cloud managed service egress are distinguished.
- [ ] Cloud NAT, firewalls, proxies, private endpoints, and IAM are all verified.
- [ ] Network routes, UDRs, cloud SG/NSGs, and cross-region failover paths are inventoried.
- [ ] SSRF, metadata, loopback, link-local, and private CIDR paths are constrained per need.
- [ ] Dependencies such as DNS, IdP, EDR, MDM, CA, registries, backups, and telemetry work after deny.
- [ ] Proxy/SWG HA, capacity, port exhaustion, and policy replication are measured/tested.
- [ ] Fail-open/fail-closed behavior is defined by resource risk with remediation/emergency paths.
- [ ] Logs distinguish network denies, proxy auth, TLS errors, DLP verdicts, and app 401/403.
- [ ] Correlation from source workload/user through proxy/NAT includes UTC timestamps and policy revisions.
- [ ] Raw credentials, sensitive file contents, or excessive personal data are not logged.
- [ ] KPIs cover bypasses, DLP, visibility, IPv6/UDP, availability, drift, and incident containment.
- [ ] Every exception has scope/owner/approver/expiry and compensating controls.
- [ ] Positive business traffic is tested from the exact source zone.
- [ ] Negative tests cover direct egress, unapproved destinations, cross-tenant, and DNS bypass.
- [ ] Negative tests include PEP/flow evidence and healthy positive controls.
- [ ] Canary/DR/HA are tested during proxy/firewall policy rollouts and TLS inspection CA changes.
- [ ] Content is never marked safe just because DLP did not alert when visibility is absent.
- [ ] Incident runbooks distinguish attempts, data transfers, confirmed exfil, and false positives.
- [ ] Specialized Academic Content QA is performed as a separate step prior to publication.

## 32. References

- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): policy design, network flow filtering, and firewall governance.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): resource-based access, identity, and policy enforcement.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): least privilege, auditing, information flow enforcement, and data protection.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container networking, runtime risk, and policy.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress rules, additive semantics, and CNI limitations.
- [Istio — Egress Traffic](https://istio.io/latest/docs/tasks/traffic-management/egress/): egress gateway/ServiceEntry patterns and configuration limits.
- [Docker Docs — Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): Docker-managed firewall/NAT rules and packet paths.
- [AWS — NAT gateways](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-nat-gateway.html): distinguishing outbound NAT from filtering.
- [AWS — AWS Network Firewall](https://docs.aws.amazon.com/network-firewall/latest/developerguide/what-is-aws-network-firewall.html): managed filtering/inspection per product.
- [Microsoft Learn — Azure Firewall](https://learn.microsoft.com/en-us/azure/firewall/overview): network/application policies in Azure.
- [Microsoft Learn — Azure NAT Gateway](https://learn.microsoft.com/en-us/azure/nat-gateway/nat-overview): outbound SNAT.
- [Google Cloud — Cloud NAT overview](https://cloud.google.com/nat/docs/overview): NAT and connectivity scope.
- [Google Cloud — Secure Web Proxy](https://cloud.google.com/secure-web-proxy/docs/overview): web egress controls.
- [OWASP — Server-Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): handling outbound URLs and preventing SSRF.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS/certificate verification and channel security.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, including `CONNECT`.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP/3 over QUIC.
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000): QUIC and UDP transport.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS handshake and channel security.
- [RFC 7858 — DNS over TLS](https://www.rfc-editor.org/rfc/rfc7858): DoT.
- [RFC 8484 — DNS Queries over HTTPS](https://www.rfc-editor.org/rfc/rfc8484): DoH.
- [RFC 1918 — Address Allocation for Private Internets](https://www.rfc-editor.org/rfc/rfc1918): IPv4 private address space.
- **Documentation of the deployed cloud provider/firewall/SWG/CASB/DLP/CNI/mesh:** syntax, licensing/capabilities, routes, and real enforcement must be verified by version, never inferred from product names.
- **Relevant privacy, data protection, and contractual regulations:** apply when observing/blocking/decrypting employee, partner, and SaaS traffic.

**Remember:** **An egress firewall restricts where and how traffic may leave a trust zone; a centralized forward proxy adds policy by client, web destination, and sometimes content; a NAT gateway is only an address-translation mechanism.** Reducing data loss requires combining **default deny with explicit exceptions, unbypassable proxies, DNS/FQDN/SaaS tenant controls, standards-compliant TLS, DLP where visibility exists, identity/IAM, policies for IPv4/IPv6/QUIC, and enforcement verification via positive/negative tests**. A control is only effective on the data paths it actually covers; availability, privacy, HA, and auditing are also mandatory parts of the architecture.
