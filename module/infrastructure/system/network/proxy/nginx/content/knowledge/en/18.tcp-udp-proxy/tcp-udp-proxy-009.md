# Receiving and Sending PROXY Protocol in a TCP Proxy Chain

## 1. Why Does a Backend Only See the Proxy's Address?

A TCP application may receive connections through multiple layers of load balancers and reverse proxies:

~~~mermaid
flowchart LR
    C["TCP client\n198.51.100.25"] --> LB["Load balancer\nL4"]
    LB --> N["Nginx stream\nTCP proxy"]
    N --> A["TCP backend\nApplication"]
~~~

When the load balancer terminates the client's TCP connection and opens a new TCP connection to Nginx, Nginx sees the **load balancer** as its direct peer address. When Nginx opens a second TCP connection to the backend, the backend sees **Nginx** as its direct peer address.

If the application needs the original client address for logging, access control, IP-based quotas, or incident investigation, the socket peer address the backend observes on its own is insufficient.

**PROXY protocol** solves passing connection endpoint information across proxy layers. A proxy prepends a header carrying connection details at the start of the TCP stream; the receiving proxy or server parses that header before processing application data.

In Nginx Stream, there are two independent operations:

- **Receiving PROXY protocol:** add the **proxy_protocol** parameter to the **listen** directive. Nginx reads the header sent by the upstream load balancer/proxy.
- **Sending PROXY protocol:** use **proxy_protocol on;** or **proxy_protocol v2;** in the **stream** server. Nginx prepends a header on the outbound connection to the upstream.

Both sides must align with the contract between each sender/receiver pair. A listener expecting PROXY protocol will not behave like a normal TCP listener for clients sending raw payloads.

This lesson belongs to the **TCP/UDP Proxy** chapter of the **NETWORK_PROXY_NGINX** module. It focuses on TCP proxy chains, Nginx TCP proxying in **stream**, preserving client details across multiple hops, version compatibility, trust boundaries, and protocol troubleshooting.

### Learning Objectives

After this lesson, you can:

1. Explain why TCP proxying changes the peer address observed by backends.
2. Describe where the PROXY protocol header sits in a TCP stream and what data it carries.
3. Distinguish PROXY protocol v1 and v2 formats.
4. Configure Nginx Stream to accept PROXY protocol via **listen ... proxy_protocol**.
5. Configure Nginx Stream to send PROXY protocol to upstreams via **proxy_protocol on** or **proxy_protocol v2**.
6. Distinguish **$remote_addr**, **$proxy_protocol_addr**, **$realip_remote_addr**, and the role of the Stream RealIP module.
7. Preserve original client addresses across multiple hops without confusing metadata with real network-layer source IPs.
8. Establish trust boundaries to prevent untrusted clients from spoofing header addresses.
9. Verify v1/v2 compatibility across load balancers, Nginx, and backends.
10. Practice a TCP proxy chain with a backend reading PROXY headers and cross-check logs.

## 2. What Is the PROXY Protocol?

PROXY protocol is a metadata preamble sent by a proxy at the **start of each connection**. The header describes the endpoints of the connection the proxy is forwarding, such as:

- Original source IP address used by the client.
- Destination IP address the client connected to.
- Source port and destination port.
- Address family and transport type, such as IPv4/TCP or IPv6/TCP.
- Optional extended TLV metadata in version 2.

Example v1 header:

~~~text
PROXY TCP4 198.51.100.25 203.0.113.10 53124 443\r\n
~~~

The header breaks down as follows:

| Component | Value | Meaning |
| --- | --- | --- |
| Protocol marker | PROXY | Identifier for v1 format. |
| Protocol/family | TCP4 | TCP over IPv4. |
| Source address | 198.51.100.25 | Client address announced by the proxy. |
| Destination address | 203.0.113.10 | Destination address the client connected to. |
| Source port | 53124 | Client source port. |
| Destination port | 443 | Connection destination port. |
| Line ending | CRLF | Carriage return and line feed bytes. |

Immediately after the header, application data begins. If the stream is TLS passthrough, the first byte after the header is the TLS ClientHello. If the stream is a custom TCP protocol, the following bytes belong to that protocol.

~~~text
A TCP connection from proxy to receiver
┌──────────────────────────────────────────────────────┐
│ PROXY protocol header                                │
├──────────────────────────────────────────────────────┤
│ Native application bytes                             │
│                                                      │
│ HTTP / TLS / database protocol / custom TCP protocol │
└──────────────────────────────────────────────────────┘
~~~

PROXY protocol does not rewrite network-level TCP/IP packets to carry the original client's source IP. The real TCP connection still terminates and originates between proxies or between proxy and backend. The header simply **communicates connection metadata** so the receiver can use the advertised address.

This differs from transparent proxying, where the proxy uses the client's source IP on outbound network packets and requires matching return routing. PROXY protocol allows return traffic to flow back through the proxy normally.

## 3. Where Does the PROXY Protocol Sit in a TCP Stream?

A PROXY protocol sender must transmit the header right after the TCP connection is established, before any application-protocol payload. The receiver must read a complete valid header before passing subsequent bytes to the application.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy sender
    participant R as PROXY-aware receiver
    participant A as Application
    C->>P: Open TCP and send payload
    P->>R: Open TCP to receiver
    P->>R: PROXY header
    Note over R: Parse header, extract source/destination addresses
    P->>R: Native application bytes
    R->>A: Pass payload after header
    A-->>R: Application response
    R-->>P: Response bytes
    P-->>C: Response bytes
~~~

Key characteristics:

- The header is sent once at the start of the TCP connection, not before every packet or application message.
- The receiver must not feed the header as HTTP, TLS, SSH, or database payload.
- PROXY protocol has no version negotiation step on the connection. Both sides must agree beforehand on which format is sent/received.
- TCP is a byte stream, so receivers must handle a header arriving across multiple reads; never assume a single read receives the entire header.
- PROXY protocol requires no separate acknowledgment reply from the receiver. After sending the header, the sender proceeds directly to application bytes.

### Not an HTTP header

PROXY protocol is not `X-Forwarded-For`, `Forwarded`, `X-Real-IP`, or an HTTP request header.

| Characteristic | PROXY protocol | X-Forwarded-For |
| --- | --- | --- |
| Usage layer | Connection metadata preceding TCP payload | HTTP header inside requests |
| Transmission timing | Once at the start of each connection | Inside each HTTP request |
| Usable for raw TCP/TLS passthrough? | Yes, if both sides support it | No, because no HTTP request exists to carry headers |
| Describes port and destination address? | Yes | Usually describes only client/proxy IP chain per HTTP convention |
| Usable with HTTP/2 multiplexing? | Cannot describe individual requests inside one multiplexed connection | Can carry per-HTTP-request/stream metadata |

An HTTP/2 connection can carry multiple requests/streams from different logical clients. PROXY protocol describes only the **TCP connection** endpoints, not per-HTTP-request metadata.

## 4. Two Formats: v1 and v2

### 4.1. PROXY protocol v1: human-readable ASCII line

v1 uses an ASCII line starting with `PROXY`, followed by transport/family, source/destination addresses, and ports.

TCP IPv4 example:

~~~text
PROXY TCP4 198.51.100.25 203.0.113.10 53124 443\r\n
~~~

TCP IPv6 example:

~~~text
PROXY TCP6 2001:db8:1::25 2001:db8:2::10 53124 443\r\n
~~~

When no usable address information is available:

~~~text
PROXY UNKNOWN\r\n
~~~

v1 is easy to read during packet captures or debugging because the header is plain text. v1 only describes TCP IPv4 (`TCP4`), TCP IPv6 (`TCP6`), or `UNKNOWN`; it lacks extended TLV structures like v2.

### 4.2. PROXY protocol v2: binary header

v2 uses a binary format. The header begins with a 12-byte signature:

~~~text
0D 0A 0D 0A 00 0D 0A 51 55 49 54 0A
~~~

Following the signature are these fields:

| Field | Size | Role |
| --- | ---: | --- |
| Signature | 12 bytes | Identifies PROXY protocol v2. |
| VER/CMD | 1 byte | Version and command. |
| FAM/PROTO | 1 byte | Address family and transport protocol. |
| Length | 2 bytes | Length of the remaining header. |
| Address block | Variable | Source/destination addresses and ports per family. |
| TLV extensions | Optional | Type-Length-Value extended metadata. |

Common values:

- `0x21` in VER/CMD: version 2 and command `PROXY`.
- `0x11` in FAM/PROTO: IPv4 and transport `STREAM` (TCP).
- `0x21` in FAM/PROTO: IPv6 and transport `STREAM` (TCP).
- `0x00` command: `LOCAL`, meaning the receiver uses the actual connection endpoints and ignores advertised header addresses per protocol rules.

Do not confuse byte `0x21` in VER/CMD with byte `0x21` in FAM/PROTO: a byte's meaning depends on its field position in the header.

### 4.3. TLVs in v2

v2 can carry TLV extensions. Each TLV contains type, length, and value. Information carried can include:

- ALPN: upper-layer negotiated protocol.
- Authority: hostname associated with the connection.
- Unique ID: connection identifier.
- SSL: TLS metadata provided by an upstream proxy, potentially containing TLS version, cipher, certificate info, or verification status.
- Cloud/platform-specific custom metadata.

TLVs are **sender-advertised metadata**. The receiver must trust the sender before acting on them in security decisions. For instance, an SSL TLV does not prove Nginx directly verified the client's certificate; it only reports what the preceding proxy sent.

Nginx can read select TLVs via **$proxy_protocol_tlv_*** variables in supporting versions. Never assume Nginx understands every TLV or automatically preserves incoming TLVs when generating a new outbound header to an upstream.

### 4.4. Comparing v1 and v2

| Criterion | v1 | v2 |
| --- | --- | --- |
| Format | ASCII text | Binary |
| Visual debugging | Easy | Requires parser/hex dump |
| TCP IPv4/IPv6 | Yes | Yes |
| UDP metadata | No distinct TCP/UDP representation in v1 | Has family/protocol for datagrams |
| TLV | No | Yes |
| Header length | Text line bounded by format | Has length field and TLVs |
| Nginx receiving | Stream `listen ... proxy_protocol` | Since Nginx 1.13.11 |
| Nginx sending | `proxy_protocol on` | `proxy_protocol v2` since Nginx 1.31.4 |

**Receiving format and sending format are separate capabilities.** An Nginx instance can parse v2 from a load balancer while emitting v1 to its upstream when configured with **proxy_protocol on;**.

## 5. Two Similar-Looking Nginx Directives That Do Different Jobs

This is the most important configuration distinction.

### 5.1. Receiving headers: parameter on listen

~~~nginx
stream {
    server {
        listen 9000 proxy_protocol;
        proxy_pass tcp_backend;
    }
}
~~~

**listen 9000 proxy_protocol;** instructs Nginx to parse PROXY protocol from the direct peer when accepting connections on port 9000.

- The header is parsed before Nginx handles the TCP payload.
- Variables **$proxy_protocol_addr** and **$proxy_protocol_port** become available.
- This port is intended for senders speaking PROXY protocol.
- Plain TCP clients that omit the header will not be processed like ordinary TCP clients.

The `proxy_protocol` parameter on `listen` appeared in Stream in Nginx 1.11.4. Support for receiving version 2 arrived in Nginx 1.13.11.

### 5.2. Sending headers: directive in the stream proxy module

~~~nginx
stream {
    server {
        listen 9000;
        proxy_pass tcp_backend;
        proxy_protocol on;
    }
}
~~~

**proxy_protocol on;** tells Nginx to prepend a PROXY protocol header on the connection going to the upstream.

It does not enable receiving headers on the listener. If Nginx must receive from a load balancer and forward to a backend, configure both:

~~~nginx
stream {
    server {
        listen 9000 proxy_protocol;
        proxy_pass tcp_backend;
        proxy_protocol on;
    }
}
~~~

Here, the listener parses incoming metadata and Nginx writes a PROXY header on the new upstream connection. The backend must be configured to parse the exact header version Nginx sends.

### 5.3. Does Nginx send v1 or v2?

The sending directive syntax is:

~~~nginx
proxy_protocol on;
~~~

**on** emits text-based PROXY protocol v1.

Starting in Nginx **1.31.4**, you can emit v2:

~~~nginx
proxy_protocol v2;
~~~

Compatibility matrix:

| Nginx Version | Receive v1 | Receive v2 | Send v1 | Send v2 |
| --- | --- | --- | --- | --- |
| 1.9.2 to before 1.11.4 | No | No | Yes | No |
| 1.11.4 to before 1.13.11 | Yes | No | Yes | No |
| 1.13.11 to before 1.31.4 | Yes | Yes | Yes | No |
| 1.31.4 and above | Yes | Yes | Yes | Yes, using `proxy_protocol v2` |

This table reflects feature milestones in Nginx Stream relevant to this lesson: the PROXY protocol sender directive arrived in 1.9.2, while the Stream listener receive parameter arrived in 1.11.4. Always verify your running binary with **nginx -v** and **nginx -V**; vendor builds may backport features or package modules differently. Prior to Nginx 1.9.2, the Stream PROXY protocol sender did not exist.

**Never write `proxy_protocol v2;` on older Nginx expecting it to fall back to v1.** If your version does not support that syntax, **nginx -t** will reject the configuration.

## 6. Which Modules Does Nginx Need?

The Nginx Stream module provides TCP proxying:

- **ngx_stream_core_module** and **ngx_stream_proxy_module** must be included in the build.
- Nginx Open Source does not enable the Stream module by default in every package; source builds may require **--with-stream**.
- **ngx_stream_realip_module** replaces the internal client address with the address from the PROXY header after checking whether the sending peer is in the trust list.
- The Stream RealIP module is not built by default in Nginx Open Source; source builds require **--with-stream_realip_module**.

Check:

~~~bash
nginx -v
nginx -V 2>&1
~~~

Look for build options:

~~~text
--with-stream
--with-stream_realip_module
~~~

Some Nginx builds use dynamic modules. In that case, verify modules are installed and loaded in the effective configuration. If **nginx -t** reports `unknown directive "stream"` or `unknown directive "set_real_ip_from"` in the Stream context, inspect modules/build before changing syntax.

## 7. Client Address: remote_addr and proxy_protocol_addr

When a load balancer opens a new connection to Nginx, Nginx's socket peer address is the load balancer. PROXY protocol supplies the original client address inside the header.

Suppose:

~~~text
Original client:     198.51.100.25:53124
Load balancer:       10.0.0.5:42000
Nginx listener:      10.0.1.10:9000
Nginx upstream:      10.0.2.20:9001
~~~

On Nginx after parsing the PROXY header:

| Variable | Without Stream RealIP | With trusted Stream RealIP |
| --- | --- | --- |
| `$remote_addr` | Direct TCP peer address: load balancer | Client address taken from PROXY header |
| `$remote_port` | Load balancer port | Client port from PROXY header |
| `$proxy_protocol_addr` | Client address advertised in header | Still the advertised client address |
| `$proxy_protocol_port` | Advertised client port | Still the advertised client port |
| `$realip_remote_addr` | Not meaningful without Stream RealIP | Original peer address prior to rewrite, usually load balancer |
| `$realip_remote_port` | Not meaningful without Stream RealIP | Original peer port prior to rewrite |

Two ways to consume the client address:

1. Use **$proxy_protocol_addr** when you only need to read PROXY header metadata in logs or appropriate logic.
2. Use Stream RealIP to replace **$remote_addr**/**$remote_port** with the header's client address once the direct peer is verified as a trusted proxy.

### 7.1. Configuring Stream RealIP

~~~nginx
stream {
    upstream tcp_backend {
        server 10.0.2.20:9001;
    }

    server {
        listen 10.0.1.10:9000 proxy_protocol;

        # Trust only load balancers in the allocated subnet.
        set_real_ip_from 10.0.0.0/24;

        proxy_pass tcp_backend;
        proxy_protocol on;
    }
}
~~~

In this example, Nginx trusts PROXY headers only from peers with IPs inside **10.0.0.0/24**. Ensure networks/firewalls also permit only valid load balancers to connect to the listener.

The Stream RealIP module makes Nginx use the advertised address as its internal client address. When Nginx opens the next connection to the upstream and emits PROXY protocol, replacing this address preserves the client identity across the next hop.

Without the Stream RealIP module or matching trust rules, **$proxy_protocol_addr** still holds the advertised address while **$remote_addr** remains the direct proxy address. Never assume simply adding **proxy_protocol on;** always preserves the original client IP across a proxy chain.

### 7.2. Why not trust every source?

Never configure:

~~~nginx
# Never use a wide trust rule like this on a public listener.
set_real_ip_from 0.0.0.0/0;
~~~

PROXY protocol does not authenticate senders with signatures or encryption. If an untrusted client can send a header, it can advertise a spoofed source address. If Nginx uses that address for ACLs, logs, rate limits, or upstreams, spoofed data corrupts security decisions.

Trust must be enforced at both layers:

- **Network access:** firewalls/security groups permit only authorized load balancers/proxies to reach the listener.
- **Nginx trust:** **set_real_ip_from** lists only truly trusted sender addresses or CIDRs.

Never expose a PROXY-protocol listener directly to the Internet where arbitrary clients can inject headers.

## 8. Receiving PROXY Protocol from a Load Balancer

A typical Stream configuration:

~~~nginx
stream {
    log_format tcp_proxy
        '$remote_addr:$remote_port '
        'proxy_src=$proxy_protocol_addr:$proxy_protocol_port '
        'realip_peer=$realip_remote_addr:$realip_remote_port '
        'protocol=$protocol status=$status '
        'received=$bytes_received sent=$bytes_sent '
        'session_time=$session_time';

    upstream application_tcp {
        server 10.0.2.20:9001;
        server 10.0.2.21:9001;
    }

    server {
        listen 10.0.1.10:9000 proxy_protocol;

        set_real_ip_from 10.0.0.0/24;
        proxy_protocol_timeout 5s;

        proxy_connect_timeout 3s;
        proxy_timeout 1h;

        access_log /var/log/nginx/tcp-proxy.log tcp_proxy;
        error_log  /var/log/nginx/tcp-proxy-error.log info;

        proxy_pass application_tcp;
    }
}
~~~

In this configuration:

- **listen ... proxy_protocol** parses the header before forwarding data.
- **set_real_ip_from** defines which peers are trusted when replacing the client address.
- **proxy_protocol_timeout 5s** limits how long Nginx waits for the incoming header to complete. The default for this directive is 30 seconds.
- **proxy_connect_timeout** limits time to connect to the upstream.
- **proxy_timeout** in Stream governs the gap between successive read/write operations on the proxied connection; it is not the total lifetime of a TCP session.
- **access_log** records the direct peer, advertised address, and session duration to aid diagnostics.

Do not copy the example subnet into production. Replace it with your load balancer's real CIDR and lock down the listener per network topology.

### 8.1. When only logging the client IP

If the only goal is logging the header's client address, you can use **$proxy_protocol_addr**:

~~~nginx
stream {
    log_format client_identity
        'client=$proxy_protocol_addr:$proxy_protocol_port '
        'socket_peer=$remote_addr:$remote_port '
        'status=$status time=$session_time';

    server {
        listen 9000 proxy_protocol;
        access_log /var/log/nginx/client-identity.log client_identity;
        proxy_pass 10.0.2.20:9001;
    }
}
~~~

This logging config does not replace network trust. Before using advertised addresses in ACLs or security decisions, ensure the sender is a trusted proxy and arbitrary clients cannot reach the listener.

## 9. Sending PROXY Protocol from Nginx to Upstream

When the backend also understands PROXY protocol, Nginx can prepend the header on the outbound TCP connection:

~~~nginx
stream {
    upstream backend_accepts_proxy {
        server 10.0.2.20:9001;
    }

    server {
        listen 9000;
        proxy_pass backend_accepts_proxy;

        proxy_protocol on;
    }
}
~~~

Here Nginx emits v1. The backend must read the `PROXY` line before parsing application payloads.

If the backend does not support PROXY protocol, do not enable this directive. The header will become the first bytes received by the backend. For example:

- A TLS backend expecting ClientHello receives `PROXY TCP4` first.
- An SSH backend expecting the SSH identification string receives `PROXY`.
- A database backend expecting a startup packet receives the `PROXY` header.
- An HTTP backend expecting a request line receives the `PROXY` line.

These mismatches normally cause protocol errors, connection resets, or timeouts.

### 9.1. Sending v2 to a backend

With Nginx 1.31.4 or later:

~~~nginx
stream {
    upstream backend_accepts_v2 {
        server 10.0.2.20:9001;
    }

    server {
        listen 9000;
        proxy_pass backend_accepts_v2;

        proxy_protocol v2;
    }
}
~~~

The receiver must support PROXY protocol v2. Do not verify only that Nginx supports sending v2; confirm the backend or next proxy also has a v2 parser.

### 9.2. Receiving v2 and sending v1

Nginx can receive PROXY v2 from a load balancer on a v2-capable listener, then emit v1 to the upstream with:

~~~nginx
listen 9000 proxy_protocol;
proxy_protocol on;
~~~

This helps when an upstream load balancer emits only v2 while an older backend reads only v1. Nginx parses the connection info and constructs an outbound header in the chosen version.

Likewise, on Nginx 1.31.4 and above, you can parse incoming headers and emit v2 to upstreams using **proxy_protocol v2;**.

**Never assume TLVs from an incoming v2 header are preserved when Nginx generates an outbound header.** If the application relies on specific TLVs, verify whether Nginx variables can read them and design an explicit forwarding mechanism; test on the exact running version/build.

## 10. Multi-Hop Proxy Chains

A three-tier chain:

~~~mermaid
flowchart LR
    C["Client\n198.51.100.25"] -->|"TCP"| L["Load balancer"]
    L -->|"PROXY + TCP payload"| N["Nginx stream"]
    N -->|"PROXY + TCP payload"| H["Proxy / HAProxy"]
    H -->|"PROXY + TCP payload"| A["Backend application"]
~~~

Each hop has an explicit contract:

| Hop | Sender | Receiver | Required configuration |
| --- | --- | --- | --- |
| 1 | Load balancer | Nginx | Load balancer emits PROXY; Nginx `listen ... proxy_protocol`. |
| 2 | Nginx | Next proxy | Nginx `proxy_protocol on` or `proxy_protocol v2`; next proxy enables matching parser. |
| 3 | Next proxy | Backend | Next proxy emits PROXY; backend enables matching parser. |

Each intermediate proxy must:

1. Parse the incoming header before payload.
2. Verify the sender against trust boundaries.
3. Preserve or rewrite the client address per policy.
4. Generate an outbound header in a compatible version.
5. Forward application payload after the header.

If one hop does not expect a header while the sender emits one, PROXY bytes corrupt the payload. If one hop parses the header without forwarding it onward, original client info is lost for downstream tiers unless another metadata mechanism exists.

### 10.1. Do not mistake the previous hop's peer address for the original client

Suppose:

~~~text
Client → LB-A → Nginx-B → Proxy-C → Backend-D
~~~

Backend-D naturally sees Proxy-C as its TCP peer. If Proxy-C parses the header without preserving the client address, the backend sees only Proxy-C's address. Across multiple NAT/proxy layers, verify source addresses at **every boundary**, not just at the first Nginx node.

### 10.2. Source and destination in the header

The PROXY header carries both the source and destination addresses of the connection represented by the sender. When a proxy opens a new connection to an upstream, the new hop's network-level destination may differ from the original endpoint. The sender must populate the header per the semantics of the forwarded connection, and the receiver must understand these are proxy-supplied metadata, not `getpeername` results on the new socket.

If the application only needs the client source address, identify the exact source field to read. If it needs the destination address/port for multi-listener handling or policy, also check **$proxy_protocol_server_addr** and **$proxy_protocol_server_port** in supporting versions.

## 11. PROXY Protocol and TLS Passthrough

Nginx Stream can proxy TCP without decrypting TLS. With PROXY protocol enabled, the byte order on the Nginx → backend hop is:

~~~text
PROXY header
TLS ClientHello
TLS records
Application data (encrypted)
~~~

If Nginx receives PROXY protocol from a load balancer and passes through to a TLS backend:

~~~nginx
stream {
    upstream tls_origin {
        server 10.0.2.20:443;
    }

    server {
        listen 443 proxy_protocol;

        set_real_ip_from 10.0.0.0/24;

        proxy_pass tls_origin;
        proxy_protocol on;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
    }
}
~~~

The backend must be able to parse the PROXY header **before** starting the TLS handshake. If the backend runs only a plain TLS listener, it receives the `PROXY` string instead of TLS ClientHello and fails the handshake.

### 11.1. TLS termination in Nginx Stream

Nginx Stream can also receive PROXY protocol prior to terminating TLS:

~~~nginx
stream {
    server {
        listen 443 ssl proxy_protocol;

        ssl_certificate     /etc/nginx/tls/service.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/service.key;

        set_real_ip_from 10.0.0.0/24;

        proxy_pass 10.0.2.20:8443;
        proxy_protocol on;
    }
}
~~~

In this setup, the load balancer sends a PROXY header before TLS ClientHello; Nginx parses the header, then handles TLS per `ssl` directives. The upstream hop also starts with a PROXY header because **proxy_protocol on** is set.

Distinguish clearly:

- **listen 443 ssl proxy_protocol;** accepts a PROXY header before the TLS handshake.
- **proxy_protocol on;** sends a PROXY header to the upstream.
- **proxy_ssl** in Stream enables TLS on the outbound connection to the upstream, which is a separate feature.

Never enable `ssl` or `proxy_ssl` merely because PROXY protocol is in use. PROXY protocol and TLS can coexist, yet serve two distinct roles.

## 12. PROXY Protocol and X-Forwarded-For in Nginx Architecture

When Nginx acts as an HTTP reverse proxy, client info can be forwarded to backends via HTTP headers:

~~~nginx
location / {
    proxy_pass http://http_backend;

    proxy_set_header X-Real-IP $proxy_protocol_addr;
    proxy_set_header X-Forwarded-For $proxy_protocol_addr;
}
~~~

This is an HTTP model: Nginx parses the PROXY header at the listener, then injects the client address into HTTP headers sent to the upstream.

When Nginx acts as a TCP proxy for databases, SMTP, SSH, TLS passthrough, or custom protocols, there are no HTTP request headers to carry `X-Forwarded-For`. PROXY protocol is the appropriate approach when both TCP endpoints support it.

Never blindly overwrite or trust `X-Forwarded-For` from public clients. Build a separate trust chain for HTTP headers; PROXY protocol requires its own trust chain as well.

## 13. Lab: Nginx Receiving PROXY v1 and Forwarding to a TCP Backend

This lab uses two processes:

- Nginx Stream listening on **127.0.0.1:19000**, requiring incoming PROXY protocol.
- Node.js TCP backend listening on **127.0.0.1:19001**, reading PROXY v1 and printing metadata.
- A Node.js client simulating a load balancer by sending a PROXY header before payload.

The goal is seeing the exact same client address appear in both the incoming header and the header Nginx sends to the backend.

**Prerequisites:** a Linux lab host with Nginx built with Stream and Stream RealIP modules, Node.js, and permissions to edit Nginx config. Ports 19000 and 19001 are free. The lab binds only to loopback; never expose test listeners on public networks.

### 13.1. Create the lab directory

~~~bash
mkdir -p proxy-protocol-lab
cd proxy-protocol-lab
~~~

### 13.2. Create a TCP backend that reads PROXY v1

Create `backend.js`:

~~~javascript
const net = require("node:net");

const server = net.createServer((socket) => {
  let buffer = Buffer.alloc(0);
  let headerParsed = false;

  socket.on("data", (chunk) => {
    if (headerParsed) {
      socket.write(chunk);
      return;
    }

    buffer = Buffer.concat([buffer, chunk]);

    if (buffer.length > 512 && buffer.indexOf("\r\n") === -1) {
      socket.destroy();
      return;
    }

    const end = buffer.indexOf("\r\n");
    if (end === -1) return;

    const header = buffer.subarray(0, end).toString("ascii");

    if (!header.startsWith("PROXY ")) {
      console.error("Missing PROXY header:", header);
      socket.destroy();
      return;
    }

    const fields = header.split(" ");
    const validV1 =
      fields[0] === "PROXY" &&
      (fields[1] === "TCP4" || fields[1] === "TCP6") &&
      fields.length === 6;

    if (!validV1) {
      console.error("Unsupported or invalid PROXY v1 header:", header);
      socket.destroy();
      return;
    }

    headerParsed = true;
    const payload = buffer.subarray(end + 2);

    console.log("PROXY header received:", header);
    socket.write("backend parsed: " + header + "\n");

    if (payload.length > 0) {
      socket.write("payload: " + payload.toString("utf8"));
    }

    buffer = Buffer.alloc(0);
  });

  socket.on("error", (error) => {
    console.error("backend socket error:", error.message);
  });
});

server.listen(19001, "127.0.0.1", () => {
  console.log("PROXY-aware backend listening on 127.0.0.1:19001");
});
~~~

Run the backend:

~~~bash
node backend.js
~~~

The lab backend parses simple v1 TCP4/TCP6 lines for observation. It is not a full production parser: it does not handle `UNKNOWN`, PROXY v2, TLVs, all fragmentation/hardening edge cases, or authentication. Do not expose this lab code on a public listener.

### 13.3. Configure Nginx Stream

Place this configuration in a file included inside the `stream` context. If Nginx does not yet have a `stream` block, configure the include per your lab machine's layout.

~~~nginx
stream {
    log_format proxy_protocol_lab
        'socket_peer=$realip_remote_addr:$realip_remote_port '
        'client=$proxy_protocol_addr:$proxy_protocol_port '
        'remote_after_realip=$remote_addr:$remote_port '
        'status=$status received=$bytes_received sent=$bytes_sent '
        'session=$session_time';

    upstream proxy_protocol_lab_backend {
        server 127.0.0.1:19001;
    }

    server {
        listen 127.0.0.1:19000 proxy_protocol;

        # Trust only the simulated sender connecting from loopback.
        set_real_ip_from 127.0.0.1;

        proxy_protocol_timeout 5s;
        proxy_connect_timeout 2s;
        proxy_timeout 30s;

        access_log /var/log/nginx/proxy-protocol-lab.log proxy_protocol_lab;
        error_log  /var/log/nginx/proxy-protocol-lab-error.log info;

        proxy_pass proxy_protocol_lab_backend;

        # Nginx emits PROXY v1 to the Node.js backend.
        proxy_protocol on;
    }
}
~~~

Key points:

- The listener accepts only loopback connections and requires PROXY protocol.
- The Stream RealIP module replaces the peer address with the advertised source address.
- **proxy_protocol on** emits v1 to the Node.js backend.
- If the build lacks the Stream RealIP module, **set_real_ip_from** may report unknown directive. Check **nginx -V** and modules before continuing.

### 13.4. Validate and load the configuration

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

Reload only when **nginx -t** succeeds. If Nginx inside a container does not use systemd, use the container's reload mechanism. Confirm loopback listener 19000 and Node backend loopback 19001 are active.

### 13.5. Create a client simulating a load balancer

Create `client.js`:

~~~javascript
const net = require("node:net");

const socket = net.connect(19000, "127.0.0.1", () => {
  const proxyHeader =
    "PROXY TCP4 198.51.100.25 127.0.0.1 53124 19000\r\n";

  const payload = "hello-from-client\r\n";

  console.log("Sending PROXY header and payload");
  socket.write(proxyHeader + payload);
});

socket.on("data", (chunk) => {
  process.stdout.write(chunk.toString("utf8"));
});

socket.on("end", () => {
  console.log("server ended the connection");
});

socket.on("error", (error) => {
  console.error("client socket error:", error.message);
});

setTimeout(() => {
  socket.end();
}, 1500);
~~~

Address `198.51.100.25` belongs to a documentation range used to simulate the client. The client runs on loopback and is trusted by the lab Nginx due to **set_real_ip_from 127.0.0.1;**. **This simulates a trusted load balancer, not Internet clients being allowed to declare their own IPs.**

Run:

~~~bash
node client.js
~~~

### 13.6. Expected result

The client terminal receives a response similar to:

~~~text
backend parsed: PROXY TCP4 198.51.100.25 127.0.0.1 53124 19000
payload: hello-from-client
~~~

The backend terminal also logs:

~~~text
PROXY header received: PROXY TCP4 198.51.100.25 127.0.0.1 53124 19000
~~~

This confirms:

1. Nginx read the v1 header from the simulated load balancer client.
2. Nginx opened a new connection to the backend.
3. Nginx sent a PROXY header over the new connection.
4. The backend parsed the header first and then read payload `hello-from-client`.

### 13.7. Compare without Stream RealIP

Temporarily remove the line:

~~~nginx
set_real_ip_from 127.0.0.1;
~~~

Then run **nginx -t**, reload, and run the client again.

Nginx can still read **$proxy_protocol_addr** from the incoming header. However, **$remote_addr** remains the direct TCP peer `127.0.0.1`. The outbound header emitted by Nginx may carry the direct peer's address rather than the advertised client address, because the internal connection address was not rewritten by Stream RealIP.

Restore **set_real_ip_from** and retest. Compare values in the access log:

- **client=$proxy_protocol_addr:$proxy_protocol_port**: address advertised in the incoming header.
- **socket_peer=$realip_remote_addr:$realip_remote_port**: direct TCP peer prior to rewrite.
- **remote_after_realip=$remote_addr:$remote_port**: address Nginx uses after Stream RealIP.

### 13.8. Test a client that omits the PROXY header

Create a client connecting to port 19000 sending only raw payload:

~~~javascript
const net = require("node:net");

const socket = net.connect(19000, "127.0.0.1", () => {
  socket.write("plain TCP payload without PROXY header\n");
});

socket.on("data", (chunk) => process.stdout.write(chunk.toString()));
socket.on("close", () => console.log("connection closed"));

setTimeout(() => socket.end(), 7000);
~~~

Because the listener requires PROXY protocol, plain payload is not a valid header. With **proxy_protocol_timeout 5s**, Nginx closes the connection if no complete header arrives within the deadline; invalid headers also cause the session to be rejected.

This is the expected behavior on a port dedicated to PROXY-enabled senders. If you must accept both plain TCP clients and PROXY senders, separate them onto distinct listeners/ports or place a classifying proxy in front; never let Nginx guess arbitrarily.

### 13.9. Test Nginx sending v2

If the backend supports PROXY v2 and Nginx is 1.31.4 or later, replace:

~~~nginx
proxy_protocol on;
~~~

with:

~~~nginx
proxy_protocol v2;
~~~

Run **nginx -t** and reload. The lab Node.js backend parses only v1, so it will reject the v2 header. That is the expected outcome illustrating a version mismatch.

To test v2 successfully, use a backend/proxy with a v2 parser, such as an HAProxy listener with **accept-proxy** or a full PROXY v2 implementation. Never upgrade the sender while forgetting to upgrade the receiver.

### 13.10. Clean up the lab

- Remove the test server block from included configuration.
- Run **nginx -t** and reload the proper instance.
- Stop the Node.js backend and clients.
- Delete test logs, lab directory, and test files per host policy.
- Confirm loopback listeners 19000/19001 are gone.
- Never leave a PROXY-protocol listener open publicly while still trusting loopback or test subnets.

## 14. Integration with HAProxy

HAProxy is a common PROXY protocol sender and receiver.

An HAProxy frontend can accept headers from Nginx:

~~~haproxy
frontend from_nginx
    bind 10.0.3.10:9001 accept-proxy
    mode tcp
    default_backend application

backend application
    mode tcp
    server app1 10.0.4.20:9002
~~~

**accept-proxy** tells the HAProxy listener to parse incoming PROXY headers. Whether Nginx sends v1 or v2, verify HAProxy version/config and parser support.

If HAProxy must forward headers onward to a backend:

~~~haproxy
backend application
    mode tcp
    server app1 10.0.4.20:9002 send-proxy
~~~

**send-proxy** emits v1. You can use:

~~~haproxy
server app1 10.0.4.20:9002 send-proxy-v2
~~~

to emit v2 to a v2-capable backend.

A multi-tier chain requires verifying both `accept-proxy` and `send-proxy`/`send-proxy-v2` on every listener and backend. Never enable `accept-proxy` on a port directly reachable by normal clients if those clients are not trusted to supply address metadata.

## 15. PROXY Protocol with UDP: Key Differences to Remember

This lesson focuses on TCP. PROXY protocol v2 can represent both TCP (`STREAM`) and UDP (`DGRAM`). However, UDP lacks a continuous byte stream like TCP.

Per specification, for UDP the PROXY header and UDP payload are sent in **the same datagram**. Senders do not split headers across datagrams; receivers must parse headers independently per datagram. Thus, v1/TCP line readers or stream parsers do not apply to UDP.

Nginx Stream supports UDP proxying, yet verify feature and version capabilities on both sender and receiver. Never assume a TCP `listen ... proxy_protocol` and `proxy_protocol on` config automatically fulfills all PROXY v2 `DGRAM` requirements.

## 16. Logging, Variables, and Observability

In Stream, useful variables include:

| Variable | Meaning |
| --- | --- |
| `$remote_addr` | Client/peer address Nginx uses after RealIP processing if configured. |
| `$remote_port` | Port corresponding to `$remote_addr`. |
| `$proxy_protocol_addr` | Client address advertised in the PROXY header. |
| `$proxy_protocol_port` | Client port advertised in the header. |
| `$proxy_protocol_server_addr` | Server address advertised in the header; available since Nginx 1.17.6. |
| `$proxy_protocol_server_port` | Server port advertised in the header; available since Nginx 1.17.6. |
| `$realip_remote_addr` | Original peer address prior to Stream RealIP rewrite. |
| `$realip_remote_port` | Original peer port prior to Stream RealIP rewrite. |
| `$protocol` | Stream connection protocol, e.g. TCP or UDP. |
| `$status` | Stream session status, e.g. 200, 400, 403, 500, 502, or 503. |
| `$session_time` | Session duration. |
| `$bytes_received` | Bytes received by Nginx from the client. |
| `$bytes_sent` | Bytes sent by Nginx to the client. |

Example log format:

~~~nginx
stream {
    log_format proxy_audit
        'time=$time_iso8601 '
        'client=$proxy_protocol_addr:$proxy_protocol_port '
        'peer=$realip_remote_addr:$realip_remote_port '
        'remote=$remote_addr:$remote_port '
        'status=$status protocol=$protocol '
        'received=$bytes_received sent=$bytes_sent '
        'session=$session_time';

    server {
        listen 9000 proxy_protocol;
        set_real_ip_from 10.0.0.0/24;

        access_log /var/log/nginx/proxy-audit.log proxy_audit;
        proxy_pass 10.0.2.20:9001;
    }
}
~~~

When investigating, log both the advertised address and the direct TCP peer. Logging only **$remote_addr** after RealIP makes it hard to identify which proxy connected to Nginx. Logging only **$proxy_protocol_addr** can hide an untrusted source injecting forged addresses.

### 16.1. TLV variables

Starting in Nginx 1.23.2, select TLVs can be accessed via variables such as:

~~~nginx
$proxy_protocol_tlv_alpn
$proxy_protocol_tlv_authority
$proxy_protocol_tlv_unique_id
$proxy_protocol_tlv_ssl_version
$proxy_protocol_tlv_ssl_cn
$proxy_protocol_tlv_ssl_cipher
~~~

These variables are populated only when the sender supplies the corresponding TLV and the Nginx build/version supports it. TLV values are metadata from the previous proxy; never treat fields like `ssl_verify` or `ssl_cn` as independent proof if the sender has not been authenticated and trusted.

Avoid logging all TLVs indiscriminately. TLVs may carry identifiers or sensitive metadata depending on your environment.

## 17. Security and Trust Boundaries

PROXY protocol is useful, yet **is not a sender authentication mechanism**. A client can craft a valid v1 string or valid binary v2 block if permitted to send bytes to the listener.

Risks when a listener accepts PROXY protocol from untrusted sources:

- Spoofed client IPs in logs.
- Bypassing IP allowlists/denylists when systems trust advertised addresses.
- Evading IP-based rate limits.
- Skewing geo/IP analytics.
- Causing backends to pick policies or tenants using forged addresses.
- Injecting fake TLVs into logging or metadata pipelines.

### 17.1. Rules for protecting listeners

1. Bind listeners only on appropriate private interfaces/networks.
2. Firewalls/security groups allow only authorized load balancers/proxies to connect.
3. Use **set_real_ip_from** with the exact IP/CIDR of trusted senders.
4. Never use **set_real_ip_from 0.0.0.0/0** or trust all sources on public listeners.
5. Never treat **$proxy_protocol_addr** as identity proof if the sender is unauthenticated.
6. Log both the true TCP peer and the advertised address to catch spoofing.
7. Verify header versions and formats accepted by backends.
8. Set a sensible header read timeout to limit how long partial-header connections tie up slots.
9. Separate ports dedicated to PROXY senders from ports accepting plain TCP.
10. Re-verify every hop after load balancer, NAT, firewall, or topology changes.

### 17.2. PROXY protocol does not encrypt payloads

PROXY protocol headers do not encrypt data or provide confidentiality. When the TCP payload is TLS, TLS still protects the payload per application configuration; the PROXY header precedes the TLS handshake and the header itself is not protected by TLS on that hop.

If metadata must be shielded from network observers, use network segmentation and appropriate transport protection between proxies. Never assume binary v2 makes the header secret or tamper-proof.

## 18. Common Errors and Diagnostics

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Plain TCP client connects and gets closed | Listener expects PROXY header but client sends none. | Check `listen ... proxy_protocol`, firewall, and error log. |
| TLS handshake fails at connection start | TLS backend receives PROXY header as TLS bytes, or Nginx sends header to a backend without a parser. | Check ordering of PROXY header before ClientHello and receiver capability. |
| Backend sees string `PROXY TCP4` instead of payload | Backend does not parse header or Nginx unexpectedly sends PROXY protocol. | Check `proxy_protocol on` and backend config. |
| `nginx -t` fails with syntax error | Using `proxy_protocol v2` on an unsupported version, or missing Stream module. | `nginx -v`, `nginx -V`, error output. |
| Nginx receives v2 yet backend fails parsing | Nginx emits v1/v2 differing from what receiver expects. | Check `proxy_protocol on` vs. `proxy_protocol v2`. |
| `$proxy_protocol_addr` right yet `$remote_addr` is load balancer | Stream RealIP missing/disabled or sender not in trust list. | Check `--with-stream_realip_module` and `set_real_ip_from`. |
| `$remote_addr` is client IP yet log lacks proxy peer | Not logging `$realip_remote_addr`. | Log both address variables. |
| Backend receives Nginx IP instead of original client IP | Nginx did not rewrite internal address before emitting outbound header, or an intermediate hop dropped metadata. | Check Stream RealIP and headers at each hop. |
| Truncated/incomplete PROXY header | Faulty sender, TCP reset, fragmented header, or timeout too short. | Check logs, packet capture, and `proxy_protocol_timeout`. |
| Some clients work while others fail | Senders emitting different formats/versions or a path bypassing the proxy. | Identify each source and verify the protocol contract. |
| Access log shows unusual client addresses | Untrusted sender or overly broad trust rule. | Compare true peer, firewall, and `set_real_ip_from`. |
| v2 header has TLVs yet Nginx variables are empty | TLV absent, unsupported type, or older version. | Inspect raw header, Nginx version, and variable names. |
| Listener serves both plain and PROXY clients yet only one works | Port requires PROXY headers for all connections. | Separate listeners/ports and standardize senders. |
| Multi-hop chain yet backend sees only nearest proxy | One hop failed to forward headers or preserve source address. | Check receive, trust, rewrite, and send at every hop. |

### 18.1. Distinguishing header parse faults from upstream connect faults

- Invalid or incomplete headers normally fail during connection acceptance; Nginx need not open the upstream yet.
- Valid header followed by unreachable upstream normally relates to **proxy_connect_timeout**, backend IP/port, or network paths.
- Wrong outbound header version makes the receiver drop or misparse the connection after Nginx connected successfully.
- Backend parses the header fine yet the application errors points to upper-layer payload/protocol bugs.

Use error logs together with access logs and packet captures on both sides of Nginx to tell them apart.

## 19. Hop-by-Hop Deployment Checklist

### Sender in front of Nginx

- Load balancer enables PROXY protocol on the right listener/backend pool.
- Verified whether sender emits v1 or v2.
- Source address/port in the header accurately reflects the client connection per contract.
- Only trusted senders can reach the Nginx listener.

### Nginx receiving headers

- Stream module is included in the build.
- Listener includes **proxy_protocol** on the right port.
- If receiving v2, Nginx is 1.13.11 or newer.
- **proxy_protocol_timeout** fits network and sender conditions.
- Stream RealIP module is available if **$remote_addr** must be rewritten.
- **set_real_ip_from** includes only trusted peers.
- Both peer address and advertised address are logged.

### Nginx sending to upstream

- Next proxy/backend has a PROXY protocol parser.
- Picked v1 (**proxy_protocol on**) or v2 (**proxy_protocol v2**) matching receiver capability.
- If sending v2, Nginx is 1.31.4 or newer.
- If preserving original client IP across hops, verified Stream RealIP and outbound header source address.
- Did not assume incoming TLVs pass through intact to outbound headers.

### Backend and application

- Backend parses the header before application payload.
- Backend distinguishes socket peer from proxy-advertised client address.
- ACLs/rate limits trust addresses only from authenticated proxies at network boundaries.
- Application logs client address, proxy peer, and connection ID when needed.
- Tested valid connections, malformed headers, missing headers, and version mismatches.

### Rollout and operations

1. Verify versions/modules on every Nginx node.
2. Configure backends to accept PROXY protocol first.
3. Configure Nginx to emit the matching version.
4. Configure load balancers to emit incoming headers.
5. Run tests from trusted networks.
6. Run **nginx -t** on every node before reloading.
7. Watch peer/client address logs and parse error counts.
8. Roll out in node batches with synchronized sender/receiver rollback.
9. Never widen trust CIDRs merely to make a misconfigured node appear to work.
10. Inspect packet captures on both hops when results mismatch.

~~~mermaid
flowchart TD
    A["Client opens TCP"] --> B{"Does LB emit PROXY?"}
    B -->|"No"| C["Standard Nginx TCP listener"]
    B -->|"Yes"| D["Nginx listen proxy_protocol"]
    D --> E["Parse header and verify trusted peer"]
    E --> F{"Valid header?"}
    F -->|"No"| G["Close connection / check version, timeout, sender"]
    F -->|"Yes"| H["Extract client address and port"]
    H --> I{"Forward PROXY to upstream?"}
    I -->|"No"| J["Proxy TCP payload"]
    I -->|"Yes"| K["RealIP if preserving client source"]
    K --> L["Choose compatible v1 or v2"]
    L --> M["Backend parses PROXY before payload"]
    M --> N["Application processes TCP payload"]
    J --> N
~~~

## 20. Self-Check Questions

**Q1.** Why does a TCP backend usually see Nginx's IP instead of the original client IP?

**Q2.** Where is the PROXY protocol header placed in a TCP connection?

**Q3.** How do **listen 9000 proxy_protocol;** and **proxy_protocol on;** differ?

**Q4.** Does **proxy_protocol on;** emit v1 or v2?

**Q5.** From which version does Nginx Stream support receiving PROXY protocol v2?

**Q6.** From which version does Nginx support sending PROXY protocol v2 via **proxy_protocol v2;**?

**Q7.** How does **$proxy_protocol_addr** differ from **$remote_addr** when Nginx sits behind a load balancer?

**Q8.** What does the Stream RealIP module do?

**Q9.** Why must **set_real_ip_from** be restricted to trusted load balancer addresses?

**Q10.** If Nginx sends a PROXY header to a TLS backend without a parser, what can happen?

**Q11.** Does PROXY protocol encrypt or authenticate the advertised source address?

**Q12.** What kinds of metadata can PROXY protocol v2 TLVs carry?

**Q13.** Can a **listen ... proxy_protocol** listener accept ordinary TCP clients that omit the header at the same time?

**Q14.** Why is **proxy_protocol_timeout** useful?

**Q15.** How does PROXY protocol differ from `X-Forwarded-For`?

**Q16.** If Nginx receives v2 yet sends v1 to the upstream, what must the backend support?

**Q17.** Why should you not assume incoming TLVs are forwarded intact by Nginx to the upstream?

**Q18.** Across a three-proxy chain, what must be checked at each hop to preserve the client address?

### Reference Answers

1. Because each proxy opens a new TCP connection to the next hop; the backend sees the nearest proxy as its direct peer.
2. Immediately after the TCP connection is established and before application payload.
3. **listen ... proxy_protocol** parses incoming headers; **proxy_protocol on** sends headers to the upstream.
4. Text-based v1. Emitting v2 requires **proxy_protocol v2;** on Nginx 1.31.4 or later.
5. Nginx 1.13.11.
6. Nginx 1.31.4.
7. **$remote_addr** is normally the direct TCP peer (load balancer); **$proxy_protocol_addr** is the client address advertised in the header. With Stream RealIP, **$remote_addr** can be replaced by the client address.
8. Replaces internal client address/port with values from the PROXY header when the sending peer is in the trust list.
9. Because PROXY protocol does not authenticate senders; untrusted sources could spoof client IPs to influence logs, ACLs, and quotas.
10. The backend treats PROXY bytes as TLS bytes, failing the handshake or closing the connection.
11. No. The header has no built-in authentication or integrity mechanism.
12. ALPN, authority, unique ID, TLS/SSL metadata, or custom implementation-defined metadata.
13. Not under the same listener contract; every connection on that listener must send a valid PROXY header.
14. Limits wait time for a complete header and closes slow/incomplete-header connections.
15. PROXY protocol carries metadata at the start of a TCP connection; `X-Forwarded-For` is a per-request HTTP header.
16. The backend needs only a v1 parser for outbound headers; it does not need to read v2 on that hop.
17. Nginx constructs a new outbound header based on directive and version; do not assume TLVs survive unless verified against the implementation.
18. Each hop must parse headers, trust only proper peers, preserve source addresses, emit the matching version, and ensure the next receiver parses before payload.

## 21. References

- [Nginx Stream core module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html) — `listen proxy_protocol`, `proxy_protocol_timeout`, and PROXY protocol variables.
- [Nginx Stream proxy module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html) — `proxy_protocol on`, `proxy_protocol v2`, and `proxy_pass`.
- [Nginx Stream RealIP module](https://nginx.org/en/docs/stream/ngx_stream_realip_module.html) — `set_real_ip_from`, `$realip_remote_addr`, and `$realip_remote_port`.
- [HAProxy PROXY protocol specification](https://github.com/haproxy/haproxy/blob/master/doc/proxy-protocol.txt) — v1/v2 formats, address families, transports, and TLVs.
- [NGINX Admin Guide: Accepting the PROXY Protocol](https://github.com/nginx/documentation/blob/main/content/nginx/admin-guide/load-balancer/using-proxy-protocol.md) — configuring receiving, logging, and forwarding PROXY protocol to TCP upstreams.

**Conclusion:** To preserve client addresses across a TCP proxy chain, every hop must agree explicitly on **who sends, who receives, whether v1 or v2 is used, and who is trusted**. Nginx receives via **listen ... proxy_protocol** and sends via **proxy_protocol on** (v1) or **proxy_protocol v2** (from 1.31.4). When passing client source instead of load balancer addresses onward, use Stream RealIP with **set_real_ip_from** scoped strictly to valid senders. PROXY protocol is solely connection-start metadata; it neither authenticates senders nor encrypts payloads, and never replaces protecting listeners at the network layer.
