# IPsec tunnel mode and transport mode: packet structure, security, and VPN applications

## 1. What does IPsec protect?

**Internet Protocol Security (IPsec)** is a suite of protocols and security mechanisms at the **IP layer** used to protect packets according to policies and established **Security Associations (SAs)**. Depending on configuration, IPsec can provide **confidentiality, integrity, packet origin authentication per SA, anti-replay**, and separation of protected traffic from out-of-scope traffic. IPsec does not automatically replace application user authentication, authorization, or endpoint security.

Two key encapsulation modes are:

- **Tunnel mode:** Protects the **entire original IP packet** by placing it inside a new outer IP packet. Commonly seen in **site-to-site VPNs**, **remote-access VPN connections to a security gateway**, and cloud/hybrid networks.
- **Transport mode:** Protects the **payload behind the existing IP header** (and related ESP/AH structures) **without wrapping the entire original IP packet in a new IP header**. Commonly used when the IPsec peers themselves are the connection endpoints or when protecting a tunneling protocol like GRE between two gateways.

In the **SECURITY_NETWORK_SECURITY** module, this topic connects directly to **VPN architecture, firewalls, segmentation, IDS/IPS, connection authentication, traffic analysis, cloud networking, and threat modeling**. Choosing the wrong mode can result in mismatched traffic selectors, unintended metadata exposure, broken VPN paths, or missing controls between the gateway and the application.

### Learning objectives

After this lesson, learners can:

1. Draw packet structures for **plaintext, ESP transport, ESP tunnel, and ESP over NAT-T**.
2. Explain **which parts are encrypted/authenticated** and which remain visible on the wire.
3. Distinguish **IPsec modes**, **ESP/AH**, **IKEv2**, **CHILD_SA**, and **route-based/policy-based VPN**.
4. Choose the appropriate mode for **host-to-host, gateway-to-gateway, remote access, GRE, and hybrid/cloud**.
5. Analyze **NAT-T, MTU/MSS, anti-replay, rekey, asymmetric routing**, and firewall policies.
6. Build a test matrix covering both allowed and denied traffic, along with a safe IPsec troubleshooting procedure.

## 2. First distinguish three questions

| Question | Answering component | Examples |
| --- | --- | --- |
| **Which packet protection is used?** | **ESP** or **AH** (per architecture/protocol) | ESP with encryption and appropriate authentication/integrity |
| **How is the packet wrapped?** | **Tunnel mode** or **transport mode** | Tunnel mode adds an outer IP header |
| **How do the two ends negotiate keys and policies?** | **IKEv2** or supported SA management mechanism | IKE_SA, CHILD_SA, key exchange, and traffic selectors |

These are **distinct** axes. "Using IKEv2" does not state whether tunnel or transport mode is in use; "using AES-GCM" does not tell which gateways traffic traverses. In practice, many VPNs use **ESP + tunnel mode + IKEv2**, which is a common profile rather than the definition of IPsec.

### 2.1. Original IP packet and endpoints

Suppose a client sends HTTPS traffic to a server:

~~~text
Original IP header:
  Source IP      = 10.10.10.20
  Destination IP = 10.20.20.30

Payload:
  TCP source port 51500 -> destination port 443
  TLS application data

Initial packet:
  [ IP(original) ][ TCP ][ TLS data ]
~~~

In this example, **TLS** already encrypts application data, while **IPsec** can additionally encrypt at the IP layer. The two layers are not mutually exclusive; a site-to-site VPN can carry HTTPS, SSH, DNS, database traffic, and other protocols.

## 3. What is ESP and which fields appear in the packet?

**Encapsulating Security Payload (ESP)** is the widely used IPsec protocol for protecting packet contents. ESP provides security via **encryption and/or authentication/integrity algorithms** configured per Security Association; many modern deployments use **authenticated encryption (AEAD)** such as AES-GCM to provide encryption and integrity authentication when properly configured.

Common fields include:

| Field | Role |
| --- | --- |
| **SPI (Security Parameters Index)** | Combined with destination address, protocol, and appropriate context, helps the receiver look up the SA to process the packet |
| **Sequence Number** | Supports ordering checks and the SA's anti-replay mechanism |
| **Protected payload** | Protected data: transport payload or entire inner IP packet depending on mode |
| **Padding / Pad Length / Next Header** | Padding, padding length, and next protocol/payload indicator |
| **Integrity data / authentication tag** | Supports integrity/authentication verification per negotiated algorithm |

**The SPI and sequence number in the ESP header are not encrypted so the receiver can select the SA and process the packet.** When ESP is configured with integrity/authentication protection, appropriate ESP header fields are also covered by authentication; **the outer IP header is not integrity-protected by ESP in the same manner**. Distinguish *visible*, *encrypted*, and *authenticated*.

### 3.1. Two Security Associations for two directions

Traditional IPsec SAs are **unidirectional**: separate outbound and inbound protection states are needed. IKEv2 normally establishes a **pair of SAs for both directions** inside a CHILD_SA. Each direction has its own SPI, keys, counters, and anti-replay state.

~~~mermaid
sequenceDiagram
    participant A as Gateway A
    participant B as Gateway B
    Note over A,B: IKEv2 authenticates and negotiates CHILD_SA
    A->>B: A's outbound ESP (SPI per B's inbound SA)
    B->>B: SA lookup + integrity + anti-replay + decrypt
    B->>A: B's outbound ESP (SPI per A's inbound SA)
    A->>A: SA lookup + integrity + anti-replay + decrypt
~~~

Do not manually configure the same key/sequence counter for both directions unless instructed by the product; IKEv2 manages SAs per standard and policy.

## 4. Tunnel mode: wrapping the entire original IP packet

In **ESP tunnel mode**, the original IP packet is treated as the **inner packet** and placed inside the protected payload area. A **new outer IP header** is added for Internet/WAN routing between the **IPsec endpoints**, typically two security gateways.

~~~text
Before IPsec:
  [ IP-inner: client -> server ][ TCP ][ TLS data ]

ESP tunnel mode (encryption + authentication):
  [ IP-outer: gateway A -> gateway B ]
  [ ESP header: SPI, sequence ]
  { ENCRYPTED: [ IP-inner ][ TCP ][ TLS data ]
               [ ESP padding / trailer ] }
  [ ESP integrity/tag per algorithm ]

Visible on the WAN path:
  Outer source/destination IP, ESP header, size, timing

Not visible in plaintext if encryption is properly configured:
  Inner source/destination IP, TCP ports, encapsulated content
~~~

The **curly braces** illustrate the confidentiality boundary, not an exact byte layout for every algorithm. Tag, IV/nonce, and padding positions and formats depend on the transform/algorithm; do not use the diagram as a full binary specification.

### 4.1. Site-to-site path

~~~mermaid
flowchart LR
    C["Client 10.10.10.20"] --> GA["IPsec Gateway A | public 198.51.100.10"]
    GA ==>|"ESP tunnel over WAN: outer IP 198.51.100.10 → 203.0.113.10"| GB["IPsec Gateway B | public 203.0.113.10"]
    GB --> S["Server 10.20.20.30"]
~~~

The packet from the client initially carries **10.10.10.20 → 10.20.20.30**. Gateway A selects packets matching IPsec policy/routing, encrypts the inner packet, and sends it between the two public gateway IPs. Gateway B verifies, decrypts, and **forwards the inner packet** to the server according to its routing, firewall, and segmentation.

**IPs 198.51.100.0/24 and 203.0.113.0/24 are TEST-NET documentation ranges** used for illustration. In an isolated lab they can be replaced with properly allocated addresses.

### 4.2. What does tunnel mode hide and not hide?

- Hides the **inner IP header, protocol payload, and contents** from observers on the WAN segment when properly encrypted.
- Does **not** hide outer gateway IPs, traffic existence, packet sizes, direction, timing, or overall traffic characteristics.
- Does not guarantee traffic **before gateway A** and **after gateway B** is encrypted; if internal LANs lack TLS/mTLS/host IPsec, those segments carry separate risks.
- Does not inherently restrict which applications may be accessed; requires **traffic selectors, routing, firewall allow/deny, IAM, DNS policy**, and endpoint authentication.
- Does not turn an inner source IP into proof of user authentication; the gateway trusts the peer/SA within a scope, while **internal users/devices** must still be governed.

### 4.3. When to use it?

**Tunnel mode** fits when **a security gateway represents many devices behind it**, since internal hosts do not need to run IPsec per connection. It also fits when a **remote-access client** creates a tunnel from the endpoint to the gateway and receives a virtual inner address to access enterprise resources.

Tunnel mode does not require **two different LANs**: a single client can still act as an IPsec endpoint. The defining aspect is **having an inner IP packet wrapped in an outer IP header**.

## 5. Transport mode: protecting payload, keeping current IP header

In **ESP transport mode**, the existing IP header continues to be used as the forwarding IP header. ESP is inserted after the corresponding IP header (per applicable IPv4/IPv6 standards) and protects the **upper-layer payload**, such as a TCP segment or an upper protocol over IP.

~~~text
Before IPsec:
  [ IP: host A -> host B ][ TCP ][ Application data ]

ESP transport mode (encryption + authentication):
  [ IP: host A -> host B ]
  [ ESP header: SPI, sequence ]
  { ENCRYPTED: [ TCP ][ Application data ]
               [ ESP padding / trailer ] }
  [ ESP integrity/tag per algorithm ]

On the wire:
  Original source/destination IPs remain visible outside ESP.
  TCP/UDP headers and data are protected if inside ESP payload.
~~~

Unlike tunnel mode, **transport mode does not create a complete new inner IP header to encrypt**. Thus end-to-end IP address metadata remains visible on the wire (aside from any other tunnel/NAT layers that may exist and IPv6 extension header specifics).

### 5.1. Host-to-host transport mode

~~~mermaid
flowchart LR
    A["Host A 192.0.2.10 | IPsec endpoint"] ==>|"ESP transport mode"| B["Host B 192.0.2.20 | IPsec endpoint"]
~~~

Host A and B both participate in IPsec. The sender processes ESP before transmitting the packet onto the network; the receiver decrypts and passes the protected data up to the corresponding protocol stack.

**Benefits:** Does not add an outer IP header solely to create an IPsec tunnel; suits direct communication protection between two IPsec-capable hosts. **Limitations:** Managing identity, keying, policies, endpoint compatibility, and device state can become complex across many hosts; original addresses remain exposed as outer metadata.

### 5.2. Transport mode is not limited to host-to-host

A valid use case is **GRE over IPsec transport mode** between two routers/gateways. GRE already encapsulates internal traffic into an IP packet between **GRE endpoints**; ESP transport mode can protect the **GRE payload** of that packet.

~~~text
Inner application packet:
  [ IP-client -> IP-server ][ TCP ][ Data ]

GRE encapsulation:
  [ IP-GRE-router-A -> IP-GRE-router-B ]
  [ GRE ][ IP-client -> IP-server ][ TCP ][ Data ]

ESP transport protecting GRE packet:
  [ IP-GRE-router-A -> IP-GRE-router-B ]
  [ ESP header ]
  { ENCRYPTED: [ GRE ][ IP-client -> IP-server ][ TCP ][ Data ]
               [ ESP trailer ] }
  [ ESP integrity/tag ]
~~~

Because **GRE already provides tunneling**, transport mode can protect GRE without adding another IP-in-IP layer from ESP tunnel mode. However, **GRE itself does not encrypt**, and not every device/system supports the same GRE + IPsec combination. Depending on topology, IPsec tunnel mode protecting GRE may also exist with different overhead.

## 6. Comparing tunnel mode and transport mode

| Criterion | ESP tunnel mode | ESP transport mode |
| --- | --- | --- |
| **New IP header added by mode** | **Yes, new outer IP header** | **No outer IP header added** solely by IPsec |
| **Protected portion** | Entire **inner IP packet**, including inner IP header | **Payload behind the respective IP header** |
| **IP addresses visible on WAN** | Outer gateway/endpoint IPs | Existing source/destination IPs of the protected packet |
| **Inner IP header encrypted** | Usually **yes**, when ESP uses encryption | No inner IP header added by IPsec |
| **Common role** | Security gateway ↔ gateway, remote client ↔ gateway | Host ↔ host; protecting tunnels such as GRE |
| **Multi-host behind gateway support** | Natural when wrapping inner packets from many hosts | Needs another tunneling mechanism or suitable endpoint architecture |
| **Header cost** | ESP and outer IP (plus NAT-T if used) | ESP (plus NAT-T if used); generally less IPsec overhead |
| **Hides inner subnets** | Can hide inner source/destination within encrypted segment | Source/destination IPs of protected packet remain visible |
| **NAT, routing, firewall** | Must control both outer and inner flows | Must consider original endpoints/headers and NAT-T support |
| **Application protection** | Protects segment from IPsec endpoint A to B | Protects segment from IPsec endpoint A to B |

Do not say "transport is always better because it is faster": overhead is **one** factor. Throughput and latency also depend on algorithms, CPU/crypto offload, MTU, NIC, packet size, packet rate, and whether the mode satisfies the required trust boundary.

### 6.1. Two quick decision questions

1. **Are the two IPsec endpoints directly the two IP endpoints needing protection?** If so, transport mode is a candidate; evaluate NAT, identity, and device support.
2. **Need to protect networks/hosts behind security gateways or hide the entire inner IP packet?** Tunnel mode is usually the natural choice.

If using **GRE/L2TP or another tunnel**, account for the existing encapsulation layer; do not blindly apply a "gateways always use tunnel mode" rule regardless of protocol.

## 7. How do ESP and AH differ from modes?

**Authentication Header (AH)** is an IPsec protocol distinct from ESP. AH provides **packet origin authentication/integrity and anti-replay** per SA; **AH does not provide payload encryption/confidentiality**. AH also protects selected IP header fields defined as immutable or predictable in transit, so it is typically **poorly compatible with NAT** that alters IP addresses.

| Characteristic | ESP | AH |
| --- | --- | --- |
| Confidentiality | Available when an encryption algorithm is chosen | **No** |
| Integrity/authentication | Available per chosen algorithm and configuration | Core capability |
| Anti-replay | Available when properly configured/enabled | Available when properly configured/enabled |
| Tunnel/transport mode | **Both** | **Both** |
| NAT traversal | Commonly uses **ESP over UDP NAT-T** | No equivalent widespread NAT-T for AH; NAT easily breaks checks |
| Practical VPN usage | Very common | Less common in modern VPN deployments |

**Mode ≠ protocol.** One can say "ESP tunnel" or "ESP transport"; AH tunnel/transport also exist. In practice, prefer ESP/IKEv2 configurations with modern algorithms supported by policy and platforms, rather than assuming AH is required for integrity.

### 7.1. Can ESP operate without encryption?

Specifications allow ESP configurations that protect integrity only without encrypting the payload; hence the claim **"seeing ESP guarantees payload confidentiality"** is overreaching. For VPNs needing data confidentiality, verify the **actual negotiated transform/SA** and policies mandating encryption, not just "tunnel UP".

## 8. Overview diagram of encapsulation layers

~~~mermaid
flowchart TD
    P["Original packet: IP-inner | TCP/UDP | App"] --> M{"Choose ESP mode"}
    M -- "Tunnel" --> T["IP-outer | ESP | encrypted IP-inner + payload | tag"]
    M -- "Transport" --> R["Existing-IP | ESP | encrypted transport payload | tag"]
    T --> W["WAN: routed by outer IP"]
    R --> V["WAN: routed by existing IP header"]
    W --> D["IPsec peer: SA lookup, anti-replay, decrypt"]
    V --> D
    D --> F["Policy + routing + firewall + application"]
~~~

For **transport mode protecting GRE**, the existing IP header on the transport branch can be the header created by GRE, with the user packet inside GRE. Do not confuse the concept of **existing IP header at the moment IPsec is applied** with fixed application addresses in every architecture.

## 9. How does IKEv2 establish security for tunnel/transport?

**Internet Key Exchange version 2 (IKEv2)** is the protocol that negotiates and manages Security Associations for IPsec: authenticating peers per configuration, exchanging keys, selecting algorithms/policies, and maintaining/replacing SAs. IKEv2 is not "the tunnel mode data layer"; **ESP** handles most protected data traffic.

Conceptually, IKEv2 involves two objects:

- **IKE_SA:** Security association protecting IKE control messages between two peers, including IKE keys and state.
- **CHILD_SA:** Set of SAs protecting **data flows** over IPsec (typically one SA per direction), bound to transforms and **Traffic Selectors (TS)**.

### 9.1. High-level negotiation sequence

~~~mermaid
sequenceDiagram
    participant A as IPsec Peer A
    participant B as IPsec Peer B
    A->>B: IKE_SA_INIT: proposals, nonces, key exchange
    B->>A: IKE_SA_INIT: selected proposal, nonces, key exchange
    A->>B: IKE_AUTH: identity/authentication, CHILD_SA proposal, TS
    B->>A: IKE_AUTH: authentication, CHILD_SA result, TS
    Note over A,B: IKE_SA and CHILD_SA per valid negotiation
    A->>B: ESP protected data (SA A→B)
    B->>A: ESP protected data (SA B→A)
    Note over A,B: Rekey/liveness/recovery per capability and config
~~~

The diagram does not list every payload, supplemental message, EAP exchange, NAT scenario, or negotiation failure. In IKEv2, one **IKE_SA** can manage **multiple CHILD_SAs** depending on design. **Tunnel mode is typically the default negotiated under IKEv2**, whereas transport mode involves request/agreement mechanisms between both peers; do not assume one peer can force transport mode if the other does not support it.

### 9.2. Parameters requiring agreement

| Parameter | Role | Common failure |
| --- | --- | --- |
| Peer address/identity | Connect to the right partner, separate transport IP from verified identity | Correct peer IP but certificate/ID mismatch |
| Authentication | PSK, certificate, or supported method | Weak PSK, expired certificate, wrong trust store |
| IKE algorithms | Protect the IKE control channel | No shared proposal between sides |
| Key exchange group | Negotiate session secret using approved group | Peer supports only weak/incompatible groups |
| ESP algorithms | Confidentiality/integrity for data plane | One side requires AEAD, other only configures another transform |
| **Mode** | Tunnel or transport for data SA | Sides disagree on mode/encapsulation |
| Traffic selectors | IP ranges/protocols/ports belonging to CHILD_SA | Non-overlapping selectors or missing prefixes |
| Lifetime/rekey | SA replacement interval to avoid expiry disruption | Rekey failure, device holds stale SA |
| NAT-T/UDP encapsulation | Carry ESP through NAT when needed and supported | UDP 4500 blocked or NAT drops mapping |
| Route/forwarding | Send appropriate traffic into IPsec path | CHILD_SA UP yet application traffic never enters SA |

**IKE authentication does not prove every user behind a gateway was individually authenticated.** A site-to-site gateway can authenticate an organization/peer, while host and user privileges must still be protected by firewall/IAM/NAC/mTLS or other layers.

### 9.3. CHILD_SA rekey, liveness, and availability

Rekeying rotates keys/SAs periodically or by policy. During transition, both peers must handle old/new SAs per protocol and device limits. If lifetime management, retransmission, clocks, peer reachability, or NAT mappings misbehave, **the VPN can appear connected while data sessions stall**.

**Perfect Forward Secrecy (PFS)** is commonly discussed at key exchange: using appropriate ephemeral key exchanges reduces the impact of later long-term key compromise, depending on the threat model and algorithm properties. Distinguish protection of the **IKE_SA**, use of **Diffie–Hellman when creating/rekeying CHILD_SA**, and specific platform options; do not claim checking a "PFS" box always protects every key/session with identical semantics.

## 10. Traffic Selectors, SPD, and SAD

IPsec does not necessarily process every packet sent to an IPsec peer. The system maintains **traffic selection policies** and **SA state** determining which packets need protection, may bypass, or must be discarded.

### 10.1. Security Policy Database (SPD)

**SPD** defines packet handling by selector: which packets to **PROTECT** with IPsec, which may **BYPASS**, and which to **DISCARD**. In practice, products may represent this via policies, objects, tunnel interfaces, rule tables, or other configurations; not every admin interface exposes SPD by exact name.

~~~text
Example logical policy for site-to-site:

Internal source 10.10.10.0/24  → dest 10.20.20.0/24:
  PROTECT via approved IPsec tunnel

Guest source 10.10.90.0/24     → dest 10.20.20.0/24:
  DISCARD / DENY per segmentation

Other Internet traffic:
  Apply separate internet egress policy; do not enter VPN automatically
~~~

### 10.2. Security Association Database (SAD)

**SAD** holds state for processing SAs, such as **SPI, algorithms, keys, sequence/anti-replay, lifetime, and endpoints/mode** per the specific model. Upon receiving ESP, the peer must look up the right SA before verifying authentication and decrypting.

### 10.3. Traffic Selectors (TSi, TSr) in IKEv2

**Traffic Selectors** constrain traffic accepted across a CHILD_SA, such as source/destination prefixes/ranges, protocol, and port ranges where applicable. Pay attention to **each peer's perspective**: gateway A's "local subnet" selector is gateway B's corresponding "remote subnet".

| Gateway A | Gateway B |
| --- | --- |
| Local: 10.10.10.0/24 | Remote: 10.10.10.0/24 |
| Remote: 10.20.20.0/24 | Local: 10.20.20.0/24 |
| Protect only required scope | Accept corresponding scope per privilege |

Both sides can **narrow** traffic selectors per IKEv2 rules and supported policies. Do not deduce from "IPsec SA established" that every subnet you want is in the CHILD_SA; inspect the **actually negotiated TS** and traffic counters.

### 10.4. Traffic selectors differ from firewall authorization

**TS defines which traffic belongs to an SA**; it does not replace application control and segmentation. If TS is **0.0.0.0/0** on a tunnel interface, that does not mean every remote host has permission to reach every DB. **Routes, firewall policies, identity, security groups, NAT, and target services** still govern access permissions.

## 11. Site-to-site VPN: going from LAN A to LAN B

### 11.1. High-level diagram

~~~mermaid
flowchart LR
    L["LAN A 10.10.10.0/24"] --> A["Gateway A"]
    A ==>|"IKEv2 + ESP tunnel mode over WAN"| B["Gateway B"]
    B --> R["LAN B 10.20.20.0/24"]
~~~

For site-to-site, **gateways A and B are the IPsec endpoints**, while internal hosts simply send packets normally to their default gateway/routing domain. That makes **tunnel mode** appropriate: inner headers carry host A/B addresses, outer headers carry the two gateway addresses.

### 11.2. Step-by-step data path

1. Host A sends a packet from 10.10.10.20 to 10.20.20.30.
2. Routing at Site A directs the packet to the gateway with the policy/route for Site B.
3. Gateway A checks source/destination zones, routes/selectors, and firewall policy.
4. The inner packet is encrypted and authenticated as **ESP tunnel**, with outer source/destination set to gateway addresses by design.
5. The WAN forwards the packet by outer IP; WAN observers cannot see inner IPs when ESP encrypts properly.
6. Gateway B checks SA, anti-replay, decrypts, validates inbound policy, and routes the inner packet into LAN B.
7. Server B replies to Host A via the appropriate route; Gateway B encrypts using the **B→A direction SA**.
8. Host A receives the response if **return routes, security policies, NAT, MTU, and applications** are all valid.

**The return path is mandatory:** Tunnel A→B having outbound ESP packets and rising counters does not guarantee the B→A return path works. With segmentation, Site B must allow legitimate flows and block unauthorized ones rather than simply doing "ALLOW entire subnet because VPN peer is trusted".

### 11.3. Policy-based VPN and route-based VPN

These are **methods of selecting/directing traffic into IPsec**, not alternate names for tunnel mode/transport mode.

| Model | Overview | What to check |
| --- | --- | --- |
| **Policy-based** | Policies/selectors define which flows require IPsec | Local/remote selector compatibility, NAT exemption, subnet changes |
| **Route-based** | Uses a virtual tunnel interface (VTI/XFRM interface or equivalent) and routing directs traffic to the interface | Routes/VRFs, firewall zones, actual TS, and interface state |
| **Dynamic routing over tunnel** | BGP/OSPF or similar mechanism runs over/via a compatible tunnel | Peer reachability, keepalives, route filtering, and loop prevention |

A route-based VPN still uses **IPsec SAs and traffic selectors**; depending on the solution, TS may be broad so routing/zone policies decide which flows pass. Do not say "route-based is automatically more secure than policy-based", nor equate a tunnel interface with encryption if no SA is active.

## 12. Remote-access VPN: laptops, mobile devices, and virtual IPs

In **remote-access IPsec**, the client is usually one **IPsec endpoint** and the organization's security gateway is the other. With **tunnel mode**, the client may be assigned an **inner/virtual IP** or route configurations to access authorized internal applications.

~~~mermaid
flowchart LR
    U["Remote client | outer IP: home/4G network"] -->|"IKEv2 auth + ESP tunnel"| G["Corporate VPN gateway"]
    G --> APP["Internal applications"]
    G -. "Firewall/Identity policy" .-> DB["Sensitive data/zones"]
~~~

### 12.1. Do not equate external and internal addresses

~~~text
Client on external Internet (outer):
  Public IP from ISP/NAT:  198.51.100.55
  Gateway public IP:       203.0.113.10

Logical address inside VPN (example):
  Assigned inner IP:       10.50.10.25
  Internal application:    10.20.20.30:443

On WAN after tunnel creation:
  [ IP-outer 198.51.100.55 → 203.0.113.10 ]
  [ UDP/NAT-T if applicable ][ ESP ]
  { inner IP 10.50.10.25 → 10.20.20.30, TCP 443 ... }
~~~

If the client sits behind NAT, the public IP in the example is the NAT address observed by the gateway, not necessarily the IP bound to the client NIC. All addresses are for illustration.

### 12.2. Full tunnel and split tunnel

| Configuration | Description | Benefits/risks |
| --- | --- | --- |
| **Full tunnel** | Traffic within configured scope (often including Internet egress) is sent via corporate VPN | Centralized egress control, but increases gateway load, latency, and VPN dependency risk |
| **Split tunnel** | Only certain ranges/services use VPN; other Internet traffic goes direct | Reduces gateway load, but requires clear endpoint, DNS, EDR, firewall, and anti-leak policies |

**Full/split tunnel is not a third IPsec mode.** It is a **routing policy deciding which traffic enters the VPN**; both normally use ESP tunnel mode. Alongside IPv4, verify **IPv6, split-horizon DNS, proxy settings, application routes, and forbidden bypasses**.

### 12.3. Client and device authentication

IKEv2 can combine certificates, supported auth methods, and **EAP** in remote-access architectures; a system may add **MFA, device posture, certificate lifecycle, permission groups, and session timeouts**. Check the **specific EAP method**, client platform, gateway verification, and deployment constraints.

**Tunnel encryption does not replace user authorization.** A connected VPN client may still be restricted to one set of apps and barred from DBs or network management. Firewalls behind the gateway should enforce **identity, subnet, application, and logging**, rather than trusting the entire VPN pool.

## 13. NAT traversal (NAT-T) and ports/protocols to note

Native ESP is typically carried directly as **IP protocol number 50**. ESP uses **no TCP/UDP ports** in that native transport. IKE typically uses **UDP 500** for negotiation; when NAT is detected or supported encapsulation is required, **NAT Traversal (NAT-T)** commonly uses **UDP 4500** for ESP-over-UDP and related IKE messages.

| Network component | Common signature | Notes |
| --- | --- | --- |
| Initial IKEv2 | UDP **500** | Negotiation and NAT detection per workflow |
| IKE over NAT-T | UDP **4500** | Distinguishes IKE messages from encapsulated ESP on this port |
| Native ESP | **IP protocol 50** | Not TCP/50 or UDP/50 |
| ESP over UDP (NAT-T) | **UDP 4500** | Adds UDP header; protects ESP payload per SA |
| Native AH | **IP protocol 51** | No equivalent widespread NAT traversal |

### 13.1. NAT-T packet format

~~~text
Tunnel mode without NAT-T:
  [ Outer IP ][ ESP hdr ][ encrypted inner packet ][ ESP tag ]

Tunnel mode with NAT-T:
  [ Outer IP ][ UDP 4500 ][ ESP hdr ]
  [ encrypted inner packet ][ ESP tag ]
~~~

On UDP 4500, **IKE messages** and **UDP-encapsulated ESP** are distinguished by standard framing; IKE carries a **Non-ESP Marker** per standard, while ESP encapsulation starts directly with the ESP header. **Do not assume every UDP 4500 packet is ESP data payload**.

### 13.2. NAT-T does not replace tunnel mode

**NAT-T is a layer encapsulating ESP over UDP to traverse NAT/firewalls**, not a third mode. It can appear with appropriate IPsec configurations; support/limitations of **transport mode across NAT** must be verified on both ends due to address/port/checksum interactions and implementation constraints.

### 13.3. Common NAT-T errors

- Peers reach UDP 500 but **UDP 4500 is blocked**, allowing IKE to start while data SAs fail to pass expected traffic.
- NAT mappings **expire** or Wi-Fi/4G network switches disrupt the connection.
- Multiple clients behind the same NAT requiring proper **session mapping** per peer.
- Higher MTU/fragmentation pressure from added UDP header, outer IP, and ESP overhead.
- Controls allow native ESP (protocol 50) but forget NAT-T, or vice versa.
- VPN gateway observes a NATed outer source IP, breaking **peer identity policy** if the system confuses source IP with verified identity.

The fix is not opening all inbound traffic: configure only required ports/protocols and peers, limit access, protect the control plane, inspect logs on both sides, and maintain NAT-T/keepalive per standard/platform.

## 14. MTU, MSS, fragmentation, and encapsulation overhead

Every encapsulation layer consumes part of the WAN path's **Maximum Transmission Unit (MTU)**. If an inner packet is near the original MTU and adds outer IP, ESP header, IV/nonce, tag, padding, and potentially UDP NAT-T, the outer packet may **exceed Path MTU (PMTU)**.

### 14.1. Overhead varies with configuration

| Component | Illustrative cost | Condition |
| --- | --- | --- |
| Outer IPv4 header without options | **20 bytes** | Only in tunnel with outer IPv4 |
| Basic outer IPv6 header | **40 bytes** | Only in tunnel with outer IPv6; extension headers may add more |
| UDP header for NAT-T | **8 bytes** | When ESP is encapsulated over UDP |
| ESP header SPI + sequence number | **8 bytes** | Basic ESP header structure |
| ESP trailer/padding/tag | **Variable** | Depends on transform, IV, block alignment, algorithm, ESN |
| Inner IP header | **20 bytes basic IPv4** or **40 bytes basic IPv6** | Protected in tunnel mode; present from original packet |

**Do not deduce a single fixed overhead figure for all VPNs.** For example, AES-GCM and AES-CBC/HMAC differ in IV/nonce and padding/tag structure; GRE over ESP transport already carries pre-added GRE overhead.

### 14.2. Conceptual capacity calculation example

~~~text
Outer path PMTU:                  1500 bytes
Outer IPv4 (tunnel):                20 bytes
UDP NAT-T (if present):              8 bytes
ESP fixed header:                    8 bytes
IV/nonce, padding, trailer, tag:   varies by algorithm
--------------------------------------------------------
Capacity for inner IP packet
  < 1500 - 20 - 8 - 8  (due to remaining cryptographic overhead)
~~~

When transport mode avoids adding a dedicated outer IP header, overhead can be lower; packets on the wire must still fit within PMTU. **MSS clamping** adjusts TCP MSS only at suitable points; it does not automatically solve issues with **UDP, ICMP, IPv6 PMTUD, nested tunnels, or applications sending large datagrams**.

### 14.3. Broken MTU/PMTUD symptoms

Small requests over VPN succeed while large data transfers hang. Causes can include blocked ICMP needed for PMTUD, the gateway generating packets exceeding PMTU, dropped fragments, or inconsistent offload/tunnel path handling.

Safe diagnostic workflow:

1. Determine **outer link PMTU**, outer IPv4/IPv6 addressing, NAT-T, and ESP transform.
2. Check packet sizes sent and received, along with **fragmentation/PMTU/ICMP** counters on observable devices.
3. Inspect **TCP MSS** of affected flows compared to working flows.
4. Perform controlled tests in lab/staging with varying packet sizes; do not use traffic floods.
5. Adjust MTU/MSS or path settings **per device documentation**, and verify apps and UDP/IPv6 traffic after changes.

**Principle:** Do not blindly disable all ICMP; specific ICMP/ICMPv6 messages are essential for PMTUD and IP operation.

## 15. Anti-replay, keys, identity, and security boundaries

### 15.1. How does anti-replay work?

ESP uses a **sequence number** so the receiver can detect packets that already arrived or fall too far behind the acceptance window, depending on mechanism and settings. This helps mitigate **replay** of SA packets.

~~~text
Illustrative example (not full algorithm):
  Receive seq=100: accept if integrity/SA valid
  Receive seq=101: accept if integrity/SA valid
  Receive seq=100 again: may be dropped as duplicate

WAN ordering:
  Packets may arrive out of order.
  Anti-replay must use a sliding window, rather than
  simply requiring strictly consecutive sequence increments.
~~~

**Extended Sequence Numbers (ESN)** and anti-replay window size depend on support and negotiation. When routing asymmetry, load balancing, or failover causes **significant reordering**, legitimate packets outside the window may be dropped; diagnose counters and path design instead of disabling anti-replay arbitrarily.

### 15.2. Integrity does not mean the peer is completely safe

ESP can verify that a packet belongs to a **valid SA and key**, but:

- It does not verify that a server/web application has no vulnerabilities.
- It does not prove every user/host behind the gateway is trustworthy.
- It does not protect decrypted data at the endpoint from malware on that endpoint.
- It does not prevent observers from analyzing **traffic patterns, gateway addresses, and timing**.
- It does not automatically protect out-of-tunnel DNS resolution, routing bypasses, split tunnel policies, or weak key management.

### 15.3. Key management recommendations

- Use **IKEv2** and strong algorithm suites approved by organizational policy, applicable standards, and supported on both sides.
- Manage **certificate trust chains**, peer identities, expiration, revocation, and account/secret lifecycles.
- With PSKs, use strong random secrets with least privilege and avoid sharing across too many peers; consider certificates where appropriate.
- Log **rekey failures, authentication failures, SA lifetimes**, and liveness; do not enable legacy/weak transforms just to "stop negotiation errors" without evaluation.
- For sensitive traffic, apply **TLS/mTLS and application controls** additionally per threat model even over an IPsec tunnel.

## 16. Packet capture and what can be concluded?

Depending on capture location, an analyst can observe:

| Capture point | In tunnel mode | In transport mode |
| --- | --- | --- |
| **Before IPsec encryption** at sender | Inner IP, TCP/UDP, and application per its own encryption state | Original IP header and upper-layer data |
| **On WAN** | Outer IP, ESP SPI/sequence, length/timing, NAT-T if used | Existing IP header, ESP SPI/sequence, length/timing |
| **After IPsec decryption** at receiver | Inner IP, protocol, and application after IPsec | Decrypted upper-layer payload |
| **Inside endpoint/browser after TLS** | Can see application data per privilege and observation point | Same |

### 16.1. *Read-only* observation commands on Linux

These are **illustrative learning commands**, solely for devices/networks you are authorized to manage; executing them is not required to understand the lesson.

~~~sh
# View xfrm policies and state from the Linux kernel (with proper privilege)
ip xfrm policy
ip xfrm state

# View host routes and policy-based routing
ip route show
ip rule show

# View addresses and interfaces
ip -br addr
~~~

**Special security note:** Output of **ip xfrm state** on some systems can **display algorithms and secret key material**. Therefore, even though it is a read-only command, **never screenshot, paste raw output, or export full logs** into unprotected tickets/chats. Prefer viewing **key-redacted status** through the product's secure admin interface. Never run commands on unauthorized systems.

### 16.2. Wireshark and IPsec

When a capture contains only encrypted ESP, Wireshark normally cannot recover inner packet contents without **valid SA keys and decryption configuration**. Do not collect or share Production VPN keys just to illustrate a lesson. In a private lab you can create two peers and examine the difference between outer IP, ESP, UDP NAT-T, and inner packets **on authorized data**.

**A "Connected" VPN in the UI is not enough:** Inspect IKE_SA/CHILD_SA, traffic selectors, tunnel routes, bidirectional packet/byte counters, NAT policies, firewall rules, and actual application behavior.

## 17. Choosing mode by trust boundary and threat modeling

Before selecting a mode, answer **which segment needs data protection, against whom, and who must read which IP header to route**. Using tunnel mode instead of transport mode does not inherently make the entire network architecture secure.

### 17.1. Identifying trust zones

~~~mermaid
flowchart LR
    A["Internal Endpoint Site A"] --> G1["Gateway A"]
    G1 ==>|"ESP tunnel mode: untrusted WAN"| G2["Gateway B"]
    G2 --> B["Internal Endpoint Site B"]
    G1 -. "Policy / logging" .-> FW1["Firewall zone Site A"]
    G2 -. "Policy / logging" .-> FW2["Firewall zone Site B"]
~~~

From endpoint A to gateway A, data may not be protected by IPsec if VPN runs only between gateways. The segment from gateway B to endpoint B can also be plaintext at the IPsec layer, though applications may use separate TLS. With **host-to-host transport mode**, IPsec protects directly between the two hosts, while risks on the **endpoint/process** itself remain.

### 17.2. Threat modeling for IPsec modes

| Scenario | Impact | Controls to review |
| --- | --- | --- |
| **Eavesdropping on WAN** | Data exposure if ESP lacks proper encryption | ESP transforms, actual SAs, keys, and mandatory configs |
| **Inner addressing exposure** | Exposes internal addresses across WAN if not wrapped as intended | Tunnel mode with encryption; verify capture on untrusted link |
| **Outer metadata exposure** | Reveals gateway IPs, timing, packet sizes even with encrypted payload | Traffic analysis threat model; do not promise anonymity |
| **Impersonated VPN gateway** | Client connects to wrong peer | Verify certificates/peer identity/trust chain, prevent downgrade |
| **PSK or private key leak** | Peer impersonation or loss of protection per exposure scope | Secret/certificate management, rekey, revocation, audit |
| **Overly broad traffic selectors** | Sends unintended traffic into VPN or lets gateway reach sensitive subnets | SPD/TS review, routing, zone firewalls, identity |
| **Split tunnel policy bypass** | Internet egress/IPv6/DNS leaves outside observation points | Endpoint policy, DNS routing, EDR/WAF, IPv6 tests |
| **Tunnel route leak** | Dev/Guest connects to Prod/Management unintentionally | VRF, route filtering, ACL, segmentation, DENY regression |
| **Replay/reordered packets** | Duplicate or valid packets dropped during path changes | Anti-replay, route stability, window diagnostics |
| **NAT-T blocked/mapping expired** | VPN loses traffic or reconnects constantly | UDP 500/4500 policy, keepalives, NAT/session monitoring |
| **IKE/ESP SA mismatch** | "Connected" without passing data | IKE/CHILD_SA, mode, transforms, TS, and counters |
| **IPsec gateway compromised** | Data decrypted or policy altered at trust boundary | RBAC, MFA, hardening, firmware, logs, and key protection |
| **Security gateway HA state loss** | Old sessions reset/asymmetric routing post-failover | Peer health, SA sync where supported, routing, app reconnect |

### 17.3. Choosing mode by scenario

| Context | Typically suitable mode | Reason |
| --- | --- | --- |
| **Branch ↔ data center** with many devices behind gateways | **ESP tunnel** | Wraps inner packets; two gateways represent multiple hosts |
| **Cloud VPC ↔ on-prem** site-to-site | **ESP tunnel** | Protects internal prefixes across WAN and peer gateways |
| **Remote-access laptop ↔ corporate VPN gateway** | **ESP tunnel** | Virtual inner address, split/full tunnel, user/device authorization |
| **Two hosts directly supporting IPsec** | **ESP transport** is a candidate | Protects upper-layer traffic directly between the two endpoints |
| **GRE router ↔ GRE router with existing outer GRE IP header** | **ESP transport** may fit | Protects GRE payload without adding a separate ESP outer IP |
| **Requirement to encrypt inner IP header over WAN** | **ESP tunnel** | Inner source/destination sit inside the encrypted portion |
| **HTTPS app to public Internet without IPsec peer** | Usually **TLS**, do not force IPsec | HTTPS does not require Internet endpoints to support IKEv2/ESP |
| **L2TP/IPsec or vendor-specific overlay** | Protocol and platform dependent | Existing tunnel layer and mode must match implementation docs |

**Do not use mode as an authorization mechanism.** After packets are decrypted, always apply appropriate **security zone policies, identity, service access, and logging**.

## 18. Investigation procedure when IPsec fails

Operators commonly face three states: **IKE does not come up**, **IKE comes up without CHILD_SA**, or **SAs exist yet application data does not flow**. Each state has different causes; do not alter all configurations at once.

### 18.1. Step 1 — Confirm peer reachability and protocols

- Identify **peer addresses, interfaces, NAT**, UTC time, and recent changes.
- Check DNS if peers are identified by FQDN; verify paths for **UDP 500/4500** and IP protocol 50 for native ESP.
- Verify security groups/ACLs/provider policies permit **IKE/ESP** properly; inspect directionality and stateful/stateless behavior.
- If NAT is present, confirm peers transitioned to UDP encapsulation and NAT mappings remain alive.

**Do not open all protocols from the Internet** as a "quick test". Use logs and approved checks against exact relevant addresses/ports.

### 18.2. Step 2 — Check IKE and authentication

| Indicator | Cause category |
| --- | --- |
| No IKE response | Wrong peer IP/route, upstream ACL, UDP blocked, NAT, or peer service failure |
| Authentication failure | PSK/certificate/peer ID, trust chain, authentication policy |
| No matching IKE proposal | Non-overlapping algorithms/key-exchange groups |
| IKE_SA established without CHILD_SA | ESP proposals, mode, traffic selectors, or peer permissions |
| Constant SA rekey/reconnect | Lifetime/liveness, policy mismatch, NAT mapping, HA, or device overload |

Never export **private keys, raw IKE secrets, or SA key material** to share with support; use redacted logs.

### 18.3. Step 3 — Check mode and selectors

Clarify explicitly:

1. Do both sides intend **ESP tunnel or transport**?
2. For tunnel mode, are **inner local/remote prefixes** inside TS? Are outer endpoint addresses the right peers?
3. For transport mode, do the two **IPsec endpoints** match the existing IP headers needing protection?
4. For GRE over transport, do GRE endpoints, IP protocol 47, and IPsec policies apply cleanly to the GRE packet (after GRE header creation)?
5. Is **selector narrowing** excluding certain subnets/ports from the CHILD_SA?
6. Are DMZ/Dev/Prod zones and DENY flows still blocked even if TS accepts traffic?

### 18.4. Step 4 — Inspect routes, NAT, firewall, and counters

~~~text
Client:
  src IP:port / dst IP:port / protocol
  route to VPN gateway or virtual tunnel interface

Gateway A:
  SPD/route match?  outbound CHILD_SA byte/packet counter rising?
  NAT/no-NAT policy?  which ALLOW/DENY rule matched?

WAN:
  ESP protocol 50 or UDP-encapsulated 4500 traversing?
  what are outer peer IPs, MTU/fragmentation?

Gateway B:
  inbound CHILD_SA counter rising? integrity/replay drops?
  inner packet post-decrypt routed/allowed properly?

Server:
  receives request? where does return route to client IP go?
~~~

A classic sign: **SA exists yet outbound counter stays at 0**, suggesting traffic is not routed/selected into the SA. Conversely, **A outbound rises while B inbound stays flat** points to WAN path, NAT-T, filters, or the peer. If **B inbound rises yet the server sees no data**, check **post-decryption** firewall/routing/NAT. Counter interpretation varies by vendor: some count pre/post-encryption or filter differently.

### 18.5. Step 5 — Verify MTU, return path, and application

When small pings work but large HTTP transfers fail, check **PMTUD/MSS**. When only one subnet fails, check **TS, policies, more specific route prefixes, and NAT exemption**. When one direction works, check **asymmetric routing, SA mapping, and return routes**. When data reaches the server yet the app fails, inspect **TLS, DNS, certificates, authorization, and backend**.

### 18.6. Step 6 — Controlled change and rollback

Every change to mode, cipher, TS, route, NAT, or firewall should record:

~~~text
Incident/change ID:
Time UTC:
Peer identities and roles:
Expected mode: tunnel/transport
IKE/CHILD_SA summary: no secrets
Local/remote TS and environment:
Outer IP and NAT-T path:
Observed counters and application impact:
Proposed adjustment:
Security impact and approvals:
Rollback plan:
Post-change ALLOW/DENY test evidence:
~~~

Specifically, **never switch an entire site-to-site VPN to transport mode just because the tunnel fails to come up**. When two gateways protect underlying LANs, bare transport mode cannot carry inner packets as required by the architecture.

## 19. Case study 1: site-to-site wrongly configured with transport mode

**Fictional context:** Site A has subnet **10.10.10.0/24**, Site B has **10.20.20.0/24**. Two firewalls are tasked with establishing a VPN between the two LANs; the deployment team is used to transport mode for protecting direct **firewall A ↔ firewall B** traffic and applies it to the site-to-site policy.

### 19.1. Intended vs. deployed setup

~~~text
Intended:
  Inner IP 10.10.10.20 -> 10.20.20.30
  Outer IP 198.51.100.10 -> 203.0.113.10
  ESP tunnel mode protecting the entire inner packet.

Misconfigured:
  ESP transport mode on gateway IP packets
  198.51.100.10 -> 203.0.113.10
  with no GRE/other tunnel to carry inner packets.

Consequence:
  Policy protecting gateway-to-gateway packets does not
  provide IP-in-IP encapsulation to carry LAN-to-LAN traffic as designed.
~~~

Do not assume every product will negotiate the SA and silently drop data: some platforms **reject invalid mode/policy upfront**. Behavior depends on the product and selector matching; the core point is a **mismatch between encapsulation and the traffic requiring protection**.

### 19.2. Investigation approach

| Evidence | Possible observation | Remediation step |
| --- | --- | --- |
| IKE_AUTH / CHILD_SA | Mode mismatch or incompatible TS | Compare both sides; do not randomly swap algorithms |
| Outbound ESP counters | Rise only for gateway-to-gateway packets, not LAN traffic | Check routes/selectors and tunnel purpose |
| WAN capture | No ESP representing test LAN traffic | Verify whether packets are selected into IPsec |
| Inner subnet reachability | TCP/HTTPS from LAN A to LAN B fails | Inspect forward/return paths, routes, zone policies |
| Change record | Actual requirement is gateway-to-gateway site-to-site | Switch design to approved ESP tunnel mode |

### 19.3. Remediation

1. Confirm LAN prefixes, owners, segmentation, and permitted apps.
2. Configure **ESP tunnel mode** and proper selectors/routes per the gateway pair documentation.
3. Verify NAT/no-NAT, routes to protected prefixes, anti-spoofing, and gateway firewall rules.
4. Restrict **ALLOW** rules to required servers/ports; preserve **Dev → Prod DB DENY** tests.
5. Measure IKE/CHILD_SA, bidirectional ESP counters, and end-to-end apps; maintain a rollback plan.

**Lesson:** Calling something "VPN" or having an "SA up" says little about traffic carriage. Understand **which** IP headers are created, preserved, or encrypted.

## 20. Case study 2: remote-access VPN comes up but traffic bypasses

**Fictional context:** An employee connects an IKEv2 VPN in tunnel mode from public Wi-Fi. The UI reports *Connected*; the user can reach internal apps over IPv4, yet a test application with a public IPv6 address goes directly over Wi-Fi, violating the intent that "all work traffic must be controlled."

### 20.1. Causes to investigate

- **IPv4 full tunnel** policy was configured, yet **IPv6 lacks matching routes/selectors**, letting some IPv6 traffic exit outside the VPN.
- DNS returns **AAAA** records while split DNS and split tunnel policies cover only IPv4.
- Certain apps use **proxies/DoH** or independent networking per endpoint policy.
- Endpoint has multiple interfaces and **route metrics** change after Wi-Fi/VPN reconnect.
- Gateway has broad TS yet **client routing** still does not send traffic down the protected path.

### 20.2. Analysis and remediation

1. Clarify **intent**: what does full tunnel cover across IPv4, IPv6, DNS, and traffic classes?
2. Inspect client effective routes, **IPv4/IPv6 selectors**, and active DNS resolvers via authorized logs and checks.
3. Verify VPN gateway policies permit needed flows and block unauthorized ones.
4. Configure routing/endpoint security across relevant address families to avoid **IPv6 bypass**; if IPv6 tunneling is not yet supported, design explicit mitigations rather than hiding the gap.
5. Test user journeys, especially apps with A/AAAA, DNS, authentication, and proxies.
6. Test client switches from Wi-Fi to 4G, NAT mapping changes, tunnel reconnect, and logout; confirm routes are added or removed properly.

**Lesson:** **Tunnel mode** protects packets **selected into the tunnel**; it **does not automatically force every connection on the device into the VPN**. Path control is the combined result of traffic selectors, client routes, DNS, endpoint posture, and policy.

## 21. Offline Python lab: inspecting metadata and calculating IPsec overhead

This lab uses **pre-defined synthetic figures and packets**; it creates no real VPN, emits no packets, and touches no external firewall or network. Goal: illustrate **differences in metadata exposed outside ESP** and show why tunnel mode typically adds bytes for an outer IP header.

### 21.1. Modeling a packet

Assume an original IP packet of **1,200 bytes**, consisting of inner IP header + upper-layer payload. Choose a combined **assumed 32 bytes** for IV/nonce/trailer/tag/padding to do the math; this figure is **not a fixed standard overhead of AES-GCM or any specific product**. Fixed ESP header is 8 bytes, outer IPv4 is 20 bytes, and NAT-T UDP is 8 bytes in this example.

~~~python
from dataclasses import dataclass
from typing import Literal

Mode = Literal["tunnel", "transport"]


@dataclass(frozen=True)
class IPsecExample:
    mode: Mode
    original_ip_bytes: int
    source_ip: str
    destination_ip: str
    gateway_a: str
    gateway_b: str
    nat_t: bool = False
    # These numbers are hypothetical figures for learning only.
    esp_fixed_header_bytes: int = 8
    crypto_overhead_bytes: int = 32
    outer_ip_header_bytes: int = 20


def describe(packet: IPsecExample) -> dict:
    if packet.original_ip_bytes <= 0:
        raise ValueError("Original packet size must be positive")
    if packet.mode not in ("tunnel", "transport"):
        raise ValueError("Unsupported mode")

    # Transport keeps existing IP header; tunnel adds an outer IP header.
    added_outer = packet.outer_ip_header_bytes if packet.mode == "tunnel" else 0
    added_udp = 8 if packet.nat_t else 0
    length = (
        packet.original_ip_bytes
        + added_outer
        + added_udp
        + packet.esp_fixed_header_bytes
        + packet.crypto_overhead_bytes
    )

    visible_src = (
        packet.gateway_a if packet.mode == "tunnel" else packet.source_ip
    )
    visible_dst = (
        packet.gateway_b if packet.mode == "tunnel" else packet.destination_ip
    )
    return {
        "mode": packet.mode,
        "on_wire_bytes_estimate": length,
        "visible_ip_pair": (visible_src, visible_dst),
        "inner_ip_header_encrypted": packet.mode == "tunnel",
    }


sample = {
    "original_ip_bytes": 1200,
    "source_ip": "10.10.10.20",
    "destination_ip": "10.20.20.30",
    "gateway_a": "198.51.100.10",
    "gateway_b": "203.0.113.10",
}

tunnel = describe(IPsecExample(mode="tunnel", nat_t=True, **sample))
transport = describe(IPsecExample(mode="transport", nat_t=False, **sample))

for row in (tunnel, transport):
    print(
        row["mode"],
        "bytes=", row["on_wire_bytes_estimate"],
        "visible=", row["visible_ip_pair"],
        "inner_header_encrypted=", row["inner_ip_header_encrypted"],
    )

assert tunnel["on_wire_bytes_estimate"] == 1268
assert transport["on_wire_bytes_estimate"] == 1240
~~~

Expected output:

~~~text
tunnel bytes= 1268 visible= ('198.51.100.10', '203.0.113.10') inner_header_encrypted= True
transport bytes= 1240 visible= ('10.10.10.20', '10.20.20.30') inner_header_encrypted= False
~~~

### 21.2. Understanding lab limitations

- This is **size addition**, not real IPsec encryption; there are no real keys, authentication checks, or SA/anti-replay simulation.
- The 32-byte crypto overhead is a **teaching assumption** that varies by ESP transform; tags/IVs/padding/extension headers do not have a single fixed size.
- **inner_header_encrypted = True** holds only when ESP tunnel **has valid encryption enabled**; that is a premise of the lab.
- For **transport mode protecting GRE**, displayed source/destination are the **GRE tunnel IP header**, not necessarily the application client IP.
- Results exclude L2 headers, VLAN/MPLS, outer IPv6, extra GRE, TCP retransmissions, IP fragmentation, or cloud/provider encapsulation.
- Tunnel and transport use different NAT-T settings to show two sources of overhead; to isolate **mode** difference alone, set the same **nat_t** value for both cases.

### 21.3. Extension exercises

1. Run a thought experiment with **transport + NAT-T**; predict how many more bytes it adds over transport without NAT-T.
2. Change **outer_ip_header_bytes = 40** for a tunnel with basic outer IPv6; compare packet lengths.
3. Add an **is_encryption_enabled** field and report inner header confidentiality only when encryption is active.
4. Add **path_mtu = 1500** and warn when length exceeds the limit; explain why MSS or PMTUD may need adjustment.
5. Add a GRE+ESP transport case with **separate GRE overhead**, then distinguish it from the outer IP created by ESP tunnel mode.
6. Write a code-free quiz distinguishing what is **visible**, **encrypted**, and **authenticated** in an ESP packet.

## 22. IPsec tunnel/transport mode test matrix

All active tests must run in **lab/staging or an approved change window**, against peers and assets under your authority. Never scan external peers, block ISP/NAT paths, force failovers, or modify Production policies without authorization.

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| VPN-01 | Gateway A ↔ B negotiate permitted IKEv2 | IKE_SA authenticated with exact peer identity, approved proposal |
| VPN-02 | Site-to-site using **ESP tunnel mode** | WAN capture sees outer gateway IPs, inner IPs hidden when encrypted properly |
| VPN-03 | Host-to-host using **ESP transport mode** | WAN sees existing host IP headers, upper layer protected |
| VPN-04 | GRE protected by ESP transport per design | GRE/IPsec interoperate properly, inner application packets forwarded |
| VPN-05 | One peer requests tunnel, other transport | Negotiation fails or rejects mismatched mode per platform; no silent policy relaxation |
| VPN-06 | CHILD_SA TS only for 10.10.10.0/24 ↔ 10.20.20.0/24 | In-scope flows enter tunnel, out-of-scope not unintentionally permitted |
| VPN-07 | HTTPS app from LAN A to permitted LAN B server | TCP/TLS and app transactions succeed bidirectionally |
| VPN-08 | Unauthorized Guest/Dev to Prod DB | **DENY** even when VPN tunnel is UP and TS may be broad |
| VPN-09 | Native ESP across firewall/ISP | Allows IP protocol 50 when design requires, not confused with TCP/50 |
| VPN-10 | NAT-T behind a lab NAT gateway | IKE/ESP over UDP 4500 works, mapping stays stable |
| VPN-11 | NAT mapping change/reconnect | Peers recover or report error per target, without dropping identity validation |
| VPN-12 | Small packets and near-PMTU packets | No unexpected black-hole; counters/PMTUD/MTU verified |
| VPN-13 | Remote client switches Wi-Fi ↔ 4G | VPN reconnect/routes follow workflow, session/user identity remains valid |
| VPN-14 | Full tunnel/IPv4 + IPv6 | No unintended bypass path, DNS and endpoint policies intact |
| VPN-15 | Split tunnel for internal prefixes | Only selected traffic enters tunnel; rest follows explicit policy |
| VPN-16 | CHILD_SA rekey in lab | Traffic recovers/continues as designed, old key/SA not retained beyond policy |
| VPN-17 | Anti-replay sees duplicate packets in authorized engine sim | Duplicate handled per policy; protection not auto-disabled |
| VPN-18 | Two directions traverse different firewalls during HA/failover | Route/SA/session ownership causes no unintended bypass or drop |
| VPN-19 | Cloud route table/NAT exemption changed in lab | Counters and app tests show traffic takes right gateway/tunnel |
| VPN-20 | Weak IKE policy or wrong certificate/identity | Rejects unauthorized peer/proposal |
| VPN-21 | Post-decryption at gateway B | Inner traffic firewall/logging/segmentation remain active |
| VPN-22 | Tunnel teardown and rollback per runbook | Routes/SAs/policies revert to baseline, audit trail kept, no broad leftovers |

### 22.1. Template for recording a test case result

~~~text
Test ID:
Environment:
Date/time UTC:
Peer identity A/B:
IPsec mode and ESP transform:
Outer addresses and NAT-T:
Inner source/destination and protocol:
Negotiated IKE_SA/CHILD_SA summary (NO SECRETS):
Traffic selectors and route:
Expected allow/deny:
Observed encrypted/decrypted counters:
Application outcome:
Integrity/replay/MTU errors:
Owner/approval:
Rollback status:
~~~

**Two-layer verification:** (1) **Correct transport protection**: mode, crypto, selectors, peer identity, routing. (2) **Correct application and authorization**: legitimate transactions succeed, unauthorized traffic is denied, and monitoring/auditing have no blind spots.

## 23. Long-term IPsec monitoring and operations

| Category | Signals to monitor | Why it matters |
| --- | --- | --- |
| **IKE** | IKE_SA up/down, auth failures, proposal mismatch, liveness timeouts | Identify negotiation/peer identity failures |
| **CHILD_SA** | SPI/transform/mode/TS summary, rekey, inbound/outbound bytes | Confirm data plane and actual selectors |
| **ESP** | Integrity failures, anti-replay drops, invalid SPI, sequence/ESN state | Detect state errors, invalid traffic, or reordering |
| **NAT-T** | UDP 4500 reachability, NAT mapping/keepalive, reconnects | Catch network transitions and NAT issues |
| **Path** | Routes/VRFs, WAN loss, latency, PMTU, fragmentation | Detect asymmetric routing and MTU black-holes |
| **Performance** | Encryption CPU/offload, throughput, pps, tunnel concurrency | Prevent gateway overload at scale |
| **Remote access** | User/device auth, MFA status, virtual IP assignment | Protect identity and least privilege |
| **Segmentation** | Rule hits/denies between Prod/Dev/Management and VPN pools | Prove no unauthorized access paths exist |
| **Endpoint/cloud** | IPv4/IPv6 routes, DNS policies, effective cloud route tables | Catch split-tunnel leaks and bypasses |
| **Governance** | Certificate/PSK lifecycle, firmware, change history, backups | Auditing and reducing risk of control loss |

### 23.1. Upgrades and compatibility

When upgrading VPN gateways/clients:

1. Check **mode, IKE/ESP algorithms, proposal sets, traffic selectors**, and certificate validation.
2. Verify supported **client/server version pairs**, especially EAP/MFA and NAT-T on mobile devices.
3. Measure impact on **rekey, tunnel reconnect, PMTU** in the lab.
4. Test **full/split tunnel, IPv4/IPv6, DNS, and route-based/policy-based** per active profiles.
5. Prepare rollback and a plan to retire legacy transforms/PSKs after successful cutover.

### 23.2. Tracking license/HA and capacity limits

A VPN cluster may have limits on **tunnel count, IKE SAs, CHILD SAs, concurrent connections, crypto CPU, throughput with inspection, and state sync capacity**. When one node fails, the surviving node must have real capacity to carry expected peers/traffic. **Stateful failover does not automatically preserve all SAs**; test site-to-site and remote-access IPsec sessions separately.

## 24. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Tunnel mode always encrypts the outer IP header." | The outer header must stay visible for routing; the **inner packet** is protected by ESP tunnel when encryption is enabled. |
| "Transport mode does not encrypt data." | ESP transport mode **can encrypt upper-layer payload**; it only keeps the existing outer IP header. |
| "Tunnel mode is only for two gateways, not remote access." | Remote client ↔ security gateway also commonly uses tunnel mode. |
| "Transport is only for two apps on the same host." | It runs between IPsec endpoints and can protect GRE between routers. |
| "IKEv2 is tunnel mode." | IKEv2 negotiates SAs; mode is a property of how data is protected. |
| "ESP and AH differ mainly by tunnel/transport." | ESP/AH are protection protocols; both can use tunnel or transport. |
| "Seeing IPsec/ESP guarantees encryption is active." | Inspect negotiated transforms and policy; ESP supports integrity-only cases. |
| "NAT-T means IPsec always runs on TCP/4500." | NAT-T runs over **UDP 4500**, while native ESP is IP protocol 50. |
| "Having a CHILD_SA means every subnet works." | TS, routes, firewall, NAT, and return path must all align. |
| "Full tunnel is another IPsec mode." | Full/split tunnel is a route/scope policy, not tunnel/transport mode. |
| "A tunnel automatically protects the entire laptop on public Wi-Fi." | Only packets entering the tunnel are protected per SA; endpoint security and DNS/IPv6 policies are still needed. |
| "IPsec protects all traffic even beyond the gateway." | Protection spans **between the two IPsec endpoints**; post-decryption requires other controls. |
| "MSS clamping fixes every MTU error." | MSS applies to TCP at specific points; UDP/IPv6/fragmentation still need attention. |
| "uRPF/ACLs don't matter once VPN is present." | Source validation, routes, and zone policies still matter post-decryption. |
| "VPN Connected proves the app is authorized." | Verify CHILD_SA, bidirectional counters, routes, DNS, TLS, and authorization. |
| "To troubleshoot fast, share IPsec keys." | Key material is secret; use redacted logs and a dedicated lab. |

## 25. Self-check questions and design exercise

1. **What is the most important difference between tunnel mode and transport mode?** Tunnel adds an outer IP header and protects the entire inner IP packet; transport keeps the existing packet's IP header and protects the payload behind it.
2. **On the WAN in ESP tunnel mode, which IPs does an observer see?** Normally the **outer endpoints**; inner addresses are hidden when ESP encryption is configured properly.
3. **Can ESP transport protect a TCP header?** Yes, because the TCP segment resides in the ESP payload protected per mode/transform.
4. **Does host-to-host transport replace the outer IP header?** It adds no outer IP due to mode; source/destination addresses of the existing packet remain in the outer header.
5. **When does GRE over ESP transport make sense?** When GRE already provides IP-in-IP/tunneling and IPsec protects the GRE payload between endpoints.
6. **Does AH encrypt contents?** No; AH focuses on authentication/integrity and anti-replay.
7. **Why can an SA be UP yet LAN-to-LAN fails?** Routes, selectors, policies, NAT, MTU, return traffic, or the application can be misconfigured.
8. **What does IKEv2 do?** Negotiates and manages IKE_SA/CHILD_SA, keys, peer authentication, and applicable parameters.
9. **What mechanism uses UDP 4500?** NAT-T/ESP-over-UDP and IKE on that port per specification, not a default TCP VPN.
10. **What does a remote VPN device need besides encryption?** Identity/MFA, device policy, virtual IP, routes, DNS, firewall authorization, and auditing.
11. **Does ESP tunnel protection replace TLS/mTLS?** Not necessarily; TLS/mTLS protects application authentication/data across a different segment and threat boundary.
12. **Why can large packets fail while small pings succeed?** ESP/outer headers increase packet size, causing PMTU black-holes/fragmentation if the network fails to handle it properly.
13. **What does anti-replay check?** Sequence numbers and receive windows to limit duplicate/replayed packets belonging to an SA.
14. **When can a legitimate packet be dropped by anti-replay?** When reordering/delay exceeds the receiver's window tolerance or state becomes desynchronized.
15. **Can a public IPv6 flow bypass an IPv4 full-tunnel?** Yes, if IPv6 routes/selectors/endpoint policies are not properly covered.
16. **After fixing a tunnel, which access types must be tested?** Both legitimate **ALLOW** traffic and mandatory **DENY** traffic across authorized zones/identities.

### End-of-chapter exercise

An enterprise has two offices connected via site-to-site IPsec, 150 remote employees, Dev and Production environments in the cloud, and internal DNS. A vendor proposes "enabling transport mode everywhere to save header bytes."

Create a design covering:

1. Diagrams for **host-to-host transport**, **gateway-to-gateway tunnel**, **remote-client-to-gateway tunnel**, and **GRE over transport**. Mark inner/outer IPs on each.
2. Mode selection per link, justified by **IPsec endpoints, trust boundaries, and metadata to conceal**.
3. A table of **IKEv2 peer IDs, authentication, ESP transforms, traffic selectors, routes, NAT-T**, with no secrets.
4. A **remote-access split/full tunnel** policy for IPv4, IPv6, DNS, EDR, and user/device permissions.
5. **Hypothetical packet overhead** calculations for ESP tunnel with NAT-T vs. transport without NAT-T; state assumptions and limits.
6. At least **10 regression test cases**, covering tunnel UP with data fail, wrong mode, certificate mismatch, PMTU, HA, Dev → Prod DENY, and VPN logout.
7. Procedures for **key rotation, certificate renewal, rollback, and SA monitoring** by team responsibility.

**Hint:** A good answer does not merely state "tunnel adds a header, transport saves a header", but explains **which segment is being protected and who enforces policy after decryption**.

## 26. IPsec tunnel/transport mode deployment checklist

- [ ] Identified **IPsec endpoints** and application flows needing protection?
- [ ] Distinguished **ESP/AH**, **IKEv2**, and **tunnel/transport mode**?
- [ ] For tunnel mode, outer IP and inner IP clearly specified in design?
- [ ] For transport mode, understood which **existing IP header** and upper-layer data are protected?
- [ ] If using GRE/L2TP or another overlay, encapsulation order and mode verified per support?
- [ ] IKE peer IDs, certificates/PSKs, trust chains, and authentication verified?
- [ ] Approved IKE/ESP algorithms and key-exchange groups used, avoiding weak transforms for convenience?
- [ ] CHILD_SA traffic selectors/route-based or policy-based policies match on both sides?
- [ ] Verified **routes, VRFs, NAT exemption, return paths, and asymmetric routing**?
- [ ] If NAT is present, verified **UDP 500/4500, NAT-T, and session lifetimes**?
- [ ] WAN firewalls distinguish **IP protocol 50 (ESP)** from TCP/UDP ports?
- [ ] Measured **ESP overhead, PMTU/MSS, IPv6, and nested tunnels**?
- [ ] Anti-replay, SA lifetimes, rekey, peer liveness, and integrity errors monitored?
- [ ] For remote access, verified **MFA, user identity, virtual IP, DNS, split/full tunnel, IPv4/IPv6**?
- [ ] Dev/Prod/Management zones enforce **segmentation and DENY** after decryption?
- [ ] No key material/PSKs/private keys exposed in logs, tickets, captures, or shared docs?
- [ ] Verified traffic via **bidirectional SA counters and real applications**, not just VPN UI status?
- [ ] HA/failover addresses SA/session loss, route convergence, and client reconnection?
- [ ] Owners, change approvals, ALLOW/DENY tests, rollback, and audits in place?
- [ ] Runbooks exist for IKE, CHILD_SA, NAT-T, routes, PMTU, and application failures?

**Conclusion:** **Tunnel mode** adds an outer IP header and protects the entire **inner IP packet**, making it ideal when IPsec gateways connect downstream networks/devices or remote clients to internal systems. **Transport mode** protects the payload of the existing IP packet, suiting host-to-host links and architectures with an existing tunnel layer such as GRE. Choosing properly requires assessing **ESP/IKEv2/SAs, traffic selectors, NAT-T, routing, MTU, keys, identities, firewalls, and trust zones**. Success is measured not merely by **"VPN connected"**, but by ensuring **data is protected on the right segment, legitimate applications function, and unauthorized access remains denied**.
