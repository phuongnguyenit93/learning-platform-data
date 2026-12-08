# Peer connection

## Learning objectives

After this lesson, you will be able to:

- Explain the role of `RTCPeerConnection` in establishing media and data connections between peers.
- Describe offer/answer, SDP, ICE candidates, STUN, and TURN during connection setup.
- Identify sensitive data that can appear in signaling and ICE candidates, especially IP addresses.
- Understand how DTLS-SRTP protects media and DTLS protects WebRTC data channels, along with the limitations of these mechanisms.
- Design authenticated signaling with room/peer authorization and message validation before forwarding.
- Choose an ICE configuration aligned with privacy requirements and inspect connection states using DevTools.

## 1. What is a peer connection?

WebRTC enables two or more devices to exchange real-time audio, video, and data. In the browser, `RTCPeerConnection` is the object that manages the connection between a local peer and a remote peer. It coordinates media negotiation, path discovery, encrypted transport setup, and connection state tracking.

A peer connection can carry:

- Audio tracks from a microphone or other audio sources.
- Video tracks from a camera, screen, or other video sources.
- Data channels to send application-specific data such as chat, game state, or file chunks.

A peer connection does not provide user accounts, identity, or meeting room access control on its own. Applications typically need a signaling service so two peers can exchange connection setup metadata. The signaling service is responsible for authenticating users, verifying they are authorized to join the room, and delivering messages to the right peer.

A direct connection normally routes media directly between two devices. If NAT or firewalls prevent a direct connection, ICE can select a relay path via a TURN server. Many applications also use an SFU or media server to distribute streams to multiple participants; in those cases, the network model and trust boundaries differ from pure peer-to-peer connections.

## 2. Components of the connection process

### 2.1. Signaling

WebRTC does not mandate a single signaling protocol. Applications may use WebSocket, HTTPS, WebTransport, or another mechanism to transfer offers, answers, and ICE candidates between peers. Signaling typically exchanges:

- SDP offers and SDP answers describing media capabilities, codecs, transport, and setup details.
- ICE candidates describing addresses/ports and path types a peer can use.
- Control messages such as joining a room, leaving a room, rejecting a call, or restarting ICE.

Signaling is a critical security boundary. If an attacker can read or modify signaling messages, they can try to swap the target peer, inject candidates, replay offers, or tamper with the fingerprint in SDP. The signaling channel must be protected with HTTPS/WSS, session authentication, and server-side authorization checks.

### 2.2. SDP offer and answer

SDP (Session Description Protocol) is a text format describing a session. The offerer creates an offer and sends it via signaling; the other peer sets the remote description, creates an answer, and sends the answer back. Both sides set local/remote descriptions to negotiate shared parameters.

Example creating an offer:

```js
const peer = new RTCPeerConnection({
  iceServers: [
    { urls: "stun:stun.example.net:3478" }
  ]
});

const offer = await peer.createOffer();
await peer.setLocalDescription(offer);

await signaling.send({
  type: "offer",
  callId,
  description: peer.localDescription
});
```

The peer receiving the offer can handle it as follows:

```js
await peer.setRemoteDescription(message.description);

const answer = await peer.createAnswer();
await peer.setLocalDescription(answer);

await signaling.send({
  type: "answer",
  callId,
  description: peer.localDescription
});
```

These snippets illustrate part of a signaling flow; `signaling`, `callId`, and management of the `peer` object must be implemented by the application. In real applications, handle simultaneous offers, invalid signaling states, canceled calls, and errors when setting descriptions. The *perfect negotiation* pattern can handle situations where both peers create offers at the same time (glare) instead of assuming one side always offers first.

SDP is not benign data. It can contain ICE username fragments/passwords, DTLS fingerprints, codecs, media directions, application metadata, and candidate addresses. Do not write full SDP into public logs or send it to unnecessary analytics.

### 2.3. ICE, STUN, and TURN

ICE (Interactive Connectivity Establishment) finds a viable pair of network paths between two peers. The browser gathers ICE candidates, runs connectivity checks, and selects a working path.

| Component | Role | Security and privacy notes |
| --- | --- | --- |
| Host candidate | Local network interface address of the device. | May reveal internal network info; modern browsers may use mDNS to mask host addresses in some cases. |
| Server-reflexive candidate (`srflx`) | Public address observed via STUN. | May reveal the user's public IP address to the peer or signaling components. |
| Relay candidate (`relay`) | Address allocated by a TURN server to forward traffic. | The peer sees the relay address; the TURN server can still observe the client's network address connecting to it. |
| STUN | Assists with discovering mapped addresses and checking connectivity across NAT. | STUN does not authenticate application users and does not encrypt media. |
| TURN | Relays traffic when direct paths fail or policy requires relaying. | Requires time-limited credentials, quota limits, and protection against becoming an open relay. |

Example STUN and TURN configuration:

```js
const peer = new RTCPeerConnection({
  iceServers: [
    { urls: "stun:stun.example.net:3478" },
    {
      urls: [
        "turn:turn.example.net:3478?transport=udp",
        "turns:turn.example.net:5349?transport=tcp"
      ],
      username: shortLivedTurnUsername,
      credential: shortLivedTurnCredential
    }
  ]
});
```

Do not embed long-lived TURN secrets in JavaScript. The browser needs credentials to use TURN, so users can inspect temporary credentials in runtime or the Network tab. The server should issue short-lived credentials, cap bandwidth/data, and bind them to a session or user by design.

## 3. Trickle ICE and candidate exchange

ICE gathering can happen after the application sets the local description. With Trickle ICE, each candidate is sent via signaling as soon as it is gathered rather than waiting for all candidates to finish gathering.

```js
peer.addEventListener("icecandidate", (event) => {
  if (!event.candidate) {
    signaling.send({ type: "ice-complete", callId });
    return;
  }

  signaling.send({
    type: "ice-candidate",
    callId,
    candidate: event.candidate
  });
});
```

Receiving peer handling a candidate:

```js
await peer.addIceCandidate(message.candidate);
```

In real applications, handle candidates arriving before the remote description is set. You can buffer candidates in a queue and add them to the peer connection after `setRemoteDescription()` succeeds. Candidates must also be bound to the right call, peer, and ICE generation; stale candidates from before an ICE restart must not be mixed into the new session.

Do not forward candidates solely based on a client-sent `callId`. The server must verify that the socket belongs to that call and the sender is an authorized member. When a call ends, clear the associated signaling state and candidate queue.

## 4. Creating peer connections and managing state

`RTCPeerConnection` provides events/states so the application knows which stage the connection is in:

| Property | Meaning |
| --- | --- |
| `signalingState` | Offer/answer negotiation state, such as `stable`, `have-local-offer`, or `have-remote-offer`. |
| `iceGatheringState` | Candidate gathering state: `new`, `gathering`, or `complete`. |
| `iceConnectionState` | ICE state: `new`, `checking`, `connected`, `completed`, `failed`, `disconnected`, or `closed`. |
| `connectionState` | Aggregate state of the transports in the peer connection, including `new`, `connecting`, `connected`, `disconnected`, `failed`, and `closed`. |

Example monitoring state:

```js
peer.addEventListener("connectionstatechange", () => {
  switch (peer.connectionState) {
    case "connected":
      showCallStatus("Connected");
      break;
    case "disconnected":
      showCallStatus("Attempting to restore connection");
      break;
    case "failed":
      showCallStatus("Unable to establish connection");
      break;
    case "closed":
      showCallStatus("Call ended");
      break;
  }
});
```

`disconnected` can be a transient state caused by network changes. The application should have a reasonable retry/ICE restart strategy, avoiding infinite peer connection creation or automatic reconnects without verifying the session and call permissions remain valid.

When ending a call, call `peer.close()`, stop application-owned tracks when no longer needed, remove listeners, and clear signaling data. Closing the peer connection does not automatically revoke microphone/camera permissions if tracks or streams are still held and used elsewhere by the application.

## 5. Protecting media transport

WebRTC uses transport-layer encryption mechanisms:

- Audio/video media are typically protected by SRTP; keys are established via DTLS, forming DTLS-SRTP.
- Data channels use SCTP running over DTLS, so data channel payloads are also protected in transit.
- The DTLS certificate fingerprint is included in SDP so the peer can verify the transport key identity during setup.

These mechanisms protect data in transit between the two DTLS endpoints. They do not authenticate user accounts, verify room authorization, or prevent a compromised signaling server from routing SDP to the wrong peer.

If an attacker can tamper with SDP or fingerprints in signaling undetected, they may induce both sides to establish transport with an unintended endpoint. Therefore, signaling needs authenticity and integrity: use HTTPS/WSS, authenticate senders, check room membership, bind offers/answers to server-managed call IDs and peer IDs, and never allow clients to alter recipients arbitrarily.

In an SFU model, each browser typically establishes a DTLS-SRTP connection with the SFU. The SFU can decrypt media to route, transcode, or process streams and then re-encrypt for recipients. Therefore, hop-by-hop DTLS-SRTP does not mean media is end-to-end encrypted between users. If security requirements dictate that the SFU must not read content, additional media-layer E2EE (such as frame encryption/insertable streams where platform-supported), key management, and separate peer verification must be designed. Never claim E2EE merely because the app uses WebRTC.

## 6. Permissions for microphone, camera, and screen

Creating an `RTCPeerConnection` does not grant device permissions. Applications normally acquire media via `getUserMedia()` or `getDisplayMedia()` and then add tracks to the peer connection.

```js
const localStream = await navigator.mediaDevices.getUserMedia({
  audio: true,
  video: {
    width: { ideal: 1280 },
    height: { ideal: 720 }
  }
});

for (const track of localStream.getTracks()) {
  peer.addTrack(track, localStream);
}
```

`getUserMedia()` requires a secure context and user consent. Permissions can be denied or revoked; devices can disconnect mid-call. The application must handle `NotAllowedError`, `NotFoundError`, `NotReadableError`, and muted/ended track states without leaking device details in logs.

For screen sharing, call `getDisplayMedia()` upon explicit user interaction. The browser shows a screen/window/tab picker UI; the application must not silently capture arbitrary content without user awareness. Provide a sharing indicator, a stop button, and handle `track.onended` to stop the stream when the user ends sharing from browser UI.

If embedding the app in an iframe, configure Permissions Policy and the `allow` attribute appropriately, such as allowing `camera` and `microphone` only for trusted frames. Do not grant broad permissions to third-party iframes unnecessarily.

## 7. IP address privacy and ICE transport selection

ICE candidates can expose network details. Depending on the browser, configuration, and path, the remote peer may see a public IP address or host candidate info. This can reveal the network in use, approximate network location, or correlations across sessions.

Common options:

- **Direct connection:** lowers latency and relay costs, but peers may observe the network address used for the connection.
- **Using TURN when needed:** peers see the relay address instead of the other party's direct IP. The TURN server still sees the client's IP address connecting to the relay.
- **Relay-only:** configure `iceTransportPolicy: "relay"` to use only relay candidates during connection setup. This increases peer address masking but can increase latency, bandwidth, and TURN costs; connections fail if no relay is available.

Relay-only example:

```js
const peer = new RTCPeerConnection({
  iceTransportPolicy: "relay",
  iceServers: [
    {
      urls: "turns:turn.example.net:5349?transport=tcp",
      username: shortLivedTurnUsername,
      credential: shortLivedTurnCredential
    }
  ]
});
```

Relay-only is a policy choice for a specific peer connection; it does not hide the IP from the TURN provider, signaling server, operating system, or other network components. Define privacy goals clearly before selecting a configuration. Do not log full candidates to analytics; if telemetry is needed, collect only minimized fields with retention limits.

Browsers may use mDNS to replace host candidate addresses with local hostnames that are harder to map to internal IPs. This is a browser-implemented privacy mitigation, not a guarantee that every candidate type or browser masks all addresses. Test behavior across supported browsers/versions.

## 8. Signaling security: peer authentication and participation rights

The signaling server must be the control point deciding who can create calls, who can join, and who can send offers/candidates to whom. A baseline design should:

1. Authenticate user sessions over HTTPS/WSS.
2. Check permissions by room, tenant, and call state when creating or joining a room.
3. Generate call IDs and map participant IDs from server-side data.
4. Relay offers/answers/candidates only between participants currently authorized in the same call.
5. Validate message types, schemas, sizes, send rates, and signaling states.
6. Reject new messages and notify relevant peers to close peer connections when a participant leaves, is kicked, or loses permissions.

Never trust client-sent `to`, `from`, `roomId`, or `callId` without verifying against session and server state. If a client sends `from: "user-1"`, the server must derive the sender from the authenticated connection, not accept that field as identity. A user must not be allowed to send offers to participants outside the room.

Example signaling message:

```json
{
  "type": "offer",
  "callId": "call-7d21",
  "to": "participant-b",
  "description": {
    "type": "offer",
    "sdp": "v=0\\r\\n..."
  }
}
```

The server resolves the sender from the session, verifies both sender and recipient belong to the call, and only then forwards the message. Do not allow clients to self-assign roles or permissions. For offers/answers, the server can track signaling state to reject out-of-order messages or replays from closed sessions.

## 9. Validating and handling untrusted SDP/candidates

SDP and ICE candidates coming from a remote peer are untrusted input. Browsers have parsers and protocol checks, but applications still need resource limits and context validation before calling the corresponding APIs.

Apply these measures:

- Cap SDP and candidate message sizes before parsing or forwarding.
- Confirm `description.type` is only an accepted type in the current state (`offer`, `answer`, or rollback when permitted by negotiation flow).
- Verify candidates belong to the right `callId`, participant, `sdpMid`/`sdpMLineIndex`, and ICE generation.
- Reject candidates after a call closes or from senders removed from the room.
- Rate-limit offers, renegotiations, and candidates to prevent excessive CPU/bandwidth consumption.
- Never render SDP, candidates, or error text into HTML; treat them as untrusted technical data.
- Redact IP info, ICE credentials, and fingerprints from routine logs; retain only when needed for diagnostics with strict access control and clear retention.

When calling `setRemoteDescription()` or `addIceCandidate()`, catch errors and bring the connection to a recoverable state or close it cleanly. Do not automatically retry indefinitely with the same malformed SDP. For ICE restarts, perform a fresh negotiation per peer connection state and do not mix candidates from old generations.

## 10. Data channels and protecting application data

Data channels are created via `createDataChannel()` and the `datachannel` event on the receiving side. They suit real-time non-audio/video data, yet every message still requires application-level authentication and authorization.

```js
const channel = peer.createDataChannel("app-events", {
  ordered: true
});

channel.addEventListener("open", () => {
  channel.send(JSON.stringify({
    type: "presence",
    state: "ready"
  }));
});

channel.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  validateApplicationMessage(message);
  handleAuthorizedApplicationMessage(message);
});
```

DTLS protects the data channel in transit, but does not determine which actions the sender is authorized to invoke. Applications must validate schemas, message types, sizes, rate limits, and resource-level permissions. If a data channel transfers files, cap file size, chunk counts, total volume, and buffer retention; do not write received files to disk or render them directly without verifying data types.

The `ordered` property controls delivery order. For loss-tolerant or unordered data, applications can consider `maxRetransmits` or `maxPacketLifeTime` as needed. These options affect reliability and latency, not authorization.

## 11. Deployment configuration and policies

Several browser and server controls must align:

| Component | Controls to consider |
| --- | --- |
| Secure context | Serve the app over HTTPS; use `wss://` for WebSocket signaling. `localhost` may count as a secure context in development. |
| CSP | Restrict `connect-src` for signaling endpoints and required APIs. Check `media-src` if loading media from URLs. |
| Permissions Policy | Restrict `camera`, `microphone`, `display-capture`, and unnecessary capabilities, especially in iframes. |
| Signaling auth | Authenticate sessions, validate Origin for WebSocket signaling, and check room/participant permissions. |
| ICE servers | Use only trusted STUN/TURN servers; issue short-lived TURN credentials, cap quotas, and monitor abuse. |
| Logging | Do not write raw SDP, candidates, TURN secrets, tokens, or media data into general logs. |
| SFU/TURN infrastructure | Keep software patched, restrict ports and access sources, protect credentials, and monitor capacity and abuse. |

`connect-src` may be needed for WebSocket signaling endpoints and HTTPS endpoints issuing TURN credentials. Do not add broad wildcards unnecessarily. CSP does not replace signaling authentication or room authorization.

## 12. Testing peer connections

Test across the browsers and networks supported by your product. Use test accounts and test calls, avoiding personal content in logs.

| Scenario | How to test | Expected result |
| --- | --- | --- |
| Unauthenticated peer | Open signaling connection and try to join a room. | Server rejects or denies call membership. |
| User outside room sends offer | Send signaling message with another room's `callId`. | Server rejects and does not forward SDP. |
| Spoofed sender/recipient | Modify `from`, `to`, or participant ID in payload. | Server derives sender from session and validates recipient against membership. |
| Stale candidate after ICE restart | Send candidate from old generation after ICE credentials change. | Server/client discards invalid candidate. |
| Oversized SDP/candidate | Send messages exceeding limits or in rapid bursts. | Server enforces size/rate limits and keeps resources stable. |
| Network blocks UDP | Test connection on a TCP/TLS-only network. | TURN/TCP or TURN/TLS is used if configured and allowed. |
| Relay-only | Set `iceTransportPolicy: "relay"` and inspect candidates/selected pair. | Only relay path used; fails gracefully if relay is unavailable. |
| Microphone permission denied | Deny prompt or revoke permission then start call. | App shows appropriate status and does not assume tracks exist. |
| Stop screen sharing | Stop sharing from browser UI. | App receives track ended and updates call status. |
| Malformed data channel message | Send schema-invalid JSON, huge payload, or unauthorized action. | App rejects message with no side effects. |
| Kicked participant | Remove participant from room during active call. | Signaling server rejects new messages and peers clean up corresponding connections/subscriptions. |

### 12.1. Inspecting with DevTools

In Chrome/Edge, open `chrome://webrtc-internals` or the browser's equivalent tool to inspect peer connections, ICE candidates, selected candidate pairs, codecs, byte counts, and transport states. DevTools Network helps monitor signaling requests and WebSocket frames.

When diagnosing:

1. Record `signalingState`, `iceGatheringState`, `iceConnectionState`, and `connectionState`.
2. Identify whether the selected candidate pair is host, srflx, or relay.
3. Check if TURN is used when the network requires relaying.
4. Compare offers/answers and candidate timing to spot signaling bugs or out-of-order candidates.
5. Check camera/microphone permissions and track states when media does not appear.
6. Delete or protect diagnostic logs after troubleshooting since SDP and candidates may contain sensitive data.

Do not share WebRTC internals dumps publicly without stripping IP addresses, ICE credentials, fingerprints, and session details.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming peer connection authenticates users | Unauthorized users can join signaling or receive data if the server lacks controls. | Authenticate sessions and authorize rooms/participants on the signaling server. |
| Forwarding any SDP/candidate using client-sent IDs | Can deliver offers to peers outside the call or allow replay. | Bind messages to session-derived sender, call membership, and server-side negotiation state. |
| Treating STUN as a secure transport | STUN only assists path discovery/checks; it does not encrypt media or grant access. | Use DTLS-SRTP/DTLS and separate signaling authentication. |
| Assuming DTLS-SRTP is always E2EE | In an SFU model, the media server can decrypt media at its termination leg. | Define trust boundaries clearly; implement media-layer E2EE if needed. |
| Ignoring IPs in ICE candidates | Can expose network addresses to peers or infrastructure. | Evaluate relay-only, mDNS, and log retention policies based on privacy needs. |
| Embedding long-lived TURN credentials in JavaScript | Credentials can be extracted and used to consume relay resources. | Issue temporary credentials, enforce quotas, and monitor abuse. |
| Not cleaning up peer connections on hangup | Keeps tracks, sockets, buffers, and device resources unnecessarily active. | Close peer, stop tracks when appropriate, clean listeners and signaling state. |
| Trusting all data channel messages because transport is encrypted | Connected peers can still send unauthorized actions or payloads. | Validate schemas, authorize actions/resources, and enforce message limits. |

## 14. Practice exercise

Build a call demo between two tabs or two browsers with a signaling server in a local/staging environment.

1. Create a signaling channel over HTTPS/WSS and authenticate users before joining a room.
2. Create an `RTCPeerConnection` with STUN and temporary TURN credentials; complete offer/answer negotiation.
3. Enable Trickle ICE and forward candidates via signaling; handle candidates arriving before remote description using a queue.
4. Add audio/video tracks after user consent. Test permission denial and stopping tracks.
5. Create a data channel, send a JSON message, and validate the schema on the receiving side.
6. Attempt to spoof `callId`, `from`, `to`, and candidates from a user outside the room; confirm the signaling server rejects them.
7. Test `iceTransportPolicy: "relay"`, inspect the selected candidate pair, and note latency/connectivity trade-offs.
8. End the call, revoke the session, or kick a participant; confirm peer connections, tracks, and signaling state are cleaned up properly.
9. Use DevTools or WebRTC internals to record connection states and candidate types while redacting IPs/credentials before saving evidence.

You have completed the exercise when you can explain how `RTCPeerConnection` coordinates signaling and ICE, what data can leak through SDP/candidates, how far transport encryption protects data, and why authentication and authorization must still be enforced at the signaling server and application layer.
