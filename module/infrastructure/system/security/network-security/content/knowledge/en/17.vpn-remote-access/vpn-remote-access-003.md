# IKE negotiation and security associations

> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** VPN and remote access  
> **Focus:** Key and policy negotiation mechanisms in **IKEv2 (Internet Key Exchange version 2)**, creation and maintenance of **IKE SA** and **IPsec CHILD SA**, plus security, operational, and troubleshooting aspects for site-to-site VPNs, remote-user VPNs, hybrid networks, and cloud infrastructure.

## Learning objectives

After studying this lesson, readers can:

1. Distinguish **IKE**, **IPsec**, **IKE SA**, **CHILD SA**, **SPI**, **SPD**, **SAD**, **traffic selector**, and **proposal**.
2. Describe the IKEv2 sequence: `IKE_SA_INIT`, `IKE_AUTH`, `CREATE_CHILD_SA`, and `INFORMATIONAL`.
3. Explain the roles of **Diffie–Hellman**, nonces, PRF, encryption, integrity/AEAD, device/user authentication, and key derivation for ESP.
4. Analyze PSK, digital certificate, and EAP authentication variants for remote-access VPN; never confuse an IKE connection with application access permission.
5. Design conceptual policy configurations for gateways, clients, site-to-site, split tunnel/full tunnel, cloud VPNs, and network segmentation.
6. Identify and resolve common issues such as proposal mismatches, certificate errors, traffic selector mismatches, NAT-T, MTU, routing, firewalls, and rekeying.
7. Build testing, monitoring, and incident response workflows for IKE/IPsec using authorized data without logging keys or credentials.

## 1. What problem do IKE and IPsec solve?

**IPsec** is a group of mechanisms protecting traffic at the IP layer, commonly using **Encapsulating Security Payload (ESP)** to provide confidentiality and packet integrity/authentication per configuration. **IKE** is the protocol used to **authenticate peers, negotiate security parameters, and establish/maintain the keys/SAs** used by IPsec.

An example:

- Branch A and Data Center B need to transmit data over an untrusted network.
- Both gateways use **IKEv2** to mutually authenticate, agree on algorithms, and establish an **IKE SA**.
- Over the protected IKE channel, both sides create a **CHILD SA** with keys for ESP traffic.
- IP packets matching policy traverse the SA and are **encrypted/integrity-checked**; packets not matching policy are not automatically authorized merely because the tunnel exists.

**IKE is not the protocol carrying all business traffic.** IKE is the **control plane of IPsec**, whereas ESP typically serves as the **data plane** transporting application packets per established SAs.

### Core terminology

| Term | Meaning | Security note |
|---|---|---|
| **IKEv2 peer** | Initiator (*initiator*) or responder (*responder*) of an IKE session | Peer IP address does not replace identity authentication |
| **IKE SA** | Logical security association protecting IKEv2 control messages after initial setup | Has separate keys and SPIs from IPsec/CHILD SA |
| **CHILD SA** | Security association holding parameters to protect IPsec/ESP (or AH if used) traffic | With ESP, unidirectional SAs are usually created in **directional pairs** |
| **SPI** | Security Parameter Index, identifies an SA in protocol context | IKE SPIs and ESP SPIs **differ in format and role** |
| **Proposal** | Set of cryptographic algorithms/attributes proposed by a peer | Select only an intersection within a safe policy |
| **Traffic selectors** | Describe traffic protected by a CHILD SA, typically by address, protocol, and port | Do not replace firewalls or authorization |
| **SPD** | Security Policy Database, determines which traffic to protect/bypass/discard | Must be controlled for both inbound and outbound |
| **SAD** | Security Association Database, holds active SAs and processing parameters | Track state, SPIs, keys, and anti-replay without exporting secrets |
| **PAD** | Peer Authorization Database in the IPsec architecture, maps peer identity to permissions/policies | Authenticated peers still need prefix/traffic limits |
| **Rekey** | Create replacement keys/SAs before old keys or SAs expire | Both sides may initiate rekey simultaneously; race handling needed |
| **DPD/liveness** | Checks peer liveness via IKEv2 mechanisms | An alive peer does not guarantee the data plane works |

## 2. Viewing the architecture from gateway to application

```mermaid
flowchart LR
    A["Branch A: 10.10.0.0/16"]
    GA["VPN gateway A"]
    WAN["Untrusted intermediate network"]
    GB["VPN gateway B"]
    B["Data Center B: 10.20.0.0/16"]
    FW["Segmentation / Firewall / IAM"]
    APP["Application / Data service"]

    A --> GA
    GA <-->|"IKEv2: UDP 500/4500 (control)"| GB
    GA <-->|"ESP or UDP-encapsulated ESP (data)"| WAN
    WAN <--> GB
    GB --> B
    B --> FW
    FW --> APP
```

Logical illustration: ESP packets travel over the **intermediate network path** between the two gateways, not inside a separate IKE stream carrying application payloads. Depending on NAT/firewalls, ESP may run natively as IP protocol 50 or encapsulated in UDP 4500 (*NAT traversal*).

### Three layers to verify independently

1. **IKE control plane:** Do peers exchange messages properly, authenticate successfully, and establish an IKE SA?
2. **IPsec data plane:** Does a CHILD SA/ESP exist for the intended traffic; do packet/byte counters, anti-replay, routing, and MTU work?
3. **Access permissions:** Do firewalls, ACLs, NAC, service accounts, identity, and API/DB authorization allow that traffic and action?

For example, "IKE SA established" **does not prove** a client can connect to a database. A CHILD SA might be missing, contain wrong selectors, routes might not enter the tunnel, or the database might reject access by permission.

## 3. IKEv2 vs. IKEv1 and lesson scope

This lesson focuses on **IKEv2**, specified in RFC 7296 and related updates. IKEv1 uses a different structure (Main/Aggressive Mode, Quick Mode) and many older devices still label configs "Phase 1/Phase 2".

| Perspective | IKEv1 (traditional model) | IKEv2 |
|---|---|---|
| Initial setup | Phase 1 with Main/Aggressive Mode | `IKE_SA_INIT` and `IKE_AUTH` |
| IPsec SA negotiation | Phase 2 Quick Mode | Initial CHILD SA inside IKE_AUTH, then `CREATE_CHILD_SA` |
| Rekey and adding CHILD SAs | Per IKEv1 mechanisms | `CREATE_CHILD_SA` per IKEv2 |
| Liveness, delete, notifications | Various IKEv1/vendor mechanisms | `INFORMATIONAL` and related IKEv2 mechanisms |
| NAT, mobility, fragmentation | Version/extension dependent | Suitable standardized extensions and IKEv2 implementations |
| New deployment guidance | Avoid relying on legacy design where safe alternatives exist | Preferred when both sides support and interoperate |

**Do not map mechanically:** "IKEv2 Phase 1 = just one message" or "IKEv2 Phase 2 = always CREATE_CHILD_SA" are both inaccurate. IKEv2 can create the **first CHILD SA right inside IKE_AUTH**; `CREATE_CHILD_SA` is used to add or rekey SAs afterward.

## 4. Four IKEv2 exchange types

| Exchange | Purpose | Key points |
|---|---|---|
| **IKE_SA_INIT** | Agree on IKE algorithms, exchange Diffie–Hellman values and nonces; may handle cookies/notifications | Peer authentication not yet complete; initial data not inside authenticated channel |
| **IKE_AUTH** | Authenticate peer identity, complete IKE SA, and usually negotiate initial CHILD SA | Payloads protected by keys derived after IKE_SA_INIT; EAP may increase round trips |
| **CREATE_CHILD_SA** | Create additional CHILD SAs, rekey CHILD SA, or rekey IKE SA as needed | Uses authenticated control SA; may include new DH exchange when required |
| **INFORMATIONAL** | Status notifications, SA deletion, liveness, and other control exchanges | Not every INFORMATIONAL is an "error" or a "fixed keepalive" |

### Minimal standard sequence with proper authentication

```mermaid
sequenceDiagram
    autonumber
    participant I as Initiator
    participant R as Responder
    I->>R: IKE_SA_INIT request: SAi1, KEi, Ni
    R-->>I: IKE_SA_INIT response: SAr1, KEr, Nr
    Note over I,R: Both compute IKE protection keys; identity not yet authenticated
    I->>R: IKE_AUTH request: IDi, AUTH, SAi2, TSi, TSr (encrypted)
    R-->>I: IKE_AUTH response: IDr, AUTH, SAr2, TSi, TSr (encrypted)
    Note over I,R: IKE SA authenticated and first CHILD SA created if negotiation succeeds
    I->>R: CREATE_CHILD_SA: add more or rekey (when needed)
    R-->>I: CREATE_CHILD_SA response
    I->>R: INFORMATIONAL: liveness / Delete / Notify (when needed)
    R-->>I: INFORMATIONAL response
```

**This diagram is a simplified *happy path***; not every implementation uses exactly six messages. In practice, `COOKIE`, `INVALID_KE_PAYLOAD`, error notifications, certificate chains, multiple IKE_AUTH rounds for EAP, extensions, or alternative selector negotiations may occur. **The first two request/response pairs** represent the basic flow when no extra rounds are needed.

## 5. IKE_SA_INIT: algorithms, nonces, and Diffie–Hellman

The purpose of `IKE_SA_INIT` is to establish the cryptographic foundation protecting subsequent IKE traffic.

### Common payloads

| Payload | Role |
|---|---|
| `SAi1` / `SAr1` | Propose and select **IKE SA transforms**: encryption, PRF, integrity where applicable, and DH group |
| `KEi` / `KEr` | Diffie–Hellman key exchange public values for the chosen group |
| `Ni` / `Nr` | Initiator/responder nonces contributing to fresh key material |
| `NAT_DETECTION_SOURCE_IP` / `NAT_DETECTION_DESTINATION_IP` | Support NAT detection per IKEv2 mechanism |
| `COOKIE` or other notifications | Help mitigate certain DoS scenarios or handle proposal/DH mismatches when used |

**Diffie–Hellman secret keys are never sent over the network.** Both sides exchange **public values** and use their own private secrets to compute the same shared secret. An observer lacking the right private value cannot easily deduce the shared secret if algorithms, parameters, and implementations are secure.

### Conceptual IKE key generation

After agreeing on DH and nonces, both sides compute **SKEYSEED** and derive IKE SA protection keys via a PRF/PRF+ function per specification. Functional keys include:

- Key to derive **CHILD SA key material**;
- Keys used to verify and authenticate IKE-related information;
- Bidirectional IKE encryption/integrity keys.

RFC field names such as `SK_d`, `SK_ai`, `SK_ar`, `SK_ei`, `SK_er`, `SK_pi`, and `SK_pr` serve distinct roles. Using **AEAD** alters how integrity transforms are represented compared to non-AEAD algorithms; never attempt to roll custom key derivation by shorthand formulas or concatenating nonces in application code.

### Guarantees and limits

- DH establishes session secret material; initial results do **not yet authenticate** the partner.
- An on-path attacker could inject garbage packets/alter parameters or disrupt pre-auth messages; IKE_AUTH binds the transcript and identity to thwart MITM when properly configured.
- Do not assume a pre-selected DH group on a router is automatically strong enough; select groups/algorithms based on policy and mutual support.
- Strong keys do not replace **identity verification**, segmentation, or protecting private keys/PSKs.

## 6. IKE_AUTH: verifying peers and initial CHILD SA

In `IKE_AUTH`, peers use the newly derived keys to **encrypt/protect payloads per IKEv2**, conveying identity information and authentication proof. Payloads can include:

- `IDi` and `IDr`: initiator/responder identity payloads;
- `AUTH`: authentication proof based on the agreed method;
- `CERT`/`CERTREQ` when using certificates;
- `SAi2`/`SAr2`: proposal for the first **CHILD SA**;
- `TSi`/`TSr`: proposed/accepted traffic selectors;
- Configuration payloads such as assigning internal addresses to remote-access clients if used;
- EAP payloads and additional request/response exchanges for applicable EAP profiles.

**Identity payloads must not be treated as verified upon mere receipt.** Only after validating `AUTH`, certificates/EAP, and transcript binding does the receiver trust the peer identity per policy.

### IKE identity differs from IP address

A peer may connect from a changing public IP due to DHCP, roaming, or NAT. `IDi/IDr` may be an FQDN, address, or supported identity form. Administrators must define **expected peer identity** and its linkage to certificates/PSK/PAD.

Do not "accept any certificate from a CA" when policy requires a specific gateway/device group. Validate chain, validity period, intended usage, name/identity, and revocation status per supported product mechanisms.

### Why IKE_AUTH matters

Two sides can derive matching keys from DH, yet without authentication **any counterparty could initiate a fresh negotiation**. IKE_AUTH verifies identities, certificates, PSKs, or EAP to avoid trusting the wrong peer. Successful authentication is a prerequisite **for establishing a trusted tunnel**, not unlimited access to every internal subnet.

## 7. IKE SA and CHILD SA: two distinct security layers

A common mistake is calling the entire IKE outcome "one SA." In IKEv2, there is an **IKE SA** protecting the control plane and one or more **CHILD SAs** protecting IP traffic.

| Attribute | **IKE SA** | **CHILD SA / IPsec SA** |
|---|---|---|
| Purpose | Protects IKEv2 exchanges after initialization | Protects ESP/AH packets selected by policy |
| Identifier | Pair of 64-bit IKE SPIs in the IKEv2 header | Each unidirectional IPsec SA usually has a 32-bit ESP/AH SPI |
| Algorithms | IKE encryption/integrity/PRF/DH per policy | ESP/AH transforms, keys, replay protection |
| Target traffic | Control-plane requests/responses | Selected TCP/UDP/ICMP and IP traffic |
| Cardinality | One IKE SA can coordinate multiple CHILD SAs | Can differ by selectors, peer/route, or purpose |
| Lifecycle | Separate rekey/delete, binding managed CHILD SAs | Separate rekey/delete, often occurring more frequently |
| Observability | IKE peer state, IKE SPIs, AUTH, message IDs | Inbound/outbound ESP SPIs, byte/packet counters, anti-replay |

### SA directionality

For ESP/AH processing, IPsec SAs are modeled as **unidirectional**. A bidirectional tunnel normally requires **one A → B SA and one B → A SA**, with respective SPIs and keys, created by IKEv2 as a **pair**.

```mermaid
flowchart LR
    GA["Gateway A"]
    GB["Gateway B"]
    IS["IKE SA: control plane"]
    OUT["ESP SA A→B: SPI chosen by B"]
    IN["ESP SA B→A: SPI chosen by A"]
    GA <-->|"Protected IKE exchanges"| IS
    IS <--> GB
    GA --> OUT --> GB
    GB --> IN --> GA
```

Each side **chooses the SPI for its inbound receiving direction** and conveys it appropriately to the peer. Thus the two data directions usually carry **different SPIs**. Some admin UIs report "tunnel up" even when only one direction sees packets; inspect **inbound/outbound counters** separately.

### SAs do not replace application authorization

Once tunnel A↔B is up, it can transport traffic between two subnets if SPD, selectors, routes, and firewalls permit. Yet applications still need **application-layer TLS/mTLS where appropriate, authentication, IAM/RBAC, and input validation**. IPsec does not ensure every branch user is allowed to operate on all central resources.

## 8. ESP, AH, tunnel mode, and transport mode

IKEv2 can create CHILD SAs for the applicable IPsec protocol. In modern enterprise VPNs, **ESP** is normally the primary choice.

| Component | Capability | Notes |
|---|---|---|
| **ESP (IP protocol 50)** | Protects payload with appropriate encryption and integrity/AEAD; supports anti-replay when enabled | Can run directly over IP or encapsulated in UDP 4500 with NAT-T |
| **AH (IP protocol 51)** | Authenticates/protects integrity of IP header/payload portions by design; provides no payload encryption | Poor fit for NAT; rarely used in common remote-access VPNs |
| **Tunnel mode** | Wraps original IP packet inside another protective IP packet | Common for site-to-site, gateways, and many remote-access VPNs |
| **Transport mode** | Protects host-to-host payload while preserving outer IP header | Suits certain host-to-host scenarios; does not replace all tunnel needs |
| **Anti-replay** | Detects/drops duplicate or overly stale sequence-numbered packets | Window and state maintained on inbound SA; reordering must be considered |

**Never assume "IPsec = TCP protocol 500".** IKEv2 typically uses **UDP 500** (and **UDP 4500** for NAT traversal), whereas native ESP is **IP protocol 50**, not "TCP/UDP port 50". With UDP encapsulation, ESP packets are wrapped inside UDP 4500.

### Confidentiality and integrity

With ESP and AEAD such as AES-GCM, a single transform can provide both **encryption and integrity/authenticity** of data by design. With separate encryption + integrity models like AES-CBC plus an appropriate integrity mechanism, compatible and secure settings are required.

**Do not piece algorithms from documentation into custom cryptographic code.** Use maintained IPsec/IKEv2 implementations configured per official organizational policy.

## 9. Proposals and algorithm selection

Before negotiation, each peer holds a list of acceptable algorithms. The responder selects a combination satisfying policy and IKEv2 rules.

### IKE SA proposal

Typically includes:

- Encryption algorithm;
- Integrity algorithm when encryption mode requires a separate one;
- PRF;
- Diffie–Hellman group.

### CHILD SA / ESP proposal

Typically includes:

- Corresponding ESP encryption/AEAD and integrity transforms;
- Other product-specific policy parameters;
- ESN (Extended Sequence Numbers) when negotiated and needed;
- DH when creating/rekeying CHILD SA if DH exchange applies.

**Do not confuse IKE proposals with ESP proposals.** IKE SA negotiation can succeed and CHILD SA subsequently fail because the two sides **have no common ESP transform intersection**.

### Illustrative policy

```yaml
ikePolicy:
  protocolVersion: "IKEv2"
  allowedProposals:
    - encryption: "AES-256-GCM"
      prf: "PRF_HMAC_SHA2_256"
      dhGroup: "approved-ecdh-group"
  rejectDeprecatedAlgorithms: true
  peerAuthentication: "certificate-with-identity-validation"
childSaPolicy:
  protocol: "ESP"
  mode: "tunnel"
  allowedProposals:
    - encryption: "AES-256-GCM"
      integrity: "integrated-aead"
  antiReplay: true
  rekey:
    enabled: true
    dhGroupForChildRekey: "approved-ecdh-group"
  trafficSelectors: "approved-local-remote-prefixes"
```

**This is a conceptual policy guide, not a configuration ready to load into strongSwan, Cisco, Fortinet, Windows, cloud VPN, or any specific product.** Algorithm names, support levels, lifetimes, and how "PFS" is expressed vary. If peers support AES-GCM, check how the implementation treats integrity transforms so you **do not accidentally configure** an incompatible separate transform.

### Cryptographic selection principles

- Prefer modern algorithms approved by organizational policy and applicable standards; avoid weak legacy ciphers/hashes/DH.
- Choose a **sufficiently strong intersection** between both sides; do not downgrade to unsafe algorithms just to get the tunnel "up".
- Manage firmware/OS upgrade lifecycles and compatibility.
- Monitor any negotiation selecting a proposal other than the expected policy.
- Consider compliance requirements, hardware acceleration, performance, and key strength.
- Ensure strict **peer authentication**; good proposals do not protect you if the device trusts the wrong peer.

## 10. CHILD SA key generation and Perfect Forward Secrecy

**Perfect Forward Secrecy (PFS)** concerns ensuring that compromising long-term keys does not expose past session keys when the protocol and DH/ephemeral secrets are properly implemented under appropriate security assumptions.

### Subtlety in IKEv2

- **IKE_SA_INIT** uses DH to establish the shared secret for the initial IKE SA, combined with nonces and KDF.
- **The first CHILD SA** is normally created inside IKE_AUTH and uses key material derived from `SK_d` and nonces per spec. The initial IKE_AUTH exchange **has no separate DH pair for the CHILD SA**.
- **CREATE_CHILD_SA** creates additional/rekeyed CHILD SAs; it can carry a fresh `KE` exchange to mix new DH shared secret material into key derivation per policy.
- **IKE SA rekey** also uses CREATE_CHILD_SA with a fresh DH exchange per corresponding mechanism.

Accordingly, a vendor setting like "enable PFS for Phase 2" typically refers to **DH during subsequent CHILD SA creation/rekey**, and should not be interpreted as meaning every CHILD SA inside IKE_AUTH has its own DH. At the same time, **initial CHILD SA keys still depend on an IKE SA established with DH**.

### Benefits of rekeying

Rekeying limits how long one key set is used and satisfies implementation lifetime/data-volume bounds. Rekey must occur **before the old SA expires** to avoid interruption; during transition, two SA generations may coexist briefly.

### Never infer PFS from a single log line

A log entry "CHILD_SA established" does not prove the algorithms, rekey DH groups, or lifetime constraints are right. Inspect the actually chosen proposal, the exchange creating the SA, key lifetimes, and corresponding policy **without exporting secret keys**.

## 11. Traffic selectors: defining which traffic the tunnel protects

A **CHILD SA** carries traffic selectors (commonly `TSi` and `TSr`) describing protected packets from initiator/responder perspectives, potentially including:

- Source and destination IP prefixes/ranges, IPv4/IPv6;
- Transport protocols like TCP/UDP or "any";
- Port ranges if used by policy;
- Constraints based on mode and platform.

Site-to-site example:

| Attribute | Gateway A | Gateway B |
|---|---|---|
| Internal network | `10.10.0.0/16` | `10.20.0.0/16` |
| Remote protected subnet | `10.20.0.0/16` | `10.10.0.0/16` |
| IKE peer public address | Per A's uplink | Per B's uplink |
| ESP CHILD SA | A↔B packets per policy | Corresponding policy at B |

These are private addressing examples. In route-based VPN deployments, selectors may be broad while routes/interfaces/tunnel policies direct traffic; **do not skip firewalls/segmentation as a result**.

### Narrowing

IKEv2 allows a responder to **narrow** requested traffic selectors to match permissions/policy. If the initiator requests `0.0.0.0/0` protection while the responder permits only a specific prefix, the result may be narrowed selectors or negotiation failure depending on policy and device capability.

**Do not assume the responder can widen** access to more traffic than the client requested; selector agreement must follow IKEv2 and policy. If client and gateway disagree on narrowing results, errors like `TS_UNACCEPTABLE` on the device signal something to inspect.

### Common security mistakes

- Overly broad selectors exposing unnecessary management/data zones via VPN.
- One side changes prefixes while the other side remains un-updated.
- NAT of internal addresses yields observed addresses differing from configured selectors/routes.
- Route-based VPN has a route through the tunnel, yet a downstream firewall still denies.
- IPv4 succeeds while IPv6 goes direct to the Internet due to missing v6 policies/tunnels.
- Multiple selector pairs configured with differing semantics across two vendors.

**Conclusion:** selectors state which traffic is **IPsec-protected**, while authorization states who may access **applications and data**.

## 12. SPD, SAD, and processing a data packet

**Security Policy Database (SPD)** specifies which traffic must be:

1. **PROTECT**ed via IPsec;
2. **BYPASS**ed outside IPsec per policy;
3. **DISCARD**ed as unauthorized.

**Security Association Database (SAD)** contains active SAs enabling the device to process ESP/AH packets by SPI and corresponding parameters.

```mermaid
flowchart TD
    P["IP packet from application/host"]
    SPD{"SPD: protect / bypass / discard?"}
    SAD["Select CHILD SA in SAD"]
    ESP["ESP: encrypt/authenticate per SA"]
    OUT["Send via tunnel"]
    CLEAR["Forward packet without IPsec per policy"]
    DROP["Drop"]
    REC["Peer receives ESP"]
    VERIFY["Lookup SAD by SPI + context; check integrity & anti-replay"]
    INNER["Original IP packet + firewall/authorization"]
    P --> SPD
    SPD -- "Protect" --> SAD --> ESP --> OUT --> REC --> VERIFY --> INNER
    SPD -- "Bypass" --> CLEAR
    SPD -- "Discard" --> DROP
    VERIFY -- "Bad tag/replay/no SA" --> DROP
```

Some implementations combine SPD with kernel policy/xfrm, route-based VTI, or accelerators. Displayed component names may vary. Yet the **critical semantics** remain selecting traffic by policy and processing it with negotiated SAs.

### Bidirectional checks

If Gateway A reports rising outbound ESP while Gateway B shows no inbound success, causes may include:

- ESP/UDP 4500 blocked on the path;
- IP/port altered by NAT;
- Mismatched SPI/deleted SA error;
- Integrity/anti-replay failure;
- MTU/fragmentation;
- Return traffic routed through a different gateway.

If both directions show rising ESP counters yet the API still fails, inspect **internal routes, firewalls, DNS, application auth, and service status** rather than immediately widening all selectors.

## 13. CREATE_CHILD_SA: adding child tunnels and rekeying

An authenticated IKE SA can use `CREATE_CHILD_SA` to:

- Create additional CHILD SAs for other traffic/policies;
- Rekey an existing CHILD SA;
- Rekey the IKE SA itself per IKEv2 mechanisms.

### Illustrating CHILD SA rekey

```mermaid
sequenceDiagram
    autonumber
    participant A as Initiator / Gateway A
    participant B as Responder / Gateway B
    Note over A,B: IKE SA authenticated; old CHILD SA still active
    A->>B: CREATE_CHILD_SA request: SA, Ni, optional KE, REKEY_SA
    B-->>A: CREATE_CHILD_SA response: SA, Nr, optional KE
    Note over A,B: Both sides hold new CHILD SA keys and SPIs
    A->>B: INFORMATIONAL / Delete old SA per procedure
    B-->>A: Ack / delete completion
    Note over A,B: Data traffic shifts to new SA; avoid packet loss from timing skew
```

This is a **conceptual** sequence. Real deployments may see simultaneous rekeying, retries, packet reordering, and varying SA deletion steps. The protocol provides handling mechanisms; devices must still keep state synchronized.

### Rekey vs. reauthentication

- **Rekey:** rotates keys/SAs using the appropriate exchange, typically still relying on the authenticated IKE SA or creating a successor IKE SA.
- **Reauthentication:** re-executes peer/user authentication per policy/implementation, potentially requiring a new IKE SA via the initial flow.

Do not equate "1-hour rekey lifetime" with "forcing the user to re-enter MFA every hour." Session lifetime, authentication policy, and SA key lifetime are separate operational parameters.

## 14. INFORMATIONAL, liveness, DPD, and SA deletion

The `INFORMATIONAL` exchange lets peers exchange control notifications protected by the IKE SA, such as:

- Deleting an IKE SA or CHILD SA;
- Relevant NOTIFY payloads;
- Checking whether the peer still responds;
- Other exchanges when extensions apply.

In IKEv2, liveness can be checked via protected empty requests/responses or other IKE exchanges; many UIs still use the name **DPD (Dead Peer Detection)** out of habit. Mechanism and heartbeat timing depend on configuration and implementation.

### Liveness does not test every layer

| Signal | What it can tell | What it cannot tell |
|---|---|---|
| IKE peer responds | Control plane to peer is alive | Target database is serving |
| CHILD SA present | Negotiated SA exists | All prefixes and routes are right |
| ESP bytes increase | Traffic crosses the ESP SA | API/user has application permission |
| ICMP ping succeeds | At least one corresponding data path works | Every TCP port/MTU works |
| No error logs | Nothing logged in current observation source | Network is secure or logs are complete |

Avoid configuring **overly sensitive DPD** on mobile/roaming VPN links that causes tunnel flapping, or overly slow DPD leaving dead states around too long. Choose values per link, devices, and measured SLOs.

## 15. SA lifecycle: lifetimes, overlap, and disconnect handling

An operational tunnel can transition through these states:

```mermaid
stateDiagram-v2
    [*] --> NoIKE
    NoIKE --> Init: IKE_SA_INIT
    Init --> Auth: IKE_AUTH
    Auth --> Established: AUTH + initial CHILD SA accepted
    Established --> Rekey: CHILD SA / IKE SA rekey
    Rekey --> Established: New SA active
    Established --> Recover: DPD failure / network change
    Recover --> Init: Renegotiate per policy
    Established --> Closing: DELETE / policy shutdown
    Closing --> [*]
    Auth --> NoIKE: authentication failed
```

This is a **learning state machine**, not the exact state names of every IKE daemon. After IKE_AUTH negotiation, only the IKE SA might succeed while CHILD SA fails depending on the scenario; do not rely solely on a GUI "Established" indicator.

### Operational decisions

- **IKE SA lifetime** and **CHILD SA lifetime** should follow product guidance, policy, and peer agreement.
- Rekey before hard lifetime expires to leave time for completion.
- Manage rollover, jitter, and simultaneous rekey situations.
- Clean up **orphan/stale** SAs when peers change IPs or restart.
- When rekey fails, log clearly whether **IKE SA or CHILD SA**, proposal, or transport/timeout failed.
- Account for connection continuity when users roam, lose Wi-Fi, or switch networks.
- Never export secret keys or private keys to logs just to compare sessions.

**One-sided changes:** If one side shortens lifetime or swaps algorithms unsupported by the other, the tunnel may work temporarily and break right at rekey time. Therefore test **through at least one rekey cycle in lab/canary** whenever changing cryptography.

## 16. NAT traversal: UDP 500, UDP 4500, and ESP

NAT normally alters source/destination IP addresses and may alter transport ports. Native IPsec ESP has no TCP/UDP ports for traditional NAT to track sessions easily in every case. **NAT traversal (NAT-T)** supports encapsulating ESP over UDP 4500 when appropriate.

### Conceptual progression

1. IKEv2 may start on **UDP 500**, depending on architecture and device.
2. Both sides exchange NAT-detection payloads during `IKE_SA_INIT`.
3. When NAT is detected or policy requires it, the connection can move to **UDP 4500**.
4. IKEv2 and UDP-encapsulated ESP have a **payload distinction mechanism** on UDP 4500; not all UDP 4500 packets are ESP.
5. NAT mappings, keepalives, and firewall rules must permit sessions to stay active as designed.

```mermaid
flowchart LR
    CLIENT["Remote client / Private IP"]
    NAT["Home NAT / Carrier NAT"]
    INTERNET["Internet"]
    VPN["VPN gateway"]
    TUN["Internal zone via policy"]
    CLIENT <-->|"IKEv2 + UDP-ESP"| NAT
    NAT <-->|"UDP 4500 (with NAT-T)"| INTERNET
    INTERNET <-->|"UDP 4500"| VPN
    VPN -->|"Decrypted data + firewall"| TUN
```

### Conceptual sample firewall policy

| Path to review | Protocol/port | When |
|---|---|---|
| Peer ↔ VPN gateway | **UDP 500** | Initial IKEv2 negotiation in designs using UDP 500 |
| Peer ↔ VPN gateway | **UDP 4500** | NAT-T and deployments using UDP 4500 |
| Peer ↔ VPN gateway | **IP protocol 50 (ESP)** | Direct ESP when not using UDP encapsulation |
| Peer ↔ VPN gateway | **IP protocol 51 (AH)** | Only in designs using AH |
| Client → internal apps | Business TCP/UDP/ICMP | Only after IPsec decryption, subject to separate ACL/firewall |

**Do not open Any/Any** simply because IKE fails. Enforce peer identities, source scopes, routing, NAT rules, and specific protocols. "Port 500" is **UDP**, not TCP 500.

### NAT-T does not fix every error

- UDP 4500 may be blocked by carrier/enterprise firewalls.
- NAT mappings can time out without compatible traffic/keepalives.
- CGNAT/multiple NAT layers can impair connectivity.
- Lower MTU from IPsec/UDP overhead can cause large-packet issues.
- Peer changes IP while identity/route policies remain stale.
- Some links have peculiar IPsec passthrough/NAT behavior requiring platform verification.

**An active IKE SA on UDP 4500 does not guarantee ESP packets traverse NAT properly.** Inspect ESP packet/byte data and bidirectional routes.

## 17. Mobility, MOBIKE, and remote-access clients

Mobile users may switch from office Wi-Fi to cellular or home Wi-Fi, changing IP and NAT mappings. The **MOBIKE** extension to IKEv2 supports updating IKE/IPsec SA addresses per specification if both sides support and configure it appropriately.

### Items to verify

- Do both client and gateway actually support MOBIKE?
- Do peer identity and authentication remain valid after an IP change?
- Are tunnel/route selectors updated?
- Do VPN DNS settings, private routes, and split tunnel policies follow the new session?
- Does the endpoint enforce proper firewall and kill switch/always-on controls during brief drops?
- Does network switching cause DPD/reauth to drop application sessions?

**MOBIKE does not grant permission** for a client to switch to another principal or access more subnets. It maintains link continuity when network addresses change; authorization still depends on authentication and policy.

### Short tunnel drop on remote client

An employee working over Wi-Fi loses signal and switches to LTE. If client/gateway support mobility and proper route policies, the protected path may persist or renegotiate quickly. If unsupported, the client must create a new IKE session. In both cases, measure **outage duration and data-path recovery**, not just "SA up" log entries.

## 18. Authentication: PSK, certificates, and EAP

### 18.1 Pre-shared key (PSK)

A PSK is a secret shared beforehand between parties. It can work in small/legacy managed environments, but:

- Weak, widely shared, or config-stored PSKs are easily exposed.
- Hard to revoke per individual device if many peers share one PSK.
- Peers can be confused if policies match broadly on IP and reuse PSKs.
- Changing PSKs requires coordinated rollover.

**Choose strong, random, per-peer PSKs where appropriate**, store them in secret management, restrict access, and never place them in logs/tickets. Do not treat "valid PSK" as sufficient if policy still permits overly broad selectors.

### 18.2 Digital certificates

Certificate-based authentication manages gateway/client identities via PKI. Required checks:

- Trust chain/CA and intermediate chain;
- Expected peer name/identity vs. certificate and IKE ID config;
- Validity window, key usage/EKU, and verification policy where applicable;
- Revocation status per workflow;
- Protecting private keys in HSM/TPM or suitable keystore;
- Renewing before expiry and testing rollover on both sides.

**A certificate signed by a trusted CA is not enough** if the wrong specific identity is accepted. For instance, a gateway connecting to Partner A should not implicitly accept Partner B's certificate just because the same corporate CA issued both.

### 18.3 EAP in remote access

IKEv2 can use **Extensible Authentication Protocol (EAP)** to authenticate users/clients per profile. EAP can extend `IKE_AUTH` across multiple request/response exchanges. Server authentication and credential protection depend on **the specific EAP method, certificate validation, and client policy**.

Do not assume "EAP = always has TLS server protection and MFA." For example, **EAP-TLS** is an EAP method based on TLS and certificates, yet IKEv2 support, profile selection, and server/client validation must be checked per product. Other methods need separate trust configs; MFA is an external or IdP/RADIUS-integrated factor. For strong security:

- Choose an appropriate EAP method with strict server verification;
- Combine MFA when risk requires and the product supports it;
- Bind VPN rights to user/device posture and resource groups;
- Enforce session timeouts, token lifetimes, and account revocation/lockout;
- Retain authentication audits **without passwords/OTPs/private keys**.

### Illustrative selection table

| Method | Scenario | Primary risk |
|---|---|---|
| Per-gateway unique PSK | Small site-to-site, few devices | Secret distribution/rotation and exposure |
| Gateway certificate | Site-to-site needing clear identity | PKI administration, revocation, and naming |
| Client certificate + device policy | Managed-endpoint remote access | Device issuance/revocation, user binding |
| EAP + proper server auth + MFA per deployment | User remote access | EAP method, credential flow, identity mapping |
| Vendor mixed auth | Certain cloud/network services | Must verify compatibility and security guarantees |

## 19. Site-to-site VPN: policy and segmentation at both ends

A trustworthy site-to-site connection normally requires:

1. Defining **gateway peer addresses** and expected IKE identities.
2. Defining suitable IKE/ESP algorithms and authentication methods.
3. Specifying **permitted subnets** to exchange per business need.
4. Selecting policy-based or route-based to fit topology.
5. Defining routes, NAT exemption/translation if needed, firewalls, and IDS/IPS.
6. Verifying both **forward and return directions**.
7. Monitoring SA lifetimes, rekey, ESP packet counters, NAT-T, and health.

### Sample traffic matrix

| Source | Destination | Mechanism | Decision |
|---|---|---|---|
| `10.10.40.0/24` app A | `10.20.50.0/24` DB B | ESP over VPN, firewall TCP 5432, DB auth | Conditional Allow |
| `10.10.10.0/24` user A | `10.20.80.0/24` management B | No business need | Deny |
| Monitoring A | Collector B | ESP + specific policy port/identity | Narrow Allow |
| Guest Wi-Fi A | Any management/data B | Outside trust relationship | Deny |
| Other subnets | Data center B | No rule | Default deny within policy zone |

**A route to `10.20.0.0/16` does not mean every VLAN inside that range should be allowed.** With route-based VPN, routing to a VTI is merely a forwarding decision; firewalls/segmentation must still deny flows outside the matrix.

### Policy-based vs. route-based

| Criterion | Policy-based IPsec | Route-based IPsec / VTI |
|---|---|---|
| Traffic steering | Via selectors/SPD and corresponding rules | Routing directs traffic into tunnel interface alongside security policy |
| Managing many subnets | May require many selectors/rules | Can be more flexible with dynamic routing |
| Observability | Inspect selector pairs/SAs and policies | Inspect interface, routes, SAs, and firewalls |
| Common errors | Selector mismatch, NAT/crypto policy | Wrong route, interface ACL, broad or implicit selectors |
| Security | Must restrict to exact subnets/ports/identities | Routing **does not replace** access rights and selectors |

Neither option is inherently "safer in all cases." Results depend on administrative control, routing, firewalls, policies, and implementation.

## 20. Remote-access VPN: full tunnel, split tunnel, and DNS

After authentication, a VPN user may receive a **virtual IP** or internal routing setup. IKEv2 configuration payloads can deliver settings such as internal addresses/DNS depending on client/gateway capabilities.

### Full tunnel

- Outbound network paths are routed to the VPN gateway per policy.
- Enterprises can apply centralized egress security, proxy/DNS policies.
- Increases gateway bandwidth/latency load; requires capacity and HA paths.
- Does not guarantee all traffic is protected if the device/client has IPv6 exceptions, app bypasses, or tunnel drops.

### Split tunnel

- Only routes for internal resources traverse the VPN; other networks use direct paths.
- Reduces load and improves user performance.
- Increases the need for explicit **endpoint firewall, secure DNS, device posture, and app policies**.
- Must check internal address overlap with home networks, route priority, IPv4/IPv6, and split-horizon DNS.

### DNS when using IKEv2 VPN

If a client receives an internal DNS resolver over VPN yet the OS/browser continues querying a public resolver outside policy, internal domains may fail to resolve or leak query metadata. Features such as DoH, DoT, DoQ, split DNS, and OS behavior can alter paths.

**Do not assume CHILD SA up = all DNS queries enter the tunnel.** Inspect routes, active resolvers, and endpoint profiles.

### Post-connection segmentation

A VPN is an authenticated **transport path**, not a "trusted-by-default" network. Apply user/device/role authorization, per-app access, NAC/ZTNA where suitable, block unwarranted management access, and monitor post-login activity.

## 21. Rekey, NAT-T, and policy in cloud/hybrid

Cloud environments often include managed VPN gateway services, BGP route exchange, tunnel redundancy, and telemetry; however, IKE/IPsec capabilities differ by provider.

### Compatibility points to check

| Component | Design question |
|---|---|
| **IKE version** | Do both sides support IKEv2 and needed extensions? |
| **IKE/ESP proposals** | Do algorithms, DH groups, PRF, AEAD, and rekey PFS share a strong intersection? |
| **Peer identity** | Are IP/ID/certificate/PSK mapped properly; are dynamic IPs supported? |
| **Traffic selectors** | Which selectors do route-based/cloud tunnels use; is narrowing supported? |
| **BGP** | Are route advertisements installed in route tables and filtered properly per VRF/VPC/VNet? |
| **NAT-T** | Do UDP 500/4500, NAT mappings, and path firewalls permit them? |
| **ESP MTU** | Are Path MTU, fragmentation, MSS, and tunnel overheads accounted for? |
| **Failover** | How do dual tunnels operate; are session state and route symmetry maintained? |
| **Logging** | To what detail does the managed service provide IKE/Child SA logs, DPD/rekey events? |
| **IAM/security group** | A working tunnel does not automatically grant workload access to data/management |

### Cloud VPN + BGP does not mean "permit all"

A cloud VPN may negotiate IKE/ESP cleanly and learn routes accurately while VM/DB access remains blocked by security groups, NACLs, host firewalls, or IAM. Conversely, an improper route leak after peering can bypass intended firewalls; manage **routing security and segmentation together**.

### HA and rekey

When using gateway HA or multiple VPN links, check:

- Which tunnel is the data plane currently selecting?
- Is SA state synchronized across HA nodes, or must it renegotiate upon failover?
- Do route preferences/BGP convergence create asymmetric traffic?
- Do simultaneous rekeys across links affect application sessions?
- If NAT IP/peer IP changes, do identity/certificates still match?

## 22. MTU, MSS, and IKE/IPsec fragmentation

An ESP tunnel adds an IP header, ESP header/trailer, authentication tag, and potentially UDP encapsulation. Thus **actual packet size on the wire increases** over the original IP packet.

### Two distinct issues

1. **IKE message fragmentation:** `IKE_AUTH` messages carrying large certificate chains may exceed path MTU. IKEv2 fragmentation (RFC 7383) enables fragmentation at the IKE layer when supported, avoiding unreliable IP fragmentation.
2. **Data packet MTU/MSS:** Application TCP/UDP packets may exceed remaining MTU after ESP/NAT-T overhead. Requires PMTUD, MSS clamping, or MTU tuning at appropriate points.

### Commonly observed symptoms

| Symptom | Possible analysis |
|---|---|
| IKE_SA_INIT passes, IKE_AUTH times out sending cert | Large IKE_AUTH, IP fragmentation blocked, missing IKE fragmentation, or cert error |
| Small ping works, large HTTPS transfers hang | Path MTU/PMTUD, TCP MSS, ESP overhead, or application problem |
| Tunnel up yet only certain websites fail | MTU, DNS/split route, protocol/port policy, proxy, or IPv6 |
| Inbound ESP counters rise yet packets drop | Anti-replay/integrity, PMTU, kernel policy, or firewall |
| All connections fail immediately after rekey | Desynchronized SA/SPIs, proposal/rekey state, or NAT path change |

**Do not blindly raise MTU.** Identify underlay MTU, encapsulation, NAT paths, ICMP required for PMTUD, and affected applications. IKE control-plane fragmentation does not solve data-plane ESP MTU.

## 23. Security posture and threat modeling for IKE/IPsec

### Threats to question

| Category | Scenario | Controls |
|---|---|---|
| **Spoofing** | Client/gateway impersonates peer or validates wrong cert | IKE AUTH, expected ID, PKI/PSK policy, MFA where applicable |
| **Tampering** | Proposals, routes, selectors, firewalls, or profiles altered unauthorized | IAM/RBAC, signed changes, config diffs, policy review |
| **Repudiation** | Unknown who created/disabled VPN or rotated keys | User/admin audits, change tickets, and control logs |
| **Information Disclosure** | Exposed PSK/private key, split DNS leak, overly broad routes | Secret management, segmentation, endpoint protection |
| **Denial of Service** | Handshake floods, CPU exhaustion, rekey storms, link loss | IKE cookies/DoS controls, rate policies, HA, monitoring |
| **Elevation of Privilege** | VPN user receives routes/admin rights exceeding role | PAD/authorization, NAC/ZTNA, firewalls, IAM, PAM |

### Important notes

- **DoS cookies** in IKEv2 help responders limit resource usage until the initiator proves it can receive packets at its claimed address, yet **do not replace** scrubbing/rate limiting or multi-layer DDoS defenses.
- **ESP anti-replay** mitigates replays within the SA processing window; it does not stop attackers holding valid credentials or abusing applications.
- **PFS/ephemeral DH** reduces certain impacts of long-term key compromise, yet does not protect against a compromised endpoint holding plaintext.
- **Trusted CA certificates** are insufficient without binding to the expected peer identity.
- **Application TLS** remains valuable for end-to-end identity control and protection independent of the VPN gateway.
- **Compromised VPN accounts** can pass IKE/EAP like valid users; apply MFA, device compliance, detection, and least privilege.
- **NAT/firewall path shifts** may leave IDS/IPS sensors blind to decrypted traffic; position observation points at appropriate gateways/zones.

### Sample threat statement

> A remote-access IKEv2 gateway authenticates users but issues selectors and routes covering all management/data networks without post-connect role-based authorization. If a valid account is compromised, an attacker can reach many unnecessary services. Mitigate via expected server identity, MFA/device policy, role-scoped split access, firewalls/segmentation, monitoring, and negative-flow testing.

## 24. Logging and monitoring IKE/CHILD SA

### Data sources to combine

| Source | Useful data | Limitations |
|---|---|---|
| **IKE daemon/gateway** | Exchange type, message ID, peer ID, negotiation outcome, notify codes | Does not contain full packet data by default |
| **IPsec SAD/ESP counters** | SPI, bytes/packets in/out, anti-replay/integrity drops | Does not prove application authorization |
| **Firewall/network flows** | UDP 500/4500, ESP 50, allow/deny, NAT mappings | Encrypted ESP hides HTTP payloads |
| **RADIUS/IdP/PKI** | Authentication, cert status, user/group, MFA outcome | Avoid logging unnecessary secrets/PII |
| **Routing/BGP** | Prefixes over tunnel, route changes, failover | Route existence does not prove data-plane success |
| **DNS/Proxy** | Internal DNS queries, app access via VPN | Gaps possible due to split tunnel/cache/DoH |
| **Endpoint/EDR/MDM** | Device posture, VPN client state, profiles, processes | Not present on every device |
| **IDS/IPS/SIEM** | Alerts post-decryption/in security zones, timeline correlation | Sensor placement determines visibility |

### Hypothetical event schema

```json
{
  "time": "2026-11-28T11:20:00Z",
  "gateway": "vpn-gw-demo-01",
  "ikeVersion": "IKEv2",
  "peerIdentity": "branch-a.example.test",
  "exchange": "IKE_AUTH",
  "event": "CHILD_SA_ESTABLISHED",
  "ikeSaId": "ike-session-demo-003",
  "childSaId": "child-demo-03",
  "selectedEspProposal": "AES-GCM (approved profile)",
  "trafficSelectors": {
    "local": "10.20.50.0/24",
    "remote": "10.10.40.0/24"
  },
  "natTraversal": true,
  "sourceIp": "198.51.100.10",
  "destinationIp": "203.0.113.20",
  "action": "allow-policy",
  "traceId": "vpn-trace-demo-003"
}
```

This is **simulated data**, not a real product schema. Addresses `198.51.100.0/24` and `203.0.113.0/24` are reserved for documentation. Fields such as `selectedEspProposal`, `childSaId`, and `natTraversal` exist only if provided by the actual gateway. Never send **PSKs, private keys, sensitive nonces, session keys, OTPs, or user payloads** to central logs.

### Operational metrics

- IKE negotiation success/failure by peer and exchange type;
- Authentication/expired certificate error rates and reasons;
- CHILD SA creation/rekey success and SA ages;
- ESP bytes/packets in/out, replay/integrity failures;
- IKE retransmissions, DPD failures, peer flapping;
- NAT-T usage, UDP 500/4500 drops;
- Route/selector mismatches, tunnels with zero data traffic;
- Virtual IP pool exhaustion, concurrent user sessions, MFA errors;
- Application latency and user experience across VPN;
- Gateway CPU/crypto utilization, packet loss, and availability.

**"Tunnel up" metric alone is not enough.** Prioritize measuring **reachability of required services and successful authorized requests**.

## 25. Troubleshooting by negotiation stage

When a VPN fails, determine **which stage failed** before modifying settings.

| Symptom | Possible causes | Isolation direction |
|---|---|---|
| No IKE_SA_INIT response | Wrong IP/route, UDP 500/4500 blocked, peer offline, DoS controls | Firewall/flows, DNS, gateway listener, NAT |
| `NO_PROPOSAL_CHOSEN` or equivalent | No intersection of IKE/ESP transforms | Compare actual proposals per exchange |
| `INVALID_KE_PAYLOAD` | Proposed DH group mismatches responder preference | Check supported DH groups, policy, and retries |
| IKE_SA_INIT OK, IKE_AUTH fail | ID, certificate, PSK, EAP, trust chain, clock, or auth policy | Auth logs, expected ID, CA/revocation |
| Cert expired/identity mismatch | Unsynchronized PKI/ID management | Check time, SAN, identity, rollover |
| IKE SA up yet CHILD SA fails | Mismatched ESP proposal/TS/policy | CHILD SA logs, selectors, mode, PFS |
| `TS_UNACCEPTABLE` | Selectors violate policy or narrowing | Compare local/remote prefixes, protocol, and NAT |
| CHILD SA up yet no outbound ESP | SPD/route not selecting tunnel, no traffic | Routes, policy, application test |
| Outbound ESP rises, inbound 0 | NAT/firewall, peer route, SPI/anti-replay, return path | Underlay flows, UDP4500/ESP50, peer counters |
| Bidirectional ESP bytes yet TCP fails | Internal firewall, MTU/MSS, DNS, app auth | Packet/flows, app logs, routes/return |
| Fails only after fixed intervals | Rekey lifetime, concurrent rekey, stale state, NAT mapping | Timeline CREATE_CHILD_SA, key policy |
| Fails only on Wi-Fi/mobile | NAT-T, MOBIKE, captive portal, split DNS | Endpoint profile, network switch, transport |
| Site-to-site passes yet client denied DB | Firewall/IAM/DB auth denies | Separate network reachability from authorization |
| IPv4 works, IPv6 fails | v6 SPD/routes/selectors, v6 firewall, AAAA DNS | Dual-stack traffic and client config |
| New VPN kills Internet | Default route/full tunnel/proxy/DNS | Post-connect route table and DNS resolver |

**Note:** Notify names can appear in logs as numeric codes or vendor-specific strings. Never remediate by enabling weak proposals, disabling certificate verification, or opening `0.0.0.0/0` unchecked just to "make the tunnel come up."

### Ordered diagnostic workflow

1. **Transport:** Is peer reachable? UDP 500/4500, direct/NAT-T ESP, routes, NAT mappings.
2. **IKE_SA_INIT:** Did both sides agree on IKE transforms, DH, and nonce exchange?
3. **IKE_AUTH:** Are ID, PSK/certificate/EAP, chain/trust, and policies valid?
4. **CHILD SA:** ESP transforms, traffic selectors, keying, and outbound/inbound SPI state.
5. **Route/SPD/SAD:** Are packets selected into the SA; are next hops and policies right?
6. **Data plane:** ESP counters, anti-replay, drops, PMTU/MSS, return paths.
7. **Security zone/application:** Firewalls, DNS, auth/RBAC, and service health.
8. **Lifecycle:** Rekey, roaming, DPD, failover, and post-change indicators.

## 26. Case study: site-to-site "IKE up, application down"

**Simulated context:** Gateways A and B created an IKE SA successfully. The admin portal reports VPN connected, yet an API at `10.20.40.10` is unreachable from server `10.10.30.10`.

### Available data

```text
Gateway A:
  IKE SA: ESTABLISHED
  CHILD SA: INSTALLED
  selectors: 10.10.10.0/24 <-> 10.20.40.0/24
  outbound ESP packets: 0

Application:
  source host: 10.10.30.10
  destination: 10.20.40.10
  protocol: TCP 443
  result: timeout
```

**Analysis:**

- An established IKE SA proves only that the control plane negotiated/authenticated.
- The CHILD SA has local selector `10.10.10.0/24`, whereas the actual source is `10.10.30.10`. Absent translation or another policy, traffic does not match the SA.
- Zero outbound ESP aligns with traffic never entering the tunnel.
- Still, inspect post-NAT source IP, routes, and SPD before finalizing root cause.

**Reasonable action:** Check the approved flow matrix. If source `10.10.30.0/24` is truly authorized for Service B, update policies/selectors/routes via change ticket **on both sides** and verify firewall/authorization; if unauthorized, keep it denied instead of arbitrarily widening ranges.

### Second scenario: ESP shows bytes yet API returns 403

If bidirectional ESP packet counters increase and the API returns `HTTP 403`, network transport likely works while **application authorization rejected** the call. Do not widen IPsec selectors or disable IPS when the reason is lacking user/service permissions.

## 27. Case study: remote-user VPN breaks on Wi-Fi switch

**Simulated context:** A client uses IKEv2 EAP over NATed Wi-Fi. Switching to LTE disrupts the VPN and several internal apps fail to reconnect.

| Symptom | Hypothesis to check |
|---|---|
| IKE peer IP changes | Is MOBIKE/reauth supported and enabled? |
| UDP 4500 blocked post-switch | Different carrier/firewall/NAT path |
| IKE SA up while old CHILD SA lingers | Rekey/SA cleanup, SPIs, or routes not updated |
| Internal DNS fails to resolve | Split DNS/virtual IP/config payload not applied |
| Internal subnets unreachable | Route/selector mismatch, tunnel policy failure |
| Only large uploads hang | Path MTU/NAT-T overhead, PMTUD/MSS |
| Repeated MFA prompts | Session/reauth policy, clock/IdP, or certificate issue |

**Analysis workflow:** Correlate client logs (excluding secrets), gateway IKE events, UDP flows, pre/post-switch IPs/routes/DNS, ESP counters, and app authentication. Determine whether the issue stems from the new network or endpoint policy.

**Preventive measures:** Maintain client profiles with expected gateway identity and server cert validation; never instruct users to ignore certificate errors or switch to unencrypted VPNs. Balance availability with session lock and route policies during tunnel drops.

## 28. Simulated IKEv2 lab and policy testing

**Scope:** Use only virtual machines, test gateways, or synthetic logs in authorized environments. Never intercept real user traffic or flood public gateways.

### Expected step record

```yaml
scenarioId: IKEV2-SITE-TO-SITE-LAB-003
initiator:
  identity: "gw-a.example.test"
  protectedSubnet: "10.10.30.0/24"
responder:
  identity: "gw-b.example.test"
  protectedSubnet: "10.20.40.0/24"
ike:
  version: 2
  authentication: "lab-certificates-with-expected-peer-id"
  proposal: "approved-IKEv2-profile"
childSa:
  protocol: ESP
  mode: tunnel
  proposal: "approved-ESP-AEAD-profile"
  trafficSelectors:
    initiator: "10.10.30.0/24"
    responder: "10.20.40.0/24"
  antiReplay: true
expected:
  ikeSaEstablished: true
  initialChildSaEstablished: true
  inboundAndOutboundEspCounters: "increase-on-authorized-traffic"
  unauthorizedManagementTraffic: "deny"
  rekeyWorks: true
  secretsNeverLogged: true
```

The YAML snippet is a **test target**, not product commands or a live config file.

### Gherkin — testing security behavior

```gherkin
Feature: IKEv2 negotiation establishes only authorized IPsec access

  Scenario: A trusted peer negotiates IKE and initial CHILD SA
    Given both lab gateways trust each other's expected identities
    And they share at least one approved IKE and ESP proposal
    And traffic selectors are authorized by policy
    When the initiator performs IKE_SA_INIT and IKE_AUTH
    Then the peer authentication succeeds
    And an IKE SA and an initial CHILD SA are established
    And ESP uses the selected approved transforms

  Scenario: Mismatched authentication identity does not create trusted access
    Given the responder expects an authorized peer identity
    When a lab peer presents a certificate with a different identity
    Then IKE authentication is rejected
    And no protected internal access is granted
    And the decision is auditable without exposing private keys

  Scenario: No safe proposal intersection blocks negotiation
    Given the initiator and responder have no common approved IKE transform
    When IKE_SA_INIT negotiation occurs
    Then the IKE SA is not established
    And neither side silently falls back to deprecated algorithms

  Scenario: Traffic selectors cannot expand beyond authorized networks
    Given the responder only authorizes one protected application subnet
    When an initiator requests an unauthorized management subnet
    Then the CHILD SA selectors are rejected or narrowed according to policy
    And firewall rules continue to deny management traffic

  Scenario: Rekey replaces a CHILD SA without losing evidence
    Given a CHILD SA is established with the configured lifetime
    When a rekey is completed in the isolated lab
    Then new ESP security associations and SPIs are installed
    And old associations are removed according to protocol behavior
    And authorized traffic remains observable through SA counters

  Scenario: Losing UDP 4500 exposes the transport dependency
    Given NAT traversal is in use between the lab peers
    When a controlled network emulator denies UDP 4500
    Then the data path or IKE operation fails as expected for that topology
    And monitoring records a transport failure rather than an authentication claim

  Scenario: A successful VPN does not bypass database authorization
    Given a trusted IKEv2 tunnel passes authorized application traffic
    And a service account lacks permission for the requested database resource
    When the service attempts the action
    Then the database denies the unauthorized action
    And the VPN remains limited to its network security purpose
```

### Read-only state observation commands on Linux

These commands are **examples on an authorized test host** with an IPsec stack. Not every kernel, container, or VPN client exposes the same tables.

```bash
# Check addresses, routes, and policy routing (read-only).
ip address show
ip route show
ip -6 route show
ip rule show

# Inspect kernel XFRM/IPsec SAs and policies with proper privileges.
# Output may contain sensitive info; do not share raw dumps.
ip xfrm state
ip xfrm policy

# Interface statistics and UDP sockets (if tools installed).
ip -s link show
ss -uan
```

**Security warning:** Some state tools like `ip xfrm state` can display **key material** or sensitive crypto parameters depending on kernel/privileges/tooling. Use only in authorized labs, protect terminal sessions, and **redact all keys/secrets before pasting into tickets/logs**. Prefer VPN daemon status commands with proper redaction where available.

### Lab acceptance criteria

- IKE_SA_INIT and IKE_AUTH succeed only with approved proposals and peer identities.
- Initial CHILD SA matches selectors, ESP proposals, and SPD.
- Outbound/inbound ESP counters increase for authorized test flows.
- Unauthorized flows remain blocked by network/firewall or application authorization.
- Rekey operates stably; status logs contain no secrets.
- NAT-T, IPv6, DNS, and routes are tested according to real lab topology.
- No bypass over direct Internet paths when policy requires full tunnel.

## 29. Common misconceptions

**"IKE SA established means the VPN passes all traffic."** No. You still need CHILD SA, SPD/SAD, routes, ESP data path, and firewalls/applications.

**"IKEv2 always runs a separate Phase 2 after Phase 1 finishes."** Inaccurate for IKEv2. The first CHILD SA is usually negotiated in `IKE_AUTH`; `CREATE_CHILD_SA` is used to add/rekey later.

**"IKEv2 runs on TCP 500, and ESP uses UDP 50."** False. IKE normally uses UDP 500/4500; native ESP is **IP protocol 50**, not UDP port 50.

**"IKE_AUTH is just sending username/password."** No. Multiple methods exist like PSK, certificates, and EAP; authentication must bind peer identity and protected transcript.

**"A CA-signed certificate accepts any gateway."** No. Must match expected peer identity and certificate policy.

**"AES-256 is enough; peer authentication isn't needed."** False. Strong encryption cannot prevent MITM if peer authentication is weak or misconfigured.

**"PFS means every CHILD SA has its own DH inside IKE_AUTH."** No. The first CHILD SA uses key material from the IKE SA established with DH; CREATE_CHILD_SA can use fresh DH per policy when creating/rekeying later SAs.

**"IKEv2 protects against all replays and packet loss."** No. IKE has message IDs/retransmissions, ESP has per-SA sequence/anti-replay; packet loss, reordering, SA state, MTU, and transport can still break connections.

**"NAT-T only needs to be enabled on one gateway."** Not always true. Both ends and NAT/firewall paths must support compatible behavior; UDP 4500 must also be permitted across the network.

**"Tunnel up means VPN DNS automatically routes right."** No. DNS resolvers, split DNS, routes, DoH/DoT, and OS policies may behave differently than expected.

**"Rising ESP packet counters mean app requests are authorized."** No. Data-plane success does not equal application authorization.

**"Widening traffic selectors to 0.0.0.0/0 to fix errors is always safe."** No. It can expose management networks and create bypasses; verify against approved policy.

**"DPD succeeding means every subnet is reachable."** No. DPD only verifies peer liveness on the IKE control plane.

**"If rekey fails, just set lifetime to infinite."** No. Fix compatibility, state validation, logs, devices, and key policy; infinite lifetimes increase risk without guaranteeing uptime.

## 30. IKEv2/SA deployment and operations checklist

- [ ] Clearly defined VPN goal (site-to-site, remote access, cloud/hybrid) and allowed zones/assets.
- [ ] Use IKEv2 when compatible and supported by policy; do not mix "Phase 1/2" syntax with IKEv2 entities.
- [ ] Maintain inventory of peer gateways, expected IKE identities, owners, DNS/certificates/PSKs, and credential lifecycles.
- [ ] Manage IKE proposals and ESP proposals separately, preferring policy-approved strong algorithms.
- [ ] Verify certificate chains, peer names/identities, revocation, and secure private key/PSK storage.
- [ ] Verify EAP/MFA for remote access per profile; users cannot bypass certificate warnings.
- [ ] Observe IKE_SA_INIT, IKE_AUTH, CHILD SA creation, CREATE_CHILD_SA, and INFORMATIONAL appropriately.
- [ ] Keep SPD/SAD/traffic selectors and routes minimal; do not expose management/data by default.
- [ ] Test site-to-site in both directions, IPv4/IPv6, NAT exemption, and firewall policies.
- [ ] Ensure remote-access split/full tunnel, virtual IP, DNS, IPv6/DoH, and endpoint firewalls match design.
- [ ] Permit UDP 500/4500, ESP protocol 50 (and AH if used) across firewall/NAT paths within scope.
- [ ] Verify NAT-T/MOBIKE across Wi-Fi, cellular, and dynamic-IP topologies.
- [ ] Review MTU/MSS, PMTUD, IKE fragmentation, and ESP tunnel overhead.
- [ ] Ensure IKE SA and CHILD SA lifetimes/rekeys align; test both key rotation and failover.
- [ ] Logs capture peer ID, exchange, selected proposal, SA state, ESP counters, and Notify without secrets.
- [ ] Monitor DPD, retransmissions, certificate expiration, rekey failures, and anti-replay/integrity drops.
- [ ] Define actions when gateway/validator/IdP fails, avoiding out-of-policy fail-open setups.
- [ ] Enforce segmentation, firewalls, NAC/ZTNA, IAM, and application authorization **after** tunnel authentication.
- [ ] Position IDS/IPS/NDR where decrypted traffic or necessary metadata is visible.
- [ ] Maintain source of truth for route/selector/peer policies plus change tickets, canaries, and rollback.
- [ ] Run Gherkin/negative tests: wrong peer ID, weak proposal, unauthorized selector, lost UDP 4500, rekey, and DB authz.
- [ ] After every change, reconcile IKE SA, CHILD SA, RIB/FIB, SPD/SAD, ESP counters, and business service success.
- [ ] SOC/Network teams have an investigative playbook separating **transport → IKE → CHILD SA → data plane → application**.
- [ ] Audit VPN logins, configuration changes, revoked credentials, and incident handling; enforce policy-based retention.

## Conclusion

**IKE negotiation** establishes an **authenticated security relationship** so two peers can securely exchange keys and IPsec policies. In IKEv2, `IKE_SA_INIT` prepares cryptographic foundations, `IKE_AUTH` authenticates the partner and usually creates the first CHILD SA, `CREATE_CHILD_SA` adds or rekeys SAs, and `INFORMATIONAL` handles management and liveness exchanges. **IKE SA protects the control plane; CHILD SA/ESP protects the data plane**, while application access rights must still be controlled independently.

For VPNs in secure network architecture, security quality does not rest on strong algorithms alone. You must simultaneously govern **peer identity, PKI/EAP/PSK, selectors, SPD/SAD, NAT-T, MTU, routing, segmentation, firewalls, endpoint security, logging, and rekeying**. Layer-by-layer verification pinpoints exact failure points, prevents overly broad policy relaxation when a tunnel stalls, and increases remote-access service reliability.

**Further reading:** RFC 7296 (*Internet Key Exchange Protocol Version 2 – IKEv2*); RFC 4301 (*Security Architecture for the Internet Protocol*); RFC 4303 (*IP Encapsulating Security Payload – ESP*); RFC 4302 (*IP Authentication Header*); RFC 3948 (*UDP Encapsulation of IPsec ESP Packets*); RFC 7383 (*IKEv2 Message Fragmentation*); RFC 4555 (*IKEv2 Mobility and Multihoming – MOBIKE*); RFC 8247 (*IKEv2 Algorithm Implementation Requirements and Usage Guidance*); NIST SP 800-77 Rev. 1 (*Guide to IPsec VPNs*); and official documentation for the active IKE/IPsec implementation. When deploying, verify algorithm support, EAP/cert/identity behavior, SPIs, rekeying, and log fields per actual product version.
