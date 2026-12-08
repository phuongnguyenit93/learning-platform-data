# WebRTC threats — identifying and mitigating threats

> **Chapter:** WebRTC  
> **Objective:** Build a threat model for WebRTC applications; distinguish the signaling plane from the media/data plane; understand the roles of ICE, STUN, TURN, DTLS-SRTP, and DataChannel; identify risks of signaling spoofing, room hijacking, IP leakage, camera/microphone abuse, untrusted peer data, and denial of service; implement authentication, access control, device permission, and privacy controls, and verify with DevTools.

## 1. Why does WebRTC need its own threat model?

WebRTC enables browsers to establish real-time communication with audio, video, and data. A session can involve multiple components: web pages, signaling servers, STUN/TURN servers, remote peers, or intermediary servers like SFUs/MCUs.

Each component introduces a distinct trust boundary. Media encryption does not protect signaling; granting camera permission does not mean the user authorized everyone in the room to receive media; an encrypted DataChannel can still deliver malicious messages from a connected peer.

A threat model must answer:

- Who can create rooms, join rooms, or invite peers?
- Who is allowed to view/hear each track?
- Who can alter SDP, ICE candidates, or routing details?
- Which parties receive IP addresses and network metadata?
- What happens when a peer sends malformed payloads or floods data?
- Who can mint TURN credentials and who bears relay costs?
- When a user logs out, loses permissions, or leaves a room, how are connections torn down?

WebRTC protects certain transport layers, but overall security depends on application design, signaling, servers, and data handling.

## 2. Architecture and trust boundaries

A WebRTC application typically includes these components:

```mermaid
flowchart LR
  A["Browser A"] <-->|"Signaling: SDP / ICE"| S["Signaling server"]
  S <-->|"Signaling"| B["Browser B"]
  A <-->|"ICE + DTLS-SRTP / DataChannel"| B
  A <-->|"STUN / TURN"| T["STUN/TURN service"]
  B <-->|"STUN / TURN"| T
  A <-->|"HTTPS API / auth"| API["Application backend"]
  B <-->|"HTTPS API / auth"| API
```

Key trust boundaries:

| Component | Role | Risks to control |
| --- | --- | --- |
| Web page/browser | Requests device permissions, creates PeerConnection, renders media | XSS, clickjacking, permission abuse, handling peer data |
| Signaling server | Relays SDP, ICE candidates, and room events | Room hijacking, peer spoofing, replay, signaling tampering, CSWSH |
| STUN server | Assists discovering address/mappings for ICE | Network address metadata exposure, infrastructure abuse |
| TURN server | Relays packets when direct peer connections fail | Metadata exposure to relay, bandwidth abuse, and cost |
| Other peer | Sends media, DataChannel messages, and relayed signaling | Malicious payloads, spam, application-level identity spoofing |
| SFU/MCU | Forwards or processes media streams | Trust in media server, recording/transcoding access |
| Backend | Authentication, authorization, room management, and credential issuance | IDOR, token leakage, broken access control, session abuse |

Never treat the signaling server, TURN server, and peer as a single trust domain. Each party sees different data and requires least privilege.

## 3. Signaling plane vs. media plane

WebRTC does not define a single application signaling protocol. Applications choose WebSocket, HTTP, SSE, or another mechanism to exchange connection setup information.

The **signaling plane** typically exchanges:

- SDP offers/answers.
- ICE candidates and ICE gathering metadata.
- Room ID, participant ID, and session state.
- Application protocol negotiation details.
- Join, leave, renegotiation, or ICE restart events.

The **media/data plane** carries:

- Audio/video typically over SRTP.
- DataChannel typically over SCTP protected by DTLS.
- Packets traveling directly between peers or through TURN relays/SFUs depending on architecture.

Both planes have distinct protection goals. WebSocket/HTTPS TLS secures signaling in transit; DTLS-SRTP secures media transport; application authorization decides who can join rooms and send/receive tracks.

Never use transport encryption as a substitute for user authentication or room authorization.

## 4. WebRTC protective layers

A standard WebRTC connection relies on the following mechanisms:

| Mechanism | Role | Limitation |
| --- | --- | --- |
| HTTPS/WSS | Protects pages and signaling in transit | Does not automatically verify room authorization |
| ICE | Finds viable paths across candidate types | Can expose network address metadata |
| STUN | Assists discovering external NAT addresses/mappings | Not a relay and does not encrypt media |
| TURN | Relays packets when direct paths fail | Relay observes connection metadata; consumes resources |
| DTLS | Establishes keys and protects associated transport | Authenticity depends on signaling protecting the fingerprint |
| SRTP | Protects media packets for confidentiality/integrity | Does not replace application-level watch/listen permissions |
| SCTP over DTLS | Carries DataChannel with transport protection | Payloads still require validation and authorization |
| Browser permission | Controls camera/microphone access per browser/OS | Does not grant business rights to peers |

WebRTC media transport commonly uses DTLS to negotiate SRTP keys. Browsers verify certificate fingerprints exchanged over signaling; therefore, if signaling is tampered with or hijacked, an attacker may attempt to swap fingerprints or peer identities. Securing signaling and verifying peer identity are vital prerequisites.

## 5. Threat: signaling eavesdropping or tampering

If signaling runs over unprotected HTTP or WebSockets, attackers can read or alter SDP, ICE candidates, room events, and authentication details.

Consequences can include:

- Replacing addresses or candidate info to redirect connections.
- Swapping SDP fingerprints to interfere with DTLS verification.
- Spoofing participants or altering user-to-peer-connection mappings.
- Replaying old offers/answers in flows lacking session binding.
- Reading room metadata or tokens sent over signaling.

Mitigations:

- Use HTTPS/WSS with valid certificates.
- Authenticate every signaling connection.
- Bind messages to server-verified users, rooms, sessions, and participants.
- Never trust room IDs or participant IDs just because the client sent them.
- Prevent replay using session IDs, nonces, sequences, or negotiation state tracking.
- Do not allow clients to arbitrarily tamper with fingerprints or sensitive routing info.
- Log necessary events while redacting tokens, SDP, and sensitive candidates.

TLS protects signaling in transit, yet the server must still verify the sender is authorized to emit specific events.

## 6. Threat: room hijacking and participant spoofing

A common mistake is treating an unguessable room ID as access control. A room ID is usually just an identifier; it is not proof the user is permitted to join.

Scenarios:

- An attacker guesses or obtains a room ID from URLs/logs.
- A user has logged out, yet the signaling connection stays open.
- A client spoofs another user's participant ID.
- A valid system user attempts to join a room outside their tenant.
- The server forwards SDP/candidates to a peer absent from the valid participant list.

The server must verify:

1. Session/token is still valid.
2. User is authorized by business logic to join the room.
3. Room belongs to the right tenant or organization.
4. Participant ID is generated/bound server-side, never trusting client-declared values.
5. Join, leave, publish, subscribe, and renegotiate events enforce separate authorization.
6. When user access is revoked, the server removes membership and closes associated connections.

Never use a single check at join time to grant indefinite authorization for all future actions.

## 7. Threat: Cross-Site WebSocket Hijacking on signaling

If signaling uses WebSockets with cookie authentication, browsers may attach cookies to the signaling host in certain cross-site contexts. Malicious websites can try opening WebSockets to the application's server while the user is logged in.

This is Cross-Site WebSocket Hijacking (CSWSH). WebSocket handshakes do not use Fetch-style CORS response sharing, so setting CORS headers alone is not enough to secure signaling.

Defenses:

- Validate the `Origin` header on the server against a strict allowlist.
- Use appropriate SameSite cookie attributes and understand browser third-party cookie behavior.
- Authenticate sessions during the handshake.
- Bind the socket to a verified user and session.
- Use short-lived CSRF-style tokens for opening connections if needed by architecture.
- Authorize every room event and message.
- Close sockets upon session expiration or logout.

Origin checks are a useful signal for browser clients, though non-browser clients can forge Origin headers. Therefore, Origin validation does not replace authentication.

## 8. Threat: SDP injection and unintended negotiation

SDP describes media sessions: media sections, codecs, ICE credentials, candidates, DTLS fingerprints, and negotiation attributes.

If an application accepts SDP from clients and forwards or modifies it without controls, risks arise:

- Spoofed SDP or SDP bound to the wrong room/participant.
- Candidates not belonging to the active session.
- Altered fingerprints.
- Old messages replayed into a new session.
- Parsers or negotiation logic exploited via malformed input.

Principles:

- Treat SDP passing through signaling as untrusted input.
- Cap message sizes and renegotiation counts.
- Bind offers/answers to the right peer connection and session state.
- Never construct SDP via raw string concatenation with untrusted input.
- If inspecting SDP contents, use structured parsers/logic and permit only explicitly designed changes.
- Protect DTLS fingerprints in signaling and reject fingerprints from unauthenticated sources.
- Handle negotiation failures and cleanly tear down abnormal sessions.

Never treat syntactically valid SDP as proof a peer is authorized to participate.

## 9. Threat: ICE candidates and IP address leakage

ICE gathers candidates to find paths. Depending on browser, network, and configuration, candidates may contain:

- Host candidates: local network interface addresses or browser-supplied hostnames.
- Server-reflexive candidates: public addresses/mappings observed via STUN.
- Relay candidates: relay addresses allocated by TURN.

ICE candidates travel over signaling to peers or session infrastructure. Recipients can therefore infer details about the user's network.

Privacy risks:

- Peers may observe public IP addresses under certain configurations.
- Candidate metadata can reveal network types or topologies.
- Combining candidates can aid cross-session or user correlation.
- Signaling logs may retain IP addresses and network details longer than needed.

Modern browsers may use mDNS host candidates to curb local IP leakage to pages/peers in some cases. Behavior depends on browser, privacy policies, and configuration; never assume all IPs are hidden.

## 10. Reducing IP exposure with ICE policies and TURN relays

If the product must prevent peers from seeing direct network addresses, consider restricting to relay candidates:

```js
const pc = new RTCPeerConnection({
  iceServers: [
    {
      urls: "turn:turn.example.com:3478",
      username: turnUsername,
      credential: turnCredential,
    },
  ],
  iceTransportPolicy: "relay",
});
```

`iceTransportPolicy: "relay"` instructs ICE to use only relay candidates under that configuration. This reduces peers receiving direct candidate addresses, with trade-offs:

- Higher latency as media traverses the relay.
- Higher TURN bandwidth and operational costs.
- The TURN server sees connection metadata and source addresses.
- If TURN credentials leak, attackers can abuse relay resources.
- Connections may fail if TURN becomes unavailable.

Relay-only is not complete anonymity. It alters who sees addresses and how packets route. Inspect actual candidates in target environments.

## 11. STUN and TURN do not replace media encryption

STUN helps clients discover addresses/mappings for ICE. STUN does not relay all media and does not encrypt media.

TURN relays packets when direct connections fail or policy mandates it. TURN does not automatically make media end-to-end encrypted; media protection still relies on DTLS-SRTP and endpoint architecture.

Operational controls:

- Run managed and patched TURN servers.
- Issue short-lived credentials with bounded duration and scope.
- Never embed static TURN secrets in frontend JavaScript.
- Enforce quotas per user/session/IP and cap allocations.
- Monitor anomalous traffic, allocation counts, and costs.
- Never run an open TURN relay for unauthenticated users.
- Restrict relay protocols/ports per deployment requirements.

TURN credentials should be issued by the backend after user authentication. When credentials expire, clients must request fresh ones via a protected API.

## 12. Threat: camera and microphone abuse

WebRTC can capture media from devices:

```js
const stream = await navigator.mediaDevices.getUserMedia({
  audio: true,
  video: true,
});
```

Risks arise when applications:

- Prompt without explaining the purpose.
- Open the camera/microphone immediately on page load.
- Keep tracks running after the user leaves the room.
- Send tracks to the wrong peer or room.
- Fail to display active capture indicators.
- Reuse previously granted permissions for an unexpected purpose.

Defenses:

- Request permissions only after explicit user actions.
- Request only required device types.
- Display active camera/microphone status clearly.
- Provide easily accessible mute, camera-off, and leave-room buttons.
- Stop tracks when sessions end or components unmount.
- Never re-enable hardware automatically after the user turned it off.
- Check browser and OS permissions; handle revocation gracefully.

Browser permission only allows the page to use devices within browser policy. The server must still verify the user is permitted to publish media into the room.

## 13. Threat: screen sharing abuse

Screen sharing commonly uses:

```js
const displayStream = await navigator.mediaDevices.getDisplayMedia({
  video: true,
  audio: false,
});
```

The user selects a screen, window, or tab in the browser prompt. Never assume camera permission implies screen sharing permission; they are separate permissions and actions.

`getDisplayMedia()` requires a secure context in modern browsers and typically must be invoked from user activation, such as clicking a "Share screen" button. The browser displays a user-controlled picker; applications must not silently pick screens or start capture unnoticed.

Risks:

- Users accidentally share an entire screen instead of one tab.
- Sensitive content or notifications appear during sharing.
- Tracks stay active after the user believes sharing stopped.
- The app fails to clearly indicate who is receiving the screen.

Defenses:

- Explain sharing scope before calling the API.
- Use clear UI showing active sharing state.
- Listen for the `ended` event on tracks to update the UI.
- Provide an in-app stop-sharing button.
- Stop tracks when leaving the room.
- Do not record or store screen captures without clear purpose, notice, and authorization.

Cleanup example:

```js
function stopStream(stream) {
  if (!stream) return;
  for (const track of stream.getTracks()) {
    track.stop();
  }
}

displayStream.getVideoTracks()[0]?.addEventListener("ended", () => {
  showSharingState(false);
});
```

## 14. Threat: malicious peers and untrusted media

A peer may be a valid user yet still exhibit harmful content or behavior:

- Audio/video containing harassment or phishing.
- Media streams rapidly toggling or triggering abnormal renegotiations.
- Codecs, frame rates, or bitrates stressing client resources.
- DataChannels sending huge payloads or high-frequency floods.
- Display names, avatars, or metadata containing attack payloads.

Never treat peer media as safe content merely because the transport is encrypted. Encryption protects packets in transit; it does not verify content appropriateness or safety.

Mitigations:

- Restrict participants and publish/subscribe rights.
- Provide mute, block, remove participant, and report controls.
- Cap bitrates, resolutions, frame rates, and track counts per need.
- Validate display metadata before inserting into the DOM.
- Rate-limit renegotiations and peer connection counts.
- Keep browsers/OS updated for codec and media-stack patches.
- Apply SFU moderation/recording policies where a media server exists.

Never render peer names or metadata via unsafe HTML. Use text nodes/framework escaping and schema validation.

## 15. Threat: DataChannel message injection

DataChannels can carry text or binary:

```js
const channel = peerConnection.createDataChannel("app-events");

channel.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  handleMessage(message);
});
```

This snippet is unsafe without input validation. A peer can send schema-invalid JSON, objects with unexpected fields, oversized payloads, or unauthorized actions.

Safe design:

1. Check incoming data type: string vs. Blob/ArrayBuffer.
2. Cap sizes before parsing or decoding.
3. Parse against a strict schema and reject invalid fields.
4. Allowlist message types.
5. Authorize each action on the server or authoritative endpoint.
6. Rate-limit per peer/session.
7. Never pass contents to `innerHTML` or eval.
8. Close channels or apply backpressure on peer abuse.

Example:

```js
const MAX_MESSAGE_CHARS = 16 * 1024;
const ALLOWED_TYPES = new Set(["chat", "typing", "ack"]);

function handleDataChannelMessage(data) {
  if (typeof data !== "string" || data.length > MAX_MESSAGE_CHARS) {
    throw new Error("Invalid message size or type");
  }

  let message;
  try {
    message = JSON.parse(data);
  } catch {
    throw new Error("Invalid JSON");
  }

  if (
    !message ||
    typeof message !== "object" ||
    !ALLOWED_TYPES.has(message.type)
  ) {
    throw new Error("Unsupported message");
  }

  if (message.type === "chat" && typeof message.text !== "string") {
    throw new Error("Invalid chat payload");
  }

  processValidatedMessage(message);
}
```

JavaScript size limits must also account for binary payloads and decode/parse costs. An authoritative server must still validate any actions affecting shared state.

## 16. DataChannel encryption does not mean trusting the peer

WebRTC DataChannels are protected by DTLS transport in standard architectures. This protects data in transit between the two DataChannel endpoints.

However, encryption does not answer:

- Is the peer actually the user claimed by the app?
- Is the user authorized to send this action?
- Is the message valid under business rules?
- Does the payload contain phishing or XSS?
- Is the peer spamming or sending oversized data?

The application must authenticate peer identity via signaling/backend, bind peers to rooms and authorizations, and validate messages independently.

## 17. Threat: denial of service and resource exhaustion

WebRTC can consume CPU, memory, sockets, codecs, GPU, network bandwidth, and TURN allocations.

Common vectors:

- Creating excessive PeerConnections or joining rooms repeatedly.
- Flooding SDP/ICE candidates at high frequency.
- Sending oversized or rapid DataChannel messages.
- Requesting numerous video tracks or excessive bitrates.
- Opening many TURN allocations to drain relay bandwidth.
- Repeatedly triggering renegotiation or ICE restarts.
- Spoofing signaling events to trigger broad server broadcasts.

Controls:

- Rate-limit create/join/leave/renegotiate and messages.
- Cap rooms, peer connections, and tracks per user.
- Cap SDP size, DataChannel message size, and candidate count.
- Cap bitrate/resolution/frame rate.
- Enforce TURN allocation and bandwidth quotas.
- Set timeouts on idle sessions.
- Monitor error rates, connection churn, relay usage, and costs.
- Implement circuit breakers and the ability to block abusive users/sessions.

Never rely on client-side caps as the sole defense. Attackers can modify JavaScript or run custom clients; enforce quotas on the server and TURN infrastructure.

## 18. Threat: SFU/MCU and end-to-end encryption boundaries

In peer-to-peer connections, DTLS-SRTP secures media transport between the WebRTC endpoints. With an SFU/MCU, each client typically establishes a protected transport to the media server; the server sits in the middle and may process or access media depending on architecture.

Distinction:

| Model | Protection boundary |
| --- | --- |
| Peer-to-peer | Media transport is secured between the two endpoints |
| SFU | Each client has a secured transport to the SFU; the SFU routes media and is typically a trust boundary |
| MCU | Media may be decrypted/processed for mixing and re-encrypted for clients |
| Application-level E2EE | Media content is encrypted at the application layer between sender and receiver, even across an SFU, when key management and implementation are sound |

Never claim "WebRTC is always end-to-end encrypted" without specifying which endpoints hold the keys. DTLS-SRTP protects transport hops; application-level E2EE requires encoded-frame encryption and separate key management.

When E2EE is required:

- Define who can generate, distribute, and revoke keys.
- Bind keys to authenticated participant identities.
- Handle adding/removing participants and devices.
- Account for recording, transcription, moderation, and server-side processing.
- Provide key/fingerprint verification flows if the threat model protects against a malicious intermediary server.

E2EE can limit server-side media processing, so product trade-offs must be explicitly designed.

## 19. Threat: TURN abuse and credential leakage

TURN servers relay traffic for clients. If static credentials are shipped in frontend code or TURN relays run unchecked, attackers can abuse the infrastructure to proxy unintended traffic.

Controls:

- Issue short-lived TURN credentials after user authentication.
- Never commit shared secrets into frontend bundles.
- Cap lifetime and quotas per user/room.
- Monitor allocations, bandwidth, destinations, and anomalies.
- Restrict transport types/ports per operational policy.
- Revoke or rotate secrets if exposure is suspected.
- Do not treat STUN/TURN URLs as secrets; credentials are the sensitive data to protect.

Never log usernames/credentials or URLs containing secrets into client logs, analytics, or error reports.

## 20. Threat: clickjacking and permission abuse from iframes

WebRTC pages may be embedded in iframes on other websites. Attackers may try overlaying fake UI over Join, enable camera, share screen, or accept-call buttons.

Defenses:

- Use CSP `frame-ancestors` to restrict which sites can embed the page.
- Use `X-Frame-Options` as a compatibility layer if needed, understanding CSP frame-ancestors is the modern standard.
- Use Permissions Policy to restrict camera/microphone on documents and iframes.
- Delegate features only to partner origins that strictly need them.
- Clearly display capture state and media recipients.
- Never use hidden UI or overlapping click targets to obtain permissions.

Example:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com
Permissions-Policy: camera=(self), microphone=(self), geolocation=()
```

If the product does not need embedding, consider `frame-ancestors 'none'`. If embedding is needed, allowlist specific origins.

## 21. Threat: XSS in WebRTC applications

XSS can have severe consequences in WebRTC applications:

- Reading room metadata and tokens accessible to JavaScript.
- Sending signaling messages on behalf of the user.
- Joining rooms or subscribing to tracks permitted by the session.
- Modifying UI to trick users into enabling cameras/microphones.
- Reading DataChannel messages delivered to the page.
- Exploiting permissions previously granted by the user to the origin.

Defenses:

- Encode output per context and avoid `innerHTML` with peer data.
- Enforce strict CSP, nonces/hashes, and Trusted Types where appropriate.
- Never store long-lived bearer tokens where XSS can read them.
- Validate schemas for signaling and DataChannel messages.
- Restrict permissions by room and action.
- Isolate untrusted content onto a separate origin when needed.
- Patch dependencies and secure the build pipeline.

Browser permissions do not defend against same-origin XSS. A malicious script running inside a permitted origin can invoke APIs under the browser's active conditions.

## 22. Threat: metadata, logs, and privacy

WebRTC generates substantial metadata beyond audio/video content:

- ICE candidates and network addresses.
- Room IDs, participant IDs, and join timestamps.
- SDP, codecs, media capabilities, and fingerprints.
- Peer/TURN endpoint IPs.
- Connection states, bitrates, packet loss, and statistics.
- Notifications or device info per application design.

Overly verbose logs can become data leaks. In particular, SDP and ICE candidates can contain IP addresses, ports, username fragments, or ICE credentials.

Logging principles:

- Never log access tokens, TURN credentials, or session secrets.
- Avoid logging raw SDP and candidates; prefer redacted events/codes.
- Enforce log retention and access controls.
- Pseudonymize participant IDs for analytics.
- Collect only telemetry necessary for reliability/security.
- Never record audio/video without proper purpose and consent mechanisms.

## 23. Threat: confusing signaling and media with CORS

CORS applies to certain browser-initiated HTTP requests, such as Fetch calls to a signaling REST API. It is not a direct control over peer-to-peer media connections and does not protect WebSocket handshakes the way Fetch CORS works.

| Flow | Controls to examine |
| --- | --- |
| Fetch to signaling REST API | CORS, CSRF, authentication, authorization |
| WebSocket signaling | WSS, Origin validation, authentication, CSWSH defense, authorization |
| ICE connectivity | ICE policy, STUN/TURN config, candidate privacy |
| Media transport | DTLS-SRTP, certificate fingerprint via signaling, endpoint trust |
| DataChannel | DTLS transport, schema validation, authorization, rate/size limits |

Never add a wildcard ACAO header and assume WebRTC is secure. Secure each flow according to its actual protocol.

## 24. Secure session creation workflow

A typical flow:

1. The user logs in over HTTPS.
2. The client requests the backend to create or join a room.
3. The backend verifies session, tenant, room membership, and publish/subscribe rights.
4. The backend issues signaling authorization and short-lived TURN credentials if needed.
5. The client opens WSS and sends the issued room/session identifier.
6. The signaling server verifies Origin, session, participant, and room.
7. SDP offers/answers and ICE candidates are forwarded strictly to authorized peers.
8. Browsers establish ICE and DTLS-SRTP; DataChannel if negotiated.
9. The server continuously checks authorization for renegotiation, publish, subscribe, and actions.
10. Upon logout, session expiry, or participant removal, the backend revokes access and the signaling server closes affected connections.

Never let clients self-declare a room ID or participant ID and treat it as authorization. The backend is the source of truth for membership and permissions.

## 25. Example: verifying room membership on the signaling server

Server pseudo-code:

```js
async function handleJoinRoom(socket, message, session) {
  if (!session || session.revoked || session.expiresAt <= Date.now()) {
    socket.close(4001, "Session expired");
    return;
  }

  const room = await loadRoom(message.roomId);
  if (!room || !await canJoinRoom(session.userId, room.id)) {
    socket.close(4003, "Not authorized");
    return;
  }

  const participant = await createParticipant({
    userId: session.userId,
    roomId: room.id,
  });

  bindSocketToParticipant(socket, participant.id);
  await notifyAuthorizedPeers(room.id, participant);
}
```

This is illustrative pseudo-code. Add schema validation, rate limiting, race handling, audit events, and protocol-aligned close codes.

## 26. Testing WebRTC threats in a lab environment

Run tests in staging using test accounts and devices. Never record video, audio, or harvest IPs of non-participating users.

### Step 1 — Check secure context and permissions

Open the page over HTTPS or localhost. Check:

```js
console.log(window.isSecureContext);
console.log("mediaDevices" in navigator);
```

Test granting and revoking camera/microphone permissions. Verify the UI reflects true state and tracks stop when leaving the room.

### Step 2 — Observe signaling

Open DevTools → Network, filter Fetch/XHR or WS. Check:

- Signaling uses HTTPS/WSS.
- Origin is sent in the WebSocket handshake.
- Server rejects origins outside the allowlist.
- Room join and participant mapping are verified.
- No tokens or credentials appear in URLs/logs.

### Step 3 — Check ICE candidates

In the lab, inspect candidates via APIs or the browser's WebRTC internals. Record host, srflx, and relay types and identify which addresses leak to peers/signaling. Compare the default configuration with relay-only.

### Step 4 — Check TURN credentials

Confirm credentials have expiration, are issued post-authentication, and do not sit in frontend bundles as static shared secrets. Test credential expiration and observe ICE failure/recovery.

### Step 5 — Check DataChannel

Send schema-valid messages, malformed messages, oversized payloads, and rapid bursts. Verify the app rejects invalid input, enforces rate limits, and never renders payloads with unsafe HTML.

### Step 6 — Check authorization

Attempt to join a room using an unauthorized user, tamper with room IDs, and send unauthorized publish/subscribe actions. The server must reject them even if the client can instantiate a PeerConnection.

### Step 7 — Check clickjacking and iframe policies

Embed the lab page inside an iframe on an unauthorized origin. Verify CSP frame-ancestors blocks framing and Permissions Policy does not delegate camera/microphone outside the allowlist.

### Step 8 — Check session revocation

Revoke the session on the backend during an active WebRTC call. Verify the signaling socket closes, publish/subscribe permissions are revoked, and the client cannot reconnect using old credentials.

## 27. Troubleshooting and attack indicators

| Indicator | Possible cause | Remediation |
| --- | --- | --- |
| Room join from unknown origin | Missing Origin validation or overly broad allowlist | Enforce Origin validation at handshake plus authentication |
| Duplicate/spoofed participant ID | Server trusted client-sent ID | Mint participant IDs server-side and bind to session |
| ICE candidates leaking unexpected IPs | Candidate policy or browser privacy behavior | Evaluate relay-only, mDNS, and logging |
| TURN bandwidth spikes | Leaked credentials or relay abuse | Rotate credentials, enforce quotas, and audit allocations |
| Unusual renegotiation spikes | Client spamming SDP/ICE events | Rate-limit and constrain negotiation states |
| DataChannel memory climbing | Oversized payloads or fast producer | Cap sizes, bufferedAmount, and rate |
| Camera stays active after leaving room | MediaStream tracks not stopped | Stop all tracks and clean up |
| Logged-out user still receives media | Session revocation not propagated to signaling/media plane | Revoke membership, close connections, and unsubscribe |
| CORS headers correct yet WS hijacked | Confused CORS with WebSocket Origin validation | Enforce Origin checks and CSWSH defenses |
| SFU can access media | Transport encryption terminates at SFU | Re-evaluate trust model or add application-level E2EE |
| Page framed and users tricked into capture | Missing clickjacking/iframe policy | CSP frame-ancestors and Permissions Policy |

## 28. WebRTC security checklist

- Use HTTPS/WSS and validate certificates.
- Authenticate signaling handshakes and check Origin against an allowlist.
- Never treat CORS as protection for WebSocket handshakes.
- Verify room membership and publish/subscribe permissions on the server.
- Bind SDP, ICE candidates, and events to the right session/participant.
- Defend against replay, renegotiation spam, and oversized signaling messages.
- Protect SDP fingerprints via signaling; distrust fingerprints from unauthenticated sources.
- Evaluate IP exposure, mDNS candidates, and relay-only policy per privacy needs.
- Use short-lived TURN credentials, quotas, and never run an open relay.
- Request camera/microphone/screen permissions only on explicit actions.
- Display capture state and stop all tracks when finished.
- Validate DataChannel schemas, types, sizes, rates, and authorization.
- Cap peers, tracks, bitrates, connection counts, and TURN bandwidth.
- Understand SFU/MCU trust boundaries; never claim E2EE if transport terminates at the server.
- Enforce CSP frame-ancestors and Permissions Policy for iframes.
- Never log tokens, raw SDP, ICE credentials, or media content unnecessarily.
- Revoke sessions and close signaling/media connections upon logout or removal.
- Test negative cases, browser privacy behavior, and failure/reconnect paths.

## 29. Self-check questions

1. How do the signaling plane and media/data plane differ?
2. Why doesn't signaling TLS replace DTLS-SRTP, and vice versa?
3. Why must SDP fingerprints be protected over signaling?
4. Is a room ID an authorization token?
5. How can CSWSH happen against WebSocket signaling?
6. What metadata can ICE candidates expose?
7. How do mDNS host candidates and TURN relays mitigate privacy risks?
8. Why doesn't relay-only provide absolute anonymity?
9. How do STUN and TURN differ?
10. Why do TURN credentials need short lifetimes and quotas?
11. Does browser permission guarantee a user is authorized to publish into a room?
12. Does an encrypted DataChannel mean incoming messages are trustworthy?
13. Why is an SFU a trust boundary for media?
14. How does DTLS-SRTP differ from application-level E2EE?
15. What must happen when a session is revoked while media is streaming?

**Key takeaway:** WebRTC is secure when signaling, media, data channels, and application permissions are protected as separate layers. HTTPS/WSS secures signaling; DTLS-SRTP secures media transport; ICE/STUN/TURN determine paths and affect privacy; browser permissions guard hardware; the backend decides who can join and perform actions. Validate Origin and sessions, cap rooms/tracks/messages, manage TURN credentials, minimize IP/log exposure, and tear down connections whenever permissions change.
