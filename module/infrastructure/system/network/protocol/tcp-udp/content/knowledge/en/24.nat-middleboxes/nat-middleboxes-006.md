# UDP Hole Punching and Introduction to STUN, TURN, and ICE

Two devices behind NAT typically cannot actively send UDP directly to each other's private addresses. Each device only knows its own internal address, while NAT creates mappings between internal and external addresses/ports. **UDP hole punching** helps two peers create matching UDP mappings by exchanging information via a signaling server and then sending packets outbound nearly simultaneously. If the NAT and firewall permit it, packets from the other peer can enter the opened mapping.

Three protocols/mechanisms commonly work together to establish peer-to-peer media or data connections:

- **STUN** helps an endpoint discover the address/port observed by a server on the public side and perform connectivity checks.
- **TURN** allocates a public relay address to forward packets when direct connections are not feasible.
- **ICE** gathers candidates, tests candidate pairs, and selects the best working path, typically preferring a direct path and falling back to a relay when needed.

STUN does not guarantee NAT will let a peer through; hole punching does not work with every NAT type; TURN requires relay infrastructure and bandwidth; ICE coordinates path probing and selection. Understanding each piece's distinct role helps diagnose video calls, voice, games, or P2P apps that fail to establish media.

After this lesson, you will be able to:

- Describe how NAT creates UDP mappings and filtering state.
- Explain the UDP hole punching sequence between two peers with a signaling server.
- Distinguish STUN server-reflexive candidates, TURN relay candidates, and host candidates.
- Describe how ICE gathers candidates, checks candidate pairs, and nominates a path.
- Identify scenarios where hole punching can fail and when TURN is needed.
- Read STUN Binding, ICE connectivity checks, and packet flows in Wireshark.
- Diagnose NAT traversal failures using ICE logs, TURN counters, and captures at appropriate points.

## 1. Why is it hard for two peers behind NAT to connect directly?

### 1.1. Private addresses are not directly routable on the Internet

A device on a home or enterprise network typically uses a private address, such as `192.168.1.20:50000`. The NAT router changes the source address/port as packets leave for the Internet. An external server may observe a public address such as `198.51.100.25:62000`.

```text
Peer A                                  NAT A                    Internet
192.168.1.20:50000  -- UDP packet -->  198.51.100.25:62000  ------------>
```

Peer B cannot send packets directly to `192.168.1.20:50000` because that private address only has meaning within A's network. B needs a public address and port that NAT A maps to A's endpoint.

### 1.2. NAT creates mapping and filtering state

When a device sends UDP outbound, NAT typically creates a mapping between the internal endpoint and an external endpoint. Return packets can be permitted inbound based on NAT's filtering policy.

Two concepts must be separated:

- **Mapping behavior:** which public address/port NAT picks for an internal endpoint, and whether it keeps that mapping when the endpoint sends to different destinations.
- **Filtering behavior:** packets from which external addresses/ports NAT permits into the created mapping.

For example, one NAT may keep the same public mapping for multiple destinations while only permitting packets inbound from addresses the internal peer has contacted. Another NAT may create different public mappings per destination or only permit packets from the exact address and port previously contacted.

Older terms like "full-cone," "restricted-cone," and "symmetric NAT" appear often in popular docs, yet they do not fully describe all modern NAT behaviors. When analyzing, examine the specific mapping and filtering behaviors rather than relying solely on a label.

### 1.3. Why can outbound packets open the path for inbound packets?

Many NATs create state when an internal endpoint sends packets outward. Once A sends UDP to B, NAT A may permit matching packets from outside back into A's mapping. UDP hole punching exploits this stateful behavior: both A and B send packets outward to each other's public addresses within a coordinated window.

If filtering policies allow the peer's packets into the created mappings, both directions can begin exchanging directly. If NAT forbids it, mappings change per destination, or firewalls block UDP, the direct path may fail.

## 2. How does UDP hole punching work?

### 2.1. Components

A basic model has three types of components:

- Peer A and Peer B, each behind a NAT.
- A signaling server to exchange session info and candidates between the two peers.
- A STUN server for each peer to discover the public address/port observed by the server.

The signaling server does not necessarily relay media. It only helps both peers exchange coordination info such as session IDs, candidates, credentials, and setup state.

### 2.2. General sequence

```text
Peer A             NAT A          Signaling/STUN          NAT B             Peer B
  |                  |                   |                  |                 |
  |-- STUN Binding ->|------------------>|                  |                 |
  |<-- mapped addr --|<------------------|                  |                 |
  |                  |                   |                  |<-- STUN Binding-|
  |                  |                   |----------------->|-- mapped addr ->|
  |                  |                   |                  |                 |
  |-- candidate A ----------------------->|<---------------- candidate B -----|
  |                  |                   |                  |                 |
  |<---------------- signaling exchanges candidates ------------------------->|
  |                  |                   |                  |                 |
  |-- UDP probe ---->|----------------------------------------------->|       |
  |                  |<--------------------------------------- UDP probe |       |
  |<================ direct UDP if NAT permits ==============================>|
```

Walkthrough:

1. A sends UDP to the STUN server. NAT A creates a mapping; the STUN server replies with the public address/port it sees.
2. B does the same to discover its public address/port.
3. A and B send candidates to the signaling server; the server relays candidates and ICE info to the other peer.
4. Both peers send connectivity checks/probes to each other's candidates. Outbound packets create or update NAT state according to device behavior.
5. If packets from the other peer are allowed through NAT and bidirectional replies succeed, a direct candidate pair can be selected.

In real ICE, connectivity checks are STUN Binding requests/responses carrying credentials and transaction state, not just arbitrary UDP packets. Both peers can send checks concurrently and test multiple candidate pairs.

### 2.3. Why send nearly simultaneously?

If A sends a packet to B first, NAT A can open state for A's mapping. B also needs to send a packet to A's public candidate to create matching state on NAT B. When both sides send during the same check phase, the chance of packets passing through NAT filtering state is higher.

Mapping lifetime is limited. If a peer waits too long, NAT may expire the mapping. Applications usually send connectivity checks or appropriate keepalives to maintain state while the session is active.

### 2.4. An address example

Suppose:

| Component | Internal Address | Observed Public Address |
|---|---|---|
| Peer A | `10.0.0.10:40000` | `203.0.113.10:51000` |
| Peer B | `192.168.1.30:42000` | `198.51.100.20:62000` |

The STUN server sees A at `203.0.113.10:51000` and B at `198.51.100.20:62000`. Both peers exchange these addresses via signaling. A sends UDP to `198.51.100.20:62000`; B sends UDP to `203.0.113.10:51000`.

If NAT A and NAT B preserve compatible mappings for the peer destinations and filtering allows incoming packets, the two peers can communicate directly. Addresses in the example are illustrative addresses from documentation-reserved ranges, not real host addresses.

## 3. STUN: public address discovery and connectivity checks

### 3.1. What does STUN do?

**STUN (Session Traversal Utilities for NAT)** is a protocol enabling an endpoint to learn the transport address/port observed by a STUN server when a request arrives. The client sends a STUN Binding request; the server returns a Binding success response containing the source address it observed, usually via the `XOR-MAPPED-ADDRESS` attribute.

STUN also provides connectivity testing mechanisms and is used by ICE during connectivity checks. STUN does not by itself carve paths through every NAT, does not relay media, and does not guarantee the observed address will work with another peer.

### 3.2. Binding request/response

A simple Binding transaction:

```text
STUN client                         STUN server
     |                                  |
     |--- Binding Request ------------>|
     |                                  | read packet source address
     |<-- Binding Success Response -----|
     |    XOR-MAPPED-ADDRESS            |
     |                                  |
```

The response reports the source address/port observed by the server. If the client is behind NAT, this is typically the public address/port of the mapping used for the path to that STUN server.

STUN messages have a header, message type, message length, magic cookie, and transaction ID. Attributes carry information such as XOR-MAPPED-ADDRESS, USERNAME, MESSAGE-INTEGRITY, FINGERPRINT, or other transaction-specific attributes.

### 3.3. A STUN address is not always a usable peer candidate

The public address seen by the STUN server was created along the path from the client to that STUN server. A NAT with destination-dependent mapping may use a different public port when the client sends to a peer at a different address. Thus, a mapped address from STUN is not a guarantee that the same public endpoint will work on the peer-to-peer path.

This is one reason ICE must test actual candidate pairs rather than exchanging a single STUN address and assuming connectivity is ready.

### 3.4. STUN in ICE

When ICE performs a connectivity check, a STUN Binding request is sent over a candidate pair. The request contains ICE authentication info such as username fragments and MESSAGE-INTEGRITY per ICE/STUN rules. Valid responses let the agent confirm a bidirectional path and update candidate pair state.

STUN in ICE serves to test paths and authenticate peers at the protocol level. It differs from a simple STUN Binding request used solely to discover a mapped address.

## 4. TURN: relaying when direct paths fail

### 4.1. Why is TURN needed?

Hole punching can fail when:

- NAT creates different mappings per destination address/port.
- Filtering permits packets only from previously contacted endpoints and the two sides' behaviors are incompatible.
- One or both sides sit behind CGNAT or multiple NAT layers with restrictive policies.
- Firewalls block UDP or allow only specific ports/destinations.
- Corporate networks, public Wi-Fi, or carriers restrict peer-to-peer traffic.
- Mappings expire or change during setup.

When no direct candidate works, **TURN (Traversal Using Relays around NAT)** provides a public relay. Each peer connects to a TURN server; the server forwards data between the two allocations/peers per granted permissions.

### 4.2. TURN allocations and relay addresses

The client sends a TURN Allocate request. The TURN server allocates a **relayed transport address** that other peers can send packets to. The client shares this relay candidate via signaling/ICE.

Relayed path:

```text
Peer A ---- UDP/TCP/TLS ----> TURN server <---- UDP/TCP/TLS ---- Peer B
             allocation        forwarding        allocation
```

The TURN server receives packets on one allocation and forwards them to the corresponding peer/permission. Depending on transport between client and TURN server, the connection can use UDP, TCP, or TLS. The relayed transport address is the endpoint other peers use to send data to the TURN server.

### 4.3. Permissions and ChannelBind

TURN is not an open relay to arbitrary addresses. Clients must create permissions for peers allowed to receive data. For frequent traffic, clients can use ChannelBind to map a peer address to a channel number, reducing overhead compared to Data indications in certain cases.

Allocations, permissions, and channel bindings have lifetimes. Clients must refresh them on time while the session stays active; otherwise, allocations or permissions can expire and the relay path stops working.

### 4.4. Trade-offs when using TURN

| Factor | Direct Connection | TURN Relay |
|---|---|---|
| Latency | Usually lower on short paths | Adds a relay hop; depends on server location and load |
| Server bandwidth | No media relay needed | Relay must receive and forward all traffic |
| NAT/firewall traversal | Depends on mapping/filtering and network policy | Usually more reliable if clients can reach TURN over an allowed transport |
| Operational cost | Signaling/STUN relatively lightweight | Requires capacity, monitoring, and relay bandwidth cost |
| Privacy | Peers can see each other's public addresses | Peers communicate via relay address; TURN operator still processes packets |

TURN improves connectivity yet does not inherently encrypt application payloads. For real-time media, applications typically use DTLS-SRTP or equivalent protection to encrypt and authenticate content end-to-end.

## 5. ICE: gathering candidates and selecting a path

### 5.1. ICE solves the coordination problem

**ICE (Interactive Connectivity Establishment)** is a framework for two agents to find a working communication path across NAT/firewalls. ICE coordinates candidate gathering, candidate exchange, connectivity checks, nomination, and connection state management.

ICE typically uses STUN to discover server-reflexive addresses and test candidate pairs, and uses TURN to obtain relay candidates. The signaling channel is provided by the application, such as HTTPS, WebSocket, or WebRTC signaling. ICE does not mandate a specific protocol for the signaling server.

### 5.2. Candidate types

An ICE candidate describes an address/port and transport usable for receiving packets. Common types:

| Candidate Type | Origin | Meaning |
|---|---|---|
| `host` | Local interface address | Direct path on the same LAN or over a network with appropriate routing. |
| `srflx` (server-reflexive) | STUN server observed mapped address | Public address mapped by NAT for the STUN request. |
| `relay` | TURN allocation | Public relay address for packets traversing the TURN server. |
| `prflx` (peer-reflexive) | Discovered during connectivity checks | Candidate learned from a peer's observed source address during a check, not necessarily in initial signaling. |

A candidate also includes component, transport, priority, foundation, and related metadata. A candidate is not merely an IP:port string; ICE uses this metadata to compare and orchestrate checks.

### 5.3. Candidate gathering

Each agent typically:

1. Gathers host candidates from interfaces permitted to be advertised.
2. Sends STUN Binding requests to obtain server-reflexive candidates.
3. Creates TURN allocations to obtain relay candidates if TURN config is provided.
4. Sends candidates via signaling to the peer.
5. Receives the peer's candidates and forms candidate pairs to test.

ICE can use trickle ICE to send candidates as soon as they are discovered instead of waiting for all gathering to finish. This shortens setup time in many applications.

### 5.4. Connectivity checks

Agents build candidate pairs from compatible local and remote candidates. ICE sorts pairs by priority and sends STUN Binding checks. A successful check requires a valid request/response matching credentials and ICE state.

Connectivity checks can discover peer-reflexive candidates if the observed source address differs from expected candidates. This helps ICE handle certain NAT behaviors not fully described in initial signaling.

### 5.5. Nomination and selected pair

When one or more pairs pass checks, ICE chooses the active path according to nomination rules and controlling/controlled roles. The chosen pair becomes the selected candidate pair for the corresponding component/transport.

ICE does not necessarily select the pair with the lowest RTT from a simple measurement; priority, candidate type, policy, and check state all matter. Applications can prefer direct paths via candidate policies while accepting relay fallback if direct connections do not succeed.

## 6. Complete session establishment flow

### 6.1. Example of two peers using ICE

```text
Peer A              Signaling              STUN/TURN              Peer B
  |                     |                      |                     |
  |-- gather host cand -|                      |                     |
  |---------------- Binding request ---------->|                     |
  |<--------------- mapped address ------------|                     |
  |---------------- TURN Allocate ------------>|                     |
  |<--------------- relay candidate ------------|                     |
  |                     |                      |                     |
  |-- send SDP/cand --->|                      |                     |
  |                     |<-- SDP/candidates ---|<-- Peer B gathering  |
  |<-- candidates ------|                      |                     |
  |                     |                      |                     |
  |==== STUN connectivity checks across candidate pairs =============|
  |                     |                      |                     |
  |<========== nominated direct pair or relay pair =================>|
  |                     |                      |                     |
  |<================ selected media/data path ======================>|
```

Signaling may exchange SDP or another session description format depending on the application. In WebRTC, SDP carries ICE username fragments, passwords, and candidates; the signaling channel moves this content between peers.

### 6.2. If direct candidates succeed

ICE selects a direct candidate pair, such as host-host on a LAN or srflx-srflx across NAT. Media/data flows peer-to-peer without TURN forwarding. STUN checks and consent freshness can continue to maintain state and confirm the peer still consents to receiving data.

### 6.3. If only relay candidates succeed

ICE can choose a relay candidate when direct pairs fail. Both peers send to their TURN allocations; TURN forwards packets between both sides. The application still works, though latency, bandwidth, and server cost increase.

### 6.4. If no candidate pair succeeds

If signaling fails, credentials mismatch, firewalls block all available transports, TURN is unreachable, or servers exhaust capacity, ICE can fail. Applications should report actionable errors and log states rather than simply saying "UDP did not connect."

## 7. NAT types and hole-punching feasibility

### 7.1. Endpoint-independent mapping

With endpoint-independent mapping, an internal endpoint can reuse the same public IP:port when sending to multiple destination addresses. This behavior usually favors UDP hole punching because the STUN-observed address likely matches the mapping used when sending to the peer.

### 7.2. Address-dependent mapping and address-and-port-dependent mapping

With destination-dependent mappings, the public mapping can change by destination IP or destination IP:port. The port seen by the STUN server can then differ from the port NAT uses when sending to the peer. The srflx candidate from STUN may be insufficient for the peer to connect directly.

### 7.3. Filtering behavior

Even if mappings stay fixed, filtering policies may block packets from uncontacted peers. Endpoint-independent filtering is typically easier to traverse than address-dependent or address-and-port-dependent filtering.

Mapping behavior and filtering behavior are two separate axes. You cannot look at one STUN address alone and conclude a NAT supports hole punching.

### 7.4. CGNAT and multiple NAT layers

Carrier-Grade NAT (CGNAT) adds another NAT layer inside the provider network. A home router can create a private-to-home-public mapping, and CGNAT then maps that to a carrier public address. Users do not control the outer NAT layer; port mappings and filtering can change per provider policy.

Multiple NAT layers make predicting candidates and keeping mappings harder. ICE still tests actual candidate pairs; TURN serves as the fallback when direct paths are infeasible.

### 7.5. UDP blocked

Some networks allow only TCP/TLS through proxies or firewalls. If UDP is blocked, UDP hole punching fails. TURN can be configured so clients connect to the relay over TCP or TLS on network-permitted ports, though the relay path may exhibit higher latency and lower throughput.

No STUN technique can force a firewall to permit packets blocked by network policy. You must use a permitted transport or adjust network configuration with administrator approval.

## 8. Maintaining NAT mappings and consent freshness

### 8.1. Mappings have timeouts

UDP has no handshake or connection state at the transport layer. NATs usually hold mappings by timers; without packets for a period of time, mappings can expire. Timeout durations vary by router, firewall, carrier, and configuration.

Real-time applications can send STUN consent checks or appropriate keepalives to maintain the path and confirm the peer still consents to traffic. Do not send packets endlessly at excessive rates; follow protocol mechanisms and timers while considering NAT pinholes/resources.

### 8.2. Consent freshness

In WebRTC, consent freshness uses periodic STUN Binding requests to confirm the peer still authorizes data transmission. If no valid response arrives within the specified limit, the endpoint must stop sending media to that peer.

Consent freshness protects peers and network resources; it is not merely a NAT keepalive. It helps avoid continuing to send traffic to unconfirmed addresses or peers no longer willing to receive.

### 8.3. TURN refresh

TURN allocations and permissions have lifetimes. Clients must send Refresh requests or equivalent keep-alive operations before expiration. If refresh fails, the relay address may become unusable; ICE/applications need detection and recovery strategies.

## 9. Security and privacy

### 9.1. STUN/TURN do not replace application encryption

STUN and TURN handle traversal/relaying. TURN forwards packets yet does not inherently end-to-end encrypt application payloads. If payloads contain media or sensitive data, use security at the appropriate layer, such as DTLS-SRTP in WebRTC.

### 9.2. TURN authentication

TURN servers should not allow arbitrary anonymous relaying. Use short-lived credentials, quotas, allocation/bandwidth limits, and anti-abuse policies. Leaked long-term credentials can be abused for relaying and incur costs.

### 9.3. Controlling STUN/ICE check access

ICE connectivity checks use credentials and MESSAGE-INTEGRITY to authenticate transactions per the protocol. Servers should apply rate limits and handle untrusted input safely. Do not use candidate data from signaling to automatically trust arbitrary addresses or send unbounded traffic.

### 9.4. IP addresses and privacy

Candidates can expose interface addresses or user public addresses to peers or signaling services. Applications should consider privacy policies, candidate filtering, and local address hiding mechanisms such as mDNS host candidates in supported environments.

TURN relays can reduce direct exposure of peers' public addresses to one another, yet the TURN operator still sees connection metadata and forwards packets. Clarify who can observe addresses, timing, sizes, and traffic frequencies.

## 10. Diagnosing with Wireshark and ICE logs

### 10.1. Identifying STUN

STUN typically uses UDP and carries a magic cookie in its header. Wireshark can decode messages such as Binding request/response, Allocate, CreatePermission, and ChannelBind depending on capture and version.

Useful display filters:

```text
stun
udp.port == 3478
udp.port == 5349
```

Ports 3478 and 5349 are common STUN/TURN ports in standard configurations; servers may use other ports. Do not filter solely by port if a deployment uses custom ports.

### 10.2. Tracing a Binding transaction

Check:

- Did the Binding request leave the endpoint?
- Is there a response with the matching transaction ID?
- Does the response carry the expected XOR-MAPPED-ADDRESS?
- Does the observed address/port change when sending over different interfaces or servers?
- Are there STUN request retransmissions or timeouts?

If requests leave the machine with no response, check routing, firewalls, DNS, server, and NAT. If responses arrive yet candidate pairs fail to work, investigate filtering/mapping and ICE checks further.

### 10.3. Tracing ICE connectivity checks

ICE logs typically show candidate pair states such as Waiting, In-Progress, Succeeded, or Failed, along with local/remote candidate types and failure reasons. Log names vary by library.

To investigate:

1. Identify the local/remote candidate pair being tested.
2. Check whether STUN Binding requests are sent over the right interface/port.
3. Find responses with matching transaction IDs and verify integrity.
4. See whether pairs transition to Succeeded or Failed and why.
5. Identify whether the selected candidate pair is host, srflx, or relay.
6. If relay is selected, check TURN allocation, permission, channel binding, and refresh.

### 10.4. Multi-point captures

A capture on Peer A alone can show A sent probes without proving packets reached Peer B. If possible, capture at both peers and the TURN/STUN server:

- A sees packets going out but B sees nothing: check NAT/firewall/path between the two sides.
- B sees requests but responses never return to A: check filtering or the return path.
- Direct checks fail while TURN allocation succeeds: check direct path policies; relay may be the expected fallback.
- TURN client connects yet does not forward: check permissions, peer address, allocation lifetime, and relay capacity.

Captures should be relatively time-synchronized. NAT can rewrite addresses/ports, so match tuples at each hop rather than searching for the exact same end-to-end tuple.

## 11. Configuration and testing examples

### 11.1. Configuring STUN/TURN in an application

A WebRTC application typically supplies a list of ICE servers to the library:

```javascript
const peerConnection = new RTCPeerConnection({
  iceServers: [
    { urls: "stun:stun.example.net:3478" },
    {
      urls: [
        "turn:turn.example.net:3478?transport=udp",
        "turns:turn.example.net:5349?transport=tcp"
      ],
      username: shortLivedUsername,
      credential: shortLivedCredential
    }
  ]
});
```

This is an illustrative configuration. Replace hostnames with servers managed by the application; TURN credentials should be issued short-lived from an authenticated backend. Do not embed long-term TURN server secrets in public clients.

### 11.2. Testing direct and relay paths

A NAT traversal test suite should cover:

1. Two peers on the same LAN to verify host candidates.
2. Two different home networks to test srflx/direct candidates.
3. One peer behind CGNAT or a cellular network.
4. An enterprise network blocking UDP.
5. Forcing relay-only to verify TURN works independently of direct paths.
6. Networks with varying packet loss, latency, and NAT idle timeouts.
7. Peers switching networks/interfaces mid-session if the application supports ICE restart.

Record gathering duration, connectivity check duration, selected pair, direct/relay ratio, setup time, and session failure rate.

### 11.3. Coturn and relay capacity

Coturn is a commonly used STUN/TURN implementation. When operating TURN, monitor:

- Active allocations and new/failed allocations.
- Ingress/egress bandwidth and relayed packet count.
- CPU, memory, file descriptors, and network interface utilization.
- Authentication failures, permission failures, and allocation timeouts.
- Geographic proximity of relays to peers and actual latency.

A TURN relay can forward traffic for many sessions; capacity planning should be based on concurrent media bitrate, overhead, and peak load rather than connection count alone.

## 12. Common misconceptions

| Misconception | Accurate Understanding |
|---|---|
| STUN opens NAT ports and guarantees peers can connect | STUN reveals mapped addresses and aids checks; NAT/firewalls can still block peer traffic. |
| The STUN address is always the address used for all peers | Mappings can depend on destination; ICE must test actual candidate pairs. |
| Hole punching means sending one packet and succeeding | Two peers must coordinate candidates and connectivity checks; NAT behavior determines the outcome. |
| TURN is the same as STUN | STUN discovers/tests; TURN relays traffic through a server. |
| ICE only picks public addresses | ICE gathers host, srflx, relay, and peer-reflexive candidates and tests pairs. |
| Having a relay candidate means media is definitely flowing through TURN | Only the selected candidate pair indicates the path actually chosen. |
| TURN end-to-end encrypts media | TURN forwards packets; applications need DTLS-SRTP or appropriate encryption. |
| UDP hole punching works across every NAT | Mapping/filtering depend on NAT, CGNAT, and firewalls; some cases require relays. |
| STUN Binding succeeding means ICE has connected | Binding to the STUN server only proves the path to the server; peer connectivity checks can still fail. |
| UDP mappings last forever after the first send | NAT state has timeouts; checks/keepalives are needed per policy and protocol. |

## 13. Self-check

**Scenario 1:** Peer A sends a STUN Binding request and receives `XOR-MAPPED-ADDRESS`. What does that tell you, and what does it not prove?

**Hint:** It tells you the source address/port the STUN server observed for that transaction. It does not prove the mapping is identical when sending to a peer or that the firewall will let the peer in.

**Scenario 2:** A and B both have server-reflexive candidates, yet direct connectivity checks fail. What is ICE's next step if relay candidates were gathered?

**Hint:** ICE continues testing candidate pairs involving relays. If a relay pair succeeds and is nominated, data flows through TURN.

**Scenario 3:** The STUN server responds normally, yet Peer B does not receive packets from A. Which layers should be checked?

**Hint:** Check NAT mapping/filtering, firewalls, CGNAT, and the path between the two peers. A STUN response only confirms the path to the STUN server.

**Scenario 4:** Logs show the `relay/relay` candidate pair was chosen. What does that mean for latency and cost?

**Hint:** Traffic traverses the TURN relay, increasing relay bandwidth/CPU load and potentially adding a network hop; monitor relay placement and capacity.

**Scenario 5:** UDP is blocked on a corporate network, yet TURN over TLS is allowed. Can the application still connect?

**Hint:** Possibly, if the TURN server supports that transport and the firewall allows the connection. Relay paths generally have higher latency/overhead than direct UDP.

**Scenario 6:** After an idle period, a P2P session loses media even though signaling still works. Which states should be checked?

**Hint:** Check NAT mapping timeouts, STUN consent freshness, ICE selected pair, TURN allocation/permission lifetimes, and refreshes.

## Conclusion

UDP hole punching coordinates outbound packets from both peers to establish compatible NAT state, yet only works when mapping and filtering behaviors allow it. STUN discovers mapped addresses and assists connectivity checks; TURN provides a relay when direct paths fail; ICE gathers host/srflx/relay candidates, tests candidate pairs, and nominates a working path. A Binding response from a STUN server does not guarantee peer-to-peer success. When diagnosing, inspect the selected candidate pair, STUN/ICE logs, NAT/firewall behaviors, TURN allocations, and dual-end captures. Production designs need relay fallbacks, short-lived TURN credentials, consent freshness, and application-layer media protection.
