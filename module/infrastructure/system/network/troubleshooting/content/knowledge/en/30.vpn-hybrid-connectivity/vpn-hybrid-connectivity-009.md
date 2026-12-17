# Verifying Failover Without Misrouting or Dropping Stateful Connections

## Learning Objectives

After this lesson, you can:

- Define the **protection scope** when failing over across VPNs/tunnels, gateways, WAN links, BGP peers, and policy enforcement points in hybrid environments (on-premises ↔ cloud).
- Distinguish **control-plane failover** (IKE/IPsec, BGP/BFD, tunnel health, route withdrawal) from **data-plane failover** (packets actually switching paths, NAT/conntrack/firewalls permitting, server replying) and **application recovery**.
- Design **non-disruptive verification tests**: passive baselines, source–destination controls, dual-tunnel observations, authorized canaries, controlled change windows, and rollback triggers.
- Use route tables, VRF/PBR, longest-prefix match, BGP attributes, ECMP, next-hop reachability, and return paths to catch **routes that look right on paper yet blackhole live packets**.
- Separate **new connections after failover** from **existing stateful TCP/TLS/HTTP/2/gRPC/UDP connections**; explain when established flows can survive and when they must reconnect.
- Verify **source IP/port, NAT translations, conntrack/firewall session tables, IPsec Security Associations, and tunnel interfaces** across hops, including cases where failover changes public egress IPs or triggers asymmetric routing.
- Measure **detection – withdrawal – convergence – packet recovery – application recovery times**, packet loss, retransmissions, p95/p99 latency, and long-lived session impact; never equate “BGP Established” with end-to-end success.
- Write reports containing **hypotheses, observed data, unproven items, expected/actual paths, acceptance criteria, owners, and rollbacks**, without shutting down tunnels, altering BGP local preference, or flushing conntrack in production to experiment.

This lesson belongs to the **VPN and Hybrid Connectivity** chapter of the **NETWORK_TROUBLESHOOTING** module: practicing symptom- and blast-radius-based network diagnosis across DNS/IP/routing/TCP/TLS/HTTP, measurements, packets, and logs rather than editing configs by guesswork.

> **Safety is a technical constraint:** IPs `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, IPv6 `2001:db8::/32`, and hostnames `api.partner.example.test`, `svc.corp.example.test` are documentation-only. Commands labeled “read-only” read configs/state only, yet may require sensitive read privileges. Commands such as `ping`, `curl`, TCP probes, traceroute, and packet capture still generate traffic or collect data and must be authorized for the environment. **Never shut down tunnels, shut down BGP, modify routes/PBR/metrics, alter NAT, disable firewalls, restart gateways, or clear session tables** in production for failover testing without a change plan, controlled scope, approver, and rollback.

## 1. Defining Failover Before Testing

### 1.1. “Successful Failover” Has at Least Four Layers

~~~text
          Input / Detection                Control
      ┌───────────────────────┐    ┌────────────────────────────┐
      │ WAN/link down?        │    │ IKE/IPsec DPD / BFD / BGP  │
      │ Gateway unreachable?  │───►│ Route withdrawn/changed?   │
      │ Service unhealthy?    │    │ Forwarding next hop valid? │
      └───────────────────────┘    └────────────┬───────────────┘
                                                │
                                     Shift dataplane and policy
                                                ▼
                                  ┌─────────────────────────────┐
                                  │ Tunnel B carried packets?   │
                                  │ ACL, VRF, NAT, state, reply?│
                                  └────────────┬────────────────┘
                                               │
                                        Application recovery
                                               ▼
                                  ┌─────────────────────────────┐
                                  │ New TCP/TLS session OK?     │
                                  │ Existing session survives?  │
                                  │ HTTP/gRPC business SLO OK?  │
                                  └─────────────────────────────┘
~~~

Track each layer independently:

1. **Tunnel/session availability:** IKEv2 SA, CHILD_SA/IPsec SAs, and counters exist; `UP` status does not mean every traffic selector/prefix works.
2. **Route convergence:** BGP/static/tracked/SD-WAN routes shift next hops cleanly in the **RIB** and actually install in the **FIB**/hardware.
3. **Data-plane recovery:** packets for the **exact flow/VRF/source** traverse the backup tunnel, return path is valid, and ACLs/firewalls/NAT do not drop them.
4. **Service recovery:** clients create connections and requests return valid results; do open sessions reset/reconnect, and do gRPC/TLS/HTTP errors return to baseline?

This lesson considers failover **verified** only when pre-defined criteria pass at the relevant layer. A backup path passing a single TCP probe does not prove all apps or stateful sessions were unaffected.

### 1.2. Three Targets to Measure Separately

| Target | How to verify | Measurement limit |
| --- | --- | --- |
| **New traffic** | Fresh TCP connect and read-only HTTPS from an authorized source | Does not tell whether previously open sessions survived |
| **Existing stateful traffic** | Long-lived TCP/HTTP2/gRPC/SSH or lab UDP session with sequences/timestamps | If the app auto-reconnects, the service may look “OK” even though the old transport died |
| **Return direction** | Two-sided packet captures, session/conntrack/NAT mappings, remote logs | Outbound `PASS` at the edge does not prove replies reach the exact client |

An app with retry/reconnect masks errors by opening a **new session** after failover. Separate **preserving the same 5-tuple and TCP state** from “the app recovered automatically”.

### 1.3. Not All Failover Types Are Equivalent

| Mechanism | What fails over | Common risks |
| --- | --- | --- |
| Primary WAN loses carrier | Physical uplink/gateway path | Slow BGP/DPD detection, stale route remains |
| IPsec tunnel A down, tunnel B up | Encrypted tunnel / forwarding path | Different SA/traffic selectors, stale routes, NAT state fails to move |
| BGP peer A drops | Route choice/next hop | BGP keeps advertising over blackhole path, wrong hold timer/BFD |
| Gateway HA active → standby | Appliance and forwarding/session state | Unsynced conntrack/NAT, failover source IP/ARP/MAC |
| Active-active/ECMP hash shifts | Per-flow path distribution | Stateful firewalls see split directions, existing flows rehash |
| Cloud VPN gateway/zone failover | Cloud route/gateway node/tunnel | Different subnet route tables, cloud NAT/allowlists/SGs |
| SD-WAN policy failover | App/SLA traffic steering | PBR/overlay next hop beats static route yet source/return wrong |
| DNS-based service failover | Destination IP/endpoint for **new lookups** | Existing TCP cannot switch target; DNS cache/TTL, TLS identity |
| Application/LB failover | Endpoint server/upstream connection | Session affinity, app state, DB transactions fail to transfer |

**Never apply one identical set of acceptance criteria to all of them.** If a provider guarantees only *new flows recover*, demanding “zero dropped TCP connections” may be impossible when public source addresses or NAT identities change.

## 2. Hypothetical Topology for Comparison Exercises

### 2.1. On-Premises ↔ Cloud Over Two IPsec Tunnels

~~~text
Site A / On-prem                                      Cloud VPC/VNet
┌───────────────────────┐                        ┌─────────────────────┐
│ Client 192.0.2.20     │                        │ App 10.40.5.20:443  │
│                       │                        │                     │
│ LAN / VRF=PROD         │                        │ private routing     │
└──────────┬────────────┘                        └──────────┬──────────┘
           │                                                │
    On-prem edge firewall/router                      Cloud VPN gateway
           │                                                │
   ┌───────┴──────────┐                            ┌────────┴─────────┐
   │ Tunnel A PRIMARY │══════ IPsec via WAN1 ══════│ Tunnel A peer    │
   │ Tunnel B BACKUP  │══════ IPsec via WAN2 ══════│ Tunnel B peer    │
   └──────────────────┘                            └──────────────────┘

         Outer/public IPs: WAN/IPsec endpoint addresses
         Inner/private IPs: client ↔ cloud application
         BGP peers: inside tunnel interfaces (example)
         Routes: may prefer A; B may be standby or ECMP
~~~

**Conceptual model only:** Illustrative IP blocks are not real deployment allocations. The two tunnels might share a physical WAN, or use two cloud gateways, two ISPs, two regions, two VRFs, or mixed BGP/static routing. If both tunnels share one uplink/ISP/cloud zone, they do not protect against shared-domain failures.

### 2.2. Expectations When Shifting A → B

Before the event:

~~~text
Forward:
Client 192.0.2.20 → gateway A → Tunnel A → cloud 10.40.5.20:443

Return:
Cloud 10.40.5.20 → Tunnel A → gateway A → Client 192.0.2.20
~~~

After symmetric designed failover:

~~~text
Forward:
Client 192.0.2.20 → gateway B / Tunnel B → cloud 10.40.5.20:443

Return:
Cloud 10.40.5.20 → Tunnel B → gateway B → Client 192.0.2.20
~~~

If stateful gateways **do not synchronize connection state/NAT** between A and B, existing TCP sessions can drop even while new connections over B work. If cloud returns via A while forward uses B, stateful firewalls/NAT can drop packets or routing can blackhole them. Verify **both directions**, not just on-prem routing.

### 2.3. Path and Scope Expectations Table

| Field | Baseline via A | Expected when A drops | Must verify |
| --- | --- | --- | --- |
| Source IP/CIDR | `192.0.2.20/32` / on-prem prefixes | **Unchanged** if design preserves identity | Whether gateway performs SNAT |
| Destination | `10.40.5.20:443` | Same target/port | Identical DNS A/AAAA, no accidental shift to public endpoint |
| Inner forward path | Tunnel A | Tunnel B | Actual FIB/VRF/PBR and packet capture |
| Inner return path | Tunnel A | Tunnel B or proven valid stateful path | Cloud routing and firewall session |
| Outer tunnel endpoints | WAN1/cloud peer A | WAN2/cloud peer B | Public source IP, NAT-T/ESP reachability |
| BGP best path | Peer A (example) | Peer B | RIB/FIB, next hop, advertisements both sides |
| SA/IPsec selectors | Match internal prefixes | Matching equivalent on B | Encapsulated packet counters, drops/rekeys |
| Existing session | TCP ESTABLISHED over A | Survives **or** reconnects within chosen SLO | 5-tuple/TCP seq, conntrack, app errors |
| New session | TCP/TLS/HTTPS PASS | TCP/TLS/HTTPS PASS | Exact source/VRF, not just router probe |
| Recovery | A preferred | Controlled failback | Route flaps, NAT/state, reverse path |

Never demand “existing sessions MUST survive” before verifying whether the architecture supports state sync and preserves 5-tuples; that is an **architectural requirement**, not an automatic property of having two tunnels.

## 3. Separating BGP, IKE/IPsec, DPD, BFD, and Packet Reality

### 3.1. What Does IPsec SA `UP` Prove?

In IKEv2/IPsec:

- **IKE_SA:** negotiates and manages the security/control channel; this status does not prove the app has valid routes.
- **CHILD_SA/IPsec SA:** protects matching traffic selectors/prefixes/transports; in/out bytes/packets show traffic presence.
- **DPD (Dead Peer Detection):** detects unresponsive peers; intervals and behavior vary by vendor/config.
- **NAT-T/UDP 4500** may be used when NAT traversal applies; other designs use native ESP/IP protocol 50 (or different infra handling).
- **Rekey/SA lifetime:** can reset counters/rotate SA IDs; do not assume a tunnel flap.

An SA `INSTALLED/UP` whose outbound bytes stay flat for the target flow may indicate route/PBR not picking the tunnel, unmatched traffic selectors, firewall denies, or simply zero traffic in the window. Generate/observe an authorized flow and check counters **by delta and direction**.

### 3.2. BGP Established Is Insufficient for Dataplane

A BGP session can be Established while:

1. Prefix `10.40.0.0/16` was not received/advertised due to route policies/filters.
2. Prefix sits in **Adj-RIB-In** without winning best path in Loc-RIB.
3. Best route has an unresolved next hop or is not installed in the FIB.
4. A **more-specific route** `10.40.5.0/24` over a broken path outranks the backup `/16` aggregate.
5. VRF/route leak/PBR steering sends the app flow along a path different from the default route.
6. Cloud return routing still prefers tunnel A.
7. ACLs, IPsec SAs/selectors, or stateful firewalls drop packets despite forwarding selecting B.

Therefore, while peer B is Established, you still need evidence that **routing for the exact destination/source/VRF was selected and packets traversed B in both directions**.

### 3.3. BFD and BGP Failover Are Not Synonymous

**BFD** can detect dataplane/path loss faster than BGP hold timers depending on support and config. However:

- BFD may run on a different session/tunnel without testing the specific app route.
- Overly aggressive timers cause **false positives** during CPU/load/underlay jitter, flapping BGP.
- Modifying BFD detect multipliers/intervals affects network stability; requires design and approval.
- BFD up does not guarantee VPN traffic selectors, NAT/firewalls, or server replies are right.

Never blindly set 50 ms BFD over Internet/VPN just to “fail over fastest”; weigh jitter, SLA, and hardware limits.

### 3.4. Route Advertisement and Selection at Both Ends

A backup tunnel may receive routes on-prem while the cloud **fails** to learn/prefer the return path. Example:

~~~text
On-prem to 10.40.5.20:
  RIB: 10.40.0.0/16 via Tunnel B  ← RIGHT after failover

Cloud to 192.0.2.20:
  RIB: 192.0.2.0/24 via Tunnel A  ← WRONG because Tunnel A blackholes

TCP:
  SYN goes via B, SYN-ACK goes via A -> client timeout
~~~

Measure **cloud→on-prem** route tables, BGP peer advertisements, security state, and packet counters. On cloud-managed gateways, permissions and visibility vary; if lacking rights, have the cloud network owner export timestamped route/flow logs instead of guessing.

### 3.5. BGP Graceful Restart, Stale Routes, and Blackholes

Some designs enable BGP graceful restart to retain routes briefly during control-plane flaps. This helps if forwarding still works, yet if the tunnel truly lost its data plane, **stale routes can keep a blackhole active** until the stale timer expires.

When measuring convergence, inspect:

- BGP session down/up timestamps.
- Route withdrawal/update receive timestamps.
- Best-path/FIB install timestamps.
- When live packets start traversing B and replies return.
- Graceful restart/stale routes and next-hop tracking.
- Whether ECMP/PBR static routes still pin A.

Never tweak hold/GR timers by guesswork to “reduce packet loss”; verify data plane first.

### 3.6. ECMP Is Not Standby

If A and B have equal cost with ECMP enabled, flows already distribute across both tunnels **even before failover**. A 5-tuple flow normally hashes to one path; failover rehashes live flows. Never run one `traceroute` and conclude all ECMP uses A.

Determine: per-flow vs. per-packet hashing, hash inputs, ECMP group membership, per-path firewall state, symmetric hashing support, and how flows on A migrate to B when A is removed. **Active-active HA and hot-standby HA have different session-continuity expectations.**

## 4. Route Correctness: Right VRF/Source/Destination, Not Just Default Route

### 4.1. Longest-Prefix Match Before Metric

Suppose on-prem has:

~~~text
10.40.0.0/16   via Tunnel B   metric 50
10.40.5.0/24   via Tunnel A   metric 1000
0.0.0.0/0      via WAN        metric 10
~~~

Traffic to `10.40.5.20` prefers **`10.40.5.0/24` via Tunnel A** due to prefix specificity despite A's higher metric. This is a common bug when post-failover aggregate routing moves cleanly to backup yet a static/more-specific route via primary stays active and blackholes.

Verification requires **exact-IP lookup** and checking prefix lengths, not merely default routes or BGP peer status.

### 4.2. Policy-Based Routing Can Override Main Route Table Expectations

Routing on Linux/gateways/SD-WAN can be governed by:

- VRFs/route domains or multiple routing tables.
- Source-based `ip rule`, fwmarks, DSCP/port/application classification.
- Static tracked routes, SLA probes/SD-WAN priorities, local preference/MED/communities.
- Pre/post-routing NAT, FIB next hops, firewall zones.
- Application source interface binding.

`show route 10.40.5.20` in the **default VRF** does not prove a service in **VRF PROD** uses that route. Record **source, destination, protocol/port, VRF/table, interface, and direction**.

### 4.3. Answer Four Questions About Routing

| Question | What to record |
| --- | --- |
| Exact source? | Client IP/port, interface, VRF/source prefix, any NAT |
| Exact destination? | DNS A/AAAA, socket's real IP/port |
| What next hop does lookup give? | Longest prefix, policy rule, BGP best path, FIB route, interface |
| Where does reverse lookup return? | Cloud/server route to **post-NAT** source, firewall/HA state |

If the cloud has a route only to the original on-prem IP while the client source is NATed to `198.51.100.10`, check the route to the **post-translation address**. If a VPN tunnel omits the SNAT prefix or external NAT, replies can exit via Internet/default routes.

### 4.4. Split Tunnel vs. Full Tunnel

A VPN client/branch may route only internal prefixes via VPN (**split tunnel**) while Internet traffic takes the local ISP default. A full tunnel can route default, or shadow it via `0.0.0.0/1` and `128.0.0.0/1`, or apply other policies. IPv6 has independent routes/policies.

So when “backup VPN failover succeeds”, test **both internal targets and representative Internet targets** against design expectations so default routes do not accidentally pull Internet traffic across the backup link:

~~~text
Intended:
  10.40.0.0/16 -> VPN B
  0.0.0.0/0    -> ISP local

Unexpected:
  0.0.0.0/0    -> VPN B  (or 0/1 + 128/1)
  -> Internet egress IP/policy changes, MTU/proxy/TLS may differ
~~~

Do not view a VPN route for `0.0.0.0/0` as inherently good or bad; compare against the pre-incident published requirement.

### 4.5. SNAT Egress Identity Is Part of Route Correctness

Suppose a partner allowlists only public source `198.51.100.72`. After failover, new flows leaving gateway B use `198.51.100.73`. Routing may be right and HTTPS to a public site PASSES, yet the partner API times out or returns 403 because the source IP is unapproved.

**Verification:**

1. Read NAT rules/pools by interface, zone, VRF, and failover path.
2. Use session/NAT logs to verify the real source IP/port of the **exact flow**.
3. Cross-check partner flow/firewall/access logs and allowlists.
4. If using a proxy, the partner sees the **proxy's** public IP, not the tunnel gateway directly.
5. Compare old vs. new connections: old NAT mappings may not exist on the new gateway.

Never add a new IP to allowlists hastily or hit unauthorized public “check my IP” endpoints; rely on gateway NAT telemetry and partner logs.

## 5. Preserving Stateful Connections: Deciding Factors

### 5.1. What Does an Established TCP Connection Need to Survive?

A TCP flow is defined by its 5-tuple (source IP, source port, destination IP, destination port, protocol). To **continue the same transport session** across failover, at minimum:

- Both endpoints keep receiving packets for the same 5-tuple/sequence windows.
- Endpoint-observed source/destination identity **does not change beyond what app TCP recovery tolerates**.
- Bidirectional routes over path B work with adequate MTU/bandwidth/latency for retransmissions.
- Required stateful firewall/conntrack/NAT mappings stay valid or are **synchronized** across HA devices.
- Path B's IPsec SA/policy carries inner packets without anti-replay/sequence/state mismatches.
- The outage gap stays below endpoint/app/LB timeouts so TCP retransmissions recover cleanly.
- No terminating proxy/LB sits midway requiring separate app/session state transfer.

VPN HA does not guarantee all of these. **Two UP tunnels and fast BGP convergence will not keep TCP sessions alive** across different firewall/NAT gateways lacking connection-state sync.

### 5.2. One Passing Test Is Insufficient

~~~text
T=0    Existing TCP connection C1: Client:50010 -> App:443 via A
T=5    Tunnel A lost/withdrawn
T=7    New TCP connection C2 via B -> HTTPS 200
T=7    C1 is reset because state is absent on gateway B
~~~

In this example, **new connection recovery = PASS**, **session continuity = FAIL**. If users simply refresh the page, the app silently creates C2, hiding C1's death. Measure with a **long-lived TCP stream carrying sequences/correlation**, not a lone post-event `curl`.

### 5.3. NAT/Conntrack State by 5-Tuple and Direction

~~~text
Before failover via gateway A:
  Client 192.0.2.20:50010 -> Cloud 10.40.5.20:443
    NAT A (if any): src 10.90.0.2:62001
    Session A: forward+reverse tuple, TCP ESTABLISHED

After switching to gateway B without state sync:
  Packet from Client:50010 hits gateway B
    NAT B: may translate to different src/port
    Session B: never saw initial SYN or lacks reverse mapping
    Stateful firewall: drops/RSTs, or backend sees new 5-tuple
~~~

New NAT may also **allocate a different source IP**, making the server treat it as a brand-new connection or lack TCP state to continue. “Switching routes” and “migrating connection state” are separate capabilities.

### 5.4. HA Session Synchronization Is Necessary, Not an Absolute Guarantee

An HA firewall pair may sync flow/session/NAT state, yet confirm:

- Does it sync the **exact connection types** (TCP, UDP, ESP/NAT-T, SIP, proxy)?
- Does session sync include **NAT translations and sequence/inspection state**?
- Active/passive HA sharing logical IP/MAC/virtual router vs. two independent gateways have different semantics.
- Is sync real-time, best-effort, or delayed? Does it lag under high packet rates?
- Does failover change the **external public IP** or return path?
- Do other firewalls/devices on the return path hold matching state?
- Do app proxies/TLS termination/WebSocket/gRPC long-lived connections need separate state?

**Verification:** verify stateful failover guarantees per protocol/version with the vendor/owner, read session-sync status/HA counters before–during–after, and measure real sequenced flows; never see “HA state synchronized” on a dashboard and declare zero packet loss.

### 5.5. UDP/QUIC/gRPC Are No Simpler

- **UDP apps:** conntrack typically uses shorter timers than TCP and directional semantics; changing mappings during failover loses UDP replies.
- **QUIC:** supports connection IDs and migration under some conditions, yet NAT/path validation/TLS/app implementations vary; survival is not guaranteed if public IPs change or firewalls drop packets.
- **gRPC/HTTP/2:** multiplexes many streams on one TCP connection. One TCP reset fails **multiple RPC streams simultaneously**. Client reconnects open a fresh TCP connection, while old streams do not auto-resume.
- **WebSocket/SSH/DB sessions:** long-lived TCP; lost on NAT/state/caller timeouts, and user-level reconnect does not mean the old session stayed intact.
- **TLS:** TLS session resumption for **new connections** does not mean the old TCP transport survived.
- **IPsec:** SA rekeys or tunnel B using separate SAs can preserve inner TCP if 5-tuples/state/routes hold, yet timers can interrupt it.

Choose test flows representing the exact app needing SLO guarantees; never use ICMP Echo `ping` to measure gRPC stream survival.

### 5.6. Stateful Sessions Require Real Measurement Methods

An authorized long-lived lab test can include:

- A TCP stream with **1-second sequence numbers/heartbeats** or app message IDs.
- Reading TCP socket state, local/remote 5-tuples, bytes, and retransmissions at both ends.
- Logging **app session ID** and **TCP connection ID/fingerprint** where observability exists.
- For HTTP/2, logging `GOAWAY`/`RST_STREAM`, active streams, retries, and reconnections.
- For UDP, logging message IDs/timestamps/loss and server-observed source tuples.
- For firewalls/NAT, logging pre/post mappings, session state, and owner gateway.

If the app auto-reconnects, **tag each connection generation** (C1, C2). Count reconnects separately; never let a UI saying “connected” mask TCP resets.

## 6. Test Safety: Baseline, Failure Modes, and Rollback

### 6.1. Testing Tiers from Low to High Impact

| Tier | Activity | Risk level | Prerequisites |
| --- | --- | --- | --- |
| 0 | Read configs/state, logs, and monitoring | Low; still handles sensitive data | RBAC/read-only access |
| 1 | Send a few synthetic read-only probes over current path | Low to moderate; generates traffic | Approved owner/test endpoint, rate-limited |
| 2 | Canary routed **ahead of time** via backup without shifting production | Medium; canary still carries risk | Isolated VRF/test source, clear policy/rollback |
| 3 | Controlled failover on a narrow scope inside a change window | High | Change approval, on-call both ends, rollback/app plan |
| 4 | Real primary/gateway/zone loss or cluster-wide failover | Very high | Approved DR exercise, bounded scope, data protection, stakeholders |

The goal is **accurate verification design**, not forcing tiers 3–4 by default. Without a change window, perform only tiers 0–1 and mark session continuity **unverified**.

### 6.2. Mandatory Baseline Before Any Impactful Failover

Before testing, capture:

1. Current topology: gateway A/B owners, WAN1/WAN2, cloud peer, HA state/cluster membership.
2. BGP/RIB/FIB for **exact prefixes and VRF**, plus route advertisements at both ends.
3. IPsec IKE/CHILD SAs, traffic selectors, authorized DPD/BFD timers, rekey status.
4. Firewall/NAT/conntrack session counts, state-sync lag, NAT mappings of the **canary**.
5. Tunnel/counter deltas: encrypted/decapsulated bytes/packets, drops/errors/replays.
6. New TCP/TLS/HTTP request success, response times, DNS answers, and source IP.
7. Existing long-lived session states/retransmits and app request IDs.
8. MTU/PMTU/ICMP errors, firewall/security groups/partner allowlists.
9. Cloud/on-prem route tables in both directions, IP family, and CIDR scope.
10. Monitoring status, time sync, relevant change freezes/maintenance events.

Baselines need ISO 8601 timestamps with timezones, device clock offsets, and before/after counters. Never put secret IKE keys, PSKs, private keys, or full SA keys into reports.

### 6.3. Acceptance Criteria Must Be Quantitative, Not “Looks Good”

Sample targets **for an authorized canary**, not universal SLAs:

~~~yaml
# Illustrative test criteria, not an executable config.
canary_flow:
  source: "192.0.2.20"
  destination: "10.40.5.20"
  protocol: TCP
  port: 443
  path_before: "Tunnel A"
  path_after: "Tunnel B"
criteria:
  route_correct_after_failover: true
  return_route_correct: true
  new_tcp_connect_recovery_ms_max: 3000
  https_readonly_success_rate_min_percent: 99
  longest_unavailable_gap_ms_max: 3500
  existing_tcp_session:
    requirement: "survive if state-sync design supports, else reconnect within SLO"
    max_reset_events: "do not invent; contract-dependent"
  source_ip_identity_preserved: true
  no_more_specific_wrong_route: true
  no_security_policy_bypass: true
  failback_flaps_allowed: 0
  rollback_on_unplanned_impact: true
~~~

Values 3000/3500 ms are illustrative. Recovery targets must reflect **business SLOs and detection/convergence/app characteristics**. If design accepts reconnects, acceptance criteria must measure **recovery and duplicate/lost transactions**, never inventing “zero TCP resets” without architectural backing.

### 6.4. Key Guardrails

- Have on-prem routing, cloud networking, VPN/firewall, application, and SRE owners watching concurrently during the change.
- Scope tightly to the canary source/VRF/prefix; never put broad preferred PBR/static routes across production.
- Define stop/rollback triggers: route leaks, unexpected default routes, public egress IP shifts, rising packet loss, API 5xx above threshold, state-sync drops, asymmetric traffic, missing replies, BGP flaps.
- Maintain independent out-of-band (OOB) control; **never lose management access because the VPN itself failed over**.
- Keep **tested rollback configs/commands** and a restore sequence ready rather than counting on BGP to self-heal.
- Never run tests during another incident, change freeze, or ongoing system failover.
- Designate who has abort authority, change window end time, and partner/cloud support contacts if needed.

**A well-governed failover exercise can stop before the disruptive step** if baseline/canary checks already expose a broken backup path. That is a valuable diagnostic finding, not a “failed test”.

## 7. Passive Preflight: Proving Backup Capability Without Cutting Primary

### 7.1. What Must a Passing Preflight Answer?

Before considering disruptive failover, confirm:

- Tunnel B exists with the right peer, and **traffic selectors/IPsec policies** cover app prefixes.
- BGP/static routes to the app and back to clients are **advertised/received** per policy at both ends.
- Health detection catches A loss without excessive false positives.
- PBR/VRF/ECMP/NAT/firewalls remain valid when path B is chosen.
- Gateway B's public NAT identity/egress is on partner allowlists or handled by plan.
- Stateful connection preservation is designed (state sync, stable IPs, FIB/return) or reconnect behavior is accepted.
- Backup path has adequate **bandwidth, MTU, QoS, and app capacity**, not merely a route entry.
- Metrics/alerts exist **per tunnel**, rather than lumping A+B into one combined metric.
- Verification methods exist without cutting primary if risks appear.

### 7.2. A Pre-Routed Canary Does Not Represent the Whole Network

A canary on its own VRF/source steered over B **by design and approval** can prove B passes data; however:

- Canary PBR/VRF policies may differ from production.
- NAT source identity or firewall zones may differ.
- Canary subnet cloud route tables may differ from production.
- A canary tests only **new flows**, not established-state migration.
- Both A and B remaining up during the canary differs from A truly going down, when HA pairs shift ownership or ECMP drops a next hop.

Reports must record “backup path canary PASS” separately from “full failover/session continuity PASSED”. If canary B FAILS, **stop before cutting A** and resolve B's faults.

### 7.3. Sample Preflight and Evidence Table

| Check | Target observation | Evidence source |
| --- | --- | --- |
| Peer B up | Tunnel/SA B established per policy | Device VPN logs/status |
| Prefixes received | Cloud receives on-prem prefix, on-prem receives cloud prefix | BGP route advertisements |
| Backup FIB | Next hop B valid if A withdraws, right VRF | Route simulation/vendor read-only diagnostic, failover lab |
| ACL/IPsec | Inner prefixes/ports allowed via B | Firewall/SA policies/counters |
| Tunnel data | B counters rise when **real canary** sends | Encapsulated/decapsulated packet deltas |
| Return path | Canary replies return via B to right source | Cloud routes, two-sided packet traces |
| NAT/source | Gateway B presents allowlisted source | NAT table/partner logs |
| Stateful HA | Session-sync healthy for target session types | Vendor HA/state-sync diagnostics |
| Service | Read-only TCP/TLS/HTTP from canary source PASSES | Request logs and app metrics |
| Rollback | OOB & primary restorable | Reviewed change runbook |

**“Route simulation” is not available on every vendor.** If a platform cannot query FIB outcomes when route A goes invalid, mark it uncertain and use an authorized lab/controlled canary rather than guessing.

## 8. Linux: Commands to Observe Routes, Sockets, IPsec, and Conntrack

### 8.1. Confirm the Exact Linux Host/Netns/VRF

When inspecting an authorized Linux gateway or client, run **read-only** commands only:

~~~bash
date --iso-8601=seconds
ip -br addr
ip -br link
ip -4 route show table all
ip -6 route show table all
ip -4 rule show
ip -6 rule show
ip -d link show type vrf
~~~

Commands reflect only the **network namespace where they run**. If the app runs in another container/VM/VRF, the gateway host's main table **does not automatically represent** that flow. Record interface, VRF/table ID, and real source IP with timestamps.

### 8.2. Route Lookup to a Specific Destination

Example run **on client owning `192.0.2.20`** with route lookup authorization:

~~~bash
ip -4 route get 10.40.5.20 from 192.0.2.20
ip -4 route get 10.40.5.20
ip -4 route get 203.0.113.20
ip -6 route get 2001:db8:40::20
~~~

These commands push no traffic; they return the planned lookup in current scope. `from 192.0.2.20` must match a local address/namespace; if the host does not own that source, results/errors do not represent the real client. For PBR using `fwmark`/L4 selectors, default `ip route get` may not simulate full policy; inspect `ip rule`, VRF, and runtime flows.

### 8.3. TCP Sockets Before and After the Event

~~~bash
ss -tn
ss -tin
ss -ltn
~~~

When authorized and supported, `ss -tin` shows RTT, retransmissions, timers, cwnd, and local/remote IP:port; syntax/output depends on kernel/utility. Capture the **exact same TCP flow** before–during–after using local/remote ports. One flow vanishing and another appearing to the same target may be a reconnect, not session preservation.

Never use `ss` on a gateway to infer TCP states of **forwarded** connections: a router forwards/conntracks flows without creating local TCP sockets. Inspect zone session/conntrack tables or endpoint sockets.

### 8.4. NAT/Conntrack Layers

Depending on host/kernel/permissions, read stats:

~~~bash
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
sudo conntrack -S
sudo nft list ruleset
sudo iptables -t nat -S
~~~

Not every system uses conntrack/nftables/iptables identically; dedicated VPN appliances have their own session tables. `conntrack -S` gives statistics, **not per-flow mappings**; if needed, the owner queries filtered session/NAT entries by 5-tuple/time while protecting sensitive data. `nft list ruleset` or `iptables -t nat -S` exposes policy details; never paste verbatim into public tickets.

Commands **never to run to test**: `conntrack -F`, `iptables -F`, `nft flush ruleset`, deleting interfaces, flushing routes, or restarting firewall/VPN daemons; they wipe state and can turn a failover test into a live outage.

### 8.5. Implementation-Specific IPsec/IKE Status

A Linux gateway may run strongSwan/charon, libreswan, kernel XFRM, or a vendor appliance. Read-only example **only when strongSwan `swanctl` is installed and authorized**:

~~~bash
swanctl --list-sas
~~~

Output can reveal peer IPs, IDs, traffic selectors, and timing; redact when sharing. On Linux XFRM, some SA dump commands can expose **keying material/sensitive identifiers**, so never pull raw `ip xfrm state` into tickets. Prefer redacted dashboards/counters or output approved by the VPN admin team. Never run reload/rekey/start/stop SA commands just to “refresh status”.

With IPsec offloading/hardware accelerators, Linux kernel counters may undercount traffic; consult device/vendor dataplane counters. A recently rekeyed SA having small counters does not mean zero traffic preceded the rekey.

### 8.6. Interface Counters and Neighbors

~~~bash
ip -s link
ip -4 neigh show
ip -6 neigh show
~~~

Counters are **cumulative since reset/boot**, requiring deltas across timestamps on the same interface and clock. ARP/neighbor behavior matters when HA uses virtual IPs/MACs or L2 gateway failover; however, an absent neighbor entry is not necessarily a bug if the router is not directly on-link or the neighbor cache expired.

## 9. Windows: Separating VPN Client, Routes, and TCP Sessions

### 9.1. Read-Only Inspection

On an authorized Windows host (PowerShell):

~~~powershell
Get-Date -Format o
Get-NetAdapter | Select-Object Name,ifIndex,Status,InterfaceDescription
Get-NetIPConfiguration -All
Get-NetIPAddress | Select-Object InterfaceAlias,IPAddress,AddressFamily,PrefixLength
Get-NetRoute -AddressFamily IPv4 | Select-Object DestinationPrefix,NextHop,InterfaceAlias,InterfaceIndex,RouteMetric
Get-NetRoute -AddressFamily IPv6 | Select-Object DestinationPrefix,NextHop,InterfaceAlias,InterfaceIndex,RouteMetric
Get-NetIPInterface | Select-Object InterfaceAlias,AddressFamily,InterfaceMetric,AutomaticMetric
~~~

If using Windows-managed VPN, read:

~~~powershell
Get-VpnConnection
Get-VpnConnection -AllUserConnection
~~~

Many corporate VPN clients do not appear fully in these cmdlets or route via filter/policy drivers; **Connected** does not prove flows use the backup tunnel. Rely on vendor telemetry plus `Get-NetRoute`/actual TCP sockets.

### 9.2. Checking Route/Source to Real Target

~~~powershell
Find-NetRoute -RemoteIPAddress 10.40.5.20
Test-NetConnection -ComputerName 10.40.5.20 -Port 443 -InformationLevel Detailed
route print -4
route print -6
~~~

These reflect the **Windows host process** context. Apps in WSL/Hyper-V/Docker over NAT have different routes/VRFs/policies. `Test-NetConnection` opens a **new TCP connection**, proving nothing about old established sessions; run only against authorized targets.

### 9.3. Separating Old Sockets from New Connections

~~~powershell
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess,State
~~~

If authorized to inspect the application's PID:

~~~powershell
Get-NetTCPConnection -OwningProcess 1234 |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State
~~~

PID `1234` is illustrative. During failover, watch whether local ephemeral port and remote tuple change, whether the socket leaves Established, and whether the app reconnects. A new PowerShell HTTP GET succeeding after the event **is not proof** an existing SQL/SSH/gRPC client session survived.

### 9.4. DNS/NAT-T and Split Tunneling

~~~powershell
Get-DnsClientServerAddress
Resolve-DnsName -Name svc.corp.example.test -Type A
Resolve-DnsName -Name svc.corp.example.test -Type AAAA
~~~

With split tunneling or split DNS/NRPT, the resolved destination IP may differ after failover or between Windows and Linux. During tests, record both **actual IP** and FQDN; if DNS switched the IP, pre/post tests no longer compare the same path. A VPN client may also apply per-app proxies/tunnels; Windows route tables will not show browser sockets using an HTTP proxy.

## 10. Gateways/Firewalls/Routers: Gathering Vendor-Neutral State

### 10.1. Checklist of Questions for the Network Team

Because Cisco/Juniper/Fortinet/Palo Alto/strongSwan/cloud gateway CLIs differ by version, **never assume one `show ...` command is universal**. Request equivalent read-only output from owners:

| State group | What is needed |
| --- | --- |
| Interface/HA | WAN/link status, HA master/backup, failover timestamp, sync status |
| IPsec/IKE | IKE/CHILD_SA status, selectors, encrypted/decrypted packets, drops/replays, DPD/rekey |
| BGP/BFD | Peers, session uptime/last-down, accepted/advertised prefixes, best path, BFD status |
| RIB/FIB | Exact destination prefix, next hop, VRF, route preference, installed forwarding path |
| PBR/SD-WAN | SLA probe status, policy hits, rule order/priority, app classification |
| Firewall | Effective rule for exact source/destination/port/zone/VRF, allow/deny counters |
| NAT | Original/transformed 5-tuples, policy/rule, mapping ownership, state sync |
| Sessions | Established/half-open session IDs, state owner gateway A/B, timestamps |
| Data plane | Both-direction packet counter deltas per tunnel, interface drops/errors |
| Observability | Device clocks, log gaps, sample intervals, platform offloads/counter resets |

### 10.2. Difference Between RIB and FIB

The RIB holds routes computed by protocols/OS. The FIB holds the actual forwarding entries used for packets, which may lag updates or depend on hardware/offload/VRF/PBR. A BGP route in the RIB may not install in the FIB due to unresolved next hops/ECMP/route policy. Request a **forwarding lookup for the exact flow**, not just `show bgp summary`.

### 10.3. Counting Bytes in the Exact Direction

An appliance may report:

~~~text
Tunnel A outbound encapsulated bytes: no longer increasing
Tunnel A inbound decrypted bytes: still increasing briefly

Tunnel B outbound encapsulated bytes: increasing
Tunnel B inbound decrypted bytes: zero
~~~

This suggests outbound moved to B while **return traffic is not coming back via B**, or remote isn't replying/ACL drops/mis-capture. Check **remote tunnel B inbound/forward counters and logs**; do not declare return routing broken from a zero counter alone if the app hasn't responded yet or SA counters just reset.

Compute deltas (new minus old) within the same SA generation; if SA rekeyed/reset, annotate the counter discontinuity.

### 10.4. When Multiple Stateful Hops Exist

~~~text
Client -> On-prem FW A -> IPsec -> Cloud FW/NGFW -> App
                  |
          Backup FW B (new active path)
~~~

Preserving state only on the on-prem pair **is not enough** if the cloud FW sees shifted return traffic or changed NAT translations. Inspect session tables on **every stateful device along both directions**, including cloud network firewalls, NAT gateways, and terminating proxies/LBs.

## 11. Cloud VPN/Hybrid: Provider-Specific Checks

### 11.1. AWS Site-to-Site VPN / Transit Gateway / Virtual Private Gateway (When Used)

Depending on design, VPN tunnels terminate on a Virtual Private Gateway or Transit Gateway, with route propagation/static routes, VPC route tables, and attachment associations/propagations. This lesson assumes no fixed route priority across all gateway types:

- Do tunnels A/B actually supply prefixes and carry traffic in the same route domain?
- Do TGW route tables/VPC subnet route tables/attachment propagations pick backup properly?
- Do static routes or more-specific routes shadow the backup BGP path?
- Which on-prem prefix does the cloud choose for **return** traffic?
- Do security groups/NACLs, Network Firewalls/NAT/egress services hold matching state/policy for path B?
- Does cloud telemetry show matching tunnel/BGP status, in/out bytes, and drop/route metrics?

A cloud tunnel `UP` does not ensure all VPC subnets and attachments route over it. Verify in the actual AWS account/region and topology; **do not copy route-order assumptions from one example to all gateways**.

### 11.2. Azure VPN Gateway / Virtual WAN (When Used)

In Azure, routing involves VPN gateways, BGP, effective routes/UDRs, Azure Firewall/Virtual WAN hubs, and NSGs. During failover:

- Does the hub/route table/route propagation select the backup path properly?
- Do UDRs or forced tunneling accidentally pull default Internet traffic onto the VPN?
- Does the return path from spoke/subnet to on-prem traverse a different stateful firewall?
- Is the VPN gateway active-active/active-standby or another SKU-specific topology?
- Do NSGs/Azure Firewall/egress public IPs affect source identity/allowlists?

Never assume all Azure VPN gateways are active-active or all routes pass one hub. Inspect effective routes on the **exact VM/subnet/connection** and current config.

### 11.3. Google Cloud HA VPN / Cloud Router (When Used)

In GCP, HA VPN integrates Cloud Router/BGP, VPC dynamic routing, and network firewall rules. When checking:

- Cloud Router BGP sessions and learned/advertised routes per tunnel.
- Dynamic routing mode/route priorities and impacted VPC/subnet scopes.
- Alignment between GCP→on-prem forward and on-prem→GCP return paths.
- Cloud VPN tunnels and underlying interface/region health.
- Whether Cloud NAT/egress routes change source IPs if traffic exits to public Internet.
- Whether Firewall/Hierarchical Firewall policies block source/return post-failover.

Never rely on BGP status alone in place of packet flows and app request logs. Route priorities/propagation behavior vary by design; inspect the real cloud project with the owner.

### 11.4. Direct Connect/ExpressRoute/Interconnect with VPN Backup

A hybrid network with a dedicated private circuit as primary and IPsec VPN as backup switching to VPN can experience:

- Significant MTU reduction and added encapsulation overhead.
- Different QoS/bandwidth/jitter.
- Different source IP NAT/firewall zones.
- Altered route communities/local-pref.
- One direction staying on the private circuit while the other moves to VPN.
- Partner/cloud default routes leaking onto another path.

**Do not stop at “backup VPN UP”** when primary is a dedicated link with different MTU/latency/route policy. Map **forward, return, and 5-tuple** across both transports.

### 11.5. Cross-Region and Zone Failover

Shifting traffic across cloud regions/zones can alter application endpoints/service discovery, replica consistency, storage state, and long-lived gRPC sessions beyond the VPN layer. HTTP 200 from a DR region **does not prove transaction consistency** or session affinity. Separate network RTO from **app recovery/data RPO** and assign ownership properly.

## 12. Live Measurements Without Breaking Stateful Connections

### 12.1. Grouping Tests by Layer and State

| Test ID | Source → destination | Meaning | Verifies session continuity? |
| --- | --- | --- | --- |
| T1 | Gateway A/B status, read-only BGP/FIB | Control/forwarding intent | No |
| T2 | Canary client → cloud IP TCP/443 | New connection path | No |
| T3 | Canary → cloud FQDN HTTPS/health | DNS+TCP+TLS+HTTP | No |
| T4 | Long-lived TCP C1 with heartbeat | Established session across event | Yes, if tracking same 5-tuple |
| T5 | TCP C2 opened **after** event | New connection recovery | No |
| T6 | UDP flow with message sequence | UDP mapping/data continuity | Yes for UDP app model, not equivalent to TCP |
| T7 | Active gRPC/HTTP2 stream | Stream reset/reconnect | Yes for specific stream |
| T8 | Flow from a different source/VRF | PBR/VRF policy coverage | That flow only |
| T9 | Cloud → on-prem callback/service | Return and reverse reachability | Does not prove C1 survival |
| T10 | Public source identity/partner allowlist | Policy and SNAT egress consistency | Does not prove C1 survival |

### 12.2. DNS Is Only the First Step

An FQDN may have multiple A/AAAA records, split DNS, and caching. If pre-failover the client called `10.40.5.20` and post-failover called `10.40.5.21`, you are comparing **two different endpoints**, not pure route failover.

Run DNS read commands on the exact source when authorized:

~~~bash
getent ahosts svc.corp.example.test
~~~

Or on Windows:

~~~powershell
Resolve-DnsName -Name svc.corp.example.test -Type A
~~~

To isolate routing to **one IP** in lab, TCP tests to the IP separate DNS from dataplane; for HTTPS keep **hostname/SNI/certificate verification**. Never connect to literal IP HTTPS and disable TLS validation to exclude DNS if doing so invalidates the certificate check.

### 12.3. Read-Only HTTPS Preserving Host/SNI

If the endpoint is truly owner-authorized for testing (illustrative placeholders):

~~~bash
curl -sS --connect-timeout 3 --max-time 10 \
  --resolve 'svc.corp.example.test:443:10.40.5.20' \
  -o /dev/null \
  -w 'remote=%{remote_ip} local=%{local_ip} code=%{http_code} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  'https://svc.corp.example.test/health'
~~~

`--resolve` pins the IP for hostname/port **during the test**, preserving SNI/cert hostname verification; it does not prove DNS resolves right automatically. `local_ip` shows the socket address where `curl` runs, **not necessarily the NAT source seen by the server**. `http_code=000` (when no valid HTTP response arrives) is not an HTTP 000 status returned by the server. `time_connect`/`time_appconnect`/`time_total` are cumulative milestones; one passing run does not prove availability.

If the app must use an HTTP proxy, `curl` may honor proxy env vars, making `remote_ip` the proxy and changing partner-visible source identity. Never bypass proxies via `--noproxy` unless policy permits; if an authorized direct test runs, note the path differs from production.

### 12.4. Long-Lived TCP Sessions Need Two-End Telemetry

Lab model (not a production load command):

~~~text
Client opens C1:
   192.0.2.20:50123 -> 10.40.5.20:443/TCP
   Heartbeat request seq=1,2,3,... every 1s

Gateway logs:
   conntrack/session ID = 8f3a (illustrative)
   NAT mapping (if any) + tunnel ownership = A

During controlled change:
   seq gap 2,3,4...?
   TCP retransmission / RST?
   Socket local port remained 50123?
   NAT mapping and firewall state moved to B?

After:
   If client silently reconnects as 192.0.2.20:50300 -> ...
   then C1 did NOT survive, even if app still says connected.
~~~

Ideally the measurement tool explicitly reports **connection_generation** for each TCP connect alongside message sequences. `ss`/`Get-NetTCPConnection` are snapshots that can miss fast resets/reconnects. App logs and packet captures supply corroborating evidence.

### 12.5. UDP and ICMP Are Separate Checks

ICMP `ping` verifies reachability only for traffic subject to its own rate-limits/ACLs; it does not test TCP/443 SNAT state. UDP probes should use an authorized protocol/server, logging request IDs/sequences and timeouts; a UDP datagram getting no reply does not prove a firewall drop if the server isn't configured to reply.

Never run high-rate flood/continuous pings or tweak BFD configs just to “make failover show up”; keep probes rate- and duration-bounded.

## 13. Packet Capture: Matching Inner/Outer and Forward/Return

### 13.1. Choosing Measurement Points

~~~text
C1 Client LAN (inner request: 192.0.2.20 -> 10.40.5.20)
            |
C2 On-prem gateway pre-NAT/pre-IPsec
            |
C3 WAN/Tunnel B outer IPsec/NAT-T (public peer IP/UDP4500 or ESP)
            |
C4 Cloud VPN gateway decrypted inner traffic
            |
C5 Cloud app/server (10.40.5.20)
            |
            +--- reverse path C5 -> C4 -> C3 -> C2 -> C1
~~~

At C3, inner client/destination IPs are **encrypted inside IPsec**, so inner-IP filters see nothing; filter outer peer IP/ESP/UDP 4500 per topology. C4 may not expose raw decrypted packets on managed cloud gateways; substitute flow logs/counters.

### 13.2. Bounded, Authorized Capture Examples

On an authorized Linux endpoint:

~~~bash
# Read traffic metadata only; requires permissions, filters, and retention.
sudo tcpdump -i eth0 -nn -tttt -s 128 -c 100 \
  'host 10.40.5.20 and tcp port 443'
~~~

At the outer IPsec WAN hop (illustrative, filter to actual peers):

~~~bash
# This filter is NOT universal for every IPsec topology.
sudo tcpdump -i eth1 -nn -tttt -s 128 -c 100 \
  'udp port 4500 or ip proto 50'
~~~

`-c 100` bounds packet count yet **does not guarantee stopping after a fixed time** if traffic is idle; use timeouts/supervision per runbook. `-s 128` can capture partial data/metadata; raw PCAPs can expose IP topology, hostnames, and tokens if capturing payloads. Capture only on authorized devices/VRFs/interfaces with proper retention and masking.

### 13.3. Reading Three Key Packet Patterns

**Pattern 1: Forward moved to B, no return**

~~~text
On-prem Tunnel B outbound:  SYN increased
Cloud Tunnel B inbound:    SYN seen
Cloud server:              SYN-ACK sent
On-prem Tunnel B inbound:  no SYN-ACK
~~~

Likely causes: cloud return route still uses A, firewall/NAT state, or mis-placed capture. Inspect cloud routes/flow logs and remote captures; do not claim “cloud picked A” without observing the path.

**Pattern 2: Both directions use B, yet established flow resets**

~~~text
New C2 SYN/SYN-ACK/ACK -> PASS
Existing C1 TCP segment -> RST/drop on gateway B
NAT/conntrack state C1 absent on B
~~~

Strong evidence that **session-state migration** differs from new-connection forwarding. Check 5-tuples and timestamps rather than reading an isolated `RST` flag and blaming a firewall automatically.

**Pattern 3: Small packets OK, large payloads stall**

~~~text
TCP handshake 3-way:         PASS
Small HTTPS health:          PASS
Large response:              retransmits / timeout
VPN backup:                  smaller path MTU / lost ICMP PTB?
~~~

Investigate MTU/MSS/PMTUD, ESP/NAT-T overhead, ICMPv4 Fragmentation Needed/ICMPv6 Packet Too Big, CNI/cloud tunnel encapsulation, and offload artifacts. Never lower MTU or enable mass MSS clamping without measurements.

### 13.4. Missing Packet ≠ Confirmed Drop

Missing packets at one point can result from:

- Wrong interface/VRF, or traffic taking another ECMP next hop.
- NAT rewriting source/port or IPsec encrypting the packet.
- Switch mirror/SPAN omitting one direction, or cloud flow log sampling.
- NIC offloads (GRO/GSO/TSO) or capture ring drops.
- Unsynchronized clocks or mismatched filter.
- Zero live traffic during the observation window.
- SA rekeying resetting dataplane counters or switching SA identifiers.

Before writing “dropped at firewall X”, show **packets arriving before X, absent after X, matching X counters/verdicts/flow logs**, and verify capture placement as far as permitted.

## 14. Convergence Time: Measuring from Event to Recovery Across Milestones

### 14.1. Illustrative Timeline

~~~text
T0 = 10:20:00.000  Primary A fail event (in an approved test)
T1 = 10:20:00.400  Health detection/DPD/BFD notices failure
T2 = 10:20:01.100  Route A withdrawn from control plane
T3 = 10:20:01.350  FIB installs Tunnel B path
T4 = 10:20:01.650  First bidirectional SYN/SYN-ACK via B
T5 = 10:20:02.200  First successful HTTPS response via B
T6 = 10:20:03.000  App error rate returns to baseline
~~~

Timestamps and latencies are completely hypothetical. You can compute:

- Detection delay = `T1 - T0`.
- Control-plane convergence = `T3 - T1` (measuring through FIB).
- Data-plane recovery time = `T4 - T0` (for a new flow).
- Service response recovery = `T5 - T0`.
- App SLO recovery = `T6 - T0`.
- **Longest packet/heartbeat gap** on established session = measured separately on C1, **not** automatically equal to `T4 - T0`.

If cluster clients retry, the first HTTP 200 may return quickly while long-lived C1 reset and background business transactions failed. **Report at least two separate metrics: new-flow recovery and existing-session continuity.**

### 14.2. Comparing Timers Without Simply Summing Them

Timers can include DPD keepalive, BGP hold, BFD detect, failover hold-down, IKE rekey, route dampening, TCP RTO/retransmissions, app deadlines, and LB idle timeouts.

They can **run in parallel** or interact conditionally, rather than adding straight up to RTO. For example, BFD detects in 300 ms while cloud route programming takes 2 s; a TCP session waiting 10 s may survive, while an HTTP client with a 1 s timeout still fails. Measure real timings rather than relying on nominal timer values alone.

### 14.3. Metrics to Publish Post-Test

| Metric | Target | Usage |
| --- | --- | --- |
| `RTO_new_tcp` | New TCP/443 connection | Gap from failure event to first successful new connect |
| `RTO_https` | New HTTPS/health | Time to valid status and TLS |
| `packet_loss_count` | Canary flows | Sequence/message gaps in window |
| `TCP_retransmission_delta` | Long-lived C1 | Ability to recover across path shift; distinct from outage |
| `C1_survived` | Established session | Same 5-tuple/TCP state preserved vs. reset/reconnected |
| `reconnect_attempts` | App client | Reconnects masking transport failure |
| `source_ip_changed` | NAT/partner | Post-failover identity/allowlist |
| `route_wrong_count` | All tested prefixes/VRFs | Wrong more-specific/VRF/PBR |
| `return_path_verified` | TCP/UDP reply flows | Bidirectional cloud/on-prem evidence |
| `service_error_rate/p99` | Workload | User-visible impact during and after event |
| `failback_flap_count` | BGP/HA control | Zero route oscillation when primary recovers |

Include units, timestamps, sample sizes, and confidence; never claim “0 loss” if devices sample metrics every 60 seconds or captures were missing.

## 15. Designing Approved Failover Testing Without Ad-Hoc Disruptive Commands

### 15.1. Four Phases

**Phase A — Baseline (no routing changes):**

1. Collect A/B control/data-plane state, session-sync, and NAT mappings.
2. Run or observe T2/T3/T4 for an authorized canary on the current path.
3. Capture FIB/VRF/PBR and cloud routes both forward and return.
4. Inspect backup B via read-only data/policy and a pre-designed isolated canary.
5. Confirm expected stateful session behavior per vendor/architecture.

**Phase B — Controlled transition (approved change owner only):**

1. Confirm OOB admin, cloud/on-prem, and application owners are online.
2. Use the failover method **designed/approved in the change plan**, not an impromptu “shutdown tunnel A”.
3. Record T0, BGP/BFD/SA states, and FIB updates.
4. Watch A/B counters in both directions, source IP/NAT translations, new flows, and long-lived C1.
5. Stop/roll back immediately upon route leaks, unexpected default routes, unallowlisted source IPs, session loss beyond SLO, or broad impact.

**Phase C — Verification (no further edits):**

1. Read-only new TCP/HTTPS/gRPC PASS via exact route/VRF.
2. Return packets use the right path, firewall/NAT/conntrack mappings valid.
3. Evaluate long-lived session continuity separately: same C1 vs. reconnected C2.
4. Confirm unrelated prefixes/IP families/critical apps kept their routes.
5. Error rate/latency/loss return to baseline; backup has sufficient capacity and MTU.

**Phase D — Failback and change closure:**

1. Follow the change plan (possibly **manual failback** to avoid flapping), rather than letting primary preempt automatically as soon as it links up.
2. Verify A restored, security posture matches, and B stays healthy.
3. Monitor old/new sessions through failback; never assume failback is harmless.
4. Archive evidence, exceptions/risks, and follow-ups; never declare pass without return/NAT/session evidence.

### 15.2. Example Stop Criteria

~~~text
ABORT/ROLLBACK when:
- unexpected 0.0.0.0/0 or more-specific route chooses wrong VPN
- privileged management/OOB degraded
- partner source IP moved outside authorized allowlist
- cloud return path not verified, SYNs do not receive replies
- customer-facing error budget exceeded
- active sessions unexpectedly reset above contract threshold
- backup tunnel drops/MTU failures during canary
- BGP route flap/DPD false-positive beyond agreed limit
- session-sync status unhealthy before controlled transition
~~~

Quantitative thresholds are defined upfront by real system and business owners. **Do not wait for a test's full duration** once clear risk evidence appears.

### 15.3. Distinguish Failover from Failback

A system may fail over cleanly A→B when A drops yet **oscillate A↔B** as soon as A recovers due to link flaps/route dampening/best-path switches. Failback changes routing and session state a second time.

Design should evaluate manual failback, hold-down, hysteresis/stability windows, BGP attributes, and NAT IP continuity; these controls are sensitive config changes and require approval before editing. Measure **route transition counts and app reconnects** across both failover and failback.

## 16. MTU, MSS, and IPsec Faults Causing “Half-Working” Behavior

### 16.1. Why Does Backup VPN Often Have Lower Path MTU Than Primary?

A dedicated link may offer high MTU, whereas a backup IPsec tunnel encapsulates outer IP + ESP/UDP NAT-T, yielding **lower usable MTU**. Without proper MSS/PMTUD, large packets drop while small SYN/TLS pass.

Symptoms:

- Small pings or TCP connect PASS; large HTTP responses/DB replication stall.
- Retransmissions repeat around a specific size.
- ICMPv4 `Fragmentation Needed` or ICMPv6 `Packet Too Big` fails to reach the sender due to firewalls.
- Some apps show TCP segmentation offload differences in host captures.
- Failures appear only after failing over to B and vanish upon returning to A.

### 16.2. Testing MTU Without Breaking Production

In an authorized lab/endpoint, step sizes from small to large across both directions and IP families, recording **DF/ICMP PTB and packet bytes** rather than guessing MTU.

Linux supports options like `ping -M do` for non-fragmented IPv4 in many iputils builds; payload bytes plus IP/ICMP headers and tunnel overhead must be tracked rather than picking an arbitrary number and calling it exact path MTU. Windows `ping -f -l` uses different size semantics. Follow tool/version docs and source routes, never flood, and never use ICMP alone to conclude HTTPS has sufficient MTU.

If TCP MSS clamping/MTU tuning is needed, design a scoped change with rollback and verify all paths; never lower interface MTUs broadly.

### 16.3. Networks/Firewalls May Block Necessary ICMP

ICMP “Fragmentation Needed” and IPv6 Packet Too Big drive PMTUD. Blocking all ICMP on firewalls can blackhole large packets. Still, large-packet failures can also come from app/backpressure/proxies; gather capture/PMTU evidence rather than opening ICMP to all sources unconditionally. Security owners govern ICMP types, directions, and scope.

## 17. Route/ACL Faults Where “Path A Works, Path B Fails”

### 17.1. Wrong Traffic Selectors or Phase 2 Policy

IPsec tunnel B has an SA, yet selectors cover only `192.0.2.0/24 ↔ 10.40.0.0/16` while another source prefix (e.g., `198.51.100.0/24`) was omitted. Canary from `192.0.2.20` PASSES while production from the other source FAILS. Record **all critical prefixes** and inspect B's traffic selectors, pre-encryption NAT, and IPsec policy ordering.

### 17.2. Different VRF or Firewall Zone on Tunnel B

Both A and B advertise the same CIDR, yet B binds to a different zone/VRF, PBR flow, or ACL deny, so route lookup looks right while the firewall drops traffic. Check **effective rule hit counters** for the exact 5-tuple and direction. Aggregate `deny` logs from the same minute do not prove a match for your request.

### 17.3. More-Specific Stale Route

BGP aggregate `10.40.0.0/16` uses B while static `10.40.5.0/24` via A stays active. Longest prefix prefers `/24` → blackhole. Run **exact-IP FIB lookups** in the source VRF and cloud return rather than looking only at BGP learned prefixes.

### 17.4. Asymmetric Routing with Stateful Firewalls

Forward takes B while cloud returns via A; different stateful appliances drop replies due to missing state/anti-spoofing/reverse-path filtering. In some networks, asymmetric routing is intentional with shared firewall state; never call all asymmetry absolutely broken. Prove **whether the architecture permits it** and check actual state/return paths.

### 17.5. Different SNAT Rule Causes Partner Rejection

B uses a different NAT pool/source; partner firewalls drop client TCP handshakes or upstream returns HTTP 403. Compare public identities and logs with the exact partner rather than testing generic Internet. If SNAT source changes, established sessions cannot preserve their 5-tuple; apps must reconnect on a new allowlisted flow.

### 17.6. BGP Peer Still Up Despite Forwarding Blackhole

When the primary underlay drops one way, the BGP control session may stay up via another path or stale policy. BFD/health checks do not verify specific app targets; route withdrawal may lag or not happen. Collect synthetic app probes + packet counters + route/FIB evidence; never treat `Established` as SLO.

### 17.7. Asymmetric IPsec SA Counters

Encrypt counters rising while decrypt counters stay flat can stem from remote not replying, different selectors/policies, asymmetric paths, anti-replay/auth failures, capture/counter resets, or one-way traffic. Base conclusions on **both gateways and SA generations**.

### 17.8. State Loss on HA Firewalls or NAT

After B becomes active, new TCP/443 PASSES while established C1 resets; HA sync failed to replicate NAT mappings or connection state. Inspect session-sync errors, NAT entry continuity, TCP 5-tuples/sequences, vendor capabilities, and app behavior. **Never flush session tables** to prove state sync is broken; flushing itself induces an outage.

### 17.9. Overlapping Subnets and Local Routes Beating VPN

A local subnet/connected route or Docker/Kubernetes bridge collides with a cloud prefix. Post-failover, changed metrics or PBR let the connected route beat VPN. Read IPAM/VPN prefixes and exact destination lookups from **the failing source** before touching DNS.

### 17.10. Reply Path Traversing a Different NAT Gateway

Forward uses VPN B, yet cloud routing/policy sends replies through a public NAT gateway or different firewall, altering source/dest tuples and state; TCP fails. Inspect cloud subnet routes, effective next hops, NAT/firewall paths, and partner app logs.

## 18. Checklist Catching Policy-Validity vs. Outcome Confusion

### 18.1. Frequently Misused Evidence

| Hasty judgment | Why insufficient | Needed additional evidence |
| --- | --- | --- |
| `IKE/IPsec UP` so VPN is healthy | SA exists without verified route/allowed traffic | Selectors + per-direction counters + test flow |
| `BGP Established` so failover finished | Best route/FIB/return may be wrong | Exact-VRF route lookup + capture + cloud reply |
| `Default route OK` so all services work | More-specific route/PBR may win | Lookup for exact destination |
| `Ping PASS` so old TCP survived | ICMP is a separate flow, ignores TCP NAT state | Long-lived C1 TCP 5-tuple/seq/heartbeat |
| `New curl PASS` so session continuity PASSED | `curl` creates new C2 | C1 state/retransmits, zero-reconnect proof |
| `Gateway B shows encrypted bytes` so reply OK | Outbound counter only | Decrypt/return/remote logs |
| `HA synchronized` so zero TCP resets | Sync scope/protocol/lag may miss flows | C1/NAT mappings and vendor support |
| `Server 403` is a route fault | HTTP already reached app/WAF | Public source IP/auth/allowlist |
| `SA counters reset` means tunnel down | Rekey/SA generation rotated | Compare SA lifetimes, peer events |
| `One traceroute` shows path for all flows | ECMP hashing/ICMP handling differs | Flow-aligned route/packet evidence |
| `Backup VPN uses UDP4500` suffices | App DNS/TCP/TLS has more layers | 5-tuple test + route/ACL/MTU |
| `No SYN in capture` means firewall dropped | Wrong interface/NAT/ESP/capture loss | Right tap/peer logs/filter completeness |
| `RTO=0 because site reloaded` | App reconnect masked transport gap | Connection generations, p99, error window |
| `No drop logs` means zero drops | Logging disabled/sampled/retention gaps | Multi-point counters and captures |
| `Backup canary PASS` means prod safe | Canary VRF/NAT/ACL differs from prod | Scope comparison, policy parity, impact risk |

### 18.2. A Good Backup Path Must Preserve Security Policy

A working route must not only “connect” but also carry traffic through **the right inspection points, firewall zones, logging/auditing, and egress identity**. Never “solve an outage” by leaking routes past IDS/NGFW, split-tunneling internal traffic onto the Internet, or opening broad `any:any` firewall rules on backup. If B's security posture does not match A's, **halt before shifting production traffic** and report the gap to the owner.

## 19. Scenario A — Backup BGP Peer B Established, Specific Route Still Uses A

**Context:** After Tunnel A fails, BGP B is `Established` and aggregate `10.40.0.0/16` routes via B. Only app `10.40.5.20:443` still times out.

~~~text
10.40.0.0/16 via Tunnel B (BGP)
10.40.5.0/24 via Tunnel A (static, stale)
~~~

**Verification:** Read FIB for `10.40.5.20` in the source VRF; `/24` beats `/16` regardless of metric via longest-prefix match. Compare A/B SA counters and remote routing. **Conclusion:** Backup BGP has the route, yet data-plane flows still hit stale next hop A. Never delete production static routes before the owner confirms tracking and rollback.

## 20. Scenario B — Request Goes via B, SYN-ACK Returns via A

**Context:** TCP SYN from `192.0.2.20` to `10.40.5.20:443` reaches cloud over Tunnel B, yet SYN-ACK follows cloud return routing back over failed Tunnel A.

**Verification:** Bidirectional BGP advertisements, cloud route to the **post-NAT** real source, SA encrypt/decrypt counters, and C1–C5 TCP captures. With stateful firewalls, check zone/session ownership. **Conclusion:** Forward route B is right yet **return path is wrong**; cannot call backup healthy.

## 21. Scenario C — New HTTPS PASSES, Existing SSH/DB Sessions FAIL

**Context:** A new `curl` post-failover returns 200; SSH and DB TCP connections opened before the event all reset.

**Verification:** Separate C1 (before) and C2 (after) by source port/5-tuple/connection generation. Inspect A/B NAT/conntrack, HA state-sync status, and TCP RST/retransmissions. **Conclusion:** New-flow recovery PASSES, **session continuity FAILS**. Never report zero disruption based on C2.

## 22. Scenario D — Gateway B Changes Public NAT IP

**Context:** Partner API allowlists only `198.51.100.72` (A); post-failover B SNATs to `198.51.100.73` and partner times out or returns 403.

**Verification:** NAT rules/mappings, partner firewall logs, routes/VRFs, and HTTP proxy identity if present. A public site returning HTTPS 200 does not prove partner allowance. **Conclusion:** Backup routing works yet egress source is unpermitted; never open `any:any` or disable WAF.

## 23. Scenario E — BFD/DPD False Positives Trigger Flapping

**Context:** Underlay Internet jitter or high gateway CPU causes missed BFD/DPD packets, bouncing routing A↔B continuously even though physical links never dropped.

**Verification:** Device event timestamps, BFD/DPD intervals, BGP last-down, interface errors, underlay jitter, FIB transitions, and client reconnects. **Conclusion:** Overly “fast” detection can hurt availability. Tune detection/hysteresis per SLO and approval rather than slashing timers solely to benchmark low RTO.

## 24. Scenario F — Failback Is More Dangerous Than Failover

**Context:** Tunnel A recovers and preempts B; A drops again 20 seconds later, causing repeated A→B→A→B cycles. New requests mostly succeed while long-lived gRPC streams break.

**Verification:** Route/HA transition counts, TCP connection generations, BGP route stability, state-sync lag, and app errors. **Conclusion:** Failback is a distinct path-transition event; evaluate manual failback/stability windows per design rather than assuming automatic preemption won't drop state.

## 25. Scenario G — Backup VPN MTU Is Lower, Small Requests OK

**Context:** TCP handshake and small HTTPS health pass via B, while large responses time out with retransmissions.

**Verification:** ESP/NAT-T overhead, PMTU/MSS, ICMP Fragmentation Needed or IPv6 Packet Too Big, packet sizes/captures, and app/storage latency; run size-bounded lab tests. **Conclusion:** Possible PMTU black hole, insufficient to assert from one large request alone; never alter MTU globally.

## 26. Scenario H — Active-Active ECMP Loses State on Rehash

**Context:** Tunnels A/B distribute flows by hash. When A drops, flows previously on A shift to B, yet firewall B lacks session/NAT state.

**Verification:** Per-flow path/5-tuple, ECMP hash, gateway state sync, TCP resets, and return hashing. One traceroute via B does not represent all flows. **Conclusion:** ECMP convergence does not imply TCP session preservation.

## 27. Scenario I — Graceful Restart Retains Stale Routes

**Context:** BGP GR keeps route A in the FIB even though the primary data plane is down; cloud B is UP yet packets to A blackhole until the stale timer expires.

**Verification:** Graceful restart/stale route flags, BGP last-down, route withdrawal/FIB timestamps, SA drops, and app probe gaps. **Conclusion:** Route retention can prolong outages when the data plane actually fails. Change GR/health policies only after design review.

## 28. Scenario J — IPsec SA B Is UP, Covers Only One Source

**Context:** Canary from `192.0.2.20` PASSES, traffic from another subnet fails. Tunnel B's CHILD_SA has only selector `192.0.2.0/24 ↔ 10.40.0.0/16`.

**Verification:** SA selectors, post-NAT source IP, VRF, firewall zones, routes, and counter deltas per source prefix. **Conclusion:** One canary cannot prove backup serves all sources. Build a matrix of critical prefixes/ports.

## 29. Scenario K — Cloud Spoke Routing Diverges from Backup VPN Path

**Context:** Cloud VPN/BGP B is UP and the first VPC/VNet/attachment PASSES; another spoke subnet FAILS.

**Verification:** Effective subnet/hub/TGW/VWAN/Cloud Router routes, route propagation/UDRs, cloud firewall/NSG/NACL, source/return prefixes, and NAT state. **Conclusion:** Cloud tunnel UP does not prove every spoke route is right. Cloud team must supply flow/route evidence for the failing subnet.

## 30. Scenario L — Existing gRPC Reconnects Mask Transport Drops

**Context:** App UI still says “connected” after A→B, yet the gRPC connection changed source port, streams restarted, and some messages re-sent.

**Verification:** Pre/post TCP 5-tuples, `connection_generation`, HTTP/2 `GOAWAY`/`RST_STREAM`, gRPC stream IDs, message sequences/acks, and dedup logs. **Conclusion:** App-level recovery succeeded yet the **old transport session did not survive**; report both metrics separately.

## 31. Scenario M — Canary FAILS: Halt Before Shifting Production

**Context:** Canary VRF is set to use B; SYN appears at on-prem B outbound and cloud receives it, yet reply routing is wrong so no SYN-ACK reaches the client.

**Safe handling:** Do not cut A. Document source/VRF/5-tuple, tunnel counters, and cloud return route; hand off to owner, keep baseline intact, and re-run canary once authorized. **Conclusion:** Halting controlled failover due to a failing preflight is the right system-protection decision.

## 32. Scenario N — Windows Split Tunnel Shifts to Full Tunnel

**Context:** Pre-failover, only `10.40.0.0/16` used VPN. Once B is selected, default or `0.0.0.0/1` and `128.0.0.0/1` accidentally pull Internet traffic via VPN B; internal HTTPS PASSES yet SaaS fails allowlists/latency.

**Verification:** Windows `Get-NetRoute`/`Find-NetRoute` for **both public and private destinations**, DNS/NRPT, source IP, VPN vendor policy, and proxy. **Conclusion:** Failover **failed routing and security criteria** despite internal reachability PASSING. Roll back via owner rather than editing user routes randomly.

## 33. Quick Conclusion Reference Table

| Observation | Priority inspection | Prohibited conclusion |
| --- | --- | --- |
| Tunnel B UP, BGP Established, TCP FAIL | FIB/VRF/PBR, selectors, ACL, and return | Data plane is healthy |
| `/24` via A remains, `/16` via B | More-specific stale route | B automatically beats A |
| SYN uses B, reply uses A | Cloud/on-prem reverse route, stateful NAT | DNS is wrong |
| New C2 PASS, existing C1 resets | HA state sync/NAT 5-tuple | Zero session loss |
| B uses different public IP than A | Partner allowlist, egress identity | Tunnel B is dead |
| Continuous BFD flaps | Underlay jitter/CPU/timers | App server is broken |
| Primary recovers, A↔B oscillates | Failback/hysteresis/hold-down | Failover is finished |
| Small HTTP PASS, large stalls | PMTU/MSS, ICMP PTB, app capacity | All payloads pass |
| One ECMP flow good, another fails | Flow hashing/state ownership | Both tunnels are dead |
| BGP GR holds stale route | FIB programming/forwarding state | BGP session proves recovery |
| Canary source A PASS, source B FAIL | Traffic selector/NAT/ACL scope | Entire backup VPN is ready |
| Cloud spokes behave differently | Per-subnet route/attachment/firewall | Entire cloud VPN is down |
| SA counters reset near rekey | SA generation, clocks, and packet evidence | Guaranteed outage |
| Windows Internet shifts egress | Split/full tunnel route leak | Backup routes never affect policy |
| App gRPC auto-reconnects | TCP state vs. app recovery | Old connection survived |
| Canary B lacks return | Failover-readiness gate | Must cut primary to verify |

## 34. Failover and Session-Continuity Verification Report Template

All values below are **hypothetical**, not real system state. Use this template to force separating **routing, data plane, and stateful connections**.

~~~yaml
incident_id: NET-VPN-HYBRID-20261208-009
lesson: "Verifying Failover Without Misrouting or Dropping Stateful Connections"
status: investigating
change_control:
  change_id: "CHG-EXAMPLE-009"
  approved: "unverified"
  oob_management_access: "unverified"
  rollback_procedure: "requires owner confirmation"
  abort_owner: "on-prem network on-call"
  test_level: "baseline / canary / controlled failover"
timeline:
  baseline_at: "2026-12-08T10:15:00+07:00"
  failure_event_t0: "not yet occurred in example"
  detection_t1: "not yet measured"
  route_convergence_t2: "not yet measured"
  first_bidirectional_tcp_t3: "not yet measured"
  first_https_response_t4: "not yet measured"
  application_slo_recovery_t5: "not yet measured"
  clock_offset_between_devices: "unverified"
topology:
  primary: "Tunnel A / WAN1"
  standby: "Tunnel B / WAN2"
  shared_failure_domain: "needs checking"
  ha_mode: "active-passive/active-active; unverified"
  session_sync: "supported? status? mapping sync? unverified"
  on_prem_vrf: "PROD"
  source_client: "192.0.2.20"
  destination_fqdn: "svc.corp.example.test"
  destination_ip: "10.40.5.20"
  destination_protocol_port: "TCP/443"
  ip_family: IPv4
routing:
  on_prem_prefix_before: "10.40.0.0/16 via Tunnel A"
  on_prem_prefix_expected_after: "10.40.0.0/16 via Tunnel B"
  exact_destination_fib: "not yet read"
  more_specific_routes: "not yet checked"
  pbr_and_vrf: "not yet checked"
  cloud_return_route_to_source: "not yet read"
  default_route_expected: "WAN local"
  default_route_after: "not yet measured"
  bgp_and_bfd_status: "not yet recorded"
  bgp_gr_stale_routes: "not yet checked"
ipsec:
  ike_child_sa_a: "not yet recorded"
  ike_child_sa_b: "not yet recorded"
  traffic_selectors: "not yet compared"
  dpd_and_rekey_events: "not yet compared"
  tunnel_a_encrypted_decrypted_delta: "not yet measured"
  tunnel_b_encrypted_decrypted_delta: "not yet measured"
policy_and_state:
  firewall_zone_forward: "unverified"
  firewall_zone_return: "unverified"
  nat_rule_before: "unverified"
  nat_rule_after: "unverified"
  public_source_before: "unverified"
  public_source_after: "unverified"
  partner_allowlist: "not yet cross-checked"
  existing_conntrack_c1: "not yet measured"
  state_sync_for_c1: "not yet measured"
tests:
  backup_canary_tcp_new: "NOT_TESTED"
  backup_canary_https_readonly: "NOT_TESTED"
  reverse_path: "NOT_VERIFIED"
  tcp_c1_opened_before: "NOT_STARTED"
  tcp_c1_survived: "UNKNOWN"
  tcp_c1_rst_or_retransmits: "not yet measured"
  app_reconnect_generations: "not yet measured"
  tcp_c2_opened_after: "NOT_TESTED"
  grpc_or_udp_session: "if required by application"
  large_payload_and_mtu: "not yet measured"
  failback_stability: "not yet measured"
  route_policy_and_security_equivalent: "unverified"
acceptance:
  forwarding_via_b: true
  return_via_b_or_approved_symmetric_design: true
  no_unintended_default_route_change: true
  no_unauthorized_public_source_ip: true
  session_continuity_required: "must lock per contract and application"
  new_connection_rto_ms_max: "set per real SLA"
  application_error_budget: "set per real SLO"
  failback_flaps_max: 0
observed:
  - "No controlled failover results yet; educational template"
hypotheses:
  - "Stale more-specific route may keep traffic on A"
  - "Cloud return route may still point via A"
  - "NAT/conntrack mappings may not sync between A and B"
not_proven:
  - "C1 TCP session survival not yet proven"
  - "Partner-received source IP post-failover not yet measured"
  - "Real FIB at both ends not yet read"
next_actions:
  - "Read baseline RIB/FIB, selectors, route policy, NAT/state sync"
  - "Test canary via B without cutting production path"
  - "Proceed to controlled transition only with approval/OOB/rollback"
  - "Measure old/new connections and return path separately"
changes_made: "Did not cut tunnels, did not flush conntrack, did not change firewalls"
owners: "on-prem network, cloud network, VPN/firewall, application SRE"
security:
  include_psk_or_private_key: false
  pcap_and_route_logs: "restricted RBAC/retention"
~~~

In real usage, replace hypothetical values with **timestamped logs/counters, device/VRF/SA identifiers, real source IP:port, and inspection points**. Unverified fields must stay `UNKNOWN` or `NOT VERIFIED`, never marked `PASS`. Never put PSKs, IKE keying material, private keys, secrets, raw PCAPs, or sensitive session maps into unauthorized tickets.

## 35. Practice Exercises and Guided Answers

### Exercise A — Does “BGP Established” Prove Path B Is Alive?

**Prompt:** Peer B is Established yet API TCP/443 times out. **Answer:** Not yet; check FIB/VRF lookups, bidirectional IPsec selectors/counters, firewalls/NAT, and TCP/HTTPS responses.

### Exercise B — More-Specific Route

**Prompt:** `10.40.0.0/16` via B metric 10, `10.40.5.0/24` via A metric 1000. What does IP `10.40.5.20` pick? **Answer:** `/24` via A while active; prefix length beats metric.

### Exercise C — Wrong Return Path

**Prompt:** SYN reaches cloud via B, SYN-ACK returns via broken A. **Answer:** TCP fails to complete; inspect cloud return routing to post-NAT source and stateful policies.

### Exercise D — Old vs. New Session

**Prompt:** New `curl` returns 200, old SSH session C1 resets. **Answer:** New-flow PASS, C1 continuity FAIL; never report “zero loss”.

### Exercise E — Unsynced NAT State

**Prompt:** Gateway B lacks NAT mapping for C1, and the post-translation TCP 5-tuple changes. **Answer:** Established TCP is unlikely to survive; check HA state sync, reverse NAT, and app reconnect.

### Exercise F — Partner Allowlist

**Prompt:** Public EIP A is allowlisted while B has a different EIP; generic Internet still PASSES. **Answer:** Check partner-observed source, NAT/proxy identity, and ACLs rather than opening broad allows.

### Exercise G — BFD Flap

**Prompt:** Underlay jitter causes BFD to mark A down/up continuously. **Answer:** Measure CPU/latency/loss and BGP transitions; review timers/hysteresis with owner instead of shrinking intervals further.

### Exercise H — Failback

**Prompt:** A recovers and automatically preempts B, then dies 20 s later, making gRPC reconnect. **Answer:** Multiple transitions occurred; track state, failback stability/manual policy, and SLO.

### Exercise I — MTU

**Prompt:** TCP handshake PASSES, large response stalls over B. **Answer:** Investigate PMTU/MSS/ESP/NAT-T/ICMP PTB and app storage, not just BGP.

### Exercise J — ECMP

**Prompt:** One ECMP flow fails while another works. **Answer:** Per-flow hashing and gateway/NAT session ownership differ; do not infer all of B is broken.

### Exercise K — Stale Route

**Prompt:** GR keeps A in the FIB while A passes no packets. **Answer:** Check stale lifetime, BGP withdrawal/FIB installation, and app RTO; retaining control routes can blackhole traffic.

### Exercise L — Source Selector

**Prompt:** Canary subnet X PASSES, subnet Y FAILS on B. **Answer:** Compare CHILD_SA selectors, pre-IPsec NAT, firewall zones, PBR, and reverse routes per source.

### Exercise M — Windows Split/Full

**Prompt:** After switching tunnels, Windows Internet goes through the VPN even though only internal access was intended. **Answer:** Inspect default/`0/1+128/1`/more-specific routes, metrics, and VPN policy; this may be a route leak.

### Exercise N — SA Rekey

**Prompt:** SA counters reset to 0 while TCP C1 transfers continuously. **Answer:** Check SA generation/rekey timestamps rather than declaring the tunnel down from a counter reset.

### Exercise O — RTO

**Prompt:** T0 failure=0, B FIB=1.5 s, new TCP=2 s, HTTPS=2.7 s. **Answer:** New TCP RTO 2 s, HTTPS RTO 2.7 s; C1 continuity unknown.

### Exercise P — gRPC Reconnect

**Prompt:** App claims “connected”, yet TCP source port changed after failover. **Answer:** It likely reconnected; inspect connection generation/stream IDs/message sequences to confirm old-session loss.

### Exercise Q — Canary B FAILS

**Prompt:** Canary via B gets no reply, and on-call wants to cut A to test. **Answer:** Halt; measure cloud return/ACL/NAT and fix with approval before production transition.

### Exercise R — Changing Multiple Variables

**Prompt:** Wanting to change BFD, BGP, MTU, NAT, and firewalls simultaneously for “good failover”. **Answer:** No; destroys causal attribution and raises outage/security risk. Measure baseline, pick one hypothesis, canary, and rollback.

### Exercise S — Evidence Security

**Prompt:** On-call wants to paste PSKs/IKE SA keys and full PCAPs into a public ticket. **Answer:** No. Redact logs and store secrets and PCAPs under proper RBAC/retention.

### Exercise T — Policy-Compliant Failover

**Prompt:** Internal HTTPS PASSES via B yet traffic bypasses mandatory NGFW inspection. **Answer:** Fails acceptance criteria; backup must preserve routing *and* security posture per design.

## End-of-Session Verification Checklist

1. Are **owner, approval, change window, OOB, rollback, and abort triggers** in place?
2. Were exact source/destination IP:port, FQDN, protocol, VRF, and timestamp verified?
3. Were **both forward and reverse paths** A/B and all stateful hops drawn?
4. Were IKE/CHILD_SA, traffic selectors, DPD/BFD, BGP sessions, and SA rekeys read?
5. Were RIB **and FIB** checked for exact destination, more-specific routes, PBR/ECMP?
6. Were split/full-tunnel route leaks altering default Internet paths avoided?
7. Was traffic via B proven with **bidirectional encrypt/decrypt counters and logs**?
8. Were cloud per-subnet routes, firewalls/ACLs, and return routes to post-NAT sources checked?
9. Were public source/partner allowlists and policy inspection on B verified?
10. Were **new canary C2** separated from **pre-failover established C1**?
11. Were C1 5-tuple, RST/retransmits, NAT mappings, and HA state synchronization tracked?
12. Were app reconnects/HTTP2/gRPC stream restarts counted separately from TCP continuity?
13. Were large payloads/MTU/MSS/PMTUD tested when moving from dedicated circuits to VPN?
14. Were detection, control convergence, FIB, first TCP/HTTPS success, and app SLO measured separately?
15. Were clock offsets, sampling gaps, SA generations, and capture-drop stats recorded?
16. Were nested CNI/host/VM source routes compared where traffic originates inside overlays?
17. Were `ping`/single `traceroute` avoided as substitutes for TCP/HTTPS flows and return proof?
18. Did you stop immediately if backup canary FAILED or unrelated traffic routes/policies broke?
19. Were **failback/route flaps** considered and restored primary verified safely?
20. Does the report contain **observed/hypothesis/not proven**, evidence, owners, and next safe check?

## Key Takeaways

**Failover is verified only when the new path carries the right traffic under the right policy and returns responses to the application — not merely when VPN/BGP reports UP.** BGP convergence, route/FIB, IPsec data plane, and application recovery are distinct milestones. Measure **new TCP/HTTPS recovery** separately from **existing-session continuity**: an open TCP/UDP/gRPC flow needs matching 5-tuple, NAT/conntrack, and stateful firewall/return routing; app auto-reconnect does not mean the old session survived. Before controlled failover, prefer baselines and approved canaries measuring both directions; if backup routing, security posture, or return paths fall short, **stop before cutting primary**. Every change needs an owner, evidence, scope, canary, and rollback — never misroute traffic or wipe state merely to prove failover.
