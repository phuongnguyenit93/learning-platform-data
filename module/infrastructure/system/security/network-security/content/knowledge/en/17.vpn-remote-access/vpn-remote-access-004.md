# Choosing WireGuard, IPsec, and TLS VPN protocols for remote access

**VPN (Virtual Private Network)** creates a protected logical path between devices or networks over infrastructure that is not necessarily trusted. In practice, design teams often weigh three common solution families: **WireGuard**, **IPsec (commonly using IKEv2)**, and **TLS VPN**. No single protocol is universally best for every environment; selection depends on **threat model, access audience, authentication methods, device manageability, traversed network paths, segmentation policy, and operational needs**.

In the **VPN and remote access** chapter of the **SECURITY_NETWORK_SECURITY** module, VPN selection is a network security architectural decision tied to firewalls, segmentation, connection authentication, IDS/IPS, DNS, Wi-Fi, and cloud infrastructure. **Tunnel encryption is necessary but not sufficient**: a client inside the VPN must still possess appropriate resource permissions rather than receiving default access to the entire internal network.

This lesson compares technical traits and deployment models, designs a structured protocol-selection process based on real requirements, analyzes security risks, builds a test matrix, and addresses common issues. Configurations and addresses below are **lab illustrations only** and contain no real keys or credentials.

## 1. Learning objectives

After this lesson, learners can:

1. Explain what a VPN protects in transit and which risks remain on the endpoint, gateway, or target service.
2. Distinguish **remote-access VPN**, **site-to-site VPN**, **network-layer tunnels**, and **application-layer proxy/portal access**.
3. Describe core components of WireGuard, IKEv2/IPsec, and TLS VPN without assuming every VPN running over TLS uses the same mechanism.
4. Compare public-key authentication, PKI, EAP, certificates, MFA/SSO, and identity lifecycle management.
5. Analyze NAT, firewalls, HTTPS-only networks, roaming, IPv4/IPv6, MTU, and interrupted connections.
6. Select **full tunnel** or **split tunnel** matching DNS policies, egress, internal access, and user devices.
7. Specify requirements for **least privilege**, segmentation, posture checks, logging, revocation, HA, and recovery.
8. Build a weighted decision matrix by use case instead of ranking protocols purely on speed or technology name.
9. Define and run authorized test cases covering both **valid flows and prohibited flows**.
10. Present recommendations backed by evidence, preconditions, and constraints rather than claiming one protocol is always safest.

## 2. Where does VPN sit in network architecture?

Two common connection types:

- **Remote access:** an external user or device connects to authorized internal services.
- **Site to site:** two networks, sites, VPCs/VNets, or infrastructure zones exchange data via a tunnel.

~~~mermaid
flowchart LR
    U[Employee device] -->|Untrusted Internet path| G[VPN gateway]
    G --> P[Firewall / policy by identity and zone]
    P --> J[Jump host]
    P --> A[Internal application]
    P -.Default deny.-> D[(Data zone)]
    S[Branch site] -->|Site-to-site tunnel| G
    G -.Audit, session, and flow logs.-> SOC[SIEM / SOC]
~~~

Diagram note: the gateway authenticates/creates the tunnel, while **firewalls/policies behind the gateway** decide which subnets, apps, and ports may be used. Real architectures may enforce policies on the VPN gateway itself, a firewall, or a ZTNA gateway.

### 2.1. Core security properties to protect

| Property | Question to answer | Notes |
|---|---|---|
| **Confidentiality** | Can an eavesdropper on Wi-Fi/Internet read payloads inside the tunnel? | Depends on algorithms, keys, config, and endpoints |
| **Integrity** | Is in-transit tampering of traffic detected? | Typically uses message authentication or AEAD |
| **Peer authentication** | Does the client know it is talking to the right gateway? | Public keys, certificates, trust store, identity binding |
| **Anti-replay** | Can old traffic be replayed as valid packets? | Nonce/sequence/replay window mechanism varies by protocol |
| **Authorization** | Once the tunnel opens, which resources may the machine/user reach? | VPN **does not automatically** equal least privilege |
| **Availability** | When a link/ISP/gateway fails, can connectivity recover? | Requires HA, health checks, routing, and real testing |
| **Investigatability** | Who connected, from which device, to which service, and when? | Needs session + identity + flow + app logs |
| **Revocation** | When a device is lost or staff departs, can access be cut promptly? | Must consider keys, certs, sessions, tokens, and policy caches |

**Note:** VPN tunnels typically terminate at a VPN gateway or configured endpoint. Traffic after decryption going to applications may still require **dedicated TLS/mTLS**, firewalls, and business authorization.

### 2.2. VPN is not identical to Zero Trust

A network-layer VPN may provide routes to multiple subnets; a **Zero Trust Network Access (ZTNA)** model generally aims for finer-grained control per user, device, and application, often avoiding broad network routing. The two approaches are not mutually exclusive: a VPN can serve as underlying network transport while identity-based authorization operates at the application layer.

Never call a connection a "Zero Trust VPN" just because it uses encryption or MFA. Verify permissions by resource, device posture, session lifetime, context, and enforcement mechanisms.

## 3. Three protocol families at a glance

**WireGuard** is a modern network-layer VPN protocol prioritizing a compact design, public-key-based peer configuration, and a fixed cryptographic suite defined within the protocol.

**IPsec** is a suite of protocols protecting IP traffic. In many designs, **IKEv2** negotiates Security Associations (SAs) and authenticates peers, while **ESP** carries protected data. IPsec offers multiple modes and integration mechanisms.

**TLS VPN** is a **family of solutions**, not a single network protocol. Some products build a network tunnel over a TLS-authenticated control plane (such as OpenVPN-style implementations); others provide an **HTTPS portal/proxy** to access a set of applications. Inspect the product's exact **control channel and data channel**, because not all data in every "TLS VPN" travels as TLS records.

### 3.1. Functional layer diagram

~~~text
                     Remote-access VPN
                            |
          +-----------------+-----------------+
          |                 |                 |
       WireGuard       IKEv2 / IPsec       TLS VPN family
          |                 |                 |
  Peer public keys    IKE SA, CHILD SA    TLS auth / control
  Cryptokey routing   ESP protected IP    App proxy or L3 tunnel
  UDP datagrams       ESP / NAT-T         TCP/UDP per product
          |                 |                 |
          +-----------------+-----------------+
                            |
             Route, DNS, Firewall, MFA, Policy
                            |
                   Internal applications
~~~

**Do not choose by port before choosing by security requirements.** Whether a protocol traverses hotel networks is one thing; whether it meets SSO/MFA, group authorization, and revocation SLAs is another.

## 4. WireGuard: peer model and cryptokey routing

WireGuard is designed with a relatively small core feature set. Each peer has a **private key** and a **public key**; peers are configured with each other's public keys and the IP ranges bound to each peer.

Typical components:

- **Tunnel interface:** assigns an internal VPN address, e.g., 10.77.0.1/24 on the gateway.
- **Key pair:** private key must stay secret; public key is distributed to approved peers.
- **Peer configuration:** public key, **AllowedIPs** set, and endpoint when needed.
- **UDP transport:** uses UDP on an administrator-chosen listening port; 51820 is a common example, not a mandatory port.
- **Handshake and sessions:** peers exchange cryptographic authentication messages and refresh session keys per protocol mechanism.
- **Roaming:** a peer can update its network endpoint from properly authenticated packets per protocol.
- **Optional preshared key:** an optional PSK can be added for supplemental key protection without replacing the key pair.

WireGuard specifies primitives such as Curve25519, ChaCha20-Poly1305, BLAKE2s, and HKDF in its protocol design. Do not market it as "unhackable" purely due to its modern primitives: security also depends on implementation, OS, key storage, configuration, and endpoints.

### 4.1. What is AllowedIPs?

**AllowedIPs** serves two common roles in WireGuard:

1. On the **outbound path**, decides which peer matches a destination address to send packets into the tunnel.
2. On the **inbound path**, binds the inner packet's source address to the corresponding authenticated peer in configuration.

Example where a gateway has two clients, each assigned a dedicated /32 address:

~~~text
Gateway peer Alice:
  PublicKey = ALICE_PUBLIC_KEY
  AllowedIPs = 10.77.0.2/32

Gateway peer Bob:
  PublicKey = BOB_PUBLIC_KEY
  AllowedIPs = 10.77.0.3/32
~~~

**AllowedIPs is not a per-application user authorization system.** If client Alice needs App subnet 10.20.20.0/24 but must not reach DB 10.20.30.0/24, firewall/ACL/identity policies must still be built behind the tunnel. Specifically, **never assign the same wide range to all gateway peers** when clients must be distinguished.

### 4.2. Minimal illustrative lab configuration

The following config is an **illustrative example**, not usable verbatim: keys are placeholders and firewall, forwarding, DNS, NAT, persistence, and permissions are omitted.

~~~ini
# Gateway (illustrative; never place real keys in documentation)
[Interface]
Address = 10.77.0.1/24
ListenPort = 51820
PrivateKey = <GATEWAY_PRIVATE_KEY_PLACEHOLDER>

[Peer]
PublicKey = <ALICE_PUBLIC_KEY_PLACEHOLDER>
AllowedIPs = 10.77.0.2/32
~~~

~~~ini
# Client Alice: routes only application network and tunnel IPs via VPN
[Interface]
Address = 10.77.0.2/32
PrivateKey = <ALICE_PRIVATE_KEY_PLACEHOLDER>
DNS = 10.20.1.53

[Peer]
PublicKey = <GATEWAY_PUBLIC_KEY_PLACEHOLDER>
Endpoint = vpn.lab.example:51820
AllowedIPs = 10.20.20.0/24, 10.20.1.53/32, 10.77.0.0/24
PersistentKeepalive = 25
~~~

Explanation:

- **Endpoint** is the gateway's hostname/IP and UDP port when the client must initiate connections.
- **Client AllowedIPs** in this example specifies destinations traversing the tunnel (split tunnel); it does **not** grant server-side permissions.
- **Gateway AllowedIPs** binds only Alice's VPN IP to Alice's public key.
- **PersistentKeepalive 25** is an illustrative value to maintain NAT bindings behind NAT; neither mandatory nor optimal in all networks.
- **DNS 10.20.1.53** must be reachable and permitted over the tunnel; without routes/firewalls, domains may fail to resolve.
- In production, **key management, file permissions, gateway firewalls, IPv6 policies, and revocation workflows** are required.

Never commit private keys into Git, tickets, wikis, or reports. Never reuse one private key across multiple machines; issue unique keys per device/peer.

### 4.3. Where does it shine, and what is missing at the management layer?

WireGuard fits well when a **lean IP tunnel, strong performance in suitable designs, roaming, and clear peer configs** are desired. However, the core protocol **does not provide an account system, interactive SSO/MFA, dynamic IP allocation from an identity service, group policies, a portal, or user lifecycle management**. These capabilities can be built with controllers, agents, IdPs, and add-on products.

Hence "WireGuard does not support MFA" should be phrased more accurately: **the core WireGuard protocol does not natively perform MFA**, yet access systems built atop WireGuard can require SSO/MFA, short-lived key issuance, device posture, and authorization in supplemental layers. Verify that those steps genuinely happen **before and during privilege grants**.

## 5. IPsec: ESP, IKEv2, and Security Associations

**IPsec** is a protocol family protecting IP traffic. In many remote-access or site-to-site deployments, the architecture uses:

- **IKEv2:** authenticates peers, negotiates cryptographic policies, establishes and manages SAs.
- **IKE SA:** channel protecting IKE control exchanges.
- **CHILD SA:** set of key/parameter states serving IPsec traffic (usually ESP).
- **ESP (Encapsulating Security Payload):** protects IP data per negotiated algorithm suite and mode.
- **Traffic selectors:** describe which traffic enters the corresponding SAs.
- **Tunnel mode and transport mode:** how ESP wraps packets per architecture.

**ESP is the data carrier, not "TLS over VPN."** IPsec is structured differently from TLS VPNs; read control-path and data-path concepts accurately.

### 5.1. IKEv2/IPsec model

~~~mermaid
sequenceDiagram
    participant C as IKEv2 Client
    participant G as IPsec Gateway
    participant N as Internal Network
    C->>G: IKE_SA_INIT - negotiate & key exchange
    G-->>C: IKE_SA_INIT response
    C->>G: IKE_AUTH - identity/authentication
    G-->>C: IKE_AUTH response, CHILD SA
    Note over C,G: SAs and policies established if authentication passes
    C->>G: ESP / NAT-T protected traffic
    G->>N: Packet post-IPsec policy and firewall
    N-->>G: Response if allowed
    G-->>C: Response over IPsec
~~~

Simplified conceptual diagram. IKEv2 may include extra exchanges such as CREATE_CHILD_SA, INFORMATIONAL, rekey, delete, and extensions per configuration. **Do not conclude an SA's existence means application access succeeded.**

### 5.2. Which ports does IKEv2 use?

| Component | Network signature | Notes |
|---|---|---|
| Standard IKEv2 | UDP/500 | Establishes/maintains IKE sessions |
| NAT Traversal (NAT-T) | Typically UDP/4500 | Encapsulates ESP in UDP when NAT traversal is needed |
| Non-UDP-encapsulated ESP | IP protocol number 50 | Not TCP port 50 |
| AH (Authentication Header) | IP protocol number 51 | Rarely used in common remote-access VPN; do not equate AH with ESP |

Not all IPsec runs exclusively over UDP/4500: depending on NAT, gateway, and implementation, ESP may be native IP protocol 50. Some products include proprietary encapsulation to traverse restricted links; do not generalize those as standard IKEv2/IPsec capabilities.

### 5.3. IKEv2, identity, and MFA

IKEv2 can use certificates, keys, and authentication mechanisms such as EAP in supported profiles. A gateway may integrate **RADIUS/IdP/MFA** via its product architecture.

- **Clients must properly verify gateway identity**, such as server certificate and trust policy.
- **Servers must authenticate clients/users** via approved methods.
- **MFA/SSO is not automatic** merely because the protocol is IKEv2; verify the exact client, EAP method, gateway, and IdP.
- **EAP does not mean every authentication uses client certificates.** EAP methods and credential-protection mechanics differ.
- Check password policies, certificate lifecycles, and CRL/OCSP or revocation approaches when using PKI.

For managed devices, **certificate and device-identity authentication** can suit better than sharing static PSKs across many users. Still, issuance, rotation, revocation, and private-key management workflows remain necessary.

### 5.4. Tunnel mode, transport mode, and traffic selectors

**Tunnel mode** typically transports IP packets between two gateways or between a client and gateway, using an outer IP header for network routing. **Transport mode** protects the IP packet's payload per its model and serves other use cases.

An IKEv2/IPsec design may use **route-based VPN** with logical interfaces/tunnels or **policy-based VPN** with traffic-defining selectors. When choosing, verify whether devices support dynamic routing, VRFs, HA, and required selectors.

**Traffic selectors and firewall policies are two separate mechanisms.** Broad traffic selectors do not mean users should reach every DB; check ACLs/SGs/identity authorization accordingly.

### 5.5. NAT, roaming, and MOBIKE

Traditional IPsec can struggle with NAT; **NAT-T** helps traverse NAT environments. IKEv2 also supports roaming/address changes via extensions such as **MOBIKE**, yet **not every gateway/client supports or enables MOBIKE by default**.

On hotel networks, cellular networks, or multi-layer NAT, UDP/500/4500 may be blocked. Then IKEv2/IPsec may fail even while HTTPS/443 works normally, necessitating real testing and fallback plans.

## 6. TLS VPN: not every product is the same protocol

**TLS VPN** broadly refers to solutions using TLS to secure connection setup and authentication, though data transport varies widely. Distinguish two models:

### 6.1. Full-tunnel or routed VPN with a dedicated client

Some products such as OpenVPN implement a **TLS-based control channel** for authentication/key agreement and a **dedicated VPN data channel** to protect packets once the tunnel forms. The data channel should not automatically be assumed to be HTTPS TLS records.

Characteristics:

- Creates a virtual interface (TUN/TAP or OS/product equivalent).
- Can deliver routes, DNS, split tunnel, or full tunnel.
- Often uses TCP or UDP depending on product/config.
- Can integrate PKI, username/password, MFA/SSO via gateway/plugins/IdP.
- Gateways enforce group, device, and subnet policies.

A product marketed as "TLS VPN over TCP/443" **does not prove** all traffic looks like browser HTTPS or passes every proxy/TLS inspection device. Some proxies enforce true HTTP semantics, and VPN clients may be blocked by network policies.

### 6.2. Clientless portal or application proxy

Some solutions let users access web apps via an **HTTPS portal**, reverse proxy, or application access gateway:

~~~text
Browser
   |
   v
TLS / HTTPS portal + SSO/MFA
   |
   v
Application proxy / per-app policy
   |
   v
Approved web applications
~~~

In this model, users may **receive no internal IP or broad subnet routes**. That suits selected web apps and clientless devices. However:

- Not all protocols (SSH, RDP, databases, custom UDP) traverse a clientless portal.
- Some solutions need agents, browser extensions, or specialized proxies for non-HTTP apps.
- HTTPS portals may support per-app authorization, depending on product capability.
- Clientless does not mean unmanaged BYOD devices may access sensitive data without posture/MFA.

### 6.3. TLS, DTLS, QUIC, and HTTP/3

Some VPNs optimize the data path using **UDP**, DTLS, QUIC, or proprietary transports. Never state **TLS VPNs always use TCP**. When reading vendor documentation, verify:

1. Actual ports and transports (TCP, UDP, or both).
2. Whether TLS secures **control, data, or both**.
3. Whether UDP→TCP fallback exists and its trigger conditions.
4. TLS versions/ciphers and authentication mechanisms.
5. Whether the client traverses corporate proxies, captive portals, or TLS-inspection gateways.
6. Whether data is protected end-to-end to the properly authenticated VPN gateway.

### 6.4. TCP-over-TCP and performance

When application TCP traffic is tunneled inside a VPN transported over another **TCP** connection, packet loss or retransmissions at both layers can cause **head-of-line blocking** and poor recovery on lossy links. This design risk is commonly called TCP-over-TCP.

Not every VPN over TCP is slow in every scenario; it depends on packet loss, implementation, and applications. Where secure UDP transport is supported, benchmark both options rather than concluding from protocol names alone.

## 7. Technical comparison table: WireGuard, IKEv2/IPsec, and TLS VPN

| Criterion | WireGuard | IKEv2/IPsec | TLS VPN |
|---|---|---|---|
| Nature | Key/peer-based network-layer tunnel | IP protection suite; IKEv2 + ESP common | Family of TLS control/tunnel or application portal solutions |
| Common transport | Configurable UDP port | UDP/500, UDP/4500 NAT-T, native ESP proto 50 per path | TCP/UDP/HTTPS per product |
| Core authentication | Static public keys/peer association | Certificates, PSK, EAP, or implementation-specific | TLS certificates, auth gateway, IdP/plugins per product |
| Built-in MFA in core protocol? | No | Not native; integrable via EAP/IdP stack | Not native; commonly integrated via gateway/IdP |
| Roaming | Peers can update verified endpoints | MOBIKE/DPD and profiles if supported | Client reconnect/session mobility per product |
| NAT traversal | UDP with endpoint/NAT binding, sometimes keepalive | NAT-T and IKEv2 mechanisms | Transport, proxy, and client dependent |
| Cryptography | Fixed suite defined in WireGuard design | Negotiated algorithms via IKEv2/profiles | TLS/control and data channel product dependent |
| PKI required? | Does not use X.509 in core | Not always mandatory, though PKI is common | Commonly uses TLS server certs; client certs vary |
| Remote access users | Needs external identity/policy system for SSO/MFA | Broad OS/enterprise client support | Many vendor portal/client choices |
| Site to site | Suits when both ends are controlled | Very common on network/cloud appliances | Supported in certain products, not universal |
| Network gear support | Depends on OS/router/vendor/controller | Widespread on firewalls/routers/OS/cloud gateways | Depends on VPN concentrators/portals/gateways |
| Per-app access | Needs supplemental solution | Usually needs supplemental policy/ZTNA | Portals/proxies can support per-app per product |
| Key/cert/identity management | Peer lifecycle/controller | PKI/EAP/SA and policy | PKI/IdP/sessions/plugins and policy |
| Observability | Handshakes/peers/bytes; needs extra logs | IKE/SA/ESP status, gateway logs | TLS/auth/session/application logs per product |

This table describes **technical tendencies**, not a claim that every product offers identical features. Always verify active versions, operating systems, regulatory rules, and vendor support.

### 7.1. "Faster" and "safer" must be measured under conditions

Throughput/latency results depend on CPU, crypto acceleration, kernel/userspace drivers, MTU, UDP/TCP, hardware, packet sizes, link quality, session counts, NIC offload, and policy logging. A laptop benchmark does not accurately predict an HA firewall running IPS or a cloud gateway.

**Strong cryptography cannot compensate for weak authorization.** A high-speed VPN remains risky if it grants Any→Any routes or shares keys for too long.

## 8. Comparing by practical deployment model

### 8.1. Employees using corporate managed machines

Common needs include **SSO/MFA, compliant device posture, group-based accounts, fast revocation, split/full tunnel, internal DNS, Wi-Fi/4G transition continuity, and logging**.

- **IKEv2/IPsec:** worth considering when OSes have suitable clients, the organization already runs PKI/IdP, and gateways support managed profiles.
- **TLS VPN:** worth considering when the product offers IdP/SSO, client posture, group policies, and traversal of HTTPS-only networks.
- **WireGuard:** suitable if augmented with an enrollment system, pre-grant MFA, authorization, and identity-tied peer revocation.

Do not choose solely because a client comes built into the OS. Verify device policies and session termination after revocation.

### 8.2. Administrators accessing sensitive networks

For Management, DBs, and control infrastructure, restrict the access plane:

- Require MFA and trusted administrative devices.
- Separate admin VPN roles/network zones.
- Allow admins only into **approved jump hosts or administrative apps**, never open entire Data subnets.
- Maintain session logging and authentication logs for SSH/RDP/DB.
- Periodically review privileges, keys/certs, session durations, and emergency access.
- Consider ZTNA/bastions supplementing or replacing broad VPN routes.

**The tunnel protocol must never decide permissions in place of least privilege.**

### 8.3. Site-to-site between branches and central sites

**IKEv2/IPsec** is usually an early candidate to evaluate when both ends are enterprise routers/firewalls needing interoperability and official carrier/cloud support. **WireGuard** can also make sense when both ends are organization-managed, favoring explicit peer configs and sound key operations.

Evaluate **route-based vs. policy-based, BGP/static routing, NAT, HA, key rotation, vendor interoperability, route filtering, and failover**. TLS VPNs can fit specific products, provided inter-network routing and real HA are verified.

### 8.4. Partner web app access on unmanaged devices

**TLS application portals/proxies with SSO/MFA and per-app permissions** are often worth considering because they avoid granting full-subnet routes. Still, weigh BYOD policies, browser security, session handling, DLP, and application data sensitivity. If SSH/UDP/custom protocols are required, a simple HTTPS portal may fall short.

### 8.5. IoT or embedded devices

Evaluate memory, CPU, patchability, secure key storage, VPN stack support, and key rotation/revocation. If endpoints fall short, terminate tunnels at a managed gateway serving the IoT network instead of issuing keys and routes to untrusted devices.

### 8.6. Cloud, Kubernetes, and hybrid infrastructure

Cloud providers may offer managed site-to-site IPsec, client VPN services, private connectivity, or WireGuard/TLS partner solutions. Key criteria include **managed service scope, HA/regions, IAM, route propagation, security groups/network ACLs, DNS/private zones, logging, and cost**.

In Kubernetes, do not treat Pod IPs as stable identities; if workloads require outbound VPN, manage via **approved gateways/sidecars/egress policies or service identities**. VPN does not replace Kubernetes NetworkPolicies or mTLS.

## 9. Authentication: device, user, and service are three distinct layers

A remote access program must determine **who** and **what** is accessing:

1. **User identity:** IdP account, MFA, groups, and HR/employment status.
2. **Device identity:** certificate, enrollment, MDM/EDR posture, device-bound keys or hardware-backed keys.
3. **Peer/gateway identity:** certificate or public key authenticated by the client.
4. **Workload/resource identity:** applications, hosts, subnets, service accounts, and policies.
5. **Session and lifetime:** start/end times, role changes, revocation, token expiry, and reconnects.

### 9.1. Common confusions

- **Knowing a WireGuard private key** proves peer key possession; it does not prove the current operator completed MFA.
- **IKEv2 creating a CHILD SA** means the data-plane tunnel was negotiated; it does not prove every employee may access DBs.
- **A valid TLS server certificate** proves the client verified the right endpoint per policy; it does not prove the user logged into downstream services.
- **MFA at enrollment** does not mean MFA is checked per session or upon privilege changes unless designed that way.
- **Device posture at connect time** can go stale; re-evaluation policies are needed when risk shifts.

### 9.2. Lifecycle management

| Event | What must be done |
|---|---|
| New hire | Verify identity, role, managed device, and grant minimum access |
| New device | Enrollment, unique key/cert, posture, approver log |
| Team transfer | Update VPN role, network groups, app policies; revoke old privileges |
| Lost device | Revoke keys/certs/sessions/tokens across applicable systems |
| Departure | Disable IdP, revoke peers/certs, end sessions, and remove app permissions |
| Key compromise | Rotate keys and trusted material, investigate exposure window |
| Certificate expiry | Renewal workflow with monitoring to avoid outages |
| Gateway replacement | Update trust material and confirm clients validate the new gateway |

**Revoking in a management console does not always close open sessions immediately.** Verify session termination/rekey/cache policies and inspect application-layer access.

## 10. Algorithm selection and cryptographic configuration

Avoid claiming "protocol X needs no crypto checks." Every choice requires configuration and maintenance procedures.

### 10.1. WireGuard

The benefit is a compact, standardized set of primitives; operators rarely negotiate long cipher-suite lists. Still required:

- Sufficiently random private keys stored securely and never logged.
- Unique keys per peer; avoid key sharing.
- Rotation/revocation workflows, removing stale peers and rotating public keys.
- Keeping clients/gateways patched with security updates.
- Managing optional PSKs if used, including storage and rotation.
- Monitoring handshakes and traffic without logging secrets.

### 10.2. IKEv2/IPsec

Due to flexibility, agree on **crypto proposals** aligned with organizational policy, supported algorithm classes, and hardware capabilities:

- Select strong encryption/authentication algorithms, preferring suitable AEAD when supported.
- Choose strong key-exchange groups and protection levels for IKE/CHILD SAs.
- Configure lifetimes/rekey and PFS per policy.
- Avoid widely shared PSKs or weak/obsolete proposals.
- Check anti-replay windows, DPD, NAT-T, and authentication.
- Enforce full certificate validation and trust chains.

**Do not copy a random IPsec profile from the Internet without checking exact versions and support** of gateways/clients: mismatched IKE proposals, authentication, or selectors can stop tunnels or silently pick undesired settings.

### 10.3. TLS VPN

- Use organizationally approved TLS versions and profiles with proper certificate validation.
- Clarify how the data channel works, including key negotiation and rekeying.
- Verify host/client trust, revocation, hostname checks, and cert issuance workflows.
- Disable weak authentication modes or plaintext fallbacks if any exist.
- Control session cookies/tokens, SSO/MFA, CSRF/session fixation, and portal browser security.
- Check how HTTPS proxies or TLS inspection affect gateway authentication.

**A TLS VPN product is not inherently stronger than IPsec/WireGuard simply for "using TLS."** Inspect the threat model, policies, and implementation.

## 11. NAT, firewalls, and connectivity in restricted networks

Many users work over hotel Wi-Fi, cellular networks, corporate proxies, or CGNAT. Gateway reachability can define user experience.

| Environment | WireGuard | IKEv2/IPsec | TLS VPN |
|---|---|---|---|
| Home Wi-Fi allowing UDP | Usually smooth if UDP to endpoint permitted | Works with IKE/ESP or NAT-T | Product and transport dependent |
| Client behind CGNAT | Can use outbound UDP + NAT binding/keepalive | NAT-T usually traverses NAT if supported by gateway and path | Mechanism dependent; client usually initiates |
| Outbound TCP/443 only | WireGuard UDP may be blocked | UDP/500/4500 often blocked | Certain TCP/443 products have an edge; verify proxies |
| Corporate HTTP proxy | Raw WireGuard UDP usually fails over simple HTTP proxy | IPsec may fail over HTTP proxy | Some TLS VPNs support proxies; not guaranteed |
| Mobile IP switching | Peer roaming can update endpoints | MOBIKE if supported and enabled | Client reconnect/session resume varies by product |
| Site with static public IP | Generally smooth for both sides | Well-suited for classic site-to-site | Product dependent |
| High-loss links | Measure latency/MTU/packet loss | Measure NAT-T/ESP/CPU/SA | UDP vs. TCP variants behave differently |

**No protocol guarantees "bypassing every firewall."** Networks enforcing VPN blocks may reject unauthorized tunnels; administrators should choose policy-compliant architectures rather than disguising traffic to evade controls.

### 11.1. Perimeter flows to permit

- **WireGuard:** configured UDP listener; e.g., 51820.
- **IKEv2/IPsec:** typically UDP/500 and UDP/4500, plus IP protocol 50 (ESP) when unencapsulated, per topology.
- **TLS VPN:** ports/transports published by the gateway; do not assume all are TCP/443.

After tunnel authentication, you must also allow **valid internal traffic**, return paths, DNS, NTP/PKI endpoints, or required dependencies. **Opening a listener port does not mean tunnels or apps are working.**

### 11.2. NAT mapping and source attribution

VPN gateways may record:
- Pre-tunnel public source IP/port.
- Assigned virtual tunnel IP for peer/client.
- User/Device ID, key fingerprint/cert identifier, session ID.
- NAT translation if gateway performs egress NAT.
- Connect and disconnect timestamps.

If many clients share one mobile carrier public IP, **public IP alone cannot identify a user**. Session ID or verified identity plus exact timestamps are required.

## 12. Roaming, link drops, and session recovery

Users may switch Wi-Fi → 4G, suspend laptops, close/open lids, or change public IPs mid-session.

### 12.1. WireGuard

Peers can update endpoints from valid authenticated packets, aiding client IP changes. However:
- Clients still need UDP connectivity/routes to the gateway.
- Gateway endpoint DNS must resolve properly after network changes.
- TCP applications may reconnect after drops.
- NAT keepalives and battery impact require evaluation.
- Supplemental identity/session management layers must stay synchronized.

### 12.2. IKEv2/IPsec

IKEv2 can use DPD/keepalives and **MOBIKE** when supported by both sides to handle address changes. Otherwise, IKE/CHILD SAs must be re-established. **MOBIKE does not replace checking return routes, gateway HA, and policies.**

### 12.3. TLS VPN

Some clients support reconnect, session resumption, or transport fallback. However, gateway switches, source IP shifts, or transport changes can disrupt TCP/TLS/apps. With portal models, browser sessions also rely on cookies/tokens and identity policies.

### 12.4. "Recovery" has multiple levels

| Indicator | Meaning |
|---|---|
| Client shows "Connected" | UI believes a connected state was reached |
| New handshake/SA | Security channel established or refreshed |
| Valid routes/DNS | Client received/selected paths to target resources |
| Bidirectional traffic | Packets reach destination and responses return per policy |
| App transaction succeeds | HTTPS/API/SSH/DB operates with valid auth and permissions |
| Existing session survives | Open sessions stay intact or applications recover seamlessly |

**A successful handshake event is insufficient to declare applications recovered.**

## 13. Full tunnel and split tunnel

**Full tunnel** generally directs most or all client Internet-bound traffic via the VPN gateway (e.g., 0.0.0.0/0 and ::/0 routes if IPv6 applies). **Split tunnel** routes only specific networks or applications via VPN while other traffic uses the local connection.

~~~mermaid
flowchart TD
    U[Remote Client]
    U -->|Corporate destinations| T[VPN tunnel]
    T --> G[Gateway + Firewall + DNS]
    U -->|Other Internet on split tunnel| I[Local Internet]
    G --> A[Internal Applications]
    G --> E[Managed Internet Egress on full tunnel]
~~~

### 13.1. Comparison by objective

| Criterion | Full tunnel | Split tunnel |
|---|---|---|
| Internet egress monitoring | Can be centralized at gateway if no bypass exists | Partial traffic exits directly; needs endpoint/security controls |
| Gateway bandwidth | Higher as it carries extra traffic | Reduces inbound VPN load |
| Latency to nearby public services | Can increase due to hairpinning | Usually better for public services |
| DNS and policy management | Can centralize yet still requires leak verification | Requires splitting DNS by suffix and routing |
| Local LAN/printer access | May be restricted by policy | Often smoother, also expands exposure surface |
| Risk exposure | Centralized VPN gateway becomes bottleneck | Endpoint maintains simultaneous off-VPN links |
| Users on unstable links | Can degrade all applications | May reduce impact on out-of-tunnel apps |

**Do not assume full tunnel is always safer.** A full tunnel lacking monitoring, authorization, or HA remains risky. Conversely, split tunnel can fit well when endpoints are managed, DNS policies are clear, and sensitive apps have independent protection.

### 13.2. Include IPv6

Routing only **0.0.0.0/0** through VPN while the client has direct IPv6 Internet allows apps to use IPv6 outside the tunnel. Dual-stack full tunnels must cover **::/0**, IPv6 firewalls, AAAA DNS, and application behavior. If the gateway lacks IPv6 support, enforce explicit policies to prevent leaks or broken connectivity.

### 13.3. Kill switch and VPN-loss conditions

Some clients or host firewalls can block out-of-tunnel traffic if the VPN drops (**kill switch**). This is important for sensitive device groups, yet can cause outages if misapplied—especially around captive portals, DHCP, DNS bootstrap, and management tools.

Test **tunnel drops, reconnects, boot/login, sleep/wake, and network switching** to verify whether traffic leaks and whether users retain valid recovery/support paths.

## 14. DNS, split DNS, and privacy in VPNs

A VPN alters the **path to resolvers**, yet does not automatically force every application to use enterprise resolvers.

### 14.1. Common issues

- **Split DNS:** internal names resolve properly only via corporate resolvers.
- **Browser DoH override:** browsers may choose independent resolvers bypassing OS/VPN.
- **DNS leak:** queries traverse an unintended DNS path against policy.
- **Out-of-policy IPv6 resolvers:** clients continue querying non-VPN IPv6 resolvers.
- **DNS cache:** names resolved pre-connect may linger in caches.
- **Gateway HA:** when switching VPN gateways, DNS addresses or routes to DNS must stay valid.
- **DNSSEC validation and DNS filtering:** separate layers from tunnel encryption; decide where they are enforced.

### 14.2. Illustrative matrix

| Case | Expectation |
|---|---|
| Managed machine accessing app.corp.example via VPN | Queries approved private resolver and receives right internal IP |
| Full-tunnel client reaching public site | DNS policy and Internet egress take managed path |
| Split-tunnel client reaching public site | May use external resolver if policy permits; document clearly |
| Browser with custom DoH enabled | Must comply with enterprise/browser policy without breaking private zones |
| VPN drops | Must not send private-zone queries to public resolvers unexpectedly |
| IPv6 client | IPv6 DNS and routes create no out-of-policy leaks |

You cannot determine a DNS leak solely from an HTTPS connection to a public IP, as that may be normal app traffic. Inspect **actual resolvers, network interfaces, timestamps, and query names/types**.

## 15. Segmentation, firewalls, and post-connect permissions

A VPN setup can encrypt traffic well yet still create an overly broad **lateral movement path** if it opens routes to all subnets.

### 15.1. Recommended authorization matrix

Suppose an enterprise has:

- VPN subnet: 10.77.0.0/24.
- Staff application: 10.20.20.0/24.
- Database: 10.20.30.0/24.
- Management jump host: 10.20.99.10.
- Internal DNS: 10.20.1.53.

| Role | Authenticated source | Target/port | Expected |
|---|---|---|---|
| Employee | Client in Employee role | App HTTPS TCP/443 | Allow |
| Employee | Client in Employee role | DB TCP/5432 | Deny |
| Employee | Client in Employee role | Jump host TCP/22 | Deny |
| Admin | Client meeting Admin role + posture | Jump host TCP/22 or approved admin protocol | Allow per policy |
| Admin | Client in Admin role | Direct DB TCP/5432 | Deny unless separate grant |
| Managed client | Valid tunnel endpoint | Internal resolver UDP/TCP 53 or approved DNS protocol | Allow |
| Unknown/unmanaged | Incomplete authN/authZ | All internal networks | Deny |

**WireGuard AllowedIPs or IPsec traffic selectors do not replace this matrix.** Enforce at the gateway/firewall/ZTNA and verify both permitted and denied flows.

### 15.2. Identity-aware segmentation

If users/sessions get dynamic virtual IPs, policies must track **identity→address/session mapping over time**. If pool IPs are reused while firewall policy caches or logs lag, a stale mapping can apply the wrong role.

For workloads or users with changing IPs, consider managed identity/group-based policies if the gateway enforces them reliably. Even with role-based controls, protect group modification rights in IdP, controllers, and the control plane.

### 15.3. Do not forget the return path

A client with virtual IP 10.77.0.2 reaches App 10.20.20.15. If the App or internal gateway lacks a return route to 10.77.0.0/24 (or proper NAT), requests arrive yet responses vanish. Stateful firewalls may drop responses taking asymmetric paths.

**A working VPN path requires valid forward path, return path, NAT/routing, and policies at every hop.**

## 16. Logging, monitoring, and IDS/IPS for VPN

In an encrypted tunnel, Internet-side sensors see only **outer metadata** and cannot read inner IP packets. Once the VPN terminates at the gateway, downstream monitoring layers can inspect decrypted traffic if placed appropriately.

~~~mermaid
flowchart LR
    C[Remote Client] -->|Encrypted tunnel| G[VPN Gateway]
    OBS1[External firewall / NIDS] -.Outer metadata.-> G
    G -->|Inner traffic after checks| FW[Internal firewall]
    FW --> APP[Application]
    G -.Auth/session logs.-> SIEM[SIEM]
    FW -.Flow/deny logs.-> SIEM
    APP -.App/identity logs.-> SIEM
~~~

### 16.1. Data sources to correlate

| Source | Data it provides | What it does not prove alone |
|---|---|---|
| WireGuard peer stats | Last handshake, transfer bytes, peer key identity | Current user passed MFA or opened API successfully |
| IKEv2/IPsec gateway | IKE/CHILD SA, auth result, rekey, tunnel errors | Downstream apps authorized the user |
| TLS VPN gateway | User/session, source IP, endpoint, authorization/profile | Host is free of malware |
| IdP/RADIUS/MFA | Identity, policy result, authentication timestamp | That person initiated every flow from endpoint |
| DHCP/IPAM/VPN pool | Mapping tunnel IP to session/peer | Current mapping applies to historical logs |
| Firewall/flow/NIDS | Source, destination, port, rule, allow/deny, behavior | A deny means an attack succeeded |
| EDR/MDM | Device, posture, processes per agent capability | All traffic on other hosts |
| App/SSH/DB logs | Login/authorization and business outcome | Entire network path is secure |

### 16.2. Important fields for VPN logs

- Event time with timezone/UTC and ingest time.
- Gateway instance/region and policy version.
- Peer key ID or certificate fingerprint; **never log private keys**.
- User identity, IdP session/role, and MFA result where available.
- Device ID/posture status and management method if available.
- Public source IP/port, virtual tunnel IP, routing domain.
- Session start/end, reconnect/rekey, failure reason.
- VPN protocol/transport, negotiated cipher/profile where applicable.
- Rule/zone and paths into critical resources.
- Alerts for log/collector loss, clock drift, or HA failover.

**Attributing an event to a user must rely on point-in-time mappings.** NAT, DHCP, VPN IP pools, and cloud workloads reuse addresses.

### 16.3. Anomaly detection

Signals worth watching:
- Multiple failed logins to gateway or account.
- User logging in from a baseline-anomalous device/location (treat IP geolocation carefully).
- Client probing multiple unauthorized subnets/admin ports.
- Previously revoked peer keys/certificates attempting connection.
- Spikes in sessions, CPU, handshake errors, or tunnel churn.
- Unexpected route/DNS/role shifts post-connect.
- Egress volume from sensitive assets exceeding baseline.

A single alert **does not prove account compromise**. Cross-check IdP/EDR, business changes, NAT/ISPs, and application results.

## 17. Gateway HA, route failover, and availability

Remote-access VPNs can become single points of failure. When a gateway drops, having dual ISPs is insufficient to keep sessions alive.

### 17.1. HA questions to answer

- Are there multiple gateways/regions/AZs running active-active or active-standby?
- Do clients discover backup gateways via DNS, load balancer, or product mechanisms?
- When endpoint/gateway IPs switch, do WireGuard/IPsec/TLS VPNs need to re-handshake or reconnect?
- Is session/SA state shared, or must application sessions re-initiate?
- Do tunnel IP/DNS/route changes drop open TCP sessions?
- Are backend firewalls/ACLs and policies identical across all gateways?
- Do surviving gateways have enough CPU, bandwidth, and licenses when all users fail over to one side?
- Do monitoring, IdP, PKI, and DNS have matching redundancy?

### 17.2. Failover does not guarantee continuity of all connections

A failover gateway may lack prior session state, and public/source NAT IPs may change. Protocols/clients may recover the tunnel quickly while **active TCP/SSH/DB sessions still drop**, depending on topology and HA support.

Define separately:
- **Tunnel reconnection time**.
- **Application recovery time** for new transactions.
- **Session continuity** specifically for open sessions.
- **Security policy parity** when switching gateways.
- **Failback stability** and flapping risks.

### 17.3. Administrative traffic during incidents

**Out-of-band** access to gateways, PKI, and the control plane is vital if a VPN outage locks out operations staff. Still, OOB must also be protected with identity, MFA, logging, and emergency access procedures.

## 18. MTU, encapsulation, latency, and gateway capacity

A tunnel adds headers/metadata, lowering **effective MTU** of inner packets relative to the physical path. If unaddressed, **small pings succeed yet file transfers or large TLS handshakes stall/timeout**.

### 18.1. MTU and Path MTU Discovery

- WireGuard normally runs over UDP and adds UDP/IP/tunnel overhead.
- IPsec ESP/NAT-T adds overhead based on mode, cipher, and NAT path.
- TLS VPN adds transport, TLS/control/data framing, and virtual interface overhead per product.
- For IPv4/IPv6, Path MTU Discovery and related ICMP errors must function properly.
- TCP MSS clamping can mitigate certain TCP tunnel issues, though it does not fix root causes.

Do not apply a single "universal VPN MTU" when environments involve PPPoE, GRE, cloud overlays, or nested IPsec layers. Measure and verify on authorized actual paths.

### 18.2. Fair throughput/latency benchmarking

When benchmarking the three options, hold conditions equal:
- Same client/server, OS/kernel, CPU, and NIC capabilities.
- Same network path, loss/jitter, load, and test window.
- Same firewall policy, logging, and TLS/application workload.
- Measure both **single-flow and multi-flow** where needed.
- Test small/large packets, long-lived sessions, reconnects, and roaming.
- Track per-packet CPU, packet drops, p95/p99, and application success.

**High VPN throughput does not ensure low application latency** if DB, DNS, authentication, or backend routing is the bottleneck.

### 18.3. DDoS and gateway protection

VPN gateways can face:
- UDP/ESP floods or high connection volumes.
- IKE/TLS handshake/authentication overload.
- Credential stuffing/password spraying against login portals.
- Product vulnerability exploits or exposed public admin UIs.
- Saturated log pipelines and blind monitoring during peaks.

Protect **network edges, suitable rate limiting/anti-abuse, patching, MFA, admin plane isolation, upstream DDoS protection, and capacity/HA**. Never expose gateway admin interfaces on the same user access surface without strong protection.

## 19. Structured decision-making process

To select a VPN, architecture teams should write **mandatory requirements** first before weighing pros and cons.

### 19.1. Step 1 — Define the use case

- Remote employees accessing apps by role?
- Engineers needing SSH/RDP into jump hosts?
- Branch sites linking to headquarters over dual ISPs?
- BYOD partners needing only one website?
- Cloud services talking to on-prem data centers?
- IoT/OT devices unable to install modern clients?

**Do not collapse these distinct use cases into one generic verdict.**

### 19.2. Step 2 — Classify mandatory requirements

Example:

| Group | Questions / requirements |
|---|---|
| Identity | Are SSO, MFA, user/device certificates, posture mandatory? |
| Connectivity | Only TCP/443 permitted, or can UDP/IKEv2 run? |
| Application | Full subnet access, one web app, SSH/RDP, or custom UDP? |
| Client | Supported OSes/browsers/versions; is an agent feasible? |
| Security | Key management, role-based AuthZ, revocation, audit, segmentation |
| Privacy | DNS/Internet egress, split tunnel, log processing location |
| Availability | Gateway HA, roaming, RTO, failover, and capacity |
| Operations | IaC/MDM, API controller, PKI, IdP, monitoring, support |
| Compliance | Algorithm mandates, certifications, log retention, product assessment |
| Cost | Licensing, appliances, cloud egress, support, and operations |

If a solution **fails a mandatory requirement**, do not choose it simply for high throughput scores.

### 19.3. Step 3 — Shortlist suitable candidates

Example evaluation framework marking **needs verification** rather than assuming PASS:

| Scenario | Reasonable candidates to evaluate first | Mandatory verification items |
|---|---|---|
| Router/firewall–managed cloud site-to-site | IKEv2/IPsec | Provider profiles, BGP, HA, PSK/cert rotation, policies |
| Remote access on managed laptops | IKEv2/IPsec or TLS VPN; WireGuard with controller | SSO/MFA, posture, revocation, OS clients, and DNS |
| Remote access on proxy/HTTPS-only links | TLS VPN with matching transport/proxy | Gateway genuinely supports that network/proxy and proper auth |
| Tunnels between ops-managed hosts/services | WireGuard or IKEv2/IPsec | Key lifecycle, routes, policies, and automation |
| Partner clientless web access | TLS application portal/proxy | Per-app authorization, MFA, browser/SSO, and data controls |
| Resource-constrained embedded devices | Select by supported and maintained stack | Crypto support, secure key storage, and update path |

### 19.4. Step 4 — Weighted scoring matrix

Use an internal scoring model to compare **specific products and configurations**, not "abstract protocols":

~~~text
Candidate score = sum (requirement_weight_i × verified_score_i)

Total weight = 100%
verified_score_i: scored only after verified demo/POC/docs
Mandatory requirements: FAIL disqualifies candidate; no compensating points.
~~~

Illustrative weight allocation for enterprise remote access:

| Criterion | Illustrative weight |
|---|---:|
| Auth/SSO/MFA, posture, and revocation | 30% |
| Authorization/segmentation and audit | 25% |
| Client compatibility + NAT/proxy/roaming | 20% |
| HA, performance, and DNS | 15% |
| Automation, support, cost | 10% |
| **Total** | **100%** |

Weights are illustrative to explain the method, not an industry standard. For site-to-site links, interoperability and dynamic routing may warrant higher weights.

### 19.5. Step 5 — POC and conditional selection

Test connectivity from **representative networks/devices** and compare products against the same test matrix. Report:

- Scenarios, threat model, requirement IDs.
- Specific product/version/profile, not just WireGuard/IPsec/TLS VPN.
- Positive/negative test results and SSO/MFA/revocation.
- Throughput, latency, roaming, NAT/proxy, HA, IPv6/DNS.
- Management paths, audit, ownership, and cost.
- Known limitations and risk mitigations.

## 20. Pre-deployment test matrix

| ID | Condition | Expected | Evidence source |
|---|---|---|---|
| T01 | Authorized client, normal gateway | Authenticated channel and working tunnel/portal | VPN session + identity logs |
| T02 | Bad gateway cert / name mismatch | Client rejects invalid authentication | TLS/IKE client logs |
| T03 | Unauthorized peer key/client cert | Access not granted | Gateway deny + config |
| T04 | Account incomplete MFA | Session denied per policy | IdP + VPN gateway logs |
| T05 | Valid user accesses permitted app | HTTPS/API transaction succeeds | Firewall + app logs |
| T06 | Regular user accesses admin DB directly | Denied | Gateway/segmentation logs |
| T07 | Revoked peer/user | No new sessions; existing sessions handled per policy | Revocation + session logs |
| T08 | Client switches Wi-Fi to cellular | Reconnect/roam meets target | Client logs + app SLO |
| T09 | IPv4 full tunnel | No out-of-policy traffic leaks | Routes, firewall, flows |
| T10 | IPv6 dual-stack | IPv6 follows policy or is explicitly restricted | IPv6 routes/flows |
| T11 | Private name query over VPN | Approved resolver answers accurately | DNS client + resolver logs |
| T12 | Browser uses custom DoH | Does not bypass private DNS/policy unintendedly | Browser settings + DNS telemetry |
| T13 | Client behind CGNAT | Connects if transport is permitted | Outer flows, handshake, session |
| T14 | Client behind HTTP proxy | PASS only if product supports this setup | Client/proxy/gateway logs |
| T15 | Primary gateway loss in lab | Backup operates while preserving access policies | HA, routing, app logs |
| T16 | MTU lower than main path | Large data requests do not hang past threshold | PMTU/trace/app logs |
| T17 | Temporary DNS or IdP failure | Falls back per policy, never auto-opens access | Gateway/IdP logs |
| T18 | Non-compliant device posture | Sensitive resources withheld | MDM/EDR + policy |
| T19 | User logout/account disabled | Sessions and permissions revoked per design | IdP/VPN/app events |
| T20 | Sensor/SIEM pipeline failure | Telemetry gap alert triggered | Health/ingestion logs |
| T21 | Tunnel works yet return route missing | Failure caught; not falsely marked PASS | Route/NAT + flows |
| T22 | Gateway under approved POC overload | Service time/cost stays within design limits | CPU/pps/bandwidth/SLO |

No test should be marked **PASSED** without timestamp, environment, verification data, and owner. Disruptive cases must run in **lab or approved change windows** with rollback.

### 20.1. Two crucial security test types

**Positive tests:** authorized accounts/devices reach permitted apps over VPN and complete transactions.

**Negative tests:** revoked keys, wrong certs, incomplete MFA, non-compliant devices, and unauthorized guest/employee access to DBs or management **remain blocked**.

Testing only "tunnel connected" without negative cases is insufficient to sign off on a solution.

## 21. Safe observation practice on managed machines

Commands below **inspect information** in labs or on authorized machines. No need to deploy real gateways or test configs against production systems.

### 21.1. Linux: checking routes and interfaces

~~~bash
# View interfaces and IPv4/IPv6 addresses
ip -br addr

# View current routes
ip -4 route show
ip -6 route show

# View policy routing rules
ip rule show

# View DNS addresses and routing domains if using systemd-resolved
resolvectl status
~~~

If the machine uses **WireGuard** and learners have inspection authorization:

~~~bash
# Show WireGuard peer/handshake/transfer status without printing private keys
sudo wg show

# Inspect route decision to a lab private server
ip route get 10.20.20.15
~~~

**Note:** output from some commands may expose public IPs, peer public keys, and sensitive interface names; do not share outside administrative scope. **Never use commands that dump full configs containing private keys** into docs, logs, or tickets.

### 21.2. Windows PowerShell: checking client networking

~~~powershell
# View interfaces/addresses and routes
Get-NetIPConfiguration
Get-NetRoute |
  Select-Object DestinationPrefix, NextHop, InterfaceIndex, RouteMetric

# View OS-configured DNS servers
Get-DnsClientServerAddress

# Test TCP connectivity to a self-managed lab endpoint
Test-NetConnection -ComputerName 10.20.20.15 -Port 443
~~~

Test-NetConnection runs a small TCP port connection check; **it does not prove the tunnel is secure or the application authenticated**. For specific VPN products, check client/gateway logs per vendor guidance and corporate policy.

### 21.3. IPsec status does not equal application success

If an appliance/gateway exposes IKE/CHILD SA status, verify:

- Which peer authenticated, matching expected identity/certificate.
- IKE SA/CHILD SA are up and rekeying properly.
- Traffic selectors, next-hop, routes, and NAT-T.
- Bidirectional counters and replay/authentication failures.
- Sessions/routes after roaming or HA failover.

Only then test the application via a small **authorized request**. Never use "IKE SA established" as proof that an application completed a transaction.

### 21.4. TLS VPN status does not equal HTTPS to app success

A VPN portal may authenticate a user successfully while the backend API still returns 403, the app's TLS certificate fails, or a proxy rejects the needed protocol. Inspect:
- Gateway/portal authentication and authorization decisions.
- Per-app route/proxy rules.
- Backend HTTPS/TLS certificates.
- Response codes and application-level logs.
- Session timeouts/SSO token refreshes.

## 22. Controlled deployment workflow

### Phase A — Design preparation

1. Inventory assets, networks, apps, and user groups.
2. Choose **access type to grant**: full network, subnet, per-app, or site-to-site.
3. Build threat model and evaluation criteria per Section 19.
4. Align identity provider, MFA, device posture, secrets/PKI, and authorization.
5. Design DNS, split/full tunnel, IPv6, NAT, firewalls, and return routes.
6. Select HA, capacity, monitoring, lifecycle, and recovery plans.
7. Review data protection, log retention, and access rights.
8. Secure owners, approvals, and rollback documentation.

### Phase B — Pilot

1. Select representative devices/OSes and network locations.
2. Issue identities/keys/certs over secure channels; never reuse credentials across devices.
3. Apply policies to a small group; do not open entire subnets by default.
4. Run positive and negative tests.
5. Measure roaming, latency, DNS, IPv6, captive portals, and client compatibility.
6. Gather user feedback and operational telemetry.
7. Fix defects without disabling certificate validation/MFA just to "make it work."

### Phase C — Rollout and operations

1. Provision privileges/devices via onboarding workflows.
2. Automate certificate/key rotation and revocation where supported.
3. Track active VPN sessions, auth failures, gateway health, HA, and bandwidth.
4. Correlate traffic with firewall/IDS/EDR/app logs.
5. Review access groups, idle peers, and unused keys/certs.
6. Patch OSes, clients/gateways, and control planes.
7. Drill failover, expired certs, lost devices, and IdP/DNS outages.
8. Revoke access on offboarding and preserve audits per retention.

### Phase D — Changing or replacing protocols

When migrating from TLS VPN to IKEv2 or WireGuard, run a **controlled parallel phase**:
- Remap user/group/role, routes, DNS, app access, and posture.
- Revoke old VPN credentials after verifying the new VPN.
- Ensure neither gateway exposes overly broad bypass policies.
- Measure impact on apps and long-lived sessions.
- Have approved rollback and an end-of-life date for the old system.

Never assume changing protocols improves security if **permissions, key hygiene, and monitoring** stay weak.

## 23. Common risks and pitfalls when selecting a VPN

1. **Choosing purely on throughput benchmarks.** Ignoring MFA, posture, revocation, and least privilege.
2. **Claiming WireGuard "cannot have MFA."** The core lacks MFA, yet controller solutions can integrate it—verify carefully.
3. **Giving every WireGuard peer the same wide AllowedIPs on the gateway.** Blurs peer distinction and routing policy.
4. **Treating AllowedIPs as a full application firewall.** It does not replace user/app destination/port rules.
5. **Sharing one WireGuard private key across a team.** Prevents attribution and individual device revocation.
6. **Lacking key rotation/revocation processes.** Old or lost devices retain access.
7. **Assuming IKEv2 always has MFA.** Specific EAP/IdP/gateway and client configs are required.
8. **Skipping gateway cert verification.** Clients may trust fake endpoints or be redirected.
9. **Assuming IPsec = only UDP/500.** NAT-T, ESP, and traffic routing have separate requirements.
10. **Saying ESP uses TCP/50.** ESP is IP protocol 50, not TCP port 50.
11. **Equating every TLS VPN with an HTTPS tunnel on 443.** Products vary in control/data channels and transport.
12. **Assuming TLS VPN passes every proxy.** HTTP proxies/TLS inspection may block it or require dedicated support.
13. **Assuming UDP is definitely faster.** Measure realistically by path/loss/CPU/policy.
14. **Overlooking TCP-over-TCP when tunneling over TCP.** Lossy links can suffer severe degradation.
15. **Picking full tunnel while forgetting IPv6.** May leak egress outside the VPN or break apps.
16. **Split tunnel forgetting private DNS zones.** Browsers or OSes fail to resolve internal hostnames.
17. **Opening Data/Management routes to all users.** Even a properly authenticated VPN creates lateral movement risk.
18. **Not checking return paths/NAT.** Tunnel up yet applications receive no responses.
19. **Checking only handshake/SA and marking PASS.** Application-level success must be verified.
20. **Not testing certificate/key revocation.** Access lingers after lost devices or departures.
21. **Not testing hotel networks, CGNAT, IPv6, and roaming.** LAN-only pilots create false confidence.
22. **Not monitoring post-decryption paths.** External NIDS cannot inspect encrypted tunnel payloads.
23. **VPN HA without identity/DNS redundancy.** Gateways stay up while users cannot sign in or resolve names.
24. **Fixing out-of-policy blocks by disabling TLS verification.** Destroys gateway identity protection.
25. **Neglecting admin plane security.** Gateway enforces user MFA while its admin UI is exposed and weak.
26. **Believing VPN replaces HTTPS, DB auth, or ZTNA apps.** Each control layer serves a distinct purpose.
27. **Skipping negative test cases.** An unintended open privilege can be far worse than temporary app slowness.
28. **Lacking owners and incident response.** Nobody owns key leaks or gateway outages.

## 24. Practice scenarios and suggested answers

### Scenario A — Dev team with 200 managed laptops

The company has IdP, MFA, MDM, an existing VPN gateway, and needs internal HTTPS/API access from Windows/macOS/Linux.

**Question:** Which protocol should be chosen?

**Guidance:** Define mandatory requirements for SSO/MFA/posture/revocation, client OSes, DNS/split tunnel, and logging, then POC **IKEv2/IPsec, TLS VPN**, or **WireGuard with an identity-capable controller**. A raw protocol cannot be picked purely from headcount; select the **implementation** satisfying the criteria.

### Scenario B — Engineers using WireGuard to access Management

The tunnel connects, yet everyone shares one public key and AllowedIPs is overly broad. The firewall behind the gateway permits all VPN clients to all subnets.

**Guidance:** Issue **unique keys per device**, identify owners, establish revocation, and separate roles and subnets/permissions. Configure default-deny firewalls to DB/Management except approved roles. Never treat handshake success as sufficient security.

### Scenario C — IKEv2 fails on hotel Wi-Fi

A laptop opens HTTPS websites fine, yet IKEv2 consistently times out establishing SAs.

**Guidance:** Check UDP/500/4500, ESP/NAT-T, endpoint DNS, gateway logs, NAT, and network policies. The network may restrict UDP; an **approved TLS VPN with suitable transport/proxy support** may be an alternative, provided proxy, certs, MFA, and policy are verified. Do not bypass network policies unauthorized.

### Scenario D — Partners needing only a documentation portal

BYOD partners need only one web app, without subnet access or custom protocols.

**Guidance:** Evaluate a **TLS application portal/proxy with SSO/MFA, per-app authorization, and session controls** rather than granting full L3 VPN. Check posture, DLP, and app-proxy capabilities per product; do not treat clientless as inherently safe.

### Scenario E — Tunnel up, DB still unreachable

The client receives virtual IP 10.77.0.2 and correct App subnet routes, yet TCP/5432 requests time out.

**Guidance:** Verify **exact destination**, firewall role/zone, return routes, NAT, DB listener, MTU, and DB authentication. Handshake/tunnel status does not prove TCP path or DB authorization.

### Scenario F — Client switches Wi-Fi to 4G

WireGuard re-handshakes after the switch; another IKEv2 client must establish a fresh connection. WebSocket apps still drop briefly.

**Guidance:** Distinguish **peer roaming, VPN re-establishment, and application session recovery**. Check MOBIKE/DPD if supported on IKEv2; check UDP/NAT on WireGuard. Measure application SLOs rather than handshake duration alone.

### Scenario G — Full tunnel suffers DNS/IPv6 leak

IPv4 Internet traffic crosses the VPN, yet some browser DNS/HTTPS queries exit via IPv6 or a private DoH resolver.

**Guidance:** Inspect `::/0` routes, IPv6 firewalls, enterprise browser DoH policies, OS resolvers, DNS suffixes, and kill switch behavior. Do not claim "full tunnel" after testing only IPv4.

### Scenario H — Departed employee still holds an active session

IdP disabled the account, yet the client retains an open tunnel for a period.

**Guidance:** Inspect gateway session revocation, token caching, still-trusted certs/peer keys, and re-auth/rekey intervals. Offboarding must integrate both IdP **and** VPN controller/gateway, rather than assuming disabling in one place immediately ends all access.

### Scenario I — Two data centers need persistent links

Both sides have firewalls/routers supporting managed IPsec, need dynamic BGP routing and failover, and have stable public peer IPs.

**Guidance:** **Route-based IKEv2/IPsec** is usually a practical POC candidate given interoperability and appliance features, provided selectors, crypto proposals, BGP, HA, NAT-T, route filters, logs, and app permissions are verified. WireGuard can also be evaluated if both ends are self-managed with sufficient support.

### Scenario J — TLS VPN over TCP works but file downloads are slow

Connection traverses a lossy link; TCP application data rides inside a TCP-based VPN data channel.

**Guidance:** Check packet loss, retransmissions, head-of-line blocking, tunnel CPU/MTU, TCP-over-TCP, and throughput. Evaluate suitable UDP transport in the lab if supported; do not merely increase bandwidth when loss is the bottleneck.

### Scenario K — VPN fails over to another gateway after outage

Gateway A fails; the client reconnects to Gateway B receiving a different virtual IP. Old SSH sessions drop while new HTTPS requests succeed.

**Guidance:** Distinguish **reconnection and session continuity**. The scenario may satisfy RTO for new transactions yet fail session-preservation requirements if mandated. Check policy parity and negative cases upon gateway switch.

### Scenario L — Secure VPN allows unauthorized access

An Employee client connects via IKEv2 with a valid certificate and passes MFA, then reaches SSH on management hosts because the firewall opens the entire VPN subnet to Management.

**Guidance:** **Authorization and segmentation failure** despite sound tunnel crypto. Narrow rules by identity/role, restrict paths through a jump host, test denied flows, and review VPN session-to-firewall mappings.

## 25. Checklist for selecting and operating WireGuard, IPsec, and TLS VPN

- [ ] Identified remote access, site-to-site, or per-app access; did not conflate requirements.
- [ ] Built threat model, sensitive assets, trust boundaries, and adversary assumptions.
- [ ] Defined mandatory criteria for SSO/MFA, device posture, PKI/key lifecycle, and revocation.
- [ ] Understood how each protocol/deployment authenticates **gateway, device, and user**.
- [ ] Distinguished WireGuard public keys/AllowedIPs from application authorization.
- [ ] Distinguished IKEv2 control SA/CHILD SA, ESP, and NAT-T.
- [ ] Checked whether TLS VPN is a full tunnel, application portal, or proprietary data channel.
- [ ] Verified transport, ports, and traversal across NAT/proxies/captive portals.
- [ ] Checked OS compatibility, client versions, and MDM/endpoint management.
- [ ] Evaluated algorithms, certificate validation, crypto proposals, and key storage.
- [ ] Every peer/device has a distinct identity/credential or equivalent attribution mechanism.
- [ ] Established rotation/revocation schedules for keys, certs, tokens, sessions, and offboarding.
- [ ] Built allow/deny matrices from each VPN role to apps, DBs, and Management.
- [ ] Verified return routes, NAT, stateful firewalls, and HA across paths.
- [ ] Evaluated split/full tunnel decisions across IPv4, IPv6, DNS, DoH, and kill switches.
- [ ] Configured private resolvers, split DNS, DNS policies, and leak prevention per requirements.
- [ ] Tested Wi-Fi/4G handoffs, CGNAT, UDP blocks, and reconnects.
- [ ] Ran approved capacity tests, MTU/PMTUD, latency, session limits, and gateway CPU checks.
- [ ] Established gateway HA, IdP/DNS/PKI availability, and failback scenarios.
- [ ] Enabled session/identity/virtual IP logs, firewall/IDS/EDR, and app transaction logs.
- [ ] Monitored gateway health, denied logins, brute-force signals, and log drops.
- [ ] Isolated gateway management rights with MFA and policy change audits.
- [ ] Executed positive and negative test cases, not merely tunnel "connected" checks.
- [ ] Prepared rollback procedures if pilots or migrations impact users.
- [ ] Assigned owners, operational docs, incident runbooks, and periodic reviews.
- [ ] Produced a comparison report by **product + configuration + environment**, not protocol name alone.

## 26. Summary

**WireGuard, IPsec, and TLS VPN** can all be strong choices when matched to context and properly deployed. **WireGuard** stands out for explicit public-key peer modeling and a lean UDP tunnel, though it typically needs added identity/MFA and key-lifecycle management layers. **IKEv2/IPsec** is highly practical across network gear, site-to-site, and remote access given broad ecosystem support, provided SAs, crypto, PKI/EAP, and NAT-T are configured accurately. **TLS VPN** spans both routed tunnels and application portals/proxies, offering advantages in HTTPS/SSO environments while requiring close inspection of data channels, proxy support, and per-app permissions.

Within **SECURITY_NETWORK_SECURITY**, the right choice protects packets in transit while also **authenticating the right people and devices, scoping post-tunnel permissions, enforcing DNS/IPv6/route policies, verifying allowed and denied flows, monitoring with IDS/IPS, hardening gateways, and revoking access promptly**. Decisions should be finalized through **requirement matrices, proof of concepts, and end-to-end test evidence**, rather than claiming any single protocol is always safer or faster than all others.
