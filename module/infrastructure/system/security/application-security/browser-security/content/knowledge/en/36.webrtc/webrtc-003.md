# ICE candidates in WebRTC

## 1. What is an ICE candidate?

An **ICE candidate** is a network address and transport description that a device can use to attempt establishing a WebRTC connection with another peer. A candidate describes a potential network path: IP address, port, transport protocol, and candidate type. Browsers gather candidates, exchange them via signaling, test candidate pairs, and select a working path.

ICE stands for **Interactive Connectivity Establishment**. It solves the problem where two devices may sit behind NAT, firewalls, or different network layers. Two peers cannot simply guess each other's addresses and connect directly; they must gather usable addresses and verify actual network reachability.

A candidate does not guarantee a connection will succeed. It is merely an option for the ICE agent to try. A candidate pair must pass connectivity checks before it can be selected as the active path.

Example STUN and TURN configuration for a peer connection:

```js
const pc = new RTCPeerConnection({
  iceServers: [
    { urls: 'stun:stun.example.net:3478' },
    {
      urls: 'turn:turn.example.net:3478?transport=udp',
      username: 'short-lived-user',
      credential: 'short-lived-credential'
    }
  ]
});
```

STUN helps a peer discover its externally mapped NAT address and supports connectivity checks. TURN provides a relay address when two peers cannot transmit directly. ICE coordinates these candidates to find a suitable path.

**Principle:** An ICE candidate is network data that must be exchanged and tested within a WebRTC session. A candidate is not user identity, does not prove a peer is trustworthy, and does not replace signaling authentication, DTLS, or application access control.

This article belongs to the **WebRTC** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. It connects ICE candidates with STUN, TURN, SDP, signaling, NAT, candidate pairs, IP address privacy, and securing WebRTC connections.

After this lesson, you will be able to:

- Explain ICE candidates and ICE's role in establishing WebRTC connections.
- Distinguish host, server-reflexive, peer-reflexive, and relay candidates.
- Understand STUN, TURN, and why STUN is not a media relay.
- Track the gathering process and ICE states.
- Distinguish non-trickle ICE from trickle ICE.
- Explain candidate pairs, connectivity checks, nomination, and the selected pair.
- Handle candidate events and exchange candidates safely over signaling.
- Identify the impact of NAT, firewalls, VPNs, and TURN on connectivity.
- Evaluate IP address leakage risks and choose relay-only when needed.
- Practice observing candidates and data channel connections on localhost.

## 2. Where does ICE fit in WebRTC?

WebRTC requires a signaling channel for two peers to exchange initial setup information. Signaling is usually built by the application using WebSockets, HTTP, or another messaging mechanism. WebRTC does not mandate a specific signaling protocol.

A typical connection setup flow includes:

1. The application creates an `RTCPeerConnection` with ICE server configuration.
2. One peer creates an SDP offer and calls `setLocalDescription()`.
3. The browser gathers ICE candidates.
4. The offer and candidates are sent via signaling to the other peer.
5. The other peer calls `setRemoteDescription()`, creates an answer, and sends it back.
6. Both sides exchange candidates via signaling.
7. ICE checks candidate pairs and selects a path.
8. Once transport connects, media or data channels can flow over the established connection.

```mermaid
sequenceDiagram
    participant A as Peer A
    participant S as Signaling server
    participant B as Peer B
    participant I as ICE/STUN/TURN

    A->>A: createOffer()
    A->>A: setLocalDescription()
    A->>I: Gather local candidates
    A->>S: Offer SDP + candidates
    S->>B: Forward offer
    B->>B: setRemoteDescription()
    B->>B: createAnswer()
    B->>B: setLocalDescription()
    B->>I: Gather local candidates
    B->>S: Answer SDP + candidates
    S->>A: Forward answer
    A->>A: setRemoteDescription()
    A->>S: Trickle ICE candidates
    S->>B: Forward candidates
    B->>S: Trickle ICE candidates
    S->>A: Forward candidates
    A->>B: ICE connectivity checks
    B->>A: ICE connectivity checks
    A->>B: Selected candidate pair carries data
```

The diagram shows that signaling and ICE can occur interleaved. With trickle ICE, candidates are transferred as soon as they are discovered without waiting for the entire gathering process to finish.

### 2.1. ICE, STUN, and TURN are different

| Component | Role | What it does not do |
|---|---|---|
| ICE | Gathers, tests, and selects the path between two peers | Not a signaling server |
| STUN | Helps discover NAT-reflexive addresses and supports connectivity checks | Does not relay media like TURN |
| TURN | Allocates relay addresses and forwards packets when direct paths fail | Does not authenticate application accounts |
| SDP | Describes media/data channels, codecs, transports, and ICE info to exchange | Not a mandatory signaling protocol |
| Signaling | Transfers offers, answers, and candidates between peers | Does not check whether the network path is reachable |

A STUN server can tell a peer what public mapping NAT is using. However, knowing that address does not guarantee the other peer can send packets to it. ICE connectivity checks verify the actual path.

A TURN relay receives packets from one peer and forwards them to the other. Therefore, TURN improves connectivity in restricted networks, at the cost of relay bandwidth and resources.

### 2.2. A candidate is not a successful connection

Suppose the browser obtains a host candidate and a server-reflexive candidate. That does not mean either address is reachable by the other peer.

Reasons a candidate may fail to work:

- NAT drops incoming packets for the created mapping.
- A firewall blocks UDP or required ports.
- A corporate network restricts peer-to-peer traffic.
- Both peers sit behind symmetric NAT or CGNAT.
- A VPN alters interfaces and routes.
- The candidate is stale because the network changed.
- The peer receives the candidate after the ICE generation restarted.

ICE must check candidate pairs and may choose a TURN relay if direct paths fail.

## 3. Types of ICE candidates

ICE defines several candidate types. Each type represents a way a peer may be routed to.

### 3.1. Host candidate

A **host candidate** represents an address on a local network interface of the device, such as Wi-Fi, Ethernet, or loopback.

Illustrative example:

```text
candidate:1 1 udp 2122260223 192.168.1.25 54000 typ host
```

The address shown here is just an example. Modern browsers may mask local addresses with randomized mDNS hostnames ending in `.local` to prevent websites and peers from directly observing internal IP addresses.

Host candidates often allow direct connections within the same LAN or between interfaces with valid routes. However, local firewalls or browser policies can still affect connectivity.

### 3.2. Server-reflexive candidate (srflx)

A **server-reflexive candidate** is the mapped address observed outside NAT, typically via STUN.

Illustrative example:

```text
candidate:2 1 udp 1686052607 203.0.113.20 62000 typ srflx raddr 192.168.1.25 rport 54000
```

- The address and port after the transport represent the externally observed mapping.
- `raddr` and `rport` may describe the related address/port of the base candidate.
- Browsers may hide or obfuscate some address info for privacy.

Server-reflexive candidates are useful when NAT creates a mapping usable by another peer. However, NAT mappings can be destination-dependent and subject to firewall policies; an srflx candidate does not guarantee direct connection success.

### 3.3. Peer-reflexive candidate (prflx)

A **peer-reflexive candidate** can be discovered during connectivity checks when an ICE agent receives packets from an observed address that was not in the initial candidate list.

It reflects the address a peer actually observed during checks. Peer-reflexive candidates help ICE adapt to NAT behavior or mappings that differ from initial expectations.

Applications normally do not construct this candidate type themselves. The ICE agent handles it as part of connectivity checks.

### 3.4. Relay candidate

A **relay candidate** is an address allocated by a TURN server after a peer creates an allocation. The peer sends packets to the TURN server; TURN forwards packets to the other peer.

Illustrative example:

```text
candidate:4 1 udp 16777215 198.51.100.40 50000 typ relay raddr 192.168.1.25 rport 54000
```

Relay candidates enable connectivity when NAT or firewalls block direct paths. Trade-offs include:

- Traffic passes through the TURN server.
- The TURN server consumes bandwidth and incurs cost.
- Latency may increase due to an extra hop.
- The relay server observes network metadata required to forward packets.
- TURN credentials must be protected and issued with appropriate lifetimes.

### 3.5. Comparison table

| Candidate type | Source | Path | Key considerations |
|---|---|---|---|
| host | Local interface | Direct via host address | May reveal internal network info; browsers may use mDNS |
| srflx | STUN observing NAT mapping | Direct via NAT mapping | Does not guarantee mapping is reachable from peer |
| prflx | Discovered in connectivity checks | Actual observed direct path | Discovered automatically by ICE agent |
| relay | TURN allocation | Through TURN server | Improves connection reliability but consumes relay bandwidth |

Candidate type is not a fixed order of guaranteed success. ICE uses priority and connectivity checks to evaluate multiple candidate pairs. In some networks, relay candidates are the only working path.

## 4. Structure of a candidate

A candidate is commonly represented as an SDP line starting with `a=candidate:`. Simplified example:

```text
a=candidate:842163049 1 udp 1677729535 192.0.2.10 54400 typ host
```

Common fields:

| Field | Meaning |
|---|---|
| Foundation | Groups candidates with similar base properties so ICE can optimize checks |
| Component | Transport component; with modern RTCP mux, usually only the RTP component remains |
| Transport | Protocol such as UDP or TCP |
| Priority | Candidate priority value calculated by the ICE agent |
| Address | IP or hostname representing the candidate address |
| Port | Transport port |
| Type | host, srflx, prflx, or relay |
| Related address/port | Related address and port, commonly present on srflx/relay |
| TCP type | TCP candidate type info when transport is TCP |

In JavaScript, the browser exposes candidate details through `RTCIceCandidate`:

```js
pc.addEventListener('icecandidate', (event) => {
  const candidate = event.candidate;

  if (candidate) {
    console.log({
      type: candidate.type,
      protocol: candidate.protocol,
      sdpMid: candidate.sdpMid,
      sdpMLineIndex: candidate.sdpMLineIndex,
      usernameFragment: candidate.usernameFragment
    });
  }
});
```

Do not log full candidate strings in routine telemetry. Candidates can contain IPs, ports, and private network details; log only the fields needed for diagnostics.

### 4.1. Priority

ICE candidates have a priority so the agent can order checks. The ICE formula uses type preference, local preference, and component ID:

```text
priority =
  2^24 × type preference
  + 2^8 × local preference
  + (256 - component ID)
```

Specific values are calculated by the ICE agent and browser per ICE rules. Applications typically do not need to compute or modify candidate priorities.

Candidate pair priority is a separate calculation involving controlling/controlled roles and the priorities of both candidates. A higher-priority candidate does not guarantee it will be the final path; connectivity checks and nomination determine the selected pair.

### 4.2. Foundation

Foundation helps ICE group candidates with similar base characteristics to avoid redundant connectivity checks. It is not a user ID, session token, or device identifier.

Do not use foundation to authenticate peers or link candidates to accounts. Binding candidates to a session must rely on the identity and permissions of the signaling session.

## 5. STUN servers and TURN servers

### 5.1. Configuring iceServers

Server configuration is passed when creating `RTCPeerConnection`:

```js
const pc = new RTCPeerConnection({
  iceServers: [
    {
      urls: 'stun:stun.example.net:3478'
    },
    {
      urls: [
        'turn:turn.example.net:3478?transport=udp',
        'turns:turn.example.net:5349?transport=tcp'
      ],
      username: 'temporary-user',
      credential: 'temporary-password'
    }
  ]
});
```

`iceServers` can list multiple STUN/TURN servers and different transport URLs. The browser uses them during gathering and connectivity checks according to support.

Domains in the example are placeholders. Real applications must deploy or provision appropriate STUN/TURN services, verify credentials, and test connectivity from target networks.

### 5.2. STUN is not a relay

STUN helps a peer discover mapped addresses and perform certain checks. It does not continuously forward media/data between two peers like TURN.

If two peers cannot send packets directly across NAT/firewalls, adding only a STUN server may still fail. TURN provides the relay path so the connection can succeed.

### 5.3. TURN credentials

Do not embed long-term TURN credentials or admin secrets in client JavaScript. Users can inspect source code, bundles, and network traffic.

Common pattern:

1. Client authenticates with the backend over HTTPS.
2. Backend verifies the user and session authorization.
3. Backend issues short-lived or time-limited TURN credentials.
4. Client passes those credentials into `iceServers`.
5. TURN server enforces quotas, lifetimes, and resource limits per credential.

Short-lived credentials limit abuse if leaked. The TURN server still needs rate limits, monitoring, and bandwidth caps.

## 6. ICE gathering and the icecandidate event

### 6.1. Gathering states

`RTCPeerConnection.iceGatheringState` reflects candidate gathering progress:

| State | Meaning |
|---|---|
| `new` | Gathering has not started |
| `gathering` | Currently gathering candidates |
| `complete` | Gathering completed for the current ICE generation |

When the page calls `setLocalDescription()` after creating an offer or answer, the browser starts ICE gathering. Candidates appear over time as the browser discovers host, srflx, or relay addresses.

### 6.2. Listening for candidates

Example:

```js
pc.addEventListener('icecandidate', (event) => {
  if (event.candidate === null) {
    console.log('ICE gathering completed.');
    return;
  }

  const candidate = event.candidate;

  console.log('Candidate type:', candidate.type);
  console.log('Transport:', candidate.protocol);

  // Send candidate via signaling to the right session peer.
});
```

`event.candidate` can be a candidate object or `null` when gathering completes. Some events also deliver a candidate object whose `candidate` field is an empty string to indicate end-of-candidates for a transport/generation. When using trickle ICE, preserve this marker if the browser emits it.

### 6.3. Monitoring iceGatheringState

```js
pc.addEventListener('icegatheringstatechange', () => {
  console.log('Gathering state:', pc.iceGatheringState);
});
```

State change events are helpful for updating diagnostic UI. There is no need to wait for gathering completion if the app uses trickle ICE and signaling is ready to send candidates incrementally.

### 6.4. Candidate generation

When an ICE restart occurs, the peer generates new ICE credentials and begins a new generation. Stale candidates from the previous generation must not be applied to the new ICE session.

Candidate objects can expose `usernameFragment` (ufrag). When signaling multiple asynchronous messages, bind candidates to the matching session and generation so late candidates from old sessions are discarded.

## 7. Trickle ICE and non-trickle ICE

### 7.1. Non-trickle ICE

With non-trickle ICE, a peer waits until gathering completes before sending the full SDP to the other peer.

Flow:

1. Create offer.
2. Call `setLocalDescription()`.
3. Wait for `iceGatheringState` to become `complete`.
4. Send `localDescription` via signaling.
5. Receiving peer calls `setRemoteDescription()`.
6. Peer creates answer and also waits for gathering to complete before sending.

This approach is straightforward and suitable for labs, but increases setup time because it waits for all candidates before exchanging descriptions.

Helper to wait for gathering:

```js
function waitForIceGatheringComplete(pc) {
  if (pc.iceGatheringState === 'complete') {
    return Promise.resolve();
  }

  return new Promise((resolve) => {
    const checkState = () => {
      if (pc.iceGatheringState !== 'complete') return;

      pc.removeEventListener('icegatheringstatechange', checkState);
      resolve();
    };

    pc.addEventListener('icegatheringstatechange', checkState);
    checkState();
  });
}
```

### 7.2. Trickle ICE

With trickle ICE, a peer sends the offer/answer as soon as the local description is set, then sends individual candidates as the browser discovers them.

Benefits:

- Both peers can start connectivity checks early.
- No need to wait for all gathering to finish.
- Can reduce call setup latency.
- Good candidates can be checked while others are still being gathered.

Trickle ICE requires signaling to handle multiple candidate messages and potentially receive candidates before or after SDP depending on timing. The application must manage ordering, sessions, and generations.

### 7.3. Sending candidates over signaling

Sender example:

```js
pc.addEventListener('icecandidate', ({ candidate }) => {
  signalServer.send(JSON.stringify({
    type: 'ice-candidate',
    sessionId,
    targetPeerId,
    candidate: candidate ? candidate.toJSON() : null
  }));
});
```

Receiver example:

```js
async function handleRemoteCandidate(message) {
  if (message.sessionId !== currentSessionId) return;
  if (message.fromPeerId !== expectedPeerId) return;

  await pc.addIceCandidate(message.candidate);
}
```

This is illustrative pseudo-code; applications must define their own message schemas and signaling transports. Accept candidates only from authenticated peers bound to the right room/session.

If candidates arrive before the remote description is set, buffer them in a temporary queue. After `setRemoteDescription()` succeeds, drain the queue in order. When the ICE generation changes, discard obsolete candidates.

### 7.4. End-of-candidates

When gathering finishes, the browser may fire an event with `candidate === null`. Per transport, end-of-candidates can also be represented by a candidate object with an empty candidate string.

When using trickle ICE, do not drop this marker arbitrarily. The remote ICE agent may need to know no more candidates will arrive for that generation/transport to finalize its checklist.

### 7.5. When to choose which

| Criterion | Non-trickle ICE | Trickle ICE |
|---|---|---|
| Signaling complexity | Simpler | Must handle separate candidate messages |
| Setup time | Can be slower waiting for gathering | Often faster due to early checks |
| Best suited for | Labs, simple signaling systems | Real-time voice/video applications |
| Late candidates | Usually already inside full SDP | Must manage queues, sessions, and generations |

## 8. Candidate pairs and connectivity checks

### 8.1. What is a candidate pair?

A **candidate pair** consists of one local candidate and one remote candidate. ICE forms compatible pairs and tests whether the two addresses can exchange packets.

Example:

```text
Local candidate:  host  192.168.1.25:54000
Remote candidate: srflx 203.0.113.20:62000
Pair:             local host ↔ remote srflx
```

This is illustrative only. A peer can have many candidates, so the initial number of candidate pairs can be large. ICE uses foundation, priority, and checklists to organize checks.

### 8.2. Connectivity checks

The ICE agent sends STUN Binding requests across a candidate pair and waits for a response. On a valid response, the pair can be marked succeeded. On timeout or error, the pair can be marked failed.

Pair states commonly observed in statistics:

- `frozen`: not yet scheduled for checking.
- `waiting`: ready to be checked.
- `in-progress`: connectivity check is underway.
- `succeeded`: check succeeded.
- `failed`: check failed.

A succeeded candidate pair is not automatically the final chosen path. ICE also performs nomination according to controlling/controlled roles.

### 8.3. Controlling and controlled

In an ICE session, the two agents hold either the controlling or controlled role. The controlling agent decides which candidate pair is nominated as the active path; the controlled agent coordinates to accept the nomination.

Roles are determined in the ICE protocol via tie-breakers and information exchanged between the two agents. Applications should not manually force roles based on who initiated the call or who is the caller in the UI.

### 8.4. Selected candidate pair

Once a pair is nominated and selected, ICE uses that path for the corresponding transport. The selected pair can change if the network changes, connectivity drops, or ICE restarts.

Statistics can be inspected via `getStats()`. Reading the selected pair should rely on the transport report and `selectedCandidatePairId` when provided by the browser:

```js
async function inspectSelectedPair(pc) {
  const stats = await pc.getStats();
  let selectedPair = null;

  for (const report of stats.values()) {
    if (
      report.type === 'transport' &&
      report.selectedCandidatePairId
    ) {
      selectedPair = stats.get(report.selectedCandidatePairId);
      break;
    }
  }

  if (!selectedPair) {
    console.log('No selected candidate pair yet.');
    return;
  }

  const local = stats.get(selectedPair.localCandidateId);
  const remote = stats.get(selectedPair.remoteCandidateId);

  console.log({
    pairState: selectedPair.state,
    nominated: selectedPair.nominated,
    localType: local?.candidateType,
    remoteType: remote?.candidateType,
    protocol: local?.protocol
  });
}
```

WebRTC stats fields may vary by browser/version. Do not log IP addresses/ports to public telemetry unnecessarily; that info can identify networks or devices.

## 9. ICE connection state and handling network changes

### 9.1. iceConnectionState

`pc.iceConnectionState` reflects the ICE transport state:

| State | High-level meaning |
|---|---|
| `new` | ICE has not started checks |
| `checking` | Checking candidate pairs |
| `connected` | A working pair has been found |
| `completed` | Required gathering and checks have finished |
| `disconnected` | Connectivity temporarily interrupted or lost |
| `failed` | ICE could not find a working path |
| `closed` | Peer connection closed |

`connectionState` is the aggregate state across transports in the peer connection; it is not strictly identical to `iceConnectionState`.

Listening for changes:

```js
pc.addEventListener('iceconnectionstatechange', () => {
  console.log('ICE state:', pc.iceConnectionState);
});

pc.addEventListener('connectionstatechange', () => {
  console.log('Peer connection state:', pc.connectionState);
});
```

### 9.2. disconnected is not always failed

The `disconnected` state can appear temporarily when switching Wi-Fi, changing interfaces, or during brief network interruptions. Applications can wait briefly and monitor the state before ending the session.

If ICE transitions to `failed`, the application may need to perform an ICE restart or prompt the user to reconnect. Do not display a fatal error solely due to a brief `disconnected` transition.

### 9.3. ICE restart

An ICE restart generates new ICE credentials and initiates gathering/checks for a new generation. Common API:

```js
async function restartIce(pc) {
  pc.restartIce();

  const offer = await pc.createOffer();
  await pc.setLocalDescription(offer);

  // Send the new offer via signaling.
  // The remote peer needs to setRemoteDescription and return an answer.
}
```

An ICE restart requires signaling to exchange the new offer/answer. Calling `restartIce()` alone does not complete negotiation with the other peer.

During a restart, old candidates may still arrive late over signaling. Bind candidates to the ICE username fragment/generation and session to avoid adding stale candidates to the new state.

## 10. NAT, firewalls, and why TURN is needed

### 10.1. NAT and mapping

NAT allows multiple devices in a private network to share a public address. When a device sends an outbound packet, NAT creates a mapping between the internal address/port and an external address/port.

ICE needs candidates the other peer can use. STUN helps observe the mapping, but mappings can depend on destination and NAT policy.

### 10.2. Symmetric NAT and CGNAT

With some NAT types, the mapping observed from a STUN server cannot be used when another peer sends packets to it. CGNAT further places devices behind multiple ISP-managed NAT layers.

When direct connectivity fails, a TURN relay is usually the more reliable option. No single STUN strategy guarantees direct connectivity on every network.

### 10.3. Firewalls and transports

Some networks block UDP or permit traffic only over proxies/TCP/TLS. TURN can be configured with multiple transports/ports to improve reachability, depending on the service and browser.

Example TURN URLs over TCP/TLS:

```text
turn:turn.example.net:3478?transport=tcp
turns:turn.example.net:5349?transport=tcp
```

Test connectivity across corporate networks, cellular networks, VPNs, and public Wi-Fi. Never assume UDP is always permitted.

### 10.4. Cost of relaying

Relaying improves connectivity, but every packet passes through the TURN server. At high call concurrency, TURN bandwidth can become a major cost driver.

Monitor:

- Number of sessions requiring relay.
- TURN ingress/egress bandwidth.
- Connection setup time.
- Connectivity check failure rates.
- Relay geographic location and latency.
- Anomalous TURN allocations and credential usage.

## 11. IP address privacy and candidate filtering

### 11.1. Candidates can reveal network information

Candidates can contain host addresses or public mappings. Depending on the browser and privacy settings, peers or applications may observe some device network information.

Information that may be exposed:

- Private IP of local interfaces if unmasked.
- Public IP mapping from NAT via srflx candidates.
- TURN server IP when relaying.
- Ports and transport protocols.
- Info about multiple interfaces or network paths.

Modern browsers often apply mitigations such as mDNS host candidate obfuscation and permission/policy restrictions. Behavior varies by browser, version, and environment.

### 11.2. mDNS host candidates

Instead of sending a direct local IP address, the browser may advertise a random mDNS hostname formatted like `random-name.local` in host candidates. On-network peers can resolve the hostname via appropriate mechanisms if allowed, while the application does not directly receive the local IP as before.

mDNS obfuscation reduces local address leakage, but it does not mask all candidate types and does not make WebRTC anonymous.

### 11.3. Relay-only policy

If an application needs to restrict peers from seeing direct candidates, it can set:

```js
const pc = new RTCPeerConnection({
  iceTransportPolicy: 'relay',
  iceServers: [
    {
      urls: 'turn:turn.example.net:3478?transport=udp',
      username: 'temporary-user',
      credential: 'temporary-credential'
    }
  ]
});
```

With the relay policy, ICE uses only configured relay candidates. This can reduce exposing client network addresses to peers, though:

- The TURN server still sees the source address required to relay.
- Connectivity depends on the TURN server and valid credentials.
- Cost and latency may increase.
- If TURN is unavailable, connections may fail.
- Relay-only does not replace signaling protection or user authentication.

Choose policies based on the threat model and product requirements. Never claim relay-only makes users completely anonymous.

### 11.4. Do not filter candidates with arbitrary string manipulation

Avoid writing logic that strips candidates by parsing SDP strings with simple regexes. Candidates can span multiple transports, IPv4/IPv6, mDNS, extension attributes, and different generations. Incorrectly modifying SDP can break connectivity checks or cause hard-to-diagnose failures.

Prefer browser APIs and policies like `iceTransportPolicy`, TURN configuration, and signaling authorization. If application-layer filtering is required, adhere to candidate specifications and test across target browsers/networks.

## 12. Signaling and candidate security

### 12.1. A candidate is not proof of identity

A candidate only describes a network path. It does not prove the sender is an authenticated user or an authorized call peer.

The signaling server must:

- Authenticate the user before joining a room/session.
- Check whether the user is authorized to message the target peer.
- Bind candidates to server-verified session IDs and peer IDs.
- Forward only to members of the matching session.
- Enforce message size, schema, and rate limits.
- Reject candidates from users who left the session or from stale generations.

Never trust a client-supplied `fromPeerId` unless the server has verified that relationship.

### 12.2. Use a secure signaling channel

Use HTTPS/WSS to protect signaling messages in transit. If signaling is tampered with, attackers can swap offers/answers, candidates, or session data and cause connections to unintended endpoints.

TLS protects the transport to the signaling server; the server must still authenticate sessions, check permissions, and avoid broadcasting messages to the wrong room.

### 12.3. Validate candidate messages

Example checking a message envelope before calling addIceCandidate:

```js
async function receiveCandidate(message, context) {
  if (!message || typeof message !== 'object') return;
  if (message.type !== 'ice-candidate') return;
  if (message.sessionId !== context.sessionId) return;
  if (message.fromPeerId !== context.expectedPeerId) return;
  if (message.generation !== context.generation) return;

  const candidate = message.candidate;

  if (candidate !== null) {
    if (
      typeof candidate !== 'object' ||
      typeof candidate.candidate !== 'string' ||
      candidate.candidate.length > 4096
    ) {
      throw new TypeError('Invalid ICE candidate');
    }
  }

  await context.peerConnection.addIceCandidate(candidate);
}
```

This is only minimal envelope and type validation; it does not replace signaling server authentication or full browser checks. A candidate can be an end-of-candidates marker with an empty string; do not drop that marker if the signaling protocol uses it.

### 12.4. Preventing injection and abuse

Candidate strings are untrusted input. Never pass candidates directly into HTML, log viewers, or shell commands. When displaying diagnostic info, use text nodes and display only necessary fields.

Signaling servers should enforce limits on:

- Candidates per session.
- Message size.
- Message rate per user/session.
- Concurrent peers and sessions.
- Room and candidate queue lifetime.
- Ability to send messages after a session has closed.

### 12.5. ICE does not replace DTLS and application authentication

ICE finds a path. DTLS establishes secure transport for WebRTC; media is typically protected with SRTP, while data channels run on SCTP over DTLS.

SDP contains the DTLS fingerprint used to bind transport to the peer's certificate. Applications must protect signaling so fingerprints and session descriptions cannot be replaced by an attacker. User authentication and call participation rights remain the application's responsibility.

## 13. Diagnosing ICE with getStats and DevTools

### 13.1. Viewing gathering state and connection state

```js
console.log({
  gathering: pc.iceGatheringState,
  iceConnection: pc.iceConnectionState,
  connection: pc.connectionState
});
```

If gathering stays in `gathering` too long, check STUN/TURN servers, DNS, firewalls, and network routes. If gathering completes but ICE fails, the gathered candidates could not form a working pair.

### 13.2. Viewing candidate pairs

`getStats()` can provide candidate-pair, local-candidate, remote-candidate, and transport reports. Look up the selected pair via `selectedCandidatePairId` when available:

```js
const stats = await pc.getStats();

for (const report of stats.values()) {
  if (report.type === 'candidate-pair') {
    console.log({
      state: report.state,
      nominated: report.nominated,
      bytesSent: report.bytesSent,
      bytesReceived: report.bytesReceived,
      currentRoundTripTime: report.currentRoundTripTime
    });
  }
}
```

Stats can contain IP addresses, ports, and network metadata. Do not send full stats to analytics or public logs without valid need and privacy controls.

### 13.3. Distinguishing signaling errors from ICE errors

| Symptom | Possible cause | Check |
|---|---|---|
| Offer/answer not received | Signaling server, room membership, or message routing error | WebSocket/HTTP, session ID, peer ID |
| setRemoteDescription rejects | Invalid SDP, wrong signaling order, or session mismatch | SDP, signaling state, and Console |
| Gathering yields no candidates | Secure context/API config, ICE server DNS, or network issue | iceGatheringState, iceServers, browser logs |
| Candidates exist but no pair succeeds | NAT/firewall blocking path | Candidate types, TURN reachability, connectivity checks |
| ICE fails only on certain networks | UDP blocked, symmetric NAT, or CGNAT | Try TURN TCP/TLS and other networks |
| Pair connects then disconnects | Network change, Wi-Fi/VPN switch, packet loss | iceConnectionState and stats |
| Relay candidate does not appear | Wrong TURN URL/credential/DNS/firewall | TURN server logs and credential expiry |
| Only relay connects | Direct path blocked by NAT/firewall | Keep TURN as fallback or relay-only per threat model |

### 13.4. Using browser diagnostic tools

In Chromium-based browsers, the internal WebRTC diagnostics page provides event logs and peer connection statistics. Tool names and locations vary by browser/version. Combine:

- DevTools Console.
- Network tab to inspect signaling.
- WebRTC internals/diagnostics to view ICE states and candidate pairs.
- STUN/TURN server logs.
- Testing across multiple network types.

Do not publish full SDP or candidate dumps in bug reports since they may expose network addresses and transport fingerprints. Redact sensitive information before sharing.

## 14. Local lab: observing ICE candidates and data channels

This lab creates two RTCPeerConnections in the same page and connects them by exchanging SDP directly in JavaScript. No signaling server or external STUN/TURN is needed. Configured without ICE servers, the lab mainly observes host candidates and local connectivity.

### 14.1. Create ice-lab.html

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>ICE candidate lab</title>
</head>
<body>
  <h1>ICE candidate lab</h1>
  <p id="status" aria-live="polite">Not started.</p>
  <button id="start">Create local connection</button>
  <button id="send" disabled>Send message</button>
  <button id="close" disabled>Close peer connection</button>
  <pre id="log"></pre>

  <script>
    let pc1;
    let pc2;
    let channel;

    const status = document.getElementById("status");
    const output = document.getElementById("log");
    const sendButton = document.getElementById("send");
    const closeButton = document.getElementById("close");

    function log(message, detail) {
      const line = detail === undefined
        ? message
        : message + " " + JSON.stringify(detail);
      output.textContent += line + "\n";
    }

    function observeCandidates(label, pc) {
      pc.addEventListener("icecandidate", ({ candidate }) => {
        if (candidate === null) {
          log(label + ": gathering complete");
          return;
        }

        // Show only type/protocol; do not print IP addresses or candidate strings.
        log(label + ": candidate", {
          type: candidate.type,
          protocol: candidate.protocol
        });
      });

      pc.addEventListener("icegatheringstatechange", () => {
        log(label + ": gathering state", pc.iceGatheringState);
      });

      pc.addEventListener("iceconnectionstatechange", () => {
        log(label + ": ICE state", pc.iceConnectionState);
      });

      pc.addEventListener("connectionstatechange", () => {
        log(label + ": connection state", pc.connectionState);
      });
    }

    function waitForGatheringComplete(pc) {
      if (pc.iceGatheringState === "complete") {
        return Promise.resolve();
      }

      return new Promise((resolve) => {
        const check = () => {
          if (pc.iceGatheringState !== "complete") return;
          pc.removeEventListener("icegatheringstatechange", check);
          resolve();
        };

        pc.addEventListener("icegatheringstatechange", check);
        check();
      });
    }

    document.getElementById("start").addEventListener("click", async () => {
      document.getElementById("start").disabled = true;
      output.textContent = "";

      try {
        pc1 = new RTCPeerConnection({ iceServers: [] });
        pc2 = new RTCPeerConnection({ iceServers: [] });

        observeCandidates("Peer A", pc1);
        observeCandidates("Peer B", pc2);

        channel = pc1.createDataChannel("demo");

        channel.addEventListener("open", () => {
          status.textContent = "Data channel is open.";
          sendButton.disabled = false;
          closeButton.disabled = false;
          log("Data channel open");
        });

        channel.addEventListener("message", (event) => {
          log("Peer A received:", event.data);
        });

        pc2.addEventListener("datachannel", (event) => {
          const remoteChannel = event.channel;

          remoteChannel.addEventListener("open", () => {
            log("Remote data channel open");
          });

          remoteChannel.addEventListener("message", (messageEvent) => {
            log("Peer B received:", messageEvent.data);
          });
        });

        const offer = await pc1.createOffer();
        await pc1.setLocalDescription(offer);
        await waitForGatheringComplete(pc1);

        await pc2.setRemoteDescription(pc1.localDescription);

        const answer = await pc2.createAnswer();
        await pc2.setLocalDescription(answer);
        await waitForGatheringComplete(pc2);

        await pc1.setRemoteDescription(pc2.localDescription);

        status.textContent =
          "SDP exchanged. Waiting for ICE connectivity and data channel.";
        closeButton.disabled = false;
      } catch (error) {
        status.textContent = "Lab failed: " + error.name;
        log("Error:", error.message);
        document.getElementById("start").disabled = false;
      }
    });

    sendButton.addEventListener("click", () => {
      if (channel && channel.readyState === "open") {
        channel.send("Hello from Peer A");
        log("Message sent.");
      }
    });

    closeButton.addEventListener("click", () => {
      channel?.close();
      pc1?.close();
      pc2?.close();

      sendButton.disabled = true;
      closeButton.disabled = true;
      document.getElementById("start").disabled = false;
      status.textContent = "Peer connections closed.";
      log("Connections closed");
    });
  </script>
</body>
</html>
```

### 14.2. Serve the page on localhost

Any static server can be used. For example, create `server.mjs`:

```js
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";

const html = await readFile(
  new URL("./ice-lab.html", import.meta.url)
);

createServer((req, res) => {
  if (req.url !== "/" && req.url !== "/ice-lab.html") {
    res.writeHead(404).end("Not found");
    return;
  }

  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store"
  });
  res.end(html);
}).listen(8080, "127.0.0.1", () => {
  console.log("Open http://127.0.0.1:8080");
});
```

Run:

```bash
node server.mjs
```

Open `http://127.0.0.1:8080` in a browser. Loopback is usually considered potentially trustworthy for testing WebRTC APIs in development.

### 14.3. Observe the results

1. Open DevTools Console and Network.
2. Click **Create local connection**.
3. Observe candidate type and protocol logged; the lab does not print IPs/ports.
4. Observe gathering transitioning from new to gathering and then complete.
5. Observe ICE state transitioning through checking and connected/completed if the browser establishes a local path.
6. Once the data channel opens, click **Send message**.
7. Confirm the message is received by the other peer.
8. Click **Close peer connection** to close the channel and both connections.
9. Run again to observe a fresh gathering cycle.

The lab uses two peer connections in the same browser with no STUN/TURN configured. Therefore, it does not fully simulate NAT traversal across two Internet networks. To test srflx/relay, you need a STUN/TURN server you manage or are authorized to use, tested across two different networks.

### 14.4. Testing relay policy in an authorized environment

When using your own TURN server and short-lived credentials, you can update the peer connection configuration with:

```js
const pc = new RTCPeerConnection({
  iceTransportPolicy: "relay",
  iceServers: [
    {
      urls: "turn:turn.example.net:3478?transport=udp",
      username: "temporary-user",
      credential: "temporary-credential"
    }
  ]
});
```

When relay policy is enabled, the browser uses only relay candidates. If TURN is unreachable or credentials expire, the connection may fail. Never commit real credentials to source control or public labs.

## 15. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "Having candidates means connected." | Candidates are only potential paths; ICE must verify candidate pairs. |
| "STUN relays media." | STUN supports discovery/checks; TURN relays traffic. |
| "STUN alone always lets WebRTC connect." | NAT/firewalls can block direct paths; TURN fallback is required. |
| "Host candidates always leak LAN IPs." | Browsers may mask host addresses with mDNS and privacy policies. |
| "srflx candidates guarantee peer reachability." | NAT mappings may be incompatible with inbound packets from peers. |
| "relay candidates mean the client is anonymous." | Peers may see only the relay address, but the TURN server still sees connection metadata. |
| "Highest candidate priority always wins." | Connectivity checks and nomination determine which pair is actually chosen. |
| "ICE gathering complete means connection succeeded." | Gathering only finishes candidate collection; connectivity state is a separate step. |
| "ICE restart only requires calling restartIce." | Must create a new offer and exchange SDP via signaling with the other peer. |
| "Signaling is a mandatory part of the WebRTC protocol." | WebRTC does not specify a signaling protocol; applications build their own. |
| "A candidate is peer identity." | Candidates only describe endpoints; peer authentication requires signaling and DTLS fingerprint/session security. |
| "HTTPS makes candidates untamperable." | HTTPS protects the channel to the signaling server; the server still needs auth, authorization, and validation. |
| "Unregistering or closing a page cleans up all TURN allocations immediately." | Transport teardown and timeouts depend on browser/TURN server; monitor allocations and timeouts. |
| "Relay-only eliminates all IP privacy risks." | Relay-only reduces direct IP exposure to peers, but the TURN server still processes source addresses. |

## 16. ICE candidate review checklist

Before shipping a WebRTC feature:

1. **ICE servers:** Are STUN/TURN servers appropriate for target networks?
2. **TURN fallback:** Does the connection work when direct candidates fail?
3. **Credentials:** Are TURN credentials short-lived, properly scoped/quota-limited, and free of hardcoded long-term secrets?
4. **Signaling:** Do offers, answers, and candidates travel over HTTPS/WSS?
5. **Authentication:** Does the server verify peers, rooms, and participation rights before forwarding candidates?
6. **Session binding:** Are candidates bound to session ID, peer ID, and ICE generation/ufrag?
7. **Ordering:** Are candidates arriving before the remote description queued?
8. **End-of-candidates:** Is the end-of-candidates marker handled properly?
9. **Restart:** Are stale candidates handled after an ICE restart?
10. **Privacy:** Are candidates/IPs kept out of unnecessary logs or analytics?
11. **Relay policy:** Is relay-only required for a specific threat model, with cost/latency evaluated?
12. **Candidate parsing:** Is arbitrary regex editing of SDP/candidates avoided?
13. **Network coverage:** Have Wi-Fi, cellular, VPN, corporate networks, and CGNAT been tested?
14. **Diagnostics:** Are gathering state, ICE state, selected pairs, and TURN errors monitored?
15. **Transport security:** Are DTLS-SRTP/DTLS and signaling integrity properly relied upon?
16. **Rate limiting:** Are candidate messages, sizes, and send rates capped?
17. **Cleanup:** Are peer connections, channels, and sessions/rooms cleaned up upon termination?

## 17. Review questions

1. What is an ICE candidate, and why doesn't having a candidate mean a connection succeeded?
2. How do the four candidate types—host, srflx, prflx, and relay—differ?
3. What roles do STUN and TURN play in ICE?
4. Why can't STUN replace TURN on all networks?
5. What fields does a candidate line typically contain?
6. What are foundation and priority used for?
7. What states does iceGatheringState have?
8. How does trickle ICE differ from non-trickle ICE in exchanging candidates?
9. Why can a candidate arrive before the remote description?
10. What is a candidate pair, and how do connectivity checks work?
11. How do a controlling agent and a controlled agent differ?
12. How is the selected candidate pair determined?
13. Why doesn't disconnected always mean ending the session immediately?
14. What must be exchanged over signaling during an ICE restart?
15. What privacy risk does an mDNS host candidate mitigate?
16. What are the advantages and limitations of iceTransportPolicy relay?
17. Why must candidate messages be bound to an authenticated session and peer?
18. How does ICE differ from DTLS-SRTP and application authentication?

**Guiding answers:** (1) A candidate is a potential endpoint; a pair must pass connectivity checks. (2) Host is from local interfaces; srflx is from NAT mapping via STUN; prflx is discovered during checks; relay is allocated by TURN. (3) STUN supports discovery/checks; TURN relays packets. (4) NAT/firewalls can block direct paths even if the mapping is known. (5) Foundation, component, transport, priority, address, port, type, and optional extensions. (6) Foundation groups similar candidates; priority orders checks. (7) new, gathering, complete. (8) Non-trickle waits for gathering to finish; trickle sends candidates as they are discovered. (9) Asynchronous messages may arrive before SDP due to signaling timing. (10) A pair consists of local and remote candidates; ICE sends STUN connectivity checks. (11) The controlling agent decides nomination; the controlled agent coordinates acceptance. (12) ICE checks, nomination, and roles determine the selected pair. (13) It can be a temporary network interruption. (14) New offer/answer with new ICE credentials/generation and new candidates. (15) Reduces direct leakage of private IPs via host candidates. (16) Uses only relay candidates, reducing direct IP exposure to peers, at the cost of higher latency/fees and TURN dependency. (17) Prevents candidate injection, session confusion, or leaking candidates to unauthorized peers. (18) ICE finds the path; DTLS-SRTP protects transport/media; the application authenticates users and authorization.

## 18. References

- [RFC 8445 — Interactive Connectivity Establishment (ICE)](https://www.rfc-editor.org/rfc/rfc8445): ICE procedures, candidates, checklists, roles, and nomination.
- [RFC 8838 — Trickle ICE](https://www.rfc-editor.org/rfc/rfc8838): Exchanging candidates during gathering.
- [RFC 8489 — Session Traversal Utilities for NAT (STUN)](https://www.rfc-editor.org/rfc/rfc8489): STUN messages and NAT discovery.
- [RFC 8656 — Traversal Using Relays around NAT (TURN)](https://www.rfc-editor.org/rfc/rfc8656): TURN allocations and relay transport.
- [W3C — WebRTC 1.0](https://www.w3.org/TR/webrtc/): RTCPeerConnection, candidate events, ICE states, and getStats.
- [MDN — RTCPeerConnection.icecandidate event](https://developer.mozilla.org/en-US/docs/Web/API/RTCPeerConnection/icecandidate_event): Receiving candidates and end-of-candidates.
- [MDN — RTCIceCandidate](https://developer.mozilla.org/en-US/docs/Web/API/RTCIceCandidate): Candidate properties.
- [MDN — WebRTC connectivity](https://developer.mozilla.org/en-US/docs/Web/API/WebRTC_API/Connectivity): ICE, STUN, and TURN in WebRTC connections.
- [MDN — RTCPeerConnection.restartIce()](https://developer.mozilla.org/en-US/docs/Web/API/RTCPeerConnection/restartIce): Restarting ICE when networks change.
- [OWASP — WebRTC Security considerations](https://cheatsheetseries.owasp.org/): Principles for protecting signaling, access control, and client-side data.

**Connection to the web security model:** ICE candidates describe network paths WebRTC can try; STUN helps discover mappings, TURN provides relays, and ICE tests candidate pairs to select transport. Candidates can reveal network metadata, so signaling must authenticate peers, bind candidates to the correct session/generation, and be protected by HTTPS/WSS. ICE only establishes the path; DTLS-SRTP secures transport/media, while authentication and authorization remain the application's responsibility.
