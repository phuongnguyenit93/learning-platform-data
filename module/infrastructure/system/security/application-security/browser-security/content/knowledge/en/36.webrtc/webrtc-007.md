# IP privacy: protecting network addresses in WebRTC

WebRTC enables browsers to establish real-time peer-to-peer connections for audio, video, or data. To find an efficient connection path, ICE gathers and tests multiple network addresses. These addresses can reveal far more information than a typical HTTP request: local IP addresses, public NAT-mapped addresses, network topology, connection types, and sometimes the actual physical network path a device is using.

IP privacy in WebRTC is about controlling who can see those addresses, when addresses are gathered, and which candidate types are permitted. The goal is not merely hiding IPs from peers. Website JavaScript, the signaling server, STUN servers, and TURN servers can observe different parts of the connection path.

No single setting protects every party. mDNS can mask local host addresses from JavaScript and signaling in some browsers; `iceTransportPolicy: "relay"` restricts ICE to relay candidates so peers do not receive the user's direct addresses; TURN forwards media, yet the TURN server still sees the connection's source address. Websites can also still see the public IP of ordinary HTTP requests.

## Learning objectives

After this lesson, you will be able to:

- Explain why ICE can expose more IP addresses than HTTP.
- Distinguish host, server-reflexive, peer-reflexive, and relay candidates.
- Describe the roles of ICE, STUN, TURN, and signaling.
- Distinguish which IPs a website, signaling server, peer, STUN server, and TURN server can observe.
- Explain how mDNS masks local IP addresses in host candidates.
- Configure `iceTransportPolicy: "relay"` and understand TURN-only trade-offs.
- Identify risks when using VPNs, split tunneling, proxies, and multiple network interfaces.
- Delay ICE gathering until the user accepts the call.
- Avoid sending raw candidates or SDP into analytics and unnecessary logs.
- Test IP privacy without exposing real addresses in reports.
- Design fallbacks when TURN is unreachable or candidate privacy reduces connectivity.

## 1. Why can WebRTC expose IPs?

With ordinary HTTP, the web server sees the source IP address of the connection reaching the server, typically the public NAT address or the exit IP of a proxy/VPN. Page JavaScript has no general API to directly read the device's network interface addresses.

WebRTC needs to establish paths between peers. A peer may sit behind NAT, firewalls, or multiple network interfaces. Therefore, ICE must discover addresses and probe viable path pairs.

Candidate addresses are surfaced to the WebRTC application via APIs. The application may forward them via signaling so the remote peer can run connectivity checks. This creates additional exposure surfaces:

- Websites can read candidates from JavaScript and harvest network data.
- Signaling servers can see candidates if the app routes them through the server.
- Peers can learn addresses exchanged in signaling and used for direct connections.
- STUN servers observe the source address of STUN packets.
- TURN servers observe the source address connecting to the relay and forwarding data.

### 1.1 Address types that may appear

| Address type | General example | Meaning |
|---|---|---|
| Private IPv4 | `192.168.x.x`, `10.x.x.x`, `172.16.x.x` to `172.31.x.x` | May reveal a LAN or internal network |
| Link-local IPv4 | `169.254.x.x` | May reveal local interface configuration |
| Local IPv6 | ULA or link-local IPv6 | May reveal IPv6 network structure |
| Public IPv4/IPv6 | Internet-routable address | May reveal ISP, approximate region, or network path |
| TURN relay address | Relay server address | Peer sees the relay instead of the user's direct address |

Not every candidate contains a real IP. Browsers may substitute host addresses with mDNS names or apply candidate filtering policies. Behavior depends on browser, configuration, network, and version.

### 1.2 IP addresses as fingerprinting data

IP addresses can be combined with:

- Network type and ISP.
- Approximate geographic region.
- IPv4/IPv6 availability.
- Number of interfaces or candidates.
- Private subnet structure.
- Latency to peers or relays.
- Connectivity check outcomes.

Even when private addresses are masked, candidate counts or direct connectivity capabilities can still yield fingerprinting signals. Consequently, IP protection must pair with data minimization and retention policies.

## 2. ICE, STUN, TURN, and signaling

### 2.1 ICE

Interactive Connectivity Establishment (ICE) finds a path between two peers. Each peer gathers ICE candidates, exchanges them via signaling, and tests candidate pairs to find a working path.

A connection may test multiple address pairs. Once a suitable pair is chosen, ICE uses that path to carry media or data channels.

### 2.2 STUN

STUN lets a peer learn the public IP and port NAT maps for outbound packets. A STUN server observes incoming packets and replies with mapped address details.

That address typically becomes a server-reflexive candidate (`srflx`). It can expose the public IP the device uses to reach the STUN server.

STUN does not relay media. It assists mapping discovery so peers can attempt direct connections.

### 2.3 TURN

TURN allocates a relay slot. Media or data travels through the relay when direct connections fail or when the app requires relay-only.

The remote peer sees the TURN server's relay address rather than the user's direct address. However, the TURN server still sees the client's source IP connecting to the relay. TURN providers are therefore components that must be trusted and governed.

### 2.4 Signaling

WebRTC does not mandate a single signaling transport. Applications usually send SDP offers/answers and ICE candidates over WebSockets or HTTP.

If the signaling server receives raw candidates, the server can store or log those addresses. TLS protects data in transit, but does not stop the server endpoint from inspecting payloads after decryption.

### 2.5 Connection flow

~~~text
Peer A / Browser                         Peer B / Browser
      |                                         |
      | Gather ICE candidates                   | Gather ICE candidates
      |---- STUN request ----------------------> STUN server
      |<--- mapped address ---------------------|
      |                                         |
      |---- SDP + candidates --> Signaling <----|
      |                                         |
      |<---------- SDP + candidates ------------|
      |                                         |
      |---------- ICE connectivity checks ----->|
      |<--------- ICE connectivity checks ------|
      |                                         |
      +======= direct media/data path ==========+
                     or
      +======= TURN relay path =================+
~~~

The final path can be direct or via TURN. Which candidate types are used determines which IPs peers can observe.

## 3. ICE candidates and IP information

An ICE candidate contains address, port, transport, priority, and candidate type details. Candidates may appear inside SDP or be forwarded incrementally via trickle ICE.

### 3.1 Host candidate

A host candidate represents a peer's local interface address. This can be a private IPv4 address, IPv6 address, or another address on a network interface.

If an interface is assigned a globally routable address directly, a host candidate can also be a public address. Thus, the `host` type describes the candidate source—it does not guarantee the address is private.

If exposed directly, host candidates can reveal internal subnets, network topology, or provide an identifier linking browsing sessions.

Browsers can mask host IPs with mDNS hostnames such as:

~~~text
a1b2c3d4-....local
~~~

`.local` names do not directly disclose local IP addresses to JavaScript. In environments reachable on the same LAN, the ICE agent can resolve the name via mDNS during connectivity checks.

mDNS host obfuscation mitigates local IP leakage, but does not mean all network information is hidden.

### 3.2 Server-reflexive candidate (`srflx`)

Server-reflexive candidates reflect the mapped address observed by a STUN server behind NAT.

This address is usually the public IP of the network path sending STUN packets. It may differ from the address seen by the web server if WebRTC and HTTP traverse different interfaces or routes.

### 3.3 Peer-reflexive candidate (`prflx`)

Peer-reflexive candidates can be discovered during ICE connectivity checks when a peer receives STUN packets from an address not yet present in its known candidate list.

This candidate typically appears during connectivity checks rather than being gathered and signaled upfront.

### 3.4 Relay candidate

Relay candidates are allocated by a TURN server. The candidate holds the relay allocation address peers use to send data via TURN.

When using only relay candidates, the remote peer does not need to know the user's direct address to exchange media. However, the TURN server must still know the client's source address to maintain the allocation and forward packets.

### 3.5 Candidate comparison

| Candidate type | Source | Potential exposure | Mitigation |
|---|---|---|---|
| `host` | Local interface | Private/local IP, LAN topology | Browser mDNS, relay-only |
| `srflx` | STUN mapping | Public mapped IP | Relay-only; constrain network paths |
| `prflx` | Connectivity checks | Peer-reflexive address | Relay-only; enforce ICE policies |
| `relay` | TURN allocation | Relay address, not peer's direct IP | Trusted TURN provider, protect logs |

## 4. Who sees which address?

Clearly identify which observer you are protecting against before choosing a solution.

| Observer | Can see | Mitigation |
|---|---|---|
| Website JavaScript | Candidates exposed by browser APIs | Browser IP handling, mDNS, relay-only |
| Signaling server | SDP/candidates sent by clients via signaling | Relay-only, minimize logging, short candidate retention |
| Remote peer | Exchanged candidates and chosen path | Relay-only, delay ICE until call acceptance |
| STUN server | Source address of STUN packets | Trusted server, limit unnecessary servers |
| TURN server | Source address connecting to relay and session metadata | Trusted TURN provider, low retention |
| HTTP web server | Public source IP of HTTP requests | VPN/proxy/network routing; WebRTC policies do not hide this |

### 4.1 Websites can still learn public IPs via HTTP

`iceTransportPolicy: "relay"` does not prevent a website from seeing the public IP of HTTP requests. The web server still receives connections from the user's network address or proxy exit.

Relay-only primarily protects direct ICE candidates from being used and shared with peers. It is not a VPN and does not hide all browser traffic.

### 4.2 Signaling server is an observation point

If the application sends SDP containing candidates through a signaling server, the server can read the payload. Using WSS or HTTPS alone does not hide contents from the server itself.

To minimize retention:

- Never write SDP/candidates into access logs or analytics.
- Do not persist candidates in databases longer than required.
- Delete signaling sessions once calls finish.
- Avoid logging raw candidates in error reporting.
- Use relay-only if you want to avoid sending direct addresses to the signaling server.

### 4.3 Peers and websites are not the same party

An application may trust the website while not yet trusting the remote peer—for example, an incoming call from a stranger. In that case, the website may need connectivity details to operate, while preventing the peer from learning the user's direct IP.

Relay-only is a key option to curb exposing direct IPs to peers.

## 5. mDNS host candidates and their limits

Some browsers replace private IPs in host candidates with mDNS hostnames before exposing them to web applications.

For example, a candidate may look like:

~~~text
candidate:... 1 udp ... device-random-name.local 54321 typ host
~~~

Instead of:

~~~text
candidate:... 1 udp ... 192.168.1.25 54321 typ host
~~~

### 5.1 What does mDNS help with?

- Prevents JavaScript from directly reading private interface IPs.
- Reduces signaling servers or peers receiving private IPs through masked candidates.
- Supports certain same-LAN connections by resolving mDNS names during ICE.
- Reduces one source of fingerprinting based on private IPs.

### 5.2 mDNS does not protect every IP

mDNS primarily addresses local host address exposure. It does not hide server-reflexive candidates containing public mapped addresses.

If the application still sends `srflx` candidates through signaling, peers can see the public IP. To prevent peers from learning direct IPs, consider relay-only.

### 5.3 mDNS is not uniform across all browsers

Implementation details, hostname generation rules, and resolution behavior can differ across browsers, operating systems, corporate networks, and versions.

Do not build applications assuming every host candidate will always be `.local`. Inspect actual candidates exposed by browsers in your target environment.

mDNS hostnames can also leak fingerprinting signals such as interface counts or reachability in certain contexts. It is an address-masking layer, not an anonymity guarantee.

## 6. Relay-only via iceTransportPolicy

WebRTC provides `iceTransportPolicy` inside `RTCConfiguration`.

Two standard values are commonly used:

- `all`: the ICE agent may use appropriate candidates per browser policy.
- `relay`: the ICE agent uses only relay candidates, such as those routed via TURN.

`all` is the default. Even when `all` is selected, the browser may still apply internal candidate filtering policies for privacy or security.

Example:

~~~js
const pc = new RTCPeerConnection({
  iceServers: [
    {
      urls: [
        "turn:turn.example.test:3478?transport=udp",
        "turns:turn.example.test:5349?transport=tcp"
      ],
      username: "short-lived-user",
      credential: "short-lived-password"
    }
  ],
  iceTransportPolicy: "relay"
});
~~~

With this configuration, ICE uses only relay candidates. Applications must issue short-lived TURN credentials from the backend and never embed static usernames/passwords in JavaScript bundles.

### 6.1 What is protected?

Relay-only prevents remote peers from receiving the user's direct IP addresses via host/srflx candidates used for the connection. It also limits candidates exposed to the application per ICE agent policy.

However:

- Websites can still learn the public IP via HTTP requests.
- The TURN server sees the client's source IP.
- The signaling server still sees candidates passed through signaling.
- Browser extensions or local software fall outside this API's threat model.
- Relay-only cannot be treated as protection against all forms of network tracking.

### 6.2 Trade-offs of relay-only

| Benefit | Cost or limitation |
|---|---|
| Peer does not need direct IP | All media/data must traverse TURN |
| Reduces IP exposure via ICE candidates | Increases latency and relay bandwidth |
| Reduces risk of peers probing internal networks | Calls may fail if TURN goes down |
| Centralized path control | Increases TURN operational costs |
| Suited for untrusted peers | Quality depends on relay location and capacity |

Relay-only fits calls with strangers, sensitive advisory services, or products prioritizing masking user IPs from peers over optimizing direct paths.

### 6.3 TURN must be properly configured

TURN servers must be reachable over transports compatible with user networks. Some networks block UDP; TURN over TCP or TLS can serve as fallback.

TURN servers should:

- Use short-lived, expiring credentials.
- Enforce allocation and bandwidth limits.
- Have rate limiting and monitoring.
- Avoid retaining IPs/call metadata longer than required.
- Be placed in geographic regions matching data policies.
- Enforce authentication and relay abuse controls.

Never use an unknown public TURN server operated by third parties for sensitive data.

## 7. Delaying ICE gathering until user acceptance

A website might create an `RTCPeerConnection` and start gathering candidates before the user accepts the call. This can leak network addresses or online presence earlier than expected.

For incoming calls from strangers, the application can delay creating offers/answers or calling `setLocalDescription()` until the user clicks Accept.

Model:

~~~text
Incoming call arrives
      |
      v
Display caller details
      |
      v
User clicks Accept?
   |             |
   No           Yes
   |             |
Do not start   Create/complete
ICE gathering  PeerConnection
                 |
                 v
           Exchange candidates
~~~

### 7.1 Example delaying PeerConnection

~~~js
let peerConnection = null;

async function acceptCall(turnConfig) {
  peerConnection = new RTCPeerConnection({
    iceServers: turnConfig.iceServers,
    iceTransportPolicy: "relay"
  });

  const channel = peerConnection.createDataChannel("control");

  peerConnection.onicecandidate = event => {
    if (event.candidate) {
      sendCandidateThroughSignaling(event.candidate);
    }
  };

  const offer = await peerConnection.createOffer();
  await peerConnection.setLocalDescription(offer);

  sendOfferThroughSignaling(offer);
  return channel;
}
~~~

This example illustrates initiating PeerConnection only after user acceptance. In real apps, signaling and SDP offer/answer must align with caller/callee roles.

Camera/microphone permissions are not required for ICE candidates to appear. Data channels or receive-only peer connections can still trigger ICE. Therefore, do not treat camera permission as an IP protection boundary.

### 7.2 Do not send candidates before consent

If a product wants peers not to learn IPs before user acceptance, ensure the application does not send candidates or candidate-bearing SDP over signaling prematurely.

Delaying only the call UI is insufficient if background code has already created a PeerConnection and transmitted candidates.

## 8. Candidate filtering and signaling

Applications typically receive candidates via the `icecandidate` event:

~~~js
pc.onicecandidate = event => {
  if (event.candidate) {
    sendCandidateThroughSignaling(event.candidate);
  }
};
~~~

Candidates can carry addresses. If the application wants peers to receive only relay candidates, configure relay-only directly on the ICE agent from the start.

### 8.1 Do not rely solely on post-exposure candidate filtering

Example:

~~~js
pc.onicecandidate = event => {
  if (!event.candidate) return;

  if (event.candidate.type === "relay") {
    sendCandidateThroughSignaling(event.candidate);
  }
};
~~~

This code only restricts which candidates are sent to the peer. It does not stop page JavaScript from reading host/srflx candidates earlier, nor does it stop other same-origin scripts from inspecting objects if permitted.

If the goal is minimizing IPs seen or used by application JavaScript, rely on browser IP privacy controls where available and `iceTransportPolicy: "relay"` when candidates must be constrained. Signaling-side filtering is an extra layer for the peer, not a substitute for relay policy.

### 8.2 Do not edit SDP with regex

Never strip candidate lines from SDP using arbitrary regexes. Altering SDP can break ICE credentials, media sections, or candidate gathering states.

Use WebRTC APIs and standard policies to restrict candidates. If the application must emit only relay candidates, enforce it in `onicecandidate` alongside relay-only configuration so non-relay candidates are never used unintentionally.

### 8.3 Never log raw SDP

SDP can contain ICE username fragments, passwords, fingerprints, and candidate addresses. Treat SDP as sensitive session data:

- Never write raw SDP to analytics.
- Never store it in production application logs.
- Never attach it to crash reports without redaction.
- Purge signaling payloads after sessions conclude per retention policy.

## 9. VPNs, proxies, and split tunneling

Users may enable a VPN or proxy to mask their real public address. However, WebRTC may take a different network path from HTTP depending on the OS, VPN routes, and browser configuration.

### 9.1 Split tunneling

Split tunneling routes only a subset of traffic through the VPN. If HTTP traverses the VPN while WebRTC UDP/STUN uses the direct network interface, the STUN server may observe the ISP's public IP instead of the VPN exit.

This does not always happen; results depend on routing tables, firewalls, VPN clients, and browser implementations. RFC 8828 notes this as a consideration when handling IP privacy.

### 9.2 HTTP proxies are not WebRTC proxies

An HTTP proxy may handle only HTTP/HTTPS. WebRTC media typically uses UDP and may bypass that proxy.

To control WebRTC traffic, configure proper network policies or TURN servers rather than relying solely on browser proxy settings.

### 9.3 VPNs do not replace relay-only

A VPN can alter the source address seen on certain network routes. Yet peers may still receive host candidates or other addresses depending on browser and routing.

If the product requirement is that peers must never learn direct IPs, relay-only is an explicit ICE-layer control. VPNs are an additional network layer that must be tested with split tunneling, IPv6, and real interfaces.

### 9.4 IPv6 and multiple interfaces

A device can have IPv4, IPv6, Wi-Fi, Ethernet, VPN, and virtual interfaces simultaneously. Checking only a single IPv4 address is insufficient to evaluate IP privacy.

Testing must inspect IPv4/IPv6 candidates, host/srflx/relay types, and actual routing paths.

## 10. Browser IP handling and mDNS

RFC 8828 describes WebRTC address-handling levels balancing performance and privacy. Depending on the browser, policies can restrict interfaces, private addresses, or candidate exposure.

Web applications have no standard API to force every internal browser IP-handling policy. Configuring `iceTransportPolicy` is the standard application-level control to restrict ICE candidates to relay.

### 10.1 Default route and related addresses

A browser may prefer the default route to avoid touching every interface. However, depending on policy, the private address of the chosen interface may still be used or exposed as a host candidate.

### 10.2 Default route only

Policies restricting to the default route without exposing private addresses reduce internal network disclosure. However, direct connectivity may degrade, NAT hairpinning may occur, or connections may require TURN.

### 10.3 mDNS hostnames

mDNS replaces private IPs in host candidates with randomized or unique `.local` names. This local-address masking technique is described in IETF specifications for mDNS ICE candidates.

Do not rely on mDNS to hide public IPs. Server-reflexive candidates can still reveal public mapped addresses if permitted by policy.

## 11. Designing privacy around the threat model

Before selecting a policy, answer three questions:

1. Who are we hiding the IP from?
2. Are lower quality or higher costs acceptable?
3. Is direct peer-to-peer required to hit target latency and bandwidth?

### 11.1 Reference protection levels

| Goal | Measure |
|---|---|
| Reduce private IP exposure to website JS | Rely on browser IP handling/mDNS; use relay-only if candidates must be restricted |
| Reduce direct IP exposure to remote peer | `iceTransportPolicy: "relay"` and TURN |
| Avoid sending candidates before user accepts | Delay ICE negotiation/gathering and signaling |
| Reduce signaling server address retention | Relay-only, avoid logging SDP/candidates, short retention |
| Limit data retained by TURN provider | Vet provider, minimize logs and retention |
| Reduce HTTP IP exposure | VPN/proxy or appropriate network architecture; relay-only does not solve this |
| Curb fingerprinting | Minimize candidates, avoid collecting/storing IPs, restrict telemetry |

### 11.2 Calls with strangers

A sound policy includes:

- Do not initiate ICE gathering before the user accepts.
- Use relay-only for untrusted peers.
- Issue short-lived TURN credentials.
- Share only relay candidates over signaling.
- Upgrade to direct candidates only after informing the user and obtaining consent, if permitted by product design.
- Close PeerConnection and clear signaling data when calls end.

### 11.3 Internal calls or corporate networks

Corporate networks may want direct host candidates for fast LAN connections and lower TURN costs. In that case:

- Evaluate mDNS and browser policies.
- Avoid unnecessary logging of private IPs.
- Configure enterprise TURN if needed.
- Clearly define which peers are trusted.
- Assess cross-context fingerprinting risks.

Do not enable relay-only globally across all environments if the product needs direct LAN connectivity and already enforces appropriate privacy controls.

## 12. Example inspecting candidates without logging IPs

During debugging, you can inspect candidate types and transports without printing actual addresses:

~~~js
async function inspectIceCandidates() {
  const pc = new RTCPeerConnection({
    iceServers: [
      { urls: "stun:stun.example.test:3478" }
    ]
  });

  // Data channel adds an application m-line to initiate ICE.
  pc.createDataChannel("privacy-check");

  pc.onicecandidate = event => {
    if (!event.candidate) {
      console.log("ICE gathering complete");
      return;
    }

    const candidate = event.candidate;

    console.table({
      type: candidate.type,
      protocol: candidate.protocol,
      address: candidate.address ? "[redacted]" : null,
      port: candidate.port,
      relatedAddress: candidate.relatedAddress ? "[redacted]" : null
    });
  };

  const offer = await pc.createOffer();
  await pc.setLocalDescription(offer);
  return pc;
}

inspectIceCandidates();
~~~

Never log `candidate.candidate` or full SDP because those strings can contain addresses and session details.

Relay-only example:

~~~js
const pc = new RTCPeerConnection({
  iceServers: [
    {
      urls: "turns:turn.example.test:5349?transport=tcp",
      username: "ephemeral-user",
      credential: "ephemeral-password"
    }
  ],
  iceTransportPolicy: "relay"
});
~~~

Credentials in the example are placeholders. In production, the backend should issue short-lived TURN credentials scoped per user/session.

## 13. Testing IP privacy

Test only on devices, browser profiles, and signaling/TURN servers you control. Never include real IPs in tickets, public screenshots, or reports.

### 13.1 Observing candidate types

1. Create an `RTCPeerConnection` in a lab page.
2. Register `onicecandidate`.
3. Record `candidate.type`, `protocol`, and candidate count.
4. Redact `address`, `relatedAddress`, and raw candidate strings.
5. Repeat across Wi-Fi, Ethernet, VPN, and IPv6 where available.

The goal is understanding candidate types and policy behavior, not harvesting personal addresses.

### 13.2 Comparing mDNS

- Use a browser supporting mDNS host candidates.
- Inspect redacted host candidates.
- Check whether candidates end in `.local`.
- Do not attempt to resolve or publish real private IPs.
- Compare behavior across browsers and network environments.

Do not treat seeing `.local` as proof that all IPs are masked.

### 13.3 Comparing `all` and `relay`

Create two PeerConnections:

~~~js
async function comparePolicies() {
  const directPC = new RTCPeerConnection({
    iceServers: [
      { urls: "stun:stun.example.test:3478" }
    ],
    iceTransportPolicy: "all"
  });

  const relayPC = new RTCPeerConnection({
    iceServers: [
      {
        urls: "turn:turn.example.test:3478?transport=udp",
        username: "ephemeral-user",
        credential: "ephemeral-password"
      }
    ],
    iceTransportPolicy: "relay"
  });

  directPC.createDataChannel("direct-probe");
  relayPC.createDataChannel("relay-probe");

  const directOffer = await directPC.createOffer();
  await directPC.setLocalDescription(directOffer);

  const relayOffer = await relayPC.createOffer();
  await relayPC.setLocalDescription(relayOffer);

  return { directPC, relayPC };
}

comparePolicies();
~~~

Compare:

- Candidate counts and types.
- Which candidates are sent over signaling.
- Whether connection setup succeeds.
- RTT and packet loss.
- Whether media drops when TURN is unreachable.

Do not log real addresses. Only types, transports, outcomes, and stripped performance metrics are needed.

### 13.4 Testing split tunneling

If a VPN lab environment is available:

1. Confirm HTTP follows the expected route using an approved internal test service.
2. Run WebRTC candidate gathering.
3. Compare candidate types and routes observed by STUN/TURN servers.
4. Test both IPv4 and IPv6.
5. Test full-tunnel and split-tunnel VPN modes.
6. Confirm no candidates fall outside desired policy.

Do not rely on arbitrary public "WebRTC leak test" websites as sole evidence. Those tools may collect your addresses and candidates. Prefer self-managed labs or approved testing services.

### 13.5 Checking signaling and logging

- Verify the signaling server does not log raw SDP/candidates.
- Verify reverse proxy logs do not capture signaling payloads.
- Verify analytics receive no IPs or candidate strings.
- Verify TURN credentials are never logged.
- Delete signaling sessions after calls finish.

## 14. Common misconceptions

### 14.1 Thinking HTTPS stops WebRTC from exposing IPs

HTTPS protects requests to the web server in transit. It does not prevent ICE from gathering candidates to establish peer connections.

### 14.2 Thinking mDNS hides all addresses

mDNS mainly masks host/private addresses in candidates. Server-reflexive candidates can still expose the public mapped IP.

### 14.3 Thinking VPNs always tunnel WebRTC

VPNs may split-tunnel or route UDP/IPv6 differently from HTTP. Always test the actual ICE path.

### 14.4 Thinking STUN is a relay

STUN helps discover mapped addresses. TURN relays media through an intermediary.

### 14.5 Thinking relay-only hides IPs from everyone

Relay-only prevents peers from seeing direct addresses. The TURN provider still sees the source address, and the HTTP server still sees the request's public IP.

### 14.6 Thinking candidate filtering in signaling is enough

Page JavaScript still observes candidates prior to filtering. Use relay-only if you want the ICE agent not to use/expose non-relay candidates per policy.

### 14.7 Thinking camera permission is required to expose IPs

ICE can run with data channels or receive-only media connections. Never assume IPs cannot be gathered before camera permission is granted.

### 14.8 Thinking every candidate must be sent to the peer

The application controls signaling. Peers receive only the candidates exchanged by the app, though page JavaScript may already observe candidates via browser APIs.

### 14.9 Thinking candidate IPs are merely technical metadata

Candidates can disclose internal networks, ISPs, approximate locations, or create fingerprints. Treat them as sensitive data.

### 14.10 Thinking disabling WebRTC is the only solution

You can retain WebRTC and balance privacy with user experience using mDNS, relay-only, delayed ICE, short signaling retention, and reliable TURN.

## 15. IP privacy review checklist

- [ ] Clarified whether IPs must be protected from the website, signaling server, peer, or TURN provider.
- [ ] Understood host, srflx, prflx, and relay candidates.
- [ ] Avoided logging raw SDP, candidate strings, or unnecessary IP addresses.
- [ ] Evaluated mDNS host candidates on target browsers.
- [ ] Did not treat mDNS as a public IP masking control.
- [ ] Used `iceTransportPolicy: "relay"` when direct IPs must be hidden from peers.
- [ ] Provisioned TURN servers with UDP and TCP/TLS matching user networks.
- [ ] Issued short-lived TURN credentials without embedding static secrets in bundles.
- [ ] Evaluated RTT, packet loss, bandwidth, and relay costs.
- [ ] Delayed ICE gathering for calls from untrusted peers.
- [ ] Prevented sending SDP/candidates before user acceptance when required by product design.
- [ ] Did not treat candidate filtering as a replacement for relay-only.
- [ ] Evaluated VPNs, split tunneling, proxies, and IPv6.
- [ ] Enforced a retention policy on the signaling server for SDP/candidates.
- [ ] Verified clear logging and retention policies with the TURN provider.
- [ ] Did not mistake IP privacy for authentication or authorization.
- [ ] Implemented fallback when TURN is unavailable.
- [ ] Tested in lab environments, redacted addresses, and avoided publishing real IPs.
- [ ] Tested both browser and native peers if the product supports both.

## 16. Practice exercises

Perform these using browsers, signaling, and lab TURN servers you control. Use simulated data and never include real IP addresses in public documentation.

### Exercise 1: Classify ICE candidates

Create a PeerConnection with a lab STUN server. Observe candidate types without logging addresses. Explain how host, srflx, prflx, and relay differ.

### Exercise 2: Observe mDNS host candidates

Use a browser supporting mDNS. Inspect redacted host candidates and verify whether they show direct IPs or `.local` hostnames. Note differences across browser versions.

### Exercise 3: Compare all and relay

Create two PeerConnections with `iceTransportPolicy` set to `all` and `relay`. Compare candidate types, connection success, RTT, and media paths.

### Exercise 4: TURN-only and relay failure

Stop the lab TURN server or block transport. Observe relay-only having no usable candidates and failing to connect. Restore TURN and confirm reconnection.

### Exercise 5: Delay ICE until Accept

Build an incoming call screen. Create the PeerConnection and start offer/answer only after the user clicks Accept. Verify signaling receives no candidates beforehand.

### Exercise 6: Test split tunneling

In a VPN lab, compare HTTP routes and STUN/TURN routes over IPv4/IPv6. Identify whether any non-VPN interfaces participate in candidate gathering.

### Exercise 7: Redact signaling logs

Send SDP and ICE candidates through lab signaling. Configure logs to store only session ID, candidate type, and connection state; omit addresses or raw SDP. Verify retention cleanup.

### Exercise 8: Post-call data audit

End the call, close PeerConnection, clear signaling state, and verify no candidates/IPs remain in application logs or analytics.

## 17. Self-check questions

**1. Why can WebRTC expose IPs that HTTP does not expose to JavaScript?**

ICE needs to gather multiple addresses to find peer-to-peer paths and surfaces candidates to the application, whereas standard HTTP exposes only the request's source address to the web server.

**2. What does a host candidate represent?**

A peer's local interface address; browsers may mask private IPs using mDNS hostnames.

**3. How is a server-reflexive candidate created?**

A STUN server observes the mapped address of packets crossing NAT and returns it so ICE can build a candidate.

**4. How does a TURN relay candidate help IP privacy?**

Peers use the TURN server's relay address instead of the user's direct address.

**5. Does mDNS hide public IPs?**

No. It primarily masks private host addresses; srflx candidates can still expose public mapped addresses.

**6. What does `iceTransportPolicy: "relay"` do?**

Restricts ICE to relay candidates, curbing direct IP exposure to peers.

**7. Does relay-only hide the IP from the TURN server?**

No. The TURN server still sees the client's source address connecting to the relay.

**8. Why can a VPN fall short?**

Split tunneling or differing routing tables can cause WebRTC/STUN to traverse interfaces outside the VPN while HTTP stays inside.

**9. Why delay ICE for calls from strangers?**

To avoid gathering and sending candidates before the user accepts, reducing premature IP or online-status leakage.

**10. Why shouldn't raw SDP/candidates be logged?**

They can contain IP addresses, ICE credentials, or session metadata, creating privacy and fingerprinting risks.

## Key takeaways

WebRTC needs ICE candidates to find connection paths, yet candidates can expose private, public, and network-topology addresses. mDNS helps mask local host IPs in some browsers; `iceTransportPolicy: "relay"` uses TURN to limit peers from seeing direct IPs. Clearly identify whom to protect against, delay ICE until user acceptance, secure signaling and TURN logs, test VPNs/IPv6, and never treat a single control as complete anonymity.

## References

- [RFC 8828: WebRTC IP Address Handling Requirements](https://www.rfc-editor.org/rfc/rfc8828.html)
- [RFC 8827: WebRTC Security Architecture](https://www.rfc-editor.org/rfc/rfc8827.html)
- [RFC 8445: Interactive Connectivity Establishment (ICE)](https://www.rfc-editor.org/rfc/rfc8445.html)
- [RFC 8489: Session Traversal Utilities for NAT (STUN)](https://www.rfc-editor.org/rfc/rfc8489.html)
- [RFC 8656: Traversal Using Relays around NAT (TURN)](https://www.rfc-editor.org/rfc/rfc8656.html)
- [W3C: WebRTC 1.0](https://www.w3.org/TR/webrtc/)
- [MDN: WebRTC connectivity](https://developer.mozilla.org/en-US/docs/Web/API/WebRTC_API/Connectivity)
- [MDN: RTCPeerConnection configuration and iceTransportPolicy](https://developer.mozilla.org/en-US/docs/Web/API/RTCPeerConnection/RTCPeerConnection)
- [IETF: Using Multicast DNS to protect privacy when exposing ICE candidates](https://datatracker.ietf.org/doc/draft-ietf-mmusic-mdns-ice-candidates/)
