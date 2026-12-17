# Correlating Key Rekeying Events with Connection Interruptions

An ordering system in the data center calls a cloud API over a site-to-site VPN. Roughly every 60 minutes, the application experiences several TCP connection timeouts, then recovers on its own. On the VPN appliance there is a `CHILD_SA rekeying` log line near the failure time, so the operations team rushes to conclude “the VPN disconnects on its own every hour”. However, rekeying appearing near the interruption **is only temporal correlation**. You need to know whether the new SA was negotiated and installed before the old SA expired, whether both sides hold matching new SPIs, where actual ESP packets went, or whether at the same time there was a BGP flap, NAT mapping timeout, or failover to a second tunnel.

Another scenario: a new IKEv2 SA is negotiated successfully, the gateway logs `rekey completed`, yet the cloud side keeps incrementing outbound encrypted packet counters while on-prem sees no inbound/decrypt increase. The issue could be selectors/routes, an SPI no longer valid on the receiver, a firewall blocking UDP/4500, the Internet return path, or counters being read on the wrong session's gateway. In this case there is **insufficient evidence** to blame a “key negotiation algorithm bug” simply because the app fails after rekey.

This lesson belongs to the **VPN and Hybrid Connectivity** chapter of the `NETWORK_TROUBLESHOOTING` module. The module trains the workflow from symptom/blast radius through DNS, IP, routing, TCP, TLS, and HTTP, using measurements, packet captures, and logs to isolate root causes instead of altering configs by guesswork. This lesson focuses on **how to correlate IKE/IPsec rekey timelines with data-plane disruptions**, not instructions on breaking cryptography, extracting keys, or modifying security policies arbitrarily.

> **Safety and scope:** Addresses in `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and private CIDRs in this lesson are examples. VPN logs can contain peer public IPs, certificate identities, security association (SA) parameters, and sensitive selectors; some kernel dump commands can **expose key material** depending on the system. Collect only necessary fields, enforce RBAC, and redact identities/keys when sharing. Do not alter proposals, PSKs, certificates, lifetimes, PFS, DPD, NAT-T, BGP timers, or failover preferences, and do not reset tunnels/flush SAs or leave verbose debug enabled in production without an owner, change plan, and rollback. All traffic-generating commands must be authorized.

---

## 1. Expected Learning Outcomes

After this lesson, you can:

1. Distinguish **IKE SA** (control/keying channel) and **CHILD SA/ESP SAs** (protecting data traffic) along with their separate rekeying.
2. Explain **soft lifetime**, **hard lifetime**, time/byte-based expiration, and the role of old/new SA overlap.
3. Distinguish IKEv2 `CREATE_CHILD_SA`, IKE SA rekey, and **reauthentication**; never lump every log line into one “Phase 2 restart”.
4. Recognize conceptual equivalents of IKEv1 Main/Aggressive Mode and Quick Mode without mechanically applying “Phase 1/Phase 2” terminology to IKEv2.
5. Use SPIs, inbound/outbound SA installation, packet/byte counters, and replay/drop counters to detect potential desynchronization.
6. Separate proposal/PFS/DH/traffic-selector/authentication failures from NAT-T, UDP 500/4500, ESP protocol 50, firewall, or Internet path issues.
7. Synchronize log timestamps, account for clock skew/log ingestion delay, and build a **before – during – after rekey** sequence.
8. Isolate DPD/retransmits, IKE fragmentation/MTU, IKE SA collisions, rekey overlap, and hard expiry.
9. Distinguish **rekey → data-plane impact** from BGP flaps/route failover, tunnel preference, NAT idle timeouts, HA switches, or app timeouts.
10. Inspect Linux/strongSwan VPNs, kernel XFRM state, routes, bounded packet captures, and corresponding cloud VPN logs per permissions.
11. Design controlled TCP/TLS/HTTP, ICMP, and routing tests without altering production crypto policy.
12. Write a report with chronology, flow 5-tuple, SAs/SPIs, selectors, outcome, counter-evidence, and confidence level.

## 2. Diagram of Layers to Reconnect During Investigation

```text
Application on-prem: 10.10.4.20:51872
   |
   | HTTPS -> 10.40.8.15:443
   v
On-prem kernel route / policy / local firewall
   |
   v
IPsec gateway A: IKE control + CHILD/ESP SA outbound
   |  Outside public source: 198.51.100.10
   |  UDP/500 or UDP/4500 (IKE/NAT-T) and ESP where applicable
   v
Internet / ISP / NAT / edge firewall
   |
   v
Cloud VPN endpoint B: matching inbound CHILD/ESP SA
   |
   v
Cloud gateway routing / VPC/VNet routes / SG or ACL
   |
   v
Cloud API: 10.40.8.15:443
   |
   +---- TCP reply travels back on independently selected path
```

Two planes must be observed **separately**:

- **Control plane:** IKE SA negotiation, authentication, proposals, rekeying, deletion, Dead Peer Detection (DPD), certificate identity, and SA install events.
- **Data plane:** encrypted outbound/inbound ESP, decrypt success/drops, route/selector matching, TCP SYN/SYN-ACK/RST, and application behavior.

A tunnel dashboard showing `UP` may reflect only IKE/DPD status or the provider's own health condition. It does not prove the specific traffic selectors and application TCP flow actually traversed it at that timestamp.

## 3. Reading Security Association (SA) Definitions Accurately

In IPsec/IKE, a Security Association is a set of security state governing traffic protection. Their types and boundaries differ:

| Component | Function | What to cross-check |
|---|---|---|
| **IKE SA** | Protects IKE control exchanges with the peer; control auth/keys | Version, IKE SPIs, state, rekey/reauth time, retries |
| **CHILD SA** (IKEv2) | Negotiates traffic selectors and keys for IPsec-protected traffic | Local/remote selectors, proposals, child rekey state |
| **ESP SA inbound** | Decrypts/authenticates received ESP packets; unidirectional | Inbound SPI, packet/byte/replay counters |
| **ESP SA outbound** | Encrypts packets sent to peer; unidirectional | Outbound SPI, encapsulation counters, lifetime |
| **SPD/IPsec policy** | Decides which flows need protect/bypass/drop | Selectors/mark/`if_id`, direction, action |
| **Routing/tunnel interface** | Steers inner packets to the right IPsec processing path | Route lookup, VTI/XFRM interface, next hop |
| **DPD/liveness** | Detects unresponsive peer at IKE level | Probes, timeouts, action, timing |

**Note:** ESP SAs are **unidirectional**; a bidirectional IPsec link requires corresponding state in each direction. During rekeying, new outbound/inbound SPIs can coexist with old SAs across the transition window. Seeing only one SPI change does not prove both directions switched cleanly.

### 3.1. What Does SPI Mean?

SPI (*Security Parameters Index*), together with destination and protocol, lets the receiver identify which SA processes a packet. In ESP, SPIs typically display as 32-bit numbers (often hex) and can differ per direction. An IKEv2 SA has its own **pair of IKE SPIs** (initiator/responder) and must not be confused with ESP SPIs.

Illustrative example:

```text
Before Child SA rekey:
  A outbound ESP SPI = 0x0011aa20   (B inbound expects same)
  B outbound ESP SPI = 0x0011bb30   (A inbound expects same)

After Child SA rekey:
  A outbound ESP SPI = 0x0022aa40   (B inbound expects same)
  B outbound ESP SPI = 0x0022bb50   (A inbound expects same)
```

Do not take an SPI from one gateway and compare it against the **outbound SPI of the other gateway**; mirrored directions must be matched properly. SPI is an identifier, **not** a secret key, and cannot replace checking certificates/crypto negotiation.

## 4. Soft Lifetime, Hard Lifetime, and the Transition Window

An SA may have limits by time, bytes/packets, or vendor-specific mechanisms. General concepts:

- **Soft limit:** signals that a new SA should be negotiated **before** the current SA becomes invalid; normally does not cut traffic immediately.
- **Hard limit:** the SA expires; without a usable replacement SA, matching traffic may stop or drop depending on implementation/policy.
- **Rekey margin/jitter:** systems may start early using randomization to prevent both sides from rekeying simultaneously.
- **Reauthentication:** re-verifying peer identity may invoke a different procedure than rekeying, sometimes more disruptive.
- **Byte-based lifetime:** heavy traffic can hit the rekey threshold **earlier than the minute/hour timer**.
- **Implementation differences:** vendors calculate lifetimes from install/activation times differently; inspect actual effective configs/logs rather than guessing timestamps from object creation in the control plane.

### 4.1. An Ideal Timeline

```text
T = 00:00     old CHILD SA established and carrying traffic
T = 50:00     soft rekey scheduled (example only)
T = 50:01     CREATE_CHILD_SA negotiated
T = 50:02     new inbound/outbound SAs installed
T = 50:03     traffic begins using new outbound SPI
T = 50:05     old SAs removed after safe overlap
T = 60:00     old hard lifetime would expire if still present
```

When rekeying succeeds by design, switching SAs can be **non-disruptive to applications**. If a TCP outage starts at `T=50:03`, check who switched to the new SPI, whether the peer already installed inbound state, and whether packets dropped. If the outage occurs 10 minutes later and routing/BGP dropped in between, there is insufficient basis to claim rekeying directly caused the outage.

### 4.2. Do Not Mistake Configured Lifetime for Exact Timestamp

Gateway A configured at 3600 s and B at 3600 s does not ensure both start soft rekey at the exact same second. Each vendor computes margin, jitter, and byte lifetimes differently. When building a timeline, take **actual log timestamps** for initiate/ACK/install/delete/hard expiry rather than assuming “rekeys happen every 60 minutes”.

## 5. IKEv2: Different Operations Appearing in Logs

In IKEv2, common exchange names include:

| Event | Typical meaning | Mistake to avoid |
|---|---|---|
| `IKE_SA_INIT` | Initial IKE parameters, DH, and nonces | Confusing with every CHILD SA rekey |
| `IKE_AUTH` | Authenticates IKE SA/establishes initial CHILD SA per flow | Treating certificate auth as every rekey |
| `CREATE_CHILD_SA` | Creates/rekeys CHILD SA or rekeys IKE SA per message fields | Treating every CREATE_CHILD_SA as a Phase 2 outage |
| `INFORMATIONAL` | Liveness, deletes, notifications, etc., per messages | Treating every DELETE as an improper tunnel reset |
| `DELETE old SA` | Cleans up old SA after rekey or teardown | Calling delete the root cause without checking the new SA |
| Retransmission | Peer has not received response/result within timeout | Concluding Internet is down without capture |

**IKEv2 IKE SA rekey** also uses `CREATE_CHILD_SA` with specific context/notifies; do not look at the exchange name alone to tell whether an IKE SA or CHILD SA is being replaced. In vendor logs, rely on SA IDs, peer addresses, SPIs, and message-level semantics.

### 5.1. CHILD SA Rekey Does Not Mean Restarting TCP Sessions

The IPsec layer can swap keys for new ESP packets while inner TCP sockets remain intact. If old/new SAs coexist properly, TCP does not need a fresh 3-way handshake. When users observe “all TCP reconnects every 60 minutes”, look for evidence of lost ESP/TCP packets, gateway routing/conntrack flushes, peer authentication, or other control-plane events.

### 5.2. IKE SA Rekey Differs from CHILD SA Rekey

- IKE SA rekey rotates keys for the **control channel**.
- CHILD SA rekey rotates keys for **ESP data**.
- The IKE channel and CHILD SAs have related lifecycles that need not coincide.
- A completed IKE SA rekey event does not prove a new CHILD SA was installed or the data plane switched cleanly.
- On provider UIs showing only “tunnel rekey”, open logs/hierarchy to see which SA actually changed.

## 6. IKEv1: Main/Aggressive Mode and Quick Mode

In IKEv1, operators commonly refer to:

- **Phase 1:** ISAKMP/IKE SA negotiation (Main Mode or Aggressive Mode).
- **Phase 2:** Quick Mode creating/replacing IPsec SAs and selectors/proposals.

A `Quick Mode negotiation failed` log near traffic failure may indicate a Phase 2 rekey issue, yet you must still verify the Phase 1 SA, selectors, proposals, NAT-T, and peer compatibility. Do not copy IKEv1 terms verbatim onto IKEv2, because IKEv2 exchanges/states differ.

### 6.1. Version/Implementation Differences Still Matter

Vendors may write “Phase 2” even for IKEv2 CHILD SAs in dashboards. When encountering “Phase 2 timeout”, ask for the IKE version, actual peer logs, negotiation messages/notifies, and Child SA ID rather than guessing from a summary screen.

## 7. PFS, DH Groups, Proposals, and Traffic Selectors

A CHILD SA rekey may negotiate algorithms/keys per policy configuration:

| Parameter | What to compare | Symptom on mismatch |
|---|---|---|
| ESP encryption/integrity | Algorithms and key lengths accepted by both sides | `NO_PROPOSAL_CHOSEN` or vendor equivalent |
| PFS/DH group | Diffie–Hellman requirement/group for rekey | Rekey fails even though initial SA came up |
| Traffic selectors | Local/remote CIDR/protocol/port selectors | `TS_UNACCEPTABLE` or CHILD SA covers another flow |
| IKE version/proposals | IKE control crypto/prf/dh | IKE SA rekey/reauth fails |
| Authentication/certificate | Peer ID, PSK/cert, validity/trust | `IKE_AUTH`/reauth fails, identity mismatch |
| Rekey overlap/safety window | New SA installed before old SA deleted | Brief packet blackhole |
| Soft/hard lifetime | Margin, jitter, byte thresholds | Hard expiry before replacement is ready |

**Never propose downgrading ciphers, disabling PFS, or switching to weaker auth** to fix an interruption; identify the exact mismatch from sending and receiving logs, then follow approved security policy.

### 7.1. “Initial Tunnel UP” Does Not Prove Rekey Profile Compatibility

Some setups/vendors behave differently between initial negotiation and rekey, such as requiring a separate DH exchange, rekey-specific proposals, selector narrowing, or interop bugs. Thus a VPN coming up cleanly at first and failing **only at SA intervals** is a clue to inspect the rekey profile, not an automatic conclusion.

## 8. Rekey Collision: Both Peers Start Rekeying Simultaneously

If both A and B initiate rekeying at the same time, you may see:

```text
A -> B: CREATE_CHILD_SA #1 (proposal newA)
B -> A: CREATE_CHILD_SA #2 (proposal newB) simultaneously
A/B: choose/install/delete SAs according to IKEv2 rules
```

Standards-compliant implementations handle simultaneous rekeys; **simultaneous rekeying is not automatically a bug**. However, bugs, policy mismatches, retries/packet loss, HA state, or delete sequencing can make the transition messy.

Required evidence:

1. Logs from both gateways on synchronized clocks.
2. Message IDs/exchanges, Child SA IDs, new inbound/outbound SPIs.
3. SA install times, delete times, ESP packet counters.
4. Timing of TCP loss before/after the collision.
5. Firmware/implementation versions and exact error messages.

Do not randomize soft lifetimes arbitrarily just to stagger peers; have the VPN owner confirm interoperability and plan changes.

## 9. Rekey vs. Reauthentication and Tunnel Teardown

**Rekey:** replaces key material for an SA using the supported rekey mechanism. **Reauthentication:** re-verifies peer identity, often creating a new IKE session per implementation workflow; IKEv2 has no single “reauth” exchange replacing full auth, so it may require establishing a new IKE SA.

Easily confused events:

- Clean renewal/rekey and old SA cleanup: usually non-disruptive.
- IKE SA reauthentication causing CHILD SAs to be deleted and recreated in some configs: can create a gap.
- Changed certificate/PSK/peer ID causing reauth failure: authentication bug, not simple ESP SA rekeying.
- DPD timeout deleting the tunnel after liveness loss: may happen near soft rekey yet stems from a different cause/chain.
- Manual restart/HA failover/administrative delete: should not be called “rekey” simply because fresh negotiations follow.

### 9.1. A DELETE Notice Alone Does Not Prove Packet Loss

A gateway can emit DELETE for an old SA after the replacement SA is already carrying traffic cleanly. Match the exact SA ID and SPI, and check new SA counter increments and app throughput; a DELETE line in logs alone does not prove an interruption.

## 10. How Do ESP SPIs Rotate on the Data Plane?

Suppose both sides have old/new CHILD SAs:

```text
Time        A outbound SPI      B inbound SPI installed     Traffic
10:00:00    old 0x11110001      old 0x11110001             PASS
10:49:58    old 0x11110001      old + new                  PASS
10:50:01    new 0x22220002      old + new 0x22220002       PASS
10:50:03    new 0x22220002      new 0x22220002             PASS
10:50:05    old SA deleted      old cleanup done           PASS
```

This is idealized and illustrates only one direction A→B. Direction B→A has independent B outbound and A inbound SPIs.

If instead this happens:

```text
10:50:01 A begins encrypting with new SPI 0x22220002
10:50:01 B has no inbound SA matching 0x22220002
10:50:02 B log: invalid/unknown SPI or inbound decrypt drop
10:50:02 A application TCP retransmits begin
10:50:04 B installs inbound new SA; traffic resumes
```

This sequence **supports the hypothesis that SA transition dropped the data plane**, provided timestamps and packet/counter evidence are reliable. However, “unknown SPI” can also arise from delayed/stale packets, another HA peer, NAT/path misdirection, or unexpected traffic; match **peer, outer IP, inner traffic, and time**.

## 11. Replay Window, Sequence Numbers, and Non-Auth Drops

ESP uses sequence numbers and can enforce anti-replay per SA. Upon rekeying, the new SA has its own counters/sequence tracking. If B reports `replay check failed` or `sequence out of window` during high throughput, it may stem from reordering, path asymmetry, unsynced HA state, packet duplication, or lifetime/rekey issues.

**Never disable anti-replay** to improve symptoms: it is a security control. Inspect per-SA counters, packet ordering/captures, load balancing/HA, and vendor guidance, then involve the security owner.

### 11.1. Comparing Identical Counter Names Across Two Vendors

- “Encrypt packets” on A does not necessarily equal “decrypt packets” on B second-by-second due to sampling, drops, keepalives, inner/outer traffic, and log intervals.
- “Replay dropped” can include stale post-rekey packets or out-of-window reordered packets.
- “Invalid SPI” may mean the peer sent an SPI without matching inbound state, not necessarily a crypto mismatch.
- Some counters reset on rekey, so take **deltas** per SA/SPI rather than comparing old cumulative totals against a newly created SA.

## 12. DPD and Keepalives: Cause or Effect?

DPD (*Dead Peer Detection*) or IKEv2 liveness checks detect an unresponsive peer. NAT-T keepalives maintain NAT mappings. Events can relate without being the same thing:

```text
10:50:00  rekey starts
10:50:02  IKE packets retransmitted
10:50:06  liveness probe unanswered
10:50:18  peer declared dead / SA deleted
10:50:20  fresh IKE SA negotiated
10:50:25  traffic resumes
```

This is insufficient to conclude `rekey caused DPD timeout`: around the same time, an ISP might drop UDP/4500, a NAT mapping might expire, CPU might spike, failover might shift NAT public IP, or a peer might restart. Capture outer packets on both sides and check firewall/NAT logs and event timelines to see what came first.

### 12.1. Avoid Confusing DPD with Traffic Health

IKE liveness may still answer while the ESP data plane fails due to selectors/routes/ACLs. Conversely, IKE probes may lag under CPU load or partial loss while applications keep talking over an existing CHILD SA. Never infer “DPD OK = VPN data OK” or “DPD fail = app definitely down right now” without measuring the flow.

## 13. NAT Traversal, UDP/500, UDP/4500, and ESP

In IPsec NAT-T, ESP is typically encapsulated in UDP/4500 when NAT is detected and negotiation supports it. IKE can begin on UDP/500 and float to UDP/4500. Not every IPsec path uses UDP/4500: some use native ESP (IP protocol 50) on non-NAT paths; implementations can also force NAT-T by configuration.

| Traffic type | Characteristics | What to distinguish |
|---|---|---|
| Initial IKE | Usually UDP/500 | Are replies coming from the exact peer? |
| IKE/NAT-T | Usually UDP/4500 | Mapping/port translation, SPI/message timing |
| Native ESP | IP protocol **50** | Not TCP/UDP port 50 |
| ESP-in-UDP | UDP/4500 encapsulation | Outer UDP counters mix control and data |
| NAT keepalive | Very small packets per implementation | Does not prove app bytes are passing |
| Inner TCP/ICMP | Runs **inside** IPsec | Invisible directly on Internet captures while encrypted |

If NAT/firewalls permit UDP/500 yet block UDP/4500, IKE negotiation starts and fails when floating ports. If the peer public IP/port changes due to CGNAT/ISP failover, the receiver may stop accepting data plane packets. Check outer 5-tuples, NAT mapping timeouts, stateful rules, and timestamps.

**Avoid opening the firewall from the entire Internet to the VPN gateway.** If blocked, network/security owners should scope rules to exact peer addresses, UDP/500/4500, and protocol 50 where architecture requires, with logging and rollback.

## 14. Capturing IKE/ESP on the Outer Interface: What Can You See?

Packet capture on a VPN gateway's WAN interface shows **where packets left/arrived**, outer IP:port, IKE exchange types, timestamps, and sometimes ESP SPI/sequence; it cannot show plaintext HTTP or key material from ESP. After initialization, many IKEv2 payloads are encrypted, so passive capture cannot read exact PFS proposals.

```bash
# Example on an authorized Linux gateway.
# Replace ens5 and public peer IP per real system.
sudo tcpdump -ni ens5 -tttt -s 160 -c 100 \
  'host 203.0.113.20 and (udp port 500 or udp port 4500 or ip proto 50)'
```

Understand:

- `ip proto 50` is ESP **IP protocol 50**, not TCP/UDP port 50. The example assumes an IPv4 outer path.
- NAT-T encapsulates ESP in **UDP/4500**; capturing native ESP alone misses data.
- UDP/4500 also carries IKE and keepalives; byte increments do not automatically prove application data.
- Missing packets in capture can stem from filters, NICs, hardware offloading, cloud mirroring/sampling, or timing.
- On cloud managed gateways lacking direct capture access, use provider tunnel metrics/logs plus host/on-prem captures.
- Seeing an SPI in capture does not prove the receiver decrypted it; verify **inbound SA/SPI and counters** on the receiving side.

To verify a 2-second outage, measure an intentional app flow **simultaneously** with captures/counters. Never retain full payloads or peer identifiers without approval.

## 15. Building One Shared Timeline Across Both Gateways

A useful chronology has at least four columns: UTC time, A control/data, B control/data, and app. Example:

```text
UTC             Gateway A             Gateway B             Application
03:49:55.000Z   Old SA healthy        Old SA healthy        HTTPS 200
03:49:58.100Z   Rekey initiated       Request received      HTTPS 200
03:49:59.000Z   New outbound SPI      New inbound ready     HTTPS 200
03:50:00.000Z   Old SA delete         Cleanup old SA        HTTPS 200
03:50:11.000Z   ESP still moving      ESP still moving      HTTPS timeout
```

In this example, the app timed out **11 seconds after rekey**, so investigate BGP/routes, DNS, proxy/app, and intermediate events; proximity alone does not prove rekeying broke the data plane.

### 15.1. Milestones Not to Skip

1. App request start, actual destination IP, TCP SYN/retransmits, response or timeout.
2. Old IKE/CHILD SA IDs, SPIs, install, soft/hard lifetimes, and byte counters.
3. Rekey start, retries/notifies, proposals accepted/rejected, completion.
4. New inbound/outbound SA install times and SPIs per direction.
5. Time outbound SPI switched and inbound decrypt counters started rising.
6. Old SA deletion/hard expiry.
7. BGP peer down/up, route table/next-hop, and tunnel failover changes.
8. DPD/retransmits, NAT mappings, firewall/ISP/HA events.
9. Device clocks/log timezones, NTP offsets, and log ingestion delay.

### 15.2. Clock Skew and Ingestion Delay

```text
A device timestamp: 2026-12-08 10:49:58 +07:00
B device timestamp: 2026-12-08 03:50:01 Z
B clock offset:      +3 s vs true UTC (measured)
Cloud ingestion:     event occurred 03:49:58Z, arrived 03:50:20Z
```

Normalize timestamps to UTC, **never substituting `ingestion_time` for `event_time`**. If B's clock runs 3 seconds fast and logs have 1-second resolution, two events in the “same minute” do not establish ordering. Correlate SA IDs, message IDs, packet sequences, and counter deltas. Never adjust gateway clocks mid-incident in production.

## 16. Building a Causal Chain, Not Just Finding Two Nearby Logs

The hypothesis that rekey caused the outage can be tested along the chain:

```text
Rekey requested
    |
    v
Proposal/peer response failed or lost
    |
    v
Old SA reaches hard expiry; no replacement inbound/outbound usable
    |
    v
ESP encrypt/decrypt counters stop or unknown SPI drops appear
    |
    v
Inner TCP SYN/ACK lost and retransmits begin
    |
    v
BGP/route or application health deteriorates
```

Measure each link. If the old SA carried traffic cleanly across rekeying, or a BGP route shifted **before** IKE retransmits, the causal picture changes. Split statements into: **observation** (“A sent `CREATE_CHILD_SA`”), **hypothesis** (“B did not ACK”), and **verified conclusion** (“new SPI missing inbound on B with matching packet drops in window”).

## 17. strongSwan: Collecting SA Status with Read-Only Commands

On Linux running strongSwan/charon with VICI access authorized:

```bash
# Tool/service names depend on version and installation.
sudo swanctl --list-sas
sudo swanctl --list-conns

# Illustrative only when the service is actually named strongswan:
sudo journalctl -u strongswan --since '2026-12-08 10:40:00' \
  --until '2026-12-08 11:00:00' --no-pager
```

Some installations use unit names such as `charon-systemd` or `strongswan-starter`; `Unit not found` is a service-naming limit, not proof VPN is down. `Permission denied` can reflect socket/RBAC rules. Never run `swanctl --initiate`, `--terminate`, `--rekey`, or restart the daemon during read-only inspection.

| Observed field | Question |
|---|---|
| IKE SA ID, peer endpoint/identity | Right tunnel and active peer? |
| CHILD SA ID and state | Which SA carries the inner flow? |
| Inbound/outbound SPI | Matched A outbound ↔ B inbound? |
| Selectors/algorithms | Flow/negotiation match policy? |
| Install/rekey/expiry | New SA ready before old hard expiry? |
| Byte/packet counters | Did data cross the new SA when app failed? |
| Retries/notify | Negotiation failure or routine scheduled rekey? |

**Security:** Do not post raw CLI outputs, CA/cert metadata, or peer IDs publicly. Retain only filtered, redacted verification data.

## 18. Linux XFRM: State, Policy, and Routing Are Not One Thing

Linux IPsec can use kernel XFRM, SPD policies, VTI/XFRM interfaces, and routing. Observational commands:

```bash
# Count states; does not print keying material
sudo ip xfrm state count

# XFRM policies/traffic selectors can be sensitive
sudo ip xfrm policy

# Route lookup is one layer, does not prove XFRM SPD match
ip route get 10.40.8.15 from 10.10.4.20

# Interface inventory/counters, if xfrm0/vti0 exists
ip -d link show
ip -s link show
```

**WARNING:** `ip xfrm state` or `ip -s xfrm state` can **display algorithm keys/secret key material** depending on implementation/privileges. Never dump or share verbatim output. When per-SPI state is needed, the device owner must extract and redact fields at the source per security runbook.

- For **route-based VPNs**, inner routes may enter XFRM/VTI interfaces; compare routes, interfaces, XFRM SA/policies, and marks/`if_id` if used.
- For **policy-based VPNs**, regular routing can still run through the kernel while SPD/traffic selectors pick packets to protect; `ip route get` PASSING does not prove encryption.
- Cloud-managed and on-prem ends may use different modes; match effective selectors and route domains.

## 19. Correlating Outer VPN with Inner TCP Packets

```bash
# Outer: IKE/ESP for peer; capture only 80 packets.
sudo tcpdump -ni ens5 -tttt -s 160 -c 80 \
  'host 203.0.113.20 and (udp port 500 or udp port 4500 or ip proto 50)'

# Inner: only if xfrm0 actually exists and is authorized.
sudo tcpdump -ni xfrm0 -tttt -s 160 -c 80 \
  'host 10.40.8.15 and tcp port 443'
```

This is a sample; some policy-based tunnels **lack `xfrm0`**, and where inner flows appear depends on netns/hardware offload. Record the real interface/path, BPF filter, packet drop count, and clock source.

A controlled test checks: did client emit inner SYN? Did route/SPD match? Did A outbound encrypt counter rise? Did outer ESP/UDP 4500 leave A and reach B? Did B inbound decrypt rise? Did inner SYN reach backend? Did B send SYN-ACK and encrypt the reply? Did A decrypt the reply? Only after TCP establishes should you test TLS/HTTP.

## 20. Reading Counters by Delta of the Exact SA/SPI

```text
Before rekey:
  A old SPI encrypted=500000 packets
  B old SPI decrypted=499998 packets

After rekey:
  A new SPI encrypted=9100 packets
  B matching inbound SPI decrypted=0 packets
```

This pattern suggests data-plane loss at B or on the path to B, **not immediately proving** B received no outer packets. Collect B captures/unknown-SPI/replay errors and verify the right peer/HA node.

Counter pitfalls:

- Counters reset to 0 on a new SA; never compare old cumulative totals against a newly created SA.
- Dashboards aggregate multiple tunnels/SAs, masking one broken direction.
- Encrypted packets may be BGP/keepalives rather than HTTPS.
- UDP 4500 bytes include IKE and encapsulation overhead, not pure app bytes.
- Offloads, metric sampling, and log aggregation can hide multi-second gaps.
- TCP retransmissions follow packet loss and may appear seconds after the actual drop.

Always record **deltas per exact SPI, direction, and time window**, avoiding interpreting a brief rate dip as hard expiry without supporting events/packets.

## 21. IKE Notify/Rekey Failures: Know the SA and Message

Key notifications/logs to watch:

| Log/notify | Investigation direction | What you cannot assume yet |
|---|---|---|
| `NO_PROPOSAL_CHOSEN` | ESP/IKE algorithms, PFS/DH, proposals | Peer Internet is down |
| `INVALID_KE_PAYLOAD` | DH group/exchange behavior | Need to weaken security level |
| `TS_UNACCEPTABLE` | Local/remote selectors, CIDR/port | All traffic lacks routes |
| `AUTHENTICATION_FAILED` | Peer identity/PSK/cert/trust, reauthentication | That it is always CHILD SA rekey |
| `CHILD_SA_NOT_FOUND` | SA state race, rekey/delete sequencing | All traffic was lost |
| `TEMPORARY_FAILURE` | Peer contention/resources/retry policy | Cloud subnet route is wrong |
| Retransmission/timeout | Packet loss, NAT, peer CPU, firewall | Cryptographic proposal mismatch |
| Invalid SPI/replay drop | Inbound ESP state, HA, ordering | Definitely caused by anti-replay being on |
| Peer deleted SA | Rekey cleanup vs. teardown | Delete is always root cause |

Match message IDs, IKE/CHILD SA IDs, peer public endpoints, SPIs, timestamps, and vendor log semantics. One CHILD SA error in one tunnel does not explain HTTP 503 on a service using a different tunnel.

## 22. Reauthentication and Certificate Expiry on Longer Cycles

A tunnel may run for hours on existing SAs, yet when forced to **reauthenticate**, an expired certificate, changed CA chain, mismatched peer identity, or unsynced secret/cert rotation surfaces.

```text
Old IKE+CHILD SA: alive and serving app
New IKE authentication: fails (certificate/peer ID)
Old SA: later deleted or expires
ESP: no usable replacement
App: begins timeout after old SA no longer valid
```

Confirm whether the event is **reauthentication** or **CHILD SA rekey**. Check certificate validity windows/peer identity, `IKE_AUTH` logs, old SA lifetime, and when data plane dropped. Never rotate PSKs/certs hastily or disable verification just because logs say “rekey failed”.

## 23. IKE Fragmentation, MTU, and Message Retransmits

Some IKE exchanges (large cert chains, many proposals/selectors) exceed path MTU; IKEv2 fragmentation and IP fragmentation behavior depend on endpoint/vendor. Firewalls/ISPs may drop UDP fragments/ICMP PTB. Watch for:

- IKE message IDs retransmitted repeatedly at a similar packet size.
- Outer UDP/500/4500 packet sizes, fragmentation flags, and response paths.
- IKE fragmentation negotiation support and packet reassembly.
- NAT device session logs and vendor rate limits.
- IKE succeeding when responses are small yet failing with large certs/proposals.
- PMTUD/ICMPv4 Fragmentation Needed or IPv6 Packet Too Big if present.

**Do not** change DH/ciphers to shrink packets, disable fragmentation, adjust MTU, or widen firewalls without size-dependent evidence. Also do not conflate an **inner TCP data** PMTU black hole with an IKE control-plane failure; they can occur independently.

## 24. Cloud Managed VPNs: Which Log Sources Correspond?

One end of the VPN may be AWS Site-to-Site VPN, Azure VPN Gateway, or Google Cloud VPN/HA VPN without shell/capture access inside the gateway.

| Environment | Data to cross-check | Notes |
|---|---|---|
| AWS Site-to-Site VPN | Tunnel state/logs if enabled, tunnel data in/out, IKE/Phase events, route/TGW/BGP state, CloudWatch metrics | One connection often has multiple tunnels and metric aggregation |
| Azure VPN Gateway | Connection/tunnel diagnostic logs, IKE events, metrics, BGP peers/routes, gateway SKU/revision | Log categories and APIs vary by service |
| GCP Cloud VPN/HA VPN | VPN tunnel state/logs, Cloud Router BGP status/learned routes, byte metrics, VPC routes/firewalls | BGP UP does not prove app-flow decryption |
| On-prem firewall/router | IKE/CHILD SA logs, NAT/DPD, per-SPI ESP counters, HA/failover, ACL drops | Never export private keys |
| Linux strongSwan | `swanctl --list-sas`, charon journal, XFRM policy/route, bounded capture | Service names and privileges vary |
| Monitoring systems | App SLOs, per-tunnel loss, route changes, alerts, logging delay | Aggregation can mask multi-second outages |

Before reading, verify exact **cloud account/project/subscription, region, VPN connection ID, tunnel endpoint IP, and time window**. If diagnostic logs were disabled during the incident, record `not available` rather than claiming no rekey errors occurred. Enabling long-lived diagnostics/packet mirroring may incur cost or capture sensitive data and requires an owner.

## 25. BGP Flaps and Route Withdrawals Near Rekeying

In route-based VPNs/hybrid topologies, BGP keepalives can run **inside** the IPsec tunnel. When the CHILD SA stops decrypting, BGP misses keepalives, the hold timer expires, peers drop, and routes are withdrawn; the outage can outlast the IPsec gap.

The reverse causal direction is also possible:

- BGP/route policy changes first, steering app traffic onto another tunnel.
- HA/ISP failover alters the outer path, triggering both BGP and IKE retries.
- CPU/resource pressure slows both IKE and BGP processing on the router.
- Rekey succeeds with healthy old/new ESP counters, yet routes withdraw due to an independent BGP fault.
- BGP session stays Established while an application prefix is filtered or gets a bad next hop.

### 25.1. Testing Both Hypotheses

```text
H1: rekey failure -> ESP stops -> BGP down -> routes disappear
Predictions:
  CHILD SA failure/hard expiry before ESP decrypt stops
  ESP packet loss before BGP hold timer expiry
  App traffic/route missing after the ESP loss

H2: route/BGP change -> app outage; rekey incidental
Predictions:
  BGP/route transition before app failure
  ESP SAs carry other traffic successfully through rekey
  App destination route now selects a different tunnel/next hop
```

Record BGP state, last-up/down, accepted/advertised prefixes, and effective routes with timestamps. `BGP Established` alone does not prove the target prefix works.

## 26. Dual HA/ECMP Tunnels: Pick the Right Measurement Point

Many VPN connections have **tunnel 1 and tunnel 2**, each owning separate IKE SAs, CHILD SAs, SPIs, peer public IPs, counters, and lifetimes:

- Tunnel 2 fails rekey while the app uses tunnel 1: does not necessarily affect the app.
- Tunnel 1 fails rekey and routing shifts to tunnel 2: app may see only brief packet loss.
- Return direction takes a different tunnel due to ECMP/asymmetry; a stateful hop may drop it.
- Active/standby failover and stale inbound SA state can generate unknown SPIs.
- Total cloud VPN bytes rise on tunnel 2 while tunnel 1 decrypt reads 0.
- App DNS/proxy selects an endpoint in another routing domain, bypassing the inspected tunnel altogether.

Therefore every event must record **tunnel ID, outside peer IP:port, inside/tunnel interface, BGP neighbor, route preference, SA IDs/SPIs**, and flow IP:port. Never substitute global dashboards for per-tunnel evidence.

## 27. CHILD SA Selectors and Route/SPD After Rekey

An `installed` CHILD SA may **not protect the app flow**:

```text
App flow:            10.10.4.20 -> 10.40.8.15:443
Expected selectors:  local 10.10.0.0/16, remote 10.40.0.0/16
Actual new CHILD SA: local 10.10.0.0/16, remote 10.41.0.0/16
```

In policy-based tunnels, selectors are decisive; in route-based tunnels, some environments use broad selectors while routes/XFRM interfaces decide. Verify all four layers:

1. Route lookup for inner source/destination.
2. SPD/XFRM policy/mark/`if_id`, tunnel interface, or firewall rules.
3. CHILD SA actual selectors, installation, SPI/counters.
4. Peer inbound SA + cloud subnet/firewall routing after decryption and return route.

If you see `TS_UNACCEPTABLE` or unexpected selector narrowing, check negotiation logs and approved policy on both sides; never open selectors to `0.0.0.0/0` to “let everything pass”.

## 28. Effect of TCP Retries and Application Timeouts

A 1–2 second ESP loss may not show on HTTP dashboards if TCP retransmissions and proxy retries mask it; conversely, a 3-second connect timeout is quickly impacted. Separate these clocks:

| Clock/timer | Function | Timeline significance |
|---|---|---|
| IKE rekey soft timer | Starts new SA negotiation | Does not cut traffic by itself |
| IKE/CHILD hard lifetime | Bounds SA validity | Without a replacement, traffic can drop |
| IKE retransmission timeout | Waits for peer negotiation replies | Can accumulate before hard expiry |
| DPD/liveness timer | Detects peer unresponsiveness | Distinct from TCP app health |
| BGP keepalive/hold | Maintains route adjacency | Route withdrawal lags behind loss |
| TCP RTO/retransmission | Recovers lost segments | App errors can trail network loss |
| HTTP connect/read timeout | Bounds requests | 503/504 can come from proxies |
| NAT mapping idle timer | Keeps outer UDP/session mapping alive | Expiry can break IKE/ESP path |

An application timeout at time $t$ can be the **delayed consequence** of ESP loss several seconds earlier. Event ordering must account for clock uncertainty and timers.

## 29. Symptom and Evidence Isolation Matrix

| Observation | Plausible hypothesis | Falsifying check |
|---|---|---|
| App drops 3–5 s hourly, SA hard expiry coincides | Rekey failed to finish before hard lifetime | Were new inbound/outbound SAs ready before expiry? |
| `CREATE_CHILD_SA` finishes and new SPI decrypt rises | Rekey healthy; fault is at another layer | Route/BGP/TCP/proxy during window |
| A encrypts new SPI, B logs unknown SPI | Inbound SA mismatch/race/HA | B SA install timestamp, outer capture, tunnel identity |
| Both peers initiate simultaneous rekey | Collision/interop issue | Message IDs, negotiated SAs, any drop in data counters? |
| IKE retransmits, UDP/4500 missing at B | NAT/firewall/ISP/path loss | Two-sided outer captures, mapping logs |
| Tunnel UP, BGP down | Data plane/route/BGP policy | Per-tunnel ESP counters, received BGP keepalives |
| Only one subnet/flow fails | SPD selector/route/ACL | Compare SA selectors, route for inner IP |
| Only large HTTPS payloads stall | MTU/fragmentation/proxy | PMTU, MSS, retransmits, app logs |
| `AUTHENTICATION_FAILED` on refresh | Reauth/cert trust/peer ID | Cert validity, `IKE_AUTH` sequence |
| Invalid SPI only after HA switchover | SA state sync/peer mapping | Active peer, inbound SPI, HA logs |
| DPD timeout follows app error | DPD is an effect of shared packet loss | Actual packet loss before DPD |
| Hourly rekey logs, random outages | Correlation insufficient | Multiple cycles with controls and zero failures |
| Tunnel 2 rekey fails, app on tunnel 1 healthy | Unrelated to flow | Selected route/tunnel per request |
| TCP established, TLS cert fails | VPN may be healthy, identity fault | SNI/SAN/CA, backend IP, TLS logs |

A matrix only guides the next measurement; never turn it into a root-cause conclusion without logs/captures at the corresponding boundary.

## 30. Evidence That Easily Causes False Conclusions

- “Tunnel UP” reflects only IKE/liveness, not app selectors/routes/ESP.
- “Rekey success” was only IKE SA success while CHILD SA was not installed.
- “SPI rotated” on A outbound lacked a matching inbound SA on B.
- “ESP bytes increased” came from another tunnel or BGP/keepalives, not the HTTP flow.
- “Ping failed” happened because ICMP was blocked while TCP/443 worked.
- “TCP/443 PASS” hid wrong TLS/SNI or HTTP Host through a proxy/LB.
- “Packet absent from capture” came from wrong interface/filter/time window/offload.
- “Cloud log had no rekey error” because logging was disabled or sampled.
- “Soft lifetime 3600s so rekey runs at minute 60” ignored jitter/byte thresholds.
- “Same minute” ignored gateway clock skew and log ingestion delay.
- “SA swap caused BGP down” when BGP flap/route switch actually happened first.
- “Unknown SPI = peer used wrong key” when it was stale packets/HA/path anomaly.

Lesson: always record **which check confirms**, **which check refutes**, and **time resolution**, avoiding “every rekey drops the network” without multi-cycle evidence.

## 31. Security Checks and Safety of Diagnostic Tests

A VPN incident can affect all on-prem ↔ cloud connectivity. Separate privileges:

| Measurement | Typical impact | Conditions |
|---|---|---|
| View current IKE/CHILD SA status | Read-only; metadata can be sensitive | RBAC/scope, redaction |
| View SA SPIs/lifetimes/counters on appliance | Read-only; some outputs expose key material | Extract only safe fields |
| View Cloud VPN/TGW/BGP logs | Read-only, may incur cost/retention limits | Exact tunnel/time/account |
| `tcpdump -c 80 -s 160` | Bounded capture, may contain metadata | Security approval if required |
| `curl --connect-timeout` health endpoint | Generates real request | Authorized endpoint, low rate |
| Enable high-level IKE debugging | Can spike CPU/logs and expose info | Change window and owner only |
| Force rekey/DPD reset/restart | **Alters live SA state** | Never run in read-only workflow |
| Change crypto/PFS/lifetimes/selectors | **Security and downtime risk** | Owner, change plan, rollback |
| Disable anti-replay, allow-all firewall | **Weakens security** | Never use as a quick fix |

A check that resets the entire VPN is no longer “gathering evidence”. If artificial rekey reproduction is needed, use an equivalent lab/staging setup or an owner-planned change; this lesson guides observation only.

## 32. Controlled Application Tests

From an authorized on-prem source knowing the cloud target:

```bash
# TCP probe cannot replace TLS/HTTP verification
nc -vz -w 5 10.40.8.15 443

# HTTPS using hostname to verify SNI/cert, bounded timeout
curl --verbose --connect-timeout 5 --max-time 15 \
  'https://api.private.example/health'

# If DNS picks another IP and testing a specific endpoint is authorized:
curl --resolve 'api.private.example:443:10.40.8.15' \
  --verbose --connect-timeout 5 --max-time 15 \
  'https://api.private.example/health'
```

These tests still send real traffic and must obey security controls; never bypass proxies/gateways or run `curl -k`. If the app uses an HTTP forward proxy, client-side `--resolve` may not force the origin IP because the proxy resolves separately. Record request ID, actual socket IP, TCP connect time, TLS outcome, HTTP status, and selected tunnel.

### 32.1. Control Comparisons

- Same app → same target before/after rekey on the same tunnel.
- Two different sources sharing the VPN yet using different selectors/routes.
- Same source and target on primary vs. standby tunnel (only when routing already selects it, without forcing failover).
- Compare an HTTPS flow against BGP keepalives on the same Child SA to separate app-only from tunnel-wide loss.
- Compare multiple rekey cycles with and without outages, across high and low traffic loads.

One failure across 10 rekeys does not prove rekeying is always the cause; you need frequency, exact timing, and a matching packet-loss mechanism.

## 33. When to Check DNS, Routing, NAT, and Firewalls Before IKE

If the client uses a hostname:

1. Does DNS return the right private IP/tunnel path or a public IP/proxy?
2. Does source routing/SPD pick the right tunnel?
3. Do traffic selectors include inner source/dest and return path?
4. Do cloud SG/NACL and on-prem firewalls permit the post-NAT source?
5. Did outer IKE peer addresses/ports change due to NAT/ISP during the window?
6. Was there a BGP route withdrawal or active tunnel switchover?
7. At the exact moment the app timed out, was SA rekey actually failing or succeeding cleanly?

If TCP establishes and returns HTTP 403 from the app, there is no basis to diagnose VPN packet loss. If DNS returns NXDOMAIN before TCP, IKE SA logs cannot explain why the resolver returned no name unless the resolver path itself traverses the failing tunnel with evidence.

**Separate two security layers:** IPsec ESP protects traffic inside the VPN tunnel, whereas **application-layer mTLS** authenticates client/server certificates within a separate TLS session. An mTLS `client certificate rejected`, SNI, or CA error after TCP succeeds over the VPN does not mean IKE/CHILD SA rekeying failed; inspect TLS handshake/proxy logs for that request and keep certificate verification intact.

## 34. How to Reason About “Correlation Is Not Causation”

A sound causal argument needs three kinds of evidence:

1. **Temporal precedence:** the rekey problem began **before** packet/application loss, after accounting for clock offsets and delays.
2. **Mechanistic link:** SA/ESP SPIs/counters/rekey failure explain **why packets were dropped**, not merely sharing a timestamp.
3. **Comparative evidence:** healthy rekey cycles lose no packets, or tunnels/subnets not rekeying are unaffected; no better competing route/ISP/HA event exists.

A cautious conclusion when B's logs are missing:

> “CHILD SA rekey at gateway A showed retransmits coinciding with the app TCP timeout window. We lack peer B logs/counters to confirm new inbound SPI installation and ESP drop points; therefore only temporal correlation exists, insufficient to conclude rekeying is root cause. Ask owner to collect B SA install/ESP counters and outer packet paths during the next authorized cycle.”

Never use tests that weaken security policy to compensate for missing evidence.

## 35. 16-Step Incident Isolation Workflow

1. **Lock a failing flow:** inner source/dest IP:port, protocol, app/request ID, and timestamp.
2. **Verify topology:** IKE version, VPN peer public endpoints, NAT, policy-based/route-based, cloud/on-prem, tunnel count.
3. **Select exact tunnel:** source route, BGP neighbor, primary/secondary/ECMP, tunnel IDs.
4. **Normalize time:** UTC, NTP offsets, timestamp precision, cloud ingestion delay.
5. **Record SA baseline:** IKE/CHILD SA IDs, old SPIs, selectors, byte/time lifetimes.
6. **Record rekey events:** initiate, `CREATE_CHILD_SA`/Quick Mode, retries, notifies, success/failure.
7. **Record new SAs:** inbound/outbound SPI install times and old SA delete/hard expiry times.
8. **Track counter deltas:** A encrypt vs. B decrypt and vice versa, exact SPI/tunnel.
9. **Inspect outer packets:** UDP 500/4500/ESP and outer source/dest public IP/port, NAT mapping.
10. **Isolate inner flow:** source TCP SYN, destination receive/reply, and app logs.
11. **Verify route/SPD:** traffic selectors, route-based interfaces, NAT, and return route.
12. **Verify DPD/HA:** liveness, peer reboots, failover, old/new state sync.
13. **Verify BGP:** session holds/resets and exact accepted/selected prefixes pre/post rekey.
14. **Verify firewall/MTU:** UDP/IP protocol permits, NAT-T, anti-replay, size-dependent drops.
15. **Write falsifiable hypotheses:** separate soft rekey from hard expiry, temporal coincidence, and alternative causes.
16. **Hand off to change owner:** if policy/rekey lifetime/crypto adjustments are needed, secure approval, rollback, and multi-cycle post-verification of app health and security.

Never force a device to rekey to “see if it reproduces” during read-only diagnosis, as that disrupts traffic and alters evidence before verification.

## 36. Dual-Tunnel Evidence Template

```text
Request:
  10.10.4.20:51872 -> api.private.example -> 10.40.8.15:443
  2026-12-08T03:50:02Z app TCP timeout
Tunnel 1:
  outer peer 198.51.100.10 -> 203.0.113.20
  IKE version IKEv2; IKE SA id; CHILD SA id
  old outbound/inbound ESP SPI and counters
  new outbound/inbound ESP SPI and install times
  rekey start/completion/retries/notify
  old SA deletion and effective hard expiry
  A encrypted delta, B matching decrypted delta
Tunnel 2:
  distinct outer endpoints, SA ids, BGP neighbor, status
  confirm application flow did or did not use tunnel 2
Time:
  UTC source offset and cloud event-time vs ingestion-time
Route/security:
  source route/SPD, return route, selectors, SG/NACL/NAT/DPD
Data plane:
  A/B outer ESP and inner TCP evidence
Alternative events:
  BGP flap, HA, ISP packet loss, firewall/NAT session expiration
Assessment:
  observation, hypothesis, falsifier, remaining uncertainty
```

This form prevents mixing up IKE SAs, CHILD SAs, tunnel 1/2, or mistaking “encrypted bytes rose” for “the app's exact packets were decrypted at the target”.

## 37. Confidence Levels When Reporting

| Level | Sufficient to state | Example |
|---|---|---|
| **Single observation** | Individual log timestamp or counter | `A began CHILD SA rekey 03:50Z` |
| **Temporal correlation** | App fails near rekey, timing aligns | Missing peer B SPI/decrypt evidence |
| **Strong hypothesis** | Multiple independent probes fit the same mechanism | A new SPI rises, B inbound unknown SPI, TCP loss aligns |
| **Verified root cause** | Timeline + packet/drop chain + alternatives eliminated + post-fix check | Approved fix resolves exact SA transition across multiple cycles |
| **Unverified** | Missing logs/permissions/time resolution | No B logs or packet traces |

Never label it “root cause confirmed” without observing **the hop where packets dropped** or while another route/BGP/failover event explains it better.

## 38. Safe Remediation Principles Once Evidence Exists

These directions must be evaluated by the **owner** post-investigation, not executed immediately:

- **Proposal/PFS mismatch:** align approved crypto profiles between peers; never downgrade encryption/disable PFS to bring a tunnel up temporarily.
- **Hard expiry before new SA:** check rekey margin, retransmissions/fragmentation/peer load, vendor interop; adjust lifetimes via change plan.
- **Simultaneous rekey interop bug:** vendor firmware/support, jitter settings, rekey initiator strategy per design; never randomize blindly.
- **Unknown SPI from HA:** fix SA replication/active-standby sync and peer routing per vendor; never disable anti-replay.
- **NAT-T outer path drop:** exact peer/port firewall/NAT policy and mapping/keepalive timers per owner; avoid allow-all.
- **Selector/route mismatch:** fix approved CIDRs/routes and Child SA policies; verify least privilege.
- **DPD/BGP timers:** tune to path quality and SLA, not merely raising timeouts to “hide” real disconnects.
- **IKE auth/certificate:** check trust chain, peer identity, validity, planned rotation; never skip certificate checks.
- **PMTU/fragmentation:** measure MSS/MTU/ICMP PTB, then adjust narrowly with testing rather than editing all tunnels.
- **App-only failures:** once ESP/TCP are stable, hand off to TLS/HTTP/proxy/app owners.

Post-verification must measure **both directions, both HA tunnels if applicable, multiple SA cycles**, and security constraints; a single passing `ping` right after the fix is insufficient.

## 39. Data Checklist Before Solving Case Studies

Before each case:

- Lock **IKE version** and whether **IKE SA or CHILD SA** actually rekeyed.
- Identify outer peer public IP:port, NAT-T vs. native ESP, active/standby tunnel.
- Normalize event times and clock skew; preserve log `event_time`.
- Record A outbound and B inbound SPIs **in matching direction**.
- Check old/new overlap and hard expiry times.
- Measure decrypt drops/invalid SPI/counters alongside inner TCP.
- Inspect BGP/route/NAT/firewall/HA/DPD alternative events in the same window.
- Never alter security settings to “reproduce” without change authority.
- Structure notes as **observation → hypothesis → falsifying check → bounded conclusion**.

The following cases use hypothetical names/addresses and require no read access beyond assigned systems.

## 40. Practice Case A — Rekey Succeeded, Yet HTTP Timed Out Later

**Data:** 03:49:58Z gateway A starts CHILD SA rekey; 03:50:00Z both peers install new inbound/outbound SPIs. New ESP decrypt counters rise continuously; app HTTPS times out at 03:50:11Z; BGP route changed next hop at 03:50:10Z.

**Assessment:** Rekey has evidence of working cleanly. The failure is near rekey in time, yet the **route change** is a more direct alternative cause.

**Check:** Match app destination prefix and effective route before/after 03:50:10Z, selected tunnel, and inner TCP/proxy logs. Do not change crypto lifetimes over a nearby timeout.

## 41. Practice Case B — Hard Expiry Before New SA Became Usable

**Data:**

```text
03:49:55 Old CHILD SA soft rekey begins
03:49:56 CREATE_CHILD_SA retransmit #1
03:50:00 CREATE_CHILD_SA retransmit #2
03:50:04 Old SA hard expiration
03:50:04 A ESP encrypted delta -> 0; app TCP retransmits
03:50:09 New SA installed; app traffic resumes
```

**Strong hypothesis:** Negotiation failed to complete before hard lifetime, creating a gap. Still verify whether B received/rejected IKE messages or the outer path dropped them, plus B inbound SA/ESP counters in the same window. **Do not raise hard lifetime** to mask the cause.

## 42. Practice Case C — A Switched Outbound SPI Before B Had Inbound SPI

**Data:** A switches to SPI `0x1122aa44` at 03:50:01Z; B logs unknown SPI/drops for the same outer peer at 03:50:01–03:50:04Z; A TCP SYNs retransmit, and B's new inbound SA appears at 03:50:05Z.

**Conditional conclusion:** Data supports an SA installation gap/data-plane mismatch during rekey. Confirm B is the **right HA peer/tunnel**, packet counts/outer IPs match, and clock skew is corrected. Never call a single stray unknown SPI packet a tunnel-wide outage.

## 43. Practice Case D — Both Peers Simultaneously Rekey Without Packet Loss

**Data:** Both A and B send `CREATE_CHILD_SA` simultaneously. Logs show two exchanges, converged final inbound/outbound SAs, old/new overlap, and uninterrupted HTTP 200s.

**Analysis:** Simultaneous rekeying can be handled by the protocol/implementation; **it is not an error merely because two proposals occurred**. Record SA IDs and packet counters to confirm zero data-plane gap. Leave rekey timers untouched if the system works cleanly.

## 44. Practice Case E — PFS/DH Mismatch Appears Only at CHILD SA Rekey

**Data:** Initial tunnel comes up and passes traffic. At rekey, gateway A logs `NO_PROPOSAL_CHOSEN` or mismatched DH/PFS group; new CHILD SA does not install; old SA later hard-expires.

**Check:** Read effective approved proposals and PFS/DH groups on both sides, notifies/SA IDs, IKE version, and old/new lifetimes. Separate policy mismatch from outer packet loss. **Do not disable PFS or downgrade ciphers** to test in production.

## 45. Practice Case F — Selectors Changed While IKE/CHILD SA Still Reports Installed

**Data:** After rekey, CHILD SA remote selector is `10.41.0.0/16` instead of service target `10.40.8.15`. SA status is READY; BGP or UDP keepalives may keep incrementing counters.

**Analysis:** CHILD SA existence **does not guarantee protection of the application flow**. Compare exact selectors, SPD/XFRM policy, and source/destination routes, then check whether packets are encrypted or routed elsewhere.

## 46. Practice Case G — NAT-T Mapping Expired Coinciding with Rekey

**Data:** Before rekey, outer peer A was NATed `198.51.100.10:4500` toward B. After an idle period, NAT changes the source port; A retransmits `CREATE_CHILD_SA`, and B's logs/captures reply to the old mapping.

**Hypothesis:** NAT state/UDP 4500 mapping affected the IKE or ESP path; rekey only surfaced the symptom. Collect NAT/firewall session events, captures on both sides, and keepalive schedules; never open all UDP ports to test.

## 47. Practice Case H — DPD Timeout Started Before the Rekey Cycle

**Data:** 03:49:40Z gateway B loses outer IKE responses, 03:49:50Z DPD retries, 03:49:55Z BGP down, 03:50:00Z A rekey fails.

**Analysis:** The packet path already failed **before** rekeying. An ISP/NAT/HA outage breaking both DPD and rekey fits far better than “rekey caused DPD”. Inspect outer captures/counters prior to 03:49:40Z.

## 48. Practice Case I — Tunnel 2 Rekey Failed, App Still Uses Tunnel 1

**Data:** Summary cloud dashboard alerts “rekey failed”. Detailed inspection shows tunnel 2 (standby) hit `NO_PROPOSAL_CHOSEN`; routing to the app uses tunnel 1, where encrypt/decrypt and HTTPS 200 run uninterrupted.

**Analysis:** A real rekey fault exists on **tunnel 2**, yet there is no evidence it caused an app outage on tunnel 1. Report exact scope accurately, while scheduling a fix for the standby tunnel to preserve HA.

## 49. Practice Case J — BGP Lost Route After ESP Stopped Decrypting

**Data:** B new inbound decrypt stops at 03:50:02Z; BGP keepalives on the tunnel are missed starting 03:50:03Z; BGP hold timer expires at 03:50:20Z and API routes withdraw.

**Analysis:** Sequence supports ESP loss → BGP down → route outage, yet confirm peer A's new outbound SPI and matching child selectors first rather than relying only on BGP timestamps. If an admin reset BGP before 03:50:02Z, causality could be reversed.

## 50. Practice Case K — HA Switchover Carried Stale SA State

**Data:** Active VPN gateway A1 fails over to A2 at 03:49:59Z, near soft rekey. A2 sends a new SPI, cloud peer logs `unknown SPI`; HA logs note SA state synchronization was incomplete.

**Hypothesis:** HA replication/active peer transition created the data-plane gap. Rekey was merely a nearby event, not automatically root cause. Compare HA device IDs, peer IP, inbound state, timestamps, and active/standby counters.

## 51. Practice Case L — Anti-Replay Drops Rise When Traffic Splits Across Paths

**Data:** New CHILD SA installed cleanly and crypto proposals were accepted; B reports replay-window drops when high-throughput traffic reorders across multiple paths.

**Analysis:** Can be reordering/ECMP/HA/out-of-window packets, not simply key mismatch. Inspect sequence/counter deltas, session paths, ESP SPIs, and capture ordering. **Never disable anti-replay** to get a PASS.

## 52. Practice Case M — Reauthentication Certificate Expiry

**Data:** Tunnel ran fine for hours. A fresh IKE authentication reports certificate expired/peer ID mismatch; old CHILD SA works briefly until expiry, then the app times out.

**Analysis:** This is a **reauthentication/trust** fault, distinct from CHILD SA soft rekey. Inspect validity windows, PKI rotation, `IKE_AUTH`, and old SA removal timeline; escalate to PKI/VPN owner securely rather than disabling cert checks.

## 53. Practice Case N — Large IKE Packets Lost to Fragmentation

**Data:** During large certificate/proposal exchanges, fragmented IKE UDP/4500 packets are dropped by a firewall/ISP, causing `CREATE_CHILD_SA` or reauth retransmits. Small app traffic initially works until hard expiry hits.

**Check:** Outer packet sizes, IP fragments/ICMP PTB, IKE fragmentation support, two-sided captures, and counters/timing. Do not lower MTU, change crypto, or disable inspection without size-dependent evidence.

## 54. Practice Case O — TLS Fails After Rekey While TCP Over VPN Stays Healthy

**Data:** New inbound/outbound SAs installed, decrypt counters rise, and TCP 3-way handshake to the right API succeeds; `curl` then reports certificate hostname mismatch.

**Analysis:** Likely wrong DNS/private endpoint/LB virtual host/SNI, not ESP packet loss. Keep the hostname in tests, read certificate SANs and proxy/app logs. Never run `curl --insecure` to “fix the network”.

## 55. Practice Case P — Only Large Requests Stall Around Key Rotation

**Data:** Small health GETs continuously return HTTP 200, while 20 MiB uploads stall as the tunnel rotates ESP SAs and an ISP path has low MTU; captures show TCP retransmits and ICMP PTB missing at sender.

**Competing hypotheses:** PMTU black hole/UDP encapsulation overhead, inspection/NAT buffers, app proxy body limits, or resource pressure during rekey. Compare MSS, packet lengths, fragments/PTB, ESP counters, and app logs. Do not blame all large-traffic failures on rekey crypto mismatch when small traffic still passes.

## 56. Self-Practice Exercises with Answers

### Exercise 1 — How Does IKE SA Differ from CHILD SA?

**Answer:** IKE SA protects IKE control exchanges; CHILD SA is negotiated to protect IPsec data traffic. IKE SA rekeying and CHILD SA rekeying have distinct schedules/lifetimes; one succeeding does not guarantee the other is usable for app flows.

### Exercise 2 — Does Soft Lifetime Automatically Cut TCP Sessions?

**Answer:** Not by default. Soft lifetime usually triggers negotiation of a new SA before hard expiry; with proper overlap and installation, TCP sockets continue uninterrupted. You need SPIs/counters/packets to prove an outage.

### Exercise 3 — How Do Hard Lifetime and Traffic Gaps Relate?

**Answer:** If the old SA expires before the new SA is usable, matching traffic can drop; still verify SA expiry, new install, ESP packet loss, and app retransmits in the same window rather than looking only at a 3600 s setting.

### Exercise 4 — Is IKEv2 `CREATE_CHILD_SA` Always a Data Rekey?

**Answer:** No. This exchange can create/rekey a CHILD SA or rekey an IKE SA depending on message/notify context. Identify SA IDs, SPIs, and log semantics.

### Exercise 5 — What Concept Corresponds to IKEv1 Quick Mode?

**Answer:** Typically Phase 2/IPsec SA negotiation in IKEv1. Do not force Phase 1/2 labels onto all IKEv2 logs.

### Exercise 6 — Why Need A's Inbound SPI Not Match A's Outbound SPI?

**Answer:** ESP SAs are unidirectional. Match **A outbound SPI ↔ B inbound SPI** and **B outbound ↔ A inbound**, rather than comparing both directions on the same gateway.

### Exercise 7 — Are Simultaneous Rekeys by Both Peers Automatically a Bug?

**Answer:** No. The protocol/implementations handle simultaneous rekeys. Call it a fault only if mismatch/install failure/deletion gap coincides with real data loss proven by logs and counters.

### Exercise 8 — What Direction Does `NO_PROPOSAL_CHOSEN` Usually Point To?

**Answer:** IKE/ESP proposals, algorithms, key lengths, PFS/DH groups per SA/exchange, and approved configs on both peers. Never disable PFS or weaken ciphers to test.

### Exercise 9 — How Does `TS_UNACCEPTABLE` Differ from a Missing TCP Route?

**Answer:** It suggests traffic selector negotiation was rejected. Routing may still exist, yet the CHILD SA excludes the flow; inspect selectors/SPD and routes together.

### Exercise 10 — Is “CHILD SA Installed” Enough to Conclude API Traffic Traverses VPN?

**Answer:** Not yet. You need exact selectors, inner route/SPD/marks, cloud firewall, active tunnel, encrypted/decrypted packet deltas for the flow, and replies.

### Exercise 11 — Why Can UDP/500 PASS While the VPN Still Fails?

**Answer:** Peers may float IKE/NAT-T/ESP to UDP/4500 or use native ESP protocol 50; firewalls/NATs may block the data path or subsequent negotiations. Verify the real path without opening the whole Internet.

### Exercise 12 — Is ESP Protocol 50 TCP/UDP Port 50?

**Answer:** No. Native ESP uses IP protocol number 50; NAT-T ESP is encapsulated in UDP/4500 where applicable. BPF filters must match the actual traffic type and outer IP family.

### Exercise 13 — ESP Encrypt Rises on A, B Decrypt Stays Flat: What Conclusion?

**Answer:** Only that a discrepancy needs isolation. Possible causes: outer path drop, wrong peer/HA, unknown inbound SPI, anti-replay, or reading counters on the wrong SA. Check B outer captures and state/counters for the exact SPI.

### Exercise 14 — Does One Invalid SPI After Rekey Prove All Packets Drop?

**Answer:** No. It may be a delayed old packet, HA state, an unrelated source, or a few stray packets. Measure drop volume by SPI/time and inner flow impact instead of concluding from one log line.

### Exercise 15 — Does DPD OK Prove the ESP Data Plane Is Healthy?

**Answer:** No. DPD/liveness checks the IKE peer; CHILD SA selectors, decrypt/replay, or app routing can still fail while IKE stays alive.

### Exercise 16 — Are Reauth and Rekey the Same?

**Answer:** No. Rekey rotates SA keys; reauthentication re-verifies the peer and may build a new IKE SA. Certificate expiry/peer ID mismatch can surface only at reauth, requiring `IKE_AUTH` and validity checks.

### Exercise 17 — Do Rekey and HTTP Timeout in the Same Minute Prove Causation?

**Answer:** No. Normalize UTC/clock offsets/log precision, establish ordering, and prove matching ESP loss/route changes. Log ingestion delays can create inverted ordering.

### Exercise 18 — Why Is Data from Both Gateways Required?

**Answer:** Gateway A logging “sent/installed SA” does not prove B received the request, installed the inbound SPI, or decrypted packets. Pair outer packets, message IDs, and SA counters on both sides to pinpoint where packets stop.

### Exercise 19 — What Could BGP Down After ESP Loss Mean?

**Answer:** BGP keepalives riding inside the tunnel may have been lost, withdrawing routes after the hold timer. Also rule out an admin BGP reset or route change happening before rekeying. Correlate timestamps and selected prefixes.

### Exercise 20 — Dual-Tunnel VPN: Tunnel 2 Rekey Fails — Proves App Outage?

**Answer:** No. The app may be using tunnel 1. Check source effective route/ECMP, tunnel IDs, peer IPs, and per-tunnel counters.

### Exercise 21 — When Are Anti-Replay Drops Related to Rekey?

**Answer:** When counters/sequences/paths show new/old SPI packets rejected across an overlap/HA/reorder window. Even then, anti-replay is a security control; never disable it to test.

### Exercise 22 — Small Traffic PASSES Yet Large Uploads Stall — Edit Lifetimes?

**Answer:** Not yet. Suspect PMTU/MSS/ICMP PTB, fragmentation, tunnel overhead, NAT/firewall buffers, or proxy/app limits. Measure packet sizes/retransmits before touching VPN crypto policy.

### Exercise 23 — Why Omit Verbatim `ip -s xfrm state` from Reports?

**Answer:** Depending on environment, output can contain **keying material**. Only the owner should run controlled extraction, filtering SPI/counters/lifetimes and redacting sensitive fields at source.

### Exercise 24 — What Do You Measure to Separate NAT Mapping Loss from Crypto Mismatch?

**Answer:** Compare outer UDP 500/4500 5-tuples and port translations, NAT/session logs, two-sided captures, IKE retransmits, and peer notifies. If packets never reach B, you cannot blame proposal/PFS mismatches.

### Exercise 25 — When Are You Qualified to Say Rekey Disrupted the Application?

**Answer:** When you have a normalized chronology: rekey failure/SA install mismatch **preceded** traffic loss; old SA hard-expired or new inbound SPI was missing; ESP encrypt/decrypt/drop counters and inner TCP retransmits match; app request timing matches the tunnel/selector; and BGP/HA/ISP/NAT/route alternatives are reasonably eliminated. Post-approved-fix, verify across multiple cycles plus security regressions.

## 57. Rekey-Aligned Interruption Diagnostic Report Template

```text
Incident: periodic HTTPS timeout over on-prem <-> cloud VPN
Window:
  2026-12-08T03:40:00Z to 2026-12-08T04:05:00Z
Source application:
  10.10.4.20:51872 -> api.private.example -> 10.40.8.15:443/TCP
  Request ID, DNS resolver/IP and actual socket endpoint recorded
Topology:
  Policy-based or route-based? Linux strongSwan + cloud VPN (illustrative)
  IKEv2; NAT-T UDP/4500 or native ESP path verified
  Tunnel 1 peer endpoint and tunnel 2 alternate path documented
Time alignment:
  A clock offset +/- ... ms, B clock offset, log event_time vs ingestion_time
IKE/CHILD baseline:
  Old IKE SA ID, CHILD SA ID, local/remote traffic selectors
  Old outbound A SPI, matching B inbound SPI, and opposite direction
  Soft trigger time/bytes and effective hard lifetime
Rekey:
  Initiated at T1; message ID, retransmits/notify if present
  New inbound/outbound SPIs installed at T2 and T3
  Old SA delete/hard expiry at T4
Data plane:
  A encrypted delta by SPI, B decrypted delta by matching inbound SPI
  B invalid-SPI/replay/drop counters and outer capture observations
  Inner TCP SYN/SYN-ACK/RST/retransmit timeline
Liveness/routing:
  DPD and BGP peer/accepted prefixes, route-selected tunnel
  NAT mapping/ISP/firewall/HA events during same interval
Application outcome:
  TCP, TLS verification, HTTP status and timeouts
Assessment:
  What was observed vs hypothesized, causal chain and falsification
Unverified:
  Explicit missing peer logs/counters, clock/metric sampling gaps
Safety:
  No forced rekey, SA flush, cipher downgrade or firewall bypass
Owner:
  Network/VPN/cloud/security/application on-call
Post-change plan:
  Approved change/rollback, both-direction ESP and HTTPS verification
  Multiple rekey cycles and fallback tunnel / route security checks
```

This is a **hypothetical template**. Never fill in “SA installed” or “peer decrypt verified” without reading real evidence. A root-cause claim must identify **where packets dropped** and which alternatives remain uneliminated.

### 57.1. Example of a Sufficiently Cautious Conclusion

> “Across three observed cycles, the application lost TCP connectivity near CHILD SA rekeying. During the third cycle, A switched outbound to a new ESP SPI at 03:50:01Z while B logged invalid SPI/decrypt drops on the same tunnel and timestamp, with B's inbound SA appearing only at 03:50:05Z. Evidence supports a rekey SA installation gap causing temporary packet loss. BGP/HA or ISP impact in the first two cycles has not yet been fully checked; VPN owners need to compare logs and validate post-change before closing root cause.”

Reports must be transparent about verification level rather than saying “whenever VPN rekeys it drops”.

## 58. Pre-Closure Checklist

- [ ] Identified exact inner source/destination IP:port, VPN peer/tunnel ID, protocol, and request time.
- [ ] Distinguished IKEv1 vs. IKEv2 and IKE SA vs. CHILD/ESP SA rekeying.
- [ ] Did not confuse reauthentication, DPD timeout, manual teardown, or HA failover with routine rekeying.
- [ ] Recorded old/new IKE and CHILD IDs and ESP SPIs **in both A outbound/B inbound directions**.
- [ ] Compared soft/hard lifetimes, time/byte thresholds, jitter, and SA install/delete timestamps.
- [ ] Did not label `DELETE old SA` an outage when new SA decrypts kept rising.
- [ ] Normalized UTC, NTP clock offsets, time precision, and ingestion delays.
- [ ] Verified real application packets traverse the exact tunnel, selectors, and route/spoke.
- [ ] Checked NAT-T UDP/500/4500 and native ESP protocol 50 per actual outer path.
- [ ] Where NAT/CGNAT is present, compared outer IP:port mappings before/after failure.
- [ ] If CHILD rekey failed, read PFS/DH, approved proposals, and exact notifies.
- [ ] Checked `IKE_AUTH`/certificates/peer identities when reauthentication failed.
- [ ] Checked traffic selectors, SPD/XFRM policies, and route-based/VTI/XFRM paths.
- [ ] Recorded per-SPI encrypt/decrypt/drop/replay **deltas** on both peers.
- [ ] Kept kernel XFRM state dumps/key material and sensitive secrets out of tickets.
- [ ] Ran bounded captures with filters matching exact NIC/NAT/UDP 4500 and checked capture drops.
- [ ] Aligned inner TCP SYN/SYN-ACK/RST with outer ESP and timestamps.
- [ ] Documented DPD, BGP peer/route withdrawals, failovers, and ISP/firewall/HA events.
- [ ] With dual tunnels, avoided merging tunnel 1/2 metrics or confusing route selection.
- [ ] Did not use minute-level sampled metrics to assert multi-second outages.
- [ ] If only large packets fail, investigated MTU/MSS/PMTUD/fragmentation and app limits.
- [ ] Separated DNS, TCP, TLS/SNI/certificates, HTTP status, and application timeouts.
- [ ] Stated observations, competing hypotheses, falsifying checks, and uncertainties separately.
- [ ] Avoided unauthorized forced rekeys, DPD/SA resets, tunnel restarts, firewall loosening, or crypto downgrades.
- [ ] Secured owner approval for change/rollback and verified **multiple rekey cycles** in both directions.
- [ ] Post-remediation, verified VPN security policies, route failover, and app-level SLOs.

**Conclusion:** A key rekeying log appearing near a connection interruption is only an **investigative clue**, never automatic proof of cause. Separate IKE SAs from CHILD/ESP SAs, record soft/hard lifetimes, match SPIs and encrypt/decrypt counters in **matching directions across both gateways**, normalize timestamps, and correlate data-plane packet loss with TCP retransmissions and app errors. DPD, NAT-T, BGP, HA, selectors, firewalls, MTU, and TLS/HTTP may act independently or concurrently. Only when the chain **rekey event → SA install/expiry anomaly → ESP data drop → application interruption** is observed and competing hypotheses are tested should operators propose an approved change. This is the evidence-driven hybrid VPN troubleshooting approach of the `NETWORK_TROUBLESHOOTING` module.
