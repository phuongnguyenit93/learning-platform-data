# WebRTC security: protecting media, signaling, and peer-to-peer connections

**Chapter:** WebRTC  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzes security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practices defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying actual behavior.

**WebRTC security** is the set of measures protecting real-time communication applications when a browser accesses the camera/microphone, establishes media or data channel connections with another peer, and exchanges connection information through a signaling service. WebRTC provides transport-layer encryption mechanisms for media/data such as DTLS-SRTP, but it does not build the entire caller authentication, room authorization, signaling protection, or end-to-end key management system for the application.

A secure implementation must protect multiple layers: device permissions, origin and iframes, signaling over HTTPS/WSS, peer identity authentication, SDP/ICE candidate validation, STUN/TURN configuration, room access control, resource limits, and media track lifecycle. Simply enabling HTTPS or using `RTCPeerConnection` is not enough to prove a call is secure.

This lesson focuses on the threat model and security boundaries of WebRTC in the browser. You will distinguish transport encryption from peer authentication and end-to-end encryption, identify IP leaks via ICE, protect signaling/TURN, restrict camera/microphone permissions in iframes, and verify how the application cleans up connections when a user leaves a room.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe the main components of WebRTC: `getUserMedia`, `MediaStream`, `RTCPeerConnection`, SDP, ICE, STUN, TURN, and DataChannel.
2. Explain why WebRTC requires a secure context and device access permissions.
3. Distinguish between browser permission, Permissions Policy, user authentication, and authorization on the signaling server.
4. Explain the roles of DTLS, SRTP, and SCTP in protecting media/data.
5. Identify the limitations of transport encryption when using an SFU and when E2EE is needed.
6. Protect the signaling channel, room membership, SDP, and ICE candidates against spoofing or replay.
7. Evaluate IP address leakage risks, configure ICE relay-only, and manage TURN credentials.
8. Configure Permissions Policy for camera, microphone, and display capture in iframes.
9. Reduce risks of XSS, CSRF, resource exhaustion, and lingering media access after leaving a room.
10. Test WebRTC flows using DevTools, a test matrix, and a local lab.

## 2. WebRTC architecture and connection flow

### 2.1. Core components

| Component | Role | Security focus |
| --- | --- | --- |
| `getUserMedia()` | Requests camera/microphone and returns a `MediaStream` | Consent, secure context, permissions, and track lifecycle |
| `getDisplayMedia()` | Requests screen/window/tab sharing | User activation, source selection, and stopping capture |
| `RTCPeerConnection` | Manages peer connection, media, and ICE | Peer identity, ICE configuration, state, and cleanup |
| SDP offer/answer | Negotiates codecs, media sections, fingerprint, and ICE parameters | Signaling integrity, room authorization, input validation |
| ICE candidate | Describes a possible connection path | IP privacy, candidate injection, limits, and controls |
| STUN | Helps peers discover reflexive addresses/ports behind NAT | Not a relay; does not encrypt or authenticate the application |
| TURN | Relays packets when direct connection is not possible | Short-lived credentials, quota, abuse, and cost |
| DataChannel | Transmits data over SCTP on DTLS | Peer authentication, message limits, and backpressure |
| Signaling server | Transfers offers/answers/candidates and manages rooms | Authentication, authorization, rate limiting, and audit |

WebRTC does not mandate a single signaling protocol. Applications typically use HTTPS APIs or secure WebSockets (`wss:`) to exchange offers, answers, ICE candidates, and room events. Because signaling is designed by the application, the application must also authenticate senders, verify room membership permissions, and bind every message to the correct call.

### 2.2. Connection setup diagram

```mermaid
sequenceDiagram
  participant A as Browser A
  participant S as Signaling service
  participant B as Browser B
  participant T as STUN/TURN

  A->>S: Authenticate and join room
  B->>S: Authenticate and join room
  A->>A: Create RTCPeerConnection and offer
  A->>S: Send SDP offer
  S->>B: Deliver offer to authorized peer
  B->>B: Validate offer and create answer
  B->>S: Send SDP answer
  S->>A: Deliver answer to authorized peer
  A->>T: ICE connectivity checks
  B->>T: ICE connectivity checks
  A->>B: DTLS handshake, then SRTP/SCTP
  B->>A: Encrypted media/data
```

The signaling server relays information so the two browsers can find a connection path. STUN/TURN assist with ICE connectivity checks; once established, media/data are protected by WebRTC's cryptographic mechanisms. The signaling server does not inherently verify peer identity just because it relays SDP.

### 2.3. Security layers that must work together

1. **Browser and origin:** only legitimate pages are allowed to request devices; iframes require proper delegation.
2. **Identity and signaling:** users are authenticated; room membership and peer identity are verified by the server.
3. **ICE and network path:** candidates and TURN are managed; IP exposure is reduced according to privacy requirements.
4. **Transport encryption:** DTLS protects the handshake and keys; SRTP protects media; SCTP runs over DTLS for DataChannel.
5. **Application layer:** controls in-room permissions, chat/data content, recording, screen sharing, and E2EE if needed.
6. **Lifecycle and operations:** revoke access, stop tracks, close peer connections, revoke TURN credentials, and monitor abuse.

## 3. Secure context and device permissions

### 3.1. HTTPS is a baseline requirement

Media access APIs such as `getUserMedia()` only work in a secure context in production environments. Plain HTTP pages are not allowed to access the camera/microphone; `localhost` and loopback are trusted exceptions commonly used during development. HTTPS protects the browser-to-server connection from being read or modified in transit and enables the browser to enforce sensitive permissions.

Check with:

```javascript
if (!window.isSecureContext) {
  throw new Error("WebRTC media requires a secure context");
}

if (!navigator.mediaDevices?.getUserMedia) {
  throw new Error("getUserMedia is unavailable in this browser/context");
}
```

`isSecureContext` is an environment check, not a check of the website's identity or the application's trustworthiness. HTTPS also does not protect an application from XSS, a compromised signaling server, or a malicious peer.

### 3.2. Permission prompt is not authorization

When calling `getUserMedia()`, the browser may show a prompt requesting camera/microphone access. The user can allow, deny, or change their decision later. Permission state also depends on the browser, operating system, profile, and organizational policy.

Distinguish between:

- **Browser permission:** whether the user/browser allows the page to access the device.
- **Permissions Policy:** whether the document/iframe is allowed to request the feature.
- **Authentication:** which account the connected user represents.
- **Authorization:** whether that account is permitted to enter the room, start recording, invite peers, or share the screen.

Having camera permission does not mean the user is allowed into the meeting room. Being logged in also does not mean every embedded iframe on the page is allowed to open the camera.

### 3.3. Minimal requests and releasing tracks

Request devices only when the feature needs to start. Avoid prompting for camera/microphone right when the landing page loads. Choose the minimum appropriate constraints:

```javascript
const stream = await navigator.mediaDevices.getUserMedia({
  audio: {
    echoCancellation: true,
    noiseSuppression: true
  },
  video: {
    width: { ideal: 1280 },
    height: { ideal: 720 }
  }
});
```

When the user turns off the camera/microphone or leaves the call, stop the tracks:

```javascript
function stopMediaStream(stream) {
  for (const track of stream.getTracks()) {
    track.stop();
  }
}
```

Simply hiding the video element or detaching `srcObject` does not mean the camera/microphone has stopped. Active tracks can continue holding the device busy and capturing media. Use clear status UI, update on `mute`, `unmute`, and `ended`, and handle cases where permission is revoked.

### 3.4. Device IDs and fingerprinting

`enumerateDevices()` can provide a list of devices; sensitive information is typically restricted until the user grants permission. Device IDs may be partitioned or rotated per browser/profile and should not be used as stable user identifiers. Do not send device lists, labels, or hardware information to analytics without a valid purpose and basis.

Avoid writing raw device IDs, IP addresses, SDP, or ICE candidates to public logs. These values can reveal device details, internal networks, or call structure.


## 4. Signaling: peer authentication and SDP protection

### 4.1. Signaling is not defined by WebRTC

WebRTC does not dictate whether an application must use WebSocket, HTTP polling, or another protocol to exchange SDP/ICE. This means the application must design signaling like any standard secure API:

- Connect to signaling only over HTTPS/WSS.
- Authenticate the session or access token on the server.
- Verify the sender has permission to join the specific room/call.
- Forward messages only to peers with an authorized relationship in the call.
- Bind messages to room ID, call ID, sender ID, and message type.
- Enforce rate limits, maximum sizes, timeouts, and auditing.
- Never trust client-declared room ID, peer ID, or role.

An encrypted WSS connection does not mean every message is valid. The server must still validate permissions and call state before relaying offers, answers, ICE candidates, recording requests, or control commands.

### 4.2. Authentication and room-level authorization

Every time a client joins a room, the server should verify identity, account status, room access permissions, invitation validity period, and peer limits. Do not allow clients to pick another user's sender ID or broadcast messages to arbitrary rooms.

An example message schema might include:

```json
{
  "type": "ice-candidate",
  "roomId": "call-7f21",
  "callId": "session-42",
  "senderId": "user-18",
  "targetId": "user-29",
  "candidate": {
    "candidate": "candidate:...",
    "sdpMid": "0",
    "sdpMLineIndex": 0
  }
}
```

This structure is illustrative only. The server must derive the sender identity from the authenticated session instead of trusting the `senderId` field in the payload. `roomId`, `callId`, and `targetId` must be checked against server-side state. Do not relay candidates if the peer is no longer in the call or is not authorized to receive the message.

### 4.3. SDP and ICE candidates are untrusted input

SDP contains media sections, codecs, fingerprints, ICE username fragments/passwords, and other attributes. ICE candidates can contain network addresses, ports, protocols, and candidate types. Never render SDP/candidates directly into HTML, public logs, or admin dashboards without encoding and size limits.

Mitigations:

1. Validate message type and schema before processing.
2. Enforce SDP and candidate size limits according to product bounds.
3. Limit candidate count, frequency, and signaling duration.
4. Relay candidates only within the correct authenticated call/room.
5. Do not write a naive regex SDP parser to "verify" every field; use WebRTC APIs and proper signaling-layer validation.
6. Do not arbitrarily modify or strip fingerprints/ICE credentials, as this can break the handshake.
7. Handle duplicates, stale messages, and candidates arriving after the peer connection has closed.

The browser will parse SDP according to WebRTC rules, but that does not replace application authorization. A syntactically valid SDP can still be sent by someone without permission to enter the room.

### 4.4. Replay protection and race conditions

Old messages may be replayed after a call has ended or when a room ID is reused. Use unique call IDs/nonces or generation IDs, bounded timestamps, and server-side state to reject stale messages. Do not rely solely on client-sent timestamps; the server must control the call lifecycle.

When a peer reconnects, create or verify the exact generation of the peer connection. Candidates belonging to an old offer must not be applied to a new connection. If signaling can deliver messages out of order, the application must queue candidates until the appropriate remote description is set, and discard expired candidates afterward.

### 4.5. CSRF and WebSocket origin

If signaling uses cookie-based sessions, HTTP endpoints for creating rooms, joining, or recording must have proper CSRF defenses. The WebSocket handshake also needs `Origin` validation, cookie/token authentication, and authorization. Do not treat `Origin` as user identity; it is only a signal to restrict which websites may open connections in a browser context.

Do not rely on CORS to protect WebSockets. CORS does not replace `Origin` validation and authentication on the WebSocket server. Do not allow wildcard origins with credentials in sensitive signaling designs.

## 5. Encryption: DTLS, SRTP, and DataChannel

### 5.1. DTLS-SRTP protects media in transit

In WebRTC, DTLS is used to establish keys and verify the peer's certificate fingerprint against the information exchanged in signaling. SRTP uses the derived keys to encrypt and integrity-protect media packets. As a result, media is not sent as plaintext RTP over standard WebRTC transport.

However, distinguish between:

- DTLS protects the handshake and key establishment between the two transport endpoints.
- SRTP protects audio/video packets in transit.
- SDP carries the certificate fingerprint; the application must ensure SDP comes from an authenticated peer.
- Transport encryption does not automatically identify which account is on the other end.

If an attacker can tamper with SDP/fingerprints in signaling undetected, they may attempt to steer both sides toward a rogue peer. Therefore, signaling security and identity binding are essential parts of the WebRTC authentication model.

### 5.2. DataChannel uses DTLS and SCTP

DataChannel transmits data over SCTP on top of DTLS. This transport is encrypted and integrity-protected between the DTLS endpoints, but the application must still authorize senders/receivers and validate message contents.

Do not assume DataChannel is automatically end-to-end encrypted through an SFU in all architectures. If a server relays/terminates DataChannels or the application uses an intermediary service that reads payloads, understand exactly where DTLS terminates and where data is decrypted.

Limit message size, queue depth, and send rate. Use `bufferedAmount`/`bufferedAmountLowThreshold` to throttle producers; if receiving JSON, validate the schema and never render messages into HTML sinks.

### 5.3. Peer authentication differs from encryption

Encryption ensures data is protected over a connection to the negotiated endpoint. It does not prove the endpoint belongs to the user shown in the UI. The application must bind the peer connection to an identity authenticated in signaling and may display additional verification when the use case requires it, such as safety numbers or out-of-band confirmation.

For sensitive calls, avoid displaying self-reported peer names without server verification. An attacker might log in with a different account, hijack a token, or join the wrong room; DTLS can still encrypt the connection to that attacker.

### 5.4. SFU, MCU, and transport encryption limits

In a mesh architecture, each browser may establish direct connections with other peers. In an SFU architecture, each client typically sends media to a Selective Forwarding Unit, and the SFU forwards packets to other clients. DTLS-SRTP usually terminates at each client–SFU leg; the SFU can decrypt media at the transport layer to process/forward it or re-encrypt it for the next leg, depending on the implementation.

Therefore, SRTP between client and SFU does not automatically mean media is end-to-end encrypted between participants. The SFU may have access to media content depending on the architecture, recording features, transcoding, and implementation.

An MCU typically mixes or processes media centrally, so media must be decrypted at that processing point. Review the architecture and service agreements to know what the server can view, record, or process.

### 5.5. E2EE with encoded transforms

If the SFU must not be able to read media content, the application can implement an additional E2EE layer on media frames using WebRTC Encoded Transform / Insertable Streams where supported by browsers. In that setup, clients encrypt frames before handing them to the transport and decrypt them upon receipt; the SFU only forwards application-layer ciphertext.

E2EE does not happen automatically just by using WebRTC. The application must design:

- Key generation and key distribution to authorized members.
- Identity verification and protection against key substitution via signaling.
- Re-keying when members join, leave, or are revoked.
- Nonces, counters, and replay protection.
- Handling new devices, reconnects, multi-device setups, and session recovery.
- Browser compatibility, codecs, simulcast/SVC, and recording.
- Policies for metadata, timing, routing, and traffic analysis.

Media E2EE does not automatically encrypt metadata such as participant lists, IP addresses, room IDs, call timestamps, or packet sizes. Nor does it stop a compromised endpoint, malware, screen capture by a recipient, or XSS reading media before encryption/after decryption. Do not claim E2EE if key management and identity verification have not been designed, tested, and audited.

## 6. ICE, IP privacy, and TURN

### 6.1. Candidate types

ICE gathers multiple candidate types to find a connection path:

| Candidate | Meaning | Potential exposure |
| --- | --- | --- |
| Host | Local interface address | May reveal network topology if exposed by the browser/implementation |
| Server-reflexive (srflx) | Public mapped address observed by STUN | May reveal public IP and port |
| Peer-reflexive (prflx) | Peer address discovered during connectivity checks | Path information arising during the ICE process |
| Relay | Relay address allocated by TURN | Peer sees the relay address; the TURN server still handles traffic and knows the client connecting to it |

Modern browsers may use mDNS host candidates to avoid sending plaintext local IP addresses to peers in certain situations. Behavior depends on browser, configuration, and version. Do not assume mDNS hides all IP addresses: server-reflexive candidates can still reveal the public IP when using a direct path.

### 6.2. When can IP addresses be exposed?

ICE candidates are typically passed through signaling to the peer. If the application permits direct connections, the peer can observe the candidates required to establish a path. This can reveal the public IP, port, NAT type, or network hints. Some host candidates can also reveal local network details if the browser does not mask them with mDNS.

An IP address is data that can be linked to approximate location, ISP, corporate network, or identity in certain contexts. Do not log raw candidates to analytics or expose them to unnecessary users. Enforce retention and access controls for signaling logs.

### 6.3. Relay-only policy

If the product needs to prevent peers from seeing direct IP addresses, ICE can be restricted to relay candidates only:

```javascript
const pc = new RTCPeerConnection({
  iceServers: [
    {
      urls: ["turn:turn.example.test:3478?transport=udp"],
      username: shortLivedUsername,
      credential: shortLivedCredential
    }
  ],
  iceTransportPolicy: "relay"
});
```

`iceTransportPolicy: "relay"` forces ICE to use relay candidates according to browser-supported configuration. This can reduce peers seeing each other's direct network addresses, but has limitations:

- The TURN server still sees the client's IP address connecting to the relay.
- The signaling service and network infrastructure may process connection metadata.
- Relay-only increases bandwidth cost, latency, and dependency on TURN availability.
- If TURN credentials or servers are leaked/abused, attackers can consume relay resources.
- Must be tested across browsers, IPv4/IPv6, UDP/TCP/TLS, and real corporate networks.

Do not advertise relay-only as complete anonymity. It changes which addresses peers receive; it does not erase all network traces.

### 6.4. TURN credentials must be short-lived

Never embed static TURN secrets in JavaScript or mobile/web bundles. Clients can read any secret shipped in a bundle. Use TURN REST-style credentials or an equivalent mechanism issued by the backend, with short-lived usernames/credentials and quota bindings.

The backend should issue credentials only to authenticated users authorized for the call. Configure quotas per user/room, cap allocations and bandwidth, rate-limit credential issuance, monitor anomalies, and rotate server secrets. Never write TURN passwords to logs, telemetry, or public URLs.

### 6.5. STUN/TURN configuration and path verification

STUN helps discover mappings; it does not relay media and does not authenticate peers. TURN relays media when direct paths fail or when policy requires relay-only. Configure multiple appropriate transport URLs to support networks that block UDP:

```javascript
const iceServers = [
  { urls: ["stun:stun.example.test:3478"] },
  {
    urls: [
      "turn:turn.example.test:3478?transport=udp",
      "turns:turn.example.test:5349?transport=tcp"
    ],
    username: shortLivedUsername,
    credential: shortLivedCredential
  }
];
```

Server addresses in the example are placeholders. Production needs valid organizational domains and certificates, restricted access sources, allocation monitoring, and testing across different NATs/firewalls. Do not use unknown public TURN servers for sensitive calls.

### 6.6. Do not edit candidates with regex

Do not filter IPs by string-replacing inside SDP or candidate text and continuing as normal. SDP has structure and candidates have ICE semantics; incorrect edits can break connectivity or corrupt fingerprints/credentials. Use browser-supported ICE configuration, relay policies, and signaling authorization. If advanced candidate policies are needed, implement them at the ICE server/infra layer or via spec-supported APIs.

## 7. Permissions Policy and iframes

### 7.1. Restricting camera, microphone, and display capture

Pages can set a response header to control which documents and iframes may request features:

```http
Permissions-Policy: camera=(), microphone=(), display-capture=()
```

If a meeting app needs camera/microphone in the top-level document:

```http
Permissions-Policy: camera=(self), microphone=(self), display-capture=(self)
```

If a same-origin or partner-origin widget needs camera/microphone, delegate only to that specific origin and set matching `allow` on the iframe:

```http
Permissions-Policy: camera=(self "https://meet-widget.example.test"), microphone=(self "https://meet-widget.example.test"), display-capture=(self)
```

```html
<iframe
  src="https://meet-widget.example.test/call"
  title="Call"
  allow="camera; microphone">
</iframe>
```

The example above illustrates delegation; the ancestor policy, container policy, and child document policy must all allow it. `allow` does not automatically grant user permission. The browser still displays prompts or applies permission states and secure-context requirements.

### 7.2. Iframe sandbox and device permissions

`sandbox` can create an opaque origin without `allow-same-origin`, making some APIs/storage unavailable. Do not mechanically add sandbox tokens just to work around WebRTC errors. Evaluate script, origin, form, navigation, and media permissions separately; grant the minimum privileges the widget needs.

Do not embed sensitive calls from uncontrolled origins. If a third-party widget must be used, verify the vendor, permission scope, policy headers, script sources, and how the widget handles media.

### 7.3. Screen sharing UI and permissions

`getDisplayMedia()` must be called in a context with transient user activation, such as a button click, and requires the user to pick a share source through browser UI. JavaScript cannot silently select an arbitrary window. When the user stops sharing from browser chrome, the track can emit an `ended` event; the application must update call state and stop sending the corresponding track.

Do not assume `getDisplayMedia()` has the same permission persistence as camera/microphone. Each share may require user interaction depending on browser and current API policy. Verify browser support and behavior on target devices.

## 8. Protecting the application around WebRTC

### 8.1. XSS can hijack call capabilities

Same-origin XSS can call media APIs if browser permissions and policies allow, read signaling data, manipulate peer connections created by the application, send DataChannel messages, and extract data before/after E2EE encryption at the endpoint. XSS can also render fake UI to trick users into enabling the camera, sharing their screen, or joining a rogue room.

Defenses:

- Use output encoding and safe DOM APIs; never pass peer names, chat messages, SDP, or signaling errors into `innerHTML`.
- Use CSP with nonces/hashes for scripts; avoid `unsafe-inline` and `unsafe-eval` whenever possible.
- Use Trusted Types for DOM injection sinks in supported applications.
- Minimize third-party scripts and control dependencies with version pinning/appropriate SRI.
- Isolate untrusted uploads and previews onto separate origins.
- Never leave signaling tokens or TURN secrets in URLs, the DOM, or logs.
- Scope media permissions per page/iframe and request permission only when the user initiates the feature.

### 8.2. CSP for signaling

CSP can restrict where the page connects for signaling APIs and WebSockets:

```http
Content-Security-Policy:
  default-src 'self';
  script-src 'self' 'nonce-random-per-response';
  connect-src 'self' https://api.example.test wss://signal.example.test;
  frame-ancestors 'self';
  object-src 'none';
  base-uri 'self'
```

This is an illustrative example; the nonce must be randomly generated per response and properly attached to authorized scripts. `connect-src` helps restrict fetch/XHR/WebSocket to signaling endpoints, but it is not a firewall for all WebRTC ICE/DTLS/TURN packets. Do not use CSP as a substitute for network policy, ICE configuration, or authorization.

### 8.3. CORS, SOP, and WebSockets

CORS controls whether JavaScript can read cross-origin HTTP responses. It does not authenticate room participants and does not grant camera/microphone access. SOP restricts data access between origins, but XSS within the application's origin can still manipulate the page's WebRTC objects.

WebSockets do not use CORS preflight like fetch. The signaling server must validate `Origin`, authentication, CSRF risk when using cookies, authorization, and message schemas. Do not reflect arbitrary `Origin` headers as an allowlist response.

### 8.4. CSRF and call control commands

Endpoints such as creating rooms, inviting peers, enabling recording, issuing TURN credentials, kicking participants, or ending calls can mutate state and require authorization. If authenticated via cookies, protect against CSRF using tokens, appropriate SameSite settings, Origin/Referer checks as designed, and re-authentication for sensitive actions.

Do not rely on a hard-to-guess room ID as an authorization mechanism. Do not allow clients to invoke a recording endpoint just because they know a call ID. The server must check roles/permissions at the time the action is executed.

### 8.5. DataChannel and application data

DataChannels receive data from peers; a peer can be malicious or send malformed/oversized messages. Validate messages against a schema, enforce size, frequency, queue, and message-type limits. If the payload is JSON, parse in a try/catch and validate fields/types/ranges; never execute contents as code and never render directly as HTML.

For file transfers, limit total size, file types, chunk counts, timeouts, and quotas; verify digests or integrity per the application protocol. Do not trust peer-sent filenames, MIME types, or metadata. Scan files on the server if files are uploaded into the system.

### 8.6. Resource exhaustion and abuse

WebRTC consumes CPU, memory, sockets, bandwidth, and relay quota. Attackers can create numerous rooms, flood candidates, open many peer connections, send oversized DataChannel messages, or force TURN relays to run indefinitely.

Server and client mitigations:

- Cap rooms, participants, and peer connections per user/IP/account tier.
- Rate-limit join/leave, signaling messages, candidates, and TURN credential issuance.
- Cap bitrate, resolution, frame rate, and track counts per use case.
- Set timeouts for incomplete offers, ICE gathering, and idle peers.
- Close connections when users leave rooms, sessions expire, or access is revoked.
- Monitor TURN allocations, egress bandwidth, candidate counts, and connection errors.
- Maintain quotas, cost alerts, and account-level abuse blocking mechanisms.

Do not trust client-reported peer counts or bitrates. Enforce critical limits on the server, SFU, and TURN infrastructure.

### 8.7. Security headers and embedding rights

A baseline to consider:

| Header | Purpose |
| --- | --- |
| `Permissions-Policy` | Restricts camera, microphone, and display capture |
| `Content-Security-Policy` | Restricts scripts and signaling endpoints |
| `frame-ancestors` in CSP | Restricts which websites may embed the application |
| `Referrer-Policy` | Limits sensitive URLs being sent via Referer |
| `Strict-Transport-Security` | Forces browsers to use HTTPS after receiving a safe HSTS policy |

Do not copy a sample header without testing the application. If calls must be embedded in a portal, `frame-ancestors` and Permissions Policy must match the portal origin; if embedding is not needed, deny framing to mitigate clickjacking.

### 8.8. Recording, consent, and privacy data

Recording can happen on the client or on the server/SFU. Browser permission for camera/microphone does not mean the user consented to recording, storing, or sharing the call. Applications must clearly notify when recording starts/stops, who is authorized to enable it, who can view recordings, retention periods, and how to request deletion per policy.

Do not let the client decide recording authorization via a UI flag. The server must check roles and permissions when recording starts, log an audit event, and apply access control to files/recordings. If the product claims E2EE, it must explain how recording works: the server cannot silently record plaintext if it lacks decryption keys; recording may require an authorized client recorder or a transparently designed separate key flow.

Minimize telemetry data: collect only what is needed for call quality such as connection state, packet loss, or round-trip time; avoid collecting raw audio/video, SDP, candidates, IPs, and device labels. Enforce retention, access control, and redaction for signaling/TURN logs.

## 9. Lifecycle: stopping media and closing connections

### 9.1. When a user leaves a call

Leaving the UI or navigating away from the page is not always a complete cleanup procedure. Applications should have a centralized call-teardown function:

```javascript
function endCall({ peerConnection, localStream, dataChannel, videoElements }) {
  if (dataChannel && dataChannel.readyState !== "closed") {
    dataChannel.close();
  }

  if (peerConnection) {
    peerConnection.getSenders().forEach(sender => {
      try {
        sender.replaceTrack(null);
      } catch {
        // Peer connection may already be closed.
      }
    });

    peerConnection.close();
  }

  if (localStream) {
    for (const track of localStream.getTracks()) {
      track.stop();
    }
  }

  for (const video of videoElements) {
    video.pause();
    video.srcObject = null;
  }
}
```

In real applications, also clear references to streams/peers, cancel timers, abort signaling requests, remove listeners, and notify the server of room departure. Do not just call `pc.close()` and leave camera/microphone tracks running.

### 9.2. Permission revocation and track ended

Users can revoke permissions in the browser/OS, unplug devices, or stop screen sharing from browser chrome. Monitor `track.onended`, `track.onmute`, and `track.onunmute`; update the UI and media-sending state. If the camera is lost, do not automatically reopen it or switch to another device without respecting consent and required user action.

### 9.3. Reconnect and server-side cleanup

When the network drops, clients may reconnect signaling or ICE. The server must expire old room memberships, revoke access if the session logs out, and stop old peers from continuing to send candidates. Do not keep TURN credentials valid longer than necessary. When a call ends, clear state, recording authorizations, and relay resources according to the retention policy.

### 9.4. Page lifecycle and backgrounding

Tabs can be backgrounded, frozen, or discarded. Do not rely on `beforeunload` as the sole cleanup mechanism; this event does not always fire and does not guarantee network requests complete. Use signaling heartbeats/leases and server-side timeouts to detect vanished clients. When a page returns to the foreground, verify room/peer state before resuming media transmission.

## 10. Local lab: checking permissions and DataChannel loopback

This lab uses an HTML page running on `http://localhost:8080`. Localhost is treated as a secure context by browsers in development, allowing media permission testing without a public certificate. The lab does not connect to external peers, does not send media to a server, and does not require STUN/TURN.

Objectives:

- Verify secure context and presence of WebRTC APIs.
- Request camera/microphone after user interaction and stop tracks.
- Establish two `RTCPeerConnection` instances within the same page to test a DTLS-encrypted DataChannel.
- Observe connection states and properly close resources.

### 10.1. Create the lab page

Create `webrtc-security-lab.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>WebRTC security lab</title>
  <style>
    body { font: 16px system-ui, sans-serif; max-width: 850px; margin: 2rem auto; padding: 0 1rem; }
    button { margin: .25rem; padding: .6rem .9rem; }
    video { width: min(100%, 420px); background: #222; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f4f4f4; padding: 1rem; }
    section { border: 1px solid #aaa; padding: 1rem; margin: 1rem 0; }
  </style>
</head>
<body>
  <h1>WebRTC security lab</h1>
  <p id="environment"></p>

  <section>
    <h2>Camera and microphone</h2>
    <button id="request-media">Request camera and microphone</button>
    <button id="stop-media">Stop local media</button>
    <video id="preview" autoplay muted playsinline></video>
    <pre id="media-state">No media requested</pre>
  </section>

  <section>
    <h2>Local DataChannel loopback</h2>
    <button id="connect">Create local peer connection</button>
    <button id="send" disabled>Send test message</button>
    <button id="close" disabled>Close peer connections</button>
    <pre id="peer-state">Not connected</pre>
  </section>

  <section>
    <h2>Event log</h2>
    <pre id="log"></pre>
  </section>

  <script>
    const environment = document.querySelector("#environment");
    const preview = document.querySelector("#preview");
    const mediaState = document.querySelector("#media-state");
    const peerState = document.querySelector("#peer-state");
    const logNode = document.querySelector("#log");

    let localStream = null;
    let leftPeer = null;
    let rightPeer = null;
    let dataChannel = null;
    let receivedChannel = null;

    function log(message) {
      logNode.textContent += message + "\n";
    }

    environment.textContent =
      "Secure context: " + window.isSecureContext +
      " | RTCPeerConnection: " + Boolean(window.RTCPeerConnection) +
      " | getUserMedia: " + Boolean(navigator.mediaDevices?.getUserMedia);

    document.querySelector("#request-media").addEventListener("click", async () => {
      try {
        if (!window.isSecureContext) {
          throw new Error("Open this lab on localhost or HTTPS");
        }

        localStream = await navigator.mediaDevices.getUserMedia({
          audio: true,
          video: true
        });

        preview.srcObject = localStream;
        mediaState.textContent = localStream.getTracks().map(track =>
          track.kind + ": " + track.label + " (" + track.readyState + ")"
        ).join("\n");

        log("Media permission granted; local tracks are active.");
      } catch (error) {
        mediaState.textContent = error.name + ": " + error.message;
        log("getUserMedia failed: " + error.name);
      }
    });

    document.querySelector("#stop-media").addEventListener("click", () => {
      if (localStream) {
        for (const track of localStream.getTracks()) {
          track.stop();
        }
        localStream = null;
      }

      preview.pause();
      preview.srcObject = null;
      mediaState.textContent = "Local media stopped";
      log("All local media tracks stopped.");
    });

    function waitForIceGatheringComplete(peer) {
      if (peer.iceGatheringState === "complete") {
        return Promise.resolve();
      }

      return new Promise((resolve, reject) => {
        const timeoutId = setTimeout(() => {
          peer.removeEventListener("icegatheringstatechange", onChange);
          reject(new Error("ICE gathering timed out"));
        }, 15000);

        const onChange = () => {
          if (peer.iceGatheringState === "complete") {
            clearTimeout(timeoutId);
            peer.removeEventListener("icegatheringstatechange", onChange);
            resolve();
          }
        };

        peer.addEventListener("icegatheringstatechange", onChange);
      });
    }

    function waitForChannelOpen(channel) {
      if (channel.readyState === "open") return Promise.resolve();

      return new Promise((resolve, reject) => {
        const timeoutId = setTimeout(() => {
          reject(new Error("DataChannel open timed out"));
        }, 10000);

        channel.addEventListener("open", () => {
          clearTimeout(timeoutId);
          resolve();
        }, { once: true });

        channel.addEventListener("error", () => {
          clearTimeout(timeoutId);
          reject(new Error("DataChannel error"));
        }, { once: true });
      });
    }

    document.querySelector("#connect").addEventListener("click", async () => {
      try {
        leftPeer = new RTCPeerConnection({ iceServers: [] });
        rightPeer = new RTCPeerConnection({ iceServers: [] });

        const localLeftPeer = leftPeer;
        const localRightPeer = rightPeer;
        localLeftPeer.onconnectionstatechange = () => {
          peerState.textContent =
            "Left: " + localLeftPeer.connectionState +
            "\nRight: " + localRightPeer.connectionState;
        };

        rightPeer.ondatachannel = event => {
          receivedChannel = event.channel;
          receivedChannel.onmessage = message => {
            log("Remote DataChannel received: " + message.data);
          };
        };

        dataChannel = leftPeer.createDataChannel("security-lab");
        dataChannel.onopen = () => log("Local DataChannel is open.");
        dataChannel.onclose = () => log("Local DataChannel closed.");

        const offer = await leftPeer.createOffer();
        await leftPeer.setLocalDescription(offer);
        await waitForIceGatheringComplete(leftPeer);

        await rightPeer.setRemoteDescription(leftPeer.localDescription);
        const answer = await rightPeer.createAnswer();
        await rightPeer.setLocalDescription(answer);
        await waitForIceGatheringComplete(rightPeer);

        await leftPeer.setRemoteDescription(rightPeer.localDescription);
        await waitForChannelOpen(dataChannel);

        document.querySelector("#send").disabled = false;
        document.querySelector("#close").disabled = false;
        document.querySelector("#connect").disabled = true;
        peerState.textContent =
          "Left: " + leftPeer.connectionState +
          "\nRight: " + rightPeer.connectionState +
          "\nDataChannel: " + dataChannel.readyState;

        log("Local peer connection established.");
      } catch (error) {
        log("Peer setup failed: " + error.name + " " + error.message);
        closePeers();
      }
    });

    document.querySelector("#send").addEventListener("click", () => {
      if (dataChannel?.readyState === "open") {
        dataChannel.send("Hello through a local WebRTC DataChannel");
        log("Sent a test message.");
      }
    });

    function closePeers() {
      if (dataChannel && dataChannel.readyState !== "closed") {
        dataChannel.close();
      }
      if (receivedChannel && receivedChannel.readyState !== "closed") {
        receivedChannel.close();
      }
      if (leftPeer) leftPeer.close();
      if (rightPeer) rightPeer.close();

      dataChannel = null;
      receivedChannel = null;
      leftPeer = null;
      rightPeer = null;

      document.querySelector("#send").disabled = true;
      document.querySelector("#close").disabled = true;
      document.querySelector("#connect").disabled = false;
      peerState.textContent = "Peer connections closed";
      log("Peer connections and DataChannels closed.");
    }

    document.querySelector("#close").addEventListener("click", closePeers);
    window.addEventListener("pagehide", () => {
      if (localStream) {
        for (const track of localStream.getTracks()) track.stop();
      }
      closePeers();
    });
  </script>
</body>
</html>
```

### 10.2. Serve the file on localhost

In the directory containing the HTML file, create `server.mjs`:

```javascript
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";

const server = createServer(async (request, response) => {
  const url = new URL(request.url, "http://localhost:8080");

  if (
    request.method !== "GET" ||
    !["/", "/webrtc-security-lab.html"].includes(url.pathname)
  ) {
    response.writeHead(404);
    response.end("Not found");
    return;
  }

  try {
    const html = await readFile("./webrtc-security-lab.html");
    response.writeHead(200, {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store"
    });
    response.end(html);
  } catch {
    response.writeHead(500);
    response.end("Lab file not found");
  }
});

server.listen(8080, "localhost", () => {
  console.log("Open http://localhost:8080");
});
```

Run:

```bash
node server.mjs
```

### 10.3. Execute and observe

1. Open `http://localhost:8080` in a WebRTC-capable browser.
2. Confirm the page reports `Secure context: true`.
3. Click **Request camera and microphone**. The browser displays a permission prompt; allow it in the test environment and observe the video preview.
4. Click **Stop local media**. The camera/microphone indicator light should turn off depending on device/browser behavior; the UI reports that tracks have stopped.
5. Click **Create local peer connection**. Two peer connections in the same page exchange local SDP and ICE without STUN/TURN configured.
6. Once the DataChannel opens, click **Send test message** and verify the other peer receives the message.
7. Click **Close peer connections**. The connections and DataChannels transition to the closed state.
8. Reload the page and verify no preview/tracks remain from the previous run.

If no camera/microphone is available, skip the media step and still test the DataChannel. If local ICE does not complete due to browser policy or machine environment, note the error and test another browser in the support matrix. This lab does not validate the product's signaling server, TURN relay, or E2EE.

### 10.4. Testing Permissions Policy with an iframe

In a test environment, you can create a parent page sending:

```http
Permissions-Policy: camera=(), microphone=()
```

Then embed the lab via an iframe and try calling `getUserMedia()`. The browser must enforce the ancestor's policy and deny the feature even if the user previously granted permission in another context. To test delegation, use a separate test origin, allowlist the exact origin, and set the `allow` attribute on the iframe; do not open wildcards for camera/microphone.

### 10.5. Clean up the lab

Stop the Node server with Ctrl+C. Stop media tracks, close peer connections, and close the tab. Revoke site permissions if no longer needed. Remove lab files from the test directory when finished. Do not use a real camera or real call data in demo environments unnecessarily.

## 11. Testing WebRTC security

### 11.1. Test matrix

Run tests across browsers/versions in the support matrix, HTTPS staging, and different networks. Record results without storing raw SDP, candidates, IPs, or media content in unnecessary logs.

| ID | Scenario | Expected result |
| --- | --- | --- |
| RTC-01 | Open production page over HTTP | Media APIs are unavailable; UI explains secure context is required |
| RTC-02 | Open page over valid HTTPS | Secure context is confirmed |
| RTC-03 | User denies camera/microphone | Application handles error gracefully without infinite prompt loops |
| RTC-04 | Browser permission is revoked | UI updates state; does not assume tracks remain active |
| RTC-05 | Permissions Policy blocks camera/microphone | Iframe cannot use the feature even if user permission exists |
| RTC-06 | Iframe is allowlisted with exact origin | Only the delegated frame can request the feature per policy |
| RTC-07 | Unauthenticated client sends join room | Signaling server rejects request |
| RTC-08 | Authenticated user not in room sends SDP | Server refuses to relay |
| RTC-09 | Payload spoofs senderId/targetId | Server derives identity from session and checks membership |
| RTC-10 | Replay ICE candidate from an old call | Message rejected based on call/generation state |
| RTC-11 | SDP or candidate exceeds size/rate limit | Server rejects and rate-limits |
| RTC-12 | WebSocket signaling from disallowed Origin | Handshake rejected |
| RTC-13 | CSRF against cookie-based signaling endpoint | CSRF defense blocks unauthorized state changes |
| RTC-14 | DTLS fingerprint tampered in signaling test | Connection is not verified to the expected peer |
| RTC-15 | TURN credential expires | No new allocation granted; client fetches new credential after authorization |
| RTC-16 | Client configured as relay-only | Used candidate is relay; confirm peer does not receive direct candidates per design |
| RTC-17 | Network blocks UDP | TURN TCP/TLS fallback works if configured |
| RTC-18 | DataChannel receives malformed JSON or oversized message | Schema/size limit rejects; UI does not crash |
| RTC-19 | Same-origin XSS in test environment | Threat model confirms script can manipulate peer/media; CSP/XSS defense detects or prevents injection |
| RTC-20 | User leaves call | Local tracks stop, DataChannel/peer close, signaling membership expires |
| RTC-21 | Tab discarded or network drops | Server lease/heartbeat cleans up stale peer |
| RTC-22 | Excessive room/peer connection churn | Rate limits/quotas/monitoring mitigate resource exhaustion |
| RTC-23 | SFU recording or transcoding enabled | Authorization, notifications, retention, and access control are enforced |
| RTC-24 | Product claims E2EE | Verify key distribution, re-keying, membership changes, and peer verification; SFU cannot read media payload per design |
| RTC-25 | Candidates/SDP appear in logs | Logs are redacted or restricted by permissions and retention |

### 11.2. DevTools and browser tools

**Chromium:**

- Open `chrome://webrtc-internals` before starting a call to inspect PeerConnection, ICE states, candidate pairs, and statistics.
- DevTools → Network → WS to view signaling WebSockets, handshakes, frames, and close codes.
- DevTools → Application/Storage → Site settings to check camera/microphone permissions by origin.
- Console to inspect permission, ICE, DTLS, or policy errors; message text depends on the browser.

**Firefox:**

- Use `about:webrtc` to inspect PeerConnection, ICE candidates, codecs, and statistics.
- Check site permissions in Page Info/Settings.
- Use Network Monitor to inspect signaling.

Do not share screenshots or WebRTC internals dumps publicly if they contain public/private IPs, candidates, SDP, TURN usernames, or call metadata. Redact before attaching to tickets or sending to centralized logging.

### 11.3. Inspecting connection statistics

```javascript
async function summarizePeerConnection(pc) {
  const stats = await pc.getStats();
  const summary = [];

  for (const report of stats.values()) {
    if (report.type === "candidate-pair" && report.state === "succeeded") {
      summary.push({
        type: report.type,
        state: report.state,
        nominated: report.nominated,
        currentRoundTripTime: report.currentRoundTripTime
      });
    }

    if (report.type === "transport") {
      summary.push({
        type: report.type,
        dtlsState: report.dtlsState,
        iceState: report.iceState
      });
    }
  }

  return summary;
}
```

This example returns only selected state fields, omitting candidate addresses or certificate fingerprints from routine telemetry. Stats schemas vary by browser and version; check field existence before relying on them in production monitoring.

### 11.4. Signaling integration tests

An integration test should verify server authorization independently of browser media:

1. Create two test users and a room with explicit access permissions.
2. Authenticate both users and join the correct room.
3. Send valid offers/answers and candidates; confirm only authorized peers receive messages.
4. Test a third client not in the room; the server must reject it.
5. Test spoofed senderId, out-of-room targetId, stale call ID, and excessive candidates; the server must reject them.
6. Revoke membership mid-call; the server stops relaying new messages and expires TURN credentials per policy.

Server tests do not replace browser tests. Permissions, ICE, DTLS, media tracks, and UI must be verified separately in real browsers.

## 12. Common misconceptions

**"WebRTC automatically authenticates who is calling."** False. DTLS verifies the certificate fingerprint from SDP, but the application must secure signaling and bind the peer connection to an authenticated identity.

**"WebRTC media is always end-to-end encrypted through an SFU."** False. DTLS-SRTP usually terminates at each client–SFU leg. The SFU can access media at the transport layer; frame-level E2EE and key management are required if the SFU must not read content.

**"HTTPS protects both signaling and all ICE packets."** False. HTTPS protects connections to web/signaling endpoints; WebRTC media/data use DTLS-SRTP/DTLS separately and require proper ICE/network configuration.

**"STUN relays media."** False. STUN helps discover mapped addresses; TURN relays packets.

**"Relay-only makes users anonymous."** False. It prevents peers from seeing direct IPs; the TURN server, signaling service, and network infrastructure still process connection metadata/addresses.

**"Camera permission means the app is allowed to record."** False. Browser permission grants device access; recording and storing content are separate business actions requiring authorization, notification, and retention policies.

**"Having `allow="camera; microphone"` guarantees the iframe can use them."** False. Both ancestor policies and the child response must allow it; user permissions and secure context still apply.

**"CORS protects WebSocket signaling."** False. The WebSocket server must independently validate Origin, authentication, authorization, and CSRF risks when using cookies.

**"An unguessable room ID is enough to protect a call."** False. The server must authenticate users and check membership/roles for every action.

**"Closing RTCPeerConnection turns off the camera."** False. Stop local MediaStream tracks separately; close the peer connection and release media resources.

**"Not logging SDP is enough to protect privacy."** Not enough. ICE candidates, IPs, TURN usernames, room metadata, device IDs, and statistics can also be sensitive.

**"E2EE prevents XSS on the endpoint."** False. XSS can read media before encryption or after decryption, manipulate the UI, and access endpoint keys.

## 13. WebRTC security implementation checklist

Before release, confirm:

1. **Secure context:** all production routes use valid HTTPS; localhost is for development only.
2. **Permission UX:** request camera/microphone only when needed; explain purpose and handle denied/revoked states.
3. **Permissions Policy:** restrict camera, microphone, and display capture; delegate only to required iframe origins.
4. **Iframe security:** verify ancestor policies, `allow`, sandbox, and CSP `frame-ancestors`.
5. **Signaling transport:** use HTTPS/WSS; authenticate sessions and validate Origin.
6. **Room authorization:** verify membership, roles, peer targets, and call state on the server.
7. **Message validation:** validate SDP/candidate schemas, sizes, rates, generations, and call IDs.
8. **Replay protection:** reject stale, duplicate, or closed-connection messages.
9. **DTLS fingerprint:** preserve SDP/signaling integrity and bind to peer identity.
10. **ICE privacy:** evaluate host/srflx/relay candidates, mDNS, and relay-only per requirements.
11. **TURN credentials:** issue short-lived credentials from backend; never embed static secrets in bundles.
12. **TURN abuse:** limit allocations, bandwidth, duration, and credential counts.
13. **Transport encryption:** understand DTLS-SRTP, SCTP/DTLS, and encryption termination points.
14. **SFU/E2EE:** clearly disclose whether servers can access media; audit key distribution if claiming E2EE.
15. **DataChannel:** cap messages/queues, validate schemas, and never render content into HTML sinks.
16. **XSS/CSP:** protect scripts, dependencies, DOM sinks, and signaling tokens.
17. **CSRF:** protect room creation, recording, invites, TURN credentials, and state-changing commands.
18. **Recording:** enforce notice, consent, authorization, access control, and retention.
19. **Resource limits:** cap peers, bitrate, resolution, rooms, candidate rates, and connection timeouts.
20. **Cleanup:** stop tracks, close DataChannels/PeerConnections, revoke room membership, and clean server state.
21. **Observability:** redacted logs; do not collect raw SDP/candidates/IPs without approved need.
22. **Browser coverage:** test Chromium, Firefox, WebKit, and NAT/firewall networks in the support matrix.
23. **Incident response:** be able to revoke TURN credentials, close rooms, disable workers/clients, and investigate media/signaling abuse.

## 14. Self-check questions

**Question 1.** What environment condition do WebRTC media APIs require in production?  
**Answer:** A secure context, typically HTTPS with a valid certificate.

**Question 2.** Does WebRTC define signaling itself?  
**Answer:** No. The application chooses the protocol and must handle authentication, authorization, and message protection.

**Question 3.** What does DTLS-SRTP do?  
**Answer:** DTLS establishes keys and protects transport; SRTP encrypts and integrity-protects media packets.

**Question 4.** Why must SDP be protected during signaling?  
**Answer:** SDP carries fingerprints and ICE parameters; tampering can redirect the connection to the wrong peer or network path.

**Question 5.** How do STUN and TURN differ?  
**Answer:** STUN helps discover network mappings; TURN relays packets when direct connections fail or policy requires it.

**Question 6.** Does relay-only hide all IP addresses?  
**Answer:** No. Peers may see only relay addresses, but TURN/signaling/network infrastructure still see connection addresses.

**Question 7.** Why shouldn't static TURN secrets be embedded in frontend bundles?  
**Answer:** Users can inspect the bundle; leaked secrets enable relay abuse and unexpected costs.

**Question 8.** How do `Permissions-Policy` and browser permission differ?  
**Answer:** Policy restricts whether documents can request features; browser permission reflects user/browser consent decisions.

**Question 9.** Does an SFU always guarantee E2EE?  
**Answer:** No. DTLS-SRTP usually terminates at the SFU; preventing the SFU from reading media requires additional E2EE and key management.

**Question 10.** Does closing PeerConnection stop the camera?  
**Answer:** Not necessarily. Local MediaStream tracks must be stopped explicitly.

**Question 11.** Is WebSocket signaling protected by CORS alone?  
**Answer:** No. The server must validate Origin, authentication, authorization, and CSRF risks.

**Question 12.** Why are call IDs/generation IDs needed?  
**Answer:** To reject stale or replayed SDP/ICE messages after reconnects or after a call has ended.

**Question 13.** Does E2EE stop XSS from reading media on the endpoint?  
**Answer:** No. The endpoint still accesses media before encryption and after decryption.

**Question 14.** When should TURN relay-only be used?  
**Answer:** When privacy/network policies require hiding direct peer IP addresses, while accepting latency/cost trade-offs and after testing TURN infrastructure.

## 15. Key takeaways

WebRTC protects media/data in transit with DTLS-SRTP and DataChannels over DTLS, but it does not authenticate users or design signaling. Applications must verify room membership, bind SDP/ICE to call generations, validate messages, secure WSS, and curb abuse.

ICE can expose network information; STUN discovers mappings and TURN relays traffic. Relay-only can reduce peers seeing direct IPs but does not provide anonymity. TURN credentials must be short-lived and issued by the backend.

Camera/microphone require a secure context and browser permission; Permissions Policy restricts which documents/iframes can request features. When leaving a call, stop local tracks, close DataChannels/PeerConnections, and clean up server state. With an SFU, DTLS-SRTP between client and SFU does not equal E2EE; clear key management and encoded-frame encryption are required.

**WebRTC security means protecting the entire call: devices, identity, signaling, transport paths, media, data, and connection lifecycle.**

### References

- [MDN — WebRTC API](https://developer.mozilla.org/en-US/docs/Web/API/WebRTC_API).
- [MDN — WebRTC connectivity](https://developer.mozilla.org/en-US/docs/Web/API/WebRTC_API/Connectivity).
- [MDN — getUserMedia()](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia).
- [MDN — RTCPeerConnection](https://developer.mozilla.org/en-US/docs/Web/API/RTCPeerConnection).
- [MDN — WebRTC protocols](https://developer.mozilla.org/en-US/docs/Web/API/WebRTC_API/Protocols).
- [W3C — WebRTC 1.0](https://www.w3.org/TR/webrtc/).
- [W3C — Media Capture and Streams](https://www.w3.org/TR/mediacapture-streams/).
- [IETF RFC 8825 — Overview: Real-Time Protocols for Browser-Based Applications](https://www.rfc-editor.org/rfc/rfc8825).
- [IETF RFC 8827 — WebRTC Security Architecture](https://www.rfc-editor.org/rfc/rfc8827).
- [IETF RFC 8826 — WebRTC Security Considerations](https://www.rfc-editor.org/rfc/rfc8826).
- [IETF RFC 8445 — Interactive Connectivity Establishment (ICE)](https://www.rfc-editor.org/rfc/rfc8445).
- [IETF RFC 8489 — Session Traversal Utilities for NAT (STUN)](https://www.rfc-editor.org/rfc/rfc8489).
- [IETF RFC 8656 — Traversal Using Relays around NAT (TURN)](https://www.rfc-editor.org/rfc/rfc8656).
- [OWASP — HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html).
- [OWASP — WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html).
