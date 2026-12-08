# STUN and TURN

**STUN** and **TURN** are two protocols that help WebRTC find communication paths between peers when devices sit behind NAT, firewalls, or restrictive network policies. STUN enables a device to discover the IP address and port observed by an external server. TURN allocates a relay address and forwards packets when two peers cannot connect directly.

Both protocols are typically used within the **ICE (Interactive Connectivity Establishment)** process. ICE gathers candidates from network interfaces, STUN, and TURN; exchanges candidates via signaling; and then tests candidate pairs to choose a working path. STUN is not a media relay server. TURN relays traffic between peers and therefore consumes infrastructure bandwidth, CPU, and network ports.

STUN/TURN are also directly tied to privacy and security. Candidates can leak network addresses; leaked TURN credentials can be abused to generate relay traffic; an unauthenticated open TURN server can become an open relay, driving up costs or serving as intermediary infrastructure for unwanted traffic.

This lesson belongs to the **WebRTC** chapter of the **Browser Security** (SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY) module. It analyzes boundaries between the browser, origin, cookies, and web applications, focusing on ICE, STUN Binding, TURN allocation, candidate types, credentials, privacy, abuse prevention, and verifying behavior in the browser.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why WebRTC needs ICE, STUN, and TURN when two peers are behind NAT or firewalls.
2. Distinguish between a STUN server, a TURN server, and a signaling server.
3. Describe how STUN Binding discovers a server-reflexive address.
4. Explain why STUN does not guarantee two peers can connect directly.
5. Distinguish host, server-reflexive, peer-reflexive, and relay candidates.
6. Describe TURN allocation, permissions, channel binding, and the relay flow.
7. Configure RTCPeerConnection with RTCIceServer, username, credential, and iceTransportPolicy.
8. Use short-lived TURN credentials and understand why shared secrets must not be embedded in JavaScript.
9. Evaluate IP privacy, relay costs, open relays, quotas, and abuse controls.
10. Gather and classify ICE candidates using DevTools and a lab page running on localhost.

## 2. Why does WebRTC need STUN and TURN?

A computer or phone typically sits inside a private network and reaches the Internet through a NAT router. The device may hold an address like 192.168.x.x or 10.x.x.x, which Internet peers cannot use directly to send packets to the device.

NAT creates mappings between internal addresses/ports and external addresses/ports. Mappings can depend on destination, lifetime, traffic type, and firewall rules. Consequently, knowing your public address alone is not enough to conclude a peer can reach you.

~~~text
Peer A                         Router/NAT A                  Internet
192.168.1.10:50000  ------->   198.51.100.10:62000  ---------> STUN/TURN

Peer B                         Router/NAT B
10.0.0.8:51000      ------->   203.0.113.20:63000
~~~

When Peer A sends a packet to a STUN server, the server sees the source address after NAT. STUN returns that address to A. A includes this address in its candidate list to attempt connecting with B.

If NAT or firewalls block direct paths, both peers can use TURN. Each peer sends traffic to the relay server; TURN forwards packets between both sides.

### 2.1. Three services with distinct roles

| Component | Role | Relays media? |
| --- | --- | --- |
| Signaling server | Exchanges SDP offers/answers, ICE candidates, and session metadata | Not necessarily; signaling is the coordination channel |
| STUN server | Responds to Binding requests so clients learn their mapped address; also used by ICE for connectivity checks | No |
| TURN server | Allocates relay addresses and forwards packets between clients and peers | Yes |

A signaling server is not a STUN/TURN server. Two peers can exchange signaling over HTTPS or WebSocket, while ICE uses separate STUN/TURN servers to establish the media/data path.

### 2.2. ICE connects the pieces together

ICE is the path-discovery process. It gathers candidates, exchanges them with the peer, forms candidate pairs, sends connectivity checks, and selects a pair capable of carrying data.

~~~mermaid
flowchart TD
    A["Create RTCPeerConnection"] --> B["Gather ICE candidates"]
    B --> C["Host candidates from network interfaces"]
    B --> D["STUN Binding: server-reflexive candidates"]
    B --> E["TURN Allocate: relay candidates"]
    C --> F["Exchange candidates via signaling"]
    D --> F
    E --> F
    F --> G["Form candidate pairs"]
    G --> H["STUN connectivity checks"]
    H --> I{"Valid pair?"}
    I -->|Yes| J["Nominate selected candidate pair"]
    I -->|No| K["Try another pair or ICE fails"]
    J --> L["Transmit media/data"]
~~~

ICE can choose a direct path if a working candidate pair exists. If only a relay pair works, media/data flows through TURN. Not every call requires TURN, but production applications should have a TURN fallback because many corporate networks, cellular networks, and firewalls block direct connections.

## 3. How does STUN work?

**STUN (Session Traversal Utilities for NAT)** is a protocol that allows a client to discover the transport address observed by a server. In the common case, a client sends a STUN Binding request over UDP to a STUN server. The server reads the packet's source IP and port after NAT translation and returns that address in the XOR-MAPPED-ADDRESS attribute of the Binding success response.

Example:

~~~text
Client local socket:     192.168.1.20:54000
NAT public mapping:      198.51.100.25:62010

Client  -- Binding Request -->  STUN server
Client  <-- Binding Success --  STUN server
                 XOR-MAPPED-ADDRESS = 198.51.100.25:62010
~~~

This public mapped address is used to create a **server-reflexive candidate**, commonly abbreviated as srflx.

### 3.1. STUN does not guarantee an open NAT port

STUN does not instruct routers to open a permanent inbound port. It observes the mapping created when the client sends an outbound request. Whether a peer can send packets back depends on NAT behavior, firewall rules, mapping lifetimes, and whether connectivity checks establish a usable path.

For example:

- Some NATs reuse the same mapping across multiple destinations.
- Some NATs create different mappings depending on destination.
- Firewalls may accept reply packets only for allowed outbound flows.
- Mappings can expire without keepalive traffic.

Thus, knowing XOR-MAPPED-ADDRESS is only part of the puzzle. ICE must test actual candidate pairs via STUN connectivity checks.

### 3.2. STUN servers do not forward data

A STUN server processes requests and returns responses. After the client receives its server-reflexive address, media does not pass through the STUN server. If a direct path is established, peers exchange packets directly over the selected candidate pair.

This keeps STUN lightweight and low-bandwidth compared to TURN, but STUN cannot resolve networks where NAT/firewalls disallow direct connections.

### 3.3. STUN is not a user authentication system

Standard STUN Binding requests do not authenticate application accounts. STUN has integrity/credential mechanisms for certain usages, but receiving a mapped address does not prove a user is logged in or allowed into a meeting room.

User authentication must be enforced at the signaling/application server. TURN authentication is a separate mechanism to control relay usage.

## 4. How does TURN work?

**TURN (Traversal Using Relays around NAT)** enables a client to allocate a relay transport address on a TURN server. Peers send packets to that relay address; the TURN server forwards packets to the client owning the allocation and vice versa.

~~~text
Peer A                 TURN relay                  Peer B
   |                       |                          |
   |-- Allocate request -->|                          |
   |<-- Relay address -----|                          |
   |                       |<-- Allocate request -----|
   |                       |---- Relay address ------>|
   |                       |                          |
   |-- packet ------------>|---- packet ------------->|
   |<-- packet ------------|<--- packet --------------|
~~~

TURN servers can be deployed on public infrastructure or network zones designed to receive traffic from restricted networks. Clients can connect to TURN over UDP, TCP, or TLS depending on server and browser support.

### 4.1. Allocation

An allocation is relay state created on a TURN server for a client. The client sends an Allocate request; the server authenticates credentials, assigns a relay address, and maintains allocation state for a bounded lifetime.

A successful response includes the relay address in the XOR-RELAYED-ADDRESS attribute; it may also return the client's server-observed mapped address. ICE uses the relay address to create a **relay candidate**.

The TURN server must manage:

- Allocation lifetimes and refreshes.
- Credentials and message integrity.
- Permissions for peer addresses allowed to send traffic to the allocation.
- Channel bindings if the client uses ChannelData for lower overhead.
- Quotas for allocation counts, bandwidth, and relay ports.

### 4.2. Permission

The client must create a permission for a peer's address before the TURN server relays data from that peer to the allocation. Permissions restrict which peer IPs may send packets into the relay allocation.

Permissions have their own lifetimes and must be refreshed as needed. This helps prevent an allocation from becoming an open inbox accepting packets from arbitrary addresses.

### 4.3. Channel binding

TURN can use ChannelBind to associate a channel number with a peer address. Once a channel is bound, data can be sent as ChannelData with less overhead than Data indications.

Channel numbers and permissions belong to the TURN allocation state. Clients must refresh or re-establish them when state expires.

### 4.4. TURN forwards packets, not decrypted media

In standard WebRTC, media is protected with DTLS-SRTP between the two endpoints. A TURN relay forwards encrypted packets and does not need to decrypt media content to relay it. However, the TURN server still observes network metadata such as client/peer addresses, timestamps, packet sizes, and traffic volume.

TURN is a trusted component for forwarding availability and reliability. Select providers/infrastructure carefully, protect credentials, and monitor relay traffic as a service with operational cost and risk.

## 5. Four types of ICE candidates

ICE uses several candidate types to probe different paths:

| Candidate type | Meaning | Typically created by |
| --- | --- | --- |
| host | Address on a device's network interface, which may be physical, VPN, or internal network | ICE agent on the device |
| srflx (server-reflexive) | Mapped address observed by a STUN server behind NAT | STUN Binding |
| prflx (peer-reflexive) | Address discovered during connectivity checks with a peer | ICE connectivity checks |
| relay | Address allocated by a relay server | TURN Allocate |

Example candidate line in SDP:

~~~text
a=candidate:4234997325 1 udp 2043278322 192.0.2.172 44323 typ host
~~~

The fields represent foundation, component, transport, priority, address, port, and type. In the example, typ host denotes a host candidate.

### 5.1. Candidate pairs

Each peer sends its candidate list to the other peer via signaling. ICE pairs local candidates with remote candidates into candidate pairs and tests connectivity.

A pair may be:

- host ↔ host.
- srflx ↔ srflx.
- host ↔ srflx.
- relay ↔ host.
- relay ↔ relay.

ICE orders pairs by priority and tests connectivity. A candidate appearing in SDP does not mean it will be selected. A candidate pair is valid only after passing connectivity checks and nomination per the ICE process.

### 5.1. Connectivity checks use STUN, not NAT-discovery STUN Binding

ICE uses STUN Binding requests/responses over each candidate pair to verify whether both sides can exchange packets. These requests are authenticated using ICE credentials (ufrag/password) negotiated in SDP and carry attributes for integrity/role checks.

ICE credentials bind connectivity checks to the ICE session. They are not application login passwords and do not replace participant authentication on the signaling server.

ICE also uses consent freshness to verify the peer can still receive traffic and continuing to send packets remains permitted. Consent freshness helps stop sending data to unresponsive or unconsented addresses; it does not prove the user is still logged in or holds business authorization.

### 5.2. Trickle ICE

With Trickle ICE, candidates are sent to the peer as soon as they are gathered instead of waiting for gathering to complete. This allows connectivity checks to begin early and reduces call setup time.

The browser fires an icecandidate event when a new candidate is available. When event.candidate is null, gathering has finished under the standard API event model.

### 5.3. Candidates are not identity

IP addresses, ports, and candidate types describe only network paths. Never use candidates to identify users, organizations, or session authorization. Signaling must authenticate participants and bind candidates to the correct authorized session.

## 6. Configuring STUN and TURN in RTCPeerConnection

The browser receives the list of ICE servers through the RTCPeerConnection configuration:

~~~js
const pc = new RTCPeerConnection({
  iceServers: [
    {
      urls: 'stun:stun.example.net:3478',
    },
    {
      urls: [
        'turn:turn.example.net:3478?transport=udp',
        'turn:turn.example.net:3478?transport=tcp',
        'turns:turn.example.net:5349?transport=tcp',
      ],
      username: temporaryTurnUsername,
      credential: temporaryTurnPassword,
    },
  ],
  iceTransportPolicy: 'all',
});
~~~

Meaning:

- urls specifies STUN/TURN URIs the ICE agent may use.
- username and credential are used when connecting to the TURN server.
- Ordinary STUN Binding does not require username/credential like TURN Allocate.
- iceTransportPolicy='all' allows ICE to consider appropriate candidate types, including host, srflx, and relay.

The addresses and ports in the example are illustrative values. Production deployments must replace them with configured organizational or provider STUN/TURN endpoints.

### 6.1. Using only relay candidates

If the application needs to avoid exposing device IP addresses to peers, it can configure:

~~~js
const pc = new RTCPeerConnection({
  iceServers: [
    {
      urls: 'turns:turn.example.net:5349?transport=tcp',
      username: temporaryTurnUsername,
      credential: temporaryTurnPassword,
    },
  ],
  iceTransportPolicy: 'relay',
});
~~~

The relay policy restricts ICE to putting only relay candidates into the candidate pool. This forces traffic over TURN when connected, though it can increase latency, relay bandwidth, and cost.

If TURN is unreachable or credentials expire, the connection can fail because host/srflx candidates have been excluded from selection.

### 6.2. Configuring multiple TURN transports

Some networks block UDP while permitting TCP/TLS through firewalls. Multiple TURN URLs can be supplied so the browser tries compatible transports:

| URI | Common meaning |
| --- | --- |
| turn:turn.example.net:3478?transport=udp | TURN over UDP |
| turn:turn.example.net:3478?transport=tcp | TURN over TCP |
| turns:turn.example.net:5349?transport=tcp | TURN over TLS/TCP |

Not every browser or infrastructure setup supports every combination identically. Test browser compatibility, firewalls, TLS certificates, and port ranges in the actual environment.

### 6.3. Gathering candidates with JavaScript

~~~js
const pc = new RTCPeerConnection({
  iceServers: [
    { urls: 'stun:stun.example.net:3478' },
    {
      urls: 'turn:turn.example.net:3478?transport=udp',
      username: temporaryTurnUsername,
      credential: temporaryTurnPassword,
    },
  ],
});

pc.createDataChannel('probe');

pc.addEventListener('icecandidate', (event) => {
  if (event.candidate) {
    console.log({
      type: event.candidate.type,
      protocol: event.candidate.protocol,
    });
  } else {
    console.log('ICE candidate gathering completed');
  }
});

const offer = await pc.createOffer();
await pc.setLocalDescription(offer);
~~~

The snippet above only gathers candidates. There is no remote peer and no peer connectivity checks run, so it cannot verify that real media/data connections will succeed.

## 7. TURN credentials and authentication

TURN relaying consumes server resources. Allowing anonymous allocations lets outsiders use the server as a relay and generate bandwidth costs or abusive traffic. Production WebRTC should enable TURN authentication and issue per-user/session credentials.

### 7.1. Long-term credentials

TURN supports long-term credentials using username, password, realm, and nonce. Clients use credentials to authenticate requests like Allocate and related operations.

Do not place static usernames/passwords authorized to use TURN inside JavaScript bundles or HTML. Anyone can inspect source code, DevTools, network requests, or runtime configuration to extract credentials.

### 7.2. Short-lived credentials via backend

A common pattern:

1. The user logs into the application over HTTPS.
2. The browser calls a backend endpoint to request TURN credentials.
3. The backend verifies the session and call authorization.
4. The backend generates a short-lived username/password using the mechanism supported by the TURN provider.
5. The browser receives the credentials and passes them into RTCIceServer.
6. The TURN server validates the credentials and enforces lifetime/quota limits on allocations.

The backend holds the shared secret; the browser receives only temporary credentials generated for the session. If credentials leak, the exposure window and impact remain bounded.

### 7.3. TURN REST-style temporary credentials

coturn supports a shared-secret authentication model often called TURN REST API / time-limited credentials. One implementation embeds an expiration timestamp and user identifier into the username; the password is computed using an HMAC with a shared secret known to both the backend and TURN server.

This is a coturn ecosystem implementation convention, not a universal HTTP REST API mandated by the TURN protocol. Use your TURN provider's official mechanism and standard libraries; do not invent custom credential formats incompatible with the server.

Example browser fetching credentials from backend:

~~~js
async function getIceServers() {
  const response = await fetch('/api/webrtc/turn-credentials', {
    credentials: 'same-origin',
    cache: 'no-store',
  });

  if (!response.ok) {
    throw new Error('Failed to fetch TURN credentials');
  }

  const data = await response.json();

  return [
    { urls: 'stun:stun.example.net:3478' },
    {
      urls: data.turnUrls,
      username: data.username,
      credential: data.credential,
    },
  ];
}

const iceServers = await getIceServers();
const pc = new RTCPeerConnection({ iceServers });
~~~

The credential endpoint must authenticate sessions, defend against CSRF using the application's HTTP protections, rate-limit requests, and return Cache-Control: no-store. Do not write credentials into logs or analytics.

### 7.4. Expired credentials do not immediately drop existing connections

TURN credentials authenticate operations with the TURN server. When credentials expire, an active allocation may continue functioning until its lifetime/refresh or server policy triggers re-authentication. Do not rely on credential expiration as an instant revocation mechanism.

To revoke a session, the application should close the RTCPeerConnection, tear down allocations, revoke the session on signaling/backend, and enforce TURN server quota/credential policies.

## 8. Protecting TURN servers from open relay and abuse

A public TURN server can consume substantial bandwidth. Misconfiguration may allow anyone to use the server as a relay.

### 8.1. Disable anonymous allocations in production

- Enable long-term credentials or an appropriate authentication secret mechanism.
- Disable no-auth/anonymous access on listeners serving WebRTC applications.
- Never share a single static credential across all clients.
- Issue short-lived credentials bound to users/sessions.
- Revoke shared secrets if compromised and rotate them on schedule.

### 8.2. Cap allocations and traffic

Set appropriate limits for:

- Concurrent allocations per user/account/IP.
- Ingress/egress bandwidth and total volume per session.
- Allocation lifetime and refresh intervals.
- Relay port min/max range on the firewall.
- Packet sizes and request rates.
- Concurrent connections and session creation rate.

Do not set quotas so low that legitimate calls fail; measure real traffic, peak concurrency, and media bitrates.

### 8.3. Protect listeners and the relay network

- Open only required UDP/TCP/TLS listeners.
- Configure firewalls for listener ports and the relay port range.
- If the server sits behind NAT, configure external/public IP mappings accurately.
- Use valid TLS certificates for turns endpoints.
- Keep coturn and the operating system updated.
- Do not expose admin/metrics interfaces to the Internet unnecessarily.
- Restrict relay traffic to address ranges aligned with network policy.

### 8.4. Prevent TURN from proxying to internal addresses

A TURN relay can send traffic to peer addresses requested by clients. Enforce policies blocking access to internal IP ranges, loopback, link-local, or sensitive infrastructure addresses when the deployment model requires it. Review peer address restrictions and deny-peer-ip capabilities of the TURN server.

This is vital when a TURN server serves multiple tenants or partially trusted clients. Do not let TURN become a path to metadata endpoints or internal management services.

### 8.5. Monitor signs of abuse

Monitor:

- Allocations by user, IP, realm, and time.
- Relay traffic per session and per tenant.
- Authentication failure rates and stale credentials.
- Sudden allocation spikes or abnormally long-lived allocations.
- Traffic to destinations/ports outside expected use cases.
- CPU, memory, network throughput, and relay port exhaustion.

Upon detecting abuse, revoke credentials, block accounts/IPs, throttle allocations, reduce quotas, or isolate affected relay nodes.

## 9. IP privacy and path selection

ICE candidates can contain device IP addresses or public NAT addresses. When candidates are sent over signaling to a peer, the peer may learn the corresponding network information.

### 9.1. STUN can reveal the public mapped address

Server-reflexive candidates hold the public address observed by the STUN server. It can reveal information about the network, ISP, or approximate geographic region.

Host candidates can also reveal internal interface addresses. Modern browsers may use mDNS to mask host addresses in some cases, but that does not replace reviewing candidates and privacy policies.

### 9.2. TURN-only hides peer addresses from the other peer

Set iceTransportPolicy='relay' so ICE uses only relay candidates:

~~~js
const pc = new RTCPeerConnection({
  iceServers: [
    {
      urls: 'turns:turn.example.net:5349?transport=tcp',
      username: temporaryTurnUsername,
      credential: temporaryTurnPassword,
    },
  ],
  iceTransportPolicy: 'relay',
});
~~~

The peer receives the TURN server's relay address instead of the other device's host/srflx candidates. This helps mask the device IP address from the peer within the scope of that relay-only WebRTC connection.

When evaluating privacy, also inspect related addresses/related ports inside candidates and SDP. A relay candidate may carry diagnostic related address metadata; do not assume setting relay policy hides all address metadata in every browser. Rely on browser privacy mechanisms, verify actual candidates, and avoid forwarding or logging unnecessary address fields.

### 9.3. TURN-only does not hide IPs from every party

TURN-only does not hide the IP from:

- The website/signaling service accessed over HTTPS.
- The TURN server receiving the relay connection.
- ISPs, VPNs, or network infrastructure along the path to TURN.
- Other services called by the browser outside WebRTC.

It primarily reduces revealing one peer's network address to the other peer. If the goal is to hide the IP from the website itself, separate client/network privacy mechanisms are required; TURN configuration alone will not achieve that.

### 9.4. Privacy vs. performance trade-offs

| Option | Peer privacy | Performance/cost |
| --- | --- | --- |
| ICE all, direct candidates allowed | Peer may see host or srflx candidates depending on browser | Opportunity for direct path, typically lower latency and relay cost |
| ICE relay-only | Peer sees only relay candidates if configured properly | Traffic flows via TURN, increasing latency and server bandwidth |
| Delay sending candidates until user accepts call | Reduces IP/presence exposure before answering | May slightly increase setup time after accept |

Explain trade-offs to product stakeholders. An internal conferencing app might prioritize TURN to meet privacy policy; a real-time gaming app might require direct paths to minimize latency.

## 10. Signaling and ICE candidate security

STUN/TURN do not replace secure signaling. Applications still need to protect the SDP and candidate exchange channel.

- Use HTTPS/WSS for signaling.
- Authenticate users and room permissions before accepting offers/answers.
- Forward candidates only to peers in the matching session.
- Bind candidates to call ID, participant, and ICE generation.
- Do not let clients arbitrarily add peers to rooms or change recipients.
- Validate SDP/candidate sizes and structures before processing.
- Do not write full SDP/candidates into public logs if they contain network addresses or sensitive identifiers.
- Apply replay protection and proper signaling state checks.

Candidate exchange may run over WebSockets, yet WebSocket is only the signaling transport. It does not validate ICE candidates or grant relay allocations.

## 11. Hands-on: observing STUN/TURN candidates in the browser

This lab uses a modern browser and Node.js 18 or later, with no external packages required. Node.js only serves the lab page on localhost; STUN/TURN servers must be endpoints you are authorized to use.

The lab allows you to:

- Enter a STUN URL.
- Enter a TURN URL, temporary username, and credential.
- Choose all or relay policy.
- Gather candidates and display type/protocol.
- Omit raw candidate lines or IP addresses to avoid accidentally leaking network info in screenshots.

With only a STUN server, you can observe host and srflx candidates. To observe relay candidates, a TURN server with valid issued credentials is required.

### 11.1. Create index.html

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>STUN and TURN candidate lab</title>
  <style>
    body {
      font: 16px system-ui, sans-serif;
      max-width: 850px;
      margin: 32px auto;
      padding: 0 16px;
    }
    label {
      display: block;
      margin: 12px 0;
    }
    input, select, button {
      box-sizing: border-box;
      padding: 8px;
      max-width: 100%;
    }
    input {
      width: 100%;
    }
    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      background: #f2f2f2;
      padding: 12px;
    }
  </style>
</head>
<body>
  <h1>STUN and TURN candidate lab</h1>
  <p>Enter servers provisioned for the lab. Do not use long-lived production credentials.</p>

  <label>
    STUN URL
    <input id="stunUrl" value="stun:stun.example.net:3478">
  </label>

  <label>
    TURN URL
    <input id="turnUrl" value="turn:turn.example.net:3478?transport=udp">
  </label>

  <label>
    TURN username
    <input id="turnUsername" autocomplete="off">
  </label>

  <label>
    TURN credential
    <input id="turnCredential" type="password" autocomplete="new-password">
  </label>

  <label>
    ICE transport policy
    <select id="policy">
      <option value="all">all</option>
      <option value="relay">relay only</option>
    </select>
  </label>

  <button id="gather">Gather candidates</button>
  <button id="stop">Close peer connection</button>

  <h2>ICE gathering state</h2>
  <pre id="state">new</pre>

  <h2>Candidate summary</h2>
  <pre id="candidates">No candidates gathered yet.</pre>

  <script>
    let pc = null;
    const candidates = new Set();

    const stateOutput = document.querySelector('#state');
    const candidateOutput = document.querySelector('#candidates');

    function closePeerConnection() {
      if (pc) {
        pc.close();
        pc = null;
      }
    }

    function showCandidates() {
      candidateOutput.textContent = candidates.size
        ? Array.from(candidates).sort().join('\n')
        : 'No candidates gathered.';
    }

    document.querySelector('#stop').addEventListener('click', () => {
      closePeerConnection();
      stateOutput.textContent = 'closed';
    });

    document.querySelector('#gather').addEventListener('click', async () => {
      closePeerConnection();
      candidates.clear();
      showCandidates();
      stateOutput.textContent = 'gathering';

      const iceServers = [];
      const stunUrl = document.querySelector('#stunUrl').value.trim();
      const turnUrl = document.querySelector('#turnUrl').value.trim();
      const username = document.querySelector('#turnUsername').value;
      const credential = document.querySelector('#turnCredential').value;
      const policy = document.querySelector('#policy').value;

      if (stunUrl) {
        iceServers.push({ urls: stunUrl });
      }

      if (turnUrl) {
        if (!username || !credential) {
          stateOutput.textContent = 'error';
          candidateOutput.textContent =
            'TURN URL entered but missing username or credential.';
          return;
        }

        iceServers.push({
          urls: turnUrl,
          username,
          credential,
        });
      }

      try {
        pc = new RTCPeerConnection({
          iceServers,
          iceTransportPolicy: policy,
        });

        pc.createDataChannel('candidate-probe');

        pc.addEventListener('icegatheringstatechange', () => {
          stateOutput.textContent = pc.iceGatheringState;
        });

        pc.addEventListener('icecandidate', (event) => {
          if (
            !event.candidate ||
            event.candidate.candidate === ''
          ) {
            stateOutput.textContent = 'complete';
            showCandidates();
            return;
          }

          const candidate = event.candidate;
          candidates.add(
            'type=' + candidate.type +
            ', protocol=' + candidate.protocol
          );
          showCandidates();
        });

        const offer = await pc.createOffer();
        await pc.setLocalDescription(offer);
      } catch (error) {
        stateOutput.textContent = 'error';
        candidateOutput.textContent = error.name + ': ' + error.message;
        closePeerConnection();
      }
    });
  </script>
</body>
</html>
~~~

### 11.2. Create server.mjs

~~~js
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';

const htmlPath = resolve('index.html');

createServer(async (request, response) => {
  const url = new URL(request.url, 'http://localhost:3000');

  if (url.pathname !== '/') {
    response.writeHead(404, {
      'Content-Type': 'text/plain; charset=utf-8',
    });
    response.end('Not found');
    return;
  }

  try {
    const html = await readFile(htmlPath);
    response.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    response.end(html);
  } catch {
    response.writeHead(500, {
      'Content-Type': 'text/plain; charset=utf-8',
    });
    response.end('Failed to read index.html');
  }
}).listen(3000, () => {
  console.log('Open http://localhost:3000');
});
~~~

### 11.3. Run the lab

~~~bash
node server.mjs
~~~

Open http://localhost:3000. Enter the STUN/TURN endpoints provided by your organization or lab environment. If you do not have TURN credentials yet, leave TURN URL blank and test STUN only.

### 11.4. Observe STUN candidates

1. Enter a valid STUN URL.
2. Leave TURN URL blank.
3. Select policy all.
4. Click Gather candidates.
5. Observe the candidate types gathered by the browser.

Depending on network and browser, host and srflx candidates may appear. If the STUN server is unreachable, srflx candidates may not appear. Host candidates may be represented by mDNS or hidden per privacy policy.

### 11.5. Observe relay candidates

1. Enter a TURN URL.
2. Enter a valid temporary username and credential.
3. Select policy all.
4. Click Gather candidates.
5. Look for a candidate with type=relay.

If no relay candidate appears, inspect credentials, the TURN listener, DNS, firewalls, relay port range, and transport URL. A TURN server can be reachable on its listener port while its relay port range is blocked by a firewall.

### 11.6. Test relay-only

Select the relay only policy and gather again. If the TURN server and credentials are valid, displayed candidates must be of type relay. If no relay candidate is found, ICE has no usable paths under this policy.

### 11.7. Lab limitations

- The lab only gathers candidates; it does not create a remote peer, run two-way connectivity checks, or pick a selected candidate pair.
- The candidate summary prints only type/protocol to avoid printing IP addresses onscreen.
- STUN/TURN endpoints and credentials must be provisioned separately; example.net values are not usable public servers.
- The lab does not measure media quality, latency, or relay bandwidth.
- Browsers may alter how host candidates appear based on mDNS and privacy policies.

## 12. Troubleshooting STUN/TURN

| Symptom | Possible cause | Check |
| --- | --- | --- |
| No srflx candidate | STUN DNS/port unreachable, UDP blocked, or Binding request failed | Check DNS, firewall, STUN listener, and ICE gathering logs |
| No relay candidate | Wrong/expired TURN credential, Allocate rejected, or relay port range blocked | Check TURN auth, realm, expiry, listener, and relay ports |
| Candidates exist but ICE never connects | Candidate exchange error, NAT/firewall blocks pair, peer unreachable | Check signaling, connectivity checks, and candidate pair states |
| Works only on the same Wi-Fi | Host candidate path works, but NAT traversal across Internet fails | Add STUN/TURN and test across different networks |
| Works when VPN is turned off | VPN alters routes, UDP policy, or used candidates/interfaces | Check interfaces, DNS, UDP, and TURN TCP/TLS fallback |
| Relay-only fails | TURN unavailable or invalid credentials | Check credentials and relay port range before switching policy |
| High call latency | Media routed via distant TURN or TCP/TLS transport over congested network | Check selected candidate pair, region, and relay transport |
| TURN bill spikes unexpectedly | Open relay, leaked credentials, allocation abuse, or increased bitrate/concurrency | Audit quotas, auth failures, allocations, and traffic by user/IP |

### 12.1. Using getStats to inspect the selected pair

Once connected to a real peer, getStats() can help identify the currently selected candidate pair:

~~~js
async function inspectSelectedCandidatePair(pc) {
  const stats = await pc.getStats();
  let selectedPairId = null;

  for (const report of stats.values()) {
    if (report.type === 'transport' && report.selectedCandidatePairId) {
      selectedPairId = report.selectedCandidatePairId;
      break;
    }
  }

  if (!selectedPairId) {
    for (const report of stats.values()) {
      if (
        report.type === 'candidate-pair' &&
        report.state === 'succeeded' &&
        report.nominated
      ) {
        selectedPairId = report.id;
        break;
      }
    }
  }

  const pair = selectedPairId
    ? stats.get(selectedPairId)
    : null;

  if (!pair) {
    return { selected: false };
  }

  const local = stats.get(pair.localCandidateId);
  const remote = stats.get(pair.remoteCandidateId);

  return {
    selected: true,
    localType: local?.candidateType ?? null,
    remoteType: remote?.candidateType ?? null,
    protocol: local?.protocol ?? null,
    currentRoundTripTime: pair.currentRoundTripTime ?? null,
    availableOutgoingBitrate: pair.availableOutgoingBitrate ?? null,
  };
}
~~~

Local/remote candidate types indicate whether the path uses host, srflx, or relay. Do not log address/port unless required for diagnostics; these are potentially sensitive network data.

## 13. Common configuration mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming STUN opens NAT ports | Have srflx candidate yet peers still fail to connect | Use ICE connectivity checks and provide TURN fallback |
| Thinking STUN relays media | Expect media to traverse the STUN server | Use TURN when relaying is needed |
| Skipping TURN because STUN works on Wi-Fi | Calls fail on corporate/cellular networks | Provide TURN UDP and TCP/TLS fallback |
| Allowing anonymous TURN | Server can be abused as an open relay | Enable authentication, quotas, and short-lived credentials |
| Embedding shared secret in JavaScript | Any client can mint credentials | Keep secrets strictly on backend and issue temporary credentials |
| Using static credentials for all users | Leaked credentials have broad blast radius | Issue expiring usernames/passwords tied to session/user |
| Opening listener port but forgetting relay range | Allocate succeeds yet media fails to pass | Open relay port range on firewall/NAT |
| Thinking relay-only hides IP from website | Website still sees IP via HTTP/signaling; TURN also sees client IP | Clarify whether privacy targets peers or services |
| Logging all candidates | Leaks network addresses and environment info | Log only type/protocol or redact addresses |
| Not capping allocations/bandwidth | Costs rise and relay nodes can exhaust resources | Enforce per-user quotas, rate limits, and monitoring |
| Using STUN/TURN credentials as user authentication | Relay credentials do not prove application rights | Authenticate in signaling/backend; TURN credentials authorize relay use only |

## 14. STUN/TURN deployment checklist

1. **Complete ICE fallback:** gather host/srflx/relay candidates as needed and verify pair connectivity.
2. **Deploy production TURN:** do not rely on STUN alone across all network types.
3. **Support multiple transports:** consider TURN UDP, TCP, and TLS/TCP per firewall/browser needs.
4. **Enable TURN authentication:** never leave production listeners open to anonymous allocations.
5. **Issue short-lived credentials:** backend authenticates user/session before minting provider credentials.
6. **Keep shared secrets on server:** never send secrets to browsers or commit them to source control.
7. **Cap allocations:** quotas per user, IP, tenant, and concurrency.
8. **Bound relay ports:** align server configuration, NAT, and firewall rules.
9. **Block dangerous peer addresses:** restrict loopback, private/link-local, and internal infrastructure per policy.
10. **Protect signaling:** HTTPS/WSS, authenticate rooms, and verify participants before relaying candidates.
11. **Evaluate IP privacy:** use relay-only when hiding peer IPs is required and accept the trade-offs.
12. **Minimize log data:** avoid logging raw candidates or TURN credentials unnecessarily.
13. **Track costs:** measure allocations, bytes relayed, bandwidth, latency, and auth failures.
14. **Test diverse networks:** home Wi-Fi, cellular, VPN, and firewalled corporate networks.
15. **Prepare for incidents:** know how to rotate shared secrets, revoke credentials, block abuse, and scale relay capacity.

## 15. Misconceptions to avoid

| Misconception | Correct understanding |
| --- | --- |
| "STUN and TURN are the same service." | STUN discovers mapped addresses and supports checks; TURN allocates relay addresses and forwards packets. |
| "Having an srflx candidate means direct connection is guaranteed." | NAT/firewalls can still block candidate pairs; ICE must verify connectivity. |
| "TURN is just STUN with an extra IP." | TURN maintains allocations, permission/channel state, and relays traffic. |
| "The signaling server is the STUN server." | Signaling exchanges SDP/candidates; STUN/TURN assist in finding and relaying media paths. |
| "TURN decrypts media." | In standard WebRTC, TURN forwards DTLS-SRTP packets encrypted between endpoints. |
| "TURN credentials are application login credentials." | They only authenticate TURN relay usage; the application needs separate authentication. |
| "Expired credentials immediately close all allocations." | Allocations have separate lifetimes/refreshes; application-layer teardown and revocation are required. |
| "Relay-only hides IP from everyone." | It reduces revealing one peer's IP to the other peer; the website and TURN server can still observe client IPs. |
| "The more TURN servers, the better." | Choose regions, capacity, quotas, and fallbacks based on actual latency and cost. |
| "Candidate lines can be logged publicly." | Candidates can reveal IPs, ports, and sensitive network details. |

## 16. Self-assessment questions

**Question 1.** What information does a STUN Binding response provide to ICE?

**Suggested answer:** It provides the mapped/reflexive transport address observed by the STUN server, usually via XOR-MAPPED-ADDRESS; ICE uses it to create a server-reflexive candidate.

**Question 2.** Why doesn't STUN guarantee a direct connection?

**Suggested answer:** NAT mapping/filtering and firewall behavior can block packets from a peer to the discovered address; ICE must run connectivity checks.

**Question 3.** What is the core difference between TURN and STUN?

**Suggested answer:** TURN allocates a relay address and forwards packets between client and peer; STUN Binding only discovers mapped addresses and does not relay media.

**Question 4.** What are the four candidate types in ICE?

**Suggested answer:** host, server-reflexive, peer-reflexive, and relay.

**Question 5.** When should iceTransportPolicy='relay' be used?

**Suggested answer:** When WebRTC traffic must be forced through TURN, such as limiting peers from seeing device IP addresses, while accepting higher cost and latency.

**Question 6.** Why shouldn't TURN shared secrets be embedded in JavaScript?

**Suggested answer:** Clients can inspect source code and runtime configs; leaked shared secrets allow uncontrolled relay credential generation. The backend must hold the secret and issue short-lived credentials.

**Question 7.** Do TURN credentials replace application authentication?

**Suggested answer:** No. They only authenticate relay usage; signaling/backend must still authenticate users and check session permissions.

**Question 8.** Does relay-only hide the IP from the website?

**Suggested answer:** No. It primarily masks a peer's address from the other peer; both the website and TURN server can still observe the client's IP.

**Question 9.** Why must allocations and relay bandwidth be capped?

**Suggested answer:** TURN forwards live traffic and can be abused to run up costs or exhaust relay ports, bandwidth, and server resources.

## References

- IETF — [RFC 8489: Session Traversal Utilities for NAT (STUN)](https://www.rfc-editor.org/rfc/rfc8489.html).
- IETF — [RFC 8656: Traversal Using Relays around NAT (TURN)](https://www.rfc-editor.org/rfc/rfc8656.html).
- IETF — [RFC 8445: Interactive Connectivity Establishment (ICE)](https://www.rfc-editor.org/rfc/rfc8445.html).
- IETF — [RFC 8827: WebRTC Security Architecture](https://www.rfc-editor.org/rfc/rfc8827.html).
- IETF — [RFC 8828: WebRTC IP Address Handling Requirements](https://www.rfc-editor.org/rfc/rfc8828.html).
- MDN — [Introduction to WebRTC protocols](https://developer.mozilla.org/en-US/docs/Web/API/WebRTC_API/Protocols).
- MDN — [RTCPeerConnection() constructor](https://developer.mozilla.org/en-US/docs/Web/API/RTCPeerConnection/RTCPeerConnection).
- MDN — [RTCIceCandidate](https://developer.mozilla.org/en-US/docs/Web/API/RTCIceCandidate).
- coturn — [TURN server documentation and TURN REST API credentials](https://github.com/coturn/coturn/wiki/turnserver).
