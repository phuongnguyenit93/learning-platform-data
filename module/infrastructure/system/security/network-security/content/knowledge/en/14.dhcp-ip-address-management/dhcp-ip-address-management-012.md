# Never Use IP as the Sole Identity in DHCP and IP Management

## 1. The Core Problem: IP Shows Where, Not Sufficiently "Who"

An **IP address** is an identifier used in **network-layer routing and packet forwarding**: network devices inspect source/destination addresses and routing tables to deliver traffic to an interface or network endpoint. In security, however, **identity** answers a different question: *which specific user, device, workload, or service is performing this action, how was it authenticated, and what is it authorized to do?*

An IP address can serve as a valuable **contextual signal** for firewalls, ACLs, IDS/IPS, DNS security, VPNs, and monitoring. It **should never be the sole evidence** proving a person signed in, a device is trustworthy, or an application is authorized to access data.

Consider an example:

- At 08:00, employee A's laptop receives `10.20.4.55` via DHCP.
- At 13:00, A disconnects; once the lease is released and returns to the pool, DHCP leases `10.20.4.55` to device B.
- A system logs a connection at 14:00 from `10.20.4.55`.

If the system merely stores "IP `10.20.4.55` belongs to A," the investigation will **blame the wrong person or device**. Knowing who initiated the connection requires **timestamps, lease data, VLAN/subnet/VRF, authenticated identity, network sessions, and access-point logs**.

Second example: hundreds of branch users reach the Internet behind **one public IP via NAT**. The destination website sees one shared source IP, yet behind it sit completely different people, devices, and sessions. Granting administrative rights to that entire public IP is an **overly broad authorization decision**.

> **Principle:** An IP is a **network locator and a session attribute**; access rights must bind to an **authenticated principal** evaluated in **explicit context**. Do not remove IPs from security policies, but never use them as the **sole identity**.

## 2. Distinguishing Address, Identity, Authentication, and Authorization

Commonly conflated terms:

| Concept | Question Answered | Example | Limitation |
|---|---|---|---|
| **IP address / locator** | Which network address carried the packet? | `10.20.4.55`; device IPv6 | Can change, be shared, NATted, or overlap across zones |
| **MAC address** | Which link-layer interface in which L2 domain? | Wi-Fi NIC MAC | Can change/randomize/spoof; never authenticates a human |
| **Device identity** | Which organization-managed device is this? | Device certificate, managed device ID | Requires checking cert lifecycle, enrollment, and device state |
| **User identity** | Who is operating or requesting? | IdP/AD account, subject ID | Must be authenticated; accounts can be shared or compromised |
| **Workload identity** | Which service/process is calling? | Service account, SPIFFE ID, cloud role | Must bind tightly to runtime environment and scoped permissions |
| **Authentication (AuthN)** | Did the principal prove its identity? | 802.1X/EAP-TLS, mTLS, MFA | Authentication success does not grant universal permissions |
| **Authorization (AuthZ)** | What may this principal do on which resource? | Read API A, denied query on DB B | Must evaluate per resource and per action |
| **Session / connection** | When and along which path did this occur? | RADIUS session ID, VPN session, flow 5-tuple | Sessions expire, terminate, or re-establish |
| **IPAM inventory** | How are addresses/subnets allocated and governed? | Prefixes, leases, reservations, owners | Does not verify identity at request time |

Separate three architectural questions:

1. **Reachability:** do routes and network policies allow A to reach B?
2. **Authentication:** who is initiating the connection, backed by what proof?
3. **Authorization:** does that principal have permission to perform that action on B?

A firewall allowing the management subnet to reach HTTPS answers only **part of question one**. The application must still authenticate the session and enforce authorization on every API and object.

### 2.1. Identity Is Not a Single Bare String

Even a username or certificate serial fails if the system neglects to verify **issuer, validity, credential binding, session window, and revocation status**. Security identity is an **evidence-backed attribute bundle**, not a self-asserted label:

```text
principal = {
  kind: user | device | service,
  issuer: identity-provider-or-CA,
  subject: stable-identifier,
  authentication_method: EAP-TLS | OIDC | mTLS | ...,
  credential_state: valid-at-evaluation-time,
  session: authenticated-session-reference,
  context: posture + network + risk + time
}
```

This is a conceptual model, not a vendor config. Even a **stable subject** requires lifecycle governance and issuance controls to prevent reuse or mis-ownership.

## 3. Dynamic DHCP Allocation: Why IPs Are Transient

**Dynamic Host Configuration Protocol (DHCP)** distributes IP settings to clients. In IPv4, initial allocation is typically described as **DORA**:

```mermaid
sequenceDiagram
    participant C as Client
    participant R as DHCP relay (if present)
    participant S as DHCP server
    C->>R: DHCPDISCOVER
    R->>S: Forward request
    S-->>R: DHCPOFFER
    R-->>C: Offer address and config
    C->>R: DHCPREQUEST
    R->>S: Forward request
    S-->>R: DHCPACK
    R-->>C: Lease + config options
```

Without a relay, client and DHCP server communicate directly within the broadcast domain; the relay illustrates cross-network servers. During renewals, clients use shorter flows without repeating full DORA.

A **lease** records that a DHCP server granted address configuration to a client under specific parameters and timeframes. It **does not prove** the human user, application session, or device was fully authenticated.

### 3.1. Lease Fields to Understand

| Field / Source | Meaning | Limitation |
|---|---|---|
| `assigned_ip` | Address allocated | Can be reassigned; may overlap other networks |
| `lease_start`, `lease_end` | Server-recorded lease validity window | Does not prove device used the IP throughout that window |
| `client_identifier` | DHCP client identifier per implementation | May be unstable or untrusted identity |
| `hardware_address` | MAC/hardware address observed in exchange | Can be spoofed or randomized |
| `relay_information` | Relay metadata such as `giaddr`/Option 82 if present | Trustworthy only per topology and relay/switch governance |
| `scope` / `subnet` | Allocation range and associated policy | Identical private IPs can coexist across VRFs/tenants |
| `server_id` | Issuing DHCP server | Vital in multi-server/failover setups |
| `reservation` | Administrative mapping rule | Not equivalent to device authentication |
| `session_binding` | Links lease to 802.1X/NAC/VPN if available | Must point back to an authoritative authentication source |

A **DHCP reservation** by MAC/client ID aids operational stability yet **does not authenticate a device**. An unauthorized device can present an arbitrary MAC if the environment lacks additional access controls.

### 3.2. IP Reuse Is Routine, Not Rare

DHCP pools churn due to lease expirations, client network switches, pool resizing, failovers, device wipes, subnet redesigns, or policy updates. Organizations also run **identical private IPv4 addresses across separate VRFs, VPCs, and tenants**.

Consequently, a lookup key like:

```text
ip_address = "10.20.4.55"
```

is rarely **unique enough** for investigations or authorization. Include **scope, timestamp, recording source, and session context**.

## 4. IPv6 Weakens "One Device = One IP" Even Further

In IPv6, a device often holds **multiple addresses on the same interface**: link-local, global/ULA, temporary privacy addresses, DHCPv6 leases, or static configs depending on the OS.

### 4.1. SLAAC, DHCPv6, and Privacy Addresses

- **SLAAC** lets clients self-configure IPv6 addresses from Router Advertisements (RAs) and protocol rules.
- **DHCPv6** assigns addresses or supplemental settings; not every IPv6 network uses DHCPv6 for addresses.
- **Temporary privacy addresses** generate and rotate to curb long-term tracking via a static interface identifier.
- **Stable interface identifiers** persist longer than temporary ones yet remain insufficient proof of user identity.
- **IPv6 link-local** addresses are link/interface-scoped and cannot serve as network-wide unique keys.

For example, one laptop may simultaneously initiate connections from multiple temporary IPv6 addresses; multi-homed devices also hold distinct Wi-Fi, Ethernet, and VPN addresses.

**IPv6 investigations cannot search only a DHCP lease database.** Inspect **RA/SLAAC, Neighbor Discovery, switch/router logs, NAC sessions, and endpoint/flow telemetry**. Many environments lack full mappings tying every temporary IPv6 back to users unless collection is explicitly engineered.

### 4.2. Dual Stack and Path Shifts

Applications connect over IPv4 or IPv6 depending on resolvers, network stacks, and reachability. If security policies restrict or allow only IPv4, users or workloads may take an **alternate path over IPv6** due to inconsistent rules.

When implementing zero-trust or microsegmentation, verify:

- Firewalls/ACLs and security groups for both IPv4 and IPv6.
- Guest/Wi-Fi networks, Router Advertisements, and DHCPv6.
- DNS `A`/`AAAA`, DNS logs, and VPN paths.
- Whether identity/context policies stay consistent regardless of address family.

Never treat "no DHCPv6 lease seen" as proof no IPv6 devices are active.

## 5. NAT, CGNAT, Proxies, and VPNs Share One IP Across Many Identities

### 5.1. NAT/PAT

**Network Address Translation (NAT)** maps addresses, and in **Port Address Translation (PAT)** one public IP represents many internal sessions via distinct source ports.

```mermaid
flowchart LR
    A["Laptop A — 10.0.1.11"] --> N["NAT gateway"]
    B["Laptop B — 10.0.1.12"] --> N
    C["Phone C — 10.0.1.13"] --> N
    N -->|"Same public source IP"| W["Internet web API"]
```

A website seeing only the public IP **cannot distinguish** A, B, and C. Authorized investigations require **timestamps, source/destination IPs, source/destination ports, protocol, and NAT translation logs** from the gateway, correlated with application and internal logs.

Carrier-grade **CGNAT** amplifies this: many subscribers share a public IP, and even port/time holds meaning only alongside provider session mappings. Never attribute an action to an individual solely from a **public IP**.

### 5.2. Reverse Proxies and Client IP Headers

For applications behind a CDN, WAF, or load balancer, backends observe the **proxy's IP**, not the client's. Headers like `X-Forwarded-For` or `Forwarded` record proxy chains, yet **client-supplied header content can be forged**.

Mitigations:

1. Identify exact **trusted proxies/gateways** on the path.
2. Ensure edge proxies **strip or normalize untrusted client headers** per design.
3. Extract client IPs strictly from trusted fields and verified proxy hops within configured bounds.
4. Even with a verified client IP, enforce **session/authentication principals** for app authorization.
5. Propagate `request_id`/`trace_id` across proxies, WAFs, and backends instead of keying solely on IP.

### 5.3. VPNs and Wi-Fi / Roaming

Users moving across Wi-Fi, cellular, and VPNs change IPs throughout the day or hold **multiple active IPs concurrently**. VPN concentrators allocate private tunnel IPs from pools and **recycle** them once sessions end.

Investigating a VPN session requires correlating **authenticated identity, session ID, login/logout timestamps, tunnel IP, outer public IP, device posture if captured, and gateway logs**. Never assume two requests sharing a tunnel IP at different times came from the same user if the IP was reassigned.

## 6. Cloud, Containers, and Workloads Have Identities Separate from IPs

### 6.1. Virtual Machines and Cloud Networking

In cloud platforms, VM IPs shift upon recreation, scaling, failover, or ENI swaps. One VM can carry multiple NICs/IPs, one public IP can terminate on a shared load balancer, and private IPs get recycled.

Stronger identifiers for **workload attribution** include:

- Cloud account/subscription/project and region.
- Instance/VM ID, NIC/ENI ID, VPC/VNet, and subnet/VRF.
- Workload IAM role, managed identity, or service account.
- Image, deployment, owner, environment, and governed resource tags/labels.
- Service mesh or service-level mTLS/identity sessions.

**Resource IDs** track lifecycle yet change upon rebuilds. **IAM/service identities** serve as the primary basis for authorization when cryptographically authenticated and bound to the running workload.

### 6.2. Kubernetes

A Pod IP belongs to **one Pod instance at one point in time**, not the application's durable identity. Pods change IPs on recreate, scale, or reschedule; multiple pods back a single Kubernetes Service; ingress/service meshes obscure source IPs.

```text
Client workload
    ↓
Kubernetes Service / Ingress / Proxy
    ↓
Current Pod (IP may change)
    ↓
Backend
```

To secure east–west traffic:

- **Kubernetes NetworkPolicy** selects Pods/namespaces per CNI rules; labels/selectors must be tightly governed and are not cryptographic identities on their own.
- **Service accounts + workload identity + mTLS** authenticate services appropriately for the platform.
- Logs should capture namespace, pod UID, service account, deployment/workload owner, trace ID, and timestamp.
- Never equate a **Service ClusterIP** with a specific user, container, or instance.

If an attacker can alter labels or service-account bindings, label-based policies fail. Thus **Kubernetes RBAC, admission control, workload attestation, and network policies** must work together.

## 7. Risks of Using IP as Sole Identity

| Risk | Hypothetical Example | Consequence |
|---|---|---|
| **False attribution** | Lease recycled; SOC blames yesterday's user for today's log | Wrongful investigation or disciplinary action |
| **Shared-source ambiguity** | Hundreds of devices share one NAT public IP | Cannot distinguish real client |
| **Overly broad authorization** | Office IP allowlisted for admin API | Anyone egressing that gateway gains reachability |
| **Address reuse** | Retired admin host IP leased to test VM | Legacy rules grant unintended reachability |
| **Spoofing** | Host on unprotected segment sends forged source IP | Traffic/ACLs/logs misled |
| **IP mobility** | Employee switches Wi-Fi/VPN/cellular | Valid user blocked or policy over-widened |
| **IPv6 blind spot** | Controls cover only IPv4 DHCP/ACLs | Misses IPv6 addresses and flows |
| **Proxy identity loss** | Backend logs only ingress IP | Loses original client/session trail |
| **Cloud ephemeral IP** | Pod/VM IP reassigned to new workload | Rules and investigations break |
| **Tenant collisions** | Two VPCs/VRFs both use `10.0.0.5` | Merges distinct assets when scope is omitted |

To be clear: **IP-based controls are not useless.** Network rules like "databases accept traffic only from the app segment" remain a vital defense layer. The mistake is **elevating network reachability into conclusive identity or final authorization**.

### 7.1. Decisions That Must Never Rest Solely on IP

- Permitting production configuration changes or access to sensitive tables.
- Attributing actions to a **specific employee**.
- Assessing the trust posture of a connecting device.
- Bypassing MFA or authentication because "it's on the internal network."
- Granting long-term access to VMs/Pods by transient public/private IPs.
- Concluding a destination event came from a specific user/process without host telemetry.

In all such cases, IP should be a **supporting signal** alongside authenticated identity and resource-level policy.

## 8. Data Model: Event + IP + Time + Scope + Principal

Reliable **attribution** requires knowing **at the exact time of the event** which device or session held that IP in that exact network scope.

### 8.1. Address Reassignment Timeline Example

| UTC Time | Event | IP in Scope Corp-VLAN20 | Evidence |
|---|---|---|---|
| 08:00 | Client A granted lease | `10.20.4.55` | DHCP server lease record |
| 08:02 | A passes 802.1X auth | `10.20.4.55` | RADIUS/NAC session |
| 12:10 | A disconnects; lease may linger briefly | `10.20.4.55` | Switch/NAC disconnect event |
| 13:30 | Address reassigned to B after expiry/release | `10.20.4.55` | DHCP lease transition |
| 14:05 | Firewall logs connection | `10.20.4.55` | Flow 5-tuple + timestamp |

Here, the 14:05 flow aligns far better with **B**, yet still verify leases, auth sessions, switch ports, log sources, and clocks before finalizing. If A statically spoofed an IP or L2 anomalies occurred, DHCP-only conclusions could still err.

### 8.2. Time-Conditioned Correlation Model

```text
event = {
  observed_at_utc,
  source_ip, source_port,
  destination_ip, destination_port,
  transport_protocol,
  network_scope,
  enforcement_point,
  request_or_flow_id
}

lookup(
  ip = event.source_ip,
  scope = event.network_scope,
  at_time = event.observed_at_utc
)
  → possible_lease / NAT_mapping / VPN_session
  → authenticated_device_session
  → authenticated_user_or_workload
  → application_authorization_event
```

Not every chain resolves completely. Attribution outputs should support **multiple candidates and confidence tiers**, rather than returning a single guessed username as fact.

### 8.3. Context-Aware Composite Keys

For private IPv4 networks, durable records typically require:

```text
(network_id / tenant_id / VRF,
 IP_address,
 valid_from,
 valid_until,
 lease_or_session_id,
 source_of_truth)
```

When identical IPs exist across VPCs, namespaces, or sites, `network_id` is mandatory. For NAT/PAT, joins also need **source/destination ports, protocol, translation mapping, and timestamp**, never IP alone.

## 9. What Information Does IP Address Management (IPAM) Provide?

**IPAM** manages **prefixes, subnets, pools, reservations, assignments, lifecycles, and ownership**. Combined with DHCP and DNS, this is commonly called **DDI (DNS, DHCP, and IP Address Management)**.

An effective IPAM answers:

- Which organization, environment, or site owns `10.20.0.0/16`?
- Which subnets serve servers, guest Wi-Fi, VPNs, branches, or IoT?
- Which pool/lease issued an IP, when, and by which server?
- Who is accountable for a prefix or DHCP scope?
- Is an IP currently a static reservation, dynamic lease, VIP, NAT, or cloud allocation?
- Are there overlapping subnets, route leaks, or nearly exhausted pools?
- Does live runtime state drift from desired IPAM/IaC plans?

Yet IPAM **is not an Identity Provider**. "Subnet owner" is not the request actor; "lease MAC" is not user proof; "static IP" does not mean a secure asset or valid credentials.

### 9.1. Suggested Asset and Evidence Schema

```json
{
  "address": "10.20.4.55",
  "address_family": "IPv4",
  "network_scope": "corp-site-a-vlan20",
  "allocation_kind": "dynamic_dhcp",
  "subnet": "10.20.4.0/24",
  "server_id": "dhcp-primary-site-a",
  "lease_id": "lease-placeholder-2091",
  "lease_valid_from": "2026-11-28T01:00:00Z",
  "lease_valid_until": "2026-11-28T09:00:00Z",
  "client_identifier": "client-id-placeholder",
  "observed_mac": "02:00:00:00:00:11",
  "authenticated_session_ref": "nac-session-placeholder",
  "device_inventory_ref": "device-placeholder",
  "attribution_confidence": "correlated-not-absolute",
  "evidence": [
    "dhcp-lease",
    "radius-accounting",
    "switch-port-session"
  ]
}
```

All IDs, MACs, and dates in this JSON are **illustrative only**, not real user data. `observed_mac` is an observed attribute; never elevate it to unforgeable proof.

### 9.2. From DDI to Identity-Aware Network Security

```mermaid
flowchart LR
    DHCP[DHCP leases] --> CORR[Time-aware correlation]
    IPAM[IPAM / CMDB / cloud asset] --> CORR
    NAC[802.1X / NAC / RADIUS] --> CORR
    VPN[VPN / ZTNA sessions] --> CORR
    FW[Firewall / NetFlow] --> CORR
    APP[Application / IdP logs] --> CORR
    CORR --> SOC[SOC: principal + network path + confidence]
```

The goal is not an immutable "IP → human" table, but a **time-aware evidence chain** preserving provenance, confidence, and inference logic.

## 10. DHCP Snooping, DAI, and IP Source Guard: Protecting L2/L3 Consistency

On LANs, **DHCP Snooping** on switches restricts where DHCP server replies are accepted and constructs a **binding table** from observed legitimate exchanges. Devices can feed this table into:

- **Dynamic ARP Inspection (DAI):** validates IP↔MAC ARP mappings to curb ARP spoofing where supported.
- **IP Source Guard (IPSG):** restricts port source IP/MAC against authorized bindings or static config.
- NAC/switch access policies and attachment location tracking.

**Understand protection boundaries:**

| Mechanism | What It Helps Reduce | What It Does Not Prove |
|---|---|---|
| DHCP Snooping | Unauthorized DHCP servers on untrusted ports; builds bindings for other features | User identity, OS security posture |
| DAI | ARP poisoning within supported config and hardware | Whether the host is actually operated by the authorized person |
| IP Source Guard | Off-binding source IPs on supported ports | Whether the application session is business-authorized |
| Port security | Certain MAC violations against port policy | That MAC is an unforgeable identity |
| 802.1X / EAP-TLS | Authenticates client via accepted credentials/certificates | That the app allows reading all backend data |

### 10.1. Trusted Ports and DHCP Relays

DHCP Snooping distinguishes **trusted ports** (paths toward legitimate DHCP servers/relays) from **untrusted ports** (client-facing). Wrong trust configuration either lets rogue DHCP through or breaks valid allocations.

A **DHCP relay agent** lets off-subnet clients reach DHCP servers; DHCPv4 uses `giaddr` and optional **Option 82** metadata to signal ingress context per design. Yet relay metadata is trustworthy only when **generated and protected by trusted network infrastructure**, not accepted blindly from arbitrary clients.

When deploying DHCP snooping/DAI/IPSG, plan for **static-IP hosts, DHCP failover, daisy-chained IP phones + PCs, Wi-Fi controllers, hypervisors, trunks, uplinks, and voice VLANs**. Strict enforcement without bindings can cause outages.

### 10.2. IPv6 Has Distinct Challenges

IPv6 has no IPv4-style ARP; Neighbor Discovery (ND), Router Advertisements, and DHCPv6 work differently. Evaluate **RA Guard**, **DHCPv6 Shield**, or equivalent ND inspection/telemetry if supported by your switches.

They do not replace **device authentication**. Tunnels, extension headers, and switch architectures vary; verify capabilities and caveats against exact firmware/hardware docs.

## 11. 802.1X, NAC, and Device/User Identity

**IEEE 802.1X** is a **port-based network access control** framework with three roles:

1. **Supplicant:** client/device requesting network access.
2. **Authenticator:** switch or Wi-Fi AP/controller gating port/wireless access.
3. **Authentication server:** typically a RADIUS server verifying identity and returning policy decisions.

```mermaid
sequenceDiagram
    participant U as Device / Supplicant
    participant S as Switch / AP Authenticator
    participant R as RADIUS / NAC
    participant D as DHCP
    U->>S: Network attach / EAPOL
    S->>R: Forward 802.1X/RADIUS auth request
    R-->>S: Access decision + role / VLAN policy
    S-->>U: Grant network access per policy
    U->>D: DHCP request when permitted
    D-->>U: IP lease / network configuration
```

This diagram shows a clean logical order in common designs; **EAP details, IP acquisition, port states, and RADIUS accounting vary by product**. Many designs also use guest/quarantine VLANs, pre-auth ACLs, or limited initial DHCP/DNS allowances.

### 11.1. EAP-TLS and Device Certificates

With **EAP-TLS**, clients and authentication servers authenticate mutually using certificates per PKI config and protocol version. This raises assurance markedly over bare MAC addresses, provided:

- **Enrollment** protects issuing and binding private keys to the right device/identity.
- CAs/trust anchors and server certificate validation are enforced strictly.
- Certificates have proper lifetimes, renewal, and revocation mechanisms.
- Clients are forbidden from skipping RADIUS/EAP server identity validation.
- NAC policies bind to **principal and posture**, not merely "possesses any valid cert."

**Holding a valid certificate does not guarantee a secure host**: private keys can leak, endpoints can get infected, or compliance state can drift. Pair certificates with MDM/EDR, posture checks, and role-based access.

### 11.2. MAC Authentication Bypass (MAB)

Some IoT devices, printers, or specialized gear lack 802.1X support, prompting **MAB**, where the MAC acts as the decision signal. Treat this as a **lower-trust exception**, as MACs can be spoofed.

Mitigate via **IoT segmentation, destination service allowlists, traffic monitoring, strict asset inventory, and exception reviews**. Never grant EAP-TLS-level employee access to a MAB-only device.

### 11.3. Dynamic Authorization and Session Changes

NAC assigns roles/VLANs/ACLs dynamically by policy; platforms may also support mid-session updates or **CoA (Change of Authorization)**. Changing roles/VLANs or revoking sessions can require **reauthentication, DHCP lease changes, and IPAM updates**.

If a SIEM tracks only the old IP while ignoring reauth/CoA timestamps, user ↔ IP attribution breaks when devices transition zones.

## 12. Identity-Aware Access Instead of Allowing "Trusted IPs"

**Zero Trust** advises never trusting a request implicitly simply because it came from "inside the network." Access decisions evaluate **identity, device state, target resource, requested action, and risk context** per organizational policy.

Example replacement for "all clients from office public IP may call admin API":

```text
ALLOW admin-action ON production-service WHEN:
  user has authenticated with approved IdP
  AND user has role production-operator
  AND session meets required authentication strength
  AND device meets applicable managed-device policy
  AND request goes through approved privileged-access gateway
  AND action is authorized for this resource and time window

Network source IP is used as an additional risk/context signal,
not as the sole identity.
```

This is a **conceptual policy**, not an executable policy language. Systems may not receive every attribute on every request; when mandatory signals are missing, policies must define **safe default behavior** matched to sensitivity plus contingency procedures when IdP/NAC are unavailable.

### 12.1. Do Not Discard Network Segmentation

Identity-aware policies **complement**, never replace:

- Network firewalls: permit only the application zone to the exact DB port.
- NAC/802.1X: permit only compliant devices into the right VLAN/role.
- VPN/ZTNA: grant identity- and app-scoped access rather than opening broad subnets.
- Applications: enforce AuthN/AuthZ per endpoint, tenant, and object.
- mTLS: services authenticate peers mutually while still validating actions.
- IDS/IPS/SIEM: capture anomalies and correlate context.

Strong architecture combines **least network reachability**, **least application privilege**, and **verified identity evidence**.

## 13. A Reference Architecture: IPAM + NAC + Policy Enforcement

```mermaid
flowchart LR
    U[User] --> DEV[Managed device]
    DEV --> ACC[802.1X Switch / Wi-Fi AP]
    ACC <-->|"AuthN + Session"| NAC[NAC / RADIUS / IdP]
    ACC --> D[DHCP / DHCPv6 / SLAAC context]
    D --> IPAM[IPAM / DDI / Asset inventory]
    ACC --> FW[Firewall / Segmentation]
    FW --> Z[ZTNA / Application gateway]
    Z <-->|"Identity + device + risk"| ID[IdP / Policy Decision Point]
    Z --> API[Application AuthZ]
    API --> DB[(Private data)]
    NAC -. "RADIUS accounting" .-> LOG[Correlated security telemetry]
    IPAM -. "lease / scope history" .-> LOG
    FW -. "network flow" .-> LOG
    Z -. "session / request ID" .-> LOG
    API -. "object access audit" .-> LOG
```

**Functional breakdown:**

- **DHCP/IPAM:** assigns/governs addresses and history by subnet/scope; never decides which data a user can read.
- **802.1X/NAC:** authenticates devices/users per platform capability and assigns network roles/connectivity.
- **Firewalls/segmentation:** constrain flows reaching apps/data, preserving defense even if App AuthZ has a flaw.
- **ZTNA/app gateway/IdP:** evaluates session access by identity and context where deployed.
- **Applications:** enforce task/object authorization—e.g., user A cannot read user B's invoices.
- **SIEM/SOC:** correlate evidence by timestamp/source to drive alerts and investigations, never treating IP as the user.

The key is **avoiding a false "single source of truth"** shaped like an immutable IP → human map. Each system holds distinct authority: DHCP for leases, RADIUS for network auth sessions, IdP for principals, apps for actions, and cloud control planes for resource identities.

## 14. Threat Modeling Identity-Bypass Paths

Under STRIDE, treating "IP as identity" creates risks across categories:

| Category | Questions to Ask |
|---|---|
| **Spoofing** | Can source IP/MAC or client IP headers be self-asserted or forged? |
| **Tampering** | Can DHCP/DNS/IPAM bindings, NAC roles, or logs be modified improperly? |
| **Repudiation** | Do logs capture sufficient timestamps, scope, and principal to prevent misattribution? |
| **Information Disclosure** | Does a NAT-IP allowlist expose sensitive data to too many users? |
| **Denial of Service** | Can rogue DHCP or pool exhaustion strip valid devices of addresses/connectivity? |
| **Elevation of Privilege** | Can an admin host's old IP be reassigned to an unprivileged client that still matches an ACL? |

### 14.1. IP-Only Authorization Abuse Path

```text
Unauthenticated user or device
  → obtains egress through shared NAT / trusted subnet
  → target system observes "trusted IP"
  → if policy checks IP alone: grants access to wrong principal
```

**Not every client in a trusted subnet can do everything**: if the backend enforces AuthN/AuthZ, an IP-only allowlist widens reachability without automatically granting app privilege. Threat models should explicitly verify whether **"backend skips auth for internal IPs"** exists; never assume an exploit solely from a routing diagram.

### 14.2. Assets and Trust Boundaries

A threat model entry should record:

```text
Asset:              Production admin API
Boundary:           Employee network / NAT → Admin gateway → API
Claimed identity:   Source IP or proxy header
Trust assumption:   Office public IP represents authorized admin
Failure mode:       Multiple users share NAT; proxy header may be untrusted
Security objective: Only authenticated operator on eligible device
Controls:           ZTNA/MFA, app RBAC, privileged access, network ACL
Evidence:           IdP session + device ID + request ID + NAT/flow logs
Residual risk:      Compromised privileged identity or device
```

Assess both **granted privileges** and **context at execution time**, not merely a list of "trusted" addresses.

## 15. Identity Correlation in SOC: Never Attribute by Raw IP

Event analysis aims to **narrow the set of plausible principals** using evidence—not blindly deduce legal user attribution from a single packet.

### 15.1. Event Analysis Steps

1. **Preserve raw event:** UTC timestamp, source/destination IPs, ports, protocol, network scope, sensor/enforcement point, action, and ID.
2. **Identify vantage point:** was the log captured pre- or post-NAT, proxy, VPN, firewall, load balancer, or workload?
3. **Locate time-aligned mappings:** DHCP lease, cloud IP assignment, NAT translation, VPN pool record, or proxy request ID.
4. **Join auth sessions:** RADIUS accounting, 802.1X, IdP/VPN session, device cert/MDM, or workload identity.
5. **Inspect destination logs:** which principal did the app/database authenticate, and what action ran?
6. **Evaluate certainty:** check clock drift, sampling, log gaps, scope collisions, or network roaming.
7. **State evidence-backed findings:** separate "IP was leased to device X via DHCP" from "user Y executed action Z."

### 15.2. NAT Logs and Sufficient Fields

Across shared-IP PAT flows, investigations generally require at least:

```text
observed_at_utc
public_source_ip : public_source_port
destination_ip : destination_port
protocol
translation_mapping / private_source_ip:private_source_port
gateway_id
```

Not every gateway or provider logs all fields, and captures on one side may see only translated addresses. Lacking reliable translation mappings, **state "insufficient data to attribute"** rather than guessing.

### 15.3. Clock Synchronization

Correlating DHCP, firewalls, RADIUS, VPNs, and applications requires:

- **UTC** formatting with explicit timezone markers.
- Time synchronization (NTP or equivalent) and drift monitoring.
- Separating **event time** from **ingest time** (when SIEM received the log).
- Retaining lease start/end, reauthentication, disconnect, NAT mappings, and request timestamps.
- Recording event lag, sampling, missing feeds, and unauthenticated sources.

A skew of just a few minutes can shift IP attribution to another user or device under short leases or busy VPN pools.

## 16. Privacy, Retention, and Log Access Control

Combining IP + DHCP + MAC + RADIUS + IdP + app logs boosts accuracy yet builds **rich personal and behavioral profiles**. Design data protections accordingly:

- Collect only fields required for defined security/operational goals.
- Enforce role-based access control and audit queries/exports of identity mappings.
- Encrypt logs in transit and at rest proportional to sensitivity.
- Align retention with operational, legal, and policy requirements rather than retaining indefinitely out of convenience.
- Apply controlled pseudonymization/anonymization on dashboards not needing raw user identities.
- Separate network-flow metadata access from user-history query privileges where unneeded.
- Require approval and audit trails for investigations touching employee/customer records.

**IP addresses are not always non-sensitive**: paired with timestamps and accounts, they reveal habits and physical locations. Comply with applicable laws and organizational policy; never guess universal statutory retention periods.

## 17. Operating DHCP/IPAM and NAC Securely

### 17.1. Lifecycle Governance

- Every DHCP scope/pool/subnet has an owner, site, VRF, purpose, and allocation range.
- Monitor DHCP failover, backups, and IP conflicts.
- Manage static assignments, reservations, and exclusions inside IPAM.
- Enforce authenticated/scoped DHCP/DNS updates when using dynamic DNS.
- Govern 802.1X/RADIUS/IdP certificates and device enrollment/revocation.
- Every MAB exception, fallback VLAN, or IP allowlist has an owner, rationale, and review/expiration date.
- Test firewall and NAC policies across IPv4/IPv6, guest, IoT, VPN, Wi-Fi, and cloud.
- When offboarding devices or staff, revoke **credentials/session entitlements**; deleting an IP reservation alone does not revoke identity.

### 17.2. Availability Dependencies

DHCP, DNS, RADIUS/IdP, and IPAM are **shared infrastructure**. Failures disrupt address allocation, network auth, or identity lookup. Explicitly decide **fail-open vs. fail-closed and fallback behavior** by zone sensitivity.

For instance, letting unauthenticated devices into the management VLAN because RADIUS failed is a severe risk. Conversely, locking out all industrial gear during a NAC outage poses operational hazards without tested recovery procedures. Design zoning, device tiers, bounded fallback access, monitoring, and tabletop drills.

### 17.3. Change Management

For every edit to DHCP pools, VLAN assignments, VPN pools, NAT gateways, proxy trust chains, or cloud subnets, ask:

1. Which addresses/sessions may be reassigned or shift scope?
2. Which rules rely on IP as if it were a principal?
3. Will SIEM/CMDB preserve historical correlation across the migration?
4. Are IPv6, IoT, DHCP reservations, or static-IP links overlooked?
5. Are reauth, cert rotation, NAC role updates, or session revocations needed?
6. What are the rollback plan and valid-connectivity checks?

Do not blindly purge all IP-based ACLs: **classify by risk and dependencies**, layer in identity checks, and migrate safely.

## 18. Migrating from IP-Only Access to Identity-Aware Controls

### Step 1 — Inventory

List every rule expressing "trusted subnet/IP":

- Firewall/ACL allowlists for admin ports, DBs, APIs.
- WAF/IP allowlists or IP-based API key bypasses.
- SSH/RDP/bastions, VPN routes, cloud security group ingress.
- SaaS integrations keyed on public egress IPs.
- Static reservations treated as proof of device identity.

Record **purpose, owner, review date, existing authentication sources, and impact of dropping IP-only trust**.

### Step 2 — Classify Risk

| Rule Type | Example | Priority |
|---|---|---|
| IP-only auth bypass | All requests from office IP treated as admin | High: enforce AuthN/AuthZ at target |
| IP-only privileged access | Admin server accepts any host from broad subnet | High: PAM/ZTNA/802.1X and tighten scope |
| IP-based network segmentation | App subnet allowed to DB port | Keep as defense-in-depth; add service identity & DB auth |
| Vendor egress allowlist | Partner allows company via one NAT IP | Coordinate with partner; add mTLS/OAuth/API key as fit |
| Lab/legacy device reservation | Printer/IoT keyed by MAC/IP | Isolate zone, restrict ports, monitor, plan modernization |

### Step 3 — Design Identity and Permissions

Select appropriate **IdP, EAP-TLS/certs, or workload identities**; define subjects and issuers, resource/action policies, device posture, session lifetimes, and unauthenticated fallback handling.

### Step 4 — Shadow Run and Observe

Enable **monitor mode or shadow policy evaluation** where supported: log which requests the new identity policy would deny without blocking live traffic until false positives and dependencies are understood.

### Step 5 — Enforce While Retaining Network Guardrails

Progressively enforce required authentication/authorization, tighten subnets/ports safely, test IPv6/NAT/proxies and fallback paths; maintain canary rollouts, rollback, on-call owners, and SLO monitoring.

### Step 6 — Retire Exceptions and Verify

Remove unneeded IP-only entitlements once valid flows are verified, confirming under-privileged accounts/devices are denied. Record change IDs, evidence, time-bounded exceptions, and periodic reviews.

## 19. Practice Scenario 1: Firewall Log Shows Only Private IP

**Hypothetical context:** SOC receives an alert for a suspicious connection from `10.77.8.24` to an admin port in the server zone at `2026-11-28T10:15:00Z`.

Initial details:

```text
Firewall event:
  time: 2026-11-28T10:15:00Z
  source: 10.77.8.24
  destination: 10.90.1.12
  destination_port: 443
  protocol: TCP
  action: allow
  ingress_zone: corp-wifi
```

**Mistake:** checking an Excel sheet of "employee IPs" and concluding whoever once owned `10.77.8.24` logged into the server.

**Evidence-based approach:**

1. Identify which site, VLAN/VRF, and DHCP pool own `corp-wifi`.
2. Query the lease valid **at 10:15Z**; check for IP conflicts or DHCP failover events.
3. Cross-check Wi-Fi controller and RADIUS/NAC sessions: which device/identity was connected at that exact time?
4. Inspect bidirectional firewall logs; if NAT/proxies sit in path, retrieve matching translation records.
5. Inspect admin application logs: was the request **authenticated**, by which subject, and what action occurred? Firewall "allow" does not prove successful login.
6. If evidence is missing or time-skewed, record **limited confidence**; never blame an individual before verification.

**Key question:** if the same IP was reassigned to another device at 10:20Z, how would querying "who owns this IP right now" at 15:00Z mislead the investigation?

## 20. Practice Scenario 2: One NAT IP Treated as Admin

**Context:** An admin API skips user authentication whenever requests arrive from the office public IP. The office hosts hundreds of devices—guest Wi-Fi, employees, and printers—egressing through one NAT gateway.

**Analysis:**

1. Source IP at the API proves only **that egress appears to originate from that gateway**, not user or device identity.
2. If guests and employees share that public IP, the allowlist merges different trust tiers.
3. If a reverse proxy forwards requests with uncontrolled client IP headers, the IP signal can be further spoofed.
4. Network rules remain useful defense-in-depth for admin endpoints, yet the backend must **authenticate and authorize**.

**Improved design:** place the admin API behind a privileged-access gateway/ZTNA, require IdP + MFA where appropriate, enforce specific roles, device posture, session timeouts, and application auditing; retain subnet/egress limits **as an extra guardrail**, never to skip AuthN.

**Acceptance tests:**

| Case | Expectation |
|---|---|
| Valid admin, compliant device, from office | Granted exact authorized functions |
| Non-admin employee, same NAT IP | Denied |
| Guest Wi-Fi device, same NAT IP | Denied |
| Valid admin switches from Wi-Fi to VPN per policy | Evaluated on session and context, not broken by IP shift |
| Client sets `X-Forwarded-For` to trusted IP | Cannot bypass proxy trust chain |
| Identity provider or posture signal fails | Enforces approved fail-behavior/fallback policy |

No attacks on unauthorized assets are needed; tests run cleanly in staging using organization-controlled test accounts.

## 21. Non-Intrusive Address and Configuration Inspection Practice

The commands below **read network details on machines you are authorized to inspect**; they are not tools to prove identity:

### 21.1. Linux

```bash
# List IPv4 and IPv6 addresses across interfaces
ip -br address show

# View IPv4/IPv6 routes
ip route show
ip -6 route show

# View active sockets and source/destination addresses/ports
ss -tun
```

To inspect DHCP leases under NetworkManager, systemd-networkd, or other DHCP clients, use **OS-appropriate tools under granted privileges**; lease file paths vary across distributions.

### 21.2. Windows PowerShell

```powershell
# Read IPv4/IPv6 config and DHCP info
Get-NetIPConfiguration -Detailed

# View IP addresses per interface
Get-NetIPAddress

# View active routing table
Get-NetRoute
```

Note that output reflects the host's **current state**, not historical ownership of the IP. Investigating DHCP history requires DHCP servers/IPAM, network access sessions, and managed logs.

### 21.3. Safe Lab Verification

A lab can lease a dynamic IP to two test devices sequentially, record **lease history, RADIUS session IDs, and firewall flows**, and demonstrate how looking up by current IP misattributes the earlier event. Run on an isolated DHCP pool without disrupting production leases.

## 22. Common Misconceptions

1. **"Static IP means static identity."** Static IPs are address config lacking cryptographic proof of entity.
2. **"MAC-based DHCP reservations authenticate devices."** MACs can be changed; reservations handle address assignment.
3. **"Internal IPs are trustworthy."** Internal workloads can be compromised or overly privileged.
4. **"One source IP equals one person."** NAT, CGNAT, proxies, VPNs, and multi-user hosts break that assumption.
5. **"An active DHCP lease means the device is connected."** Clients may be offline or using another NIC.
6. **"DHCP logs alone trace IPv6."** SLAAC and temporary addresses bypass DHCPv6.
7. **"MAC addresses in NAC are sufficient."** 802.1X/certificates and posture raise assurance far above MAC-only rules.
8. **"Device authentication means every user on it is authorized."** Device identity and user authorization are distinct layers.
9. **"mTLS authenticated the client, so AuthZ isn't needed."** You still must verify permissions per service, action, tenant, and data.
10. **"Firewall allow means user login succeeded."** Allow confirms only network policy along that hop.
11. **"Client-sent IP headers are reliable."** A validated proxy trust chain is required.
12. **"IPAM lists owners, so it identifies who ran every action."** Pool/resource owner does not equal the actor at event time.
13. **"Cloud VMs/Pods keep IPs forever."** Scaling, recreation, and mobility rotate IPs and resource lifecycles.
14. **"Zero Trust eliminates network ACLs."** Identity policies and segmentation reinforce each other.
15. **"Logs with username and IP suffice."** Timestamp, issuer, session, scope, event type, and source quality are also needed.
16. **"If IP can't be joined, guess the most recent user."** Missing evidence must be flagged explicitly, never guessed.

## 23. Self-Check Questions and Exercises

**Q1.** Distinguish **network locator**, **user/device/workload identity**, **authentication**, and **authorization** using an admin-API connection scenario.

**Q2.** DHCP lease `10.20.4.55` went to A in the morning and later to B. How could a SIEM lacking `valid_from`/`valid_until` misattribute an event?

**Q3.** Why doesn't an office public IP prove a request came from an administrator, even when the website confirms the IP belongs to the company?

**Q4.** How do DHCP Snooping, DAI, IP Source Guard, and 802.1X differ? Which provides stronger authentication evidence than a MAC address?

**Q5.** A laptop uses multiple temporary IPv6 addresses and switches between Wi-Fi and VPN. Which log sources are required to tie connections to one device/session?

**Q6.** Pod IPs change on redeploy. Which identifiers and policies should govern service access to a database?

**Q7.** For CGNAT logs, why are **source port, protocol, timestamp, and NAT mapping** often needed alongside the public IP?

**Q8.** During an IdP/RADIUS outage, why is failing open across all VLANs dangerous? What should fallback design weigh?

**Q9.** What makes `X-Forwarded-For` trustworthy or untrustworthy? Why is it still never used as user authentication?

**Q10.** Must a firewall rule allowing the application subnet to the database be deleted when adopting Zero Trust? Explain defense in depth.

**Exercise A — Attribution timeline:** table 10 events covering DHCP leases, 802.1X login/logout, VPN connect, NAT translation, firewall flows, and API requests. Write join rules by **time + scope + session**, marking at least two cases lacking sufficient proof without guessing a user.

**Exercise B — Policy redesign:** a system lets only branch IPs call a finance API. Redesign it with **user/service identity + MFA/mTLS as fit + per-action authorization**, retaining minimal network restrictions, adding logging, and testing network switches, shared NAT, wrong-role accounts, and IdP outages.

**Exercise C — Mixed network:** architect enterprise Wi-Fi, guest Wi-Fi, IoT MAB, DHCP relays, IPv6 SLAAC, VPN, NAT gateway, and Kubernetes. Specify **authentication source**, **IP source**, **network policy enforcement point**, and **log source** at each trust boundary; test an IP reassignment case.

**Exercise D — Data design:** take the JSON schema in this lesson and add `source_of_truth`, `evidence_collected_at`, `clock_skew_tolerance`, `network_scope`, `valid_from`, `valid_until`. Explain why a bare `IP → username` map fails forensic investigations.

## 24. Summary

In **DHCP and IP management**, IP addresses are vital for configuring networks and controlling reachability, yet **are never a standalone identity or strong proof of authentication**. DHCP leases expire and recycle; NAT/CGNAT, proxies, and VPNs share addresses across many clients; IPv6, cloud, and Kubernetes keep IP↔device or workload mappings in constant flux.

Defensive architecture combines **time-aware IPAM/DDI and DHCP data** with **802.1X/NAC, RADIUS, device certificates, IdPs, VPN/ZTNA sessions, mTLS/workload identities, and application authorization**. Layers like **DHCP Snooping, DAI, IP Source Guard, RA Guard, firewalls, segmentation, and IDS/IPS** curb spoofing and restrict paths without replacing true authentication and authorization.

For SOCs, trustworthy attribution relies on **timestamps, network scope, sessions, NAT mappings, and multi-source evidence**, explicitly stating certainty levels and safeguarding privacy. Architecturally, **IP is a network-control condition; an authenticated principal is the foundation for access decisions**. That is how network security endures while DHCP, addresses, and workloads continually change.

**Further reading:** RFC 2131 (*Dynamic Host Configuration Protocol*); RFC 8415 (*DHCP for IPv6*); RFC 4862 (*IPv6 Stateless Address Autoconfiguration*); RFC 8981 (*Temporary Address Extensions for Stateless Address Autoconfiguration in IPv6*); RFC 7217 (*A Method for Generating Semantically Opaque Interface Identifiers with IPv6 SLAAC*); RFC 3046 (*DHCP Relay Agent Information Option*); RFC 6105 (*IPv6 Router Advertisement Guard*); NIST SP 800-207 (*Zero Trust Architecture*); NIST SP 800-63 (*Digital Identity Guidelines*); IEEE 802.1X, RADIUS, mTLS, and cloud workload identity documentation for your deployed platforms.
